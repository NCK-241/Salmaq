@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto fail
"%PY%" db.py || goto fail
"%PY%" -m uvicorn main:app --host 127.0.0.1 --port 8231
:fail
pause
