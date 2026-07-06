@echo off
setlocal
title AXION // V10 CLEANSTART FOUNDATION

cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
    echo Ambiente virtual nao encontrado.
    echo Execute install.bat primeiro.
    pause
    exit /b 1
)

call .venv\Scripts\activate
python run.py
pause
