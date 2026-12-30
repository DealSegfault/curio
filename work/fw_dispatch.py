from fw_curio import *
load('mechanics')
from fw_curio import b,base
val=0
for op in md.disasm(b[0x10474:0x1064a],base+0x10474):
 if op.mnemonic in ['movw','mov.w']:v=int(op.op_str.split('#')[1],0)
 elif op.mnemonic.startswith('sub'):val+=v if op.op_str.endswith('r1') else int(op.op_str.split('#')[1],0)
 elif op.mnemonic.startswith('beq'):
  dst=int(op.op_str[1:],0)
  code=val.to_bytes(2,'big').decode('ascii','replace')
  if code.startswith('T') or code in ['FG','FX','FC','FE','FF']:
   print(code,hex(op.address),hex(dst),[(i.mnemonic,i.op_str) for i in md.disasm(b[dst-base:dst-base+6],dst)])
 else:print(op.mnemonic,op.op_str)

