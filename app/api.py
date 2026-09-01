"""API e loop de processamento.

Orquestra os módulos nesta ordem, captura → detector → identidades →
rastreador → guardião → registrador/notificador/armazenamento. Também
serve o dashboard e o stream MJPEG por FastAPI. O loop de vídeo roda em
thread própria e os endpoints só leem e escrevem o estado compartilhado.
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

# Cores BGR da paleta iOS do dashboard e do overlay do vídeo.
_COR_VERDE = (89, 199, 52)      # #34C759
_COR_AMBAR = (10, 159, 255)     # #FF9F0A
_COR_VERMELHO = (48, 59, 255)   # #FF3B30
_COR_PESSOA = (255, 132, 10)    # #0A84FF é azul. Some menos que branco em
                                # parede clara e continua legível no escuro.

_COR_ESTADO = {
    Estado.MONITORANDO: _COR_VERDE,
    Estado.ATENCAO: _COR_AMBAR,
    Estado.MOVENDO: _COR_AMBAR,
    Estado.PROCURANDO: _COR_AMBAR,
    Estado.CRITICO: _COR_VERMELHO,
    Estado.VIOLADO: _COR_VERMELHO,
}

# Os dois limiares de "a análise morreu", contados desde o último tick.
# A assimetria é de propósito. O painel está na frente da pessoa e pode
# avisar cedo. Quem vê corrige na hora. O Telegram espera mais para não
# disparar por engasgo momentâneo. Um pico de CPU ou um quadro lento não
# é a análise morta, e um alerta de saúde falso ensina a ignorar o
# próximo. Os dois valores foram calibrados no teste com câmera.
_SEM_TICK_PAINEL_S = 5.0
_SEM_TICK_TELEGRAM_S = 15.0


@dataclass(frozen=True)
class _Sobreposicao:
    """Retrato imutável do que o vídeo desenha por cima do quadro.

    Existe para separar DUAS taxas que estavam presas uma na outra.

    - a análise é limitada pelo YOLO (~28 ms) e pelo CSRT (75 a 88 ms)
      nesta CPU. Ela roda a 7–10 quadros por segundo e não vai além.
    - o vídeo do painel só precisa desenhar e comprimir (~5 ms) e por
      isso acompanha a câmera.

    Antes o painel exibia o resultado da análise e herdava os 5 fps dela.
    Agora o vídeo corre solto e as marcações são as do último tick. No
    pior caso elas atrasam ~200 ms e ninguém percebe isso assistindo.
    As FOTOS DE PROVA continuam saindo da análise e não daqui.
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
    """Diz o que fazer e não só que deu errado.

    "Não consegui abrir essa câmera" manda o usuário adivinhar entre cabo
    solto, porta USB, driver e outro programa usando o dispositivo. O
    sistema sabe distinguir os dois casos principais. Uma varredura
    fresca sem o índice quer dizer aparelho desconectado. Se ele aparece
    e mesmo assim não abre, alguém está segurando ele.
    """
    if not str(fonte).isdigit():
        return (
            "Não consegui abrir esse endereço de rede. Confira o IP, a porta "
            "e a senha. A câmera anterior continua ativa."
        )
    CapturaVideo.esquecer_cameras()   # a lista em cache pode estar velha.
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
        f"A câmera {fonte} existe mas está ocupada: outro programa pode "
        "estar usando (Teams, Meet, o app Câmera do Windows). Feche-o e "
        "tente de novo. A anterior continua ativa."
    )


def _unir_suspeitos(suspeitos: list[dict]) -> list[dict]:
    """Funde os registros que são da MESMA pessoa.

    Um dossiê chegou a acusar "3 pessoas na área" havendo uma só. A mesma
    pessoa entrava pela aproximação aberta E por duas fechadas há pouco. E
    cada trilha nova do rastreador virava mais um suspeito. Esse documento
    pode acabar num boletim de ocorrência. Inflar o número de pessoas é o
    pior erro possível.

    A chave é `pessoa_uid` porque essa identidade dura. Quem não tem uid
    cai para `pessoa_id` e ao menos une o que veio da mesma trilha. A
    lista chega ordenada por distância e o primeiro do grupo é o mais
    próximo. O resto só acrescenta tempo e acrescenta a foto que falta.
    """
    unidos: dict[tuple, dict] = {}
    for s in suspeitos:
        uid = s.get("pessoa_uid")
        chave = ("uid", uid) if uid is not None else ("trilha", s["pessoa_id"])
        atual = unidos.get(chave)
        if atual is None:
            unidos[chave] = dict(s)
            continue
        # tempo PERTO do objeto soma porque são visitas distintas. Tempo
        # EM CENA não soma. A presença já cobre o período inteiro e somar
        # de novo contaria o mesmo intervalo duas vezes.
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
        # `_lock` guarda o buffer do painel, que é `_jpeg_atual`, `_ts_video`
        # e `fps_video`. Quem escreve são as threads `video` e `processamento`
        # e quem lê é o `/stream`.
        self._lock = threading.Lock()
        # `_lock_estado` guarda o guardião, o rastreador, o registrador e o
        # `_estado_registrado`. Quem disputa é a thread `processamento` contra
        # as threads de endpoint do FastAPI. Sem isto um tick atropela a
        # marcação no meio.
        #
        # A thread `video` NÃO pega este lock, e é de propósito. Ela lê um
        # retrato `_Sobreposicao` que o tick deixou pronto, e é justamente
        # por isso que o painel corre a 30 quadros com a análise a 7.
        #
        # A ORDEM DE AQUISIÇÃO é esta, e ela não pode inverter em lugar nenhum.
        #
        #     _lock_estado  >  _lock  >  Armazenamento._lock  >  Config._lock
        #
        # O `tick` pega `_lock_estado` e o `_tick` pega `_lock` lá dentro.
        # `desmarcar_objeto` e `ajustar_config` seguram `_lock_estado` e
        # chamam o armazenamento e o config. Quem escrever endpoint novo
        # pegando `_lock` primeiro e pedindo `_lock_estado` depois trava o
        # sistema, e o travamento só aparece com duas abas do painel abertas.
        self._lock_estado = threading.RLock()
        self._simulacao_ate = 0.0
        self._simulacao_inicio = 0.0
        self._estado_registrado: str | None = None
        # as evidências do furto são o quadro com o objeto ainda no
        # lugar e o instante da saída. Quem levou aparece aqui.
        self._frame_com_objeto: bytes | None = None
        self._frame_da_perda: bytes | None = None
        self._ultimo_frame: np.ndarray | None = None
        # retrato do desenho, atualizado a cada tick e lido pela thread
        # de vídeo sem lock. É imutável e a troca é por referência.
        self._sobrepor = _Sobreposicao(None, None, None, Estado.MONITORANDO, "", 0.0)
        self.fps = 0.0          # análise (YOLO + rastreador)
        self.fps_video = 0.0    # painel (só desenho + JPEG)
        self._ts_video = 0.0    # quando a thread de vídeo entregou por último
        self.iniciado_em = time.time()
        self.ultimo_tick = 0.0   # heartbeat. Parou de andar e a análise morreu.
        self._ultimo_expurgo = 0.0
        self.tick_ms = {"detector": 0.0, "rastreador": 0.0, "anotacao": 0.0}

        # zona salva de uma sessão anterior. O rastreador arma no 1º frame.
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
        """Alimenta o painel no ritmo da CÂMERA e não da análise.

        A análise não passa de 7–10 fps nesta máquina. O YOLO custa ~28 ms
        e o CSRT custa 75 a 88 ms. Não dá para acelerar isso sem trocar o
        detector ou perder precisão. Mas desenhar e comprimir custa ~5 ms
        e o vídeo pode ser fluido mesmo com a análise lenta.

        Só recomprime quando chega quadro NOVO. Sem isso a thread queimaria
        CPU refazendo o mesmo JPEG e roubaria da análise. E é a análise que
        protege o objeto de verdade.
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
                log.exception("Erro no vídeo do painel (a análise segue)")
                time.sleep(0.5)

    def _loop(self) -> None:
        # Sem esta proteção uma única exceção mata a thread e o sistema
        # fica "vivo mas cego". O servidor responde e o painel continua
        # verde e ninguém vigia nada. Para um antifurto essa é a pior falha
        # possível. O heartbeat `saudavel` no /api/status existe por isso.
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
                log.exception("Erro no ciclo de análise, seguindo no próximo frame")
                time.sleep(0.5)

    def tick(self, frame: np.ndarray, agora: float) -> list[Evento]:
        """Um ciclo completo de análise. Recebe o tempo para ser testável."""
        with self._lock_estado:
            return self._tick(frame, agora)

    def _tick(self, frame: np.ndarray, agora: float) -> list[Evento]:
        # `frame` é o quadro LIMPO e precisa continuar limpo. É dele que
        # saem as assinaturas de aparência do objeto e das pessoas. O
        # `_anotar` desenha in-place e por isso quem recebe a cópia é ele.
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

        # o retrato é trocado por referência. A thread de vídeo sempre lê
        # um objeto coerente e dispensa o lock que o tick segura por 200 ms.
        self._sobrepor = self._sobreposicao(pessoas, uids)
        jpeg = self._codificar(self._anotar(frame.copy(), self._sobrepor))
        t3 = time.perf_counter()
        # telemetria. Quando o FPS cair isto diz se o custo vem do código
        # ou da máquina, como economia de energia ou outro processo. E a
        # gente enxerga isso sem achismo.
        self._medir_tick(t1 - t0, t2 - t1, t3 - t2)
        with self._lock:
            # Normalmente quem alimenta o painel é a thread de vídeo, no
            # ritmo da câmera. A análise só assume se aquela parar.
            # Intercalar as duas faria a imagem saltar para trás 200 ms a
            # cada tick. Sem este resgate a morte da thread de vídeo
            # congelaria a tela e ninguém perceberia. É o modo de falha
            # que este projeto combate.
            if time.time() - self._ts_video > 1.0:
                self._jpeg_atual = jpeg
        self._guardar_evidencias(jpeg, rastreio)

        for ev in eventos:
            self._tratar_evento(ev, jpeg)
        self._registrar_estado(agora)
        self._registrar_aproximacoes(pessoas, agora, jpeg, uids, frame)

        if agora - self._ultimo_expurgo > 3600.0:  # 1x por hora basta.
            self._ultimo_expurgo = agora
            self.armazenamento.expurgar(dias=self.config.alertas.retencao_dias)
        return eventos

    def _guardar_evidencias(self, jpeg: bytes, rastreio) -> None:
        """Mantém as duas fotos que contam a história de um furto.

        Segue a situação crua do rastreador e não o estado exibido. O
        estado tem histerese e chegaria tarde demais para fotografar o
        instante em que o objeto saiu de vista.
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
        """Vigia o batimento da análise de FORA dela.

        Precisa ser uma thread separada. Um heartbeat dentro do próprio
        laço não consegue relatar a morte do laço. O painel local já
        mostra "análise parada" e este aviso é para quem está longe dele.
        """
        while True:
            try:
                time.sleep(5.0)
                if not self.ultimo_tick:
                    continue  # ainda não começou a analisar.
                parou = (time.time() - self.ultimo_tick) > _SEM_TICK_TELEGRAM_S
                self.notificador.avisar_saude(saudavel=not parou)
            except Exception:
                log.exception("Falha no vigia de saúde, seguindo")

    def _enviar_dossie(self, agora: float, suspeitos: list[dict]) -> None:
        """Manda as provas para fora da máquina e não só para o disco.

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
        for s in suspeitos[:3]:  # os 3 mais próximos. O resto fica no painel.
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
        """Guarda quanto custou cada etapa do tick, já em milissegundos.

        Roda no fim de todo `_tick` e os três tempos chegam em SEGUNDOS.
        A ordem é a mesma em que as etapas rodaram. O `tick_ms` sai daqui
        para o `/api/status` e o painel mostra ele. A média móvel evita
        que um quadro ruim isolado pareça queda de desempenho. O peso de
        0,15 foi calibrado no teste e não tem medição.
        """
        a = 0.15  # média móvel estável de ler e rápida para reagir
        m = self.tick_ms
        m["detector"] = (1 - a) * m["detector"] + a * detector_s * 1000
        m["rastreador"] = (1 - a) * m["rastreador"] + a * rastreador_s * 1000
        m["anotacao"] = (1 - a) * m["anotacao"] + a * anotacao_s * 1000

    def _tratar_evento(self, evento: Evento, jpeg: bytes) -> None:
        log.info("Evento %s | %s", evento.tipo, evento.mensagem)
        com_foto = ("atencao", "critico", "violado", "movimento", "procurando")
        foto = jpeg if evento.tipo in com_foto else None
        self.armazenamento.salvar(evento, foto)
        if evento.tipo == "violado":
            self._registrar_furto(evento)
        if evento.tipo != "normalizado":
            self.notificador.notificar(evento, foto)

    def _registrar_furto(self, evento: Evento) -> None:
        """Monta o dossiê do furto e congela o rastreamento.

        Depois disso o sistema não tenta mais reencontrar nada sozinho.
        Quem decide o que vem a seguir é o usuário, olhando as evidências.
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

        # Quem apareceu na cena mas nunca sobrepôs a zona. A zona é
        # pequena e a caixa do YOLO envolve o torso. Quem estica o braço
        # para pegar o objeto pode não tocá-la nunca. Sem isto o dossiê
        # chegou a dizer "ninguém foi detectado na área" com o ladrão
        # visível nas duas fotos.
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
                # "presente" quer dizer NA CENA no instante do furto e não
                # "com uma aproximação de zona ainda aberta". Um suspeito
                # na frente da câmera foi rotulado "saiu antes" porque a
                # aproximação dele tinha fechado 1,5 s antes.
                "presente": (agora - pr.ultima_vez) <= 2.0,
                "duracao_s": 0.0,   # tempo PERTO do objeto. Este não teve.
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
            "FURTO registrado (%s): %d pessoa(s) na área. Rastreamento congelado.",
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
        # com o furto em aberto não há mais zona a vigiar. Fecha o que
        # estava aberto (virou evidência) e para de abrir novas.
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

        O quadro inteiro mostrava a sala e o recorte mostra o suspeito.
        Ele ainda pesa ~20× menos em disco. A folga existe porque a caixa
        do YOLO corta a cabeça e os pés com frequência.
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
        """Marca (ou restaura) o objeto. Devolve rótulo e caixa ajustada."""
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

        # O YOLO só conhece 80 classes. Se não reconheceu, talvez o
        # usuário já tenha ensinado esse objeto. Pergunte à memória antes
        # de desistir.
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
        self._estado_registrado = None       # força novo registro de estado.
        self._frame_com_objeto = None
        self._frame_da_perda = None
        self.armazenamento.dispensar_furtos()  # remarcar encerra o alerta.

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
        """Fotografia do estado, sob o `_lock_estado` da análise.

        Ler os campos soltos por fora do lock dava 500 esporádico. O
        objeto pode ser desmarcado entre duas leituras do mesmo atributo.

        A coerência vale para o que vem do guardião e do rastreador. Os
        campos `fps`, `ultimo_tick` e os da captura são lidos por fora do
        lock, e são leitura de float, que em CPython não rasga no meio.
        Eles podem estar um tick atrasados e ninguém se importa.
        """
        agora = time.time()
        with self._lock_estado:
            return {
                **self.guardiao.status(),
                "contraste_fundo": round(self.rastreador.contraste_fundo, 2),
                "identificavel": self.rastreador.identificavel,
                # se o ByteTrack cair o sistema segue vendo pessoas mas
                # perde a identidade delas. Degradação silenciosa é o que
                # este projeto não aceita e por isso ela aparece no painel.
                "identidade_pessoas": getattr(self.detector, "_tracker_ok", False),
                "camera_conectada": self.captura.conectada,
                # são duas taxas diferentes e o painel precisa distinguir.
                # A análise protege o objeto e o vídeo é só o que aparece.
                "fps": round(self.fps, 1),
                "fps_video": round(self.fps_video, 1),
                "fps_camera": round(self.captura.fps, 1),
                "resolucao_camera": list(self.captura.resolucao),
                "telegram": self.notificador.configurado,
                "alertas_enviados": self.notificador.enviados,
                "alertas_pendentes": self.notificador.fila_pendente,
                "tick_ms": {k: round(v, 1) for k, v in self.tick_ms.items()},
                "ativo_desde": self.iniciado_em,
                # heartbeat. False = a análise parou e o painel avisa.
                "saudavel": (
                    (agora - self.ultimo_tick) < _SEM_TICK_PAINEL_S
                    if self.ultimo_tick else False
                ),
            }

    def estatisticas(self, horas: float) -> dict:
        """Agregados da janela para o painel, com o estado de agora junto.

        O `resumo` vem do banco e a consulta roda FORA do `_lock_estado`.
        Segurar a trava ali atrasaria o tick por nada. Dentro dela a
        gente só copia o estado do guardião para uma variável. Ler
        `self.guardiao.estado` de novo lá fora podia pegar outro valor. E
        o resumo sairia brigando com ele mesmo.
        """
        agora = time.time()
        resumo = self.armazenamento.resumo(agora - horas * 3600.0, agora)
        with self._lock_estado:
            estado = self.guardiao.estado.value
            resumo["rotulo"] = self.guardiao.rotulo
            resumo["abertas"] = len(self.registrador.abertas())
        if estado in ("VIOLADO", "PROCURANDO"):
            resumo["seguro_desde"] = None  # não está seguro agora.
        resumo["estado"] = estado
        return resumo

    def desmarcar_objeto(self) -> dict:
        """Encerra o alerta e para de vigiar.

        Não basta apagar o aviso. O objeto continua ausente e o sistema
        declararia furto de novo no mesmo segundo, em loop. Dispensar
        significa "esqueça esse objeto". A vigilância recomeça quando o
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
        log.info("Objeto desmarcado: vigilância encerrada até nova marcação")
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
            frame = self._ultimo_frame  # a câmera pode piscar bem nessa hora.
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
        """Uma pessoa de mentira caminhando até o objeto, para a demo.

        Roda em todo tick e devolve lista vazia fora da janela que o
        `simular_invasao` abriu. Ela nasce à direita do objeto a uma
        margem de atenção mais 0,12. E fecha essa distância em 5 s. O x
        para em 0,95 para a caixa não sair do quadro. A caixa tem 0,10 de
        largura e nasce 0,15 acima do objeto. A altura ganha 0,3 sobre a
        do objeto e para em 0,6. Assim ela cobre o objeto de verdade e o
        guardião reage igual.
        """
        obj = self.guardiao.caixa_atual
        if agora >= self._simulacao_ate or obj is None:
            return []
        progresso = min(1.0, (agora - self._simulacao_inicio) / 5.0)  # 0→1 em 5s
        # começa afastado à direita e caminha até encostar na zona crítica.
        distancia_inicial = self.config.guardiao.margem_atencao + 0.12
        distancia = distancia_inicial * (1.0 - progresso)
        x = min(0.95, obj.x + obj.w + distancia)
        return [Retangulo(x=x, y=max(0.0, obj.y - 0.15), w=0.10, h=min(0.6, obj.h + 0.3))]

    # ---------------------------------------------------------- desenho
    def _sobreposicao(
        self, pessoas: list[PessoaRastreada], uids: dict[int, int] | None
    ) -> _Sobreposicao:
        """Congela o que o desenho precisa, no fim de um tick.

        Sem este retrato a thread de vídeo teria de ler o guardião ao
        vivo. E o `_lock_estado` fica retido durante o tick INTEIRO
        (~200 ms). O vídeo voltaria a travar no ritmo da análise e é
        justamente isso que a gente quer evitar.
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
        """Desenha o overlay DENTRO do quadro recebido e devolve ele mesmo.

        Não faz cópia nenhuma e quem chama é que precisa entregar uma. O
        `_tick` manda `frame.copy()` justamente por isso, pois o quadro
        de análise tem que ficar limpo. Se os cantos e as etiquetas
        entrarem nele o sistema mede o próprio desenho. E a falha é
        silenciosa porque nada quebra. A thread de vídeo pode passar o
        quadro direto porque o `frame_com_ts` já devolve cópia.
        """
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
            # o uid é o que quer dizer alguma coisa. O número da trilha
            # é interno e some quando a pessoa sai de cena.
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
        """Cantos em 'L' no estilo mira. É a assinatura visual das caixas."""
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
        if tracejado:  # liga os cantos com pontilhado (procurando/violado).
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
        cv2.putText(tela, "SEM SINAL - aguardando câmera", (240, 270),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (120, 130, 150), 2, cv2.LINE_AA)
        with self._lock:
            self._jpeg_atual = self._codificar(tela)

    def jpeg(self) -> bytes | None:
        with self._lock:
            return self._jpeg_atual


# ----------------------------------------------------------------- FastAPI
# Faixas rígidas. Um retângulo degenerado aqui seria PERSISTIDO no
# config.yaml e mataria a thread de análise a cada boot. Sistema cego
# permanente.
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
    """Índice de webcam ("0" ou "1"…) ou URL de câmera de rede `rtsp://…`."""

    fonte: str = Field(min_length=1, max_length=300)


def criar_app(config: Config, armazenamento: Armazenamento | None = None) -> FastAPI:
    """Monta o app. O `armazenamento` é injetável para o teste não tocar o
    banco de verdade, que é a mesma regra que o resto da suíte já segue."""
    sistema = Sistema(config, armazenamento)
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
            # por conta própria. De nada adiantaria a thread de vídeo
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
            # "Pessoa #3 · 4ª visita" em vez de "Pessoa 74". O número da
            # trilha não sobrevive a um restart e não quer dizer nada
            # para quem lê o painel.
            r["quem"] = sistema.pessoas.descrever(r.get("pessoa_uid"), agora)
        return registros

    @app.get("/api/estatisticas")
    def estatisticas(horas: float = Query(24.0, gt=0.0, le=720.0)) -> dict:
        """Os números da janela que o painel pede a cada 5 segundos.

        Irmão HTTP do `Sistema.estatisticas` e o painel sempre pede 24
        horas. O `Query` prende a janela entre zero e 720 horas. Janela
        aberta viraria varredura do banco inteiro a cada carregamento de
        aba.
        """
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
        """Valores vigentes. O painel preenche os campos a partir daqui.

        Sem isto os inputs ficavam com defaults fixos no HTML e "Aplicar
        ajustes" revertia em silêncio a configuração real do servidor.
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
        """Refaz a varredura, para quando o usuário pluga uma câmera nova."""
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
        novo. Esse objeto normalmente já saiu de cena e a vigilância
        disparava alertas por cima da própria tela de marcação.
        """
        return sistema.desmarcar_objeto()

    @app.post("/api/furto/dispensar")
    def dispensar_furto() -> dict:
        return sistema.desmarcar_objeto()

    @app.post("/api/historico/limpar")
    def limpar_historico() -> dict:
        # desmarcar ANTES de limpar. Só soltar a trava deixava o guardião
        # em VIOLADO com o histórico vazio → "restaurado" falso e um novo
        # furto inventado segundos depois, com direito a Telegram.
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
