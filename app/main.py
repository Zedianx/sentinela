"""Ponto de entrada: `python -m app.main`."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

import uvicorn

from .api import criar_app
from .config import RAIZ, Config

# Console + arquivo: a janela do terminal fecha e leva o log junto — sem o
# arquivo, todo diagnóstico pós-morte vira arqueologia de banco de dados.
_formato = logging.Formatter(
    "%(asctime)s  %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S"
)
_arquivo = RotatingFileHandler(
    RAIZ / "sentinela.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
)
_arquivo.setFormatter(_formato)
_console = logging.StreamHandler()
_console.setFormatter(_formato)
logging.basicConfig(level=logging.INFO, handlers=[_console, _arquivo])

config = Config.carregar()
app = criar_app(config)

if __name__ == "__main__":
    print()
    print("  SENTINELA · unidade-01")
    print("  Dashboard: http://localhost:8000")
    print("  (na mesma rede, acesse pelo IP desta máquina, ex.: http://192.168.0.10:8000)")
    print()
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
