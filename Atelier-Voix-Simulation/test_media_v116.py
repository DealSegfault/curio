import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import mcp_curio as m
from usb_guard import USBGuard

class Sim:
    def __init__(self,tp='200',tr='0',fw='CURIO 2 V1.16',last=(0,0,10)):
        self.responses={b'FG\x03':fw,b'TP1\x03':tp,b'TR1\x03':tr,b'\x1b\x15':'0,0'}
        self.calls=[]
        self.positions=iter([(0,0,10),last])
        self.closed=False
    def _query(self,cmd):
        self.calls.append(cmd)
        r=self.responses[cmd]
        if isinstance(r,Exception):raise r
        return r
    def position(self):return next(self.positions)
    def status(self):return ('0',)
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
    def test_disabled(self):
        with self.assertRaises(ValueError):USBGuard(self.root/'test.db',lambda:self.fail(),False).lire_media()
