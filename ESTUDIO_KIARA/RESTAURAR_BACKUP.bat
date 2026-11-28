@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Abra o programa uma vez antes de restaurar.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" recovery.py
pause
