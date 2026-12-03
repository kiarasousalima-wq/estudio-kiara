@echo off
setlocal
cd /d "%~dp0"
call EXECUTAR_KIARA_V13.bat --run
set "KIARA_STATUS=%ERRORLEVEL%"
pause
exit /b %KIARA_STATUS%
