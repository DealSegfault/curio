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
                for kw in [dict(pression=2),dict(profil="plexi_scotch"),dict(vitesse=10),dict(passes=2)]:
                    with self.assertRaises(ValueError):call(**kw)
                mocked.assert_not_called()
                call()
                mocked.assert_called_once_with(op)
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
        from test_pen_job import MockPen
        ReportingRun=make_reporting_run(PenRun)

        class JitterPen(MockPen):
            def write(self,blob):
                n=super().write(blob)
                if self.pos==(0,0,10):self.pos=(1,1,10)
                return n

        _,plan=p.preparer(self.job,"perimetre")
        dev=JitterPen(pos=(1,1,10))
        events=[]
        self.assertEqual(ReportingRun(lambda:dev,lambda *a:events.append(a)).run(plan,lambda:self.fail(),perimeter_only=True),0)
        self.assertEqual(dev.pos,(1,1,10))
        self.assertIn(("position",(1,1,10)),events)

        _,draw_plan=p.preparer(self.job,"travail")
        draw_dev=JitterPen(pos=(1,1,10))
        self.assertEqual(ReportingRun(lambda:draw_dev).run(draw_plan,lambda:True),draw_plan.count)
        self.assertEqual(draw_dev.pos,(1,1,10))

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
        res=panneau_dot.run_direct(job,"travail",plan,factory=lambda:JitterPen(pos=(1,1,10)),root_dir=root,data_dir=data,dbpath=dbpath,audit=False)
        self.assertEqual(res["status"],"complete")
        self.assertTrue(res["parked"])
        self.assertEqual(res["completed"],plan.count)
        self.assertTrue((root/"parcours-dot.json").exists())
        self.assertEqual(json.loads((root/"progression-dot.json").read_text("utf8"))["status"],"complete")

        pjob,pplan=p.preparer(self.job,"perimetre")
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
        with patch("test_pen_job.PROFILE",PROFILE+("!2,1",)):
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
        self.assertEqual(dev.sent[-1],"M0,0")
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
if __name__=="__main__":unittest.main()
