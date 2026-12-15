@echo off
setlocal
cd /d "%~dp0" || goto fail
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" python -m venv .venv
if not exist "%PY%" goto fail
"%PY%" launch.py || goto fail
exit /b 0
:fail
echo Salmaq could not start. Check the messages above.
pause
exit /b 1
