@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Abra o programa uma vez e feche-o antes de criar ou recuperar a copia.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" portable_backup.py
if errorlevel 1 echo Operacao nao concluida. Preserve a pasta dados original.
pause
