"""Physical support placement, in mm: no machine access."""
import math

def placement(width,height,margin,ox=0.,oy=0.):
    vals=(width,height,margin,ox,oy)
    if not all(map(math.isfinite,vals)) or width<=0 or height<=0 or margin<0 or 2*margin>=min(width,height) or ox<0 or oy<0 or ox+width>305 or oy+height>305:
        raise ValueError('Support/marges invalides : le support doit tenir sur le plateau 305 × 305 mm.')
    return dict(width=width,height=height,margin=margin,ox=ox,oy=oy)

def validate(job,support):
    paths=[p for b in job['blocs'] for p in b['paths']];xs,ys=zip(*(q for p in paths for q in p))
    x0,y0,x1,y1=min(xs),min(ys),max(xs),max(ys)
    s=support;m=s['margin'];left=s['ox']+m;top=s['oy']+m;right=s['ox']+s['width']-m;bottom=s['oy']+s['height']-m
    out=dict(ok=x0>=left-1e-8 and y0>=top-1e-8 and x1<=right+1e-8 and y1<=bottom+1e-8,bounds=[x0,y0,x1,y1],usable=[right-left,bottom-top],excess=[max(0,left-x0),max(0,top-y0),max(0,x1-right),max(0,y1-bottom)])
    return out

def message(v):
    w,h=v['usable'];head=f'Zone utile {w:g} × {h:g} mm. '
    if v['ok']:return head+'Dessin dans les marges.'
    return head+'Attention : dépassement des marges (gauche, haut, droite, bas : '+', '.join(f'{a:.1f}' for a in v['excess'])+' mm). Aucun essai machine avec ce plan.'

def auto_fit(bounds,support,rotation,scale):
    """Only shrink when necessary; prefer existing orientation if it already fits."""
    x0,y0,x1,y1=bounds;w=x1-x0;h=y1-y0
    uw=support['width']-2*support['margin'];uh=support['height']-2*support['margin']
    def ratio(a,b):return min(1.,uw/a if a>0 else 1.,uh/b if b>0 else 1.)
    same=ratio(w,h);turned=ratio(h,w)
    if same<1-1e-10 and turned>same+1e-10:return (rotation+90)%360,scale*turned
    return rotation,scale*same

def mirrored_job(job,rotation):
    """Reflect the already prepared, unoptimised paths about their current centre.
    Rotating the source swaps the horizontal/vertical reflection axis on screen."""
    from route import metrics
    buckets={}
    for b in job['blocs']:buckets.setdefault(b.get('copy'),[]).extend(b['paths'])
    axes={}
    for key,paths in buckets.items():
        xs,ys=zip(*(q for p in paths for q in p));axes[key]=(min(xs)+max(xs),min(ys)+max(ys))
    blocks=[]
    for b in job['blocs']:
        ax,ay=axes[b.get('copy')]
        paths=[[(x,ay-y) if rotation%180 else (ax-x,y) for x,y in p] for p in b['paths']]
        blocks.append(dict(b,paths=paths))
    metric=metrics([p for b in blocks for p in b['paths']])
    measures=dict(avant=metric.copy(),apres=metric.copy(),gain_vide_pct=0.,
                  borne_xy_100mm_s=(metric['encre_mm']+metric['vide_mm'])/100,
                  scenario_50mm_s_et_035s_par_trait=(metric['encre_mm']+metric['vide_mm'])/50+.35*metric['traits'])
    result=dict(job,blocs=blocks,mesures=measures,mirror=not job.get('mirror',False))
    result['placement']=validate(result,job['support'])
    return result
def duplicate_layout(groups,support,gap,dx=0.,dy=0.):
    """Two copies, above/below, in the same fixed plate coordinates.
    Existing XY fields are treated as shared displacement of the centred pair."""
    if not math.isfinite(gap) or gap<=0:raise ValueError('Espacement : indiquer une valeur positive en millimètres.')
    pts=[q for _,ps in groups for p in ps for q in p]
    if not pts or any(not math.isfinite(v) for q in pts for v in q):raise ValueError('Dessin vide ou coordonnées invalides.')
    xs,ys=zip(*pts);left,top,right,bottom=min(xs),min(ys),max(xs),max(ys);w=right-left;h=bottom-top
    uw=support['width']-2*support['margin']-2*abs(dx);uh=support['height']-2*support['margin']-2*abs(dy)
    if uw<=0 or uh<=gap:raise ValueError('Espacement ou décalages trop grands pour deux exemplaires dans la zone utile.')
    factor=min(1.,uw/w if w>0 else 1.,(uh-gap)/(2*h) if h>0 else 1.)
    cw,ch=w*factor,h*factor
    cx=support['ox']+support['width']/2+dx;cy=support['oy']+support['height']/2+dy
    x=cx-cw/2;ya=cy-ch-gap/2;yb=cy+gap/2
    result=[]
    for label,y in [('A',ya),('B',yb)]:
        for name,paths in groups:
            result.append((label+' · '+name,[[(x+(u-left)*factor,y+(v-top)*factor) for u,v in p] for p in paths]))
    return result,dict(gap_mm=gap,layout_scale=factor,group_count=len(groups),bounds={'A':[x,ya,x+cw,ya+ch],'B':[x,yb,x+cw,yb+ch]})