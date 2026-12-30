exec(open('work/rea-studio.py').read().split("if __name__")[0])
import bisect
sym=pe.FILE_HEADER.PointerToSymbolTable
n=pe.FILE_HEADER.NumberOfSymbols
names=sym+18*n
syms={}
for i in range(sym,names,18):
 z,j,r,sec=struct.unpack_from('<IIIh',data,i)
 if sec==1 and not z and j>0 and names+j<len(data):
  name=data[names+j:data.find(b'\0',names+j)].decode('utf8','ignore')
  syms[r+0x400]=name
keys=sorted(syms)
def label(i):
 a=keys[bisect.bisect_right(keys,i)-1]
 return syms[a].split('%')[0]+'+'+hex(i-a)
if __name__=='__main__':
 print(hex(sym),n,len(keys))
 for i,s in syms.items():
  if any(k in s.lower() for k in ['pcode_command.tp.', '.detect_thickness%', 'pcode_command.tr.', 'cutter_driver_real.is_electrostatic','detect_media_thickness%']):print(hex(i),s[:110])
