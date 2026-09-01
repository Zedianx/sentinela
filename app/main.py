"""Ponto de entrada: `python -m app.main`."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

import uvicorn

from .api import criar_app
from .config import RAIZ, Config

# Log no console e em arquivo. A janela do terminal fecha e leva o log
# junto. Sem o arquivo o diagnóstico pós-morte vira arqueologia de banco
# de dados.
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

PORTA = 8000

config = Config.carregar()
app = criar_app(config)


def _quem_ocupa(porta: int) -> str | None:
    """Nome do processo que já está escutando nessa porta, se houver.

    Sem isto abrir o Sentinela duas vezes joga um traceback de
    `[WinError 10048]` na cara de quem só queria ligar o sistema. O erro
    diz "apenas uma utilização de cada endereço de soquete". É verdadeiro
    e inútil, e nem menciona que o painel já está no ar.
    """
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", porta)) != 0:
            return None
    try:  # o nome do processo é opcional e a porta ocupada já basta
        import subprocess

        saida = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"(Get-Process -Id (Get-NetTCPConnection -LocalPort {porta} "
             "-State Listen).OwningProcess).ProcessName"],
            capture_output=True, text=True, timeout=8,
        ).stdout.strip()
        return saida or "outro programa"
    except Exception:
        return "outro programa"


if __name__ == "__main__":
    ocupante = _quem_ocupa(PORTA)
    if ocupante:
        print()
        print(f"  A porta {PORTA} já está em uso por: {ocupante}")
        print()
        print("  O Sentinela provavelmente já está rodando.")
        print(f"  Abra o painel em  http://localhost:{PORTA}")
        print()
        print("  Se quiser reiniciar, feche a outra janela do Sentinela")
        print("  (ou encerre o processo acima) e rode de novo.")
        print()
        raise SystemExit(1)

    print()
    print("  SENTINELA · unidade-01")
    print(f"  Dashboard: http://localhost:{PORTA}")
    print("  (na mesma rede, acesse pelo IP desta máquina, ex.: http://192.168.0.10:8000)")
    print()
    uvicorn.run(app, host="0.0.0.0", port=PORTA, log_level="warning")
