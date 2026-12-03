@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
set "PYTHONHOME="
set "PYTHONPATH="
if not exist "%~dp0python_R2\python.exe" (
 echo Pacote incompleto. Extraia todos os arquivos do ZIP.
 pause
 exit /b 1
)
"%~dp0python_R2\python.exe" -X utf8 "%~dp0SUPERVISOR_KIARA_R2.py" %*
set "KIARA_STATUS=%ERRORLEVEL%"
if not "%KIARA_STATUS%"=="0" pause
exit /b %KIARA_STATUS%
