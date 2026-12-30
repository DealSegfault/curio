from pathlib import Path
import re,struct,sys
sys.path.insert(0,'work/rea-python')
from capstone import *
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
def load(which):
 global base,b
 base=0x1a008000 if which=='mechanics' else 0x1b000000
 b=Path('Archives/2026-12-29/Analyse-technique/curio2-v116-'+which+'-readonly.bin').read_bytes()
def dis(i,n):
 for op in md.disasm(b[i:i+n],base+i):print(hex(op.address),op.mnemonic,op.op_str)
if __name__=='__main__':
 for which in ['transport','mechanics']:
  load(which)
  for m in re.finditer(rb'TP|PT|TR|FX',b):
   i=m.start();print(hex(base+i),m.group(),b[i-10:i+14].hex())
  for m in re.finditer(rb'\x54[\x28-\x2f]',b):print('cmp T',hex(m.start()+base),b[m.start():m.start()+12].hex())
