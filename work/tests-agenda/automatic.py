"""Automatic raster-to-pen analysis, entirely local.

Physical estimates (not machine calibration). No AI model or hardware calls.
The original remains untouched; lighter candidates deliberately omit detail.
"""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFilter
from centerline import centerline
from vector import trace_contours

LABELS={'axe':'Axe fidèle','contour':'Contours','equilibre':'Axe allégé','clair':'Contours prioritaires','hachures':'Hachures espacées'}
RASTER={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'}


def load_gray(source,max_side=900):
    with Image.open(source) as image:
        image=ImageOps.exif_transpose(image).convert('RGBA'); base=Image.new('RGBA',image.size,'white');base.alpha_composite(image);gray=base.convert('L');gray.thumbnail((max_side,max_side),Image.Resampling.LANCZOS)
    return gray


def otsu(a):
    hist=np.bincount(a.ravel(),minlength=256).astype(float);p=hist/max(1,hist.sum());p1=np.cumsum(p);m=np.cumsum(p*np.arange(256));total=m[-1];den=p1*(1-p1);score=np.divide((total*p1-m)**2,den,out=np.zeros(256),where=den>1e-12)
    if not score.max():return 145
    indices=np.flatnonzero(score>=score.max()*.995);return int(np.clip(round(float(indices.mean())+1),35,225))


def local_mean(mask,radius):
    """Integral-image square mean, with zero padding; approximate physical neighbourhood."""
    r=max(1,int(radius));pad=np.pad(mask.astype(np.float32),r,mode='edge');integral=np.pad(pad,((1,0),(1,0))).cumsum(0,dtype=np.float64).cumsum(1,dtype=np.float64);k=2*r+1
    return (integral[k:,k:]-integral[:-k,k:]-integral[k:,:-k]+integral[:-k,:-k])/(k*k)


def parameters(gray,width,pen,forced_invert=False):
    if not(math.isfinite(width) and 1<=width<=305 and math.isfinite(pen) and .05<=pen<=3):raise ValueError('Largeur 1–305 mm ; diamètre du feutre 0,05–3 mm.')
    a=np.asarray(gray);h,w=a.shape;scale=width/w;edge=np.concatenate((a[0],a[-1],a[:,0],a[:,-1]))
    automatic_invert=bool(np.median(edge)<90 and np.mean(a<100)>.45)
    inv=bool(forced_invert or automatic_invert)
    if inv:a=255-a
    threshold=otsu(a);mask=a<threshold
    dark=float(mask.mean());mid=float(((a>40)&(a<220)).mean());white=float((a>=235).mean());contrast=float(np.percentile(a,95)-np.percentile(a,5))
    tonal=bool(mid>.42 and white<.42)
    r=max(1,round(1.0/scale));density=local_mean(mask,r);heavy=density>=.38
    thick=max(1,round(pen/scale));dilated=local_mean(mask,max(1,round(thick/2)))>0
    predicted=local_mean(dilated,r);dense=float((predicted>=.65).mean()*100)
    return a,mask,density,dict(width_mm=width,height_mm=h*scale,pen_mm=pen,px_mm=scale,threshold=threshold,inverted=inv,auto_inverted=automatic_invert,dark_pct=round(dark*100,1),midtones_pct=round(mid*100,1),white_pct=round(white*100,1),contrast=round(contrast,1),source_dense_pct=round(float(heavy.mean()*100),1),risk_dense_pct=round(dense,1),tonal=tonal)


def classify(info):
    if info['contrast']<45:return 'Contraste faible'
    if info['tonal']:return 'Photo / hachures'
    if info['risk_dense_pct']>=22:return 'Très dense'
    if info['risk_dense_pct']>=9:return 'Dense'
    return 'Favorable'


def quick_analyze(source,width=180.,pen=.35):
    gray=load_gray(source,600);_,_,_,info=parameters(gray,width,pen);return dict(info,category=classify(info),method='pré-analyse image (pas de tracé)')


def length(path):
    return sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(path,path[1:]))


def draw_path(draw,p,w,factor=1):
    if len(p)<2:return
    pixels=[(round(float(x)*factor),round(float(y)*factor)) for x,y in p];draw.line(pixels,fill=255,width=w,joint='curve')
    # Windows plotting uses a round pen. Approximate caps at native resolution.
    if w>1:
        r=(w-1)/2
        for x,y in (pixels[0],pixels[-1]):draw.ellipse((x-r,y-r,x+r,y+r),fill=255)
    if pixels[0]==pixels[-1] and len(set(pixels))==1:draw.point(pixels[0],fill=255)


def occupied_paths(paths,shape,density,info,strong=False):
    """Keep long strokes first, omit dots and redundant strokes in crowded areas.
    Strong mode may split strokes at dense textures; this is intentionally lossy.
    """
    h,w=shape;pen_px=max(1,round(info['pen_mm']/info['px_mm']));minimum=max(1.5,info['pen_mm']*(1.3 if strong else .8)/info['px_mm']);crowd=(density>= (.36 if strong else .43))
    original=[(length(p),p) for p in paths];original.sort(key=lambda t:-t[0]);canvas=Image.new('L',(w,h));draw=ImageDraw.Draw(canvas);out=[]
    for le,p in original:
        if le<minimum:continue # points, tiny fragments below useful pen scale
        pix=[(min(w-1,max(0,int(x))),min(h-1,max(0,int(y)))) for x,y in p];hot=[bool(crowd[y,x]) for x,y in pix];hot_pct=sum(hot)/len(hot)
        if strong and hot_pct>.75 and le*info['px_mm']<4.0:continue
        # When entirely inside a dense area, eliminate paths mostly over already kept ink.
        if hot_pct>(.65 if strong else .80):
            filled=canvas.load();overlap=sum(bool(filled[x,y]) for x,y in pix)/len(pix)
            if overlap>(.38 if strong else .72):continue
        if strong and hot_pct>.20:
            # Keep sparse spans, and dense spans only when they still cover nonredundant ink.
            # Do not clip long structural contours unless the dense stretch exceeds 4 mm.
            runs=[];start=0
            while start<len(p):
                ishot=hot[start];end=start+1
                while end<len(p) and hot[end]==ishot:end+=1
                piece=p[max(0,start-1):min(len(p),end+1)]
                if ishot and length(piece)*info['px_mm']>4 and hot_pct>.6:
                    filled=canvas.load();unique=sum(not filled[x,y] for x,y in pix[start:end])/max(1,end-start)
                    if unique<.55:start=end;continue
                if len(piece)>=2 and length(piece)>=minimum:runs.append(piece)
                start=end
            if len(runs)>1 or (runs and runs[0]!=p):
                for piece in runs:out.append(piece);draw_path(draw,piece,pen_px)
                continue
        out.append(p);draw_path(draw,p,pen_px)
    return out


def hatches(a,info):
    """Tonal rendering: line spacing is never below configured nib width × 2.2.
    Approximate horizontal/diagonal hatching, sparse only in mid/dark areas.
    """
    h,w=a.shape;step=max(3,round(max(.8,2.2*info['pen_mm'])/info['px_mm']));sm=np.asarray(Image.fromarray(a).filter(ImageFilter.GaussianBlur(radius=max(1,step/4))));out=[]
    def runs(points,threshold):
        part=[]
        for x,y in points:
            if sm[y,x]<threshold:part.append((x,y))
            else:
                if len(part)>=max(2,step//2):out.append([part[0],part[-1]])
                part=[]
        if len(part)>=max(2,step//2):out.append([part[0],part[-1]])
    for y in range(step//2,h,step):runs(((x,y) for x in range(w)),175 if y%(2*step)<step else 110)
    for offset in range(-h,w,step*2):runs(((x,x-offset) for x in range(max(0,offset),min(w,h+offset))),75)
    return out


def score(paths,mask,info,method):
    h,w=mask.shape;scale=info['px_mm'];factor=3;pen_px=max(1,round(factor*info['pen_mm']/scale));canvas=Image.new('L',(w*factor,h*factor));draw=ImageDraw.Draw(canvas)
    lengths=[];segments=0;closed=0
    for p in paths:
        lengths.append(length(p)*scale);segments+=len(p)-1;closed+=int(p[0]==p[-1] and len(p)>2);draw_path(draw,p,pen_px,factor)
    canvas=canvas.resize((w,h),Image.Resampling.BOX);simulated=np.asarray(canvas).astype(np.float32)/255;radius=max(1,round(1/scale));dense=local_mean(simulated,radius)>=.40
    # Source coverage tolerance is one pixel beyond the rough nib simulation.
    near=np.asarray(canvas.filter(ImageFilter.MaxFilter(3)))>24
    source_count=int(mask.sum());coverage=float((near&mask).sum()*100/max(1,source_count));outside=float(simulated[~mask].sum()*100/max(1,simulated.sum()))
    metrics=dict(method=method,label=LABELS[method],traits=len(paths),segments=int(segments),closed=int(closed),open=int(len(paths)-closed),dots=sum(v<1e-10 for v in lengths),short=sum(v<info['pen_mm'] for v in lengths),length_mm=round(sum(lengths),1),coverage_pct=round(coverage,1),outside_pct=round(outside,1),ink_pct=round(float(simulated.mean()*100),1),dense_pct=round(float(dense.mean()*100),1))
    preview=ImageOps.invert(canvas)
    return dict(method=method,paths=[[(float(x)*scale,float(y)*scale) for x,y in p] for p in paths],metrics=metrics,preview=preview)


def analyze_image(source,width=180.,pen=.35,forced_invert=False):
    gray=load_gray(source,1500);a,mask,density,info=parameters(gray,width,pen,forced_invert)
    if mask.sum()==0:raise ValueError('Image sans trait détectable.')
    info['category']=classify(info);info['optimizer_limit']=6000
    # Broad photographic shadows are not line art; avoid skeletonizing solid tones.
    if info['tonal'] and max(gray.size)>900:
        gray=load_gray(source,900);a,mask,density,info=parameters(gray,width,pen,forced_invert);info['category']=classify(info);info['optimizer_limit']=6000
    axis=[] if info['tonal'] or info['dark_pct']>48 else centerline(mask);candidates=[];info['omissions']=[]
    def add(key,p):
        if p:candidates.append(score(p,mask,info,key))
    add('axe',axis)
    try:
        contour=[p+[p[0]] for p in trace_contours(Image.fromarray(a),info['threshold'],False)]
        add('contour',contour)
    except ValueError as exc:info['omissions'].append('Contours : '+str(exc))
    if info['source_dense_pct']>=5 and not info['tonal']:
        # Preserve thin strokes in sparse areas and suppress fine hatching only in dense areas.
        im=Image.fromarray(a);pixel=info['px_mm'];r=max(.45,min(1.0,.4*pen/pixel))
        for key,sigma,strict,limit in [('equilibre',r,min(120,info['threshold']-25),.32),('clair',r*1.35,min(108,info['threshold']-40),.24)]:
            blur=np.asarray(im.filter(ImageFilter.GaussianBlur(radius=sigma)));filtered=(mask & (density<limit))|(blur<max(25,strict));paths=centerline(filtered)
            add(key,[p for p in paths if length(p)*pixel>=max(.4,pen)])
    else:
        add('equilibre',occupied_paths(axis,a.shape,density,info,False));add('clair',occupied_paths(axis,a.shape,density,info,True))
    if info['tonal'] or not axis:add('hachures',hatches(a,info))
    if not candidates:raise ValueError('Aucune trajectoire utilisable détectée.')
    by={c['method']:c for c in candidates};faithful=by.get('axe',candidates[0])['metrics'];recommended=candidates[0];reason='Axe des traits : conserve les détails détectés.'
    if (info['tonal'] or not axis) and 'hachures' in by:recommended=by['hachures'];reason='L’image contient des tons continus ; les hachures espacées évitent les aplats.'
    else:
        # Prefer a legible candidate within the existing optimiser limit, with an explicit trade-off.
        for key in ('equilibre','clair'):
            if key not in by:continue
            c=by[key];m=c['metrics'];enough=m['coverage_pct']>=max(35,faithful['coverage_pct']*.55)
            if enough and (m['dense_pct']+1<faithful['dense_pct'] or m['traits']<faithful['traits']*.70) and m['traits']<=6000:
                recommended=c;reason='Réduit les levées de feutre et/ou les zones chargées ; des détails sont volontairement omis.';break
        if recommended['metrics']['traits']>6000:reason+=' Plus de 6 000 traits : l’optimisation de ce bloc reste limitée.'
    info['height_fits']=info['height_mm']<=305;info['recommendation']=recommended['method'];info['reason']=reason
    return dict(info=info,original=Image.fromarray(a),candidates=candidates)
