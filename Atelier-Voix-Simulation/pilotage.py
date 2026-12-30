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

def preparer(job,operation):
    from pen_job import prepare_pen_plan
    from support import placement
    if operation not in OPERATIONS:raise ValueError("Opération inconnue")
    speed=job.get("vitesse_feutre",1)
    if type(speed)!=int or speed not in (1,2):raise ValueError("Vitesse feutre invalide")
    s=job["support"]
    placement(s["width"],s["height"],s["margin"],s["ox"],s["oy"])
    if s["margin"]<10:raise ValueError("Marge inférieure à 10 mm")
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
        self.d=dict(id=job_id or uuid.uuid4().hex,source=str(job["source"]),operation=operation,total=5 if operation=="perimetre" else plan.count,
            completed=start_completed,elapsed_s=round(self.elapsed_offset,1),eta_s=None,unite="étapes" if operation=="perimetre" else "traits",status="waiting",
            reason="",parked=None,borne_pas=plan.box,vitesse=job.get("vitesse_feutre",1),pression=1,passes=1,observation_physique=None,reprise_automatique=False)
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
            elif value.startswith(("Tracé","Reprise")):
                if self.drawing is None:self.drawing=now
                if self.pause is not None:self.paused+=now-self.pause;self.pause=None
                self.d.update(status="running")
            else:self.d.update(status="boundary")
        elif key=="boundary":self.d.update(status="confirming")
        elif key=="position":
            self.d.update(position_pas=value)
        elif key=="progress":self.d.update(completed=value[0])
        elif key=="done":self.d.update(status="complete",completed=self.d["total"],eta_s=0,parked=True)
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
    one={"type":"integer","enum":[1]}
    fields=dict(profil={"type":"string","enum":["papier_feutre"]},pression=one,vitesse={"type":"integer","enum":[1,2]},passes=one,direct=m.B)
    def register(op,label):
        @m.tool("executer_"+op,label+" Après valider_travail. Feutre papier, vitesse 1 ou 2, pression 1, une passe. Option direct pour lancement depuis l’Atelier web sans fenêtre séparée.",fields)
        def lancer(profil="papier_feutre",pression=1,vitesse=1,passes=1,direct=False):
            if profil!="papier_feutre" or type(vitesse)!=int or vitesse not in (1,2) or any(type(v)!=int or v!=1 for v in (pression,passes)) or type(direct) is not bool:
                raise ValueError("Profil non validé, feutre papier, vitesse 1 ou 2, pression 1, une passe")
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
                     source=state.get("source","Reprise"),
                     elapsed_offset=state.get("elapsed_s",0))
        p=subprocess.Popen([sys.executable,"-B",str(m.ROOT/"panneau_dot.py")],
                           stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        p.stdin.write(json.dumps(payload,default=str).encode());p.stdin.close()
        return dict(processus=p.pid,id=id,operation="travail",depuis_trait=start_idx,total=len(paths),envoi=False)
