from pathlib import Path
import math,json,collections as C
p=Path(r'D:\Curio2-REA-Diagnostic\Atelier-Curio-v0.5\Ermite-v05.curio.json')
P=[[tuple(q) for q in path] for path in json.loads(p.read_bytes())['paths']]
E=[(a,b) for l in P for a,b in zip(l,l[1:])]; V=set(a for l in P for a in l)
def gstat(split):
 parent={v:v for v in V}; degree=C.Counter();splitverts=0
 def find(x):
  while parent[x]!=x:x,parent[x]=parent[x],parent[parent[x]]
  return x
 for a,b in E:
  dx,dy=(b[0]-a[0],b[1]-a[1]);g=math.gcd(dx,dy)
  if not g:continue
  Q=[a]
  if split:
   for j in range(1,g):
    v=(a[0]+j*dx//g,a[1]+j*dy//g)
    if v in V:Q.append(v);splitverts+=1
  Q.append(b)
  for s,t in zip(Q,Q[1:]):
   parent[find(s)]=find(t);degree[s]+=1;degree[t]+=1
 odd=C.Counter()
 for v,n in degree.items():odd[find(v)]+=n%2
 return dict(components=len(odd), odd_vertices=sum(odd.values()), min_trails=sum(max(1,i//2) for i in odd.values()),zero_odd=sum(i==0 for i in odd.values()),t_splits=splitverts)
def ds(p,a,b):
 dx=b[0]-a[0];dy=b[1]-a[1];l2=dx*dx+dy*dy
 if l2==0:return math.dist(p,a)
 t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/l2))
 return math.hypot((p[0]-a[0])-t*dx,(p[1]-a[1])-t*dy)
def rdp(path,tol):
 keep={0,len(path)-1};stk=[(0,len(path)-1)]
 while stk:
  a,b=stk.pop()
  e,k=max(((ds(path[j],path[a],path[b]),j) for j in range(a+1,b)),default=(-1,-1))
  if e>tol+1e-10:keep.add(k);stk.extend([(a,k),(k,b)])
 I=sorted(keep);err=max((ds(path[j],path[i],path[k]) for i,k in zip(I,I[1:]) for j in range(i,k+1)),default=0.)
 return [path[i] for i in I],err
def stats(Q):
 return dict(points=sum(map(len,Q)),ink_mm=round(sum(math.dist(a,b) for path in Q for a,b in zip(path,path[1:]))/20,3),
 air_frames=math.ceil(sum(map(len,Q))/12)+1,draw_checks=sum(2+math.ceil((len(path)-1)/12) for path in Q)+1)
print(json.dumps(dict(g=gstat(False),g_split=gstat(True),baseline=stats(P),closed=sum(l[0]==l[-1] for l in P),duplicates=len(E)-len(set(tuple(sorted(e)) for e in E)))))
for tol in [0,.025,.05,.1,.15]:
 L=[rdp(path,tol*20) for path in P];qp=[s for s,_ in L]
 print(tol,stats(qp),'max_mm',round(max(err for _,err in L)/20,6))

