"""Panneau local. Aucun mouvement avant accord opérateur."""
import sys,json,time,sqlite3,os
from types import SimpleNamespace
import mcp_curio as m
from pilotage import preparer,Progression,FINAL

from contextlib import contextmanager

ES_CONTINUOUS=0x80000000
ES_SYSTEM_REQUIRED=0x00000001
ES_DISPLAY_REQUIRED=0x00000002

def keep_awake():
    if os.name!="nt":return
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED|ES_DISPLAY_REQUIRED)
    except Exception:pass

@contextmanager
def prevent_sleep():
    keep_awake()
    try:yield
    finally:
        if os.name=="nt":
            try:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
            except Exception:pass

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
            self.report("position",(pos[1],pos[0],pos[2]))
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

def _write_trace_and_log(root_dir,data_dir,job,operation,plan,progress):
    a,b,c,d=plan.box
    points=[(a,b),(c,b),(c,d),(a,d),(a,b)]
    paths=([points[:1]]+[points[i-1:i+1] for i in range(1,5)]) if operation=="perimetre" else plan.paths
    trace=root_dir/"parcours-dot.json"
    tmp=trace.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(id=progress.d["id"],box=plan.box,paths=paths),separators=(",",":")),encoding="utf8")
    os.replace(tmp,trace)
    path=data_dir/"panneau-dot.json"
    def log(status):
        try:
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(date=time.time(),etat=status,source=job["source"],operation=operation,traits_prevus=0 if operation=="perimetre" else plan.count,borne_pas=plan.box,observation_physique=None)),encoding="utf8")
            os.replace(tmp,path)
        except OSError:pass
    return log

def run_direct(job,operation,plan,*,factory=None,root_dir=None,data_dir=None,dbpath=None,audit=True):
    """Exécution directe sans fenêtre Tkinter, pilotée par progression-dot.json et annulable via annuler-panneau / manoeuvre.lock."""
    import threading
    from pathlib import Path
    from contextlib import ExitStack
    from pen_job import PenRun,make_device,StopRequested
    from usb_guard import reservation_usb
    root_dir=Path(root_dir) if root_dir is not None else m.ROOT
    data_dir=Path(data_dir) if data_dir is not None else m.DATA
    dbpath=dbpath if dbpath is not None else m.USB.dbpath
    lock=ExitStack()
    try:reservation_usb(lock,dbpath)
    except Exception:
        lock.close()
        raise
    speed=job.get("vitesse_feutre",1)
    progress=Progression(root_dir,job,operation,plan)
    log=_write_trace_and_log(root_dir,data_dir,job,operation,plan,progress)
    stops=[folder/"annuler-panneau" for folder in (data_dir,root_dir)]
    last={p:p.stat().st_mtime_ns if p.exists() else None for p in stops}
    def cancelled():
        return (root_dir/"manoeuvre.lock").exists() or any(mark.exists() and mark.stat().st_mtime_ns!=last[mark] for mark in stops)
    mu=threading.Lock()
    stop=threading.Event()
    pause=threading.Event()
    ReportingRun=make_reporting_run(PenRun)
    agenda=None
    if audit:
        try:import agenda_curio as agenda
        except Exception:agenda=None
    start_stamp=time.monotonic()
    def report(k,v):
        with mu:
            progress.event(k,v)
            if k=="boundary" and cancelled():
                stop.set()
            try:progress.flush()
            except OSError:stop.set()
    def confirm_boundary():
        return not stop.is_set() and not cancelled()
    def work():
        try:
            ReportingRun(factory or make_device,report,stop,pause).run(
                plan,confirm_boundary,perimeter_only=(operation=="perimetre"),speed=speed
            )
        except StopRequested as e:
            with mu:progress.event("stopped",str(e))
        except Exception as e:
            with mu:progress.event("error",str(e))
    try:
        with mu:
            if cancelled():
                progress.event("stopped","Arrêt demandé avant démarrage.")
                progress.flush()
                log("Arrêt demandé avant démarrage.")
                return dict(progress.d)
            progress.event("start",None)
            progress.flush()
        log("Démarrage direct depuis l’Atelier…")
        if agenda is not None:
            try:agenda.trace("Début "+operation,job.get("source","Feutre"),detail=f"Lancement direct web • {plan.count} traits prévus • vitesse {speed} / pression 1 • 1 passe")
            except Exception:pass
        worker=threading.Thread(target=work,daemon=True)
        with prevent_sleep():
            worker.start()
            while worker.is_alive():
                keep_awake()
                if cancelled() and not stop.is_set():
                    with mu:progress.event("stopping",None)
                    stop.set()
                with mu:
                    try:progress.flush()
                    except OSError:
                        stop.set()
                worker.join(.15)
        with mu:
            progress.flush()
            st=progress.d["status"]
            done_count=progress.d["completed"]
            reason=progress.d.get("reason","")
        if st=="complete":
            log(f"Tracé terminé : {done_count} traits." if operation!="perimetre" else "Contour relevé terminé. Retour à zéro, aucun tracé.")
        else:
            log("ARRÊT : "+(reason or st))
        if agenda is not None:
            try:
                elapsed=agenda.duration(time.monotonic()-start_stamp)
                agenda.trace("Fin "+operation if st=="complete" else "Interruption",job.get("source","Feutre"),
                             detail=f"Durée réelle {elapsed} • vitesse {speed} / pression 1 • "+(f"{done_count} traits" if st=="complete" else (reason or st)))
            except Exception:pass
        return dict(progress.d)
    finally:
        lock.close()

def run_resume(resume_req,*,factory=None,root_dir=None,data_dir=None,dbpath=None,audit=True):
    """Reprend un dessin feutre interrompu au trait demandé après relevage sur place (sans glisser la pointe)."""
    import re,threading
    from pathlib import Path
    from contextlib import ExitStack
    from pen_job import PenRun,make_device,StopRequested,PROFILE,ETX
    from usb_guard import reservation_usb
    root_dir=Path(root_dir) if root_dir is not None else m.ROOT
    data_dir=Path(data_dir) if data_dir is not None else m.DATA
    dbpath=dbpath if dbpath is not None else m.USB.dbpath
    trace_path=root_dir/"parcours-dot.json"
    trace=json.loads(trace_path.read_text(encoding="utf-8"))
    job_id=resume_req["id"]
    if trace.get("id")!=job_id:
        raise ValueError("Le parcours enregistré ne correspond pas au travail demandé.")
    paths=[tuple(tuple(pt) for pt in p) for p in trace["paths"]]
    box=tuple(trace["box"])
    start_index=int(resume_req["start_index"])
    speed=int(resume_req.get("vitesse_feutre",1))
    if not (0<=start_index<len(paths)):
        raise ValueError("Numéro de trait de reprise invalide.")
    if speed not in (1,2):
        raise ValueError("Vitesse feutre invalide.")
    source=str(resume_req.get("source","Reprise"))
    elapsed_offset=float(resume_req.get("elapsed_offset",0) or 0)
    lock=ExitStack()
    try:reservation_usb(lock,dbpath)
    except Exception:
        lock.close()
        raise
    progress=Progression(root_dir,dict(source=source,vitesse_feutre=speed),"travail",
                         SimpleNamespace(box=box,count=len(paths)),
                         job_id=job_id,start_completed=start_index,elapsed_offset=elapsed_offset)
    path=data_dir/"panneau-dot.json"
    def log(status):
        try:
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(date=time.time(),etat=status,source=source,operation="travail",traits_prevus=len(paths),borne_pas=box,observation_physique=None)),encoding="utf8")
            os.replace(tmp,path)
        except OSError:pass
    stops=[folder/"annuler-panneau" for folder in (data_dir,root_dir)]
    last={p:p.stat().st_mtime_ns if p.exists() else None for p in stops}
    def cancelled():
        return (root_dir/"manoeuvre.lock").exists() or any(mark.exists() and mark.stat().st_mtime_ns!=last[mark] for mark in stops)
    mu=threading.Lock()
    stop=threading.Event()
    pause=threading.Event()
    ReportingRun=make_reporting_run(PenRun)
    agenda=None
    if audit:
        try:import agenda_curio as agenda
        except Exception:agenda=None
    start_stamp=time.monotonic()
    def report(k,v):
        with mu:
            progress.event(k,v)
            try:progress.flush()
            except OSError:stop.set()
    def work():
        runner=ReportingRun(factory or make_device,report,stop,pause)
        try:
            runner.check()
            runner.dev=runner.factory()
            runner.check()
            runner.dev.firmware=runner.dev._query(b"FG"+ETX)
            if not re.fullmatch(r"CURIO\s*2\s+V[0-9.]+",runner.dev.firmware,re.I):
                raise RuntimeError("Machine Curio 2 non identifiée.")
            runner.check()
            if runner.dev.status()[0]!="0":
                raise RuntimeError("Machine pas prête.")
            runner.check()
            if runner.dev._query(b"\x1b\x15").replace(" ","")!="7,0":
                raise RuntimeError("Feutre ID7 chariot 1 et chariot 2 vide non confirmés.")
            cur_y,cur_x,cur_z=tuple(runner.dev.position())
            report("position",(cur_x,cur_y,cur_z))
            # Relevage sur place avant tout déplacement XY pour éviter toute trace parasite.
            if cur_z!=10:
                runner.write([f"M{cur_y},{cur_x}"])
                deadline=runner.clock()+35
                while runner.clock()<deadline:
                    runner.check()
                    st=runner.dev.status()[0]
                    runner.check()
                    if st=="0":
                        p=tuple(runner.dev.position())
                        if p[2]==10 and abs(p[0]-cur_y)<=1 and abs(p[1]-cur_x)<=1:
                            report("position",(p[1],p[0],p[2]))
                            break
                    elif st!="1":
                        raise RuntimeError("État machine inattendu : "+st)
                    runner.sleep(.1)
                else:
                    raise RuntimeError("Relevage sur place non confirmé.")
            for c in PROFILE:
                runner.write(["!2,1" if speed==2 and c=="!1,1" else c])
            report("phase",f"Reprise du tracé au trait {start_index+1} / {len(paths)} (vitesse {speed} / pression 1 / 1 passe).")
            for idx,pts in enumerate(paths[start_index:],start_index+1):
                runner.check()
                if pause.is_set():
                    report("phase","Pause entre deux traits, feutre relevé.")
                    while pause.is_set():runner.check();runner.sleep(.1)
                    report("phase","Reprise.")
                runner.up(*pts[0])
                for i in range(1,len(pts),12):
                    chunk=pts[i:i+12]
                    x,y=chunk[-1]
                    runner.write([f"D{yy},{xx}" for xx,yy in chunk],(y,x,11))
                runner.up(*pts[-1])
                report("progress",(idx,len(paths)))
            runner.up(0,0)
            report("done",len(paths))
        except StopRequested as e:
            with mu:progress.event("stopped",str(e))
        except Exception as e:
            with mu:progress.event("error",str(e))
        finally:
            if runner.dev is not None:runner.dev.close()
    try:
        with mu:
            if cancelled():
                progress.event("stopped","Arrêt demandé avant reprise.")
                progress.flush()
                log("Arrêt demandé avant reprise.")
                return dict(progress.d)
            progress.event("start",None)
            progress.flush()
        log(f"Reprise demandée au trait {start_index+1} / {len(paths)}…")
        if agenda is not None:
            try:agenda.trace("Reprise travail",source,detail=f"Reprise au trait {start_index+1} / {len(paths)} • vitesse {speed} / pression 1 • 1 passe")
            except Exception:pass
        worker=threading.Thread(target=work,daemon=True)
        with prevent_sleep():
            worker.start()
            while worker.is_alive():
                keep_awake()
                if cancelled() and not stop.is_set():
                    with mu:progress.event("stopping",None)
                    stop.set()
                with mu:
                    try:progress.flush()
                    except OSError:
                        stop.set()
                worker.join(.15)
        with mu:
            progress.flush()
            st=progress.d["status"]
            done_count=progress.d["completed"]
            reason=progress.d.get("reason","")
        if st=="complete":
            log(f"Tracé terminé : {done_count} traits.")
        else:
            log("ARRÊT : "+(reason or st))
        if agenda is not None:
            try:
                elapsed=agenda.duration(time.monotonic()-start_stamp)
                agenda.trace("Fin travail" if st=="complete" else "Interruption",source,
                             detail=f"Reprise durée {elapsed} • vitesse {speed} / pression 1 • "+(f"{done_count} traits" if st=="complete" else (reason or st)))
            except Exception:pass
        return dict(progress.d)
    finally:
        lock.close()

def main():
    from detection_curio import presence
    if (m.ROOT/"manoeuvre.lock").exists():raise RuntimeError("Atelier désarmé")
    if not m.USB.enabled or not presence()["usb_present"]:raise RuntimeError("USB indisponible")
    raw=json.load(sys.stdin)
    if raw.get("resume_web"):
        run_resume(raw)
        return
    direct=bool(raw.pop("direct_web",False))
    operation=raw.pop("operation_dot","travail")
    job,plan=preparer(raw,operation)
    if direct:
        run_direct(job,operation,plan)
        return
    import tkinter as tk
    import pen_panel
    from pen_panel import PenPanel
    pen_panel.PenRun=make_reporting_run(pen_panel.PenRun)
    from contextlib import ExitStack
    from usb_guard import reservation_usb
    lock=ExitStack()
    try:reservation_usb(lock,m.USB.dbpath)
    except Exception:
        lock.close()
        raise
    progress=Progression(m.ROOT,job,operation,plan)
    log=_write_trace_and_log(m.ROOT,m.DATA,job,operation,plan,progress)
    progress.flush()
    root=tk.Tk()
    root.title("Dot • Curio 2 • "+{"travail":"Dessin feutre","essai":"Essai sur chute","perimetre":"Contour relevé seul"}[operation])
    released=False
    def _clear_topmost(win):
        try:win.attributes("-topmost",False)
        except tk.TclError:pass
    def bring_to_front(win):
        try:
            win.update_idletasks()
            win.deiconify()
            win.lift()
            win.attributes("-topmost",True)
            win.focus_force()
            win.after(1500,lambda:_clear_topmost(win))
        except tk.TclError:pass
    def event(key,value):
        if key=="start":
            if cancelled():
                return False
            app.busy=True
        progress.event(key,value)
        if key=="boundary":
            root.after(0,lambda:bring_to_front(root))
            if cancelled():panel.stop.set()
            try:progress.flush()
            except OSError:panel.stop.set()
    app=SimpleNamespace(vitesse_feutre=job.get("vitesse_feutre",1),machine=SimpleNamespace(busy=False,connected=False,update_buttons=lambda:None),busy=False,original=job,optimized=None,operation_dot=operation,on_event=event)
    panel=PenPanel(root,app)
    panel.pack(fill="both",expand=True)
    bring_to_front(root)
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
        if panel.busy:keep_awake()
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
