@echo off
setlocal
cd /d "%~dp0"
echo Instalando componentes locais de OCR e voz...
where py >nul 2>nul
if errorlevel 1 (
  set "KIARA_PY=python"
  set "KIARA_PY_ARGS="
) else (
  set "KIARA_PY=py"
  set "KIARA_PY_ARGS=-3"
)
"%KIARA_PY%" %KIARA_PY_ARGS% -m pip install -r requirements-capture.txt
if errorlevel 1 goto falha
where tesseract >nul 2>nul
if errorlevel 1 if not exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" (
  where winget >nul 2>nul
  if not errorlevel 1 (
    echo Instalando aplicativo Tesseract OCR pelo winget...
    winget install --id UB-Mannheim.TesseractOCR --exact --silent
    if errorlevel 1 echo Tesseract nao foi instalado. Instale pelo catalogo do Windows e reinicie o painel.
  ) else (
    echo Winget indisponivel. Instale o aplicativo Tesseract OCR no Windows.
  )
)
if /I "%~1"=="voz" (
  echo Baixando o modelo local opcional de voz. Aguarde...
  "%KIARA_PY%" %KIARA_PY_ARGS% -m kiara3.capture --install-model
  if errorlevel 1 goto falha
)
"%KIARA_PY%" %KIARA_PY_ARGS% -m kiara3.capture --status
echo.
echo OCR requer o aplicativo Tesseract OCR instalado no Windows.
echo Voz: execute INSTALAR_CAPTURA.bat voz para baixar o modelo opcional.
echo Abra o painel e escolha uma aba/janela autorizada com audio compartilhado.
echo A captura registra apenas premios provisorios; nao confirma fontes.
pause
exit /b 0
:falha
echo Falha na instalacao. Confira a mensagem acima e sua conexao.
pause
exit /b 1
