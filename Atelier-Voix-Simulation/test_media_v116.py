import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import mcp_curio as m
from usb_guard import USBGuard

class Sim:
    def __init__(self,tp='200',tr='0',fw='CURIO 2 V1.16',first=(0,0,10),last=None,status='0'):
        self.responses={b'FG\x03':fw,b'TP1\x03':tp,b'TR1\x03':tr,b'\x1b\x15':'0,0'}
        self.calls=[]
        self.positions=iter([first,first if last is None else last])
        self.st=status
        self.closed=False
    def _query(self,cmd):
        self.calls.append(cmd)
        r=self.responses[cmd]
        if isinstance(r,Exception):raise r
        return r
    def position(self):return next(self.positions)
    def status(self):return (self.st,)
    def close(self):self.closed=True

class Media(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
    def read(self,dev):
        with patch.object(m,'USB',USBGuard(self.root/'test.db',lambda:dev,True)),patch.object(m,'ROOT',self.root),patch.object(m,'DATA',self.root):
            return m.TOOLS['lire_media_v116'][1]()
    def test_isolated(self):
        for tp,tr in [('200','0'),('5','1'),('-1','0')]:
            dev=Sim(tp,tr)
            result=self.read(dev)
            self.assertEqual(dev.calls,list(dev.responses))
            self.assertTrue(dev.closed)
            self.assertIsNone(result['epaisseur_mm'])
            self.assertFalse(result['maintien_confirme'] or result['mesure_fraiche'] or result['mouvement_demande'])
    def test_interrupt(self):
        for dev in [Sim(tp=''),Sim(tr='2'),Sim(tp=TimeoutError()),Sim(fw='CURIO 2 V1.12'),Sim(last=(1,0,10))]:
            with self.assertRaises((RuntimeError,TimeoutError)):self.read(dev)
            self.assertTrue(dev.closed)
            self.assertEqual(dev.calls,list(dev.responses)[:len(dev.calls)])
    def test_home_jitter_allowed_and_distinct_errors(self):
        for pos in [(0,0,10),(1,0,10),(0,1,10),(1,1,10)]:
            dev=Sim(first=pos,last=pos)
            result=self.read(dev)
            self.assertEqual(result['position_finale'],pos)
            self.assertTrue(dev.closed)
        with self.assertRaisesRegex(RuntimeError,'firmware détecté : CURIO 2 V1.12'):
            self.read(Sim(fw='CURIO 2 V1.12'))
        with self.assertRaisesRegex(RuntimeError,'état brut : 1'):
            self.read(Sim(status='1'))
        with self.assertRaisesRegex(RuntimeError,r'\[2, 0, 10\]'):
            self.read(Sim(first=(2,0,10)))
        with self.assertRaisesRegex(RuntimeError,r'\[0, 0, 11\]'):
            self.read(Sim(first=(0,0,11)))
    def test_disabled(self):
        with self.assertRaises(ValueError):USBGuard(self.root/'test.db',lambda:self.fail(),False).lire_media()
