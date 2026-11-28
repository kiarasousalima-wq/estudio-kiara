@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto usar_python
py -3.13 -c "import sys; assert sys.version_info[:2]==(3,13)" >nul 2>&1
if not errorlevel 1 goto python313
py -3.12 -c "import sys; assert sys.version_info[:2]==(3,12)" >nul 2>&1
if not errorlevel 1 goto python312
py -3.11 -c "import sys; assert sys.version_info[:2]==(3,11)" >nul 2>&1
if not errorlevel 1 goto python311
py -3.10 -c "import sys; assert sys.version_info[:2]==(3,10)" >nul 2>&1
if not errorlevel 1 goto python310
py -3 bootstrap.py
goto fim
:python313
py -3.13 bootstrap.py
goto fim
:python312
py -3.12 bootstrap.py
goto fim
:python311
py -3.11 bootstrap.py
goto fim
:python310
py -3.10 bootstrap.py
goto fim
:usar_python
where python >nul 2>&1
if errorlevel 1 goto sem_python
python bootstrap.py
goto fim
:sem_python
echo Python nao encontrado. Instale Python 3.13 pelo site python.org/downloads/windows/.
pause
exit /b 1
:fim
if errorlevel 1 (
 echo Nao foi possivel iniciar. Execute VALIDAR_WINDOWS_OBS.bat para gerar o relatorio G.
 pause
 exit /b 1
)
exit /b 0
