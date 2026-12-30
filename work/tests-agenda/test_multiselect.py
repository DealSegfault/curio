import tempfile,unittest,time
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from atelier import Atelier
from catalog import Catalogue
from test_unified import FakeDevice

def make(path,value=0):
    im=Image.new('L',(40,40),255);ImageDraw.Draw(im).line((2,2,35,35),fill=value,width=2);im.save(path);return path

class TestMulti(unittest.TestCase):
    def test_batch_and_dates(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);a,b,c=[make(p/(name+'.png')) for name in ('a','b','c')];cat=Catalogue(p/'catalogue.json')
            for f in (a,b,c):cat.add(f)
            keys={Path(row['path']).name:k for k,row in cat.items.items()}
            cat.items[keys['a.png']].pop('added');cat.items[keys['b.png']]['added']=1;cat.items[keys['c.png']]['added']=2
            order=[Path(r['path']).name for _,r in cat.search(order='Importés récemment')];self.assertEqual(order,['c.png','b.png','a.png'])
            before={f:f.read_bytes() for f in (a,b,c)}
            with patch.object(cat,'save',wraps=cat.save) as save:
                self.assertEqual(cat.remove_many([keys['a.png'],keys['c.png'],keys['a.png']]),2);save.assert_called_once()
            self.assertEqual(len(Catalogue(cat.path).items),1)
            for f,content in before.items():self.assertEqual(f.read_bytes(),content)
            with patch.object(cat,'save',side_effect=OSError('fake')):
                with self.assertRaises(OSError):cat.remove_many([keys['b.png']])
            self.assertIn(keys['b.png'],cat.items)
    def test_gui_multi_and_import_focus(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);a,b,c=[make(p/(name+'.png')) for name in ('a','b','c')];before={f:f.read_bytes() for f in (a,b,c)}
            dev=FakeDevice();app=Atelier(p/'catalogue.json',seed=False,device=dev);app.withdraw()
            try:
                lib=app.library;lib.query.set('no-match');lib.fav.set(True);lib.recent.set(True)
                with patch('atelier.filedialog.askopenfilenames',return_value=(str(a),str(b),str(c))):lib.add_files()
                self.assertEqual(lib.order.get(),'Importés récemment');self.assertEqual(lib.selected_keys(),[str(c.resolve()).casefold()]);self.assertEqual(lib.query.get(),'');self.assertFalse(lib.fav.get());self.assertFalse(lib.recent.get())
                end=time.monotonic()+5
                while lib._preview_image is None and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertIsNotNone(lib._preview_image)
                selected=[i for i,k in lib.keys.items() if k in (str(a.resolve()).casefold(),str(b.resolve()).casefold())]
                lib.tree.selection_set(selected);lib.select();self.assertEqual(len(lib.selected_keys()),2);self.assertEqual(lib.detail.get(),'2 dessins sélectionnés')
                for button in (lib.use_btn,lib.notes_btn,lib.star_btn,lib.relink_btn,lib.history_btn):self.assertTrue(button.instate(['disabled']))
                self.assertFalse(lib.remove_btn.instate(['disabled']));lib.use();self.assertIsNone(app.original)
                with patch('atelier.messagebox.askyesno',return_value=False):lib.remove()
                self.assertEqual(len(app.catalog.items),3);lib.refresh();self.assertEqual(len(lib.selected_keys()),2)
                with patch('atelier.messagebox.askyesno',return_value=True) as yes:
                    lib.remove();self.assertIn('2 référence',yes.call_args[0][1])
                self.assertEqual(len(app.catalog.items),1);self.assertFalse(lib.selected_keys())
                for f,content in before.items():self.assertEqual(f.read_bytes(),content)
                folder=p/'folder';folder.mkdir();d=make(folder/'d.png');e=make(folder/'e.png')
                with patch('atelier.filedialog.askdirectory',return_value=str(folder)):lib.add_folder()
                self.assertEqual(len(lib.selected_keys()),1);self.assertIn(lib.selected_keys()[0],[str(d.resolve()).casefold(),str(e.resolve()).casefold()])
                lib.select_all();self.assertEqual(len(lib.selected_keys()),3);self.assertEqual(dev.calls,[])
            finally:app.on_close()