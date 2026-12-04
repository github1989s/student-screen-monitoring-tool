@echo off
REM ============================================================
REM   USB Pen Drive Control  -  admin only
REM   Turns USB storage (pen drives, external disks) OFF or ON.
REM   Keyboard and mouse are NOT affected.
REM   Uses the Windows Service Control manager (not regedit).
REM ============================================================
setlocal EnableDelayedExpansion
title USB Pen Drive Control (Admin)

REM --- make sure we are running as administrator (asks for the admin password) ---
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo Asking for administrator rights...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs" >nul 2>&1
  exit /b
)

:menu
cls
echo ============================================================
echo    USB PEN DRIVE CONTROL        (administrator)
echo ============================================================
call :status
echo.
echo    [1]  DISABLE USB pen drives  (block)
echo    [2]  ENABLE  USB pen drives  (allow)
echo    [3]  Refresh status
echo    [4]  Exit
echo.
set "choice="
set /p "choice=   Type 1, 2, 3 or 4 and press Enter:  "

if "%choice%"=="1" goto disable
if "%choice%"=="2" goto enable
if "%choice%"=="3" goto menu
if "%choice%"=="4" exit /b
goto menu

:disable
sc config USBSTOR start= disabled >nul 2>&1
sc stop USBSTOR >nul 2>&1
echo.
echo    USB pen drives are now DISABLED.
echo    (A drive already plugged in may need to be removed and re-inserted.)
echo.
pause
goto menu

:enable
sc config USBSTOR start= demand >nul 2>&1
sc start USBSTOR >nul 2>&1
echo.
echo    USB pen drives are now ENABLED.
echo.
pause
goto menu

:status
for /f "tokens=3" %%s in ('sc qc USBSTOR ^| find "START_TYPE"') do set "ST=%%s"
if "%ST%"=="4" (
  echo    Current status:  DISABLED  ^(pen drives blocked^)
) else (
  echo    Current status:  ENABLED   ^(pen drives allowed^)
)
exit /b
