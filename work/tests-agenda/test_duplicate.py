import tempfile,unittest,time,json
from pathlib import Path
from unittest.mock import patch
from atelier import Atelier,flat_paths
from plan import prepare_job,selected_copy,write
from support import placement,validate,mirrored_job
from route import edges
from sources import load_file
from test_unified import FakeDevice

SVG='<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="180mm" viewBox="0 0 100 180"><path d="M0 0 L100 0 L60 180 Z" fill="none" stroke="black"/></svg>'
class TestDuplicate(unittest.TestCase):
    def test_exact_copies_and_gap(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'design.svg';p.write_text(SVG,encoding='utf-8');s=placement(215,300,10,5,0)
            j=prepare_job(p,keep_order=True,rotation=90,mirror=True,duplicate=True,gap=10,layout_support=s,dx=3,dy=2);j['support']=s;j['placement']=validate(j,s);j['mirror']=True;j['rotation']=90
            self.assertTrue(j['placement']['ok']);layout=j['duplicate'];a,b=layout['bounds']['A'],layout['bounds']['B'];self.assertAlmostEqual(b[1]-a[3],10)
            self.assertAlmostEqual((a[0]+a[2])/2,5+215/2+3);self.assertAlmostEqual((a[1]+b[3])/2,150+2)
            aa=selected_copy(j,'A (haut)');bb=selected_copy(j,'B (bas)');self.assertEqual(flat_paths(aa),[x for block in j['blocs'] if block['copy']=='A' for x in block['paths']]);self.assertEqual(flat_paths(bb),[x for block in j['blocs'] if block['copy']=='B' for x in block['paths']])
            for pa,pb in zip(flat_paths(aa),flat_paths(bb)):
                for (x,y),(xx,yy) in zip(pa,pb):self.assertAlmostEqual(x,xx);self.assertAlmostEqual(yy-y,b[1]-a[1])
            mirrored=mirrored_job(j,90);self.assertEqual(mirrored['duplicate']['bounds'],layout['bounds']);self.assertAlmostEqual(mirrored['mesures']['apres']['encre_mm'],j['mesures']['apres']['encre_mm'])
            for ch,expected in [('A (haut)',a),('B (bas)',b)]:
                selected=selected_copy(j,ch);bounds=validate(selected,s)['bounds'];self.assertEqual(bounds,expected)
                out=p.with_name(ch[0]+'.json');write(selected,out);self.assertEqual(flat_paths(selected),[[tuple(q) for q in line] for _,ps in load_file(out) for line in ps])
            opt=prepare_job(p,rotation=90,mirror=True,duplicate=True,gap=10,layout_support=s,dx=3,dy=2);self.assertEqual(edges(flat_paths(j)),edges(flat_paths(opt)))
            with self.assertRaises(ValueError):prepare_job(p,duplicate=True,gap=400,layout_support=s)
    def test_auto_shrink_and_gui_restore(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);p=d/'design.svg';p.write_text(SVG,encoding='utf-8');dev=FakeDevice();app=Atelier(d/'catalogue.json',seed=False,device=dev);app.withdraw()
            def wait():
                end=time.monotonic()+15
                while app.busy and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertFalse(app.busy);self.assertIsNotNone(app.original,app.message.get())
            try:
                app.load_source(p);wait();before=flat_paths(app.original);settings=[v.get() for v in (app.sw,app.sh,app.margin,app.sx,app.sy,app.x,app.y,app.rotation,app.mirror)]
                app.duplicate_btn.invoke();wait();self.assertTrue(app.original['placement']['ok']);layout=app.original['duplicate'];self.assertLess(layout['layout_scale'],1);self.assertAlmostEqual(layout['gap_mm'],10);self.assertEqual(settings,[v.get() for v in (app.sw,app.sh,app.margin,app.sx,app.sy,app.x,app.y,app.rotation,app.mirror)])
                a,b=layout['bounds']['A'],layout['bounds']['B'];self.assertAlmostEqual(b[1]-a[3],10)
                app.copy_export.set('B (bas)');self.assertEqual(layout,app.original['duplicate']);out=d/'bottom.json'
                with patch('atelier.filedialog.asksaveasfilename',return_value=str(out)):app.export(app.original)
                child=json.loads(out.read_text(encoding='utf-8'));self.assertEqual(child['copy_export'],'B');self.assertTrue(all(x['copy']=='B' for x in child['blocs']))
                self.assertEqual(validate(child,app.original['support'])['bounds'],b)
                app.duplicate_btn.invoke();wait();self.assertIsNone(app.original['duplicate']);self.assertEqual(flat_paths(app.original),before);app.load_source(out);wait();self.assertEqual(validate(app.original,app.original['support'])['bounds'],b);self.assertFalse(app.centered.get());self.assertEqual(dev.calls,[])
            finally:app.on_close()