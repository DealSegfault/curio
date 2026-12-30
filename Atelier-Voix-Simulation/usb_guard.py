"""Opt-in existing Curio USB read and raised tiny movement, never cutting."""
import os,time,secrets,threading,uuid,sqlite3
from pathlib import Path
from contextlib import ExitStack,closing

def reservation_usb(stack,dbpath):
    # The second lease excludes older panels that only know the per-user path.
    paths=[Path(dbpath)]
    if paths[0]==Path(__file__).parent/"usb-exclusive.sqlite":
        local=Path(os.environ["LOCALAPPDATA"])/"AtelierCurioVoix"/"usb-exclusive.sqlite"
        if local!=paths[0]:
            local.parent.mkdir(exist_ok=True)
            paths.append(local)
    for path in paths:
        c=stack.enter_context(closing(sqlite3.connect(path,timeout=0)))
        c.execute("BEGIN EXCLUSIVE")

def _at_home(pos):
    t=tuple(pos)
    return len(t)==3 and all(isinstance(v,int) and not isinstance(v,bool) for v in t) and t[0] in (0,1) and t[1] in (0,1) and t[2]==10

class USBGuard:
 def __init__(self,dbpath,factory=None,enabled=None,clock=time.monotonic):
    self.dbpath=dbpath;self.factory=factory;self.enabled=(os.environ.get("CURIO_USB_OPT_IN")=="1") if enabled is None else enabled;self.clock=clock;self.pending=None;self.lock=threading.Lock()
 def cancel(self):self.pending=None
 def lire(self,apres_lecture=None):
    return self._transport("lecture",apres_lecture=apres_lecture)
 def lire_media(self):
    return self._transport("media_v116")
 def mesurer_a4(self,evenement):
    return self._transport("mesure_a4",evenement)
 def mesurer_support(self,evenement,x_mm,y_mm):
    return self._transport("mesure_support",evenement,extra=(x_mm,y_mm))
 def essai_releve(self,confirmation):
    if not self.enabled or not confirmation():raise ValueError("Essai annulé")
    return self._transport("micro_deplacement")
 def _transport(self,op,evenement=None,apres_lecture=None,extra=None):
    if not self.enabled:raise ValueError("USB désarmé")
    # SQLite transaction is an interprocess mutex; no automatic retry.
    if op in ("micro_deplacement","mesure_a4","mesure_support") and Path(self.dbpath).with_name("manoeuvre.lock").exists():
        raise ValueError("Atelier désarmé. Réarme dans l’Atelier après contrôle physique.")
    leases=ExitStack()
    dev=None
    try:
        reservation_usb(leases,self.dbpath)

        if self.factory is None:
           from pen_job import make_device
           dev=make_device()
        else:dev=self.factory()
        from pen_job import ETX
        import re
        fw=dev._query(b"FG"+ETX)
        if not re.fullmatch(r"CURIO\s*2\s+V[0-9.]+",fw,re.I):raise RuntimeError("Matériel non identifié.")
        dev.firmware=fw
        status=dev.status()[0];pos=dev.position()
        result={"source":"transport USB","firmware":fw,"etat_brut":status,"position_brute":pos,"epaisseur_mm":None,"origine_papier":None}
        if op=="mesure_a4":
           from mesure_a4 import cycle
           return cycle(dev,result,Path(self.dbpath).parent,evenement)
        if op=="mesure_support":
           from mesure_a4 import cycle_support
           return cycle_support(dev,result,Path(self.dbpath).parent,evenement,x_mm=extra[0],y_mm=extra[1])
        if op=="lecture":
           raw=dev._query(b"\x1b\x15").replace(" ","")
           result["outils_bruts"]=raw
           result["feutre_1_et_2_vide"]=raw=="7,0"
           result["deux_vides"]=raw=="0,0"
        if op=="media_v116":
           if fw!="CURIO 2 V1.16":
              raise RuntimeError(f"Lecture média réservée à la Curio 2 V1.16 (firmware détecté : {fw}).")
           if status!="0":
              raise RuntimeError(f"La Curio 2 n’est pas au repos (état brut : {status}).")
           if not _at_home(pos):
              raise RuntimeError(f"Replace le chariot à l’origine relevée (position brute : {list(pos)}).")
           # V1.16: branches de consultation uniquement, sans réessai.
           tp=dev._query(b"TP1"+ETX)
           if not re.fullmatch(r"[+-]?[0-9]{1,6}",tp):raise RuntimeError("Réponse TP1 non reconnue : "+repr(tp[:24]))
           tr=dev._query(b"TR1"+ETX)
           if not re.fullmatch(r"0*[01]",tr):raise RuntimeError("Réponse TR1 non reconnue : "+repr(tr[:24]))
           if dev.status()[0]!="0" or tuple(dev.position())!=tuple(pos):
              raise RuntimeError("État ou position modifié pendant la lecture.")
           raw=dev._query(b"\x1b\x15").replace(" ","")
           result.update(outils_bruts=raw,feutre_1_et_2_vide=raw=="7,0",deux_vides=raw=="0,0")
           result.update(tp1_brut=tp,tr1_brut=tr,mesure_fraiche=False,mouvement_demande=False,
                         maintien_confirme=False,position_finale=pos)
        if op=="micro_deplacement":
           if status!="0" or tuple(pos)!=(0,0,10) or dev._query(b"\x1b\x15").replace(" ","")!="0,0":raise RuntimeError("Prêt, origine relevée et deux outils vides exigés; aucun déplacement.")
           result["trajet"]=dev.small_move_test(report=lambda *_:None)
           result["coupe"]=None
        # Keep the exclusive lease through the read-only follow-up.
        if apres_lecture:
           if dev.status()[0]!=status or tuple(dev.position())!=tuple(pos):
              raise RuntimeError("État ou position modifié pendant la lecture.")
           return apres_lecture(result)
        return result
    finally:
        try:
            if dev is not None:dev.close()
        finally:leases.close()
