def run():
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from math import isclose
    from time import monotonic,sleep
    from unittest.mock import patch
    from PIL import Image,ImageDraw
    from route import optimise,edges,dry
    from plan import prepare_job,write
    from sources import load_file
    import json
    from atelier import Atelier
    def check(name):print("OK",name)
    P=[[(7,3),(8,4)],[(8,4),(12,4)],[(2,3),(1,3)],[(20,10),(22,9),(20,10)]]
    Q=optimise(P);assert edges(P)==edges(Q) and len(Q)==3 and dry(Q)<=dry(P);check('raccord exact + orientations + conservation de chaque segment')
    with TemporaryDirectory() as td:
        d=Path(td);s=d/'motif.svg';s.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100"><g stroke="red" fill="none" transform="translate(5,6)"><path d="M1 1 C5 10 5 10 10 10 M12 12 L14 13"/></g><g stroke="blue" fill="none"><path d="M20 20 Q 24 10 28 20 A4 4 0 0 0 36 20"/></g><g display="none"><rect width="99" height="99"/></g></svg>')
        blocks=load_file(s);assert len(blocks)==2 and len(blocks[0][1])==2 and len(blocks[1][1])==1
        assert isclose(blocks[0][1][0][0][0],6) and isclose(blocks[0][1][0][0][1],7)
        assert len(blocks[0][1][0])>4 and len(blocks[1][1][0])>6;check('SVG cubic, quadratic, arc, transform, sous-chemins, calques et groupes cachés')
        j=prepare_job(s,keep_order=True,bloc=2,dx=3,dy=4);p=j['blocs'][0]['paths'][0]
        assert len(j['blocs'])==1 and abs(p[0][0]-23)<1e-7 and abs(p[0][1]-24)<1e-7;check('export du nouveau bloc seul + décalage XY')
        j=prepare_job(s,keep_order=True);assert [b['paths'] for b in j['blocs']]==[ps for _,ps in blocks];check('ordre source verrouillé')
        svg=d/'out.svg';write(j,svg);R=load_file(svg)
        for (_,a),(_,b) in zip(blocks,R):
            assert [len(p) for p in a]==[len(p) for p in b]
            assert all(abs(x-y)<1e-6 for p,q in zip(a,b) for u,v in zip(p,q) for x,y in zip(u,v))
        check('SVG réimporté : coordonnées et groupes')
        src=d/'cartouche.png';im=Image.new('RGB',(90,60),'white');dr=ImageDraw.Draw(im);dr.line((10,20,50,20),fill='black',width=3);im.save(src)
        for mode in ('axe','contour'):assert prepare_job(src,mode=mode)['blocs']
        check('PNG importé en axe et en contours')
        bad=d/'texte.svg';bad.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="10mm"><text>xx</text></svg>')
        try:load_file(bad)
        except ValueError:pass
        else:raise AssertionError('texte accepté silencieusement')
        check('objet SVG non géré refusé explicitement')
        raw=d/'source.json';raw.write_text(json.dumps(dict(width_mm=5,height_mm=5,origin_mm=[0,0],paths=[[[0,0],[20,20]],[[20,20],[50,60]]])))
        plan=prepare_job(raw)
        exported=d/'ok.curio.json';write(plan,exported);assert edges(load_file(raw)[0][1])==edges(load_file(exported)[0][1]);check('aller-retour natif Curio sans perte')
        app=Atelier();app.withdraw()
        with patch('atelier.filedialog.askopenfilename',return_value=str(s)):
            app.pick()
        app.go.invoke();timeout=monotonic()+20
        while app.busy and monotonic()<timeout:app.update();sleep(.02)
        assert app.job and len(app.canvas.find_all())>0,app.status.get()
        gui=d/'gui.json'
        with patch('atelier.filedialog.asksaveasfilename',return_value=str(gui)):app.savebtn.invoke()
        assert gui.exists() and json.loads(gui.read_text(encoding='utf-8'))['mesures']['apres']['traits']==3
        app.x.set('2');assert app.job is None;app.destroy();check('interface : ouvrir → calculer → aperçu → exporter ; modification invalide le résultat')
