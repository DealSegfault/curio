import sys,tempfile,unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
from usb_guard import USBGuard
class Device:
 def __init__(self,tool="0,0"):self.tool=tool;self.moved=False;self.closed=False
 def _query(self,v):return "CURIO 2 V1.12" if v.startswith(b"FG") else self.tool
 def status(self):return "0","fake"
 def position(self):return (0,0,10)
 def small_move_test(self,report):self.moved=True;return ((0,0,10),(100,100,10),(0,0,10))
 def close(self):self.closed=True
class Test(unittest.TestCase):
 def setUp(self):
    t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)/"lock"
    transport=ModuleType("pen_job")
    transport.ETX=b"\x03"
    self.enterContext(patch.dict(sys.modules,{"pen_job":transport}))
 def test_disabled(self):
    u=USBGuard(self.p,lambda:self.fail("hardware"),False)
    with self.assertRaises(ValueError):u.lire()
    with self.assertRaises(ValueError):u.essai_releve(lambda:True)
 def test_read(self):
    d=Device();u=USBGuard(self.p,lambda:d,True)
    self.assertTrue(u.lire()["deux_vides"]);self.assertFalse(d.moved);self.assertTrue(d.closed)
 def test_preflight(self):
    d=Device("7,0");u=USBGuard(self.p,lambda:d,True)
    with self.assertRaises(ValueError):u.essai_releve(lambda:False)
    self.assertFalse(d.closed)
    with self.assertRaises(RuntimeError):u.essai_releve(lambda:True)
    self.assertFalse(d.moved)
 def test_move(self):
    d=Device();u=USBGuard(self.p,lambda:d,True)
    u.essai_releve(lambda:True);self.assertTrue(d.moved);self.assertTrue(d.closed)
    with self.assertRaises(ValueError):u.essai_releve(lambda:False)
if __name__=="__main__":unittest.main()


class DisarmTest(unittest.TestCase):
    def test_no_device_access_for_motion_while_locked(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'manoeuvre.lock').touch()
            guard=USBGuard(root/'usb.db',lambda:self.fail('device opened'),True)
            with self.assertRaises(ValueError):guard.essai_releve(lambda:True)
            with self.assertRaises(ValueError):guard.mesurer_a4('blocked')
