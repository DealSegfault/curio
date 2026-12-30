from rea_calls import *
for i,s in sorted(syms.items()):
 if s.startswith('CutterConfig.'):print(hex(i),s[:90])
