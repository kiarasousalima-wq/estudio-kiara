@echo off
cd /d "%~dp0"
if not exist "dados\entrada" mkdir "dados\entrada"
start "" explorer.exe "%~dp0dados\entrada"
