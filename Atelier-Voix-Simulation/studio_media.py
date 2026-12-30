"""Diagnostic local des indices REA. Aucun accès au transport de la machine."""
import hashlib
import json
import os
from pathlib import Path

def inspecter(exe):
    preuves=json.loads(Path(__file__).with_name("studio-media-rea.json").read_text("utf8"))
    resultat=dict(lecture_usb=False,envoi=False,studio_identique=False,
        electrostatique=dict(activation_disponible=False,plateau_present=None,actif=None),
        hauteur=dict(declenchement_disponible=False,mesure_mm=None),
        limite="Les noms internes de Studio ne définissent ni les octets USB ni leur réponse. Plateau présent ne signifie pas attraction active.")
    try:
        with exe.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=preuves["sha256"]:
                return dict(resultat,raison="Version différente de la copie étudiée avec REA.")
            for observation in preuves["observations"]:
                for repere in observation["indices"]:
                    f.seek(repere["offset"])
                    valeur=repere["value"].encode("ascii")
                    if f.read(len(valeur))!=valeur:
                        return dict(resultat,raison="Indice REA non retrouvé.")
    except OSError:
        return dict(resultat,raison="Silhouette Studio absent ou illisible.")
    return dict(resultat,studio_identique=True,indices_studio=preuves,
                prochaine_preuve="Relevés USB horodatés de Studio sur Curio 2, par opération, avec réponse et effet observé.")

FONCTIONS = (
    ("is_electrostatic_mat_loaded", "Détection du plateau", "avant"),
    ("electrostatic_absorption on", "Activation électrostatique", "avant"),
    ("auto_media_thickness", "Mesure d’épaisseur", "avant"),
    ("electrostatic_absorption off", "Arrêt électrostatique", "après"),
)

def preparer_media(mode, diagnostic):
    if mode not in ("dessin","decoupe","gravure"):
        raise ValueError("Mode inconnu")
    indices={r["value"] for obs in diagnostic.get("indices_studio",{}).get("observations",[])
             for r in obs["indices"]} if diagnostic["studio_identique"] else set()
    fonctions=[]
    for identifiant,nom,phase in FONCTIONS:
        if mode=="gravure" and identifiant!="auto_media_thickness":
            continue
        fonctions.append(dict(identifiant=identifiant,nom=nom,phase=phase,
                              repere=identifiant in indices,commande_usb_disponible=False,
                              etat_machine=None))
    return dict(mode=mode,fonctions=fonctions,envoi=False,lecture_usb=False,
                automatique=False,raison=diagnostic.get("raison",diagnostic["limite"]))

def installer(m):
    @m.tool("diagnostic_media_studio","Vérifie hors ligne les indices REA de Silhouette Studio pour hauteur et électrostatique. Aucun accès USB.")
    def diagnostic():
        return inspecter(Path(os.environ["ProgramFiles"])/"Silhouette America"/"Silhouette Studio"/"Silhouette Studio.exe")

    @m.tool("preparer_media_studio","Identifie les étapes de préparation et de fin de travail dans Studio. Diagnostic seul, sans mouvement ni activation.",
            {"mode":{"type":"string","enum":["dessin","gravure","decoupe"]}},["mode"])
    def preparer(mode):
        return preparer_media(mode,diagnostic())
    @m.tool("lire_media_v116","Lecture USB TP1 et TR1 sur Curio 2 V1.16 au repos et à l’origine. Valeurs brutes mémorisées, sans mesure, mouvement ni activation. Ne jamais en déduire un montage prêt.")
    def lire_media_v116():
        import time
        from pilotage import snapshot
        # A stale display can be read once the USB lease is available.
        if snapshot(m.ROOT)["status"] not in ("idle","complete","stopped","error","stale"):
            raise ValueError("État du panneau incompatible avec une lecture média")
        m.invalider_plan()
        m.USB.cancel()
        with (m.DATA/"simulation.jsonl").open("a",encoding="utf8") as log:
            def trace(etat, **extra):
                log.write(json.dumps(dict(date=time.time(),source="lire_media_v116",etat=etat,**extra))+"\n")
                log.flush()
            trace("tentative")
            try:
                retour=m.USB.lire_media()
                # A recorded result is evidence of a past cycle, never an operator consent.
                import sqlite3
                from contextlib import closing
                dbpath=Path(m.USB.dbpath).parent/"mesures-a4.sqlite"
                if dbpath.exists():
                    with closing(sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True)) as db:
                        row=db.execute("SELECT date,resultat FROM cycles ORDER BY date DESC LIMIT 1").fetchone()
                    if row and row[1]:
                        last=json.loads(row[1])
                        from usb_guard import _at_home
                        if isinstance(last.get("position_finale"),list) and _at_home(last["position_finale"]) and last.get("tp1_brut")==retour["tp1_brut"] and (last.get("mode")=="support" or retour["tr1_brut"].lstrip("0")=="1"):
                            retour["dernier_cycle"]=dict(id=last["evenement"],date=row[0],mode=last.get("mode","a4"))
            except Exception as exc:
                trace("erreur",raison=str(exc))
                raise
            trace("lecture",resultat=retour)
        return retour

    @m.tool("mesurer_hauteur_a4","Mouvement réel au point 150 × 150 mm. Uniquement sur demande explicite, papier A4 mat fixé à plat sur plateau actif et protégé, point couvert, opérateur présent, trajet libre, logements vides. UUID unique par montage. Aucun rejeu. Résultat brut, retour relevé à l’origine contrôlé.",
            dict(evenement=m.S,a4_pret=m.B),["evenement","a4_pret"])
    def mesurer_hauteur_a4(evenement,a4_pret):
        from pilotage import snapshot
        if a4_pret is not True or snapshot(m.ROOT)["status"] not in ("idle","complete","stopped"):
            raise ValueError("Montage ou repos non confirmé.")
        m.invalider_plan()
        m.USB.cancel()
        return m.USB.mesurer_a4(evenement)

    @m.tool("mesurer_hauteur_support","Mesure réelle d’épaisseur (TP0,y,x) sans exiger l’électrostatique (mode gravure / bac déchets). Retour relevé à l’origine contrôlé.",
            dict(evenement=m.S,x_mm=m.N,y_mm=m.N,support_pret=m.B),["evenement","x_mm","y_mm","support_pret"])
    def mesurer_hauteur_support(evenement,x_mm,y_mm,support_pret):
        from pilotage import snapshot
        if support_pret is not True or snapshot(m.ROOT)["status"] not in ("idle","complete","stopped"):
            raise ValueError("Support ou repos non confirmé.")
        m.invalider_plan()
        m.USB.cancel()
        return m.USB.mesurer_support(evenement,x_mm,y_mm)
