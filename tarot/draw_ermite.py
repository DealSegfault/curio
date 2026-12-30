import json,sys,time
from pathlib import Path
root=Path(r'D:\Curio2-REA-Diagnostic\tarot')
sys.path.insert(0,str(root.parent/'Atelier-Curio-v0.4'))
from curio import Curio, ETX
from usbprint_transport import USBPrint
data=json.loads((root/'Ermite-A4-trace.json').read_text())
paths=data['paths']
assert all(400<=x<=4200 and 400<=y<=5700 for path in paths for x,y in path)
assert data['height_mm']==260
stop=root/'stop-ermite.flag'
log=root/'Ermite-A4-progression.json'
def ck():
 if stop.exists():raise RuntimeError('Arret demande')
def ready(expected=None):
 deadline=time.monotonic()+35
 while time.monotonic()<deadline:
  ck()
  st=d.status()[0]
  if st=='0':
   pos=d.position()
   if expected is None or tuple(pos)==tuple(expected):return pos
  elif st!='1':raise RuntimeError(f'Etat machine inattendu: {st}')
  time.sleep(.1)
 raise RuntimeError(f'Position ou etat non confirme: {expected}')
def send(cmds,expect):
 ck()
 payload=ETX.join(c.encode('ascii') for c in cmds)+ETX
 assert len(payload)<=182
 d.link.write(payload)
 return ready(expect)
d=Curio();completed=0
try:
 ck()
 d.link=USBPrint(r'\\?\USB#VID_0B4D&PID_113D#327901H#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}')
 assert d._query(b'FG'+ETX).startswith('CURIO 2 ')
 assert d.status()[0]=='0' and d.position()[2]==10
 assert d._query(b'\x1b\x15').replace(' ','')=='7,0'
 for c in ('J1','!1,1','FX1,1','FC0,1,1','FE0,1','FF0,0,1'):
  ck(); d.link.write(c.encode()+ETX)
 # Preview, raised, verify four corners physically clear.
 for x,y in [(966,500),(3634,500),(3634,5700),(966,5700),(966,500)]:
  send([f'M{y},{x}'],(y,x,10))
 print('BOUNDARY_OK; pen up',flush=True)
 start=time.monotonic()
 for i,path in enumerate(paths):
  ck()
  x,y=path[0];send([f'M{y},{x}'],(y,x,10))
  for j in range(1,len(path),12):
   chunk=path[j:j+12];x,y=chunk[-1]
   send([f'D{yy},{xx}' for xx,yy in chunk],(y,x,11))
  send([f'M{y},{x}'],(y,x,10))
  completed=i+1
  if completed%5==0 or completed==1:
   log.write_text(json.dumps({'status':'drawing','completed':completed,'total':len(paths),'elapsed_s':round(time.monotonic()-start,1)}))
   print(f'{completed}/{len(paths)}',flush=True)
 send(['M0,0'],(0,0,10))
 log.write_text(json.dumps({'status':'complete','completed':completed,'total':len(paths)}))
 print('COMPLETE',flush=True)
except Exception as e:
 log.write_text(json.dumps({'status':'stopped','completed':completed,'total':len(paths),'reason':str(e)}))
 print('STOPPED',str(e),flush=True)
finally:d.close()
