@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
call EXECUTAR_KIARA_V13.bat --migrate
set "KIARA_STATUS=%ERRORLEVEL%"
pause
exit /b %KIARA_STATUS%
