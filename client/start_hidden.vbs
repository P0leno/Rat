Set WshShell = CreateObject("WScript.Shell")
Set FSO = CreateObject("Scripting.FileSystemObject")
WshShell.CurrentDirectory = FSO.GetParentFolderName(WScript.ScriptFullName)
WshShell.Run "cmd /c pip install websockets psutil wmi pywin32 pillow opencv-python pyautogui mss pycaw cryptography pyperclip numpy pycryptodome >nul 2>&1 & pythonw agent.py", 0, False
