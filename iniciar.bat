@echo off
title SENTINELA - unidade-01
cd /d "%~dp0"

rem Usa sempre o Python DO VENV por caminho explicito — ativacao via
rem activate.bat quebra se a pasta do projeto for movida de lugar.
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [SENTINELA] Primeira execucao: criando ambiente Python...
    python -m venv .venv
    echo [SENTINELA] Instalando dependencias ^(pode levar alguns minutos^)...
    "%VENV_PY%" -m pip install -r requirements.txt
    rem opencv-python (sem contrib) conflita com o opencv-contrib-python que
    rem usamos para o rastreador CSRT — garanta que so o contrib fique no venv
    "%VENV_PY%" -m pip uninstall -y opencv-python opencv-python-headless >nul 2>&1
    "%VENV_PY%" -m pip install --force-reinstall --no-deps "opencv-contrib-python>=4.9"
)

if not exist .env (
    copy .env.example .env >nul
    echo [SENTINELA] Arquivo .env criado - edite-o com o token do Telegram.
)

start "" http://localhost:8000
"%VENV_PY%" -m app.main
pause
