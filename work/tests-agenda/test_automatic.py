"""Offline automatic-analysis tests, no hardware connection."""
import tempfile,unittest,time
from pathlib import Path
from PIL import Image,ImageDraw
from automatic import analyze_image,quick_analyze
from atelier import Atelier
from plan import prepare_job
from route import edges
from test_unified import FakeDevice
class Tests(unittest.TestCase):
    def test_analysis(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'sample.png';im=Image.new('L',(220,300),255);d=ImageDraw.Draw(im);d.rectangle((20,25,200,270),outline=0,width=3);d.ellipse((45,50,175,195),outline=0,width=2)
            for i in range(90,160,3):d.line((50,i,95,i),fill=0,width=1)
            for i in range(5,200,9):d.point((i,290),fill=0)
            im.save(p);before=p.read_bytes();a=analyze_image(p,100,.35);self.assertEqual(p.read_bytes(),before);self.assertTrue(any(c['method']=='axe' for c in a['candidates']));self.assertTrue(any(c['method']=='equilibre' for c in a['candidates']));self.assertTrue(all(0<=c['metrics']['dense_pct']<=100 for c in a['candidates']));self.assertEqual(quick_analyze(p,100,.35)['width_mm'],100);chosen=next(c for c in a['candidates'] if c['method']==a['info']['recommendation']);groups=[('test',chosen['paths'])];j=prepare_job(p,source_groups=groups,keep_order=True);k=prepare_job(p,source_groups=groups);self.assertEqual(edges(j['blocs'][0]['paths']),edges(k['blocs'][0]['paths']))
    def test_photo(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'tone.png';im=Image.new('L',(140,200));im.putdata([50+round(150*x/139) for y in range(200) for x in range(140)]);im.save(p);a=analyze_image(p,100,.35);self.assertTrue(a['info']['tonal']);self.assertEqual(a['info']['recommendation'],'hachures')
    def test_gui_auto(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'image.png';im=Image.new('L',(90,90),255);ImageDraw.Draw(im).rectangle((10,10,75,75),outline=0,width=3);im.save(p);dev=FakeDevice();app=Atelier(Path(td)/'catalogue.json',seed=False,device=dev);app.withdraw();app.update()
            def wait():
                end=time.monotonic()+15
                while app.busy and time.monotonic()<end:app.update();time.sleep(.03)
                self.assertFalse(app.busy)
            try:
                app.load_source(p);wait();self.assertIsNotNone(app.analysis,app.message.get());self.assertIsNotNone(app.original);self.assertTrue(len(app.analysis_panel.tree.get_children())>=2);app.analysis_panel.tree.selection_set('axe');app.analysis_panel.use();wait();self.assertEqual(app.candidate_choice,'axe');self.assertIsNotNone(app.original);app.compute(True);wait();self.assertIsNotNone(app.optimized,app.opt_message.get());self.assertEqual(dev.calls,[])
            finally:app.on_close()
if __name__=='__main__':unittest.main()
