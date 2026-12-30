"""Contrôles locaux. Aucune commande machine dans ce module."""
import json, time, secrets, subprocess, sys
from pathlib import Path
from detection_curio import presence

def zone(profil,support_largeur_mm,support_hauteur_mm,ox_mm=0,oy_mm=0,marge_mm=10):
    from support import placement
    from pen_job import MIN_X,MIN_Y,MAX_X,MAX_Y
    if profil not in ("papier_feutre","plexi_scotch"): raise ValueError("Profil inconnu")
    if marge_mm<10: raise ValueError("Minimum atelier 10 mm")
    s=placement(support_largeur_mm,support_hauteur_mm,marge_mm,ox_mm,oy_mm)
    x,y=ox_mm+marge_mm,oy_mm+marge_mm
    r,b=ox_mm+support_largeur_mm-marge_mm,oy_mm+support_hauteur_mm-marge_mm
    pen=profil=="papier_feutre"
    if pen:
        x,y=max(x,MIN_X/20),max(y,MIN_Y/20)
        r,b=min(r,MAX_X/20),min(b,MAX_Y/20)
    else: y+=20
    if r<=x or b<=y: raise ValueError("Zone utile vide")
    return dict(profil=profil,support=s,zone_mm=[x,y,r,b],limite="Enveloppe feutre" if pen else "Support seul, gravure non qualifiée",autorisation=False)

def historique(root,travail=""):
    rows=[]
    for f in sorted(root.glob("*-progression.json")):
        if travail and travail!=f.stem: continue
        d=json.loads(f.read_text(encoding="utf-8-sig"))
        rows.append(dict(travail=f.stem,**{k:d.get(k) for k in ("status","completed","total","parked","reason","updated_local")}))
    if travail and not rows: raise ValueError("Journal inconnu")
    return rows

def installer(m):
    tool,S,N=m.tool,m.S,m.N
    root=m.ROOT.parent
    pending=[]
    def invalidate():pending.clear()
    m.invalider_plan=invalidate
    @tool("diagnostic_machine","Présence Windows uniquement. Pour lecture réelle utiliser identifier_outils.")
    def diagnostic():
        return dict(**m.etat(),usb_autorise=m.USB.enabled,serie_attendue="327901H",outil_actuel=None)
    @tool("identifier_outils","Lecture USB directe sans mouvement ni code.")
    def identifier():
        invalidate()
        return m.operation_usb()
    @tool("calibrer_hauteur","Précontrôle de hauteur. Lecture USB facultative, sans mouvement. Jamais de mesure déduite de Z.",{"lecture_usb":m.B,"surface":{"type":"string","enum":["inconnue","mate","brillante","transparente"]},"plane_et_fixee":m.B,"zone_mate_confirmee":m.B})
    def hauteur(lecture_usb=False,surface="inconnue",plane_et_fixee=False,zone_mate_confirmee=False):
        raisons=[]
        if not plane_et_fixee: raisons.append("Vérifier planéité et fixation")
        if surface=="inconnue": raisons.append("Préciser la surface")
        if surface!="mate" and not zone_mate_confirmee: raisons.append("Vérifier une zone mate pour le capteur optique hors dessin")
        usb=m.operation_usb() if lecture_usb else None
        from usb_guard import _at_home
        if not usb: raisons.append("État machine non vérifié")
        elif usb["etat_brut"]!="0" or not _at_home(usb["position_brute"]): raisons.append("État prêt et origine relevée non confirmés")
        return dict(mesure_mm=None,automatique=False,declaree="epaisseur verifiee" in m.A.checks,
                    controles_restants=raisons,lecture=usb,mouvement=False,autorisation=False,
                    consigne="Vérifier la zone du capteur côté 2 au-dessus du matériau, hors bord. Détection via la touche de la machine ou le flux guidé de Studio. Attendre l’arrêt complet. Une déclaration ne vaut pas mesure numérique.")
    props=dict(profil={"type":"string","enum":["papier_feutre","plexi_scotch"]},support_largeur_mm=N,support_hauteur_mm=N,ox_mm=N,oy_mm=N,marge_mm=N)
    req=list(props)[:3]
    tool("zone_utilisable","Rectangle XY en mm. Origine support ox,oy. Marge 10 minimum, plexi +20 en haut.",props,req)(zone)
    @tool("valider_travail","Place un dessin ou une planche JSON (objets: id,x,y,width,rotation,mirror et ecart en mm). Papier seulement pour le panneau USB. Ne déplace rien.",dict(props,id=S,composition=S,format_sortie={"type":"string","enum":["svg","json"]},vectorisation={"type":"string","enum":["axe","contour"]},largeur_mm=N,miroir=m.B,rotation={"type":"integer","enum":[0,90,180,270]}),req+["id","largeur_mm","miroir","rotation"])
    def valider(id,largeur_mm,miroir,rotation,composition=None,format_sortie=None,vectorisation="axe",**kw):
        from plan import prepare_job
        from support import validate
        from pen_job import prepare_pen_plan
        invalidate()
        m.USB.cancel()
        z=zone(**kw)
        x,y,r,b=z["zone_mm"]
        boxes=[]
        if composition:
            from composition import composer
            job,boxes=composer(m,composition,z,vectorisation)
        else:
            job=prepare_job(m.source(id),width=largeur_mm,mirror=miroir,rotation=rotation,center=((x+r)/2,(y+b)/2),budget=1)
        job["support"]=z["support"]
        v=validate(job,z["support"])
        a,c,d,e=v["bounds"]
        ok=v["ok"] and x<=a<=d<=r and y<=c<=e<=b
        out=dict(**z,mesures=job.get("mesures"),geometrie_ok=ok,bornes_mm=v["bounds"],miroir=miroir,rotation=rotation,envoi=False)
        out["objets"]=boxes
        if format_sortie:
            if not ok:raise ValueError("Hors zone utile")
            from plan import write
            dst=m.artifact("."+format_sortie)
            job["placement"]=v
            write(job,dst)
            if format_sortie=="svg":
                import xml.etree.ElementTree as ET
                ET.register_namespace("","http://www.w3.org/2000/svg")
                tree=ET.parse(dst); node=tree.getroot()
                sw,sh=z["support"]["width"],z["support"]["height"]
                node.attrib.update(width=f"{sw}mm",height=f"{sh}mm",viewBox=f"0 0 {sw} {sh}")
                tree.write(dst,encoding="utf-8",xml_declaration=True)
            out["path"]=str(dst)
            return out
        if ok and z["profil"]=="papier_feutre":
            plan=prepare_pen_plan(job)
            if plan.skipped_zero:
                # Reconstruire uniquement les tracés déjà contrôlés, au pas du pilote.
                out["points_isoles"]=job["points_isoles"]=plan.skipped_zero
                clean=[[(x/20,y/20) for x,y in path] for path in plan.paths]
                job["blocs"]=[dict(nom="Tracé feutre",paths=clean)]
                checked=prepare_pen_plan(job)
                if checked.skipped_zero or checked.paths!=plan.paths:
                    raise ValueError("Échec du contrôle après arrondi")
                plan=checked
            out["vitesses_feutre"]=list(range(1,11))
            import hashlib
            out["empreinte_plan"]=hashlib.sha256(repr(plan.paths).encode()).hexdigest()
            out["traits"]=plan.count
            if m.USB.enabled and presence()["usb_present"]:
                if not boxes:job["source"]=str(m.source(id))
                pending.append(job)
                out.update(panneau_disponible=True)
        elif ok and z["profil"]=="plexi_scotch":
            from pilotage import prepare_gravure_plan
            import hashlib
            plan=prepare_gravure_plan(job)
            if plan.skipped_zero:
                out["points_isoles"]=job["points_isoles"]=plan.skipped_zero
                clean=[[(x/20,y/20) for x,y in path] for path in plan.paths]
                job["blocs"]=[dict(nom="Tracé gravure",paths=clean)]
                checked=prepare_gravure_plan(job)
                if checked.skipped_zero or checked.paths!=plan.paths:
                    raise ValueError("Échec du contrôle après arrondi")
                plan=checked
            out["traits"]=plan.count
            out["empreinte_plan"]=hashlib.sha256(repr(plan.paths).encode()).hexdigest()
            if m.USB.enabled and presence()["usb_present"]:
                job["profil_dot"]="plexi_scotch"
                job["borne_pas"]=list(plan.box)
                if not boxes:job["source"]=str(m.source(id))
                pending.append(job)
                out.update(perimetre_disponible=True,gravure_disponible=True)
        return out
    @tool("ouvrir_panneau_feutre","Ouvre le dernier plan validé. Deux confirmations locales avant contour et tracé.")
    def ouvrir():return panneau_operation('travail')
    def panneau_operation(operation,vitesse=1,direct=False,pression=1,passes=1,profondeur=0,vitesse_adaptative=False):
        if (m.ROOT/"manoeuvre.lock").exists():raise ValueError("Atelier désarmé")
        if not pending: raise ValueError("Revalider le travail")
        job=pending.pop()
        job["vitesse_feutre"]=vitesse
        job["pression"]=pression
        job["passes"]=passes
        job["profondeur"]=profondeur
        job["vitesse_adaptative"]=bool(vitesse_adaptative)
        from pilotage import preparer
        _,plan=preparer(job,operation)
        job=dict(job,operation_dot=operation,direct_web=bool(direct))
        if not m.USB.enabled or not presence()["usb_present"]:raise ValueError("USB indisponible")
        m.USB.cancel()
        p=subprocess.Popen([sys.executable,"-B",str(m.ROOT/"panneau_dot.py")],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        p.stdin.write(json.dumps(job,default=str).encode());p.stdin.close()
        return dict(processus=p.pid,operation=operation,borne_pas=plan.box,envoi=False,validation_locale_requise=not bool(direct))
    m.panneau_operation=panneau_operation
    @tool("rapport_execution","Journaux historiques et dernier panneau Dot. Une progression ne prouve pas le résultat physique.")
    def rapport():
        f=m.DATA/"panneau-dot.json"
        return dict(historique=historique(root),dernier_panneau=json.loads(f.read_text("utf8")) if f.exists() else None,resultat_physique=None)
    @tool("reprendre_travail","Diagnostic de reprise uniquement, identifiant exact de rapport_execution.",{"travail":S},["travail"])
    def reprise(travail):
        if not travail:raise ValueError("Identifiant requis")
        row=historique(root,travail)[0]
        fini=row["status"]=="complete" and row["parked"] is True and row["total"]==row["completed"]
        return dict(journal=row,reprise_automatique=False,action="Ne pas rejouer ce travail terminé" if fini else "Position inconnue. Vérifier les reprises ultérieures, le dernier trait, le support, l’origine et la hauteur avant tout nouveau plan.")
