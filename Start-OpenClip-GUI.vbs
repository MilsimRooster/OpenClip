Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
command = "cmd /c set HF_HUB_DISABLE_SYMLINKS_WARNING=1 && cd /d """ & appDir & """ && start """" pythonw.exe -m openclip.gui"
shell.Run command, 0, False
