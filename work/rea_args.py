from rea_calls import *
for a,n in [(0x2556350,0x195),(0xa9d7880,104)]:
 for op in md.disasm(data[a:a+n],va(a)):
  at=op.address-base-0xc00
  if op.mnemonic!='nop' and 'rsp' not in op.op_str and not op.mnemonic.startswith('j'):print(hex(at),op.mnemonic,op.op_str)
