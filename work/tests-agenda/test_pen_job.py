import unittest,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
from pen_job import PenRun,PenPlan,prepare_pen_plan,PROFILE,ETX,StopRequested
from support import placement,validate
from atelier import Atelier
from test_unified import FakeDevice

def job(points=None):
    j={'source':'synthetic.svg','blocs':[{'paths':points or [[(25,25),(45,25),(45,45)],[(60,60),(65,65)]]}],'support':placement(215,300,10)}
    j['placement']=validate(j,j['support']);return j

class MockPen:
    def __init__(self,tool='7,0',pos=(0,0,10),state='0'):
        self.tool=tool;self.pos=pos;self.state=state;self.firmware='';self.link=self;self.sent=[];self.closed=False;self.queries=[]
    def _query(self,v):
        self.queries.append(v)
        if v==b'FG'+ETX:return 'CURIO 2 V1.12'
        if v==b'\x1b\x15':return self.tool
        raise AssertionError(v)
    def status(self):return self.state,'fake'
    def position(self):return self.pos
    def write(self,blob):
        assert len(blob)<=182
        commands=blob.decode('ascii').strip('\x03').split('\x03')
        for c in commands:
            self.sent.append(c)
            if c in PROFILE:continue
            if c[0] not in 'MD':raise AssertionError(c)
            a,b=map(int,c[1:].split(','));self.pos=(a,b,10 if c[0]=='M' else 11)
        return len(blob)
    def close(self):self.closed=True

class TestPen(unittest.TestCase):
    def test_exact_transcript(self):
        plan=prepare_pen_plan(job());dev=MockPen();events=[]
        def ask():
            self.assertFalse(any(c.startswith('D') for c in dev.sent));return True
        n=PenRun(lambda:dev,lambda *e:events.append(e)).run(plan,ask)
        expected=[*PROFILE,'M500,500','M500,1300','M1300,1300','M1300,500','M500,500','M500,500','D500,900','D900,900','M900,900','M1200,1200','D1300,1300','M1300,1300','M0,0']
        self.assertEqual(dev.sent,expected);self.assertEqual(n,2);self.assertTrue(dev.closed);self.assertEqual(dev.pos,(0,0,10))
        self.assertEqual(dev.queries,[b'FG'+ETX,b'\x1b\x15',b'FG'+ETX,b'\x1b\x15'])
    def test_no_drawing_before_boundary(self):
        d=MockPen()
        with self.assertRaises(StopRequested):PenRun(lambda:d).run(prepare_pen_plan(job()),lambda:False)
        self.assertTrue(d.closed);self.assertFalse(any(c.startswith('D') for c in d.sent));self.assertNotEqual(d.pos,(0,0,10))
    def test_wrong_tool_or_origin_or_state(self):
        p=prepare_pen_plan(job())
        for d in (MockPen(tool='2,0'),MockPen(tool='7,255'),MockPen(pos=(0,0,11)),MockPen(pos=(100,0,10)),MockPen(state='1')):
            with self.assertRaises(RuntimeError):PenRun(lambda:d).run(p,lambda:True)
            self.assertEqual(d.sent,[]);self.assertTrue(d.closed)
    def test_bounds_and_quantization(self):
        for p in ([[(1,25),(30,30)]],[[(12,25),(30,30)]],[[(25,288),(30,280)]]):
            with self.assertRaises(ValueError):prepare_pen_plan(job(p))
        p=prepare_pen_plan(job([[(25.004,26.01),(26.012,27.029)]]));self.assertEqual(p.rounded_points,2);self.assertEqual(p.paths[0][1],(520,541))
        p=prepare_pen_plan(job([[(30,30),(30,30)],[(35,35),(36,36)]]));self.assertEqual(p.skipped_zero,1)
    def test_stop_and_pause(self):
        stop=threading.Event();pause=threading.Event();p=prepare_pen_plan(job());d=MockPen()
        def report(k,v):
            if k=='progress' and v[0]==1:pause.set()
            if k=='phase' and v.startswith('Pause'):
                self.assertEqual(d.pos[2],10);stop.set()
        with self.assertRaises(StopRequested):PenRun(lambda:d,report,stop,pause).run(p,lambda:True)
        self.assertTrue(d.closed);self.assertNotIn('M1200,1200',d.sent);self.assertNotIn('M0,0',d.sent)
    def test_malformed_plan_fails_before_factory(self):
        for p in (PenPlan((((0,0),(20,30)),),(0,0,20,30),1,0,0),PenPlan((((500,500),(600,600)),),(0,0,600,600),1,0,0),PenPlan((((500,500),(600,600)),),(500,500,600,600),1,0,1)):
            with self.assertRaises(ValueError):PenRun(lambda:self.fail('Unexpected USB access')).run(p,lambda:True)
    def test_batch_and_transport_fault(self):
        p=prepare_pen_plan(job([[(30+i/5,30+i/5) for i in range(35)]]));d=MockPen();PenRun(lambda:d).run(p,lambda:True);self.assertEqual(sum(c.startswith('D') for c in d.sent),34)
        class Broken(MockPen):
            def write(self,blob):
                if blob.startswith(b'D'):raise TimeoutError('mock timeout')
                return super().write(blob)
        d=Broken()
        with self.assertRaises(TimeoutError):PenRun(lambda:d).run(p,lambda:True)
        self.assertTrue(d.closed);self.assertNotIn('M0,0',d.sent)
    def test_gui_confirmation(self):
        with tempfile.TemporaryDirectory() as t:
            dev=FakeDevice();app=Atelier(Path(t)/'catalogue.json',seed=False,device=dev);app.withdraw()
            mock=MockPen();called=[];app.pen_panel.factory=lambda:(called.append(True),mock)[1]
            app.original=job()
            try:
                panel=app.pen_panel;app.tabs.select(panel);app.update();panel.start();self.assertEqual(called,[])
                for var in (panel.confirm_paper,panel.confirm_setup,panel.confirm_clear,panel.confirm_exclusive):var.set(True)
                with patch('pen_panel.messagebox.askyesno',return_value=False):panel.start()
                self.assertEqual(called,[])
                def ask(title,*args,**kwargs):
                    if title=='Confirmer le mouvement':return True
                    self.assertNotIn('D500,900',mock.sent);self.assertTrue(app.machine.connect_btn.instate(['disabled']));app.machine.run(lambda:self.fail('Unexpected test'),lambda _:None)
                    with patch('atelier.messagebox.showinfo') as notice:app.on_close();notice.assert_called_once()
                    return True
                with patch('pen_panel.messagebox.askyesno',side_effect=ask):
                    panel.start();deadline=time.monotonic()+10
                    while panel.busy and time.monotonic()<deadline:app.update();time.sleep(.02)
                self.assertFalse(panel.busy);self.assertTrue(mock.closed);self.assertIn('Tracé terminé',panel.status.get());self.assertEqual(called,[True]);self.assertEqual(dev.calls,[])
            finally:app.on_close()
