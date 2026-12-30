import tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
import pilotage as p
import mcp_curio as m

class Pilotage(unittest.TestCase):
    def setUp(self):
        from test_pen_job import MockPen,job
        self.dev=MockPen()
        self.job=job()
        if 'surveiller_travail' not in m.TOOLS:p.installer(m)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
    def test_perimetre_releve(self):
        from pen_job import PenRun
        _,plan=p.preparer(self.job,"perimetre")
        ev=[]
        value=PenRun(lambda:self.dev,lambda *a:ev.append(a)).run(plan,lambda:self.fail("Pas de tracé"),perimeter_only=True)
        self.assertEqual(value,0)
        self.assertEqual(self.dev.sent[-1],"M0,0")
        self.assertFalse(any(c.startswith("D") for c in self.dev.sent))
        self.assertEqual(sum(k=="progress" for k,v in ev),5)
    def test_essai(self):
        from pen_job import PenRun,StopRequested
        job,plan=p.preparer(self.job,"essai")
        self.assertEqual(plan.count,1)
        x,y,r,b=plan.box
        self.assertEqual((r-x,b-y),(60,60))
        with self.assertRaises(StopRequested):PenRun(lambda:self.dev).run(plan,lambda:False)
        self.assertFalse(any(c.startswith("D") for c in self.dev.sent))
    def test_profils(self):
        for op in p.OPERATIONS:
            call=m.TOOLS["executer_"+op][1]
            with patch.object(m,"panneau_operation") as mocked:
                bad=[dict(pression=2),dict(vitesse=11),dict(passes=2),dict(profondeur=1)]
                for kw in bad:
                    with self.assertRaises(ValueError):call(**kw)
                mocked.assert_not_called()
                call()
                mocked.assert_called_once_with(op)
                call(profil="plexi_scotch")
                self.assertEqual(mocked.call_count,2)
                call(profil="plexi_scotch",vitesse=4,pression=15,passes=2,profondeur=3,direct=True)
                mocked.assert_called_with(op,4,direct=True,pression=15,passes=2,profondeur=3,vitesse_adaptative=False)
                call(profil="plexi_scotch",vitesse=4,pression=15,passes=2,profondeur=3,vitesse_adaptative=True,direct=True)
                mocked.assert_called_with(op,4,direct=True,pression=15,passes=2,profondeur=3,vitesse_adaptative=True)
    def test_signal(self):
        _,plan=p.preparer(self.job,"travail")
        self.assertEqual(p.snapshot(self.root)["status"],"idle")
        t=[0];s=p.Progression(self.root,self.job,"travail",plan,clock=lambda:t[0])
        s.event("start",None);s.event("phase","Tracé au feutre")
        s.event("progress",(1,2));t[0]=6;s.flush()
        self.assertEqual(p.snapshot(self.root)["eta_s"],6)
        with patch("pilotage.time.time",return_value=1e14):self.assertTrue(p.snapshot(self.root)["stale"])
        s.event("done",2);s.flush()
        self.assertEqual(p.snapshot(self.root)["status"],"complete")
    def test_signal_retry_during_read(self):
        _,plan=p.preparer(self.job,"perimetre")
        run=p.Progression(self.root,self.job,"perimetre",plan)
        run.flush()
        replace=p.os.replace
        attempts=[]
        def sometimes_locked(source,target):
            attempts.append(target)
            if len(attempts)==1:
                raise PermissionError()
            replace(source,target)
        run.event("start",None)
        with patch("pilotage.os.replace",side_effect=sometimes_locked), patch("pilotage.time.sleep") as wait:
            run.flush()
            wait.assert_called_once()
        self.assertEqual(attempts,[run.path,run.path])
        self.assertEqual(p.snapshot(self.root)["status"],"checking")
    def test_clore_suivi_exige_un_incident_et_le_repos(self):
        _,plan=p.preparer(self.job,"perimetre")
        run=p.Progression(self.root,self.job,"perimetre",plan)
        run.flush()
        stale_at=run.d["date"]+10
        run_id=run.d["id"]
        close=m.TOOLS["clore_suivi_interrompu"][1]
        lecture={"etat_brut":"0","position_brute":(0,0,10)}
        with patch.object(m,"ROOT",self.root), patch.object(m.USB,"lire",side_effect=lambda apres_lecture:apres_lecture(lecture)) as read:
            with self.assertRaises(ValueError):close(run_id,True)
            with patch("pilotage.time.time",return_value=stale_at):
                with self.assertRaises(ValueError):close(run_id,False)
                with self.assertRaises(ValueError):close("un autre plan",True)
                read.assert_not_called()
                lecture["position_brute"]=(20,0,10)
                with self.assertRaises(ValueError):close(run_id,True)
                self.assertTrue(p.snapshot(self.root)["stale"])
                lecture["position_brute"]=(0,0,10)
                self.assertFalse(close(run_id,True)["mouvement"])
                state=p.snapshot(self.root)
                self.assertEqual((state["id"],state["status"],state["completed"]),(run_id,"stopped",0))
                self.assertIsNone(state["parked"])
    def test_small(self):
        self.job["blocs"][0]["paths"]=[[(25,25),(26,26)]]
        with self.assertRaises(ValueError):p.preparer(self.job,"essai")
    def test_isolation_annulation(self):
        for sub in ("a","b"):(self.root/sub).mkdir()
        with patch.object(m,"ROOT",self.root/"a"),patch.object(m,"DATA",self.root/"b"),patch.object(m.USB,"enabled",False):
            m.invalider_panneaux()
            self.assertFalse(any(self.root.glob("*/annuler-panneau")))
            m.USB.enabled=True
            m.invalider_panneaux()
            self.assertEqual(len(list(self.root.glob("*/annuler-panneau"))),2)

    def test_double_verrou(self):
        from contextlib import ExitStack
        import sqlite3,os,usb_guard
        shared=self.root/"usb-exclusive.sqlite"
        legacy=self.root/"AtelierCurioVoix"/"usb-exclusive.sqlite"
        with patch.object(usb_guard,"__file__",str(self.root/"usb_guard.py")),patch.dict(os.environ,LOCALAPPDATA=str(self.root)):
            with ExitStack() as stack:
                usb_guard.reservation_usb(stack,shared)
                for path in (shared,legacy):
                    with self.assertRaises(sqlite3.OperationalError), ExitStack() as other:usb_guard.reservation_usb(other,path)
            with ExitStack() as stack:usb_guard.reservation_usb(stack,shared)
    def test_reporting_run_accepts_home_jitter(self):
        from pen_job import PenRun
        from panneau_dot import make_reporting_run
        from test_pen_job import MockPen,PROFILE
        ReportingRun=make_reporting_run(PenRun)

        class JitterPen(MockPen):
            def write(self,blob):
                n=super().write(blob)
                if self.pos==(0,0,10):self.pos=(1,1,10)
                return n

        _,plan=p.preparer(self.job,"perimetre")
        dev=JitterPen(pos=(1,1,10))
        events=[]
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H")):
            self.assertEqual(ReportingRun(lambda:dev,lambda *a:events.append(a)).run(plan,lambda:self.fail(),perimeter_only=True),0)
        self.assertEqual(dev.pos,(1,1,10))
        self.assertIn(("position",(1,1,10)),events)

        _,draw_plan=p.preparer(self.job,"travail")
        draw_dev=JitterPen(pos=(1,1,10))
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H")):
            self.assertEqual(ReportingRun(lambda:draw_dev).run(draw_plan,lambda:True),draw_plan.count)
        self.assertEqual(draw_dev.pos,(1,1,10))
        self.assertEqual(draw_dev.sent[-3:],["M0,0","J0","H"])

        for bad in ((2,0,10),(0,0,11)):
            bad_dev=MockPen(pos=bad)
            with self.assertRaises(RuntimeError):
                ReportingRun(lambda:bad_dev).run(plan,lambda:self.fail(),perimeter_only=True)
            self.assertEqual(bad_dev.sent,[])
            self.assertTrue(bad_dev.closed)
    def test_run_direct_headless_and_cancel(self):
        import json,panneau_dot
        from test_pen_job import MockPen,PROFILE
        root=self.root/"direct_root";data=self.root/"direct_data"
        root.mkdir();data.mkdir()
        dbpath=root/"usb.sqlite"

        class JitterPen(MockPen):
            def write(self,blob):
                n=super().write(blob)
                if self.pos==(0,0,10):self.pos=(1,1,10)
                return n

        job,plan=p.preparer(self.job,"travail")
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H")):
            res=panneau_dot.run_direct(job,"travail",plan,factory=lambda:JitterPen(pos=(1,1,10)),root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(res["status"],"complete")
        self.assertTrue(res["parked"])
        self.assertTrue(res["released"])
        self.assertEqual(res["completed"],plan.count)
        self.assertTrue((root/"parcours-dot.json").exists())
        self.assertEqual(json.loads((root/"progression-dot.json").read_text("utf8"))["status"],"complete")

        pjob,pplan=p.preparer(self.job,"perimetre")
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H")):
            pres=panneau_dot.run_direct(pjob,"perimetre",pplan,factory=lambda:JitterPen(pos=(1,1,10)),root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(pres["status"],"complete")
        self.assertEqual(pres["completed"],5)

        class CancellingPen(JitterPen):
            def write(self,blob):
                (data/"annuler-panneau").write_text("stop","utf8")
                return super().write(blob)

        cres=panneau_dot.run_direct(job,"travail",plan,factory=lambda:CancellingPen(pos=(1,1,10)),root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(cres["status"],"stopped")

        call=m.TOOLS["executer_travail"][1]
        with patch.object(m,"panneau_operation") as mocked:
            call(direct=True)
            mocked.assert_called_once_with("travail",1,direct=True)
    def test_run_resume_lifts_in_place_and_continues(self):
        import json,panneau_dot
        from test_pen_job import MockPen,PROFILE
        root=self.root/"resume_root";data=self.root/"resume_data"
        root.mkdir();data.mkdir()
        dbpath=root/"usb.sqlite"
        paths=[
            [(500,500),(900,500)],
            [(900,500),(900,900)],
            [(900,900),(500,900)],
        ]
        job_id="abc123resume"
        trace=dict(id=job_id,box=[500,500,900,900],paths=paths)
        (root/"parcours-dot.json").write_text(json.dumps(trace),"utf8")
        prog=dict(id=job_id,source="Planche test",operation="travail",total=3,completed=1,elapsed_s=12.5,
                  eta_s=None,unite="traits",status="error",reason="WinError 995",parked=None,
                  borne_pas=[500,500,900,900],vitesse=2,pression=1,passes=1,position_pas=[900,700,11],
                  date=p.time.time(),updated_local="2026-12-30T20:47:51+01:00")
        (root/"progression-dot.json").write_text(json.dumps(prog),"utf8")
        snap=p.snapshot(root)
        self.assertTrue(snap["resumable"])

        class MidStrokePen(MockPen):
            def write(self,blob):
                n=super().write(blob)
                if self.pos==(0,0,10):self.pos=(1,1,10)
                return n

        dev=MidStrokePen(pos=(700,900,11))
        with patch("test_pen_job.PROFILE",PROFILE+("!2,1","J0","H")):
            res=panneau_dot.run_resume(
                dict(id=job_id,start_index=1,vitesse_feutre=2,source="Planche test",elapsed_offset=12.5),
                factory=lambda:dev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False
            )
        self.assertEqual(res["status"],"complete",res.get("reason"))
        # First command MUST be lift-in-place at (700, 900) BEFORE any XY move or D command!
        self.assertEqual(dev.sent[0],"M700,900")
        # Must NOT re-draw path 0 (500,500)->(900,500); only paths[1:] (900,500)->(900,900)->(500,900)
        self.assertNotIn("M500,500",dev.sent)
        self.assertIn("!2,1",dev.sent)
        self.assertEqual(dev.sent[-3:],["M0,0","J0","H"])
        self.assertEqual(res["status"],"complete")
        self.assertTrue(res["parked"])
        self.assertEqual(res["completed"],3)
        self.assertGreaterEqual(res["elapsed_s"],12.5)
        self.assertFalse(p.snapshot(root)["resumable"])

        # Test reprendre_en_cours MCP tool validates and spawns panneau_dot.py with resume_web=True
        (root/"progression-dot.json").write_text(json.dumps(prog),"utf8")
        with patch.object(m,"ROOT",root),patch("detection_curio.presence",return_value={"usb_present":True}),patch.object(m.USB,"enabled",True),patch("subprocess.Popen") as proc,patch.object(m.USB,"cancel"):
            out=m.TOOLS["reprendre_en_cours"][1](job_id,1)
            self.assertEqual(out["depuis_trait"],1)
            self.assertEqual(out["total"],3)
            payload=json.loads(proc.return_value.stdin.write.call_args.args[0])
            self.assertTrue(payload["resume_web"])
            self.assertEqual(payload["start_index"],1)
            self.assertEqual(payload["vitesse_feutre"],2)
    def test_live_speed_change_between_strokes(self):
        import json,panneau_dot
        from test_pen_job import MockPen,PROFILE
        root=self.root/"spd_root";data=self.root/"spd_data"
        root.mkdir();data.mkdir()
        dbpath=root/"usb.sqlite"
        paths=[
            [(500,500),(900,500)],
            [(900,500),(900,900)],
            [(900,900),(500,900)],
        ]
        job_id="spdchange1"
        job,plan=p.preparer(self.job,"travail")
        # Write speed 6 right after stroke 0 is drawn (before stroke 1)
        class SpeedDirectPen(MockPen):
            def write(self,blob):
                res=super().write(blob)
                if self.pos==(0,0,10):self.pos=(1,1,10)
                if b"D500,900" in blob:
                    (root/"vitesse-panneau").write_text(json.dumps({"vitesse":6,"ts":1}),"utf8")
                return res
        dev=SpeedDirectPen(pos=(1,1,10))
        with patch("test_pen_job.PROFILE",PROFILE+("!6,1","J0","H")):
            res=panneau_dot.run_direct(job,"travail",plan,factory=lambda:dev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(res["status"],"complete",res.get("reason"))
        self.assertIn("!6,1",dev.sent)
        self.assertEqual(res["vitesse"],6)

        # Also test changer_vitesse MCP tool and run_resume live speed change
        trace=dict(id=job_id,box=[500,500,900,900],paths=paths)
        (root/"parcours-dot.json").write_text(json.dumps(trace),"utf8")
        prog=dict(id=job_id,source="Planche",operation="travail",total=3,completed=0,elapsed_s=1.0,status="running",date=p.time.time(),vitesse=2)
        (root/"progression-dot.json").write_text(json.dumps(prog),"utf8")
        with patch.object(m,"ROOT",root):
            out=m.TOOLS["changer_vitesse"][1](6)
            self.assertEqual(out["vitesse"],6)
            self.assertTrue(out["appliquer_au_prochain_trait"])
            with self.assertRaises(ValueError):m.TOOLS["changer_vitesse"][1](11)
            with self.assertRaises(ValueError):m.TOOLS["changer_vitesse"][1](0)

        (root/"vitesse-panneau").unlink(missing_ok=True)
        class SpeedResumePen(MockPen):
            def write(self,blob):
                res=super().write(blob)
                if self.pos==(0,0,10):self.pos=(1,1,10)
                if b"D900,900" in blob:
                    (root/"vitesse-panneau").write_text(json.dumps({"vitesse":6,"ts":2}),"utf8")
                return res
        rdev=SpeedResumePen(pos=(500,500,10))
        with patch("test_pen_job.PROFILE",PROFILE+("!2,1","!6,1","J0","H")):
            rres=panneau_dot.run_resume(dict(id=job_id,start_index=1,vitesse_feutre=2,source="Planche"),
                                        factory=lambda:rdev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(rres["status"],"complete",rres.get("reason"))
        self.assertIn("!6,1",rdev.sent)
        self.assertEqual(rres["vitesse"],6)
    def test_simplify_paths_and_streaming(self):
        from traces_auto import simplify_paths
        from pen_job import PenRun
        from panneau_dot import make_reporting_run
        from test_pen_job import MockPen,PROFILE
        # Collinear staircase of 101 points along y=10 with 0.01 mm wobble -> simplifies to 2 points
        noisy=[(i*0.5,10.0+(0.01 if i%2 else -0.01)) for i in range(101)]
        simp=simplify_paths([noisy],0.06)
        self.assertEqual(len(simp),1)
        self.assertEqual(len(simp[0]),2)
        self.assertEqual(simplify_paths([noisy],0), [noisy])
        # Closed square loop preserves all 5 vertices
        sq=[(0,0),(10,0),(10,10),(0,10),(0,0)]
        self.assertEqual(len(simplify_paths([sq],0.06)[0]),5)
        # Multi-chunk stroke streaming (> 4 chunks = > 48 points) succeeds without halting every chunk
        long_pts=[(25+i*0.5,25+(i%2)*0.1) for i in range(65)]
        job_long=dict(self.job,blocs=[dict(paths=[long_pts])])
        _,plan_long=p.preparer(job_long,"travail")
        dev=MockPen()
        ReportingRun=make_reporting_run(PenRun)
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H")):
            self.assertEqual(ReportingRun(lambda:dev).run(plan_long,lambda:True,speed=1),1)
        self.assertEqual(dev.sent[-3:],["M0,0","J0","H"])
    def test_finish_and_release_v116_and_liberer_machine(self):
        import json,panneau_dot
        from test_pen_job import MockPen,PROFILE
        class V116Pen(MockPen):
            def __init__(self,pos=(200,200,10)):
                super().__init__(pos=pos)
                self.tr="1"
            def flush(self):pass
            def write(self,blob):
                if blob==b"M0,0\x03":
                    self.sent.append("M0,0")
                    self.pos=(0,0,10)
                    return len(blob)
                return super().write(blob)
            def _query(self,v):
                if v==b"FG\x03":return "CURIO 2 V1.16"
                if v==b"TR1\x03":return self.tr
                return super()._query(v)
            def write(self,blob):
                res=super().write(blob)
                if b"TR0,0" in blob:self.tr="0"
                return res
        root=self.root/"rel_root";data=self.root/"rel_data"
        root.mkdir();data.mkdir()
        dbpath=root/"usb.sqlite"
        job,plan=p.preparer(self.job,"travail")
        dev=V116Pen(pos=(0,0,10))
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H","TR0,0")):
            res=panneau_dot.run_direct(job,"travail",plan,factory=lambda:dev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(res["status"],"complete",res.get("reason"))
        self.assertTrue(res["released"])
        self.assertEqual(dev.sent[-4:],["M0,0","J0","H","TR0,0"])
        self.assertEqual(dev.tr,"0")

        # Perimetre must NOT disable electrostatic
        pdev=V116Pen(pos=(0,0,10))
        pjob,pplan=p.preparer(self.job,"perimetre")
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H","TR0,0")):
            pres=panneau_dot.run_direct(pjob,"perimetre",pplan,factory=lambda:pdev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(pres["status"],"complete")
        self.assertFalse(pres["released"])
        self.assertNotIn("TR0,0",pdev.sent)
        self.assertEqual(pdev.tr,"1")

        # Standalone liberer_machine tool releases machine even while disarmed (manoeuvre.lock present) and sets status idle
        (root/"manoeuvre.lock").write_text("1",encoding="utf-8")
        ldev=V116Pen(pos=(400,400,10))
        with patch.object(m,"ROOT",root),patch.object(m.USB,"enabled",True),patch("detection_curio.presence",return_value={"usb_present":True}),patch.object(m.USB,"cancel"),patch("panneau_dot.release_machine",side_effect=lambda **kw:panneau_dot.release_machine.__wrapped__(factory=lambda:ldev,**kw) if hasattr(panneau_dot.release_machine,"__wrapped__") else {"position_finale":[0,0,10],"tr1_brut":"0","electrostatique_active":False,"mode_libre":True}):
            out=m.TOOLS["liberer_machine"][1]()
        self.assertTrue(out["mode_libre"])
        self.assertEqual(p.snapshot(root)["status"],"idle")
        with patch("test_pen_job.PROFILE",PROFILE+("J0","H","TR0,0")):
            rout=panneau_dot.release_machine(factory=lambda:ldev,root_dir=root,dbpath=dbpath)
        self.assertEqual(ldev.sent,["M0,0","J0","H","TR0,0"])
        self.assertEqual(rout["tr1_brut"],"0")
        self.assertFalse(rout["electrostatique_active"])
        self.assertEqual(rout["outils_remontes"],[1,2])
        self.assertTrue(rout["mode_libre"])
    def test_gravure_perimetre_et_mesure_support(self):
        import json,panneau_dot,uuid
        from mesure_a4 import cycle_support
        from test_pen_job import MockPen,PROFILE
        class GravurePen(MockPen):
            def __init__(self,pos=(0,0,10)):
                super().__init__(pos=pos)
                self.tr="0"
                self.tp="6"
                self.link.timeout=5000
            def flush(self):pass
            def write(self,blob):
                if blob==b"M0,0\x03":
                    self.sent.append("M0,0")
                    self.pos=(0,0,10)
                    return len(blob)
                return super().write(blob)
            def _query(self,v):
                if v==b"FG\x03":return "CURIO 2 V1.16"
                if v==b"\x1b\x15" or v==b"\x1b\x15\x03":return "0,0"
                if v==b"TR1\x03":return self.tr
                if v==b"TP1\x03":return self.tp
                if v.startswith(b"TP0,"):
                    parts=v[:-1].decode().split(",")
                    self.pos=(int(parts[1]),int(parts[2]),10)
                    self.tp="18"
                    return self.tp
                return super()._query(v)
        root=self.root/"grav_root";data=self.root/"grav_data"
        root.mkdir();data.mkdir()
        dbpath=root/"usb.sqlite"
        ev=str(uuid.uuid4())
        gdev=GravurePen()
        res_h=cycle_support(gdev,{"firmware":"CURIO 2 V1.16","etat_brut":"0","position_brute":[0,0,10]},root,ev,x_mm=75,y_mm=75)
        self.assertTrue(res_h["mesure_fraiche"])
        self.assertEqual(res_h["mode"],"support")
        self.assertEqual(res_h["tp1_brut"],"18")
        self.assertEqual(res_h["tr1_brut"],"0")
        self.assertEqual(res_h["position_finale"],[0,0,10])
        # Perimeter dry run with outils=0,0, TR=0, coordinates up to 305 mm
        raw_job=dict(source="grav.jpeg",support=dict(width=150,height=150,margin=10,ox=0,oy=0),
                     profil_dot="plexi_scotch",borne_pas=[704,600,2298,2799],vitesse_feutre=1)
        with self.assertRaises(ValueError):p.preparer(raw_job,"travail")
        gjob,gplan=p.preparer(raw_job,"perimetre")
        pdev=GravurePen()
        with patch("test_pen_job.PROFILE",PROFILE+("H","TR0,0")):
            pres=panneau_dot.run_direct(gjob,"perimetre",gplan,factory=lambda:pdev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(pres["status"],"complete",pres.get("reason"))
        self.assertEqual(pres["completed"],5)
        self.assertTrue(pres["parked"])
        # Outils 1 et 2 remontés (H) avant tout déplacement ; jamais de J (sélection/abaissement) ni TQ.
        self.assertEqual(pdev.sent[0],"H")
        self.assertFalse(any(c.startswith(("J","TQ","D")) for c in pdev.sent),pdev.sent)
        self.assertNotIn("TR0,0",pdev.sent)
        self.assertEqual(pdev.sent[-2:],["M0,0","H"])
        # valider_travail sets perimetre_disponible AND gravure_disponible without panneau_disponible
        sample={"blocs":[{"paths":[[(35,35),(110,120)]]}],"source":"grav.jpeg","mesures":{"apres":{"traits":1}}}
        with patch.object(m,"ROOT",root),patch("atelier_dot.presence",return_value={"usb_present":True}),patch.object(m.USB,"enabled",True),patch.object(m,"source",return_value="grav.jpeg"),patch("plan.prepare_job",return_value=sample),patch.object(m.USB,"cancel"):
            val=m.TOOLS["valider_travail"][1]("id",75,False,0,profil="plexi_scotch",support_largeur_mm=150,support_hauteur_mm=150,marge_mm=10)
        self.assertTrue(val["geometrie_ok"])
        self.assertTrue(val["perimetre_disponible"])
        self.assertTrue(val["gravure_disponible"])
        self.assertFalse(val.get("panneau_disponible",False))
        self.assertEqual(val["traits"],1)
        # Gravure travail : vitesse 3, pression 12, passes 2, profondeur manuelle (0 -> pas de TF)
        raw_trav=dict(source="grav.jpeg",support=dict(width=150,height=150,margin=10,ox=0,oy=0),
                      profil_dot="plexi_scotch",blocs=[dict(paths=[[(35,35),(110,120)]])],
                      vitesse_feutre=3,pression=12,passes=2,profondeur=0)
        tjob,tplan=p.preparer(raw_trav,"travail")
        tdev=GravurePen()
        with patch("test_pen_job.PROFILE",PROFILE+("H","!3,1","FX12,1","J0","TR0,0")):
            tres=panneau_dot.run_direct(tjob,"travail",tplan,factory=lambda:tdev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(tres["status"],"complete",tres.get("reason"))
        self.assertEqual(tres["completed"],2)
        self.assertEqual(tres["total"],2)
        self.assertTrue(tres["parked"])
        self.assertEqual(tdev.sent[0],"H")
        self.assertIn("J1",tdev.sent)
        self.assertIn("!3,1",tdev.sent)
        self.assertIn("FX12,1",tdev.sent)
        self.assertFalse(any(c.startswith("TF") for c in tdev.sent),tdev.sent)
        self.assertEqual(sum(1 for c in tdev.sent if c.startswith("D")),2)
        self.assertNotIn("TR0,0",tdev.sent)
        self.assertEqual(tdev.sent[-3:],["M0,0","J0","H"])
        # Gravure travail avec profondeur AutoBlade (4 -> TF4,1)
        raw_depth=dict(raw_trav,passes=1,profondeur=4)
        djob,dplan=p.preparer(raw_depth,"travail")
        ddev=GravurePen()
        with patch("test_pen_job.PROFILE",PROFILE+("H","TF4,1","!3,1","FX12,1","J0","TR0,0")):
            dres=panneau_dot.run_direct(djob,"travail",dplan,factory=lambda:ddev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(dres["status"],"complete",dres.get("reason"))
        self.assertIn("TF4,1",ddev.sent)
        # Gravure essai 3 mm avec paramètres personnalisés
        ejob,eplan=p.preparer(dict(raw_trav,pression=8,passes=3,profondeur=2),"essai")
        self.assertEqual(ejob["profil_dot"],"plexi_scotch")
        self.assertEqual(ejob["pression"],8)
        self.assertEqual(ejob["passes"],3)
        self.assertEqual(ejob["profondeur"],2)
        self.assertEqual(eplan.count,1)
        # Papier feutre refuse pression/passes/profondeur != défaut
        with self.assertRaises(ValueError):
            p.preparer(dict(source="f.png",support=dict(width=210,height=297,margin=10,ox=0,oy=0),
                            blocs=[dict(paths=[[(35,35),(50,50)]])],vitesse_feutre=1,pression=5),"travail")
    def test_optimisations_usb_vitesse_adaptative_et_reprise_gravure(self):
        import json,threading,panneau_dot
        from pen_job import PenRun,PenPlan
        from test_pen_job import MockPen,PROFILE
        # 1. adaptive_speed_for_path
        short_detail=[(100,100),(120,100)] # 1 mm
        long_straight=[(100,100),(700,100)] # 30 mm
        medium=[(100,100),(300,100)] # 10 mm
        self.assertEqual(panneau_dot.adaptive_speed_for_path(short_detail,4),2)
        self.assertEqual(panneau_dot.adaptive_speed_for_path(long_straight,4),6)
        self.assertEqual(panneau_dot.adaptive_speed_for_path(medium,4),4)
        self.assertEqual(panneau_dot.adaptive_speed_for_path(short_detail,1),1)
        self.assertEqual(panneau_dot.adaptive_speed_for_path(long_straight,9),10)
        # 2. ready() polling at 0.02 s
        sleeps=[]
        class DelayedPen(MockPen):
            def __init__(self):
                super().__init__()
                self.polls=0
            def status(self):
                self.polls+=1
                return ("1" if self.polls<3 else "0"),""
        ReportingRun=panneau_dot.make_reporting_run(PenRun)
        r=ReportingRun(lambda:DelayedPen(),sleep=lambda dt:sleeps.append(dt))
        r.dev=r.factory()
        r.ready((0,0,10))
        self.assertTrue(sleeps and all(dt==.02 for dt in sleeps),sleeps)
        # 3. No redundant up(*p[-1]) between strokes + adaptive speed emits !v,1 only when changed
        class AdaptivePen(MockPen):
            def flush(self):pass
            def write(self,blob):
                if blob==b"M0,0\x03":
                    self.sent.append("M0,0");self.pos=(0,0,10);return len(blob)
                return super().write(blob)
            def _query(self,v):
                if v==b"FG\x03":return "CURIO 2 V1.16"
                if v in (b"\x1b\x15",b"\x1b\x15\x03"):return "0,0"
                if v==b"TR1\x03":return "0"
                return super()._query(v)
        root=self.root/"opt_root";data=self.root/"opt_data"
        root.mkdir();data.mkdir()
        dbpath=root/"usb.sqlite"
        p1=((600,600),(620,600))     # 1 mm (short -> speed 2)
        p2=((700,700),(1300,700))    # 30 mm (long straight -> speed 6)
        p3=((700,900),(1300,900))    # 30 mm (same speed 6 -> no duplicate !6,1)
        p4=((800,1100),(820,1100))   # 1 mm (short -> speed 2)
        plan=PenPlan(paths=(p1,p2,p3,p4),box=(600,600,1300,1100),count=4,rounded_points=0,skipped_zero=0)
        job=dict(source="opt.jpeg",support=dict(width=150,height=150,margin=10,ox=0,oy=0),
                 profil_dot="plexi_scotch",vitesse_feutre=4,pression=10,passes=1,profondeur=0,vitesse_adaptative=True)
        adev=AdaptivePen()
        with patch("test_pen_job.PROFILE",PROFILE+("H","!2,1","!4,1","!6,1","FX10,1","J0","TR0,0")):
            res=panneau_dot.run_direct(job,"travail",plan,factory=lambda:adev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(res["status"],"complete",res.get("reason"))
        # No redundant M600,620 (end of p1) before M700,700 (start of p2)
        self.assertNotIn("M600,620",adev.sent)
        self.assertNotIn("M700,1300",adev.sent)
        self.assertEqual([c for c in adev.sent if c.startswith("!")],["!4,1","!2,1","!6,1","!2,1"])
        # Pause lifts tool before waiting
        pause_ev=threading.Event()
        pause_dev=AdaptivePen()
        paused_sent=[]
        orig_report=lambda *a:None
        def pause_report(k,v):
            if k=="progress" and v[0]==1:
                pause_ev.set()
                paused_sent.extend(pause_dev.sent)
                threading.Timer(0.05,pause_ev.clear).start()
        with patch("test_pen_job.PROFILE",PROFILE+("H","!4,1","FX10,1","J0","TR0,0")):
            rr=ReportingRun(lambda:pause_dev,pause_report,pause=pause_ev,sleep=lambda dt:None)
            rr.run(PenPlan(paths=(p1,p2),box=(600,600,1300,700),count=2,rounded_points=0,skipped_zero=0),
                   lambda:True,speed=4,gravure=True,pressure=10,passes=1,depth=0,adaptive_speed=False)
        self.assertIn("M600,620",pause_dev.sent,"pause must lift tool at end of previous stroke")
        # 4. run_resume in gravure mode (no 7,0 check, sends J1/TF/FX, NO TR0,0)
        trace=json.loads((root/"parcours-dot.json").read_text(encoding="utf-8"))
        self.assertEqual(trace["profil"],"plexi_scotch")
        self.assertEqual(trace["pression"],10)
        self.assertTrue(trace["vitesse_adaptative"])
        rdev=AdaptivePen()
        with patch("test_pen_job.PROFILE",PROFILE+("H","TF3,1","!3,1","FX12,1","J0","TR0,0")):
            rres=panneau_dot.run_resume(
                dict(id=res["id"],start_index=2,vitesse_feutre=3,profil_dot="plexi_scotch",
                     pression=12,passes=1,profondeur=3,vitesse_adaptative=False,source="opt.jpeg"),
                factory=lambda:rdev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False,
            )
        self.assertEqual(rres["status"],"complete",rres.get("reason"))
        self.assertIn("J1",rdev.sent)
        self.assertIn("TF3,1",rdev.sent)
        self.assertIn("FX12,1",rdev.sent)
        self.assertNotIn("TR0,0",rdev.sent)
        self.assertEqual(rdev.sent[-3:],["M0,0","J0","H"])
        # 5. reprendre_en_cours propagates gravure fields
        prog=dict(id=res["id"],source="opt.jpeg",operation="travail",total=4,completed=2,elapsed_s=12.0,
                  status="stale",stale=True,vitesse=3,pression=12,passes=2,profondeur=3,
                  profil="plexi_scotch",vitesse_adaptative=True,date=0)
        (root/"progression-dot.json").write_text(json.dumps(prog),encoding="utf-8")
        with patch.object(m,"ROOT",root),patch("detection_curio.presence",return_value={"usb_present":True}),patch.object(m.USB,"enabled",True),patch("subprocess.Popen") as proc,patch.object(m.USB,"cancel"):
            m.TOOLS["reprendre_en_cours"][1](res["id"])
            sent_payload=json.loads(proc.return_value.stdin.write.call_args[0][0].decode())
            self.assertEqual(sent_payload["profil_dot"],"plexi_scotch")
            self.assertEqual(sent_payload["pression"],12)
            self.assertEqual(sent_payload["passes"],2)
            self.assertEqual(sent_payload["profondeur"],3)
            self.assertTrue(sent_payload["vitesse_adaptative"])
    def test_pause_et_reprise_a_chaud(self):
        import json,threading,time,panneau_dot
        from pen_job import PenPlan
        from test_pen_job import MockPen,PROFILE
        root=self.root/"pause_root";data=self.root/"pause_data"
        root.mkdir();data.mkdir()
        dbpath=root/"usb.sqlite"
        # 1. MCP tools refuse when idle
        with patch.object(m,"ROOT",root):
            with self.assertRaises(ValueError):m.TOOLS["mettre_en_pause"][1]()
            with self.assertRaises(ValueError):m.TOOLS["reprendre_pause"][1]()
        # 2. MCP tools write pause-panneau when active
        (root/"progression-dot.json").write_text(json.dumps(dict(status="running",date=time.time())),encoding="utf-8")
        with patch.object(m,"ROOT",root):
            r_pause=m.TOOLS["mettre_en_pause"][1]()
            self.assertTrue(r_pause["paused"])
            self.assertTrue(json.loads((root/"pause-panneau").read_text(encoding="utf-8"))["paused"])
            r_resume=m.TOOLS["reprendre_pause"][1]()
            self.assertFalse(r_resume["paused"])
            self.assertFalse(json.loads((root/"pause-panneau").read_text(encoding="utf-8"))["paused"])
        # 3. Live hot pause/resume inside run_direct via pause-panneau (with safety fallback timer)
        seen_paused=[]
        class PausePen(MockPen):
            def __init__(self):
                super().__init__()
                self.triggered=False
            def flush(self):pass
            def write(self,blob):
                if blob==b"M0,0\x03":
                    self.sent.append("M0,0");self.pos=(0,0,10);return len(blob)
                if not self.triggered and b"D600,620" in blob:
                    self.triggered=True
                    (root/"pause-panneau").write_text(json.dumps(dict(paused=True,ts=time.time())),encoding="utf-8")
                    # Laisser une itération à la boucle principale (worker.join(.15)) pour lire pause-panneau.
                    time.sleep(0.25)
                    def release():
                        for _ in range(30):
                            try:
                                cur=json.loads((root/"progression-dot.json").read_text(encoding="utf-8"))
                                if cur.get("status")=="paused":
                                    seen_paused.append(True)
                                    break
                            except Exception:pass
                            time.sleep(0.03)
                        if (root/"pause-panneau").exists():
                            (root/"pause-panneau").write_text(json.dumps(dict(paused=False,ts=time.time()+1)),encoding="utf-8")
                    threading.Thread(target=release,daemon=True).start()
                return super().write(blob)
            def _query(self,v):
                if v==b"FG\x03":return "CURIO 2 V1.16"
                if v in (b"\x1b\x15",b"\x1b\x15\x03"):return "0,0"
                return super()._query(v)
        p1=((600,600),(620,600))
        p2=((700,700),(720,700))
        plan=PenPlan(paths=(p1,p2),box=(600,600,720,700),count=2,rounded_points=0,skipped_zero=0)
        job=dict(source="pause.jpeg",support=dict(width=150,height=150,margin=10,ox=0,oy=0),
                 profil_dot="plexi_scotch",vitesse_feutre=2,pression=5,passes=1,profondeur=0)
        pdev=PausePen()
        with patch("test_pen_job.PROFILE",PROFILE+("H","!2,1","FX5,1","J0","TR0,0")):
            res=panneau_dot.run_direct(job,"travail",plan,factory=lambda:pdev,root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(res["status"],"complete",res.get("reason"))
        self.assertTrue(seen_paused,"run_direct must transition through status=paused via pause-panneau")
        self.assertIn("M600,620",pdev.sent,"pause must lift tool at end of stroke 1")
        self.assertFalse((root/"pause-panneau").exists(),"pause-panneau must be cleaned up at end of job")
if __name__=="__main__":unittest.main()
