' 静默启动剪贴板历史记录工具 - 无黑框窗口
On Error Resume Next

Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
Set wshNet = CreateObject("WScript.Network")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
pyScript = fso.BuildPath(scriptDir, "clipboard_history.py")

' 优先查找用户本地安装的Python
username = wshNet.UserName
localAppData = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
Dim pythonw
pythonw = ""

Dim versions
versions = Array("314", "313", "312", "311", "310", "39")

For Each ver In versions
    p = localAppData & "\Programs\Python\Python" & ver & "\pythonw.exe"
    If fso.FileExists(p) Then
        pythonw = p
        Exit For
    End If
Next

If pythonw = "" Then
    For Each ver In versions
        p = "C:\Python" & ver & "\pythonw.exe"
        If fso.FileExists(p) Then
            pythonw = p
            Exit For
        End If
    Next
End If

' 如果找到，启动
If pythonw <> "" Then
    WshShell.Run """" & pythonw & """ """ & pyScript & """", 0, False
Else
    ' 回退到直接调用pythonw
    WshShell.Run "pythonw """ & pyScript & """", 0, False
End If
