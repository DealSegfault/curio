from pathlib import Path
import numpy as np, math,json,time
p=Path(r'D:\Curio2-REA-Diagnostic\Atelier-Curio-v0.5\Ermite-v05.curio.json')
P=json.loads(p.read_bytes())['paths']
port=np.array([[*q] for l in P for q in [l[0],l[-1]]]+[[0,0],[0,0]],dtype=float)/20.
d=np.hypot(port[:,0,None]-port[:,0],port[:,1,None]-port[:,1]);np.fill_diagonal(d,np.inf);d[np.arange(len(d)),np.arange(len(d))^1]=np.inf
init=np.min(d,axis=1).sum()/2
# Hungarian on symmetric bipartite relaxation of perfect endpoint matching w/ 2 depot ports. Each physical tour matches both entry/exit ports from distinct paths.
n=len(d);u=np.zeros(n+1);v=np.zeros(n+1);p=np.zeros(n+1,int);way=np.zeros(n+1,int)
tic=time.monotonic()
for i in range(1,n+1):
 p[0]=i;j0=0;minv=np.full(n+1,np.inf);used=np.zeros(n+1,bool)
 while True:
  used[j0]=True;i0=p[j0];rem=np.flatnonzero(~used);c=d[i0-1,rem-1]-u[i0]-v[rem]
  m=c<minv[rem];k=rem[m];minv[k]=c[m];way[k]=j0
  j1=rem[minv[rem].argmin()];delta=minv[j1];u[p[used]]+=delta;v[used]-=delta;minv[rem]-=delta;j0=j1
  if p[j0]==0:break
 while True:
  j1=way[j0];p[j0]=p[j1];j0=j1
  if j0==0:break
ans=d[p[1:]-1,np.arange(n)].sum()/2;dual=(u[1:].sum()+v[1:].sum())/2;assert abs(dual-ans)<1e-5
print("nodes",n,"nearest_bound",init,"fractional_matching_bound",ans,"dual",dual,"seconds",time.monotonic()-tic)

