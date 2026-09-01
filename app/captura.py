"""Captura de vídeo em thread dedicada.

Mantém sempre o frame MAIS RECENTE e descarta os antigos. Isso evita o
atraso acumulado clássico de buffer RTSP. Esse atraso faria o alerta chegar
depois do furto. Reconecta sozinha com backoff exponencial se a câmera cair.
"""
from __future__ import annotations

import logging
import sys
import threading
import time

import cv2
import numpy as np

log = logging.getLogger(__name__)

# No Windows o backend padrão é o MSMF. Ele leva de 5 a 30 s para abrir uma
# webcam USB porque negocia formatos com o driver. O DirectShow abre em
# ~1 s e entrega o mesmo vídeo. Em Linux/macOS o padrão já é rápido.
_BACKEND = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY


def _abrir(fonte: int | str) -> cv2.VideoCapture:
    """Abre a fonte pelo backend rápido. URL sempre vai pelo backend padrão."""
    if isinstance(fonte, int):
        return cv2.VideoCapture(fonte, _BACKEND)
    return cv2.VideoCapture(fonte)  # RTSP e arquivo não usam DSHOW


def _nome_camera(i: int) -> str:
    return "Webcam do notebook" if i == 0 else f"Câmera {i}"


class CapturaVideo(threading.Thread):
    """Lê continuamente de uma fonte (RTSP, webcam ou arquivo)."""

    # frame mais velho que isso já é passado. Melhor dizer "SEM SINAL" do
    # que analisar uma foto congelada como se fosse ao vivo.
    VALIDADE_FRAME_S = 2.0

    _cache_cameras: dict = {}

    def __init__(self, fonte: str, largura_max: int = 960) -> None:
        super().__init__(daemon=True, name="captura")
        self.fonte: int | str = self._normalizar(fonte)
        self.largura_max = largura_max
        self._frame: np.ndarray | None = None
        self._ts_frame = 0.0
        self._lock = threading.Lock()
        self._parar = threading.Event()
        self._trocou = threading.Event()  # pede ao laço para reabrir a fonte
        self.conectada = False
        # Quantos quadros a CÂMERA entrega. Sem isto não dá para responder
        # "por que o vídeo está em 15 fps?". Pode ser o driver e pode ser o
        # nosso código, e a diferença muda tudo o que a gente vai fazer.
        self.fps = 0.0
        self.resolucao: tuple[int, int] = (0, 0)

    # ------------------------------------------------------ troca de câmera
    @staticmethod
    def _normalizar(fonte: str) -> int | str:
        """"0" vira índice de webcam. Qualquer outra coisa é URL ou arquivo."""
        return int(fonte) if str(fonte).isdigit() else fonte

    @staticmethod
    def listar_cameras(maximo: int = 5, em_uso: int | str | None = None) -> list[dict]:
        """Índices de webcam que realmente abrem nesta máquina.

        São duas armadilhas e a gente já viu as duas na prática.

        1. Sondar a câmera EM USO faz o driver recusar, porque ela já está
           aberta pelo laço de captura. Ela sumia da lista e o usuário via
           um seletor vazio justamente enquanto assistia ao vídeo dela. Por
           isso a fonte atual entra na lista sem ser sondada.
        2. A varredura é lenta o bastante para o usuário achar que travou.
           Então o resultado fica em cache e `esquecer_cameras()` limpa.
        """
        chave = (maximo, str(em_uso))
        if CapturaVideo._cache_cameras.get("chave") == chave:
            return list(CapturaVideo._cache_cameras["valor"])

        achadas: list[dict] = []
        for i in range(maximo):
            if isinstance(em_uso, int) and i == em_uso:
                achadas.append({"indice": i, "nome": _nome_camera(i), "em_uso": True})
                continue
            cap = _abrir(i)
            try:
                if cap.isOpened():
                    achadas.append({"indice": i, "nome": _nome_camera(i)})
            finally:
                cap.release()
        CapturaVideo._cache_cameras = {"chave": chave, "valor": achadas}
        return list(achadas)

    @staticmethod
    def esquecer_cameras() -> None:
        """Invalida o cache para quando o usuário pluga uma câmera nova."""
        CapturaVideo._cache_cameras = {}

    def trocar_fonte(self, fonte: str) -> bool:
        """Troca a câmera em execução. Devolve False se a nova não abrir.

        Valida ANTES de aplicar. Trocar para uma câmera que não existe
        deixaria o sistema cego, e esse é o pior resultado possível aqui.
        URL de RTSP a gente não testa, porque levaria segundos e travaria
        o painel.
        """
        nova = self._normalizar(fonte)
        if nova == self.fonte:
            return True  # nada a fazer e assim o vídeo não pisca à toa
        if isinstance(nova, int):
            teste = _abrir(nova)
            try:
                if not teste.isOpened():
                    log.warning("Câmera %s não abriu, mantendo %s", nova, self.fonte)
                    return False
            finally:
                teste.release()
        log.info("Trocando a fonte de vídeo: %s → %s", self.fonte, nova)
        self.fonte = nova
        with self._lock:
            self._frame = None  # o quadro da câmera antiga não vale mais
            self._ts_frame = 0.0
        self._trocou.set()
        return True

    def run(self) -> None:
        # sem try/except a thread morreria calada e o sistema ficaria cego
        # exibindo o último quadro para sempre.
        while not self._parar.is_set():
            try:
                self._capturar_ate_cair()
            except Exception:
                log.exception("Falha inesperada na captura, reiniciando em 2s")
                self.conectada = False
                time.sleep(2.0)

    def _capturar_ate_cair(self) -> None:
        """Abre a fonte e lê quadros até alguma coisa interromper.

        Roda dentro do `run` na thread de captura e o laço de fora só
        reabre. Os dois `break` do laço de dentro NÃO fazem a mesma coisa.
        O primeiro é a troca de câmera pedida pelo usuário e ele sai
        calado. O segundo é o stream que caiu e ele derruba `conectada` e
        avisa.

        O backoff também tem dois pontos. Um é a fonte que nem abriu. O
        outro é a fonte que abriu e não entregou nada. Sem a pausa do
        segundo o laço de reconexão gira a 100% de CPU.
        """
        atraso = 1.0
        while not self._parar.is_set():
            cap = _abrir(self.fonte)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if not cap.isOpened():
                self.conectada = False
                log.warning("Fonte indisponível (%s). Nova tentativa em %.0fs", self.fonte, atraso)
                cap.release()
                time.sleep(atraso)
                atraso = min(atraso * 2, 30.0)
                continue

            log.info("Fonte de vídeo aberta: %s, aguardando o 1º quadro", self.fonte)
            # `conectada` só vira True quando um quadro REALMENTE chega. Uma
            # câmera pode levar dezenas de segundos entre abrir e entregar.
            # Dizer "Câmera OK" nesse intervalo é o painel mentindo.
            entregou_algum = False
            ultimo_q = time.time()
            while not self._parar.is_set():
                if self._trocou.is_set():
                    self._trocou.clear()
                    log.info("Reabrindo a captura na nova fonte")
                    break
                ok, frame = cap.read()
                if not ok or frame is None:
                    log.warning("Stream interrompido, reconectando")
                    self.conectada = False
                    break
                agora_q = time.time()
                if not entregou_algum:
                    log.info(
                        "Recebendo vídeo de: %s (%dx%d)",
                        self.fonte, frame.shape[1], frame.shape[0],
                    )
                else:
                    self.fps = 0.9 * self.fps + 0.1 / max(agora_q - ultimo_q, 1e-3)
                ultimo_q = agora_q
                self.resolucao = (frame.shape[1], frame.shape[0])
                entregou_algum = True
                self.conectada = True
                atraso = 1.0
                frame = self._redimensionar(frame)
                with self._lock:
                    self._frame = frame
                    self._ts_frame = time.time()
            cap.release()
            if not entregou_algum:
                # abriu mas não entregou nada. Sem esta pausa o laço de
                # reconexão gira a 100% de CPU.
                time.sleep(atraso)
                atraso = min(atraso * 2, 30.0)

    def _redimensionar(self, frame: np.ndarray) -> np.ndarray:
        h, w = frame.shape[:2]
        if w <= self.largura_max:
            return frame
        escala = self.largura_max / w
        return cv2.resize(frame, (self.largura_max, int(h * escala)))

    def frame_atual(self) -> np.ndarray | None:
        """Cópia do frame mais recente. None se não há vídeo ou se ele é velho."""
        return self.frame_com_ts()[0]

    def frame_com_ts(self) -> tuple[np.ndarray | None, float]:
        """O frame e o instante em que ele chegou.

        O carimbo deixa quem consome saber se o quadro é NOVO. Sem isso a
        thread de vídeo recomprimiria o mesmo quadro dezenas de vezes por
        segundo e gastaria CPU para não mudar nada na tela.
        """
        with self._lock:
            if self._frame is None:
                return None, 0.0
            if time.time() - self._ts_frame > self.VALIDADE_FRAME_S:
                return None, 0.0  # câmera caiu e o passado não vale como presente
            # Esta cópia guarda duas coisas de uma vez. A óbvia é que a
            # thread de captura sobrescreve o quadro a qualquer momento. A
            # não óbvia é que o `_loop_video` desenha as marcações IN PLACE
            # no que recebe daqui, e sem a cópia ele estaria desenhando no
            # buffer que a análise vai ler. As assinaturas de aparência
            # passariam a medir o próprio desenho. Quem quiser tirar esta
            # cópia para economizar precisa fazer o `_anotar` copiar antes.
            return self._frame.copy(), self._ts_frame

    def parar(self) -> None:
        self._parar.set()
