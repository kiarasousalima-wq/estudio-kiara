@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 goto py
where python >nul 2>nul
if not errorlevel 1 goto python
where winget >nul 2>nul
if errorlevel 1 goto ausente
winget install --id Python.Python.3.12 --exact --architecture x64 --scope user --silent --accept-package-agreements --accept-source-agreements
if not exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto ausente
"%LocalAppData%\Programs\Python\Python312\python.exe" PREPARAR_AMBIENTE_V13.py %*
exit /b %ERRORLEVEL%
:py
py -3 PREPARAR_AMBIENTE_V13.py %*
exit /b %ERRORLEVEL%
:python
python PREPARAR_AMBIENTE_V13.py %*
exit /b %ERRORLEVEL%
:ausente
echo Nao foi possivel iniciar o preparador. Instale Python 3.12 x64 padrao e tente novamente.
exit /b 1
