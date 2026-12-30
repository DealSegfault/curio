"""Bounded local cache of source previews, no hardware or network."""
from pathlib import Path
from hashlib import sha256
from PIL import Image,ImageOps,ImageDraw
from sources import load_file
import os, threading, math
from tempfile import NamedTemporaryFile

MAX_FILES=300
MAX_SIDE=600
_lock=threading.Lock()

def fingerprint(source):
    p=Path(source).resolve();s=p.stat()
    return str(p),s.st_size,s.st_mtime_ns

def make_preview(source):
    p=Path(source)
    if p.suffix.lower() not in ('.svg','.json'):
        with Image.open(p) as im:
            im.draft('RGB',(MAX_SIDE,MAX_SIDE));im=ImageOps.exif_transpose(im).convert('RGBA')
            im.thumbnail((MAX_SIDE,MAX_SIDE),Image.Resampling.LANCZOS)
            bg=Image.new('RGBA',im.size,'white');bg.alpha_composite(im);return bg.convert('RGB')
    paths=[v for _,ps in load_file(p) for v in ps]
    if not paths or sum(map(len,paths))>500_000:raise ValueError('Aperçu vide ou trop complexe')
    xs,ys=zip(*(q for line in paths for q in line))
    if not all(map(math.isfinite,(*xs,*ys))):raise ValueError('Coordonnées non finies')
    span=max(max(xs)-min(xs),max(ys)-min(ys),.01);s=(MAX_SIDE-20)/span
    w=max(20,round((max(xs)-min(xs))*s)+20);h=max(20,round((max(ys)-min(ys))*s)+20)
    im=Image.new('RGB',(w,h),'white');d=ImageDraw.Draw(im)
    for line in paths:
        pts=[(10+(x-min(xs))*s,10+(y-min(ys))*s) for x,y in line]
        if len(pts)>=2:d.line(pts,fill='#253c3c',width=1)
    return im

def cached_preview(source,cache_root):
    root=Path(cache_root);root.mkdir(parents=True,exist_ok=True)
    identity=fingerprint(source);token=sha256(repr(identity).encode()).hexdigest();target=root/(token+'.png')
    try:
        with Image.open(target) as im:result=im.copy()
        os.utime(target,None);return result
    except (OSError,ValueError):pass
    result=make_preview(source)
    if fingerprint(source)!=identity:return result
    with _lock:
        try:
            with NamedTemporaryFile(dir=root,suffix='.tmp',delete=False) as f:tmp=Path(f.name)
            try:result.save(tmp,format='PNG');os.replace(tmp,target)
            finally:tmp.unlink(missing_ok=True)
            files=sorted(root.glob('*.png'),key=lambda p:p.stat().st_mtime,reverse=True)
            for stale in files[MAX_FILES:]:stale.unlink(missing_ok=True)
        except OSError:pass # source preview remains useful without cache
    return result
