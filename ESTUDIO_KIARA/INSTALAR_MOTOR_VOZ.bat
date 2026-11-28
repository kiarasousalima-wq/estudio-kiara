@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Abra ABRIR_ESTUDIO_KIARA primeiro e depois encerre o servidor.
 pause
 exit /b 1
)
echo Feche o Estudio Kiara antes de continuar.
echo Instalacao opcional: internet e pelo menos 2 GB livres para o modelo.
echo Fonte: Systran/faster-whisper-small no Hugging Face.
echo Nenhum audio pessoal sera enviado.
choice /C SN /N /M "Instalar biblioteca e baixar modelo se necessario? [S/N] "
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" voice_setup.py --preflight
if errorlevel 1 (
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements-voz.txt
if errorlevel 1 (
 echo Falha na instalacao da biblioteca. Nao prossiga.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 (
 echo Dependencias incompativeis. Nao prossiga.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" voice_setup.py --install
set "RC=%errorlevel%"
if exist "RELATORIO_VOZ_G8.json" notepad "RELATORIO_VOZ_G8.json"
pause
exit /b %RC%
