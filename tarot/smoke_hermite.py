import json,sys,time,math
from pathlib import Path
root=Path(r'D:\Curio2-REA-Diagnostic\tarot')
sys.path.insert(0,str(root.parent/'Atelier-Curio-v0.4'))
from curio import Curio, ETX
from usbprint_transport import USBPrint
data=json.loads((root.parent/'Atelier-Curio-v0.5'/'Ermite-v05.curio.json').read_text())
paths=data['paths'];points=[tuple(p) for path in paths for p in path]
assert len(paths)==604 and all(900<=x<=3700 and 450<=y<=5750 for x,y in points)
assert len(points)>10000
# No D, calibration, force or lowering command. Repeated M means explicit pen-up.
stop=root/'stop-smoke.flag';progress=root/'smoke-hermite-progress.json'
d=Curio();completed=0;distance=0;start=time.monotonic();last=(0,0)
def ck():
 if stop.exists():raise RuntimeError('Arret demande')
def waitpos(target):
 t=time.monotonic()+25
 while time.monotonic()<t:
  ck();st=d.status()[0]
  if st=='0':
   pos=d.position()
   if pos==target:return
   if pos[2]!=10:raise RuntimeError('Le feutre ne serait pas releve')
  elif st!='1':raise RuntimeError('Etat '+st)
  time.sleep(.025)
 raise RuntimeError(f'Position non confirmee {target}')
def save(status,error=None):
 result={'status':status,'completed_points':completed,'total_points':len(points),'distance_mm':round(distance,3),'elapsed_s':round(time.monotonic()-start,1),'error':error}
 progress.write_text(json.dumps(result,indent=2));print(result,flush=True)
try:
 ck()
 d.link=USBPrint(r'\\?\USB#VID_0B4D&PID_113D#327901H#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}')
 assert d._query(b'FG'+ETX).startswith('CURIO 2 ')
 assert d.status()[0]=='0' and d.position()==(0,0,10)
 assert d._query(b'\x1b\x15').replace(' ','')=='7,0'
 d.link.write(b'J1'+ETX); d.link.write(b'!10,1'+ETX)
 # No drawing commands, only lifted moves, in known safe bounding box.
 start=time.monotonic()
 for i in range(0,len(points),12):
  ck();chunk=points[i:i+12]
  payload=b''.join(f'M{y},{x}'.encode()+ETX for x,y in chunk)
  assert len(payload)<=182
  d.link.write(payload);x,y=chunk[-1];waitpos((y,x,10))
  for p in chunk:distance+=math.dist(last,p)/20;last=p
  completed+=len(chunk)
  if i==0 or completed%120==0 or completed==len(points):save('running')
 ck();d.link.write(b'M0,0'+ETX);waitpos((0,0,10));distance+=math.dist(last,(0,0))/20
 d.link.write(b'!1,1'+ETX)
 save('complete')
except Exception as e:save('stopped',str(e))
finally:d.close()
