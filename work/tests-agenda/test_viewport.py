import tempfile,unittest,time,json
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from atelier import Atelier,flat_paths,render_job
from test_unified import FakeDevice

SVG='<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100"><path d="M10 10 L90 20 L50 90 Z" fill="none" stroke="black"/></svg>'
class TestViewport(unittest.TestCase):
    def test_creation_zoom_independent_and_pan(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);p=d/'motif.svg';p.write_text(SVG,encoding='utf-8');dev=FakeDevice();app=Atelier(d/'catalogue.json',seed=False,device=dev);app.withdraw()
            try:
                app.load_source(p);end=time.monotonic()+10
                while app.busy and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertIsNotNone(app.original,app.message.get());before=json.dumps(app.original);cfg=app.config()
                canvas=app.creation_canvas;v=app.creation_view
                for w,h in ((1200,650),(720,430)):
                    with patch.object(canvas,'winfo_width',return_value=w),patch.object(canvas,'winfo_height',return_value=h):
                        def line():
                            return next(canvas.coords(i) for i in canvas.find_all() if canvas.type(i)=='line')
                        v.reset();a=line();v.change(2);b=line();self.assertAlmostEqual(b[2]-b[0],2*(a[2]-a[0]));self.assertAlmostEqual(b[3]-b[1],2*(a[3]-a[1]));self.assertEqual(v.label.get(),'200 %')
                        event=type('E',(),{'x':200,'y':150})()
                        v.press(event);v.move(type('E',(),{'x':240,'y':180})());v.release(event);c=line();self.assertAlmostEqual(c[0]-b[0],40);self.assertAlmostEqual(c[1]-b[1],30)
                        v.reset();self.assertEqual(v.label.get(),'100 %');self.assertEqual(line(),a);v.change(100);self.assertEqual(v.zoom,40);self.assertEqual(v.label.get(),'4000 %');v.reset()
                self.assertEqual(json.dumps(app.original),before);self.assertEqual(app.config(),cfg);self.assertEqual(dev.calls,[])
            finally:app.on_close()
    def test_bitmap_zoom_library_and_analysis(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);p=d/'drawing.png';im=Image.new('L',(100,80),255);ImageDraw.Draw(im).line((5,5,90,70),fill=0,width=2);im.save(p);before=p.read_bytes()
            dev=FakeDevice();app=Atelier(d/'catalogue.json',seed=False,device=dev);app.withdraw()
            try:
                app.catalog.add(p);app.library.refresh();app.library.tree.selection_set('0');app.library.select();end=time.monotonic()+5
                while app.library._preview_image is None and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertIsNotNone(app.library._preview_image)
                lib=app.library.preview_view
                with patch.object(lib.canvas,'winfo_width',return_value=420),patch.object(lib.canvas,'winfo_height',return_value=330):
                    lib.change(2);self.assertEqual(app.library.photo.width(),420);self.assertEqual(app.library.photo.height(),330);lib.reset()
                app.library.use();end=time.monotonic()+15
                while app.busy and time.monotonic()<end:app.update();time.sleep(.02)
                self.assertIsNotNone(app.analysis,app.message.get());self.assertIsNotNone(app.original)
                for c in app.analysis_panel.canvases:
                    with patch.object(c,'winfo_width',return_value=500),patch.object(c,'winfo_height',return_value=400):c.viewport.change(2);self.assertEqual(c.viewport.label.get(),'200 %');c.viewport.reset()
                self.assertEqual(p.read_bytes(),before);self.assertEqual(dev.calls,[])
            finally:app.on_close()