@echo off
setlocal
title AXION - Install

cd /d "%~dp0"

echo ========================================
echo AXION // V10 CLEANSTART FOUNDATION
echo Instalando ambiente...
echo ========================================

where python >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado.
    echo Instale o Python e marque Add python.exe to PATH.
    pause
    exit /b 1
)

if not exist "requirements.txt" (
    echo ERRO: requirements.txt nao encontrado na pasta do AXION.
    echo Pasta atual: %CD%
    pause
    exit /b 1
)

python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo Instalacao concluida.
echo Agora execute run.bat
pause
