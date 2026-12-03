@echo off
setlocal
cd /d "%~dp0"
echo Preparando Python compativel, voz e OCR. O modelo de voz sera baixado na primeira vez.
call EXECUTAR_KIARA_V13.bat --capture %*
set "KIARA_STATUS=%ERRORLEVEL%"
echo.
echo Log: dados\instalacao_captura.log
pause
exit /b %KIARA_STATUS%
