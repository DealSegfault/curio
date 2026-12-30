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
if __name__=="__main__":unittest.main()
