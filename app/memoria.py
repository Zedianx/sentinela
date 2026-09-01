"""Memória de objetos que o usuário nomeou.

O YOLO só conhece as 80 classes do COCO. Você marca algo fora dessa lista
e o sistema pergunta "que objeto é esse?". Pode ser a sua carteira, um
molho de chaves ou o crachá. Ele guarda a assinatura visual junto com o
nome. Da próxima vez que você marcar algo parecido, ele já sabe o nome.

A assinatura é a mesma dupla usada na re-aquisição. Ela junta o recorte
64x64 em tons de cinza para a forma e o histograma HSV para a cor. Guardar
as duas evita confundir objetos de mesmo formato e cores diferentes.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from .rastreador import _FORMA_HIST, _TAMANHO_REF, _correlacao_hist, _ncc

log = logging.getLogger(__name__)

_FORMA_NCC = _TAMANHO_REF


@dataclass(frozen=True)
class ObjetoLembrado:
    id: int
    nome: str
    semelhanca: float


def _serializar(matriz: np.ndarray | None) -> bytes:
    return b"" if matriz is None else matriz.astype(np.float32).tobytes()


def _desserializar(dados: bytes, forma: tuple[int, ...]) -> np.ndarray | None:
    if not dados:
        return None
    esperado = int(np.prod(forma))
    matriz = np.frombuffer(dados, dtype=np.float32)
    if matriz.size != esperado:
        return None
    return matriz.reshape(forma).copy()


class MemoriaObjetos:
    """Reconhece e memoriza objetos pelo nome que o usuário deu."""

    def __init__(
        self,
        armazenamento,
        limiar_ncc: float = 0.62,
        limiar_hist: float = 0.60,
    ) -> None:
        self.armazenamento = armazenamento
        self.limiar_ncc = limiar_ncc
        self.limiar_hist = limiar_hist

    def reconhecer(
        self, ncc: np.ndarray | None, hist: np.ndarray | None, agora: float
    ) -> ObjetoLembrado | None:
        """Procura na memória um objeto com esta cara. None se não reconhecer."""
        if ncc is None and hist is None:
            return None
        melhor: ObjetoLembrado | None = None
        for registro in self.armazenamento.listar_objetos_conhecidos():
            ref_ncc = _desserializar(registro["ncc"], _FORMA_NCC)
            ref_hist = _desserializar(registro["hist"], _FORMA_HIST)
            nota_forma = _ncc(ref_ncc, ncc)
            nota_cor = _correlacao_hist(ref_hist, hist)
            if nota_forma < self.limiar_ncc or nota_cor < self.limiar_hist:
                continue
            semelhanca = (nota_forma + nota_cor) / 2.0
            if melhor is None or semelhanca > melhor.semelhanca:
                melhor = ObjetoLembrado(registro["id"], registro["nome"], semelhanca)
        if melhor is not None:
            self.armazenamento.tocar_objeto_conhecido(melhor.id, agora)
            log.info("Objeto reconhecido da memória: %s (%.2f)", melhor.nome, melhor.semelhanca)
        return melhor

    def memorizar(
        self,
        nome: str,
        ncc: np.ndarray | None,
        hist: np.ndarray | None,
        thumb_jpg: bytes | None,
        agora: float,
    ) -> int:
        """Guarda o nome que o usuário deu junto da assinatura visual atual."""
        id_objeto = self.armazenamento.salvar_objeto_conhecido(
            nome, _serializar(ncc), _serializar(hist), thumb_jpg, agora
        )
        log.info("Objeto memorizado: %r (id %d)", nome, id_objeto)
        return id_objeto

    def listar(self) -> list[dict]:
        """Objetos lembrados e agrupados por nome.

        O mesmo objeto pode ter várias aparências aprendidas, de ângulos ou
        luzes diferentes. Para quem lê continua sendo um objeto só.
        """
        por_nome: dict[str, dict] = {}
        for r in self.armazenamento.listar_objetos_conhecidos():
            atual = por_nome.get(r["nome"])
            if atual is None:
                por_nome[r["nome"]] = {
                    "nome": r["nome"],
                    "thumb": r["thumb"],
                    "visto_em": r["visto_em"],
                    "criado_em": r["criado_em"],
                    "vistas": 1,
                }
                continue
            atual["vistas"] += 1
            atual["thumb"] = atual["thumb"] or r["thumb"]
            atual["visto_em"] = max(atual["visto_em"], r["visto_em"])
            atual["criado_em"] = min(atual["criado_em"], r["criado_em"])
        return sorted(por_nome.values(), key=lambda o: -o["visto_em"])

    def esquecer(self, nome: str) -> int:
        """Esquece o objeto e todas as aparências aprendidas dele."""
        removidos = 0
        for r in self.armazenamento.listar_objetos_conhecidos():
            if r["nome"] == nome:
                self.armazenamento.esquecer_objeto(r["id"])
                removidos += 1
        if removidos:
            log.info("Objeto esquecido: %r (%d aparências)", nome, removidos)
        return removidos
