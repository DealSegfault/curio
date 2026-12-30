"""Préparation seule. Une méthode par motif, avec les mêmes chemins en aperçu et en validation."""
from functools import lru_cache
import base64,io,math
from pathlib import Path

@lru_cache(maxsize=4)
def _methods(path,stamp,width,pen):
    from plan import prepare_job
    methods={}
    native=path.suffix.lower() in (".svg",".json")
    info={"category":"Source vectorielle","recommendation":"original","reason":""}
    if not native:
        from automatic import analyze_image
        try:
            result=analyze_image(path,width,pen)
            info=result["info"]
            for c in result["candidates"]:
                paths=[line for line in c["paths"] if len(line)>1 and any(p!=line[0] for p in line[1:])]
                if paths:methods[c["method"]]=(c["metrics"]["label"],[("Motif",paths)])
        except ValueError:
            info.update(category="Analyse simplifiée",recommendation="original")
    try:
        job=prepare_job(path,width=width,keep_order=True)
        methods["original"]=("Tracé d’origine" if native else "Axe classique",[(b["nom"],b["paths"]) for b in job["blocs"]])
    except ValueError:
        if native or not methods:raise
    if not methods:raise ValueError("Aucun tracé détecté sur cette image.")
    return info,methods

def methods(path,width,pen):
    path=Path(path)
    if not 1<=width<=285 or not .05<=pen<=3:raise ValueError("Dimensions invalides")
    stat=path.stat()
    if stat.st_size>100_000_000:raise ValueError("Fichier trop volumineux")
    return _methods(path,stat.st_mtime_ns,width,pen)

def preview(path,width,pen):
    from PIL import Image,ImageDraw
    info,options=methods(path,width,pen)
    rows=[]
    for key,(label,groups) in options.items():
        paths=[line for _,lines in groups for line in lines]
        if not paths:continue
        x,y=zip(*(p for line in paths for p in line))
        left,top=min(x),min(y)
        w,h=max(x)-left,max(y)-top
        if w<=0 or not math.isfinite(w+h):continue
        zoom=900/max(w,h)
        im=Image.new("L",(1+round(w*zoom),1+round(h*zoom)),255)
        draw=ImageDraw.Draw(im)
        for line in paths:
            draw.line([((a-left)*zoom,(b-top)*zoom) for a,b in line],0,width=1)
        buf=io.BytesIO()
        im.save(buf,format="PNG")
        rows.append(dict(key=key,label=label,count=len(paths),ratio=max(h/w,.001),image=base64.b64encode(buf.getvalue()).decode()))
    if not rows:raise ValueError("Aucune largeur mesurable.")
    return dict(category=info["category"],recommended=info["recommendation"],reason=info.get("reason",""),rows=rows)
