@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 SIMULAR_KIARA_3.py
) else (
  python SIMULAR_KIARA_3.py
)
pause
