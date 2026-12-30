from rea_calls import *
for i,s in syms.items():
 n=s.split('%')[0]
 if re.search(r'(thickness|gpgl|pcode.*convert|convert.*pcode|pcode.*translat|translat.*pcode|parse.*pcode|cutter_driver_real\.(send|write)|cutter_class\.(command|expand))',n,re.I) and not re.search(r'\.sc_|slideshow|Canvas|.__|\.c_|\.make_|guides_ns',n):print(hex(i),n[:100])
for m in re.finditer(rb'\xe8',data[:0xc4af800]):
 i=m.start();j=i+5+struct.unpack_from('<i',data,i+1)[0]
 if j in [0x25562a0,0xa9d77f0]:print('call',hex(i),label(i),hex(j))
