from rea_coff import *
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
md.detail=True
def show(i,limit=4000):
 a=keys[bisect.bisect_right(keys,i)-1]
 b=min(keys[bisect.bisect_right(keys,i)],a+limit)
 print(hex(a),label(a),hex(b-a))
 for op in md.disasm(data[a:b],va(a)):
  at=op.address-base-0xc00
  if op.mnemonic=='call' and op.operands[0].type==2:
   dst=op.operands[0].imm-base-0xc00
   if dst in syms:print(hex(at),hex(dst),label(dst)[:106])
  if op.mnemonic in ('lea','mov') and len(op.operands)>1 and op.operands[1].type==3 and op.operands[1].mem.base==capstone.x86.X86_REG_RIP:
   addr=op.address+op.size+op.operands[1].mem.disp
   if base+0xd4f4000<=addr<base+0xd6f1000:
    x=off(addr)
    for k in (x,x+8,x+16):
     ptr=struct.unpack_from('<Q',data,k)[0]
     if base+0xc4b1000<ptr<base+0xd4f4000:
      j=off(ptr)
      if 1<=data[j]<120 and data[j+1:j+1+data[j]].isascii():print(hex(at),hex(j),repr(data[j+1:j+1+data[j]])[:100])
if __name__=='__main__':
 for s in sys.argv[1:]:show(int(s,16),12000)
