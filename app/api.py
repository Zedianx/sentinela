"""API e loop de processamento.

Orquestra os módulos: captura → detector → identidades → rastreador →
guardião → registrador/notificador/armazenamento, e serve o dashboard +
stream MJPEG via FastAPI. O loop de vídeo roda em thread própria; os
endpoints só leem/escrevem estado compartilhado.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

import cv2
import numpy as np
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .armazenamento import Armazenamento
from .captura import CapturaVideo
from .config import RAIZ, Config, RegraAlerta
from .detector import DetectorPessoas
from .geometria import Retangulo
from .guardiao import Estado, Evento, Guardiao
from .identidades import PessoaRastreada, RastreadorPessoas
from .memoria import MemoriaObjetos
from .pessoas import MemoriaPessoas
from .rastreador import RastreadorObjeto, SituacaoRastreio
from .registrador import RegistradorTemporal

log = logging.getLogger(__name__)

# Cores BGR — paleta iOS do dashboard, espelhada no overlay do vídeo
_COR_VERDE = (89, 199, 52)      # #34C759
_COR_AMBAR = (10, 159, 255)     # #FF9F0A
_COR_VERMELHO = (48, 59, 255)   # #FF3B30
_COR_PESSOA = (255, 132, 10)    # #0A84FF — azul: some menos que branco em
                                # parede clara, e continua legível no escuro

_COR_ESTADO = {
    Estado.MONITORANDO: _COR_VERDE,
    Estado.ATENCAO: _COR_AMBAR,
    Estado.MOVENDO: _COR_AMBAR,
    Estado.PROCURANDO: _COR_AMBAR,
    Estado.CRITICO: _COR_VERMELHO,
    Estado.VIOLADO: _COR_VERMELHO,
}


@dataclass(frozen=True)
class _Sobreposicao:
    """Retrato imutável do que o vídeo desenha por cima do quadro.

    Existe para separar DUAS taxas que estavam presas uma na outra:

    - a análise, limitada pelo YOLO (~28 ms) e pelo CSRT (75 a 88 ms) nesta
      CPU, roda a 7–10 quadros por segundo e não tem como ir muito além;
    - o vídeo do painel, que só precisa desenhar e comprimir (~5 ms) e
      pode acompanhar a câmera.

    Antes, o painel exibia o resultado da análise e por isso herdava os
    5 fps dela. Agora o vídeo corre solto e as marcações são as do último
    tick — no pior caso ~200 ms atrás, imperceptível para quem assiste.
    As FOTOS DE PROVA continuam saindo da análise, não daqui.
    """

    caixa: Retangulo | None
    zona_atencao: Retangulo | None
    zona_critica: Retangulo | None
    estado: Estado
    rotulo: str
    similaridade: float
    pessoas: tuple = ()
    uids: dict = field(default_factory=dict)


def _porque_a_camera_nao_abriu(sistema, fonte: str) -> str:
    """Diz o que fazer, não só que deu errado.

    "Não consegui abrir essa câmera" manda o usuário adivinhar entre cabo
    solto, porta USB, driver e outro programa usando o dispositivo. O
    sistema sabe distinguir os dois casos principais: se uma varredura
    fresca não encontra mais o índice, o aparelho não está conectado; se
    encontra e mesmo assim não abre, alguém está segurando ele.
    """
    if not str(fonte).isdigit():
        return (
            "Não consegui abrir esse endereço de rede. Confira o IP, a porta "
            "e a senha — a câmera anterior continua ativa."
        )
    CapturaVideo.esquecer_cameras()   # a lista em cache pode estar velha
    indices = {
        c["indice"] for c in CapturaVideo.listar_cameras(em_uso=sistema.captura.fonte)
    }
    if int(fonte) not in indices:
        return (
            f"A câmera {fonte} não está mais conectada. Confira o cabo USB "
            "(tente outra porta) e use “Procurar câmeras…”. A anterior "
            "continua ativa."
        )
    return (
        f"A câmera {fonte} existe mas está ocupada — outro programa pode "
        "estar usando (Teams, Meet, o app Câmera do Windows). Feche-o e "
        "tente de novo. A anterior continua ativa."
    )


def _unir_suspeitos(suspeitos: list[dict]) -> list[dict]:
    """Funde os registros que são da MESMA pessoa.

    Um dossiê chegou a acusar "3 pessoas na área" havendo uma só: a mesma
    pessoa entrava pela aproximação aberta E por duas fechadas há pouco, e
    cada trilha nova do rastreador virava mais um suspeito. Num documento
    que pode acabar num boletim de ocorrência, inflar o número de pessoas é
    o pior erro possível.

    A chave é `pessoa_uid` (a identidade durável); quem não tem uid cai para
    `pessoa_id`, que ao menos une o que veio da mesma trilha. A lista chega
    ordenada por distância, então o primeiro de cada grupo é o mais próximo
    — o restante só acrescenta tempo e a foto, se ele não tiver uma.
    """
    unidos: dict[tuple, dict] = {}
    for s in suspeitos:
        uid = s.get("pessoa_uid")
        chave = ("uid", uid) if uid is not None else ("trilha", s["pessoa_id"])
        atual = unidos.get(chave)
        if atual is None:
            unidos[chave] = dict(s)
            continue
        # tempo PERTO do objeto soma (são visitas distintas); tempo EM CENA
        # não soma, porque a presença já cobre o período inteiro e somá-la à
        # aproximação contaria o mesmo intervalo duas vezes
        atual["duracao_s"] = round(
            (atual.get("duracao_s") or 0.0) + (s.get("duracao_s") or 0.0), 1
        )
        atual["tempo_em_cena_s"] = max(
            atual.get("tempo_em_cena_s") or 0.0, s.get("tempo_em_cena_s") or 0.0
        )
        atual["presente"] = atual["presente"] or s["presente"]
        atual["snapshot"] = atual.get("snapshot") or s.get("snapshot")
        atual["hora"] = min(atual["hora"], s["hora"])
    return list(unidos.values())


class Sistema:
    """Estado compartilhado + loop de processamento."""

    def __init__(self, config: Config, armazenamento: Armazenamento | None = None) -> None:
        self.config = config
        self.captura = CapturaVideo(config.camera.fonte, config.camera.largura_processamento)
        self.detector = DetectorPessoas(config.deteccao.confianca_minima)
        self.guardiao = Guardiao(config.guardiao)
        self.rastreador = RastreadorObjeto(self.detector, config.rastreamento)
        self.identidades = RastreadorPessoas()
        self.registrador = RegistradorTemporal()
        self.armazenamento = armazenamento or Armazenamento(
            RAIZ / "sentinela.db", RAIZ / "snapshots"
        )
        self.memoria = MemoriaObjetos(self.armazenamento)
        self.pessoas = MemoriaPessoas(self.armazenamento)

        from .notificador import NotificadorTelegram

        self.notificador = NotificadorTelegram(
            config.telegram_token,
            config.telegram_chat_id,
            config.alertas.regras,
        )

        self._jpeg_atual: bytes | None = None
        self._lock = threading.Lock()
        # o loop de vídeo e os endpoints mexem no mesmo rastreador/guardião;
        # sem isto uma marcação pode ser atropelada por um tick no meio
        self._lock_estado = threading.RLock()
        self._simulacao_ate = 0.0
        self._simulacao_inicio = 0.0
        self._estado_registrado: str | None = None
        # evidências do furto: o quadro com o objeto ainda no lugar e o
        # instante em que ele saiu de vista — quem levou aparece aqui
        self._frame_com_objeto: bytes | None = None
        self._frame_da_perda: bytes | None = None
        self._ultimo_frame: np.ndarray | None = None
        # retrato do desenho, atualizado a cada tick e lido pela thread de
        # vídeo sem lock: é um objeto imutável, trocado por referência
        self._sobrepor = _Sobreposicao(None, None, None, Estado.MONITORANDO, "", 0.0)
        self.fps = 0.0          # análise (YOLO + rastreador)
        self.fps_video = 0.0    # painel (só desenho + JPEG)
        self._ts_video = 0.0    # quando a thread de vídeo entregou por último
        self.iniciado_em = time.time()
        self.ultimo_tick = 0.0   # heartbeat: se parar de andar, a análise morreu
        self._ultimo_expurgo = 0.0
        self.tick_ms = {"detector": 0.0, "rastreador": 0.0, "anotacao": 0.0}

        # zona salva de uma sessão anterior — rastreador arma no 1º frame
        self._marcacao_pendente: Retangulo | None = config.objeto
        if config.objeto and config.objeto_rotulo:
            self.guardiao.rotulo = config.objeto_rotulo

    # ------------------------------------------------------------- loop
    def iniciar(self) -> None:
        self.captura.start()
        self.notificador.start()
        threading.Thread(target=self._loop, daemon=True, name="processamento").start()
        threading.Thread(target=self._loop_video, daemon=True, name="video").start()
        threading.Thread(target=self._vigiar_saude, daemon=True, name="vigia").start()

    def _loop_video(self) -> None:
        """Alimenta o painel no ritmo da CÂMERA, não da análise.

        A análise não passa de 7–10 fps nesta máquina (o YOLO custa ~28 ms e
        o CSRT 75 a 88 ms), e não há como acelerá-la sem trocar o
        detector ou perder precisão. Mas desenhar e comprimir custa ~5 ms,
        então o vídeo pode ser fluido mesmo com a análise lenta.

        Só recomprime quando chega quadro NOVO: sem isso a thread queimaria
        CPU refazendo o mesmo JPEG e roubaria da análise, que é quem
        realmente protege o objeto.
        """
        ultimo_ts = 0.0
        ultima_saida = time.perf_counter()
        while True:
            try:
                inicio = time.perf_counter()
                alvo = 1.0 / max(self.config.camera.fps_painel, 1)
                frame, ts = self.captura.frame_com_ts()
                if frame is not None and ts != ultimo_ts:
                    ultimo_ts = ts
                    jpeg = self._codificar(self._anotar(frame, self._sobrepor))
                    agora = time.perf_counter()
                    with self._lock:
                        self._jpeg_atual = jpeg
                        self._ts_video = time.time()
                        self.fps_video = 0.9 * self.fps_video + 0.1 * (
                            1.0 / max(agora - ultima_saida, 1e-3)
                        )
                    ultima_saida = agora
                time.sleep(max(0.002, alvo - (time.perf_counter() - inicio)))
            except Exception:
                log.exception("Erro no vídeo do painel — a análise segue")
                time.sleep(0.5)

    def _loop(self) -> None:
        # Sem esta proteção, uma única exceção mata a thread e o sistema fica
        # "vivo mas cego": o servidor responde, o painel continua verde, e
        # ninguém vigia nada. Para um antifurto, é a pior falha possível —
        # por isso o heartbeat (`saudavel` no /api/status) também existe.
        ultimo = time.time()
        while True:
            try:
                frame = self.captura.frame_atual()
                if frame is None:
                    self._gerar_placeholder()
                    self.ultimo_tick = time.time()  # vivo, ainda que sem sinal
                    time.sleep(0.2)
                    continue

                agora = time.time()
                self.tick(frame, agora)
                self.ultimo_tick = agora

                self.fps = 0.9 * self.fps + 0.1 * (1.0 / max(agora - ultimo, 1e-3))
                ultimo = agora
                time.sleep(max(0.0, self.config.deteccao.intervalo_inferencia_s - (time.time() - agora)))
            except Exception:
                log.exception("Erro no ciclo de análise — seguindo no próximo frame")
                time.sleep(0.5)

    def tick(self, frame: np.ndarray, agora: float) -> list[Evento]:
        """Um ciclo completo de análise. Recebe o tempo para ser testável."""
        with self._lock_estado:
            return self._tick(frame, agora)

    def _tick(self, frame: np.ndarray, agora: float) -> list[Evento]:
        # `frame` é o quadro LIMPO e precisa continuar limpo: é dele que saem
        # as assinaturas de aparência (do objeto e das pessoas). `_anotar`
        # desenha in-place, então quem recebe a cópia é ele, não o contrário.
        self._ultimo_frame = frame
        if self._marcacao_pendente is not None:
            self.marcar_objeto(self._marcacao_pendente, frame, persistir=False)
            self._marcacao_pendente = None

        t0 = time.perf_counter()
        detectadas = self.detector.rastrear(frame)
        caixas = [d.caixa for d in detectadas]
        ids: list[int | None] = [d.trilha_id for d in detectadas]
        simuladas = self._pessoas_simuladas(agora)
        caixas += simuladas
        ids += [None] * len(simuladas)
        pessoas = self.identidades.atribuir(caixas, agora, ids)
        uids = self.pessoas.observar(frame, pessoas, agora)
        t1 = time.perf_counter()

        rastreio = None
        if self.rastreador.ativo:
            rastreio = self.rastreador.atualizar(
                frame, agora, [p.caixa for p in pessoas]
            )
        t2 = time.perf_counter()

        eventos = self.guardiao.avaliar(frame, [p.caixa for p in pessoas], agora, rastreio)

        # o retrato é trocado por referência: a thread de vídeo sempre lê um
        # objeto coerente, sem precisar do lock que o tick segura por 200 ms
        self._sobrepor = self._sobreposicao(pessoas, uids)
        jpeg = self._codificar(self._anotar(frame.copy(), self._sobrepor))
        t3 = time.perf_counter()
        # telemetria: quando o FPS cair, isto diz se o custo é do código ou da
        # máquina (economia de energia, outro processo) — sem achismo
        self._medir_tick(t1 - t0, t2 - t1, t3 - t2)
        with self._lock:
            # Normalmente quem alimenta o painel é a thread de vídeo, no ritmo
            # da câmera. A análise só assume se aquela parar — intercalar as
            # duas faria a imagem saltar para trás 200 ms a cada tick. Sem
            # este resgate, a morte da thread de vídeo congelaria a tela sem
            # ninguém perceber, que é o modo de falha que este projeto combate.
            if time.time() - self._ts_video > 1.0:
                self._jpeg_atual = jpeg
        self._guardar_evidencias(jpeg, rastreio)

        for ev in eventos:
            self._tratar_evento(ev, jpeg)
        self._registrar_estado(agora)
        self._registrar_aproximacoes(pessoas, agora, jpeg, uids, frame)

        if agora - self._ultimo_expurgo > 3600.0:  # 1x por hora basta
            self._ultimo_expurgo = agora
            self.armazenamento.expurgar(dias=self.config.alertas.retencao_dias)
        return eventos

    def _guardar_evidencias(self, jpeg: bytes, rastreio) -> None:
        """Mantém as duas fotos que contam a história de um furto.

        Segue a situação crua do rastreador, não o estado exibido: o estado
        tem histerese e chegaria tarde demais para fotografar o instante em
        que o objeto saiu de vista.
        """
        if self.guardiao.violacao_confirmada:
            return
        perdido = (
            rastreio.situacao is SituacaoRastreio.PERDIDO if rastreio is not None
            else self.guardiao.estado in (Estado.PROCURANDO, Estado.VIOLADO)
        )
        if perdido:
            if self._frame_da_perda is None:
                self._frame_da_perda = jpeg   # instante exato em que sumiu
        else:
            self._frame_com_objeto = jpeg     # objeto ainda visível
            self._frame_da_perda = None

    def _vigiar_saude(self) -> None:
        """Vigia o batimento da análise, de FORA dela.

        Precisa ser uma thread separada: um heartbeat dentro do próprio laço
        não consegue relatar a morte do laço. O painel local já mostra
        "análise parada" — isto é para quem está longe do painel.
        """
        while True:
            try:
                time.sleep(5.0)
                if not self.ultimo_tick:
                    continue  # ainda não começou a analisar
                parou = (time.time() - self.ultimo_tick) > 15.0
                self.notificador.avisar_saude(saudavel=not parou)
            except Exception:
                log.exception("Falha no vigia de saúde — seguindo")

    def _enviar_dossie(self, agora: float, suspeitos: list[dict]) -> None:
        """Manda as provas para fora da máquina, não só para o disco.

        Se levarem o notebook junto com o objeto, o que ficou só em
        `snapshots/` foi embora com ele.
        """
        fotos = [
            (legenda, jpeg)
            for legenda, jpeg in (
                ("Objeto no lugar", self._frame_com_objeto),
                ("No momento em que sumiu", self._frame_da_perda),
            )
            if jpeg
        ]
        anexos = []
        for s in suspeitos[:3]:  # os 3 mais próximos; o resto fica no painel
            if not s.get("snapshot"):
                continue
            caminho = self.armazenamento.pasta_snapshots / s["snapshot"]
            quem = s.get("quem") or f"Pessoa {s['pessoa_id']}"
            try:
                anexos.append((f"{quem} · {s['hora']}", caminho.read_bytes()))
            except OSError:
                pass
        self.notificador.enviar_dossie(
            rotulo=self.guardiao.rotulo,
            quando=time.strftime("%d/%m/%Y às %H:%M:%S", time.localtime(agora)),
            fotos=fotos,
            suspeitos=anexos,
        )

    def _medir_tick(self, detector_s: float, rastreador_s: float, anotacao_s: float) -> None:
        a = 0.15  # média móvel: estável de ler, rápida o bastante para reagir
        m = self.tick_ms
        m["detector"] = (1 - a) * m["detector"] + a * detector_s * 1000
        m["rastreador"] = (1 - a) * m["rastreador"] + a * rastreador_s * 1000
        m["anotacao"] = (1 - a) * m["anotacao"] + a * anotacao_s * 1000

    def _tratar_evento(self, evento: Evento, jpeg: bytes) -> None:
        log.info("Evento: %s — %s", evento.tipo, evento.mensagem)
        com_foto = ("atencao", "critico", "violado", "movimento", "procurando")
        foto = jpeg if evento.tipo in com_foto else None
        self.armazenamento.salvar(evento, foto)
        if evento.tipo == "violado":
            self._registrar_furto(evento)
        if evento.tipo != "normalizado":
            self.notificador.notificar(evento, foto)

    def _registrar_furto(self, evento: Evento) -> None:
        """Monta o dossiê do furto e congela o rastreamento.

        Depois disso o sistema não tenta mais reencontrar nada sozinho: quem
        decide o que vem a seguir é o usuário, olhando as evidências.
        """
        agora = evento.timestamp
        janela = self.config.alertas.janela_suspeitos_s
        suspeitos: list[dict] = []

        for ap in self.registrador.abertas():  # ainda na cena quando sumiu
            snapshot = (
                self.armazenamento.gravar_snapshot(ap.snapshot_jpeg, "suspeito", ap.ts_entrada)
                if ap.snapshot_jpeg else None
            )
            suspeitos.append({
                "pessoa_id": ap.pessoa_id,
                "pessoa_uid": ap.pessoa_uid,
                "quem": self.pessoas.descrever(ap.pessoa_uid, agora),
                "hora": time.strftime("%H:%M:%S", time.localtime(ap.ts_entrada)),
                "presente": True,
                "duracao_s": round(agora - ap.ts_entrada, 1),
                "dist_minima": round(float(ap.dist_minima), 3),
                "snapshot": snapshot,
            })

        for ap in self.armazenamento.listar_aproximacoes(30):  # passaram há pouco
            if agora - ap["ts_entrada"] > janela:
                continue
            suspeitos.append({
                "pessoa_id": ap["pessoa_id"],
                "pessoa_uid": ap.get("pessoa_uid"),
                "quem": self.pessoas.descrever(ap.get("pessoa_uid"), agora),
                "hora": ap["hora_entrada"],
                "presente": False,
                "duracao_s": ap["duracao_s"],
                "dist_minima": ap["dist_minima"],
                "snapshot": ap["snapshot"],
            })

        # Quem apareceu na cena mas nunca sobrepôs a zona. A zona é pequena e
        # a caixa do YOLO envolve o torso: quem estica o braço para pegar o
        # objeto pode não tocá-la nunca. Sem isto o dossiê chegou a dizer
        # "ninguém foi detectado na área" com o ladrão visível nas duas fotos.
        for pr in self.registrador.presencas(agora, janela):
            snapshot = (
                self.armazenamento.gravar_snapshot(
                    pr.snapshot_jpeg, "suspeito", pr.primeira_vez
                )
                if pr.snapshot_jpeg else None
            )
            suspeitos.append({
                "pessoa_id": pr.pessoa_id,
                "pessoa_uid": pr.pessoa_uid,
                "quem": self.pessoas.descrever(pr.pessoa_uid, agora),
                "hora": time.strftime("%H:%M:%S", time.localtime(pr.primeira_vez)),
                # "presente" quer dizer NA CENA no instante do furto — não
                # "com uma aproximação de zona ainda aberta". Um suspeito que
                # estava na frente da câmera foi rotulado "saiu antes" porque
                # a aproximação dele tinha fechado 1,5 s antes.
                "presente": (agora - pr.ultima_vez) <= 2.0,
                "duracao_s": 0.0,   # tempo PERTO do objeto; este não teve
                "tempo_em_cena_s": round(pr.ultima_vez - pr.primeira_vez, 1),
                "dist_minima": round(float(pr.dist_minima), 3),
                "snapshot": snapshot,
            })

        suspeitos.sort(key=lambda s: s["dist_minima"])  # mais perto = mais suspeito
        suspeitos = _unir_suspeitos(suspeitos)
        self.armazenamento.salvar_furto(
            agora, self.guardiao.rotulo,
            self._frame_com_objeto, self._frame_da_perda, suspeitos[:6],
        )
        self._enviar_dossie(agora, suspeitos[:6])
        self.rastreador.parar()
        log.warning(
            "FURTO registrado (%s) — %d pessoa(s) na área. Rastreamento congelado.",
            self.guardiao.rotulo, len(suspeitos),
        )

    def _registrar_estado(self, agora: float) -> None:
        """Mantém o histórico de estados com duração (tabela estados_objeto)."""
        if self.guardiao.objeto is None:
            return
        atual = self.guardiao.estado.value
        if atual != self._estado_registrado:
            self.armazenamento.registrar_estado(atual, self.guardiao.rotulo, agora)
            self._estado_registrado = atual

    def _registrar_aproximacoes(
        self,
        pessoas: list[PessoaRastreada],
        agora: float,
        jpeg: bytes,
        uids: dict[int, int] | None = None,
        limpo: np.ndarray | None = None,
    ) -> None:
        # com o furto em aberto não há mais zona a vigiar: fecha o que estava
        # aberto (virou evidência) e para de abrir novas
        vigiando = not self.guardiao.violacao_confirmada
        fechadas = self.registrador.tick(
            pessoas,
            self.guardiao.zona_atencao if vigiando else None,
            self.guardiao.zona_critica if vigiando else None,
            self.guardiao.caixa_atual if vigiando else None,
            agora,
            jpeg,
            recorte=(lambda p: self._recortar_pessoa(limpo, p.caixa))
            if limpo is not None else None,
            uids=uids,
        )
        for ap in fechadas:
            self.armazenamento.salvar_aproximacao(
                ap.pessoa_id, ap.ts_entrada, ap.ts_saida or agora,
                ap.zona_maxima, ap.dist_minima, ap.snapshot_jpeg,
                pessoa_uid=ap.pessoa_uid,
            )

    def _recortar_pessoa(
        self, frame: np.ndarray | None, caixa: Retangulo
    ) -> bytes | None:
        """JPEG só da pessoa, com uma folga em volta.

        O quadro inteiro mostrava a sala; o recorte mostra o suspeito, e
        pesa ~20× menos em disco. A folga existe porque a caixa do YOLO
        corta a cabeça e os pés com frequência.
        """
        if frame is None:
            return None
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = caixa.expandir(0.12).em_pixels(w, h)
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 - x1 < 16 or y2 - y1 < 16:
            return None
        return self._codificar(frame[y1:y2, x1:x2])

    # ------------------------------------------------------------ marcação
    def marcar_objeto(
        self, ret: Retangulo, frame: np.ndarray | None = None, persistir: bool = True
    ) -> dict:
        """Marca (ou restaura) o objeto protegido; retorna rótulo e caixa ajustada."""
        with self._lock_estado:
            return self._marcar_objeto(ret, frame, persistir)

    def _marcar_objeto(
        self, ret: Retangulo, frame: np.ndarray | None, persistir: bool
    ) -> dict:
        frame = frame if frame is not None else self.captura.frame_atual()
        if frame is not None:
            self._ultimo_frame = frame
        if frame is None:
            self.guardiao.definir_objeto(ret, None)
            self._marcacao_pendente = ret
            return {"ok": True, "rotulo": self.guardiao.rotulo, "confianca": 0.0}

        agora = time.time()
        info = self.rastreador.iniciar(frame, ret)

        # O YOLO só conhece 80 classes. Se não reconheceu, talvez o usuário já
        # tenha ensinado esse objeto antes — pergunte à memória antes de desistir.
        lembrado = None
        precisa_nome = False
        if info.classe_id is None:
            lembrado = self.memoria.reconhecer(*self.rastreador.assinatura, agora)
            if lembrado is not None:
                self.rastreador.renomear(lembrado.nome)
                info = self.rastreador.info
            else:
                precisa_nome = True

        caixa = self.rastreador.caixa_atual or ret
        self.guardiao.definir_objeto(caixa, frame)
        self.guardiao.rotulo = info.rotulo
        self._estado_registrado = None       # força novo registro de estado
        self._frame_com_objeto = None
        self._frame_da_perda = None
        self.armazenamento.dispensar_furtos()  # marcar de novo encerra o alerta

        if persistir:
            self.config.objeto = caixa
            self.config.objeto_rotulo = info.rotulo
            self.config.objeto_classe_id = info.classe_id
            self.config.salvar()
        return {
            "ok": True,
            "rotulo": info.rotulo,
            "confianca": round(info.confianca, 2),
            "reconhecido_da_memoria": lembrado is not None,
            "precisa_nome": precisa_nome,
            "contraste_fundo": round(self.rastreador.contraste_fundo, 2),
            "identificavel": self.rastreador.identificavel,
            "aviso": self.rastreador.qualidade.get("motivo", ""),
            "caixa": vars(caixa),
        }

    def status(self) -> dict:
        """Fotografia coerente do estado — sob o mesmo lock do loop de vídeo.

        Ler os campos soltos por fora do lock dava 500 esporádico: o objeto
        pode ser desmarcado entre duas leituras do mesmo atributo.
        """
        agora = time.time()
        with self._lock_estado:
            return {
                **self.guardiao.status(),
                "contraste_fundo": round(self.rastreador.contraste_fundo, 2),
                "identificavel": self.rastreador.identificavel,
                # se o ByteTrack cair, o sistema segue vendo pessoas mas perde
                # a identidade delas — degradação silenciosa é justamente o
                # que este projeto não aceita, então ela aparece no painel
                "identidade_pessoas": getattr(self.detector, "_tracker_ok", False),
                "camera_conectada": self.captura.conectada,
                # duas taxas diferentes e o painel precisa distinguir: a
                # análise é o que protege o objeto, o vídeo é só o que se vê
                "fps": round(self.fps, 1),
                "fps_video": round(self.fps_video, 1),
                "fps_camera": round(self.captura.fps, 1),
                "resolucao_camera": list(self.captura.resolucao),
                "telegram": self.notificador.configurado,
                "alertas_enviados": self.notificador.enviados,
                "alertas_pendentes": self.notificador.fila_pendente,
                "tick_ms": {k: round(v, 1) for k, v in self.tick_ms.items()},
                "ativo_desde": self.iniciado_em,
                # heartbeat: False = a thread de análise parou; o painel avisa
                "saudavel": (agora - self.ultimo_tick) < 5.0 if self.ultimo_tick else False,
            }

    def estatisticas(self, horas: float) -> dict:
        agora = time.time()
        resumo = self.armazenamento.resumo(agora - horas * 3600.0, agora)
        with self._lock_estado:
            estado = self.guardiao.estado.value
            resumo["rotulo"] = self.guardiao.rotulo
            resumo["abertas"] = len(self.registrador.abertas())
        if estado in ("VIOLADO", "PROCURANDO"):
            resumo["seguro_desde"] = None  # não está seguro agora
        resumo["estado"] = estado
        return resumo

    def desmarcar_objeto(self) -> dict:
        """Encerra o alerta e para de vigiar.

        Não basta apagar o aviso: o objeto continua ausente, e o sistema
        declararia furto de novo no mesmo segundo, em loop. Dispensar
        significa "esqueça esse objeto" — a vigilância recomeça quando o
        usuário marcar outro.
        """
        with self._lock_estado:
            self.armazenamento.dispensar_furtos()
            self.rastreador.parar()
            self.guardiao.esquecer_objeto()
            self._marcacao_pendente = None
            self._frame_com_objeto = None
            self._frame_da_perda = None
            self._estado_registrado = None
            self.config.objeto = None
            self.config.objeto_rotulo = None
            self.config.objeto_classe_id = None
            self.config.salvar()
        log.info("Objeto desmarcado — vigilância encerrada até nova marcação")
        return {"ok": True}

    def nomear_objeto(self, nome: str) -> dict:
        """Ensina ao sistema o nome de um objeto que o YOLO não conhece."""
        nome = nome.strip()
        if not nome:
            return {"ok": False, "erro": "Informe um nome para o objeto."}
        with self._lock_estado:
            ncc, hist = self.rastreador.assinatura
            if ncc is None and hist is None:
                return {"ok": False, "erro": "Marque um objeto antes de nomeá-lo."}
            self.memoria.memorizar(nome, ncc, hist, self._recorte_do_objeto(), time.time())
            self.rastreador.renomear(nome)
            self.guardiao.rotulo = nome
            self.config.objeto_rotulo = nome
            self.config.salvar()
        return {"ok": True, "rotulo": nome}

    def _recorte_do_objeto(self) -> bytes | None:
        """Miniatura do objeto protegido, para ilustrar a memória."""
        frame = self.captura.frame_atual()
        if frame is None:
            frame = self._ultimo_frame  # a câmera pode piscar bem nessa hora
        caixa = self.rastreador.caixa_atual
        if frame is None or caixa is None:
            return None
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = caixa.em_pixels(w, h)
        recorte = frame[max(0, y1):y2, max(0, x1):x2]
        if recorte.size == 0:
            return None
        return self._codificar(recorte)

    # ------------------------------------------------------- simulação/demo
    def simular_invasao(self) -> None:
        """Injeta uma 'pessoa' virtual que se aproxima do objeto (plano B da demo)."""
        agora = time.time()
        self._simulacao_inicio = agora
        self._simulacao_ate = agora + 8.0

    def _pessoas_simuladas(self, agora: float) -> list[Retangulo]:
        obj = self.guardiao.caixa_atual
        if agora >= self._simulacao_ate or obj is None:
            return []
        progresso = min(1.0, (agora - self._simulacao_inicio) / 5.0)  # 0→1 em 5s
        # começa afastado à direita e caminha até encostar na zona crítica
        distancia_inicial = self.config.guardiao.margem_atencao + 0.12
        distancia = distancia_inicial * (1.0 - progresso)
        x = min(0.95, obj.x + obj.w + distancia)
        return [Retangulo(x=x, y=max(0.0, obj.y - 0.15), w=0.10, h=min(0.6, obj.h + 0.3))]

    # ---------------------------------------------------------- desenho
    def _sobreposicao(
        self, pessoas: list[PessoaRastreada], uids: dict[int, int] | None
    ) -> _Sobreposicao:
        """Congela o que o desenho precisa, no fim de um tick.

        Sem este retrato, a thread de vídeo teria de ler o guardião ao vivo
        — e o `_lock_estado` fica retido durante o tick INTEIRO (~200 ms),
        então o vídeo voltaria a travar no ritmo da análise, que é
        exatamente o que estamos tentando evitar.
        """
        g = self.guardiao
        return _Sobreposicao(
            caixa=g.caixa_atual,
            zona_atencao=g.zona_atencao,
            zona_critica=g.zona_critica,
            estado=g.estado,
            rotulo=g.rotulo,
            similaridade=g._similaridade_atual,
            pessoas=tuple(pessoas),
            uids=dict(uids or {}),
        )

    def _anotar(self, frame: np.ndarray, sob: _Sobreposicao) -> np.ndarray:
        h, w = frame.shape[:2]

        if sob.caixa:
            cor = _COR_ESTADO.get(sob.estado, _COR_VERDE)
            self._retangulo(frame, sob.zona_atencao, _COR_AMBAR, 1, tracejado=True)
            self._retangulo(frame, sob.zona_critica, _COR_AMBAR, 1)
            perdido = sob.estado in (Estado.PROCURANDO, Estado.VIOLADO)
            self._cantos(frame, sob.caixa, cor, 2, tracejado=perdido)

            pct = round(sob.similaridade * 100)
            texto = sob.rotulo if sob.rotulo else "objeto"
            if perdido:
                texto += " · perdido"
            elif pct > 0:
                texto += f" · {pct}%"
            self._etiqueta(frame, sob.caixa, texto.upper(), cor)

        for p in sob.pessoas:
            na_critica = (
                sob.zona_critica is not None and p.caixa.sobrepoe(sob.zona_critica)
            )
            cor_p = _COR_VERMELHO if na_critica else _COR_PESSOA
            self._cantos(frame, p.caixa, cor_p, 2)
            x1, y1, *_ = p.caixa.em_pixels(w, h)
            # o uid é o que quer dizer alguma coisa; o número da trilha é
            # interno e some quando a pessoa sai de cena
            uid = sob.uids.get(p.id)
            etiqueta = f"#{uid}" if uid is not None else f"P{p.id}"
            cv2.putText(frame, etiqueta, (x1 + 4, max(14, y1 + 16)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, cor_p, 1, cv2.LINE_AA)

        return frame

    @staticmethod
    def _cantos(
        frame: np.ndarray,
        ret: Retangulo,
        cor: tuple,
        espessura: int = 2,
        tracejado: bool = False,
    ) -> None:
        """Cantos em 'L' — a assinatura visual das caixas (estilo mira/viewfinder)."""
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = ret.em_pixels(w, h)
        lx = max(8, int((x2 - x1) * 0.22))
        ly = max(8, int((y2 - y1) * 0.22))
        tipo = cv2.LINE_AA
        segs = [
            ((x1, y1), (x1 + lx, y1)), ((x1, y1), (x1, y1 + ly)),
            ((x2, y1), (x2 - lx, y1)), ((x2, y1), (x2, y1 + ly)),
            ((x1, y2), (x1 + lx, y2)), ((x1, y2), (x1, y2 - ly)),
            ((x2, y2), (x2 - lx, y2)), ((x2, y2), (x2, y2 - ly)),
        ]
        for a, b in segs:
            cv2.line(frame, a, b, cor, espessura, tipo)
        if tracejado:  # liga os cantos com pontilhado sutil (procurando/violado)
            for x in range(x1 + lx, x2 - lx, 14):
                cv2.line(frame, (x, y1), (min(x + 6, x2 - lx), y1), cor, 1, tipo)
                cv2.line(frame, (x, y2), (min(x + 6, x2 - lx), y2), cor, 1, tipo)

    @staticmethod
    def _etiqueta(frame: np.ndarray, ret: Retangulo, texto: str, cor: tuple) -> None:
        h, w = frame.shape[:2]
        x1, y1, *_ = ret.em_pixels(w, h)
        (tw, th), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        y = max(th + 10, y1 - 8)
        cv2.rectangle(frame, (x1, y - th - 6), (x1 + tw + 10, y + 4), (30, 30, 30), -1)
        cv2.putText(frame, texto, (x1 + 5, y - 1),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, cor, 1, cv2.LINE_AA)

    @staticmethod
    def _retangulo(
        frame: np.ndarray, ret: Retangulo, cor: tuple, espessura: int, tracejado: bool = False
    ) -> None:
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = ret.em_pixels(w, h)
        if not tracejado:
            cv2.rectangle(frame, (x1, y1), (x2, y2), cor, espessura)
            return
        passo = 12
        for x in range(x1, x2, passo * 2):
            cv2.line(frame, (x, y1), (min(x + passo, x2), y1), cor, espessura)
            cv2.line(frame, (x, y2), (min(x + passo, x2), y2), cor, espessura)
        for y in range(y1, y2, passo * 2):
            cv2.line(frame, (x1, y), (x1, min(y + passo, y2)), cor, espessura)
            cv2.line(frame, (x2, y), (x2, min(y + passo, y2)), cor, espessura)

    def _codificar(self, frame: np.ndarray) -> bytes:
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return buf.tobytes() if ok else b""

    def _gerar_placeholder(self) -> None:
        tela = np.full((540, 960, 3), 24, dtype=np.uint8)
        cv2.putText(tela, "SEM SINAL — aguardando camera", (240, 270),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (120, 130, 150), 2, cv2.LINE_AA)
        with self._lock:
            self._jpeg_atual = self._codificar(tela)

    def jpeg(self) -> bytes | None:
        with self._lock:
            return self._jpeg_atual


# ----------------------------------------------------------------- FastAPI
# Faixas rígidas: um retângulo degenerado aqui seria PERSISTIDO no config.yaml
# e mataria a thread de análise a cada boot — sistema cego permanente.
class CorpoZona(BaseModel):
    x: float = Field(ge=0.0, le=0.99)
    y: float = Field(ge=0.0, le=0.99)
    w: float = Field(ge=0.01, le=1.0)
    h: float = Field(ge=0.01, le=1.0)
    margem_critica: float | None = Field(None, ge=0.0, le=0.5)
    margem_atencao: float | None = Field(None, ge=0.0, le=0.5)


class CorpoConfig(BaseModel):
    tempo_atencao_s: float | None = Field(None, ge=0.0, le=300.0)
    tempo_critico_s: float | None = Field(None, ge=0.5, le=300.0)
    carencia_perda_s: float | None = Field(None, ge=0.5, le=300.0)
    carencia_removido_s: float | None = Field(None, ge=0.3, le=300.0)
    carencia_coberto_s: float | None = Field(None, ge=0.5, le=600.0)
    confianca_minima: float | None = Field(None, ge=0.05, le=0.95)


class CorpoRegra(BaseModel):
    telegram: bool
    som: bool
    cooldown_s: float = Field(ge=0.0, le=3600.0)


class CorpoRegras(BaseModel):
    regras: dict[str, CorpoRegra]


class CorpoNome(BaseModel):
    nome: str = Field(min_length=1, max_length=60)


class CorpoCamera(BaseModel):
    """Índice de webcam ("0", "1"…) ou URL de câmera de rede (rtsp://…)."""

    fonte: str = Field(min_length=1, max_length=300)


def criar_app(config: Config) -> FastAPI:
    sistema = Sistema(config)
    app = FastAPI(title="SENTINELA", docs_url=None, redoc_url=None)
    web = RAIZ / "web"

    @app.on_event("startup")
    def _startup() -> None:
        sistema.iniciar()

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(web / "index.html")

    @app.get("/stream")
    def stream() -> StreamingResponse:
        def gerar():
            # Espera o quadro MUDAR em vez de dormir um intervalo fixo. O
            # sleep de 0,08 s que estava aqui limitava o painel a 12,5 fps
            # por conta própria — de nada adiantaria a thread de vídeo
            # produzir 30. E reenviar o mesmo JPEG só gasta rede.
            ultimo = None
            while True:
                jpeg = sistema.jpeg()
                if jpeg is not None and jpeg is not ultimo:
                    ultimo = jpeg
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n")
                    continue
                time.sleep(0.005)

        return StreamingResponse(gerar(), media_type="multipart/x-mixed-replace; boundary=frame")

    @app.get("/api/status")
    def status() -> dict:
        return sistema.status()

    @app.get("/api/eventos")
    def eventos(limite: int = Query(50, ge=1, le=500)) -> list[dict]:
        return sistema.armazenamento.listar(limite)

    @app.get("/api/aproximacoes")
    def aproximacoes(limite: int = Query(50, ge=1, le=500)) -> list[dict]:
        agora = time.time()
        registros = sistema.armazenamento.listar_aproximacoes(limite)
        for r in registros:
            # "Pessoa #3 · 4ª visita" em vez de "Pessoa 74": o número da
            # trilha não sobrevive a um restart e não quer dizer nada para
            # quem lê o painel
            r["quem"] = sistema.pessoas.descrever(r.get("pessoa_uid"), agora)
        return registros

    @app.get("/api/estatisticas")
    def estatisticas(horas: float = Query(24.0, gt=0.0, le=720.0)) -> dict:
        return sistema.estatisticas(horas)

    @app.get("/api/zonas")
    def obter_zonas() -> dict:
        g = sistema.guardiao
        return {
            "objeto": vars(g.objeto) if g.objeto else None,
            "margem_critica": g.config.margem_critica,
            "margem_atencao": g.config.margem_atencao,
        }

    @app.post("/api/zonas")
    def definir_zonas(corpo: CorpoZona) -> dict:
        if corpo.margem_critica is not None:
            sistema.guardiao.config.margem_critica = corpo.margem_critica
        if corpo.margem_atencao is not None:
            sistema.guardiao.config.margem_atencao = corpo.margem_atencao
        return sistema.marcar_objeto(Retangulo(corpo.x, corpo.y, corpo.w, corpo.h))

    @app.get("/api/config")
    def obter_config() -> dict:
        """Valores vigentes — o painel preenche os campos a partir daqui.

        Sem isto os inputs ficavam com defaults fixos no HTML, e "Aplicar
        ajustes" revertia silenciosamente a configuração real do servidor.
        """
        g = sistema.guardiao.config
        return {
            "tempo_atencao_s": g.tempo_atencao_s,
            "tempo_critico_s": g.tempo_critico_s,
            "carencia_perda_s": g.carencia_perda_s,
            "carencia_removido_s": g.carencia_removido_s,
            "carencia_coberto_s": g.carencia_coberto_s,
            "confianca_minima": config.deteccao.confianca_minima,
        }

    @app.post("/api/config")
    def ajustar_config(corpo: CorpoConfig) -> dict:
        with sistema._lock_estado:
            g = sistema.guardiao.config
            if corpo.tempo_atencao_s is not None:
                g.tempo_atencao_s = corpo.tempo_atencao_s
            if corpo.tempo_critico_s is not None:
                g.tempo_critico_s = corpo.tempo_critico_s
            if corpo.carencia_perda_s is not None:
                g.carencia_perda_s = corpo.carencia_perda_s
            if corpo.carencia_removido_s is not None:
                g.carencia_removido_s = corpo.carencia_removido_s
            if corpo.carencia_coberto_s is not None:
                g.carencia_coberto_s = corpo.carencia_coberto_s
            if corpo.confianca_minima is not None:
                sistema.detector.confianca_minima = corpo.confianca_minima
                config.deteccao.confianca_minima = corpo.confianca_minima
            config.salvar()
        return {"ok": True}

    @app.get("/api/alertas")
    def obter_alertas() -> dict:
        return {
            tipo: {"telegram": r.telegram, "som": r.som, "cooldown_s": r.cooldown_s}
            for tipo, r in config.alertas.regras.items()
        }

    @app.post("/api/alertas")
    def gravar_alertas(corpo: CorpoRegras) -> dict:
        for tipo, r in corpo.regras.items():
            config.alertas.regras[tipo] = RegraAlerta(
                telegram=r.telegram, som=r.som, cooldown_s=r.cooldown_s
            )
        config.salvar()
        return {"ok": True}

    @app.get("/api/furto")
    def furto() -> dict:
        """O alerta de furto em aberto, com as evidências. Vazio se não há."""
        dossie = sistema.armazenamento.furto_em_aberto()
        return {"ativo": dossie is not None, "furto": dossie}

    @app.get("/api/cameras")
    def listar_cameras() -> dict:
        """Câmeras disponíveis nesta máquina + a que está em uso."""
        return {
            "atual": str(sistema.captura.fonte),
            "disponiveis": CapturaVideo.listar_cameras(em_uso=sistema.captura.fonte),
        }

    @app.post("/api/cameras/redescobrir")
    def redescobrir_cameras() -> dict:
        """Refaz a varredura — para quando o usuário pluga uma câmera nova."""
        CapturaVideo.esquecer_cameras()
        return {
            "atual": str(sistema.captura.fonte),
            "disponiveis": CapturaVideo.listar_cameras(em_uso=sistema.captura.fonte),
        }

    @app.post("/api/camera")
    def trocar_camera(corpo: CorpoCamera) -> dict:
        ok = sistema.captura.trocar_fonte(corpo.fonte)
        if ok:
            config.camera.fonte = str(corpo.fonte)
            config.salvar()
            return {"ok": True, "fonte": str(sistema.captura.fonte)}
        return {
            "ok": False,
            "erro": _porque_a_camera_nao_abriu(sistema, corpo.fonte),
            "fonte": str(sistema.captura.fonte),
        }

    @app.post("/api/marcacao/iniciar")
    def iniciar_marcacao() -> dict:
        """Limpa a marcação atual para o usuário escolher outro objeto.

        Sem isso o objeto antigo seguiria vigiado enquanto ele desenha o
        novo — e como esse objeto normalmente já saiu de cena, a vigilância
        disparava alertas por cima da própria tela de marcação.
        """
        return sistema.desmarcar_objeto()

    @app.post("/api/furto/dispensar")
    def dispensar_furto() -> dict:
        return sistema.desmarcar_objeto()

    @app.post("/api/historico/limpar")
    def limpar_historico() -> dict:
        # desmarcar ANTES de limpar: só soltar a trava deixava o guardião em
        # VIOLADO com o histórico vazio → "restaurado" falso e um novo furto
        # inventado segundos depois, com direito a Telegram
        sistema.desmarcar_objeto()
        apagados = sistema.armazenamento.limpar_historico()
        with sistema._lock_estado:
            sistema._estado_registrado = None
        log.info("Histórico limpo pelo usuário: %s", apagados)
        return {"ok": True, "apagados": apagados}

    @app.get("/api/objetos")
    def objetos_conhecidos() -> list[dict]:
        return sistema.memoria.listar()

    @app.post("/api/objetos/nome")
    def nomear_objeto(corpo: CorpoNome) -> dict:
        return sistema.nomear_objeto(corpo.nome)

    @app.delete("/api/objetos/{nome}")
    def esquecer_objeto(nome: str) -> dict:
        return {"ok": True, "removidos": sistema.memoria.esquecer(nome)}

    @app.post("/api/simular")
    def simular() -> dict:
        sistema.simular_invasao()
        return {"ok": True}

    @app.post("/api/silenciar")
    def silenciar(minutos: float = Query(5.0, gt=0.0, le=120.0)) -> dict:
        sistema.notificador.silenciar(minutos)
        return {"ok": True}

    @app.post("/api/testar-telegram")
    def testar_telegram() -> dict:
        return {"ok": sistema.notificador.testar()}

    app.mount("/snapshots", StaticFiles(directory=RAIZ / "snapshots"), name="snapshots")
    app.mount("/static", StaticFiles(directory=web), name="static")
    return app
