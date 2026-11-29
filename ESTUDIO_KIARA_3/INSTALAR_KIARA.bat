@echo off
setlocal
cd /d "%~dp0"
call EXECUTAR_KIARA.bat --install
set "KIARA_STATUS=%ERRORLEVEL%"
echo.
if "%KIARA_STATUS%"=="0" echo Instalacao concluida. Use os atalhos da Area de Trabalho.
pause
exit /b %KIARA_STATUS%
