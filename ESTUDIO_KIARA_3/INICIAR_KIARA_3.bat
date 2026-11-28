@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 SUPERVISOR_KIARA_3.py
) else (
  python SUPERVISOR_KIARA_3.py
)
pause
