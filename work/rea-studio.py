import sys,struct,re
sys.path.insert(0,'work/rea-python')
import pefile,capstone
from pathlib import Path
src=Path(r'C:\Program Files\Silhouette America\Silhouette Studio\Silhouette Studio.exe')
data=src.read_bytes()
pe=pefile.PE(data=data,fast_load=True)
base=pe.OPTIONAL_HEADER.ImageBase
def va(off):return (pe.get_rva_from_offset(off) or 0)+base
def off(addr):return pe.get_offset_from_rva(addr-base)
if __name__=='__main__':
 print(hex(base),[(s.Name,hex(s.PointerToRawData),hex(s.VirtualAddress),hex(s.SizeOfRawData)) for s in pe.sections][:10])
 for k in [b'PCode_command.TP.',b'.detect_thickness%',b'.media_thickness%',b'router_auto_media_thickness',b'auto_media_thickness',b':wait_command 0 active_tool_2 on',b'media_thickness ',b':update_var tool_height']:
  for m in list(re.finditer(re.escape(k),data))[:6]:
   i=m.start();print(hex(i),hex(va(i)),repr(data[i-8:i+72])[:95])

def refs():
 targets=[0xc69cd40,0xc69cd60,0xc69cd80,0xc69cf70,0xc80a9c0,0xd266750,0xd2667b0,0xc80a780,0xc80a7a0,0xcd996d0]
 md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
 tab={}
 for i in targets:tab[va(i)]=i;tab[va(i)+1]=i
 for m in re.finditer(rb'[\x48-\x4f]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]',data[:0xc4af800]):
  i=m.start();addr=base+i+0xc00
  dst=addr+7+struct.unpack_from('<i',data,i+3)[0]
  if dst in tab:print(hex(tab[dst]),hex(i),hex(addr))
if __name__=='__main__':refs()
