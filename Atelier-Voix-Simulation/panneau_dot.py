"""Panneau local. Aucun mouvement avant accord opérateur."""
import sys,json,time,sqlite3,os
from types import SimpleNamespace
import mcp_curio as m
from pilotage import preparer,Progression,FINAL

def make_reporting_run(base_cls):
    # Observe only positions acknowledged by the existing USB driver.
    class ReportingRun(base_cls):
        def verify(self,origin=True):
            import re
            from pen_job import ETX
            from usb_guard import _at_home
            self.check();self.dev.firmware=self.dev._query(b'FG'+ETX)
            if not re.fullmatch(r'CURIO\s*2\s+V[0-9.]+',self.dev.firmware,re.I):raise RuntimeError('Machine Curio 2 non identifiée.')
            self.check()
            if self.dev.status()[0]!='0':raise RuntimeError('Machine pas prête.')
            self.check();pos=tuple(self.dev.position())
            if pos[2]!=10 or (origin and not _at_home(pos)):raise RuntimeError(f'Le feutre doit être relevé et le chariot au zéro d’origine (position {list(pos)}).')
            self.check()
            if self.dev._query(b'\x1b\x15').replace(' ','')!='7,0':raise RuntimeError('Feutre ID7 chariot 1 et chariot 2 vide non confirmés.')
        def ready(self,expected):
            if tuple(expected)==(0,0,10):
                from usb_guard import _at_home
                deadline=self.clock()+35
                while self.clock()<deadline:
                    self.check();st=self.dev.status()[0]
                    self.check()
                    if st=='0':
                        pos=tuple(self.dev.position())
                        if _at_home(pos):
                            self.report("position",(pos[1],pos[0],pos[2]))
                            return
                    elif st!='1':raise RuntimeError('État machine inattendu : '+st)
                    self.sleep(.1)
                raise RuntimeError('Position ou état non confirmé : '+str(expected))
            super().ready(expected)
            y,x,z=expected
            self.report("position",(x,y,z))
    return ReportingRun

def main():
    import tkinter as tk
    import pen_panel
    from pen_panel import PenPanel
    pen_panel.PenRun=make_reporting_run(pen_panel.PenRun)
    from detection_curio import presence
    if (m.ROOT/"manoeuvre.lock").exists():raise RuntimeError("Atelier désarmé")
    if not m.USB.enabled or not presence()["usb_present"]:raise RuntimeError("USB indisponible")
    raw=json.load(sys.stdin)
    operation=raw.pop("operation_dot","travail")
    job,plan=preparer(raw,operation)
    from contextlib import ExitStack
    from usb_guard import reservation_usb
    lock=ExitStack()
    try:reservation_usb(lock,m.USB.dbpath)
    except Exception:
        lock.close()
        raise
    path=m.DATA/"panneau-dot.json"
    progress=Progression(m.ROOT,job,operation,plan)
    # One immutable geometry snapshot per run, separate from the small live messages.
    a,b,c,d=plan.box
    points=[(a,b),(c,b),(c,d),(a,d),(a,b)]
    paths=([points[:1]]+[points[i-1:i+1] for i in range(1,5)]) if operation=="perimetre" else plan.paths
    trace=m.ROOT/"parcours-dot.json"
    tmp=trace.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(id=progress.d["id"],box=plan.box,paths=paths),separators=(",",":")),encoding="utf8")
    os.replace(tmp,trace)
    progress.flush()
    def log(status):
        try:
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(date=time.time(),etat=status,source=job["source"],operation=operation,traits_prevus=0 if operation=="perimetre" else plan.count,borne_pas=plan.box,observation_physique=None)),encoding="utf8")
            os.replace(tmp,path)
        except OSError:pass
    root=tk.Tk()
    root.title("Dot • Curio 2 • "+{"travail":"Dessin feutre","essai":"Essai sur chute","perimetre":"Contour relevé seul"}[operation])
    released=False
    def event(key,value):
        if key=="start":
            if cancelled():
                return False
            app.busy=True
        progress.event(key,value)
        if key=="boundary":
            if cancelled():panel.stop.set()
            try:progress.flush()
            except OSError:panel.stop.set()
    app=SimpleNamespace(vitesse_feutre=job.get("vitesse_feutre",1),machine=SimpleNamespace(busy=False,connected=False,update_buttons=lambda:None),busy=False,original=job,optimized=None,operation_dot=operation,on_event=event)
    panel=PenPanel(root,app)
    panel.pack(fill="both",expand=True)
    start=time.monotonic()
    stops=[folder/"annuler-panneau" for folder in (m.DATA,m.ROOT)]
    last={path:path.stat().st_mtime_ns if path.exists() else None for path in stops}
    def cancelled():
        return (m.ROOT/"manoeuvre.lock").exists() or any(mark.exists() and mark.stat().st_mtime_ns!=last[mark] for mark in stops)
    def release():
        nonlocal released
        if not released:
            released=True
            try:progress.flush()
            finally:lock.close()
    def close():
        if panel.busy:panel.request_stop()
        else:
            progress.event("stopped","Panneau fermé sans lancement.")
            try:release()
            finally:root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    def tick():
        changed=cancelled()
        if changed or (not panel.busy and time.monotonic()-start>300):
            close()
            if not panel.busy:return
        if progress.d["status"] in FINAL and not panel.busy:
            panel.launch_btn.configure(state="disabled")
            release()
            return
        try:progress.flush()
        except OSError:
            log("Écriture du suivi impossible. Arrêt du panneau demandé.")
            close()
            if not panel.busy:return
        root.after(180,tick)
    log("Panneau ouvert, aucune exécution confirmée")
    panel.status.trace_add("write",lambda *_:log(panel.status.get()))
    tick()
    root.mainloop()
    lock.close()
if __name__=="__main__":main()
