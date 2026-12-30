exec(open('work/rea-studio.py').read().split("if __name__")[0])
for i in [0xc69cd40,0xc69cd60,0xc69cd80,0xc69cf70,0xc80a9c0,0xd266750,0xd2667b0,0xc80a780,0xc80a7a0,0xcd996d0]:
 for delta in [0,1]:
  ptr=struct.pack('<Q',va(i)+delta)
  ix=data.find(ptr)
  if ix>=0:print(hex(i+delta),hex(ix),data[ix-16:ix+24].hex())
print(data[0xd83b200:0xd83b240].hex(),data[0x107333b3:0x1073349a])
