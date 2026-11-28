@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Execute ABRIR_ESTUDIO_KIARA primeiro.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements-test.txt
if errorlevel 1 goto erro
".venv\Scripts\python.exe" -m pytest -q
if errorlevel 1 goto erro
pause
exit /b 0
:erro
echo Teste nao concluido com sucesso.
pause
exit /b 1
