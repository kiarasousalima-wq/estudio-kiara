@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Abra primeiro ABRIR_ESTUDIO_KIARA.bat.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" acceptance_g7.py --seconds 1800 --interval 15
if exist "RELATORIO_ACEITACAO_G7.json" notepad "RELATORIO_ACEITACAO_G7.json"
pause
