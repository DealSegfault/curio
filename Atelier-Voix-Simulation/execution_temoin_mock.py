"""Witness execution model. Synthetic device only; no real adapter or raw USB."""
import math,time,copy,uuid
from dataclasses import dataclass
PREFLIGHT=("operateur_present","outil_verrouille","support_immobile","hauteur_verifiee","origine_verifiee","zone_libre")
class StopSimulation(Exception):pass
@dataclass(frozen=True)
class Position:
    x:float
    y:float
    leve:bool
    date:float
    source:str="synthetique"
class MockCut:
    """Synthetic acknowledgement, not hardware. Fixed origin in the model."""
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.x=self.y=0;self.leve=True;self.fault=None;self.calls=[];self.profile=None
    def read(self):
        if self.fault=="read":raise RuntimeError("Lecture synthetique indisponible")
        t=self.clock()-10 if self.fault=="stale" else self.clock()
        return Position(self.x+(2 if self.fault=="offset" else 0),self.y,self.leve,t)
    def configure(self,profile):self.profile=copy.deepcopy(profile);self.calls.append("configure")
    def move(self,x,y,leve):
        self.calls.append(("move",x,y,leve))
        if self.fault=="move":raise RuntimeError("Erreur synthetique pendant le mouvement")
        self.x=x;self.y=y;self.leve=leve
        return True
    def stop(self):
        self.calls.append("stop")
        if self.fault=="stop":raise RuntimeError("Arret synthetique en erreur")
        # No movement or assumption of parking on failure.
def run_mock(plan,checks,fixture=None,stop_requested=lambda:False,clock=time.monotonic,audit=lambda e:None):
    """Synchronous model with one-shot management in Witness; never use a real device."""
    if type(checks) is not dict or set(checks)!=set(PREFLIGHT) or any(v is not True for v in checks.values()):
        raise ValueError("Toutes les declarations de precontrole sont requises pour la maquette.")
    if fixture is not None and type(fixture) is not MockCut:raise ValueError("Maquette synthetique uniquement.")
    mock=fixture or MockCut(clock)
    run_id=uuid.uuid4().hex;events=[];last_position=None
    def event(stage,**data):
        e=dict(id=run_id,etape=stage,source="maquette synthetique",envoi_physique=False,**data)
        audit(e);events.append(e)
    def check_stop():
        if stop_requested():raise StopSimulation("Arret demande dans la maquette")
    def fresh(expected):
        nonlocal last_position
        check_stop();s=mock.read()
        if s.source!="synthetique" or not math.isfinite(s.date) or not 0<=clock()-s.date<=1:
            raise RuntimeError("Position synthetique perimee ou inconnue")
        if (s.x,s.y,s.leve)!=expected:raise RuntimeError("Ecart entre position attendue et synthetique")
        last_position=[s.x,s.y,s.leve]
        event("position_synthetique",position=last_position)
    def step(x,y,leve):
        check_stop();event("ordre_synthetique",position=[x,y,leve])
        if mock.move(x,y,leve) is not True:raise RuntimeError("Ordre synthetique non acquitte")
        event("acquittement_synthetique")
        fresh((x,y,leve))
    profile={k:plan[k] for k in ("profondeur","pression","vitesse","passes")}
    event("precontrole_declare",declarations=checks,profil=profile,contour_mm=plan["contour_mm"])
    status="erreur";reason=None;origin_confirmed=False
    try:
        fresh((0,0,True))
        check_stop();mock.configure(profile);event("profil_synthetique",profil=profile)
        path=plan["contour_mm"];x,y=path[0]
        step(x,y,True)
        step(x,y,False)
        for u,v in path[1:]:step(u,v,False)
        step(x,y,True);step(0,0,True)
        origin_confirmed=True;status="simulation_terminee"
    except Exception as exc:
        status="arretee" if isinstance(exc,StopSimulation) else "erreur"
        reason=str(exc)
        try:
            mock.stop()
            event("arret_synthetique")
        except Exception as stop_exc:
            reason+="; arret non confirme: "+str(stop_exc)
        # Position must be re-established independently after failure; no automatic park/replay.
        last_position=None
    event(status,raison=reason,origine_synthetique_confirmee=origin_confirmed,reprise_automatique=False)
    return dict(id=run_id,statut=status,raison=reason,source="maquette synthetique",envoi_physique=False,
                coupe_disponible=False,observation_physique=None,origine_synthetique_confirmee=origin_confirmed,
                position_synthetique=last_position,reprise_automatique=False,evenements=events,
                prochaine_action="Nouvelle preparation et precontrole requis; aucun rejeu.")
