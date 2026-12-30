import tempfile,unittest,time,math,json
from pathlib import Path
from unittest.mock import patch
from atelier import Atelier,flat_paths
from plan import prepare_job,write
from support import placement,validate
from route import edges
from sources import load_file
from test_unified import FakeDevice

SVG='<svg xmlns="http://www.w3.org/2000/svg" width="280mm" height="100mm" viewBox="0 0 280 100"><path d="M0 0 L280 0 L280 100 L90 70 Z" fill="none" stroke="black"/></svg>'
def dims(job):
    x,y=zip(*(q for p in flat_paths(job) for q in p));return max(x)-min(x),max(y)-min(y)
class TestPlacement(unittest.TestCase):
    def test_auto_shrink_never_enlarge(self):
        from support import auto_fit
        s=placement(215,300,10);self.assertEqual(auto_fit((0,0,100,100),s,0,.4),(0,.4));self.assertEqual(auto_fit((0,0,280,100),s,0,1),(90,1));angle,scale=auto_fit((0,0,300,300),s,0,1);self.assertEqual(angle,0);self.assertAlmostEqual(scale,195/300)
    def test_explicit_transform(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'wide.svg';p.write_text(SVG,encoding='utf-8')
            a=prepare_job(p,keep_order=True,mirror=True)
            r=prepare_job(p,keep_order=True,mirror=True,rotation=90)
            self.assertAlmostEqual(dims(r)[0],100);self.assertAlmostEqual(dims(r)[1],280)
            self.assertAlmostEqual(a['mesures']['apres']['encre_mm'],r['mesures']['apres']['encre_mm'])
            rr=prepare_job(p,keep_order=True,mirror=True,rotation=0)
            self.assertEqual(flat_paths(a),flat_paths(rr))
            s=placement(215,300,10);f=prepare_job(p,keep_order=True,scale_factor=195/280,center=(107.5,150))
            self.assertTrue(validate(f,s)['ok']);self.assertAlmostEqual(dims(f)[0],195);self.assertAlmostEqual(dims(f)[1],100*195/280)
            opt=prepare_job(p,scale_factor=195/280,center=(107.5,150));self.assertEqual(edges(flat_paths(f)),edges(flat_paths(opt)))
            for suffix in ('svg','json'):
                out=p.with_suffix('.out.'+suffix);write(f,out);path=[q for _,ps in load_file(out) for q in ps]
                xx,yy=zip(*(q for line in path for q in line));self.assertAlmostEqual(max(xx)-min(xx),195,places=5)
            raw=p.with_suffix('.json');raw.write_text(json.dumps({'width_mm':280,'height_mm':100,'origin_mm':[0,0],'paths':[[[0,0],[5600,0],[5600,2000],[0,0]]]}))
            n=prepare_job(raw,keep_order=True,rotation=90,center=(107.5,150));self.assertAlmostEqual(dims(n)[0],100);self.assertAlmostEqual(dims(n)[1],280);self.assertIsNotNone(n['curio_original'])
    def test_gui_library_center_rotate_fit(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);p=d/'wide.svg';p.write_text(SVG,encoding='utf-8');dev=FakeDevice();app=Atelier(d/'catalogue.json',seed=False,device=dev);app.withdraw()
            def wait():
                end=time.monotonic()+15
                while app.busy and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertFalse(app.busy);self.assertIsNotNone(app.original,app.message.get())
            try:
                app.catalog.add(p);app.library.refresh();app.library.tree.selection_set('0');app.library.select();app.library.use();wait()
                self.assertTrue(app.centered.get());self.assertEqual(app.fit_scale.get(),'1');self.assertEqual(app.rotation.get(),90);self.assertTrue(app.original['placement']['ok'])
                before=flat_paths(app.original)
                for i in range(4):app.rotate_btn.invoke();wait()
                self.assertEqual(app.rotation.get(),90);self.assertEqual(flat_paths(app.original),before)
                # Mirror immediately from already prepared geometry, without loading/vectorising.
                box=app.original['placement']['bounds'];length=app.original['mesures']['apres']['encre_mm']
                with patch('atelier.prepare_job',side_effect=AssertionError('unexpected vectorisation')),patch('atelier.load_file',side_effect=AssertionError('unexpected source read')):
                    app.mirror.set(True);self.assertIsNotNone(app.original);self.assertFalse(app.busy);self.assertEqual(app.original['placement']['bounds'],box);self.assertAlmostEqual(app.original['mesures']['apres']['encre_mm'],length)
                    self.assertTrue(app.original['mirror']);self.assertGreater(len(app.creation_canvas.find_all()),0)
                    app.mirror.set(False);self.assertEqual(flat_paths(app.original),before)
                for i in range(3):app.rotate_btn.invoke();wait()
                self.assertEqual(app.rotation.get(),0);self.assertFalse(app.original['placement']['ok']);self.assertIsNone(app.machine.selected_job)
                app.fit_btn.invoke();wait();self.assertTrue(app.original['placement']['ok']);self.assertAlmostEqual(float(app.fit_scale.get()),195/280);self.assertAlmostEqual(dims(app.original)[0],195)
                length=app.original['mesures']['apres']['encre_mm'];app.rotate_btn.invoke();wait();self.assertAlmostEqual(app.original['mesures']['apres']['encre_mm'],length)
                app.reset_size_btn.invoke();wait();self.assertEqual(app.fit_scale.get(),'1');self.assertEqual(app.rotation.get(),90);self.assertTrue(app.original['placement']['ok'])
                self.assertEqual(dev.calls,[])
            finally:app.on_close()