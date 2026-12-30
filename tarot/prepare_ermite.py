from PIL import Image,ImageOps,ImageDraw
import numpy as np
from pathlib import Path
from math import hypot
import json
from collections import defaultdict
root=Path(r'D:\Curio2-REA-Diagnostic\tarot')
source=next(Path.home().joinpath('Downloads').glob('*hermite vector 2.png'))
im=ImageOps.mirror(Image.open(source).convert('L'))
a=np.array(im)
y,x=np.where(a<170)
im=im.crop((x.min(),y.min(),x.max()+1,y.max()+1))
im.thumbnail((1500,1500),Image.Resampling.LANCZOS)
a=np.asarray(im)<170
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
 if len(path)>3:
  paths.append(rdp(path))
# order nearest endpoint from upper left
out=[];cur=(0,0)
while paths:
 i,rev=min(((i,rev) for i,p in enumerate(paths) for rev in (0,1)),key=lambda t:(paths[t[0]][-1 if t[1] else 0][0]-cur[0])**2+(paths[t[0]][-1 if t[1] else 0][1]-cur[1])**2)
 path=paths.pop(i)
 if rev:path.reverse()
 out.append(path);cur=path[-1]
w,h=im.size;s=260/(h-1);width=(w-1)*s;xoff=115-width/2;yoff=25
coords=[[[round(xoff*20+x*s*20),round(yoff*20+y*s*20)] for x,y in path] for path in out]
assert all(400<=x<=4200 and 400<=y<=5700 for path in coords for x,y in path)
drawlen=sum(hypot(a[0]-b[0],a[1]-b[1]) for p in coords for a,b in zip(p,p[1:]))/20
data=dict(width_mm=width,height_mm=260,origin_mm=[xoff,yoff],paths=coords,length_mm=drawlen)
(root/'Ermite-A4-trace.json').write_text(json.dumps(data))
svg='<svg xmlns="http://www.w3.org/2000/svg" width="%.3fmm" height="260mm" viewBox="0 0 %d %d"><g fill="none" stroke="black" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">'%(width,w,h)
for p in out:svg+='<polyline points="'+' '.join('%d,%d'%tuple(q) for q in p)+'"/>'
(root/'Ermite-A4-trace.svg').write_text(svg+'</g></svg>')
preview=Image.new('RGB',(w,h),'white');d=ImageDraw.Draw(preview)
for p in out:d.line(p,fill='black',width=2)
preview.thumbnail((500,850));preview.save(root/'Ermite-apercu.png')
print(json.dumps(dict(width=width,height=260,origin=[xoff,yoff],paths=len(coords),points=sum(map(len,coords)),draw_length_mm=drawlen)))
