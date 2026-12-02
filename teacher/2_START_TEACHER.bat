@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Lab Monitor - Teacher Server (keep this window open)
call :find_python
if not defined PY (
  echo Python not found. Right-click 1_SETUP_TEACHER.bat and choose "Run as administrator" first.
  pause
  exit /b 1
)
"!PY!" server.py
pause
exit /b 0

REM ================= helper: find Python =================
:find_python
set "PY="
for /f "delims=" %%i in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%i"
if defined PY if exist "!PY!" exit /b 0
set "PY="
for /f "delims=" %%i in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%i"
if defined PY if exist "!PY!" exit /b 0
set "PY="
for /d %%d in ("C:\Python3*" "%ProgramFiles(x86)%\Python3*" "%ProgramFiles%\Python3*" "%LocalAppData%\Programs\Python\Python3*") do (
  if exist "%%~d\python.exe" set "PY=%%~d\python.exe"
)
exit /b 0

REM ================= helper: download + install Python =================
REM %1 = 1 install for all users (needs admin), 0 = current user only
:install_python
set "PYVER=3.12.10"
set "PYURL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe"
set "PYSETUP=%TEMP%\python-%PYVER%-setup.exe"
del /q "%PYSETUP%" >nul 2>&1
echo Downloading Python %PYVER% - about 25 MB, please wait...
curl -L --fail -o "%PYSETUP%" "%PYURL%"
if not exist "%PYSETUP%" powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -Uri '%PYURL%' -OutFile '%PYSETUP%'"
if not exist "%PYSETUP%" (
  echo Download failed. Check the internet connection.
  exit /b 1
)
echo Installing Python - a progress window will appear, please wait...
"%PYSETUP%" /passive InstallAllUsers=%1 PrependPath=1 Include_launcher=1 InstallLauncherAllUsers=%1 Include_test=0
del /q "%PYSETUP%" >nul 2>&1
exit /b 0
