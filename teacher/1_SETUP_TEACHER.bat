@echo off
setlocal EnableDelayedExpansion
REM Run ONCE on the teacher PC: right-click > Run as administrator
cd /d "%~dp0"
title Lab Monitor - Teacher setup
net session >nul 2>&1
if errorlevel 1 (
  echo Please right-click this file and choose "Run as administrator".
  pause
  exit /b 1
)

call :find_python
if not defined PY (
  echo Python is not installed. Installing it automatically now...
  call :install_python 1
  call :find_python
)
if not defined PY (
  echo ERROR: Python could not be installed automatically.
  echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
echo Using Python: !PY!
call :ensure_pip
if errorlevel 1 (
  echo.
  echo ERROR: Could not add pip to Python. Send a photo of the text above.
  pause
  exit /b 1
)

echo Installing Python packages...
"!PY!" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo ERROR: Could not install packages. Send a photo of the text above.
  pause
  exit /b 1
)

echo Opening firewall port 8000 so student PCs can connect...
netsh advfirewall firewall delete rule name="Lab Monitor" >nul 2>&1
netsh advfirewall firewall delete rule name="Lab Monitor Discovery" >nul 2>&1
netsh advfirewall firewall add rule name="Lab Monitor" dir=in action=allow protocol=TCP localport=8000 profile=any
netsh advfirewall firewall add rule name="Lab Monitor Discovery" dir=in action=allow protocol=UDP localport=8000 profile=any

echo.
echo Done. Now double-click 2_START_TEACHER.bat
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

REM ================= helper: make sure pip exists =================
:ensure_pip
"!PY!" -m pip --version >nul 2>&1
if not errorlevel 1 exit /b 0
echo pip is missing from this Python - adding it now...
"!PY!" -m ensurepip --upgrade
"!PY!" -m pip --version >nul 2>&1
if not errorlevel 1 exit /b 0
echo Downloading the pip installer...
set "GETPIP=%TEMP%\get-pip.py"
del /q "%GETPIP%" >nul 2>&1
curl -L --fail -o "%GETPIP%" https://bootstrap.pypa.io/get-pip.py
if not exist "%GETPIP%" powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%GETPIP%'"
if exist "%GETPIP%" "!PY!" "%GETPIP%"
del /q "%GETPIP%" >nul 2>&1
"!PY!" -m pip --version >nul 2>&1
if not errorlevel 1 exit /b 0
exit /b 1
