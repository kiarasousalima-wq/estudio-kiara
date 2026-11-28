@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto venv
where py >nul 2>&1
if not errorlevel 1 goto launcher
where python >nul 2>&1
if not errorlevel 1 goto python
 echo Python nao encontrado. Abra LEIA_PRIMEIRO.txt.
 goto fim
:venv
".venv\Scripts\python.exe" acceptance_f.py
 goto fim
:launcher
py -3 acceptance_f.py
 goto fim
:python
python acceptance_f.py
:fim
if exist "RELATORIO_VALIDACAO_G.txt" notepad "RELATORIO_VALIDACAO_G.txt"
pause
