import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import mcp_curio as m
from test_pen_job import MockPen,job,PROFILE
from pen_job import PenRun
from pilotage import preparer

class Feutre(unittest.TestCase):
 def test_dessin(self):
    data=job([[(25,25),(25.001,25)],[(40,40),(50,50)]])
    with tempfile.TemporaryDirectory() as tmp,patch.object(m,'ROOT',Path(tmp)),patch('atelier_dot.presence',return_value={'usb_present':True}),patch.object(m.USB,'enabled',True),patch.object(m,'source',return_value='test'),patch('plan.prepare_job',return_value=data),patch('atelier_dot.subprocess.Popen') as proc,patch.object(m.USB,'cancel'):
        result=m.TOOLS['valider_travail'][1]('id',10,False,0,profil='papier_feutre',support_largeur_mm=200,support_hauteur_mm=200)
        self.assertEqual((result['points_isoles'],result['traits']),(1,1))
        m.TOOLS['executer_travail'][1](vitesse=2)
        raw=json.loads(proc.return_value.stdin.write.call_args.args[0])
        for operation in ['travail','essai','perimetre']:
            ready,plan=preparer(raw,operation)
            self.assertEqual(plan.skipped_zero,0)
            self.assertEqual(ready['vitesse_feutre'],2)
            dev=MockPen()
            with patch('test_pen_job.PROFILE',PROFILE+('!2,1',)):
                PenRun(lambda:dev).run(plan,lambda:True,speed=ready['vitesse_feutre'],perimeter_only=operation=='perimetre')
            self.assertIn('!2,1',dev.sent)
            self.assertNotIn('!1,1',dev.sent)
            self.assertIn('FX1,1',dev.sent)
            if operation=='perimetre':self.assertFalse(any(c.startswith('D') for c in dev.sent))
 def test_invalid(self):
    for speed in [0,11,-1,True,1.5]:
        with self.assertRaises(ValueError):m.TOOLS['executer_travail'][1](vitesse=speed)
    with self.assertRaises(ValueError):preparer(job([[(25,25),(25.001,25)]]),'travail')
 def test_speed_5_reporting_run(self):
    from panneau_dot import make_reporting_run
    data=job([[(25,25),(35,35)]])
    with tempfile.TemporaryDirectory() as tmp,patch.object(m,'ROOT',Path(tmp)),patch('atelier_dot.presence',return_value={'usb_present':True}),patch.object(m.USB,'enabled',True),patch.object(m,'source',return_value='test'),patch('plan.prepare_job',return_value=data),patch('atelier_dot.subprocess.Popen') as proc,patch.object(m.USB,'cancel'):
        result=m.TOOLS['valider_travail'][1]('id',10,False,0,profil='papier_feutre',support_largeur_mm=200,support_hauteur_mm=200)
        self.assertEqual(result['vitesses_feutre'],list(range(1,11)))
        m.TOOLS['executer_travail'][1](vitesse=5)
        raw=json.loads(proc.return_value.stdin.write.call_args.args[0])
        ready,plan=preparer(raw,'travail')
        self.assertEqual(ready['vitesse_feutre'],5)
        dev=MockPen()
        ReportingRun=make_reporting_run(PenRun)
        with patch('test_pen_job.PROFILE',PROFILE+('!5,1','J0','H','TR0,0')):
            ReportingRun(lambda:dev).run(plan,lambda:True,speed=5)
        self.assertIn('!5,1',dev.sent)
        self.assertIn('J0',dev.sent)
        self.assertIn('H',dev.sent)
        self.assertNotIn('!1,1',dev.sent)
