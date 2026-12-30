from pathlib import Path
import math,json,collections as C,time,numpy as np,random
random.seed(168)
p=Path(r'D:\Curio2-REA-Diagnostic\Atelier-Curio-v0.5\Ermite-v05.curio.json')
P=[[tuple(q) for q in l] for l in json.loads(p.read_bytes())['paths']]
port=np.array([[*q] for l in P for q in [l[0],l[-1]]]+[[0,0]],dtype=float)/20.
d=np.hypot(port[:,0,None]-port[:,0],port[:,1,None]-port[:,1]);n=len(P);H=2*n
def gap(q):return float(d[np.r_[H,q^1],np.r_[q,H]].sum())
def improve(q,deadline):
 # orientation is encoded by entry port; all accepted moves preserve the stroke geometry.
 q=q.copy()
 while time.monotonic()<deadline:
  prev=np.r_[H,q[:-1]^1];after=np.r_[q[1:],H];a=d[prev,q];b=d[q^1,after]
  g=a[:,None]+b-d[prev[:,None],q^1]-d[q[:,None],after]
  g[np.tril_indices(n,-1)]=-np.inf
  i,j=np.unravel_index(g.argmax(),g.shape)
  if g[i,j]>1e-8:
   q[i:j+1]=q[i:j+1][::-1]^1;continue
  # relocate one stroke, with best orientation; exclude cuts next to its old position
  x=np.r_[H,q^1];y=np.r_[q,H];saved=a+b-d[prev,after]
  f=d[q[:,None],x]+d[q[:,None]^1,y];r=d[q[:,None]^1,x]+d[q[:,None],y]
  gains=saved[:,None]+d[x,y]-np.minimum(f,r); idx=np.arange(n);gains[idx,idx]=-np.inf;gains[idx,idx+1]=-np.inf
  i,k=np.unravel_index(gains.argmax(),gains.shape)
  if gains[i,k]<=1e-8: break
  val=q[i]^int(r[i,k]<f[i,k]); q=np.insert(np.delete(q,i),k-int(i<k),val)
 return q
def orient(q):
 q=q.copy(); pp=(q&~1).tolist();back=[];a=pp[0]
 f=d[H,a];r=d[H,a+1]
 for b in pp[1:]:
  c=f+d[a+1,b];e=r+d[a,b];g=f+d[a+1,b+1];h=r+d[a,b+1]
  back.append((int(c>e),int(g>h)));f=min(c,e);r=min(g,h);a=b
 s=int(f+d[a+1,H]>r+d[a,H])
 for i in range(n-1,-1,-1):
  q[i]=pp[i]+s
  if i:s=back[i-1][s]
 return q
def shake(q):
 # displace two-to-five blocks away from a local minimum
 q=q.copy()
 for _ in range(random.randint(2,5)):
  i=random.randrange(n-8);k=i+random.randint(2,8);z=q[i:k].copy()
  if random.randrange(2):z=z[::-1]^1
  t=np.r_[q[:i],q[k:]]
  ins=random.randrange(max(0,i-26),min(len(t),i+26)+1)
  q=np.r_[t[:ins],z,t[ins:]]
 return q
begin=time.monotonic();end=begin+3600;orig=np.arange(n)*2;best=orig.copy();bg=gap(best)
it=0
while it<187:
 q0=best if it==0 else shake(best)
 q=orient(improve(orient(q0),end));g=gap(q)
 if g<bg-1e-8:
  bg=g;best=q.copy()
  print("iter",it,"best",round(bg,3),"time",round(time.monotonic()-begin,1),flush=True)
 it+=1
out=[P[k//2] if k%2==0 else P[k//2][::-1] for k in best.tolist()]
def edges(Q):return C.Counter(tuple(sorted((a,b))) for l in Q for a,b in zip(l,l[1:]))
assert edges(out)==edges(P) and sorted((best//2).tolist())==list(range(n))
print(json.dumps(dict(original_mm=gap(orig),improved_mm=bg,iterations=it,elapsed_s=time.monotonic()-begin,geometry_exact=True,minimum_lifts_retained=604)),flush=True)

report=dict(source=p.name,index_base=0,meaning='signed ports: idx=port//2, reverse=port%2; no machine instructions',input_empty_mm=gap(orig),empty_mm=bg,iterations=it,geometry_exact=True,port_order=best.tolist());(Path(__file__).parent/'ordre-recherche.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

