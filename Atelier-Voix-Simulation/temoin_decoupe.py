"""Offline-only 15 mm AutoBlade witness planning. No device or USB imports."""
import math, json, hashlib, secrets, time, copy
SIZE=15
LIMIT=300
CHECKLIST=[
 "Plateau stable et outil 1 AutoBlade verrouille, outil 2 vide.",
 "Une seule feuille de protection ou un seul tapis compatible, pas de superposition.",
 "Papier immobilise, detection de hauteur effectuee sur papier; mesure non numerique.",
 "Origine physique du papier verifiee; regle et obstacles retires, mains hors zone.",
 "Zone vierge et position confirmees visuellement; les coupes d'hier ont presente un decalage de 2 mm.",
 "Qualification distincte du pilote AutoBlade et de l'arret en incident obligatoire avant toute activation."
]
def plan(largeur_mm, hauteur_mm, x_mm, y_mm, profondeur, pression, vitesse, zone_vierge):
    values=(largeur_mm,hauteur_mm,x_mm,y_mm)
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in values):
        raise ValueError("Dimensions numeriques finies requises.")
    if not (0<largeur_mm<=LIMIT and 0<hauteur_mm<=LIMIT):
        raise ValueError("Support hors plateau 300 x 300 mm.")
    if not(10<=x_mm<=largeur_mm-SIZE-10 and 10<=y_mm<=hauteur_mm-SIZE-10):
        raise ValueError("Carre hors marge atelier de 10 mm.")
    for label,v,maxv in (("Cran",profondeur,10),("Force",pression,33),("Vitesse",vitesse,30)):
        if type(v) is not int or not 1<=v<=maxv:raise ValueError(label+" hors echelle indicative.")
    if zone_vierge is not True:raise ValueError("Confirmer une zone vierge de 15 x 15 mm.")
    x,y=x_mm,y_mm
    path=[[x,y],[x+SIZE,y],[x+SIZE,y+SIZE],[x,y+SIZE],[x,y]]
    return dict(mode="simulation_geometrique",envoi_physique=False,coupe_disponible=False,observation_physique=None,
            support_mm=[largeur_mm,hauteur_mm],zone_vierge_declaree=True,origine_reference="coin superieur gauche du papier, non mesure",
            contour_mm=path,taille_mm=SIZE,longueur_mm=60,profondeur=profondeur,pression=pression,vitesse=vitesse,passes=1,
            checklist=CHECKLIST,blocage="Pilote AutoBlade non qualifie; aucune commande USB. La profondeur et la force ne simulent pas la penetration.")
class Witness:
    def __init__(self,clock=time.monotonic):
        self.clock=clock; self.pending=None; self.mock_pending=None
    def prepare(self,**args):
        self.cancel(); p=plan(**args)
        token=secrets.token_urlsafe(18)
        self.pending=(token,self.clock(),p)
        return dict(p,code_apercu=token,confirmation_apercu_requise=True)
    def confirm(self,code_apercu,accord_apercu):
        old=self.pending;self.cancel()
        if not old or not 0<=self.clock()-old[1]<=60 or not secrets.compare_digest(old[0],code_apercu) or accord_apercu is not True:
            raise ValueError("Apercu annule, expire ou non confirme. Repreparer.")
        token=secrets.token_urlsafe(18)
        self.mock_pending=(token,self.clock(),copy.deepcopy(old[2]))
        return dict(old[2],confirmation_apercu=True,code_maquette=token,statut="apercu confirme; aucun mouvement")
    def execute_mock(self,code_maquette,checks,audit=lambda e:None):
        old=self.mock_pending;self.cancel()
        if not old or not 0<=self.clock()-old[1]<=60 or not secrets.compare_digest(old[0],code_maquette):
            raise ValueError("Maquette expiree ou deja consommee. Repreparer.")
        from execution_temoin_mock import run_mock
        return run_mock(old[2],checks,clock=self.clock,audit=audit)
    def cancel(self):self.pending=None;self.mock_pending=None
def installer(m):
    witness=Witness()
    m.cut_witness=witness
    dimensions={k:{"type":"number"} for k in ("largeur_mm","hauteur_mm","x_mm","y_mm")}
    fields=dict(dimensions,profondeur={"type":"integer","minimum":1,"maximum":10},pression={"type":"integer","minimum":1,"maximum":33},vitesse={"type":"integer","minimum":1,"maximum":30},zone_vierge={"type":"boolean"})
    @m.tool("preparer_temoin_decoupe","Preparation purement geometrique (15 mm, une passe). Jamais de mouvement ni coupe.",fields,list(fields))
    def prepare(**args):return witness.prepare(**args)
    @m.tool("confirmer_apercu_decoupe","Confirmer uniquement l'apercu dans la meme session, sans USB ni execution.",{"code_apercu":{"type":"string"},"accord_apercu":{"type":"boolean"}},["code_apercu","accord_apercu"])
    def confirm(**args):return witness.confirm(**args)

    from execution_temoin_mock import PREFLIGHT
    check_fields={k:{"type":"boolean"} for k in PREFLIGHT}
    mock_fields=dict(check_fields,code_maquette={"type":"string"})
    @m.tool("simuler_execution_temoin_decoupe","Maquette synthetique uniquement, apres apercu confirme et declarations. Aucun USB.",mock_fields,list(mock_fields))
    def execute_mock(code_maquette,**checks):
        def audit(event):
            with (m.DATA/"simulation-temoin.jsonl").open("a",encoding="utf-8") as f:
                f.write(json.dumps(event,ensure_ascii=False)+"\n")
        return witness.execute_mock(code_maquette,checks,audit)