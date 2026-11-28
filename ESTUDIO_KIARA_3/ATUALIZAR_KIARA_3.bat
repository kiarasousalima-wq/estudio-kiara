@echo off
setlocal
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py -3
%PY% -m kiara3.updater
echo.
set /p R=Instalar a versao nova ao lado da atual? (S/N): 
if /i "%R%"=="S" %PY% -m kiara3.updater --instalar
pause
