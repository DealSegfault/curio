from rea_calls import *
for i in [0xdac470,0x25562a0,0x2556680,0xa9d77f0]:
 print(hex(i),syms.get(i),[hex(x.start()) for x in re.finditer(re.escape(struct.pack('<I',i+0xc00)),data)][:8])
for i,s in syms.items():
 if 0x2556260<i<0x2556b90:print(hex(i),s[:90])
for a in [0xdac470,0xa9d77f0,0x25562a0]:
 for op in md.disasm(data[a:a+min(1100,keys[bisect.bisect_right(keys,a)]-a)],va(a)):
  at=op.address-base-0xc00
  if (op.mnemonic=='call' and not op.op_str.startswith('0x14')) or op.mnemonic.startswith(('muls','divs','cvtt','round','addsd','subsd')):print(hex(at),op.mnemonic,op.op_str)
