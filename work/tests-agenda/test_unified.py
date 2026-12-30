"""Offline regression tests; never connects to or moves the machine."""
import json, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from catalog import Catalogue
from plan import prepare_job,write
from sources import load_file
from route import edges,dry
from atelier import Atelier,test_units,flat_paths

MOTIF='<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100"><g stroke="red" fill="none" transform="translate(5,6)"><path d="M1 1 C5 10 5 10 10 10 M12 12 L14 13"/></g><g stroke="blue" fill="none"><path d="M20 20 Q 24 10 28 20 A4 4 0 0 0 36 20"/></g><g display="none"><rect width="99" height="99"/></g></svg>'
class FakeDevice:
    def __init__(self):self.firmware='';self.calls=[]
    def close(self):self.calls.append('close');self.firmware=''
    def connect(self,port):self.calls.append(('connect',port));self.firmware='CURIO 2 V1.12';return self.firmware
    def status(self):self.calls.append('status');return '0','Prête'
    def position(self):return (0,0,10)
    def trace_empty(self,*args):raise AssertionError('No real motion test must be requested')

class TestUnified(unittest.TestCase):
    def test_catalogue(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);sub=p/'dessins';sub.mkdir();Image.new('RGB',(20,20),'white').save(sub/'Rosace.png');(p/'texte.txt').write_text('hello');cat=Catalogue(p/'catalogue.json');self.assertEqual(cat.add_folder(p),1);self.assertEqual(cat.add_folder(p),0);key,row=cat.search('rosace')[0];cat.favorite(key);self.assertEqual(len(cat.search(favorites=True)),1);cat.touch(row['path']);cat=Catalogue(cat.path);self.assertTrue(cat.items[key]['favorite']);cat.remove(key);self.assertTrue((sub/'Rosace.png').exists());self.assertEqual(len(cat.items),0)
    def test_plan_regression(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);src=p/'motif.svg';src.write_text(MOTIF,encoding='utf-8');groups=load_file(src);self.assertEqual(len(groups),2);self.assertAlmostEqual(groups[0][1][0][0][0],6);a=prepare_job(src,keep_order=True);b=prepare_job(src);self.assertEqual(edges(flat_paths(a)),edges(flat_paths(b)));self.assertLessEqual(dry(flat_paths(b)),dry(flat_paths(a))+1e-8);m=prepare_job(src,keep_order=True,bloc=2,dx=3,dy=4);self.assertAlmostEqual(m['blocs'][0]['paths'][0][0][0],23);out=p/'out.svg';write(b,out);self.assertEqual(len(load_file(out)),2)
            raw=p/'placed.json';raw.write_text(json.dumps(dict(width_mm=5,height_mm=5,origin_mm=[0,0],paths=[[[0,0],[20,20]],[[20,20],[50,60]]])));j=prepare_job(raw);out=p/'placed.curio.json';write(j,out);self.assertEqual(edges(load_file(raw)[0][1]),edges(load_file(out)[0][1]))
            img=p/'motif.png';im=Image.new('L',(50,40),255);ImageDraw.Draw(im).rectangle((5,5,20,20),fill=120);im.save(img);self.assertTrue(prepare_job(img,mode='contour',threshold=145));self.assertRaises(ValueError,prepare_job,img,mode='contour',threshold=50)
    def test_hardware_reduction(self):
        job=prepare_job(Path(__file__).parent/'reference-test.png',mode='contour',width=12);u=test_units(job);self.assertEqual(sum(map(len,u)),4);self.assertTrue(all(60<=v<=400 for p in u for q in p for v in q));self.assertRaises(ValueError,test_units,{'blocs':[{'paths':[[(0,0),(1,1)]]}]})
    def test_gui_workflow(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);img=p/'dessin.svg';img.write_text(MOTIF,encoding='utf-8');dev=FakeDevice();app=Atelier(p/'catalogue.json',seed=False,device=dev);app.withdraw();app.margin.set('0');app.update()
            def wait():
                deadline=time.monotonic()+25
                while app.busy and time.monotonic()<deadline:app.update();time.sleep(.02)
                self.assertFalse(app.busy)
            try:
                app.catalog.add(img);app.library.refresh();self.assertEqual(len(app.library.tree.get_children()),1);app.library.tree.selection_set('0');app.library.select();app.library.use();wait();self.assertIsNotNone(app.original,app.message.get());self.assertEqual(app.tabs.select(),str(app.creation));app.tabs.select(app.optimization);app.compute(True);wait();self.assertIsNotNone(app.optimized,app.opt_message.get());self.assertIs(app.machine.selected_job,app.optimized);self.assertEqual(dev.calls,[]);self.assertTrue(app.machine.trace_btn.instate(['disabled']));out=p/'result.json'
                with patch('atelier.filedialog.asksaveasfilename',return_value=str(out)):app.export(app.optimized)
                self.assertTrue(out.exists());self.assertEqual(json.loads(out.read_text(encoding='utf-8'))['format'],'atelier-route-mm-v1');app.x.set('2');self.assertIsNone(app.optimized);self.assertIsNone(app.machine.selected_job);self.assertEqual(dev.calls,[])
            finally:app.on_close()
if __name__=='__main__':unittest.main()
