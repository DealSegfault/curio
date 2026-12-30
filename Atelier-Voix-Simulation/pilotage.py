"""Contrôles feutre qualifiés. Aucune commande matérielle lors de l'import."""
from datetime import datetime
import os,json,time,uuid

OPERATIONS=("perimetre","essai","travail")
FINAL={"stopped","complete","error","idle","stale"}

def write_status(path,data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
    # A Windows reader can briefly block replacement of the currently displayed status.
    for delay in (.02,.04,.08,.12):
        try:
            os.replace(tmp,path)
            return
        except PermissionError:
            time.sleep(delay)
    os.replace(tmp,path)

def prepare_gravure_plan(job):
    """Plan gravure au pas machine (0,05 mm) sur tout le plateau 0–305 mm, dans les marges du support."""
    import math
    from pen_job import PenPlan
    from support import validate
    if not job or not job.get("support") or not job.get("blocs"):raise ValueError("Préparez le dessin et le support avant toute gravure.")
    if not validate(job,job["support"])["ok"]:raise ValueError("Le dessin dépasse les marges du support.")
    paths=[];rounded=0;skipped=0
    s=job["support"];m=s["margin"];xmin=s["ox"]+m;ymin=s["oy"]+m;xmax=s["ox"]+s["width"]-m;ymax=s["oy"]+s["height"]-m
    for block in job["blocs"]:
        for p in block["paths"]:
            q=[]
            for x,y in p:
                if not all(map(math.isfinite,(x,y))) or not (xmin<=x<=xmax and ymin<=y<=ymax):raise ValueError("Coordonnée hors support.")
                xx,yy=round(x*20),round(y*20)
                if not (0<=xx<=6100 and 0<=yy<=6100):raise ValueError("Bornes de gravure hors plateau (0–305 mm).")
                if not (xmin<=xx/20<=xmax and ymin<=yy/20<=ymax):raise ValueError("L’arrondi de précision sort des marges.")
                if abs(xx/20-x)>1e-8 or abs(yy/20-y)>1e-8:rounded+=1
                if not q or q[-1]!=(xx,yy):q.append((xx,yy))
            if len(q)<2:skipped+=1;continue
            paths.append(tuple(q))
    if not paths or len(paths)>6000 or sum(map(len,paths))>250000:raise ValueError("Dessin vide ou trop complexe pour ce pilote.")
    xs,ys=zip(*(q for p in paths for q in p));box=(min(xs),min(ys),max(xs),max(ys))
    return PenPlan(tuple(paths),box,len(paths),rounded,skipped)

def preparer(job,operation):
    from pen_job import prepare_pen_plan,PenPlan
    from support import placement
    if operation not in OPERATIONS:raise ValueError("Opération inconnue")
    speed=job.get("vitesse_feutre",1)
    pression=job.get("pression",1)
    passes=job.get("passes",1)
    profondeur=job.get("profondeur",0)
    if type(speed)!=int or not (1<=speed<=10):raise ValueError("Vitesse feutre invalide")
    if type(pression)!=int or not (1<=pression<=33):raise ValueError("Pression invalide (1 à 33)")
    if type(passes)!=int or not (1<=passes<=10):raise ValueError("Nombre de passes invalide (1 à 10)")
    if type(profondeur)!=int or not (0<=profondeur<=10):raise ValueError("Profondeur invalide (0 à 10)")
    s=job["support"]
    placement(s["width"],s["height"],s["margin"],s["ox"],s["oy"])
    if s["margin"]<10:raise ValueError("Marge inférieure à 10 mm")
    if job.get("profil_dot")=="plexi_scotch":
        if operation=="perimetre" and not job.get("blocs"):
            bx0,by0,bx1,by1=map(int,job["borne_pas"])
            if not (0<=bx0<=bx1<=6100 and 0<=by0<=by1<=6100 and (bx1>bx0 or by1>by0)):
                raise ValueError("Bornes de gravure hors plateau (0–305 mm).")
            plan=PenPlan(paths=(((bx0,by0),(bx1,by0),(bx1,by1),(bx0,by1),(bx0,by0)),),box=(bx0,by0,bx1,by1),count=1,rounded_points=0,skipped_zero=0)
            return job,plan
        plan=prepare_gravure_plan(job)
        if plan.skipped_zero:raise ValueError("Points isolés après arrondi")
        if operation=="essai":
            x0,y0,x1,y1=plan.box
            if min(x1-x0,y1-y0)<60:raise ValueError("Le témoin de 3 mm ne tient pas dans le motif")
            x=((x0+x1)//2-30)/20
            y=((y0+y1)//2-30)/20
            path=[(x,y),(x+3,y),(x+3,y+3),(x,y+3),(x,y)]
            job=dict(source="Témoin 3 mm • "+str(job["source"]),support=s,profil_dot="plexi_scotch",
                     vitesse_feutre=speed,pression=pression,passes=passes,profondeur=profondeur,blocs=[dict(paths=[path])])
            plan=prepare_gravure_plan(job)
        return job,plan
    if pression!=1 or passes!=1 or profondeur!=0:
        raise ValueError("Réglages pression/passes/profondeur réservés au mode gravure.")
    plan=prepare_pen_plan(job)
    if plan.skipped_zero:raise ValueError("Points isolés après arrondi")
    if operation=="essai":
        # Rectangle de 3 mm centré, à effectuer sur une chute du même format.
        x0,y0,x1,y1=plan.box
        if min(x1-x0,y1-y0)<60:raise ValueError("Le témoin de 3 mm ne tient pas dans le motif")
        x=((x0+x1)//2-30)/20
        y=((y0+y1)//2-30)/20
        path=[(x,y),(x+3,y),(x+3,y+3),(x,y+3),(x,y)]
        job=dict(source="Témoin 3 mm • "+str(job["source"]),support=s,vitesse_feutre=speed,blocs=[dict(paths=[path])])
        plan=prepare_pen_plan(job)
    return job,plan

def snapshot(root):
    path=root/"progression-dot.json"
    d=dict(status="idle",completed=0,total=0,elapsed_s=0,eta_s=None,source="",operation="",reason="",updated_local=None,parked=None,stale=False,resumable=False,reprise_automatique=False)
    if not path.exists():return d
    try:
        d.update(json.loads(path.read_text(encoding="utf-8")))
        if d["status"] not in FINAL and not 0<=time.time()-d["date"]<=8:
            d.update(status="stale",stale=True,reason="Signal interrompu. Vérifier la machine avant toute reprise.",parked=None,eta_s=None)
        d["resumable"]=False
        if d.get("operation")=="travail" and d.get("status") in ("error","stopped","stale"):
            trace_path=root/"parcours-dot.json"
            completed=d.get("completed",0)
            total=d.get("total",0)
            if trace_path.exists() and type(completed) is int and type(total) is int and 0<=completed<total:
                trace=json.loads(trace_path.read_text(encoding="utf-8"))
                paths=trace.get("paths") or []
                if trace.get("id")==d.get("id") and len(paths)==total:
                    d["resumable"]=True
    except (OSError,ValueError,TypeError,KeyError):
        d.update(status="stale",stale=True,reason="Signal indisponible. Vérifier la machine.",parked=None,eta_s=None,resumable=False)
    return d

class Progression:
    def __init__(self,root,job,operation,plan,clock=time.monotonic,*,job_id=None,start_completed=0,elapsed_offset=0):
        self.path=root/"progression-dot.json"
        self.clock=clock
        self.start=self.drawing=self.pause=None
        self.paused=0
        self.start_completed=start_completed
        self.elapsed_offset=float(elapsed_offset or 0)
        self.gravure=job.get("profil_dot")=="plexi_scotch"
        passes=int(job.get("passes",1))
        pression=int(job.get("pression",1))
        profondeur=int(job.get("profondeur",0))
        self.d=dict(id=job_id or uuid.uuid4().hex,source=str(job["source"]),operation=operation,total=5 if operation=="perimetre" else plan.count*passes,
            completed=start_completed,elapsed_s=round(self.elapsed_offset,1),eta_s=None,unite="étapes" if operation=="perimetre" else "traits",status="waiting",
            reason="",parked=None,borne_pas=plan.box,vitesse=job.get("vitesse_feutre",1),pression=pression,passes=passes,profondeur=profondeur,
            vitesse_adaptative=bool(job.get("vitesse_adaptative",False)),
            profil="plexi_scotch" if self.gravure else "papier_feutre",observation_physique=None,reprise_automatique=False)
    def event(self,key,value):
        if self.d["status"] in FINAL:return
        now=self.clock()
        if key=="start":
            self.start=now
            self.d.update(status="checking")
        elif key=="phase":
            if value.startswith("Pause"):
                self.pause=now
                self.d.update(status="paused",eta_s=None)
            elif value.startswith(("Tracé","Gravure","Reprise")):
                if self.drawing is None:self.drawing=now
                if self.pause is not None:self.paused+=now-self.pause;self.pause=None
                self.d.update(status="running")
            else:self.d.update(status="boundary")
        elif key=="boundary":self.d.update(status="confirming")
        elif key=="position":
            self.d.update(position_pas=value)
        elif key=="speed":
            self.d.update(vitesse=int(value))
        elif key=="progress":self.d.update(completed=value[0])
        elif key=="done":
            if self.d["operation"]=="perimetre":
                msg="Périmètre à blanc gravure terminé. Chariot revenu en (0, 0)." if self.gravure else "Contour relevé terminé. Chariot en (0, 0), électrostatique conservée."
                self.d.update(status="complete",completed=self.d["total"],eta_s=0,parked=True,released=False,reason=msg)
            else:
                msg="Gravure terminée : outils 1 et 2 remontés en (0, 0) — mode libre." if self.gravure else "Dessin terminé : outils 1 et 2 remontés en (0, 0), électrostatique désactivée — mode libre."
                self.d.update(status="complete",completed=self.d["total"],eta_s=0,parked=True,released=True,reason=msg)
        elif key=="stopping":self.d.update(status="stopping",eta_s=None)
        elif key in ("error","stopped"):
            self.d.update(status="stopped" if key=="stopped" or self.d["status"]=="stopping" else "error",reason=str(value),eta_s=None)
    def flush(self):
        d=self.d
        now=self.clock()
        if self.start is not None:d.update(elapsed_s=round(self.elapsed_offset+(now-self.start),1))
        done_now=d["completed"]-self.start_completed
        if d["status"]=="running" and self.drawing is not None and done_now>0:
            d["eta_s"]=round(max(0,now-self.drawing-self.paused)*(d["total"]-d["completed"])/done_now,1)
        d.update(date=time.time(),updated_local=datetime.now().astimezone().isoformat(timespec="seconds"))
        write_status(self.path,d)

def installer(m):
    def register(op,label):
        allowed_profils=["papier_feutre","plexi_scotch"]
        op_fields=dict(
            profil={"type":"string","enum":allowed_profils},
            pression={"type":"integer","minimum":1,"maximum":33},
            vitesse={"type":"integer","minimum":1,"maximum":10},
            passes={"type":"integer","minimum":1,"maximum":10},
            profondeur={"type":"integer","minimum":0,"maximum":10},
            vitesse_adaptative=m.B,
            direct=m.B,
        )
        @m.tool("executer_"+op,label+" Après valider_travail. Feutre papier (vitesse 1–10, pression 1, 1 passe) ou gravure plexi (vitesse 1–10, pression 1–33, passes 1–10, profondeur 0–10 où 0 = réglage manuel). Option vitesse_adaptative pour ajuster la vitesse selon longueur/courbure. Option direct pour lancement depuis l’Atelier web.",op_fields)
        def lancer(profil="papier_feutre",pression=1,vitesse=1,passes=1,profondeur=0,vitesse_adaptative=False,direct=False):
            if profil not in allowed_profils or type(vitesse)!=int or not (1<=vitesse<=10) or type(pression)!=int or not (1<=pression<=33) or type(passes)!=int or not (1<=passes<=10) or type(profondeur)!=int or not (0<=profondeur<=10) or type(vitesse_adaptative) is not bool or type(direct) is not bool:
                raise ValueError("Paramètres invalides (vitesse 1–10, pression 1–33, passes 1–10, profondeur 0–10).")
            if profil=="papier_feutre" and (pression!=1 or passes!=1 or profondeur!=0):
                raise ValueError("Profil non validé, feutre papier (ou gravure pour périmètre seul), vitesse 1 à 10, pression 1, une passe")
            if pression!=1 or passes!=1 or profondeur!=0 or vitesse_adaptative:
                return m.panneau_operation(op,vitesse,direct=direct,pression=pression,passes=passes,profondeur=profondeur,vitesse_adaptative=vitesse_adaptative)
            if direct:
                return m.panneau_operation(op,vitesse,direct=True)
            return m.panneau_operation(op) if vitesse==1 else m.panneau_operation(op,vitesse)
    register("perimetre","Contour rectangulaire du dessin, feutre relevé puis retour à zéro. Aucun tracé.")
    register("essai","Carré témoin centré de 3 mm à dessiner sur une chute du même format. Deux confirmations.")
    register("travail","Dessin complet au feutre sur papier après contour et double confirmation.")
    @m.tool("surveiller_travail","Dernier panneau Dot : progression, incident et temps restant estimé. Aucune reprise automatique.")
    def surveiller():return snapshot(m.ROOT)

    @m.tool("clore_suivi_interrompu","Après confirmation physique, vérifie le repos à l’origine en lecture USB et clôt le suivi interrompu. Aucun déplacement.",
            {"id":m.S,"controle_physique":m.B},["id","controle_physique"])
    def clore_suivi(id,controle_physique):
        def incident():
            state=snapshot(m.ROOT)
            if not id or not state["stale"] or state.get("id")!=id:
                raise ValueError("Le suivi interrompu a changé. Vérifie son état dans l’Atelier.")
            return state
        if controle_physique is not True:
            raise ValueError("Contrôle physique obligatoire.")
        incident()
        m.invalider_plan()
        m.USB.cancel()

        def clore(lecture):
            from usb_guard import _at_home
            if lecture["etat_brut"]!="0" or not _at_home(lecture["position_brute"]):
                raise ValueError(f"Repos à l’origine relevée non confirmé (état {lecture['etat_brut']}, position {list(lecture['position_brute'])}).")
            state=incident()
            state.update(status="stopped",stale=False,reason="Suivi interrompu clôturé après contrôle. Vérifie un nouveau plan et son montage.",
                         date=time.time(),updated_local=datetime.now().astimezone().isoformat(timespec="seconds"))
            write_status(m.ROOT/"progression-dot.json",state)
            return {"status":state["status"],"id":id,"mouvement":False}

        return m.USB.lire(apres_lecture=clore)

    @m.tool("reprendre_en_cours","Reprend un dessin feutre interrompu au trait indiqué après relevage sur place. Nécessite parcours-dot.json correspondant et Curio alimentée au même repère.",
            {"id":m.S,"depuis_trait":{"type":"integer","minimum":0}},["id"])
    def reprendre_en_cours(id,depuis_trait=None):
        import subprocess,sys
        from detection_curio import presence
        if (m.ROOT/"manoeuvre.lock").exists():
            raise ValueError("Atelier désarmé. Réarme après contrôle physique.")
        if not m.USB.enabled or not presence()["usb_present"]:
            raise ValueError("USB indisponible.")
        state=snapshot(m.ROOT)
        if not id or state.get("id")!=id or not state.get("resumable") or state.get("operation")!="travail":
            raise ValueError("Ce travail ne peut pas être repris automatiquement.")
        trace=json.loads((m.ROOT/"parcours-dot.json").read_text(encoding="utf-8"))
        paths=trace.get("paths") or []
        start_idx=state["completed"] if depuis_trait is None else depuis_trait
        if type(start_idx) is not int or not (0<=start_idx<len(paths)):
            raise ValueError("Numéro de trait de reprise invalide.")
        m.invalider_plan()
        m.USB.cancel()
        payload=dict(resume_web=True,id=id,start_index=start_idx,
                     vitesse_feutre=state.get("vitesse",1),
                     profil_dot=state.get("profil","papier_feutre"),
                     pression=state.get("pression",1),
                     passes=state.get("passes",1),
                     profondeur=state.get("profondeur",0),
                     vitesse_adaptative=bool(state.get("vitesse_adaptative",False)),
                     source=state.get("source","Reprise"),
                     elapsed_offset=state.get("elapsed_s",0))
        p=subprocess.Popen([sys.executable,"-B",str(m.ROOT/"panneau_dot.py")],
                           stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        p.stdin.write(json.dumps(payload,default=str).encode());p.stdin.close()
        return dict(processus=p.pid,id=id,operation="travail",depuis_trait=start_idx,total=len(paths),envoi=False)

    @m.tool("changer_vitesse","Change la vitesse feutre (1 à 10) au prochain trait, pointe relevée, pendant un travail actif.",
            {"vitesse":{"type":"integer","minimum":1,"maximum":10}},["vitesse"])
    def changer_vitesse(vitesse):
        if type(vitesse) is not int or not (1<=vitesse<=10):
            raise ValueError("Vitesse invalide (1 à 10).")
        st=snapshot(m.ROOT)["status"]
        if st not in ("waiting","checking","boundary","confirming","running","paused"):
            raise ValueError("Aucun travail actif pour changer la vitesse.")
        write_status(m.ROOT/"vitesse-panneau",dict(vitesse=vitesse,ts=time.time()))
        return dict(vitesse=vitesse,appliquer_au_prochain_trait=True)

    @m.tool("mettre_en_pause","Met en pause le travail actif entre deux traits, outil relevé, sans arrêter le processus.")
    def mettre_en_pause():
        st=snapshot(m.ROOT)["status"]
        if st not in ("waiting","checking","boundary","confirming","running","paused"):
            raise ValueError("Aucun travail actif à mettre en pause.")
        write_status(m.ROOT/"pause-panneau",dict(paused=True,ts=time.time()))
        return dict(paused=True,effet_au_prochain_trait=True)

    @m.tool("reprendre_pause","Reprend un travail mis en pause à chaud sans redémarrer le processus.")
    def reprendre_pause():
        st=snapshot(m.ROOT)["status"]
        if st not in ("waiting","checking","boundary","confirming","running","paused"):
            raise ValueError("Aucun travail en pause à reprendre.")
        write_status(m.ROOT/"pause-panneau",dict(paused=False,ts=time.time()))
        return dict(paused=False,reprise_demandee=True)

    @m.tool("liberer_machine","Remonte les outils 1 et 2 tout en haut (H), ramène le chariot en (0, 0), désactive l’électrostatique (TR0,0) et repasse la Curio 2 en mode libre.")
    def liberer_machine():
        from detection_curio import presence
        import panneau_dot
        if not m.USB.enabled or not presence()["usb_present"]:
            raise ValueError("USB indisponible.")
        state=snapshot(m.ROOT)
        if state["status"] not in ("idle","complete","stopped","error","stale"):
            raise ValueError("Un travail est encore actif.")
        m.invalider_plan()
        m.USB.cancel()
        out=panneau_dot.release_machine(root_dir=m.ROOT,dbpath=m.USB.dbpath)
        prog_path=m.ROOT/"progression-dot.json"
        if prog_path.exists():
            state.update(status="idle",stale=False,parked=True,released=True,eta_s=None,
                         position_pas=[out["position_finale"][1],out["position_finale"][0],out["position_finale"][2]],
                         reason="Machine libérée : outils 1 et 2 remontés en (0, 0), électrostatique désactivée — mode libre.",
                         date=time.time(),updated_local=datetime.now().astimezone().isoformat(timespec="seconds"))
            write_status(prog_path,state)
        return out
