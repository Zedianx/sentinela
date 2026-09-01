"""Notificador Telegram.

Roda em thread própria com fila e o envio HTTP nunca trava o loop de vídeo.
Aplica cooldown por tipo de evento para não inundar o chat. Respeita também
o modo "silenciar por N minutos" acionado pelo dashboard.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass

import requests

from .config import RegraAlerta
from .guardiao import Evento

log = logging.getLogger(__name__)

@dataclass(frozen=True)
class _MensagemPronta:
    """Texto já formatado para o que não passa pela política de eventos.

    Vale para o dossiê de furto e para os avisos de saúde.
    """

    texto: str


_EMOJI = {
    "atencao": "⚠️",
    "critico": "🚨",
    "violado": "❌",
    "restaurado": "✅",
    "movimento": "📦",
    "procurando": "🔍",
}


class NotificadorTelegram(threading.Thread):
    def __init__(
        self,
        token: str,
        chat_id: str,
        regras: dict[str, RegraAlerta] | None = None,
    ) -> None:
        super().__init__(daemon=True, name="notificador")
        self.token = token
        self.chat_id = chat_id
        # dict COMPARTILHADO com a Config para a mudança no painel valer na hora
        self.regras = regras if regras is not None else {}
        self._ultimo_envio: dict[str, float] = {}
        # A fila tem limite. Se o Telegram ficar fora por horas, ela não pode
        # crescer sem teto e comer a memória do processo.
        self._fila: queue.Queue[tuple[Evento, bytes | None]] = queue.Queue(maxsize=200)
        self._silenciado_ate = 0.0
        # nasce presumido saudável porque só a QUEDA é notícia. Um "voltou
        # ao normal" no arranque seria ruído.
        self._ultima_saude = True
        self.enviados = 0
        if not (token and chat_id):
            log.warning(
                "Telegram não configurado (defina TELEGRAM_BOT_TOKEN e "
                "TELEGRAM_CHAT_ID no arquivo .env). Alertas só no dashboard."
            )

    # ------------------------------------------------------------- público
    @property
    def configurado(self) -> bool:
        return bool(self.token and self.chat_id)

    def silenciar(self, minutos: float = 5.0) -> None:
        self._silenciado_ate = time.time() + minutos * 60
        log.info("Alertas silenciados por %.0f min", minutos)

    def notificar(self, evento: Evento, foto_jpg: bytes | None = None) -> bool:
        """Enfileira o envio. Retorna False se filtrado por regra/cooldown/silêncio."""
        agora = time.time()
        if agora < self._silenciado_ate:
            return False
        regra = self.regras.get(evento.tipo)
        if regra is not None and not regra.telegram:
            return False
        cooldown = regra.cooldown_s if regra is not None else 0.0
        if agora - self._ultimo_envio.get(evento.tipo, 0.0) < cooldown:
            return False
        self._ultimo_envio[evento.tipo] = agora
        try:
            self._fila.put_nowait((evento, foto_jpg))
        except queue.Full:
            try:  # descarta o mais antigo porque o alerta novo é o que importa
                self._fila.get_nowait()
            except queue.Empty:
                pass
            self._fila.put_nowait((evento, foto_jpg))
        return True

    def enviar_dossie(
        self,
        rotulo: str,
        quando: str,
        fotos: list[tuple[str, bytes]],
        suspeitos: list[tuple[str, bytes]],
    ) -> None:
        """Manda o dossiê inteiro do furto para fora da máquina.

        Antes só a foto do instante do alerta saía. As provas ficavam no
        disco e eram inúteis justamente no cenário em que levam o notebook
        junto. Elas são o objeto no lugar, o instante do sumiço e os
        suspeitos. Ignora cooldown e silêncio de propósito, porque é o
        evento que o sistema existe para relatar.
        """
        for legenda, jpeg in [*fotos, *suspeitos]:
            if jpeg:
                self._enfileirar_bruto(f"🚨 {rotulo} · {quando}\n{legenda}", jpeg)

    def avisar_saude(self, saudavel: bool, agora: float | None = None) -> bool:
        """Anuncia no celular quando a vigilância morre (e quando volta).

        O painel local já mostra "análise parada". Só que quem está fora de
        casa não vê o painel e um antifurto que morre calado é pior que
        nenhum. Cada mudança é anunciada uma única vez.
        """
        agora = time.time() if agora is None else agora
        if saudavel == self._ultima_saude:
            return False
        self._ultima_saude = saudavel
        if saudavel:
            self._enfileirar_bruto("✅ SENTINELA · a vigilância voltou ao normal.", None)
        else:
            self._enfileirar_bruto(
                "🆘 SENTINELA · A ANÁLISE PAROU. O sistema não está mais "
                "vigiando. Verifique o computador.", None,
            )
        return True

    def testar(self) -> bool:
        """Envia uma mensagem de teste imediata (usada pelo dashboard)."""
        return self._enviar_texto("🔧 SENTINELA · teste de conexão, tudo certo.")

    # ------------------------------------------------------------- interno
    def _enfileirar_bruto(self, texto: str, foto: bytes | None) -> None:
        """Enfileira uma mensagem já formatada e sem passar por regra ou cooldown."""
        item = (_MensagemPronta(texto), foto)
        try:
            self._fila.put_nowait(item)
        except queue.Full:
            try:
                self._fila.get_nowait()
            except queue.Empty:
                pass
            self._fila.put_nowait(item)

    def _despachar(self, evento, foto: bytes | None) -> None:
        """Formata e envia um item da fila (extraído para ser testável)."""
        if isinstance(evento, _MensagemPronta):
            texto = evento.texto
        else:
            texto = f"{_EMOJI.get(evento.tipo, 'ℹ️')} SENTINELA · {evento.mensagem}"
        ok = self._enviar_foto(texto, foto) if foto else self._enviar_texto(texto)
        if ok:
            self.enviados += 1

    # ------------------------------------------------------------- thread
    def run(self) -> None:
        # qualquer exceção aqui mataria a thread em silêncio, e o usuário
        # seguiria acreditando que recebe alertas no celular
        while True:
            try:
                evento, foto = self._fila.get()
                self._despachar(evento, foto)
            except Exception:
                log.exception("Falha inesperada no envio de alerta, seguindo")

    @property
    def fila_pendente(self) -> int:
        return self._fila.qsize()

    # ------------------------------------------------------------- interno
    def _url(self, metodo: str) -> str:
        return f"https://api.telegram.org/bot{self.token}/{metodo}"

    def _enviar_texto(self, texto: str) -> bool:
        if not self.configurado:
            return False
        try:
            r = requests.post(
                self._url("sendMessage"),
                data={"chat_id": self.chat_id, "text": texto},
                timeout=10,
            )
            return r.ok
        except requests.RequestException as exc:
            log.error("Falha ao enviar mensagem Telegram: %s", exc)
            return False

    def _enviar_foto(self, legenda: str, foto_jpg: bytes) -> bool:
        if not self.configurado:
            return False
        try:
            r = requests.post(
                self._url("sendPhoto"),
                data={"chat_id": self.chat_id, "caption": legenda},
                files={"photo": ("alerta.jpg", foto_jpg, "image/jpeg")},
                timeout=20,
            )
            return r.ok
        except requests.RequestException as exc:
            log.error("Falha ao enviar foto Telegram: %s", exc)
            return False
