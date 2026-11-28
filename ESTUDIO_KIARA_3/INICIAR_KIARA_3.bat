@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -c "import pypdf" >nul 2>nul
  if errorlevel 1 py -3 -m pip install -r requirements-core.txt
  py -3 SUPERVISOR_KIARA_3.py
) else (
  python -c "import pypdf" >nul 2>nul
  if errorlevel 1 python -m pip install -r requirements-core.txt
  python SUPERVISOR_KIARA_3.py
)
pause
