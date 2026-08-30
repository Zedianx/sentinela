#!/usr/bin/env bash
# SENTINELA · unidade-01 — inicialização
cd "$(dirname "$0")"

# Usa sempre o Python DO VENV por caminho explícito — o activate quebra
# se a pasta do projeto for movida de lugar.
VENV_PY=".venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
    echo "[SENTINELA] Primeira execução: criando ambiente Python…"
    python3 -m venv .venv
    echo "[SENTINELA] Instalando dependências (pode levar alguns minutos)…"
    "$VENV_PY" -m pip install -r requirements.txt
    # opencv-python (sem contrib) conflita com o opencv-contrib-python que
    # usamos para o rastreador CSRT — garanta que só o contrib fique no venv
    "$VENV_PY" -m pip uninstall -y opencv-python opencv-python-headless >/dev/null 2>&1
    "$VENV_PY" -m pip install --force-reinstall --no-deps 'opencv-contrib-python>=4.9'
fi

if [ ! -f .env ]; then
    cp .env.example .env
    echo "[SENTINELA] Arquivo .env criado — edite-o com o token do Telegram."
fi

( sleep 3 && (xdg-open http://localhost:8000 || open http://localhost:8000) >/dev/null 2>&1 ) &
"$VENV_PY" -m app.main
