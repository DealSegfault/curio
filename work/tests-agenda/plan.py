import argparse,json,math,sys
from pathlib import Path
from xml.etree import ElementTree as ET
from sources import load_file
from route import metrics,optimise,edges
from support import duplicate_layout,validate as validate_support
def prepare_job(source,mode='axe',width=100,keep_order=False,budget=6,bloc=0,dx=0.,dy=0.,threshold=145,invert=False,source_groups=None,mirror=False,rotation=0,scale_factor=1.,center=None,duplicate=False,gap=10.,layout_support=None):
    groups=load_file(source,mode,width,threshold,invert) if source_groups is None else source_groups
    if not (math.isfinite(dx) and math.isfinite(dy)):raise ValueError('Décalage XY invalide.')
    if bloc:
        if not 1<=bloc<=len(groups):raise ValueError(f'Bloc inexistant : le document contient {len(groups)} bloc(s).')
        groups=[groups[bloc-1]]
    if rotation not in (0,90,180,270) or not math.isfinite(scale_factor) or not 0<scale_factor<=1:raise ValueError('Rotation : multiple de 90° ; facteur d’échelle 0–1.')
    if mirror or rotation or scale_factor!=1 or center is not None:
        points=[q for _,ps in groups for p in ps for q in p]
        if not points or any(not math.isfinite(v) for q in points for v in q):raise ValueError('Dessin vide ou coordonnées invalides.')
        xs,ys=zip(*points);cx=(min(xs)+max(xs))/2;cy=(min(ys)+max(ys))/2
        # Exact right-angle permutations, no trigonometric drift. Mirror before rotation.
        def transform(x,y):
            u=(x-cx)*scale_factor;v=(y-cy)*scale_factor
            if mirror:u=-u
            if rotation==90:u,v=-v,u
            elif rotation==180:u,v=-u,-v
            elif rotation==270:u,v=v,-u
            target=center if center is not None else (cx,cy)
            return (target[0]+u,target[1]+v)
        groups=[(n,[[transform(x,y) for x,y in p] for p in ps]) for n,ps in groups]
    layout=None
    if duplicate:
        if layout_support is None:raise ValueError('Support réel exigé pour la duplication.')
        groups,layout=duplicate_layout(groups,layout_support,gap,dx,dy)
    elif dx or dy:groups=[(n,[[(x+dx,y+dy) for x,y in p] for p in ps]) for n,ps in groups]
    old=[p for _,ps in groups for p in ps]
    if not old or any(len(p)<2 or any(not math.isfinite(v) for q in p for v in q) for p in old):raise ValueError("Aucun tracé utilisable, ou coordonnées invalides.")
    out=[];start=(0.,0.)
    for i,(name,paths) in enumerate(groups):
        end=groups[i+1][1][0][0] if i+1<len(groups) else (0.,0.)
        new=paths if keep_order else optimise(paths,start,end,budget/len(groups))
        out.append((name,new));start=new[-1][-1]
    combine=lambda g:[p for _,ps in g for p in ps]
    before=metrics(old);after=metrics(combine(out))
    if after['vide_mm']>before['vide_mm']+1e-8:out=groups;after=before.copy()
    if any(edges(a)!=edges(b) for (_,a),(_,b) in zip(groups,out)):raise RuntimeError('Segments modifiés.')
    stats=dict(avant=before,apres=after,gain_vide_pct=100*(1-after['vide_mm']/before['vide_mm']) if before['vide_mm'] else 0,
               borne_xy_100mm_s=(after['encre_mm']+after['vide_mm'])/100,
               scenario_50mm_s_et_035s_par_trait=(after['encre_mm']+after['vide_mm'])/50+.35*after['traits'])
    native=None
    if Path(source).suffix.lower()=='.json':
        src=json.loads(Path(source).read_text(encoding='utf-8-sig'))
        if 'origin_mm' in src and 'width_mm' in src and 'paths' in src:native={k:src[k] for k in ('origin_mm','width_mm','height_mm')}
        else:native=src.get('curio_original')
    if native and (bloc or dx or dy or mirror or rotation or scale_factor!=1 or center is not None or duplicate):
        xs,ys=zip(*(q for p in old for q in p));native=dict(origin_mm=[min(xs),min(ys)],width_mm=max(xs)-min(xs),height_mm=max(ys)-min(ys))
    blocks=[dict(nom=k,paths=p) for k,p in out]
    if layout:
        for i,b in enumerate(blocks):b['copy']='A' if i<layout['group_count'] else 'B'
    return dict(curio_original=native,format='atelier-route-mm-v1',usage='dessin-feutre-hors-ligne',source=Path(source).name,blocs=blocks,mesures=stats,duplicate=layout)
def selected_copy(job,choice):
    """Extract A/B without changing a single coordinate."""
    if choice=='Tous' or not job.get('duplicate'):return job
    letter=choice[0]
    if letter not in ('A','B'):raise ValueError('Exemplaire inconnu.')
    blocks=[b for b in job['blocs'] if b.get('copy')==letter]
    if not blocks:raise ValueError('Exemplaire introuvable.')
    paths=[p for b in blocks for p in b['paths']];m=metrics(paths)
    stats=dict(avant=m.copy(),apres=m.copy(),gain_vide_pct=0.,borne_xy_100mm_s=(m['encre_mm']+m['vide_mm'])/100,scenario_50mm_s_et_035s_par_trait=(m['encre_mm']+m['vide_mm'])/50+.35*m['traits'])
    result=dict(job,blocs=blocks,mesures=stats,copy_export=letter)
    if 'support' in job:result['placement']=validate_support(result,job['support'])
    if job.get('curio_original'):
        xs,ys=zip(*(q for p in paths for q in p));result['curio_original']=dict(origin_mm=[min(xs),min(ys)],width_mm=max(xs)-min(xs),height_mm=max(ys)-min(ys))
    return result
def write(job,destination):
    dst=Path(destination)
    if dst.name.lower().endswith('.curio.json'):
        if not job.get('curio_original'):raise ValueError('Le format Curio natif exige une source déjà placée au format machine. Utiliser SVG ou JSON.')
        pp=[[[round(x*20),round(y*20)] for x,y in p] for b in job['blocs'] for p in b['paths']]
        if any(not (0<=x<=6100 and 0<=y<=6100) for p in pp for x,y in p):raise ValueError('Coordonnées hors du plateau 305 × 305 mm.')
        if any(abs(v*20-round(v*20))>1e-7 for b in job['blocs'] for p in b['paths'] for q in p for v in q):raise ValueError('Coordonnées non représentables sans arrondi.')
        s=json.dumps(dict(job['curio_original'],paths=pp,length_mm=job['mesures']['apres']['encre_mm']))
    elif dst.suffix.lower()=='.json':s=json.dumps(job,ensure_ascii=False)
    elif dst.suffix.lower()=='.svg':
        points=[q for b in job['blocs'] for p in b['paths'] for q in p]
        x=min(0,min(q[0] for q in points));y=min(0,min(q[1] for q in points));w=max(.1,max(q[0] for q in points)-x);h=max(.1,max(q[1] for q in points)-y)
        root=ET.Element('svg',xmlns="http://www.w3.org/2000/svg",width=f'{w}mm',height=f'{h}mm',viewBox=f'{x} {y} {w} {h}')
        for i,b in enumerate(job['blocs']):
            g=ET.SubElement(root,'g',id=f'bloc-{i+1}',stroke='black',fill='none',attrib={'stroke-width':'0.2'})
            for p in b['paths']:ET.SubElement(g,'polyline',points=' '.join(f'{a:.9f},{v:.9f}' for a,v in p))
        s=ET.tostring(root,encoding='unicode')
    else:raise ValueError('Sortie : .json ou .svg.')
    dst.write_text(s,encoding='utf-8')
def main():
    a=argparse.ArgumentParser(description='Optimisation de dessin, sans machine.')
    a.add_argument('source');a.add_argument('sortie');a.add_argument('--ordre-source',action='store_true');a.add_argument('--mode',choices=['axe','contour'],default='axe');a.add_argument('--largeur',type=float,default=100);a.add_argument('--budget',type=float,default=6)
    a.add_argument('--bloc',type=int,default=0);a.add_argument('--dx',type=float,default=0);a.add_argument('--dy',type=float,default=0)
    args=a.parse_args()
    if Path(args.source).resolve()==Path(args.sortie).resolve():a.error('Ne pas écraser la source.')
    j=prepare_job(args.source,args.mode,args.largeur,args.ordre_source,args.budget,args.bloc,args.dx,args.dy);write(j,args.sortie);print(json.dumps(j['mesures'],indent=2))
if __name__=='__main__':main()
