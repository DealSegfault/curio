Option Explicit
Dim shell, fso, root, node
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = root
node = shell.ExpandEnvironmentStrings("%ProgramFiles%") & "\nodejs\node.exe"
If Not fso.FileExists(node) Then node = "node.exe"
shell.Run Chr(34) & node & Chr(34) & " " & Chr(34) & root & "\server.cjs" & Chr(34), 0, False
