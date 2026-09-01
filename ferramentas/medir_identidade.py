"""Mede a qualidade da identificação de pessoas a partir de uma sessão real.

Existe porque "a identificação melhorou" era opinião antes deste plano. Duas
medições feitas de olho já se mostraram erradas por fator 4. Uma delas
cronometrava uma coisa e afirmava outra. Aqui os cinco números saem do banco
e do log que o sistema já produz. A mesma sessão pode ser remedida depois de
cada mudança.

Uso:
    python ferramentas/medir_identidade.py --pessoas 2
    python ferramentas/medir_identidade.py --pessoas 2 --desde "23:00"

`--pessoas` é a única informação que a máquina não tem. São quantas pessoas
DIFERENTES de fato apareceram na sessão. É a verdade-terreno e só quem
estava lá sabe.
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "sentinela.db"
LOG = RAIZ / "sentinela.log"

# Uma linha do log real chega assim.
# `23:09:07  INFO    app.pessoas: Pessoa nova na galeria: #20 (trilha 48), ...`
_NOVA = re.compile(r"(\d\d:\d\d:\d\d).*Pessoa nova na galeria: #(\d+) \(trilha (\d+)\)(.*)")
_RECONHECIDA = re.compile(r"(\d\d:\d\d:\d\d).*Pessoa reconhecida: #(\d+) \(([\d.]+)\).*trilha (\d+)")


def _linhas_do_log(desde: str | None) -> list[str]:
    if not LOG.exists():
        return []
    bruto = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    if desde is None:
        return bruto
    return [ln for ln in bruto if (ln[:8] >= desde if len(ln) >= 8 else False)]


def coletar(desde: str | None) -> dict:
    """Extrai as decisões de identidade do log."""
    novas, reconhecidas, motivos, trilhas = [], [], Counter(), set()
    for linha in _linhas_do_log(desde):
        if (m := _NOVA.search(linha)):
            hora, uid, trilha, cauda = m.groups()
            novas.append((hora, int(uid), int(trilha)))
            trilhas.add(int(trilha))
            if "ambíguo" in cauda or "ambiguo" in cauda:
                motivos["ambiguidade"] += 1
            elif "melhor casamento" in cauda:
                motivos["abaixo do limiar"] += 1
            elif "galeria vazia" in cauda:
                motivos["galeria vazia"] += 1
            else:
                motivos["outro"] += 1
        elif (m := _RECONHECIDA.search(linha)):
            hora, uid, nota, trilha = m.groups()
            reconhecidas.append((hora, int(uid), float(nota), int(trilha)))
            trilhas.add(int(trilha))
    return {"novas": novas, "reconhecidas": reconhecidas,
            "motivos": motivos, "trilhas": trilhas}


def galeria() -> list[tuple[int, int, float]]:
    if not BANCO.exists():
        return []
    con = sqlite3.connect(BANCO)
    try:
        return list(con.execute(
            "SELECT id, visitas, visto_em FROM pessoas_conhecidas ORDER BY id"))
    finally:
        con.close()


def relatar(dados: dict, pessoas_reais: int) -> int:
    """Imprime as cinco métricas. Devolve o número de metas reprovadas."""
    novas, reconhecidas = dados["novas"], dados["reconhecidas"]
    decisoes = len(novas) + len(reconhecidas)
    linhas = galeria()

    print(f"\n{'='*66}\n  IDENTIFICAÇÃO DE PESSOAS · {pessoas_reais} pessoa(s) real(is)\n{'='*66}")
    print(f"\ndecisões de identidade: {decisoes}"
          f"  ({len(reconhecidas)} reconhecimentos, {len(novas)} identidades novas)")

    if novas:
        print("\nmotivo de cada identidade nova:")
        for motivo, n in dados["motivos"].most_common():
            print(f"   {n:3d}  {motivo}")

    if reconhecidas:
        notas = sorted(n for _, _, n, _ in reconhecidas)
        print(f"\nnotas dos reconhecimentos: {notas[0]:.2f} a {notas[-1]:.2f}"
              f"  (mediana {notas[len(notas)//2]:.2f})")

    reprovadas = 0

    def metrica(nome: str, valor, meta_txt: str, passou: bool) -> None:
        nonlocal reprovadas
        if not passou:
            reprovadas += 1
        print(f"  {'OK ' if passou else '!! '} {nome:<26} {valor:>10}   meta {meta_txt}")

    print(f"\n{'-'*66}\n  MÉTRICAS\n{'-'*66}")

    uids = len(linhas) if linhas else len({u for _, u, _ in novas})
    inflacao = uids / max(pessoas_reais, 1)
    metrica("inflação da galeria", f"{inflacao:.1f}x", "<= 1,5x", inflacao <= 1.5)

    cobertura = len(reconhecidas) / decisoes if decisoes else 0.0
    metrica("cobertura de reencontro", f"{cobertura:5.0%}", ">= 85%", cobertura >= 0.85)

    # Contaminação só é detectável com verdade-terreno por trilha. Aqui a
    # gente reporta o sinal indireto. Uma galeria MENOR que o número de
    # pessoas reais significa que duas pessoas foram fundidas numa só.
    contaminado = uids < pessoas_reais
    metrica("contaminação (uids < reais)", "sim" if contaminado else "não",
            "não", not contaminado)

    frag = len(dados["trilhas"]) / max(pessoas_reais, 1)
    metrica("trilhas por pessoa", f"{frag:.1f}", "<= 3", frag <= 3.0)

    if linhas:
        print(f"\ngaleria ({len(linhas)} identidades):")
        for uid, visitas, visto in linhas:
            quando = time.strftime("%H:%M:%S", time.localtime(visto))
            print(f"   #{uid:<3} {visitas:2d} visita(s)   visto {quando}")

    print(f"\n{'='*66}")
    print("  APROVADO em todas as metas" if reprovadas == 0
          else f"  {reprovadas} meta(s) reprovada(s)")
    print(f"{'='*66}\n")
    return reprovadas


def main() -> int:
    # o console do Windows nasce em cp1252 e engasga com os acentos
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pessoas", type=int, required=True,
                   help="quantas pessoas DIFERENTES apareceram (verdade-terreno)")
    p.add_argument("--desde", default=None,
                   help="hora inicial HH:MM:SS para recortar a sessão no log")
    a = p.parse_args()
    dados = coletar(a.desde)
    if not dados["novas"] and not dados["reconhecidas"]:
        print("Nenhuma decisão de identidade no log. Rode uma sessão primeiro.")
        return 2
    return 1 if relatar(dados, a.pessoas) else 0


if __name__ == "__main__":
    sys.exit(main())
