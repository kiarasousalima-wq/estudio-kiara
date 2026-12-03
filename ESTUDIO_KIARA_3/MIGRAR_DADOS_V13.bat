@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
py -3.12 MIGRAR_DADOS_V13.py
set "KIARA_STATUS=%ERRORLEVEL%"
pause
exit /b %KIARA_STATUS%
