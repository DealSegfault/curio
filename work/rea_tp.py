from rea_calls import *
for i,s in sorted(syms.items()):
 if re.match('CutJob\.(command_|action_supports_|todo_list)|.*[._]TP[%_.]',s) and not 'PCode_command.TP' in s: print(hex(i),s[:115])
for word in ['media_thickness','electrostatic_absorption','TP,','TP0','TP1','curio2:']:
 print(word,[hex(m.start()) for m in re.finditer(re.escape(word.encode('utf-16le')),data)][:9])
