"""Préparation seule. Une méthode par motif, avec les mêmes chemins en aperçu et en validation."""
from functools import lru_cache
import base64,io,math
from pathlib import Path

def _rdp(pts,tol):
    n=len(pts)
    if n<3 or tol<=0:return list(pts)
    keep=[False]*n
    keep[0]=keep[n-1]=True
    stack=[(0,n-1)]
    t2=tol*tol
    while stack:
        a,b=stack.pop()
        if b-a<=1:continue
        ax,ay=pts[a];bx,by=pts[b]
        dx,dy=bx-ax,by-ay
        seg2=dx*dx+dy*dy
        max_d2=-1.0;idx=a
        for i in range(a+1,b):
            px,py=pts[i]
            if seg2<=1e-12:
                d2=(px-ax)*(px-ax)+(py-ay)*(py-ay)
            else:
                t=((px-ax)*dx+(py-ay)*dy)/seg2
                if t<0.0:t=0.0
                elif t>1.0:t=1.0
                cx,cy=ax+t*dx,ay+t*dy
                d2=(px-cx)*(px-cx)+(py-cy)*(py-cy)
            if d2>max_d2:max_d2=d2;idx=i
        if max_d2>t2:
            keep[idx]=True
            stack.append((a,idx))
            stack.append((idx,b))
    return [pts[i] for i in range(n) if keep[i]]

def simplify_paths(paths,tol_mm):
    """Simplifie les micro-segments (Ramer-Douglas-Peucker) en préservant les coins et boucles fermées."""
    if not tol_mm or tol_mm<=0:return paths
    out=[]
    for line in paths:
        pts=list(line)
        if len(pts)<3:
            if len(pts)>=2 and pts[0]!=pts[-1]:out.append(pts)
            continue
        if pts[0]==pts[-1] and len(pts)>=4:
            x0,y0=pts[0]
            far=max(range(1,len(pts)-1),key=lambda i:(pts[i][0]-x0)**2+(pts[i][1]-y0)**2)
            left=_rdp(pts[:far+1],tol_mm)
            right=_rdp(pts[far:],tol_mm)
            simp=left[:-1]+right
        else:
            simp=_rdp(pts,tol_mm)
        if len(simp)>=2 and any(p!=simp[0] for p in simp[1:]):
            out.append(simp)
    return out

def _count_pts(groups):
    return sum(len(line) for _,lines in groups for line in lines)

@lru_cache(maxsize=6)
def _methods(path,stamp,width,pen,simplify=0.06):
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
    out={}
    for k,(label,groups) in methods.items():
        raw_pts=_count_pts(groups)
        if simplify>0:
            new_groups=[]
            for name,lines in groups:
                sl=simplify_paths(lines,simplify)
                if sl:new_groups.append((name,sl))
            if new_groups:groups=new_groups
        kept_pts=_count_pts(groups)
        out[k]=(label,groups,raw_pts,kept_pts)
    return info,out

def methods(path,width,pen,simplify=0.06):
    path=Path(path)
    if not 1<=width<=285 or not .05<=pen<=3:raise ValueError("Dimensions invalides")
    simplify=round(float(simplify),4)
    if not math.isfinite(simplify) or not 0<=simplify<=0.5:raise ValueError("Lissage invalide (0 à 0,5 mm)")
    stat=path.stat()
    if stat.st_size>100_000_000:raise ValueError("Fichier trop volumineux")
    return _methods(path,stat.st_mtime_ns,width,pen,simplify)

def preview(path,width,pen,simplify=0.06):
    from PIL import Image,ImageDraw
    info,options=methods(path,width,pen,simplify)
    rows=[]
    for key,entry in options.items():
        label,groups=entry[0],entry[1]
        raw_pts=entry[2] if len(entry)>2 else _count_pts(groups)
        kept_pts=entry[3] if len(entry)>3 else raw_pts
        paths=[line for _,lines in groups for line in lines]
        if not paths:continue
        x,y=zip(*(p for line in paths for p in line))
        left,top=min(x),min(y)
        w,h=max(x)-left,max(y)-top
        if w<=0 or not math.isfinite(w+h):continue
        zoom=min(1400/max(w,h),1400)
        im=Image.new("L",(max(1,1+round(w*zoom)),max(1,1+round(h*zoom))),255)
        draw=ImageDraw.Draw(im)
        for line in paths:
            draw.line([((a-left)*zoom,(b-top)*zoom) for a,b in line],0,width=1)
        buf=io.BytesIO()
        im.save(buf,format="PNG")
        rows.append(dict(key=key,label=label,count=len(paths),points=kept_pts,rawPoints=raw_pts,ratio=max(h/w,.001),image=base64.b64encode(buf.getvalue()).decode()))
    if not rows:raise ValueError("Aucune largeur mesurable.")
    return dict(category=info["category"],recommended=info["recommendation"],reason=info.get("reason",""),rows=rows)
