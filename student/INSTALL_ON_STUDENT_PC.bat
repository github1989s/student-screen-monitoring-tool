@echo off
REM Run on EACH student PC: right-click > Run as administrator
REM This folder must contain WinHostSvc.exe and agent_config.json
cd /d "%~dp0"
net session >nul 2>&1 || (echo Please right-click and choose "Run as administrator". & pause & exit /b 1)
if not exist WinHostSvc.exe (echo WinHostSvc.exe missing - run BUILD_AGENT_EXE.bat first & pause & exit /b 1)
if not exist agent_config.json (echo agent_config.json missing - copy it from the teacher folder & pause & exit /b 1)

REM Install into a folder with a Windows-like name so students leave it alone
set "DEST=%ProgramData%\Microsoft\Windows\WinHostSvc"
schtasks /end /tn "WindowsHostService" >nul 2>&1
taskkill /F /IM WinHostSvc.exe >nul 2>&1

REM Unlock the folder in case we are re-installing over a locked one
takeown /f "%DEST%" /r /d y >nul 2>&1
icacls "%DEST%" /grant *S-1-5-32-544:(OI)(CI)F /T >nul 2>&1
mkdir "%DEST%" >nul 2>&1
copy /y WinHostSvc.exe "%DEST%\" >nul
copy /y agent_config.json "%DEST%\" >nul
REM Remove the "came from another computer" tag so Windows doesn't show a security
REM warning every time the program starts (it is unsigned, so otherwise it would ask).
powershell -NoProfile -Command "Get-ChildItem -LiteralPath '%DEST%' -Recurse -Force | Unblock-File" >nul 2>&1
attrib +h +s "%DEST%" >nul 2>&1

REM Start automatically for EVERY user who logs in
reg add "HKLM\Software\Microsoft\Windows\CurrentVersion\Run" /v WindowsHostService /t REG_SZ /d "\"%DEST%\WinHostSvc.exe\"" /f >nul

REM Background enforcer (website/USB/program blocking): runs as SYSTEM, checks every minute it is alive
schtasks /create /tn "WindowsHostService" /tr "\"%DEST%\WinHostSvc.exe\" --blocker" /sc minute /mo 1 /ru SYSTEM /rl highest /f >nul
schtasks /run /tn "WindowsHostService" >nul
start "" "%DEST%\WinHostSvc.exe"

REM Lock the folder: SYSTEM + Administrators full, Users read-only (students cannot delete or change it)
icacls "%DEST%" /inheritance:r /grant "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-32-545:(OI)(CI)RX" >nul 2>&1
echo.
echo Installed and started. It runs at every login and is protected from deletion.
pause
