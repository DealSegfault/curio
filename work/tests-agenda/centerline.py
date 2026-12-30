import numpy as np
from math import hypot

def centerline(a):
    p=np.pad(a,1)
    for _ in range(100):
     changed=0
     for phase in (0,1):
      c=p[1:-1,1:-1]
      n=[p[:-2,1:-1],p[:-2,2:],p[1:-1,2:],p[2:,2:],p[2:,1:-1],p[2:,:-2],p[1:-1,:-2],p[:-2,:-2]]
      b=sum(x.astype(np.uint8) for x in n)
      t=sum((~n[i]&n[(i+1)%8]).astype(np.uint8) for i in range(8))
      if phase==0: mask=c&(b>=2)&(b<=6)&(t==1)&~(n[0]&n[2]&n[4])&~(n[2]&n[4]&n[6])
      else: mask=c&(b>=2)&(b<=6)&(t==1)&~(n[0]&n[2]&n[6])&~(n[0]&n[4]&n[6])
      changed+=mask.sum();c[mask]=False
     if not changed: break
    sk=p[1:-1,1:-1];pts={(int(x),int(y)) for y,x in zip(*np.where(sk))}
    g={}
    for x,y in pts:
     adj=set()
     for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(-1,-1),(1,-1)):
      q=(x+dx,y+dy)
      if q in pts and (not(dx and dy) or ((x+dx,y) not in pts and (x,y+dy) not in pts)):adj.add(q)
     if adj:g[(x,y)]=adj
    def popedge(a,b):
     g[a].remove(b);g[b].remove(a)
     if not g[a]:del g[a]
     if not g[b]:del g[b]
    def rdp(points,eps=.65):
     if len(points)<3:return points
     a=np.array(points[0]); b=np.array(points[-1]); p=np.array(points[1:-1]);d=b-a
     if np.dot(d,d)==0:dist=np.linalg.norm(p-a,axis=1)
     else: dist=np.linalg.norm(p-a-np.clip(((p-a)@d)/np.dot(d,d),0,1)[:,None]*d,axis=1)
     i=int(dist.argmax())
     if dist[i]<=eps:return [points[0],points[-1]]
     return rdp(points[:i+2],eps)[:-1]+rdp(points[i+1:],eps)
    paths=[]
    while g:
     start=next((k for k,v in g.items() if len(v)%2),next(iter(g)))
     path=[start];at=start;prev=None
     while at in g:
      cand=g[at]
      if prev is None: q=next(iter(cand))
      else:
       dx,dy=at[0]-prev[0],at[1]-prev[1]
       q=max(cand,key=lambda q:(dx*(q[0]-at[0])+dy*(q[1]-at[1]))/hypot(q[0]-at[0],q[1]-at[1]))
      popedge(at,q);path.append(q);prev,at=at,q
     if len(path)>=2:
      paths.append(path)
    
    paths.extend([[pt,pt] for pt in pts if all((pt[0]+x,pt[1]+y) not in pts for x,y in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(-1,-1),(1,-1)))])
    return paths
