@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (python -E -s DIAGNOSTICO_KIARA_V13.py) else (py -3 -E -s DIAGNOSTICO_KIARA_V13.py)
pause
