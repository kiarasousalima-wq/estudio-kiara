@echo off
setlocal
cd /d "%~dp0"
set "KIARA_PYTHON=%LocalAppData%\PalpitesHojeDaKiara\runtime-py312\Scripts\python.exe"
if exist "%KIARA_PYTHON%" goto executar
where py >nul 2>nul
if not errorlevel 1 goto py
where python >nul 2>nul
if not errorlevel 1 goto python
echo Python nao encontrado. Abra a Kiara antiga uma vez e tente novamente.
pause
exit /b 1
:executar
"%KIARA_PYTHON%" atualizar_pasta_existente.py
goto fim
:py
py -3.12 atualizar_pasta_existente.py
goto fim
:python
python atualizar_pasta_existente.py
:fim
set "KIARA_STATUS=%ERRORLEVEL%"
echo.
pause
exit /b %KIARA_STATUS%
