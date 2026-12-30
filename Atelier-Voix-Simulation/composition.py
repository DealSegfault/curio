import json,math
from pathlib import Path

def composer(m,texte,zone,mode):
    from plan import prepare_job
    from support import validate
    data=json.loads(texte)
    items=data['objets']
    gap=data['ecart']
    if not isinstance(items,list) or not 1<=len(items)<=40 or not isinstance(gap,(int,float)) or not 0<=gap<=305:raise ValueError("Composition invalide")
    l,t,r,b=zone["zone_mm"]
    groups=[];boxes=[]
    for i,item in enumerate(items,1):
        x,y,w,rot,mirror=[item[k] for k in ("x","y","width","rotation","mirror")]
        if not all(type(v) in (float,int) and math.isfinite(v) for v in (x,y,w)) or not 0<w<=305 or rot not in (0,90,180,270) or type(mirror)!=bool:raise ValueError("Dimensions invalides")
        path=m.source(item["id"])
        groups_source=None
        lissage=item.get("lissage",0.06)
        if not isinstance(lissage,(int,float)) or isinstance(lissage,bool) or not math.isfinite(lissage) or not 0<=lissage<=0.5:
            raise ValueError(f"Motif {i} : lissage invalide (0 à 0,5 mm).")
        if "methode" in item:
            from traces_auto import methods
            _,options=methods(path,w,item.get("pointe",.35),lissage)
            if item["methode"] not in options:raise ValueError(f"Motif {i} : actualise le choix du tracé.")
            groups_source=options[item["methode"]][1]
        part=prepare_job(path,mode=mode,width=w,rotation=rot,mirror=mirror,center=(0,0),keep_order=True,source_groups=groups_source)
        if "methode" not in item and lissage>0:
            from traces_auto import simplify_paths
            for block in part["blocs"]:
                block["paths"]=simplify_paths(block["paths"],lissage)
        a,c,d,e=validate(part,zone["support"])["bounds"]
        span=e-c if rot in (90,270) else d-a
        if span<=0:raise ValueError("Motif sans largeur mesurable")
        scale=w/span
        X,Y=x+(d-a)*scale,y+(e-c)*scale
        if x<l or y<t or X>r+1e-8 or Y>b+1e-8:raise ValueError(f"Motif {i} hors zone utile. Déplace-le ou réduis-le.")
        for j,(u,v,U,V) in enumerate(boxes,1):
            if max(x-U,u-X,y-V,v-Y)<gap-1e-8:raise ValueError(f"Motifs {j} et {i} trop proches. Écart requis {gap:g} mm.")
        boxes.append([x,y,X,Y])
        for block in part["blocs"]:
            paths=[[(max(l,min(r,x+(px-a)*scale)),max(t,min(b,y+(py-c)*scale))) for px,py in path] for path in block["paths"]]
            groups.append((str(i)+" "+str(block["nom"]),paths))
    job=prepare_job("Planche.svg",source_groups=groups,budget=1)
    job["source"]=str(m.source(items[0]["id"])) if len(items)==1 else f"Planche de {len(items)} motifs"
    job["composition"]=data
    return job,boxes
