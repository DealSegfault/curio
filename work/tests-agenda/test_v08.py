import tempfile,unittest,time,json
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from support import placement,validate
from previews import cached_preview
from catalog import Catalogue
from plan import prepare_job
from route import edges
from atelier import Atelier,flat_paths
from test_unified import FakeDevice,MOTIF

class TestV08(unittest.TestCase):
    def test_preflight_rows(self):
        from preflight import rows
        d=rows([215,300,10,0,0],'1,2','feutre','1','1','1','2')
        self.assertIn('215 × 300 × 1.2 mm',d[0][1]);self.assertEqual(d[1][1],'195 × 280 mm');self.assertEqual(d[-1][1],'Non accessible');self.assertIn('hors connexion',d[-2][1])
        ready=rows([215,300,10,0,0],'1,2','','','','','1',True,'Prête · 18:02:03')
        self.assertEqual(ready[-2][1],'Prête · 18:02:03');self.assertEqual(ready[-1][1],'Non accessible')
        with self.assertRaises(ValueError):rows([215,300,10,0,0],'-1','','','','','1')
        with self.assertRaises(ValueError):rows([215,300,10,0,0],'1,2','','','','','1.5')
    def test_preflight_gui_never_queries_device(self):
        with tempfile.TemporaryDirectory() as t:
            dev=FakeDevice();app=Atelier(Path(t)/'catalogue.json',seed=False,device=dev);app.withdraw()
            try:
                panel=app.preflight;app.tabs.select(panel);app.update();self.assertEqual(len(panel.tree.get_children()),9);panel.tool.set('Pointe sèche');panel.carriage.set('1');panel.speed.set('2');panel.force.set('1');panel.passes.set('3');app.update()
                vals=[panel.tree.item(i,'values') for i in panel.tree.get_children()];self.assertEqual(vals[2][1],'Pointe sèche');self.assertEqual(vals[-1][1],'Non accessible');self.assertEqual(dev.calls,[])
            finally:app.on_close()
    def test_preview_cache(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);f=p/'draw.svg';f.write_text(MOTIF,encoding='utf-8')
            cache=p/'cache';a=cached_preview(f,cache)
            self.assertLess(min(a.getextrema()[0]),255);self.assertEqual(len(list(cache.glob('*.png'))),1)
            b=cached_preview(f,cache);self.assertEqual(a.tobytes(),b.tobytes())
            f.write_text(MOTIF.replace('M1 1','M2 3'),encoding='utf-8')
            cached_preview(f,cache);self.assertEqual(len(list(cache.glob('*.png'))),2)
            pic=p/'test.png';im=Image.new('RGB',(800,400),'white');ImageDraw.Draw(im).line((3,4,500,200),fill='red',width=4);im.save(pic)
            self.assertEqual(cached_preview(pic,cache).size,(600,300))
    def test_catalog_persistence(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);f=p/'Épreuve.svg';f.write_text(MOTIF,encoding='utf-8');g=p/'second.svg';g.write_text(MOTIF,encoding='utf-8')
            c=Catalogue(p/'catalogue.json');c.add(f);c.add(g);key=c.search('epreuve')[0][0];c.annotate(key,'Pointe fine','zinc éclairé');c.touch(f);c.favorite(key);c.settings(f,{'width':'120'});c.record_export(f,g)
            self.assertEqual(len(c.search('eclaire',recent=True)),1);self.assertEqual(len(c.search(recent=True)),1)
            h=p/'reprise.svg';f.rename(h);new=c.relink(key,h);c2=Catalogue(c.path);self.assertEqual(c2.items[new]['settings']['width'],'120');self.assertTrue(c2.items[new]['favorite']);self.assertEqual(c2.items[new]['exports'][0]['path'],str(g.resolve()));self.assertTrue(h.exists())
            c2.remove(new);self.assertTrue(h.exists())
    def test_placement_and_mirror(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'motif.svg';f.write_text(MOTIF,encoding='utf-8')
            s=placement(215,300,10);a=prepare_job(f,keep_order=True);v=validate(a,s)
            self.assertEqual(v['usable'],[195,280]);self.assertFalse(v['ok'])
            b=prepare_job(f,keep_order=True,dx=10,dy=10,mirror=True)
            self.assertTrue(validate(b,s)['ok']);p=flat_paths(a);q=flat_paths(b);axis=min(x for r in p for x,y in r)+max(x for r in p for x,y in r)
            for x1,x2 in zip(p,q):
                for (x,y),(xx,yy) in zip(x1,x2):self.assertAlmostEqual(xx,axis-x+10);self.assertAlmostEqual(yy,y+10)
            c=prepare_job(f,dx=10,dy=10,mirror=True);self.assertEqual(edges(flat_paths(b)),edges(flat_paths(c)))
            with self.assertRaises(ValueError):placement(215,300,155)
    def test_gui_catalogue_and_placement(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);f=p/'a.svg';f.write_text(MOTIF,encoding='utf-8');g=p/'b.svg';g.write_text(MOTIF,encoding='utf-8')
            dev=FakeDevice();app=Atelier(p/'catalogue.json',seed=False,device=dev);app.withdraw();errors=[];app.report_callback_exception=lambda exc,value,tb:errors.append(value)
            def wait(pred):
                end=time.monotonic()+15
                while not pred() and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertTrue(pred(),app.message.get())
            try:
                app.catalog.add(f);app.catalog.add(g);app.library.refresh();app.library.tree.selection_set('0');app.library.select();wait(lambda:app.library._preview_image is not None)
                app.library.use();wait(lambda:not app.busy);self.assertTrue(app.original['placement']['ok']);self.assertTrue(app.centered.get());app.centered.set(False);app.compute(False);wait(lambda:not app.busy);self.assertFalse(app.original['placement']['ok']);self.assertIsNone(app.machine.selected_job)
                app.center_support();wait(lambda:not app.busy);self.assertTrue(app.original['placement']['ok'])
                app.x.set('12');app.y.set('12');app.compute(False);wait(lambda:not app.busy);self.assertTrue(app.original['placement']['ok']);self.assertIsNotNone(app.machine.selected_job)
                app.load_source(g);wait(lambda:not app.busy);self.assertEqual(app.x.get(),'0')
                app.load_source(f);wait(lambda:not app.busy);self.assertEqual(app.x.get(),'12');self.assertEqual(dev.calls,[])
                app.library.recent.set(True);app.library.refresh();self.assertEqual(len(app.library.tree.get_children()),2);self.assertEqual(errors,[])
            finally:app.on_close()
