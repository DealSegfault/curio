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

def finish_and_release(runner,*,disable_electrostatic=True,deselect=True):
    """Remonte la pointe en (0, 0), désélectionne l’outil (J0), remonte les outils 1 et 2 et ramène le chariot (H), puis coupe l’électrostatique (TR0,0 sur V1.16)."""
    from pen_job import ETX
    runner.up(0,0)
    if deselect:runner.write(["J0"])
    runner.write(["H"])
    runner.ready((0,0,10))
    tr_val=None
    if disable_electrostatic and getattr(runner.dev,"firmware","")=="CURIO 2 V1.16":
        try:
            runner.write(["TR0,0"])
            deadline=runner.clock()+10
            while runner.clock()<deadline:
                runner.check()
                if runner.dev.status()[0]=="0":
                    break
                runner.sleep(.1)
            tr_val=runner.dev._query(b"TR1"+ETX)
        except Exception:
            tr_val=None
    return tr_val

def release_machine(*,factory=None,root_dir=None,dbpath=None):
    """Libère la Curio 2 au repos : (0,0,10), J0, H (outils 1 et 2 remontés en haut + chariot), désactivation électrostatique TR0,0 (V1.16) — mode libre."""
    import re
    from pathlib import Path
    from contextlib import ExitStack
    from pen_job import PenRun,make_device,ETX
    from usb_guard import reservation_usb
    root_dir=Path(root_dir) if root_dir is not None else m.ROOT
    dbpath=dbpath if dbpath is not None else m.USB.dbpath
    lock=ExitStack()
    try:reservation_usb(lock,dbpath)
    except Exception:
        lock.close()
        raise
    ReportingRun=make_reporting_run(PenRun)
    runner=ReportingRun(factory or make_device)
    try:
        runner.dev=runner.factory()
        runner.dev.firmware=runner.dev._query(b"FG"+ETX)
        if not re.fullmatch(r"CURIO\s*2\s+V[0-9.]+",runner.dev.firmware,re.I):
            raise RuntimeError("Machine Curio 2 non identifiée.")
        if runner.dev.status()[0]!="0":
            raise RuntimeError("Machine pas prête.")
        tr_val=finish_and_release(runner,disable_electrostatic=True)
        end_pos=tuple(runner.dev.position())
        return dict(
            position_finale=list(end_pos),
            tr1_brut=tr_val,
            electrostatique_active=(tr_val.lstrip("0")=="1") if isinstance(tr_val,str) else None,
            outils_remontes=[1,2],
            mode_libre=True,
        )
    finally:
        try:
            if runner.dev is not None:runner.dev.close()
        finally:
            lock.close()

def make_pause_watcher(root_dir):
    """Lit les demandes de pause/reprise à chaud via root_dir/pause-panneau (appliquées entre deux traits)."""
    path=root_dir/"pause-panneau"
    try:path.unlink(missing_ok=True)
    except OSError:pass
    state={"mtime":None}
    def next_pause():
        try:
            if not path.exists():return None
            mt=path.stat().st_mtime_ns
            if mt==state["mtime"]:return None
            state["mtime"]=mt
            data=json.loads(path.read_text(encoding="utf-8"))
            if "paused" in data:
                return bool(data["paused"])
        except (OSError,ValueError,TypeError):
            pass
        return None
    return next_pause

def make_speed_watcher(root_dir,initial_speed):
    """Lit les changements de vitesse demandés via root_dir/vitesse-panneau (appliqués entre deux traits)."""
    path=root_dir/"vitesse-panneau"
    state={"mtime":path.stat().st_mtime_ns if path.exists() else None,"speed":int(initial_speed)}
    def next_speed():
        try:
            if not path.exists():return None
            mt=path.stat().st_mtime_ns
            if mt==state["mtime"]:return None
            state["mtime"]=mt
            data=json.loads(path.read_text(encoding="utf-8"))
            v=data.get("vitesse")
            if type(v) is int and 1<=v<=10 and v!=state["speed"]:
                state["speed"]=v
                return v
        except (OSError,ValueError,TypeError):
            pass
        return None
    return next_speed

def _stroke_length_steps(path):
    """Longueur totale d’un trait en pas machine (20 pas/mm)."""
    import math
    if not path or len(path)<2:return 0.0
    return sum(math.hypot(path[i][0]-path[i-1][0],path[i][1]-path[i-1][1]) for i in range(1,len(path)))

def adaptive_speed_for_path(path,base_speed):
    """Adapte la vitesse (1..10) autour de base_speed selon longueur et virages serrés."""
    import math
    b=max(1,min(10,int(base_speed)))
    if not path or len(path)<2:return b
    length_steps=0.0
    sharp_turns=0
    prev_dx=prev_dy=prev_len=0.0
    for i in range(1,len(path)):
        dx=path[i][0]-path[i-1][0]
        dy=path[i][1]-path[i-1][1]
        seg=math.hypot(dx,dy)
        if seg<=0:continue
        length_steps+=seg
        if prev_len>0:
            cos_a=(prev_dx*dx+prev_dy*dy)/(prev_len*seg)
            if cos_a<0.819: # > ~35 deg
                sharp_turns+=1
        prev_dx,prev_dy,prev_len=dx,dy,seg
    length_mm=length_steps/20.0
    avg_seg_mm=length_mm/max(1,len(path)-1)
    if length_mm<4.0 or avg_seg_mm<0.8 or (sharp_turns>=2 and length_mm<15.0):
        return max(1,min(b,b-2))
    if length_mm>=20.0 and sharp_turns==0:
        return min(10,b+2)
    return b

def make_reporting_run(base_cls):
    # Observe only positions acknowledged by the existing USB driver.
    class ReportingRun(base_cls):
        def verify(self,origin=True,require_pen=True):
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
            if require_pen and self.dev._query(b'\x1b\x15').replace(' ','')!='7,0':raise RuntimeError('Feutre ID7 chariot 1 et chariot 2 vide non confirmés.')
            self.report("position",(pos[1],pos[0],pos[2]))
        def ready(self,expected):
            from usb_guard import _at_home
            exp=tuple(expected)
            is_home=(exp==(0,0,10))
            deadline=self.clock()+35
            while self.clock()<deadline:
                self.check();st=self.dev.status()[0]
                self.check()
                if st=='0':
                    pos=tuple(self.dev.position())
                    if (is_home and _at_home(pos)) or (not is_home and pos==exp):
                        self.report("position",(pos[1],pos[0],pos[2]))
                        return
                elif st!='1':raise RuntimeError('État machine inattendu : '+st)
                self.sleep(.02)
            raise RuntimeError('Position ou état non confirmé : '+str(expected))
        def run(self,plan,confirm_boundary,*,perimeter_only=False,speed=1,next_speed=None,gravure=False,pressure=1,passes=1,depth=0,adaptive_speed=False):
            from pen_job import PenPlan,PROFILE,MIN_X,MAX_X,MIN_Y,MAX_Y,StopRequested
            if type(speed)!=int or not (1<=speed<=10):raise ValueError("Vitesse feutre invalide")
            if type(pressure)!=int or not (1<=pressure<=33):raise ValueError("Pression invalide (1 à 33)")
            if type(passes)!=int or not (1<=passes<=10):raise ValueError("Nombre de passes invalide (1 à 10)")
            if type(depth)!=int or not (0<=depth<=10):raise ValueError("Profondeur invalide (0 à 10)")
            adaptive=bool(adaptive_speed)
            if not isinstance(plan,PenPlan) or plan.skipped_zero or not (1<=plan.count==len(plan.paths)<=6000):raise ValueError('Plan invalide ou contient des points isolés.')
            if sum(map(len,plan.paths))>250000 or any(len(p)<2 for p in plan.paths):raise ValueError('Plan trop complexe ou vide.')
            if gravure:
                if any(type(x) is not int or type(y) is not int or not(0<=x<=6100 and 0<=y<=6100) for p in plan.paths for x,y in p):raise ValueError('Coordonnées hors plateau (0–305 mm).')
            else:
                if pressure!=1 or passes!=1 or depth!=0:raise ValueError('Réglages pression/passes/profondeur réservés au mode gravure.')
                if any(type(x) is not int or type(y) is not int or not(MIN_X<=x<=MAX_X and MIN_Y<=y<=MAX_Y) for p in plan.paths for x,y in p):raise ValueError('Coordonnées hors zone validée.')
            xs,ys=zip(*(q for p in plan.paths for q in p))
            if plan.box!=(min(xs),min(ys),max(xs),max(ys)):raise ValueError('Contour du plan incohérent.')
            completed=0
            try:
                self.check();self.dev=self.factory();self.verify(require_pen=not gravure)
                if gravure:
                    # Contour relevé / périmètre à blanc gravure : aucun J ni TF/TQ avant la confirmation.
                    # H remonte les outils 1 ET 2 en butée haute (Z=0) avant tout déplacement,
                    # puis chaque M est confirmé à Z=10 (outil relevé) : la lame ne peut pas toucher.
                    self.write(["H"]);self.ready((0,0,10))
                else:
                    for c in PROFILE:self.write([f"!{speed},1" if c=="!1,1" else c])
                a,b,c,d=plan.box
                self.report('phase','Périmètre à blanc gravure, chariot relevé.' if gravure else 'Vérification du contour, feutre relevé.')
                for step,(x,y) in enumerate(((a,b),(c,b),(c,d),(a,d),(a,b)),1):
                    self.up(x,y)
                    if perimeter_only:self.report("progress",(step,5))
                if perimeter_only:
                    finish_and_release(self,disable_electrostatic=False,deselect=not gravure)
                    self.report("done",0)
                    return 0
                self.report('boundary',plan.box)
                if not confirm_boundary():raise StopRequested('Contour non confirmé. Aucun tracé lancé.')
                self.check();self.verify(origin=False,require_pen=not gravure)
                if gravure:
                    self.write(["J1"])
                    if depth>0:self.write([f"TF{depth},1"])
                    self.write([f"!{speed},1"])
                    self.write([f"FX{pressure},1"])
                    self.write(["FC0,1,1"])
                    self.write(["FE0,1"])
                    self.write(["FF0,0,1"])
                base_speed=speed
                cur_speed=speed
                total_steps=plan.count*passes if gravure else plan.count
                num_passes=passes if gravure else 1
                last_pt=None
                short_streak=0
                pause_label='Pause entre deux traits, lame relevée.' if gravure else 'Pause entre deux traits, feutre relevé.'
                for pass_idx in range(1,num_passes+1):
                    if gravure:
                        self.report('phase',f'Gravure (passe {pass_idx}/{passes} · vitesse {cur_speed} · pression {pressure}'+(f' · profondeur {depth}' if depth else ' · profondeur manuelle')+(' · adaptative' if adaptive else '')+').')
                    else:
                        self.report('phase',f'Tracé au feutre (vitesse {cur_speed} / pression 1 / 1 passe'+(' · adaptative' if adaptive else '')+').')
                    for p in plan.paths:
                        self.check()
                        if self.pause.is_set():
                            if last_pt is not None:
                                self.up(*last_pt);last_pt=None;short_streak=0
                            self.report('phase',pause_label)
                            while self.pause.is_set():self.check();self.sleep(.1)
                            self.report('phase','Reprise.')
                        ns=next_speed() if next_speed else None
                        if ns is not None:
                            base_speed=ns
                            if not adaptive and ns!=cur_speed:
                                self.write([f'!{ns},1'])
                                cur_speed=ns
                                self.report('speed',ns)
                        if adaptive:
                            target_speed=adaptive_speed_for_path(p,base_speed)
                            if target_speed!=cur_speed:
                                self.write([f'!{target_speed},1'])
                                cur_speed=target_speed
                                self.report('speed',target_speed)
                        # self.up(*p[0]) relève déjà l’outil avant le déplacement depuis last_pt.
                        self.up(*p[0])
                        chunks=[p[i:i+12] for i in range(1,len(p),12)]
                        is_last_stroke=(completed+1==total_steps)
                        is_short=(len(chunks)==1 and _stroke_length_steps(p)<100)
                        for ci,chunk in enumerate(chunks):
                            x,y=chunk[-1]
                            if is_short:
                                sync=(short_streak>=3) or is_last_stroke
                                if sync:
                                    short_streak=0
                                else:
                                    short_streak+=1
                            else:
                                sync=(ci%4==3) or (ci==len(chunks)-1)
                                short_streak=0
                            self.write([f'D{yy},{xx}' for xx,yy in chunk],(y,x,11) if sync else None)
                            if not sync:
                                self.report("position",(x,y,11))
                        last_pt=p[-1]
                        completed+=1
                        self.report('progress',(completed,total_steps))
                finish_and_release(self,disable_electrostatic=not gravure);self.report('done',completed);return completed
            finally:
                if self.dev is not None:self.dev.close()
    return ReportingRun

def _write_trace_and_log(root_dir,data_dir,job,operation,plan,progress):
    a,b,c,d=plan.box
    passes=int(job.get("passes",1))
    points=[(a,b),(c,b),(c,d),(a,d),(a,b)]
    paths=([points[:1]]+[points[i-1:i+1] for i in range(1,5)]) if operation=="perimetre" else list(plan.paths)*passes
    trace=root_dir/"parcours-dot.json"
    tmp=trace.with_suffix(".tmp")
    meta=dict(
        id=progress.d["id"],
        box=plan.box,
        paths=paths,
        profil=job.get("profil_dot","papier_feutre"),
        pression=int(job.get("pression",1)),
        passes=passes,
        profondeur=int(job.get("profondeur",0)),
        vitesse_adaptative=bool(job.get("vitesse_adaptative",False)),
    )
    tmp.write_text(json.dumps(meta,separators=(",",":")),encoding="utf8")
    os.replace(tmp,trace)
    path=data_dir/"panneau-dot.json"
    def log(status):
        try:
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(date=time.time(),etat=status,source=job["source"],operation=operation,traits_prevus=0 if operation=="perimetre" else plan.count*passes,borne_pas=plan.box,observation_physique=None)),encoding="utf8")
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
    speed=int(job.get("vitesse_feutre",1))
    pressure=int(job.get("pression",1))
    passes=int(job.get("passes",1))
    depth=int(job.get("profondeur",0))
    adaptive_speed=bool(job.get("vitesse_adaptative",False))
    next_speed=make_speed_watcher(root_dir,speed)
    next_pause=make_pause_watcher(root_dir)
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
    gravure=(job.get("profil_dot")=="plexi_scotch")
    def work():
        try:
            ReportingRun(factory or make_device,report,stop,pause).run(
                plan,confirm_boundary,perimeter_only=(operation=="perimetre"),speed=speed,next_speed=next_speed,gravure=gravure,
                pressure=pressure,passes=passes,depth=depth,adaptive_speed=adaptive_speed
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
            desc=f"vitesse {speed} / pression {pressure} • {passes} passe(s)"+(f" • profondeur {depth}" if depth else " • prof. manuelle" if gravure else "")
            try:agenda.trace("Début "+operation,job.get("source","Gravure" if gravure else "Feutre"),detail=f"Lancement direct web • {plan.count*passes} traits prévus • {desc}")
            except Exception:pass
        worker=threading.Thread(target=work,daemon=True)
        with prevent_sleep():
            worker.start()
            while worker.is_alive():
                keep_awake()
                np=next_pause()
                if np is True and not pause.is_set():
                    pause.set()
                elif np is False and pause.is_set():
                    pause.clear()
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
                desc=f"vitesse {speed} / pression {pressure} • {passes} passe(s)"+(f" • profondeur {depth}" if depth else "")
                agenda.trace("Fin "+operation if st=="complete" else "Interruption",job.get("source","Gravure" if gravure else "Feutre"),
                             detail=f"Durée réelle {elapsed} • {desc} • "+(f"{done_count} traits" if st=="complete" else (reason or st)))
            except Exception:pass
        return dict(progress.d)
    finally:
        try:(root_dir/"pause-panneau").unlink(missing_ok=True)
        except OSError:pass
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
    profil_dot=resume_req.get("profil_dot") or trace.get("profil") or "papier_feutre"
    gravure=(profil_dot=="plexi_scotch")
    pressure=int(resume_req.get("pression",trace.get("pression",1)))
    passes=int(resume_req.get("passes",trace.get("passes",1)))
    depth=int(resume_req.get("profondeur",trace.get("profondeur",0)))
    adaptive_speed=bool(resume_req.get("vitesse_adaptative",trace.get("vitesse_adaptative",False)))
    if not (0<=start_index<len(paths)):
        raise ValueError("Numéro de trait de reprise invalide.")
    if not (1<=speed<=10):
        raise ValueError("Vitesse feutre invalide.")
    if not (1<=pressure<=33):
        raise ValueError("Pression invalide (1 à 33).")
    if not (1<=passes<=10):
        raise ValueError("Nombre de passes invalide (1 à 10).")
    if not (0<=depth<=10):
        raise ValueError("Profondeur invalide (0 à 10).")
    if not gravure and (pressure!=1 or depth!=0):
        raise ValueError("Réglages pression/profondeur réservés au mode gravure.")
    next_speed=make_speed_watcher(root_dir,speed)
    next_pause=make_pause_watcher(root_dir)
    source=str(resume_req.get("source","Reprise"))
    elapsed_offset=float(resume_req.get("elapsed_offset",0) or 0)
    lock=ExitStack()
    try:reservation_usb(lock,dbpath)
    except Exception:
        lock.close()
        raise
    # En reprise, paths contient déjà toutes les passes : on passe passes=1 à Progression
    # pour ne pas multiplier len(paths) une seconde fois, tout en conservant le nombre affiché.
    prog_job=dict(source=source,vitesse_feutre=speed,profil_dot=profil_dot,
                  pression=pressure,passes=1,profondeur=depth,vitesse_adaptative=adaptive_speed)
    progress=Progression(root_dir,prog_job,"travail",
                         SimpleNamespace(box=box,count=len(paths)),
                         job_id=job_id,start_completed=start_index,elapsed_offset=elapsed_offset)
    progress.d["passes"]=passes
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
            if not gravure and runner.dev._query(b"\x1b\x15").replace(" ","")!="7,0":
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
                    runner.sleep(.02)
                else:
                    raise RuntimeError("Relevage sur place non confirmé.")
            if gravure:
                runner.write(["J1"])
                if depth>0:runner.write([f"TF{depth},1"])
                runner.write([f"!{speed},1"])
                runner.write([f"FX{pressure},1"])
                runner.write(["FC0,1,1"])
                runner.write(["FE0,1"])
                runner.write(["FF0,0,1"])
            else:
                for c in PROFILE:
                    runner.write([f"!{speed},1" if c=="!1,1" else c])
            base_speed=speed
            cur_speed=speed
            last_pt=None
            short_streak=0
            mode_lbl="gravure" if gravure else "tracé"
            pause_lbl="Pause entre deux traits, lame relevée." if gravure else "Pause entre deux traits, feutre relevé."
            report("phase",f"Reprise {mode_lbl} au trait {start_index+1} / {len(paths)} (vitesse {cur_speed} / pression {pressure}"+(f" / profondeur {depth}" if depth else "")+").")
            for idx,pts in enumerate(paths[start_index:],start_index+1):
                runner.check()
                if pause.is_set():
                    if last_pt is not None:
                        runner.up(*last_pt);last_pt=None;short_streak=0
                    report("phase",pause_lbl)
                    while pause.is_set():runner.check();runner.sleep(.1)
                    report("phase","Reprise.")
                ns=next_speed()
                if ns is not None:
                    base_speed=ns
                    if not adaptive_speed and ns!=cur_speed:
                        runner.write([f"!{ns},1"])
                        cur_speed=ns
                        report("speed",ns)
                if adaptive_speed:
                    target_speed=adaptive_speed_for_path(pts,base_speed)
                    if target_speed!=cur_speed:
                        runner.write([f"!{target_speed},1"])
                        cur_speed=target_speed
                        report("speed",target_speed)
                runner.up(*pts[0])
                chunks=[pts[i:i+12] for i in range(1,len(pts),12)]
                is_last_stroke=(idx==len(paths))
                is_short=(len(chunks)==1 and _stroke_length_steps(pts)<100)
                for ci,chunk in enumerate(chunks):
                    x,y=chunk[-1]
                    if is_short:
                        sync=(short_streak>=3) or is_last_stroke
                        if sync:short_streak=0
                        else:short_streak+=1
                    else:
                        sync=(ci%4==3) or (ci==len(chunks)-1)
                        short_streak=0
                    runner.write([f"D{yy},{xx}" for xx,yy in chunk],(y,x,11) if sync else None)
                    if not sync:
                        report("position",(x,y,11))
                last_pt=pts[-1]
                report("progress",(idx,len(paths)))
            finish_and_release(runner,disable_electrostatic=not gravure)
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
                np=next_pause()
                if np is True and not pause.is_set():
                    pause.set()
                elif np is False and pause.is_set():
                    pause.clear()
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
        try:(root_dir/"pause-panneau").unlink(missing_ok=True)
        except OSError:pass
        lock.close()

def main():
    from detection_curio import presence
    if (m.ROOT/"manoeuvre.lock").exists():raise RuntimeError("Atelier désarmé")
    if not m.USB.enabled or not presence()["usb_present"]:raise RuntimeError("USB indisponible")
    try:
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
    except Exception as exc:
        try:
            write_status(m.ROOT/"progression-dot.json",dict(
                status="error",reason=str(exc),completed=0,total=0,elapsed_s=0,eta_s=None,
                parked=None,stale=False,resumable=False,reprise_automatique=False,
                date=time.time(),updated_local=datetime.now().astimezone().isoformat(timespec="seconds"),
            ))
        except Exception:pass
        try:
            (m.DATA/"panneau-dot.json").write_text(json.dumps(dict(date=time.time(),etat="ARRÊT : "+str(exc))),encoding="utf8")
        except Exception:pass
        raise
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
