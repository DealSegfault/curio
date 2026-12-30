import sys,time,json,math
from pathlib import Path
root=Path(r'D:\Curio2-REA-Diagnostic\tarot')
sys.path.insert(0,str(root.parent/'Atelier-Curio-v0.4'))
from curio import Curio, ETX
from usbprint_transport import USBPrint
d=Curio(); rows=[]
def q():
 t=time.monotonic()+15
 while time.monotonic()<t:
  st=d.status()[0]
  if st=='0':return d.position()
  if st!='1':raise RuntimeError('Etat '+st)
  time.sleep(.025)
 raise TimeoutError('Curio non prete')
def move(y,x):
 t=time.perf_counter()
 d.link.write(f'M{y},{x}'.encode()+ETX)
 exp=(y,x,10)
 while True:
  p=q()
  if p==exp:return time.perf_counter()-t
  if time.perf_counter()-t>15:raise RuntimeError(f'Position inattendue {p}')
  time.sleep(.02)
try:
 d.link=USBPrint(r'\\?\USB#VID_0B4D&PID_113D#327901H#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}')
 assert d._query(b'FG'+ETX).startswith('CURIO 2 ')
 assert q()[2]==10
 assert d._query(b'\x1b\x15').replace(' ','')=='7,0'
 d.link.write(b'J1'+ETX)
 d.link.write(b'!1,1'+ETX)
 move(1000,1200)
 for speed in [1,5,10]:
  d.link.write(f'!{speed},1'.encode()+ETX)
  a=move(1000,3200);b=move(1000,1200)
  row={'speed_setting':speed,'distance_mm':200,'seconds':round(a+b,3),'mean_mm_s':round(200/(a+b),2),'position_verified':True}
  rows.append(row); print(row,flush=True)
 d.link.write(b'!1,1'+ETX)
 move(0,0)
except Exception as e:
 print('STOP',str(e),flush=True)
 rows.append({'error':str(e)})
finally:
 d.close();(root/'smoke-velocity.json').write_text(json.dumps(rows,indent=2))
