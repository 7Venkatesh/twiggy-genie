@echo off
cd /d "%~dp0"
set "PY=python"
if exist .venv\Scripts\python.exe set "PY=.venv\Scripts\python.exe"
%PY% -c "import fastapi,uvicorn,httpx,pydantic; assert hasattr(pydantic.BaseModel,'model_validate')" >nul 2>&1
if not errorlevel 1 goto run
python -m venv .venv
if errorlevel 1 goto failed
set "PY=.venv\Scripts\python.exe"
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto failed
:run
echo Starting Twiggy Genie 5.1. Keep this window open.
%PY% run_local.py
:failed
pause
