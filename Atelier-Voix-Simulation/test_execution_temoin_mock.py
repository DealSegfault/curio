import unittest
from execution_temoin_mock import run_mock,MockCut,PREFLIGHT
from temoin_decoupe import Witness,plan
from test_temoin_decoupe import ARGS
CHECKS={k:True for k in PREFLIGHT}
class TestMockExecution(unittest.TestCase):
 def test_end_to_end_and_log(self):
    events=[]
    m=MockCut()
    p=run_mock(plan(**ARGS),CHECKS,m,audit=events.append)
    self.assertEqual(p["statut"],"simulation_terminee")
    self.assertEqual(p["position_synthetique"],[0,0,True]);self.assertEqual(m.profile["profondeur"],2)
    self.assertFalse(p["envoi_physique"]);self.assertIsNone(p["observation_physique"])
    self.assertEqual(len([c for c in m.calls if isinstance(c,tuple)]),8)
    self.assertTrue(all(x["source"]=="maquette synthetique" and not x["envoi_physique"] for x in events))
 def test_missing_preflight(self):
    m=MockCut()
    with self.assertRaises(ValueError):run_mock(plan(**ARGS),CHECKS|{"origine_verifiee":False},m)
    self.assertEqual(m.calls,[])
 def test_stale_offset_read_error(self):
    for fault in ("stale","offset","read","move"):
      with self.subTest(fault=fault):
        m=MockCut();m.fault=fault
        p=run_mock(plan(**ARGS),CHECKS,m)
        self.assertEqual(p["statut"],"erreur")
        self.assertFalse(p["origine_synthetique_confirmee"]);self.assertIsNone(p["position_synthetique"])
        self.assertEqual(m.calls[-1],"stop")
        self.assertFalse(p["reprise_automatique"])
 def test_stop_midway(self):
    m=MockCut()
    p=run_mock(plan(**ARGS),CHECKS,m,stop_requested=lambda:len(m.calls)>=4)
    self.assertEqual(p["statut"],"arretee");self.assertEqual(m.calls[-1],"stop")
    self.assertNotEqual(m.calls[-2],("move",0,0,True))
 def test_stop_error(self):
    m=MockCut();m.fault="stop"
    p=run_mock(plan(**ARGS),CHECKS,m,stop_requested=lambda:True)
    self.assertIn("arret non confirme",p["raison"])
    self.assertIsNone(p["position_synthetique"])
 def test_one_shot(self):
    w=Witness();p=w.prepare(**ARGS);c=w.confirm(p["code_apercu"],True)
    self.assertEqual(w.execute_mock(c["code_maquette"],CHECKS)["statut"],"simulation_terminee")
    with self.assertRaises(ValueError):w.execute_mock(c["code_maquette"],CHECKS)
 def test_invalidated(self):
    w=Witness();p=w.prepare(**ARGS);c=w.confirm(p["code_apercu"],True);w.cancel()
    with self.assertRaises(ValueError):w.execute_mock(c["code_maquette"],CHECKS)
 def test_no_real_adapter(self):
    with self.assertRaises(ValueError):run_mock(plan(**ARGS),CHECKS,object())
if __name__=="__main__":unittest.main()
