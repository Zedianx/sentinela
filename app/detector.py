"""Detecção de pessoas a cada tick (YOLOv8n) e de objetos sob demanda (YOLOE).

A responsabilidade é uma só. Recebe um frame e devolve caixas normalizadas.
Nenhuma regra de negócio vive aqui.

São DOIS modelos de propósito diferente e a separação é deliberada.

- Pessoas a cada tick. O YOLOv8n leva ~28 ms com a máquina livre e
  precisa ser rápido.
- Objetos sob demanda. O YOLOE prompt-free leva ~294 ms e traz **4585
  classes** em vez das 80 do COCO. Roda só na marcação e na validação
  periódica, então o custo não entra no laço de 10 fps.

Isso importa muito. Sem um detector que conheça o objeto, todo o caminho
"genérico" do rastreador entra em ação. Esse caminho é GrabCut, casamento
por template e validação por aparência. Foi ele que produziu os falsos
alarmes reais deste sistema. Um objeto com classe conhecida é rastreado com
muito mais firmeza.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import RAIZ
from .geometria import Retangulo
from .rotulos import ROTULO_GENERICO, rotulo, traduzir

log = logging.getLogger(__name__)

_CLASSE_PESSOA = 0  # índice da classe "person" no COCO.
# prompt-free traz o vocabulário embutido e não baixa o MobileCLIP de 572 MB.
_MODELO_AMPLO = "yoloe-11s-seg-pf.pt"
# config própria e versionada. Os comentários estão dentro do arquivo.
_CONFIG_TRACKER = Path(__file__).with_name("bytetrack.yaml")


def _reservar_cpu() -> None:
    """Deixa um núcleo livre para a captura e o vídeo do painel.

    O torch pega TODOS os núcleos por padrão e aí as outras threads do
    sistema disputam sobra. A câmera entregava 26 quadros por segundo
    sozinha e só 15 chegavam ao painel.

    Medido nesta máquina de 4 núcleos, o YOLO nem fica mais lento. São
    27,8 ms com 3 threads contra 30,7 ms com 4. Paralelizar um modelo
    pequeno em todos os núcleos custa mais em sincronização do que rende.
    """
    try:
        import os

        import torch

        nucleos = os.cpu_count() or 2
        torch.set_num_threads(max(1, min(torch.get_num_threads(), nucleos // 2 - 1)))
        log.info("Torch limitado a %d threads (%d núcleos)", torch.get_num_threads(), nucleos)
    except Exception:  # torch ausente ou API mudou e aí o padrão dele serve
        log.debug("Não consegui ajustar as threads do torch, seguindo no padrão")


def _isolar_da_rede() -> None:
    """Impede o ultralytics de tocar a rede quando os pesos já estão aqui.

    Este é um sistema de vigilância LOCAL e o README promete isso. Mesmo
    assim o ultralytics resolve DNS no import para decidir se está online.
    Ele ainda manda telemetria anônima (`SETTINGS["sync"]`) e baixa a fonte
    Arial na primeira anotação. Com internet ruim de dados móveis cada uma
    dessas idas é uma espera no arranque. Sem internet nenhuma vira um
    timeout.

    A condição importa muito. Só desliga a rede se os pesos JÁ existirem.
    Numa instalação nova o download é justamente o que precisa acontecer, e
    forçar o modo offline ali deixaria o sistema sem modelo nenhum.
    """
    import os

    if os.environ.get("YOLO_OFFLINE"):
        return                                  # o usuário já decidiu.
    pesos = list(RAIZ.glob("*.pt"))
    if not pesos:
        log.info("Sem pesos locais, permitindo o download na primeira execução")
        return
    os.environ["YOLO_OFFLINE"] = "1"
    log.info(
        "Modo offline: %d arquivo(s) de pesos já presente(s), nenhuma ida à rede",
        len(pesos),
    )


def _calar_telemetria() -> None:
    """Desliga o envio de estatísticas de uso do ultralytics.

    Chamado depois do import porque a configuração vive num objeto dele.
    Só vale para este processo. O arquivo de configuração do usuário fica
    intocado.
    """
    try:
        from ultralytics.utils import SETTINGS

        SETTINGS["sync"] = False
    except Exception:
        log.debug("Não consegui desligar a telemetria do ultralytics, seguindo")


def _rotulo_da_deteccao(classe_id: int, nomes: dict | None) -> str:
    """Nome legível de uma classe no vocabulário do modelo ou no COCO."""
    if nomes:
        bruto = nomes.get(classe_id)
        if bruto:
            return traduzir(str(bruto))
        return ROTULO_GENERICO
    return rotulo(classe_id)


@dataclass(frozen=True)
class Deteccao:
    """Uma detecção genérica com caixa e identidade da classe."""

    caixa: Retangulo
    classe_id: int
    rotulo: str  # já em pt-BR
    confianca: float


@dataclass(frozen=True)
class PessoaDetectada:
    """Uma pessoa no quadro, com o ID da trilha se o tracker soube dar um.

    `trilha_id` é EFÊMERO. Vale enquanto a pessoa está em cena e some
    quando ela sai. Identidade é outra coisa e quem cuida dela é a
    MemoriaPessoas.
    """

    caixa: Retangulo
    trilha_id: int | None = None
    confianca: float = 0.0


class DetectorPessoas:
    def __init__(
        self,
        # 0,25 e não 0,45. Era este corte que apagava a pessoa em contraluz
        # ou meio ocluída e a fazia renascer com ID novo. O ByteTrack usa as
        # detecções fracas para MANTER trilhas, e não para abrir novas. Quem
        # decide abrir é o `new_track_thresh` do bytetrack.yaml.
        confianca_minima: float = 0.25,
        tamanho_inferencia: int = 416,
        usar_vocabulario_amplo: bool = True,
    ) -> None:
        self.confianca_minima = confianca_minima
        self.tamanho_inferencia = tamanho_inferencia
        self.usar_vocabulario_amplo = usar_vocabulario_amplo
        self._modelo = None          # pessoas a cada tick.
        self._modelo_objetos = None  # objetos sob demanda.
        self._tracker_ok = True      # vira False no 1º fracasso do ByteTrack.

    def _carregar(self):
        if self._modelo is None:
            _reservar_cpu()
            _isolar_da_rede()               # antes do import porque ele checa DNS ali.
            from ultralytics import YOLO  # import tardio porque é pesado.

            _calar_telemetria()

            log.info("Carregando YOLOv8n (primeira execução baixa ~6 MB)…")
            self._modelo = YOLO("yolov8n.pt")
        return self._modelo

    def _carregar_amplo(self):
        from ultralytics import YOLOE  # import tardio.

        log.info(
            "Carregando %s: vocabulário de 4585 classes "
            "(primeira execução baixa ~27 MB)…", _MODELO_AMPLO,
        )
        return YOLOE(_MODELO_AMPLO)

    def _modelo_para_objetos(self):
        """Usa o de vocabulário amplo. Cai no COCO se ele não estiver aqui.

        Sem rede ou sem os pesos, seguir com 80 classes é muito melhor do
        que deixar o sistema cego. A marcação continua funcionando, só com
        um rótulo mais pobre.
        """
        if self._modelo_objetos is not None:
            return self._modelo_objetos
        if self.usar_vocabulario_amplo:
            try:
                self._modelo_objetos = self._carregar_amplo()
                return self._modelo_objetos
            except Exception as exc:
                log.warning(
                    "Vocabulário amplo indisponível (%s), seguindo com as 80 "
                    "classes do COCO", exc,
                )
                self.usar_vocabulario_amplo = False
        self._modelo_objetos = self._carregar_coco()
        return self._modelo_objetos

    def _carregar_coco(self):
        """COCO para objetos em instância SEPARADA da de pessoas.

        É o mesmo arquivo de pesos e um objeto diferente de propósito. O
        `predict` reconfigura `model.predictor`, e é ali que o `track`
        guarda o estado do ByteTrack. Reaproveitar a instância zeraria as
        trilhas de pessoas a cada validação periódica do objeto. A
        identidade de quem chegou perto se perderia justo na vigilância.
        """
        from ultralytics import YOLO

        return YOLO("yolov8n.pt")

    def detectar(self, frame: np.ndarray) -> list[Retangulo]:
        """Só as caixas das pessoas e sem identidade. Mantido para quem não
        precisa de trilha (e para o caminho de emergência de `rastrear`)."""
        return [p.caixa for p in self._detectar_pessoas(frame)]

    def _detectar_pessoas(self, frame: np.ndarray) -> list[PessoaDetectada]:
        modelo = self._carregar()
        h, w = frame.shape[:2]
        resultados = modelo.predict(
            frame,
            imgsz=self.tamanho_inferencia,
            conf=self.confianca_minima,
            classes=[_CLASSE_PESSOA],
            verbose=False,
        )
        return self._extrair(resultados, w, h)

    def rastrear(self, frame: np.ndarray) -> list[PessoaDetectada]:
        """Pessoas COM ID de trilha pelo ByteTrack.

        O ganho vem do segundo estágio de associação, que casa trilhas
        contra detecções fracas. São exatamente as que o corte de confiança
        antigo descartava. Por isso a mesma pessoa renascia com ID novo a
        cada piscada do detector. O filtro de Kalman aqui pouco importa.

        Se o tracker falhar por qualquer motivo, cai para a detecção sem
        ID. O sistema perde a memória de quem é quem e segue enxergando
        pessoas. Ficar cego seria muito pior.
        """
        if not self._tracker_ok:
            return self._detectar_pessoas(frame)
        modelo = self._carregar()
        h, w = frame.shape[:2]
        try:
            resultados = modelo.track(
                frame,
                imgsz=self.tamanho_inferencia,
                conf=self.confianca_minima,
                classes=[_CLASSE_PESSOA],
                tracker=str(_CONFIG_TRACKER),
                persist=True,          # mantém as trilhas entre chamadas.
                verbose=False,
            )
        except Exception:
            # uma vez só, senão o log encheria a 9 fps.
            self._tracker_ok = False
            log.exception(
                "ByteTrack indisponível, seguindo sem identidade de pessoas. "
                "Confira se `lapx` está instalado (veja requirements.txt)."
            )
            return self._detectar_pessoas(frame)
        return self._extrair(resultados, w, h)

    @staticmethod
    def _extrair(resultados, w: int, h: int) -> list[PessoaDetectada]:
        pessoas: list[PessoaDetectada] = []
        for r in resultados:
            caixas = getattr(r, "boxes", None)
            if caixas is None or len(caixas) == 0:
                continue
            xyxy = caixas.xyxy.cpu().numpy()
            # `.id` é None quando não houve detecção alguma OU quando o
            # modelo rodou por `predict` em vez de `track`.
            ids = caixas.id
            ids = ids.cpu().numpy().astype(int) if ids is not None else [None] * len(xyxy)
            confs = (
                caixas.conf.cpu().numpy() if caixas.conf is not None
                else [0.0] * len(xyxy)
            )
            for (x1, y1, x2, y2), tid, cf in zip(xyxy, ids, confs):
                pessoas.append(
                    PessoaDetectada(
                        caixa=Retangulo.de_pixels(x1, y1, x2, y2, w, h),
                        trilha_id=int(tid) if tid is not None else None,
                        confianca=float(cf),
                    )
                )
        return pessoas

    def detectar_objetos(
        self,
        frame: np.ndarray,
        classes: list[int] | None = None,
        confianca: float = 0.25,
    ) -> list[Deteccao]:
        """Detecção geral com classe e rótulo no vocabulário mais rico que houver.

        Usada só na marcação do objeto, na re-aquisição e na validação
        periódica. Nunca a cada tick, porque é ~2,5× mais cara que a
        detecção de pessoas.
        """
        modelo = self._modelo_para_objetos()
        h, w = frame.shape[:2]
        resultados = modelo.predict(
            frame,
            imgsz=self.tamanho_inferencia,
            conf=confianca,
            classes=classes,
            verbose=False,
        )
        deteccoes: list[Deteccao] = []
        for r in resultados:
            nomes = getattr(r, "names", None)
            xyxy = r.boxes.xyxy.cpu().numpy()
            ids = r.boxes.cls.cpu().numpy().astype(int)
            confs = r.boxes.conf.cpu().numpy()
            for (x1, y1, x2, y2), cid, cf in zip(xyxy, ids, confs):
                deteccoes.append(
                    Deteccao(
                        caixa=Retangulo.de_pixels(x1, y1, x2, y2, w, h),
                        classe_id=int(cid),
                        rotulo=_rotulo_da_deteccao(int(cid), nomes),
                        confianca=float(cf),
                    )
                )
        return deteccoes
