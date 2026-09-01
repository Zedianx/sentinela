"""IDs de trilha para as pessoas detectadas.

São duas implementações atrás da MESMA interface e o chamador escolhe.

- Se o detector já rastreou (ByteTrack), os IDs vêm prontos. Aqui a gente
  só aplica a política de confirmar, expirar e contar.
- Se não vieram IDs, cai no matcher guloso por IoU entre quadros
  consecutivos. Ele é barato e serve para câmera fixa. Só que é frágil.
  Foi ele que emitiu 77 IDs numa sessão com uma pessoa só.

Módulo puro sem cv2 e sem I/O. O relógio entra por parâmetro.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .geometria import Retangulo


@dataclass(frozen=True)
class PessoaRastreada:
    id: int
    caixa: Retangulo


@dataclass
class _Trilha:
    caixa: Retangulo
    ultimo_visto: float
    vistas: int = 1


@dataclass
class RastreadorPessoas:
    iou_minimo: float = 0.25
    ttl_s: float = 1.5          # sem match por esse tempo → a trilha morre

    # Uma trilha só é publicada depois de vista este tanto de vezes. Uma
    # detecção isolada de um quadro é ruído do YOLO. Pode ser um reflexo,
    # uma sombra ou o casaco na cadeira. Cada uma delas virava uma
    # "aproximação" de 0,0 s no banco e mais um suspeito no dossiê do furto.
    min_hits: int = 2

    _trilhas: dict[int, _Trilha] = field(default_factory=dict)
    _proximo_id: int = 1

    def atribuir(
        self,
        caixas: list[Retangulo],
        agora: float,
        ids: list[int | None] | None = None,
    ) -> list[PessoaRastreada]:
        """Dá um ID estável a cada caixa e devolve só as trilhas confirmadas.

        `ids` são os do detector (ByteTrack) quando existem. Onde vier None,
        o matcher por IoU preenche a lacuna.
        """
        self._expirar(agora)
        atribuicao = self._casar_por_iou(caixas, ids)

        resultado: list[PessoaRastreada] = []
        for i, caixa in enumerate(caixas):
            tid = atribuicao.get(i)
            if tid is None:
                tid = self._novo_id()
            trilha = self._trilhas.get(tid)
            vistas = trilha.vistas + 1 if trilha is not None else 1
            self._trilhas[tid] = _Trilha(caixa=caixa, ultimo_visto=agora, vistas=vistas)
            if vistas >= self.min_hits:
                resultado.append(PessoaRastreada(id=tid, caixa=caixa))
        return resultado

    # ------------------------------------------------------------ internos
    def _expirar(self, agora: float) -> None:
        # trilha vencida sai ANTES do matching e assim não captura caixa nova
        for tid in [
            t for t, tr in self._trilhas.items() if agora - tr.ultimo_visto > self.ttl_s
        ]:
            del self._trilhas[tid]

    def _novo_id(self) -> int:
        # nunca reaproveitar um id que o ByteTrack possa emitir depois
        while self._proximo_id in self._trilhas:
            self._proximo_id += 1
        tid = self._proximo_id
        self._proximo_id += 1
        return tid

    def _casar_por_iou(
        self, caixas: list[Retangulo], ids: list[int | None] | None
    ) -> dict[int, int]:
        """índice da caixa → id da trilha."""
        atribuicao: dict[int, int] = {}
        trilhas_usadas: set[int] = set()

        # IDs do detector têm prioridade porque vêm de uma associação melhor
        if ids is not None:
            for i, tid in enumerate(ids[: len(caixas)]):
                if tid is not None:
                    atribuicao[i] = int(tid)
                    trilhas_usadas.add(int(tid))

        pendentes = [i for i in range(len(caixas)) if i not in atribuicao]
        if not pendentes:
            return atribuicao

        pares = sorted(
            (
                (trilha.caixa.iou(caixas[i]), tid, i)
                for tid, trilha in self._trilhas.items()
                if tid not in trilhas_usadas
                for i in pendentes
            ),
            reverse=True,
        )
        for valor, tid, i in pares:
            if valor < self.iou_minimo:
                break
            if tid in trilhas_usadas or i in atribuicao:
                continue
            atribuicao[i] = tid
            trilhas_usadas.add(tid)
        return atribuicao
