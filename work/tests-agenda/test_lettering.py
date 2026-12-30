import tempfile,unittest,time,math
from pathlib import Path
from unittest.mock import patch
from lettering import create,export_svg,installed_fonts,font_paths
from sources import load_file
from atelier import Atelier
from test_unified import FakeDevice

class TestLettering(unittest.TestCase):
    def test_stencil_counters(self):
        for text in ('AOBPR0689','ÉTÉ À ROUEN 2026','L’ERMITE IX'):
            result=create(text,'Arial',15,0,True);i=result['info']
            self.assertEqual(i['font'],'Stencil');self.assertEqual(i['island_pixels'],0);self.assertAlmostEqual(i['height'],15)
            self.assertTrue(all(p[0]==p[-1] for p in result['paths']))
        normal=create('AOBPR0689','Arial',15,0,False);self.assertGreater(normal['info']['island_pixels'],0)
    def test_rotation_export_geometry(self):
        normal=create('AB08','Stencil',12,0,True);rot=create('AB08','Stencil',12,90,True)
        self.assertAlmostEqual(normal['info']['width'],rot['info']['height'],places=4)
        self.assertAlmostEqual(normal['info']['height'],rot['info']['width'],places=4)
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'lettres.svg';export_svg(rot,out);self.assertNotIn('<text',out.read_text(encoding='utf-8'));paths=[p for _,ps in load_file(out) for p in ps]
            self.assertEqual(len(paths),len(rot['paths']));self.assertTrue(all(p[0]==p[-1] for p in paths))
            xs,ys=zip(*(q for p in paths for q in p));self.assertAlmostEqual(max(xs)-min(xs),rot['info']['width'],places=3)
    def test_invalid_inputs(self):
        for text,height,angle in (('',10,0),('ABC',float('nan'),0),('ABC',0,0),('ABC',10,500),('ABC🚗',10,0),('A'*50,50,0)):
            with self.assertRaises(ValueError):create(text,'Stencil',height,angle,True)
    def test_gui_export_only(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);app=Atelier(p/'catalogue.json',seed=False,device=FakeDevice());app.withdraw();errors=[];app.report_callback_exception=lambda exc,v,tb:errors.append(v)
            try:
                panel=app.letter_panel;app.tabs.select(panel);panel.text.set('A O P R 108');panel.height.set('10');panel.go.invoke();end=time.monotonic()+15
                while panel.busy and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertIsNotNone(panel.result,panel.status.get());self.assertEqual(errors,[])
                out=p/'out.svg'
                with patch('letter_panel.filedialog.asksaveasfilename',return_value=str(out)):panel.save.invoke()
                self.assertTrue(out.is_file());self.assertEqual(app.machine.dev.calls,[]);self.assertIsNone(app.original)
                panel.angle.set('20');self.assertIsNone(panel.result);self.assertTrue(panel.save.instate(['disabled']))
            finally:app.on_close()
