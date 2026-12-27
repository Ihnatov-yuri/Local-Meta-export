@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Python 3.10 or newer is needed. Get it from https://www.python.org/downloads/ & pause & exit /b 1)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
.venv\Scripts\python -c "import PIL, tzdata" 2>nul || .venv\Scripts\python -m pip install -q -r requirements.txt
.venv\Scripts\python -m local_meta_export %*
if errorlevel 1 pause
