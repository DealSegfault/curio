"""Contrôles feutre qualifiés. Aucune commande matérielle lors de l'import."""
from datetime import datetime
import os,json,time,uuid

OPERATIONS=("perimetre","essai","travail")
FINAL={"stopped","complete","error","idle","stale"}

def preparer(job,operation):
    from pen_job import prepare_pen_plan
    from support import placement
    if operation not in OPERATIONS:raise ValueError("Opération inconnue")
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
        job=dict(source="Témoin 3 mm • "+str(job["source"]),support=s,blocs=[dict(paths=[path])])
        plan=prepare_pen_plan(job)
    return job,plan

def snapshot(root):
    path=root/"progression-dot.json"
    d=dict(status="idle",completed=0,total=0,elapsed_s=0,eta_s=None,source="",operation="",reason="",updated_local=None,parked=None,stale=False,reprise_automatique=False)
    if not path.exists():return d
    try:
        d.update(json.loads(path.read_text(encoding="utf-8")))
        if d["status"] not in FINAL and not 0<=time.time()-d["date"]<=8:
            d.update(status="stale",stale=True,reason="Signal interrompu. Vérifier la machine avant toute reprise.",parked=None,eta_s=None)
    except (OSError,ValueError,TypeError,KeyError):
        d.update(status="stale",stale=True,reason="Signal indisponible. Vérifier la machine.",parked=None,eta_s=None)
    return d

class Progression:
    def __init__(self,root,job,operation,plan,clock=time.monotonic):
        self.path=root/"progression-dot.json"
        self.clock=clock
        self.start=self.drawing=self.pause=None
        self.paused=0
        self.d=dict(id=uuid.uuid4().hex,source=str(job["source"]),operation=operation,total=5 if operation=="perimetre" else plan.count,
            completed=0,elapsed_s=0,eta_s=None,unite="étapes" if operation=="perimetre" else "traits",status="waiting",
            reason="",parked=None,borne_pas=plan.box,vitesse=1,pression=1,passes=1,observation_physique=None,reprise_automatique=False)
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
        elif key=="progress":self.d.update(completed=value[0])
        elif key=="done":self.d.update(status="complete",completed=self.d["total"],eta_s=0,parked=True)
        elif key=="stopping":self.d.update(status="stopping",eta_s=None)
        elif key in ("error","stopped"):
            self.d.update(status="stopped" if key=="stopped" or self.d["status"]=="stopping" else "error",reason=str(value),eta_s=None)
    def flush(self):
        d=self.d
        now=self.clock()
        if self.start is not None:d.update(elapsed_s=round(now-self.start,1))
        if d["status"]=="running" and self.drawing is not None and d["completed"]:
            d["eta_s"]=round(max(0,now-self.drawing-self.paused)*(d["total"]-d["completed"])/d["completed"],1)
        d.update(date=time.time(),updated_local=datetime.now().astimezone().isoformat(timespec="seconds"))
        tmp=self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d,ensure_ascii=False),encoding="utf8")
        os.replace(tmp,self.path)

def installer(m):
    one={"type":"integer","enum":[1]}
    fields=dict(profil={"type":"string","enum":["papier_feutre"]},pression=one,vitesse=one,passes=one)
    def register(op,label):
        @m.tool("executer_"+op,label+" Après valider_travail, accord local obligatoire. Profil papier_feutre 1/1/1.",fields)
        def lancer(profil="papier_feutre",pression=1,vitesse=1,passes=1):
            if profil!="papier_feutre" or any(type(v)!=int or v!=1 for v in (pression,vitesse,passes)):
                raise ValueError("Profil non validé, feutre sur papier 1/1/1 uniquement")
            return m.panneau_operation(op)
    register("perimetre","Contour rectangulaire du dessin, feutre relevé puis retour à zéro. Aucun tracé.")
    register("essai","Carré témoin centré de 3 mm à dessiner sur une chute du même format. Deux confirmations.")
    register("travail","Dessin complet au feutre sur papier après contour et double confirmation.")
    @m.tool("surveiller_travail","Dernier panneau Dot : progression, incident et temps restant estimé. Aucune reprise automatique.")
    def surveiller():return snapshot(m.ROOT)
