"""Configuração central do SENTINELA.

Tudo que é ajustável vive em config.yaml (parâmetros) e .env (segredos).
Nenhum limiar, tempo ou token fica solto no código.
"""
from __future__ import annotations

import logging
import os
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

from .geometria import Retangulo
from .guardiao import ConfigGuardiao
from .rastreador import ConfigRastreamento

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO_CONFIG = RAIZ / "config.yaml"


@dataclass
class ConfigCamera:
    fonte: str = "0"                  # "0" = webcam ou uma URL `rtsp://usuario:senha@ip:554/onvif2`
    largura_processamento: int = 960
    # Fluidez do vídeo do painel e independente da análise. Desenhar e
    # comprimir custa ~5 ms, então 30 aqui pesa ~15% de um núcleo. A
    # análise fica presa ao YOLO (~28 ms) e ao CSRT (75 a 88 ms). Ela não
    # passa de 7 a 10 fps nesta CPU por mais que a gente aumente o número.
    fps_painel: int = 30


@dataclass
class ConfigDeteccao:
    # Baixo de propósito. É o corte que alimenta o SEGUNDO estágio do
    # ByteTrack, que casa trilhas contra detecções fracas. A 0,45 a pessoa
    # em contraluz ou meio ocluída sumia e renascia com ID novo a cada
    # piscada do detector. Deu 77 IDs numa sessão com uma pessoa só. Quem
    # decide abrir trilha nova é o `new_track_thresh` do bytetrack.yaml.
    confianca_minima: float = 0.25
    # Teto da ANÁLISE e não do vídeo (o do vídeo é `camera.fps_painel`).
    # Medido nesta máquina com o resto do sistema ocioso. O YOLO leva
    # ~28 ms e o CSRT leva ~75 a 88 ms. Isso dá 7 a 10 fps reais com um
    # objeto marcado e este valor raramente é o que limita. Medir com o
    # servidor rodando dá ~100 ms para o YOLO. Aí é disputa de CPU e não
    # custo do modelo. Ele existe para não queimar CPU à toa com a cena
    # parada.
    intervalo_inferencia_s: float = 0.10


@dataclass
class RegraAlerta:
    """O que fazer quando um evento deste tipo acontece."""

    telegram: bool = True
    som: bool = True          # o dashboard é quem toca o som (Web Audio).
    cooldown_s: float = 0.0


def _regras_padrao() -> dict[str, RegraAlerta]:
    return {
        "atencao": RegraAlerta(telegram=True, som=True, cooldown_s=30.0),
        "critico": RegraAlerta(telegram=True, som=True, cooldown_s=15.0),
        "violado": RegraAlerta(telegram=True, som=True, cooldown_s=0.0),
        "restaurado": RegraAlerta(telegram=True, som=False, cooldown_s=0.0),
        "movimento": RegraAlerta(telegram=False, som=True, cooldown_s=20.0),
        "procurando": RegraAlerta(telegram=False, som=True, cooldown_s=30.0),
    }


@dataclass
class ConfigAlertas:
    regras: dict[str, RegraAlerta] = field(default_factory=_regras_padrao)
    janela_suspeitos_s: float = 120.0   # quem esteve perto nesse período entra no dossiê.
    retencao_dias: float = 7.0          # histórico além disso é expurgado e o furto fica.


@dataclass
class Config:
    camera: ConfigCamera = field(default_factory=ConfigCamera)
    guardiao: ConfigGuardiao = field(default_factory=ConfigGuardiao)
    deteccao: ConfigDeteccao = field(default_factory=ConfigDeteccao)
    alertas: ConfigAlertas = field(default_factory=ConfigAlertas)
    rastreamento: ConfigRastreamento = field(default_factory=ConfigRastreamento)
    objeto: Retangulo | None = None
    objeto_rotulo: str | None = None      # sobrevive a reinício p/ re-aquisição.
    objeto_classe_id: int | None = None
    # caminho do yaml, injetável para que teste nenhum toque o arquivo real.
    caminho: Path = ARQUIVO_CONFIG
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    # segredos do .env que nunca vão para o config.yaml.
    telegram_token: str = ""
    telegram_chat_id: str = ""

    @classmethod
    def carregar(cls) -> "Config":
        load_dotenv(RAIZ / ".env")
        cfg = cls(
            telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        )
        if cfg.caminho.exists():
            try:
                dados = yaml.safe_load(cfg.caminho.read_text(encoding="utf-8")) or {}
                cfg._aplicar(dados)
                log.info("Configuração carregada de %s", cfg.caminho.name)
            except Exception:
                # um yaml corrompido não pode impedir o sistema de subir.
                # Melhor vigiar com os padrões do que não vigiar.
                log.exception(
                    "config.yaml ilegível, seguindo com os padrões (o arquivo "
                    "será reescrito no próximo ajuste)"
                )
        else:
            cfg.salvar()
            log.info("config.yaml criado com valores padrão")
        return cfg

    def _aplicar(self, dados: dict) -> None:
        """Escreve no objeto vivo o que veio do `config.yaml`.

        Roda uma vez no `carregar` logo depois de ler o arquivo. O
        `setattr` aqui é dinâmico e aceita qualquer nome de campo. Chave
        que o destino não conhece vira aviso e não some calada.

        A seção `alertas` é montada à mão de propósito. Ela guarda
        dataclass dentro de dicionário. O `setattr` cru trocaria a
        `RegraAlerta` por um dict solto.
        """
        for secao, alvo in (
            ("camera", self.camera),
            ("guardiao", self.guardiao),
            ("deteccao", self.deteccao),
            ("rastreamento", self.rastreamento),
        ):
            for chave, valor in (dados.get(secao) or {}).items():
                if hasattr(alvo, chave):
                    setattr(alvo, chave, valor)
                else:
                    # nada degrada em silêncio. Chave errada no yaml ficava
                    # ignorada sem uma linha de log. O operador salvava o
                    # ajuste e achava que o limiar tinha mudado.
                    log.warning(
                        "config.yaml traz %s.%s e essa chave não existe, valor ignorado",
                        secao, chave,
                    )

        alertas = dados.get("alertas") or {}
        if "janela_suspeitos_s" in alertas:
            self.alertas.janela_suspeitos_s = float(alertas["janela_suspeitos_s"])
        if "retencao_dias" in alertas:
            self.alertas.retencao_dias = float(alertas["retencao_dias"])
        regras = alertas.get("regras") or {}
        for tipo, campos in regras.items():
            if not isinstance(campos, dict):
                continue
            base = self.alertas.regras.get(tipo, RegraAlerta())
            self.alertas.regras[tipo] = RegraAlerta(
                telegram=bool(campos.get("telegram", base.telegram)),
                som=bool(campos.get("som", base.som)),
                cooldown_s=float(campos.get("cooldown_s", base.cooldown_s)),
            )

        obj = dados.get("objeto")
        if obj:
            self.objeto = Retangulo(**obj)
        self.objeto_rotulo = dados.get("objeto_rotulo") or None
        self.objeto_classe_id = dados.get("objeto_classe_id")

    def salvar(self) -> None:
        with self._lock:
            dados = {
                "camera": asdict(self.camera),
                "guardiao": asdict(self.guardiao),
                "deteccao": asdict(self.deteccao),
                "rastreamento": asdict(self.rastreamento),
                "alertas": asdict(self.alertas),
                "objeto": asdict(self.objeto) if self.objeto else None,
                "objeto_rotulo": self.objeto_rotulo,
                "objeto_classe_id": self.objeto_classe_id,
            }
            # A escrita é atômica. Truncar-e-escrever deixava um yaml pela
            # metade se o processo caísse no meio. Aí o sistema não subia mais.
            tmp = self.caminho.with_suffix(".yaml.tmp")
            tmp.write_text(
                yaml.safe_dump(dados, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )
            os.replace(tmp, self.caminho)
