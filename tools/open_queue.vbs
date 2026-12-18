' open_queue.vbs - watch _open_queue.txt and launch queued commands detached.
' Started hidden at logon. Rime only appends a line here, so the IME never blocks.
' Each queued line is a "start ..." argument list, run through %ComSpec% /c.
Option Explicit
Dim fso, sh, q, f, s, lines, i, item, cmdExe
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
cmdExe = sh.ExpandEnvironmentStrings("%ComSpec%")
q = "D:\Rime\_open_queue.txt"
Do
  If fso.FileExists(q) Then
    s = ""
    On Error Resume Next
    Set f = fso.OpenTextFile(q, 1, False)
    If Err.Number = 0 Then
      s = f.ReadAll
      f.Close
    End If
    Err.Clear
    On Error GoTo 0
    If Len(Trim(s)) > 0 Then
      On Error Resume Next
      fso.CreateTextFile(q, True).Close
      lines = Split(s, vbLf)
      For i = 0 To UBound(lines)
        item = Trim(lines(i))
        If Len(item) > 0 Then
          sh.Run cmdExe & " /c " & item, 1, False
        End If
      Next
      On Error GoTo 0
    End If
  End If
  WScript.Sleep 400
Loop