@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Lab Monitor - Build the student program
echo ============================================================
echo   Building the student program - takes 2 to 5 minutes the first time
echo ============================================================

call :find_python
if not defined PY (
  echo.
  echo Python is not installed. Installing it automatically now...
  call :install_python 0
  call :find_python
)
if not defined PY (
  echo.
  echo ERROR: Python could not be installed automatically.
  echo Please install it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH". Then run this file again.
  pause
  exit /b 1
)
REM The lock screen needs tkinter. Use a Python that has it.
"!PY!" -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto :tk_ok
set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"
if exist "!PY!" "!PY!" -c "import tkinter" >nul 2>&1
if exist "!PY!" if not errorlevel 1 goto :tk_ok
echo.
echo Your Python is missing tkinter - needed for the lock screen.
echo Installing a complete Python 3.12 next to it, only this one time...
call :install_python 0
if not exist "!PY!" (
  echo ERROR: Python 3.12 install failed. Send a photo of this screen.
  pause
  exit /b 1
)
:tk_ok
echo Using Python: !PY!
call :ensure_pip
if errorlevel 1 (
  echo.
  echo ERROR: Could not add pip to Python. Send a photo of the text above.
  pause
  exit /b 1
)

echo.
echo [1/3] Installing required packages...
"!PY!" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo.
  echo ERROR: Could not install packages. Send a photo of the text above.
  pause
  exit /b 1
)

echo.
echo [2/3] Building the student program...
"!PY!" -m PyInstaller --noconfirm --onefile --noconsole --collect-submodules comtypes --name WinHostSvc agent.py
if not exist "dist\WinHostSvc.exe" (
  echo.
  echo ERROR: Build failed. Send a photo of the text above.
  pause
  exit /b 1
)
copy /y "dist\WinHostSvc.exe" "WinHostSvc.exe" >nul
rmdir /s /q build >nul 2>&1
del /q WinHostSvc.spec >nul 2>&1

echo.
echo [3/3] Copying agent_config.json from the teacher folder...
if exist "..\teacher\agent_config.json" (
  copy /y "..\teacher\agent_config.json" "agent_config.json" >nul
  echo Copied.
) else (
  echo WARNING: teacher\agent_config.json not found.
  echo Run teacher\2_START_TEACHER.bat once, then run this file again.
)

echo.
echo ============================================================
echo   DONE. Copy these 3 files to a pen drive:
echo      WinHostSvc.exe
echo      agent_config.json
echo      INSTALL_ON_STUDENT_PC.bat
echo ============================================================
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
