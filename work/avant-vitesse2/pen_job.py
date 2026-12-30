"""Restricted Curio 2 FEUTRE executor, based on previously validated USB jobs.
Import is inert; the actual machine link is opened only via explicit factory call.
No blade/engraving, no unknown commands, no untested speed or force.
"""
import math,time,threading,re
from dataclasses import dataclass

ETX=b'\x03'
USB_PATH=r'\\?\USB#VID_0B4D&PID_113D#327901H#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}'
PROFILE=('J1','!1,1','FX1,1','FC0,1,1','FE0,1','FF0,0,1')
# Envelope checked by the existing Hermite USB script, not the entire nominal bed.
MIN_X,MAX_X,MIN_Y,MAX_Y=400,4200,400,5700

class StopRequested(RuntimeError):pass

def make_device():
    from curio import Curio
    from usbprint_transport import USBPrint
    dev=Curio();dev.link=USBPrint(USB_PATH);return dev

@dataclass(frozen=True)
class PenPlan:
    paths:tuple
    box:tuple
    count:int
    rounded_points:int
    skipped_zero:int

def prepare_pen_plan(job):
    from support import validate
    if not job or not job.get('support'):raise ValueError('Préparez le dessin et le support avant tout tracé.')
    if not validate(job,job['support'])['ok']:raise ValueError('Le dessin dépasse les marges du support.')
    paths=[];rounded=0;skipped=0
    s=job['support'];m=s['margin'];xmin=s['ox']+m;ymin=s['oy']+m;xmax=s['ox']+s['width']-m;ymax=s['oy']+s['height']-m
    for block in job['blocs']:
        for p in block['paths']:
            q=[]
            for x,y in p:
                if not all(map(math.isfinite,(x,y))) or not (xmin<=x<=xmax and ymin<=y<=ymax):raise ValueError('Coordonnée hors support.')
                xx,yy=round(x*20),round(y*20)
                if not (MIN_X<=xx<=MAX_X and MIN_Y<=yy<=MAX_Y):raise ValueError('Hors zone USB déjà validée (X 20–210 mm ; Y 20–285 mm). Centrez ou réduisez le motif.')
                if not (xmin<=xx/20<=xmax and ymin<=yy/20<=ymax):raise ValueError('L’arrondi de précision sort des marges.')
                if abs(xx/20-x)>1e-8 or abs(yy/20-y)>1e-8:rounded+=1
                if not q or q[-1]!=(xx,yy):q.append((xx,yy))
            if len(q)<2:skipped+=1;continue # dot not validated as a safe separate pen operation
            paths.append(tuple(q))
    if not paths or len(paths)>6000 or sum(map(len,paths))>250000:raise ValueError('Dessin vide ou trop complexe pour ce pilote.')
    xs,ys=zip(*(q for p in paths for q in p));box=(min(xs),min(ys),max(xs),max(ys))
    return PenPlan(tuple(paths),box,len(paths),rounded,skipped)

class PenRun:
    """One explicitly started session. Stop before any *new* command; physical stop is mandatory for immediate hazard."""
    def __init__(self,factory=make_device,report=lambda *a:None,stop=None,pause=None,sleep=time.sleep,clock=time.monotonic):
        self.factory=factory;self.report=report;self.stop=stop or threading.Event();self.pause=pause or threading.Event();self.sleep=sleep;self.clock=clock;self.dev=None
    def check(self):
        if self.stop.is_set():raise StopRequested('Arrêt demandé. Aucun nouvel ordre envoyé ; vérifier physiquement la machine.')
    def ready(self,expected):
        deadline=self.clock()+35
        while self.clock()<deadline:
            self.check();st=self.dev.status()[0]
            self.check()
            if st=='0':
                pos=self.dev.position()
                if tuple(pos)==tuple(expected):return
            elif st!='1':raise RuntimeError('État machine inattendu : '+st)
            self.sleep(.1)
        raise RuntimeError('Position ou état non confirmé : '+str(expected))
    def write(self,commands,expected=None):
        self.check();payload=ETX.join(c.encode('ascii') for c in commands)+ETX
        if not payload or len(payload)>182:raise ValueError('Bloc USB invalide.')
        n=self.dev.link.write(payload)
        if n is not None and n!=len(payload):raise RuntimeError('Écriture USB incomplète.')
        if expected is not None:self.ready(expected)
    def up(self,x,y):
        self.write([f'M{y},{x}'],(y,x,10))
    def verify(self,origin=True):
        self.check();self.dev.firmware=self.dev._query(b'FG'+ETX)
        if not re.fullmatch(r'CURIO\s*2\s+V[0-9.]+',self.dev.firmware,re.I):raise RuntimeError('Machine Curio 2 non identifiée.')
        self.check()
        if self.dev.status()[0]!='0':raise RuntimeError('Machine pas prête.')
        self.check();pos=tuple(self.dev.position())
        if pos[2]!=10 or (origin and pos[:2]!=(0,0)):raise RuntimeError('Le feutre doit être relevé et le chariot au zéro d’origine.')
        self.check()
        if self.dev._query(b'\x1b\x15').replace(' ','')!='7,0':raise RuntimeError('Feutre ID7 chariot 1 et chariot 2 vide non confirmés.')
    def run(self,plan,confirm_boundary,*,perimeter_only=False):
        if not isinstance(plan,PenPlan) or plan.skipped_zero or not (1<=plan.count==len(plan.paths)<=6000):raise ValueError('Plan invalide ou contient des points isolés.')
        if sum(map(len,plan.paths))>250000 or any(len(p)<2 for p in plan.paths):raise ValueError('Plan trop complexe ou vide.')
        if any(type(x) is not int or type(y) is not int or not(MIN_X<=x<=MAX_X and MIN_Y<=y<=MAX_Y) for p in plan.paths for x,y in p):raise ValueError('Coordonnées hors zone validée.')
        xs,ys=zip(*(q for p in plan.paths for q in p))
        if plan.box!=(min(xs),min(ys),max(xs),max(ys)):raise ValueError('Contour du plan incohérent.')
        completed=0
        try:
            self.check();self.dev=self.factory();self.verify()
            for c in PROFILE:self.write([c])
            a,b,c,d=plan.box
            self.report('phase','Vérification du contour, feutre relevé.')
            for step,(x,y) in enumerate(((a,b),(c,b),(c,d),(a,d),(a,b)),1):
                self.up(x,y)
                if perimeter_only:self.report("progress",(step,5))
            if perimeter_only:
                self.up(0,0)
                self.report("done",0)
                return 0
            self.report('boundary',plan.box)
            if not confirm_boundary():raise StopRequested('Contour non confirmé. Aucun tracé lancé.')
            self.check();self.verify(origin=False)
            self.report('phase','Tracé au feutre (profil validé vitesse 1 / pression 1 / 1 passe).')
            for p in plan.paths:
                self.check()
                if self.pause.is_set():
                    self.report('phase','Pause entre deux traits, feutre relevé.')
                    while self.pause.is_set():self.check();self.sleep(.1)
                    self.report('phase','Reprise.')
                self.up(*p[0])
                for i in range(1,len(p),12):
                    chunk=p[i:i+12];x,y=chunk[-1];self.write([f'D{yy},{xx}' for xx,yy in chunk],(y,x,11))
                self.up(*p[-1]);completed+=1;self.report('progress',(completed,plan.count))
            self.up(0,0);self.report('done',completed);return completed
        finally:
            if self.dev is not None:self.dev.close()
