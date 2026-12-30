"""Opt-in existing Curio USB read and raised tiny movement, never cutting."""
import os,time,secrets,threading,uuid,sqlite3
from pathlib import Path
class USBGuard:
 def __init__(self,dbpath,factory=None,enabled=None,clock=time.monotonic):
    self.dbpath=dbpath;self.factory=factory;self.enabled=(os.environ.get("CURIO_USB_OPT_IN")=="1") if enabled is None else enabled;self.clock=clock;self.pending=None;self.lock=threading.Lock()
 def cancel(self):self.pending=None
 def lire(self):
    return self._transport("lecture")
 def essai_releve(self,confirmation):
    if not self.enabled or not confirmation():raise ValueError("Essai annulé")
    return self._transport("micro_deplacement")
 def _transport(self,op):
    if not self.enabled:raise ValueError("USB désarmé")
    # SQLite transaction is an interprocess mutex; no automatic retry.
    c=sqlite3.connect(self.dbpath,timeout=0)
    dev=None
    try:
        c.execute("BEGIN EXCLUSIVE")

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
        if op=="lecture":
           raw=dev._query(b"\x1b\x15").replace(" ","")
           result["outils_bruts"]=raw
           result["feutre_1_et_2_vide"]=raw=="7,0"
           result["deux_vides"]=raw=="0,0"
        if op=="micro_deplacement":
           if status!="0" or tuple(pos)!=(0,0,10) or dev._query(b"\x1b\x15").replace(" ","")!="0,0":raise RuntimeError("Prêt, origine relevée et deux outils vides exigés; aucun déplacement.")
           result["trajet"]=dev.small_move_test(report=lambda *_:None)
           result["coupe"]=None
        return result
    finally:
        if dev is not None:dev.close()
        c.close()
