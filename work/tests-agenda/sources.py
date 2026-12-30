"""Lecture locale (aucun pilote, aucune connexion)."""
import json, math, sys, os
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image
from vector import prepare,trace_contours
from centerline import centerline
def load_file(filename,mode='axe',width=100,threshold=145,invert=False):
    file=Path(filename);ext=file.suffix.lower()
    if ext=='.json':
        d=json.loads(file.read_text(encoding='utf-8-sig'))
        if d.get('format')=='atelier-route-mm-v1':
            return [(str(b['nom']),[[(float(x),float(y)) for x,y in p] for p in b['paths']]) for b in d['blocs']]
        if not all(k in d for k in ('width_mm','height_mm','origin_mm','paths')):raise ValueError("Format JSON inconnu.")
        return [('Feutre', [[(x/20,y/20) for x,y in p] for p in d['paths']])]
    if ext=='.svg':return svg(file)
    with Image.open(file) as im:gray=prepare(im)
    if not math.isfinite(width) or not 0<width<=305:raise ValueError("Largeur de l'image : entre 0 et 305 mm.")
    scale=width/gray.width
    if not 1<=threshold<=254:raise ValueError('Seuil : entre 1 et 254.')
    if mode=='axe':
        mask=np.asarray(gray)<threshold
        paths=centerline(~mask if invert else mask)
    elif mode=='contour':paths=[p+[p[0]] for p in trace_contours(gray,threshold,invert)]
    else:raise ValueError('Mode de vectorisation inconnu.')
    return [('Feutre',[[(x*scale,y*scale) for x,y in p] for p in paths])]
def svg(file):
    sys.path.append(str(Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Inkscape/share/inkscape/extensions'))
    import inkex
    from inkex.bezier import cspsubdiv
    data=file.read_bytes()
    if b'<!DOCTYPE' in data.upper():raise ValueError('SVG avec DOCTYPE non pris en charge.')
    from lxml import etree
    top=etree.fromstring(data,parser=etree.XMLParser(resolve_entities=False,no_network=True,remove_comments=True))
    root=inkex.load_svg(etree.tostring(top)).getroot()
    if any(n.tag.endswith('}style') for n in top.iter() if isinstance(n.tag,str)):raise ValueError("Styles CSS : convertir les styles en attributs de présentation dans Inkscape.")
    for key in ('width','height'):
        if '%' in root.get(key,''):raise ValueError('SVG : spécifier des dimensions physiques non relatives.')
    w,h=root.viewport_width,root.viewport_height
    box=root.get_viewbox()
    if root.get('viewBox') is None:box=[0,0,w,h]
    x,y,vw,vh=box
    if min(w,h,vw,vh)<=0:raise ValueError('Dimensions SVG manquantes.')
    align=root.get('preserveAspectRatio','xMidYMid meet').strip()
    if align not in ('xMidYMid meet','xMidYMid','none'):raise ValueError('Alignement SVG non pris en charge.')
    sx=w/vw;sy=h/vh
    if align!='none':sx=sy=min(sx,sy)
    dx=(w-vw*sx)/2;dy=(h-vh*sy)/2;mm=25.4/96
    groups=[];seq=0;last=None
    def visit(el,group):
        nonlocal seq,last
        if not isinstance(el.tag,str):return
        t=etree.QName(el.tag).localname
        if t in ('metadata','desc','title','namedview','defs'):return
        style=dict(el.specified_style()) if hasattr(el,'specified_style') else {}
        get=lambda k,d=None: str(style.get(k,el.get(k,d)))
        if get('display')=='none' or get('visibility') in ('hidden','collapse') or float(get('opacity','1'))==0:return
        if any(get(k,'none')!='none' for k in ('clip-path','mask','filter','stroke-dasharray','marker-start','marker-mid','marker-end')):raise ValueError('Masque, pointillés ou effets : convertir en chemins simples avant import.')
        if t=='svg' and el is not root:raise ValueError('SVG imbriqué : aplatir dans Inkscape.')
        if t in ('svg','g'):
            if t=='g':seq+=1;group=seq
            for child in el:visit(child,group)
            return
        if t not in ('path','polyline','polygon','line','rect','circle','ellipse'):
            raise ValueError(f"Élément {t} non pris en charge : convertir en chemins dans Inkscape.")
        if get('stroke','none')=='none' and get('fill','black')=='none':return
        key=(group,get('stroke','none'),get('fill','black'),get('stroke-width','1'),get('opacity','1'))
        path=el.path.transform(el.composed_transform())
        csp=path.to_superpath()
        cspsubdiv(csp,.025/(max(sx,sy)*mm))
        if last!=key:
            groups.append((f'Bloc {len(groups)+1}',[]));last=key
        for sp in csp:
            pts=[(((q[1][0]-x)*sx+dx)*mm,((q[1][1]-y)*sy+dy)*mm) for q in sp]
            if len(pts)>=2:groups[-1][1].append(pts)
    visit(root,0)
    return [(g,p) for g,p in groups if p]
