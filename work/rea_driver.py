from rea_calls import *
for k in (0x25562a0,0xa9d77f0):
 print(hex(k),[hex(m.start()) for m in re.finditer(re.escape(struct.pack('<Q',va(k))),data)][:12])
for i,s in syms.items():
 n=s.split('%')[0]
 if re.search('^Cutter_class[.].*(command|gpgl|param|language)|^Cutter_driver_real[.].*(send|command|transfer|job|param|write|execute)',n):print(hex(i),n)
