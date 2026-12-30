import json,math,time
from pathlib import Path
from collections import Counter
import numpy as np
root=Path(r'D:\Curio2-REA-Diagnostic\tarot')
d=json.loads((root/'Ermite-A4-trace.json').read_text())
p=[[(x/20,y/20) for x,y in a] for a in d['paths']]
dist=math.dist
def gap(p):return sum(dist(a[-1],b[0]) for a,b in zip([[(0,0)]]+p,p+[[(0,0)]]))
def ink(p):return sum(dist(a,b) for path in p for a,b in zip(path,path[1:]))
orig=gap(p);orig_ink=ink(p);n=len(p)
# join exact endpoint pairs with no new ink and retain all original edges
merged=p.copy()
while True:
 found=False
 for i in range(len(merged)):
  a=merged[i]
  for j in range(i+1,len(merged)):
   b=merged[j]
   if a[-1]==b[0]:c=a+b[1:]
   elif a[-1]==b[-1]:c=a+b[-2::-1]
   elif a[0]==b[-1]:c=b+a[1:]
   elif a[0]==b[0]:c=a[::-1]+b[1:]
   else:continue
   merged[i]=c;merged.pop(j);found=True;break
  if found:break
 if not found:break
# re-order with nearest endpoint and 2opt reversals
route=[];rem=merged.copy();cur=(0,0)
while rem:
 i,rev=min(((i,rev) for i,a in enumerate(rem) for rev in (0,1)),key=lambda t:dist(cur,rem[t[0]][-1 if t[1] else 0]))
 a=rem.pop(i)
 if rev:a=a[::-1]
 route.append(a);cur=a[-1]
nn=gap(route)
for turn in range(12):
 best=0;pair=None
 starts=np.array([p[0] for p in route]);ends=np.array([p[-1] for p in route])
 before=np.vstack(([0.,0.],ends[:-1]));after=np.vstack((starts[1:],[0.,0.]))
 left=np.linalg.norm(before-starts,axis=1);right=np.linalg.norm(ends-after,axis=1)
 for i in range(len(route)):
  g=left[i]+right[i:]-np.linalg.norm(before[i]-ends[i:],axis=1)-np.linalg.norm(starts[i]-after[i:],axis=1)
  j=i+int(np.argmax(g))
  if g[j-i]>best:best=float(g[j-i]);pair=(i,j)
 if best<.01:break
 i,j=pair;route[i:j+1]=[a[::-1] for a in route[i:j+1][::-1]]
assert abs(ink(route)-orig_ink)<1e-6
new=gap(route);result=dict(original_strokes=n,joined_strokes=len(route),draw_mm=round(orig_ink,1),original_travel_mm=round(orig,1),nearest_travel_mm=round(nn,1),optimized_travel_mm=round(new,1),travel_gain_pct=round(100*(orig-new)/orig,1),ideal_draw_seconds=round(orig_ink/100,1),ideal_total_xy_seconds=round((orig_ink+new)/100,1),scenarios_s={str(v):round((orig_ink+new)/v+len(route)*.35,1) for v in (30,50,70,100)})
(root/'Hermite-benchmark-hors-machine.json').write_text(json.dumps(result,indent=2))
(root/'Ermite-A4-optimise-simulation.json').write_text(json.dumps({**d,'paths':[[[round(x*20),round(y*20)] for x,y in a] for a in route]}))
print(json.dumps(result))
