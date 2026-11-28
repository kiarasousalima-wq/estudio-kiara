@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto usar_python
py -3.13 -c "import sys; assert sys.version_info[:2]==(3,13)" >nul 2>&1
if not errorlevel 1 (set "PY=py -3.13" & goto executar)
py -3.12 -c "import sys; assert sys.version_info[:2]==(3,12)" >nul 2>&1
if not errorlevel 1 (set "PY=py -3.12" & goto executar)
py -3.11 -c "import sys; assert sys.version_info[:2]==(3,11)" >nul 2>&1
if not errorlevel 1 (set "PY=py -3.11" & goto executar)
py -3.10 -c "import sys; assert sys.version_info[:2]==(3,10)" >nul 2>&1
if not errorlevel 1 (set "PY=py -3.10" & goto executar)
goto sem_python
:usar_python
where python >nul 2>&1
if errorlevel 1 goto sem_python
set "PY=python"
goto executar
:sem_python
echo Python 3.10 a 3.13 nao encontrado.
pause
exit /b 1
:executar
%PY% online_updates.py --install
if errorlevel 1 (
 echo Atualizacao nao aplicada. A pasta antiga foi preservada.
 pause
 exit /b 1
)
echo Abra ABRIR_ESTUDIO_KIARA.bat na nova pasta indicada acima.
pause
exit /b 0
