from rea_calls import *
for i,s in sorted(syms.items()):
 if re.match(r'^CutterCommandSet[.][^_]|^CutterCommandSet_manager\.',s):print(hex(i),s[:90])
for k in [b'CutJob.command_TP',b'Cutter_driver_gpgl.param_set_sub',b'CutJob.action_supports_TP',b'CutJob.todo_list_accum%',b'CutterCommandSet.!mgr',b'Cutter_driver_gpgl.queue_commands%',b'slideshow_logic_send.detect_thickness%',b'PCode_command.TP.Constructor%%']:
 print(k,data.find(k))
