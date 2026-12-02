@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Lab Monitor - Check Python
echo Checking if Python is already installed on this PC...
echo.
call :find_python
if defined PY (
  echo   YES - Python is installed. It will NOT be installed again.
  echo   Location: !PY!
  "!PY!" --version
) else (
  echo   NO - Python is not installed.
  echo   BUILD_AGENT_EXE.bat will download and install it automatically, only once.
)
echo.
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
