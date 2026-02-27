Set WshShell = CreateObject("WScript.Shell")
' 获取脚本所在目录
strPath = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
' 运行批处理文件，0 表示隐藏窗口
WshShell.Run """" & strPath & "\启动策略监控.bat""", 0, False
