' Prende el Panel sin abrir ninguna ventana (doble clic).
' Para que arranque con Windows: Win+R -> shell:startup -> pegar un acceso directo a este archivo.
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
carpeta = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = carpeta
sh.Run "python """ & carpeta & "\server.py""", 0, False
