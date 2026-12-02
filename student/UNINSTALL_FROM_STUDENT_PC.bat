@echo off
REM Right-click > Run as administrator
net session >nul 2>&1 || (echo Please right-click and choose "Run as administrator". & pause & exit /b 1)
set "DEST=%ProgramData%\Microsoft\Windows\WinHostSvc"
schtasks /end /tn "WindowsHostService" >nul 2>&1
schtasks /delete /tn "WindowsHostService" /f >nul 2>&1
echo Removing all blocks and protections...
if exist "%DEST%\WinHostSvc.exe" "%DEST%\WinHostSvc.exe" --unblock
timeout /t 3 >nul
taskkill /F /IM WinHostSvc.exe >nul 2>&1
reg delete "HKLM\Software\Microsoft\Windows\CurrentVersion\Run" /v WindowsHostService /f >nul 2>&1
REM Unlock and remove the folder
takeown /f "%DEST%" /r /d y >nul 2>&1
icacls "%DEST%" /grant *S-1-5-32-544:(OI)(CI)F /T >nul 2>&1
attrib -h -s "%DEST%" >nul 2>&1
rmdir /s /q "%DEST%"
echo Lab Monitor removed and all restrictions cleared.
pause
