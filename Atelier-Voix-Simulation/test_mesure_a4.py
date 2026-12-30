import uuid,unittest,tempfile
from pathlib import Path
from unittest.mock import patch,Mock
from test_media_v116 import Sim
from usb_guard import USBGuard
import mcp_curio as m

cmd=b"TP0,3000,3000\x03"
tools=b"\x1b\x15\x03"
class A4(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.key=str(uuid.uuid4())
        self.d=Sim('8','1',last=(3000,3000,10))
        self.d.link=Mock()
        self.d.link.write.return_value=None
        self.d.positions=iter([(3000,3000,10),(3000,3000,10),(0,0,10)])
        self.d.responses.update({tools:'0,0',cmd:'8'})
    def run_cycle(self):
        with patch.object(m,'USB',USBGuard(self.root/'usb.db',lambda:self.d,True)),patch.object(m,'ROOT',self.root),patch('time.sleep'):
            return m.TOOLS['mesurer_hauteur_a4'][1](self.key,True)
    def test_once(self):
        self.assertEqual(self.run_cycle()['position_finale'],(0,0,10))
        self.d.link.write.assert_called_once_with(b'M0,0\x03')
        self.d.positions=iter([(0,0,10)])
        with self.assertRaises(ValueError):self.run_cycle()
        self.assertEqual(self.d.calls.count(cmd),1)
    def test_block(self):
        self.d.responses[tools]='7,0'
        with self.assertRaises(ValueError):self.run_cycle()
        self.d.positions=iter([(0,0,10)])
        self.d.responses.update({tools:'0,0',b'TR1\x03':'0'})
        with self.assertRaises(ValueError):self.run_cycle()
        self.assertNotIn(cmd,self.d.calls)
    def test_mismatch(self):
        self.d.responses[cmd]='9'
        with self.assertRaises(RuntimeError):self.run_cycle()
    def test_timeout(self):
        self.d.responses[cmd]=TimeoutError()
        with self.assertRaises(TimeoutError):self.run_cycle()
        self.d.positions=iter([(0,0,10)])
        with self.assertRaises(ValueError):self.run_cycle()
        self.assertEqual(self.d.calls.count(cmd),1)
    def test_home_jitter(self):
        self.d.positions=iter([(1,1,10),(3000,3000,10),(1,1,10)])
        res=self.run_cycle()
        self.assertEqual(res['position_finale'],(1,1,10))
