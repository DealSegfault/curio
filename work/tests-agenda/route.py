"""Optimisation hors ligne de polylignes en millimètres, pour un seul feutre par bloc."""
import math
from collections import Counter, defaultdict
from time import perf_counter
import numpy as np

HOME=(0.,0.)
dist=math.dist

def edges(paths):
    return Counter(tuple(sorted((a,b))) for p in paths for a,b in zip(p,p[1:]))

def dry(paths,start=HOME,end=HOME):
    return sum(dist(a[-1],b[0]) for a,b in zip([[start]]+paths,paths+[[end]]))

def metrics(paths):
    return dict(traits=len(paths),cycles_stylo=len(paths),encre_mm=sum(dist(a,b) for p in paths for a,b in zip(p,p[1:])),vide_mm=dry(paths))

def join(paths):
    # Only join at identical endpoints of degree two (never draw a shortcut).
    active=dict(enumerate(paths))
    nbr=defaultdict(set)
    for k,p in active.items():
        if p[0]!=p[-1]:
            for q in (p[0],p[-1]): nbr[q].add(k)
    for q in list(nbr):
        if len(nbr[q])!=2: continue
        i,j=sorted(nbr[q]);a=active[i];b=active[j]
        for k,p in ((i,a),(j,b)):
            for e in (p[0],p[-1]): nbr[e].discard(k)
        if a[-1]!=q:a=a[::-1]
        if b[0]!=q:b=b[::-1]
        p=a+b[1:];active[i]=p;del active[j]
        if p[0]!=p[-1]:
            for e in (p[0],p[-1]):nbr[e].add(i)
    return list(active.values())

def nn(p,start):
    a=np.array([v[0] for v in p],dtype=float);b=np.array([v[-1] for v in p],dtype=float)
    used=np.zeros(len(p),dtype=bool);cur=start;out=[]
    for _ in p:
        d=((a-cur)**2).sum(axis=1); e=((b-cur)**2).sum(axis=1)
        ds=np.minimum(d,e);ds[used]=np.inf;i=int(ds.argmin())
        used[i]=True;q=p[i] if d[i]<=e[i] else p[i][::-1]
        out.append(q);cur=q[-1]
    return out

def norm(a):return np.hypot(a[:,0],a[:,1])

def improve(p,start,end,limit):
    # 2-opt (inverts order and directions), 1-or-opt relocation, closed-loop seams.
    # Best improving moves only. Every intermediate result is valid.
    n=len(p)
    for step in range(160):
        if perf_counter()>limit:break
        changed=False
        for i,path in enumerate(p):
            if path[0]==path[-1] and len(path)>3:
                v=np.array(path[:-1]);u=start if i==0 else p[i-1][-1];w=end if i==n-1 else p[i+1][0]
                scores=norm(v-u)+norm(v-w);k=int(scores.argmin())
                if scores[0]-scores[k]>1e-8:
                    p[i]=path[k:-1]+path[:k+1];changed=True
        a=np.array([v[0] for v in p],dtype=float);b=np.array([v[-1] for v in p],dtype=float)
        prev=np.vstack((start,b[:-1]));nxt=np.vstack((a[1:],end));left=norm(prev-a);right=norm(nxt-b)
        best=1e-8;move=None
        # Exploit non-overlapping improving 2-opt moves within one sweep
        i=0
        while i<n:
            gains=left[i]+right[i:]-norm(prev[i]-b[i:])-norm(a[i]-nxt[i:])
            j=i+int(gains.argmax())
            if gains[j-i]>1e-8:
                p[i:j+1]=[v[::-1] for v in reversed(p[i:j+1])];changed=True;i=j+2
            else:i+=1
        if changed:continue
        u=np.vstack((start,b));v=np.vstack((a,end));base=norm(u-v)
        for i in range(n):
            saving=left[i]+right[i]-dist(prev[i],nxt[i])
            cost=norm(u-a[i])+norm(v-b[i])-base
            rev=norm(u-b[i])+norm(v-a[i])-base
            val=saving-np.minimum(cost,rev);val[i:i+2]=-np.inf
            k=int(val.argmax())
            if val[k]>best:
                best=val[k];move=(i,k,rev[k]<cost[k])
        if move is None:break
        i,k,rev=move;item=p.pop(i);p.insert(k-(k>i),item[::-1] if rev else item)
    return p

def optimise(paths,start=HOME,end=HOME,budget=6):
    if not paths:return []
    merged=join(paths)
    if len(merged)>6000:raise ValueError("Plus de 6 000 traits dans un bloc : séparer le dessin en calques.")
    limit=perf_counter()+budget
    route=nn(merged,start)
    # Seed with actual original as well: nearest neighbor is not always better.
    seeds=sorted([merged,route],key=lambda p:dry(p,start,end))
    first=improve(seeds[0].copy(),start,end,limit)
    best=min([first,*seeds],key=lambda p:dry(p,start,end))
    if perf_counter()<limit and seeds[0]!=seeds[1]:
        second=improve(seeds[1].copy(),start,end,limit)
        best=min([best,second],key=lambda p:dry(p,start,end))
    if dry(best,start,end)>dry(paths,start,end)+1e-8:best=paths
    if edges(best)!=edges(paths):raise RuntimeError("Échec du contrôle de géométrie.")
    return best
