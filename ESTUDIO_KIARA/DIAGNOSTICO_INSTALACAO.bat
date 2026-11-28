@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto usar_python
py -3 bootstrap.py --diagnostico
goto fim
:usar_python
where python >nul 2>&1
if errorlevel 1 goto sem_python
python bootstrap.py --diagnostico
goto fim
:sem_python
echo Python 3.10 ou superior nao encontrado. Instale pelo python.org e tente novamente.
pause
exit /b 1
:fim
if errorlevel 1 (
 echo Nao foi possivel concluir. Leia a mensagem acima.
 pause
 exit /b 1
)
pause
exit /b 0
