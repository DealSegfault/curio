from rea_calls import *
targets={}
for x in [0xd528268,0xd5282b8,0xd5282e0,0xd5286c8,0xd5815a0,0xd6cbe88,0xd6cbf50,0xd5814b0,0xd5814d8,0xd63eba8]:
 for n in range(-16,17,8):targets[va(x)+n]=x
for m in re.finditer(rb'[\x48-\x4f][\x8d\x8b][\x05\x0d\x15\x1d\x25\x2d\x35\x3d]',data[:0xc4af800]):
 i=m.start();dst=base+i+0xc00+7+struct.unpack_from('<i',data,i+3)[0]
 if dst in targets:print(hex(targets[dst]),hex(i),label(i))
for i,s in syms.items():
 if s.startswith('CutterCommandList.') and not '__' in s: print(hex(i),s[:80])
