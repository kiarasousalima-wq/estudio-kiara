@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Ambiente virtual ausente. Abra o programa uma vez e feche.
 pause
 exit /b 1
)
echo Feche o Estudio Kiara antes do teste local.
".venv\Scripts\python.exe" voice_setup.py
set "RC=%errorlevel%"
if exist "RELATORIO_VOZ_G8.json" notepad "RELATORIO_VOZ_G8.json"
pause
exit /b %RC%
