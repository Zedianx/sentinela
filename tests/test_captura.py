"""Testes da captura e da troca de câmera em execução.

Nenhuma câmera real é aberta aqui. O `cv2.VideoCapture` virou um duplo e a
gente testa a política de troca e a validade do frame.
"""
import sys
import time

import numpy as np
import pytest

from app import captura as mod
from app.captura import CapturaVideo


class CapturaFake:
    """Duplo de cv2.VideoCapture com abertura roteirizada."""

    abertas: list = []

    def __init__(self, fonte, backend=None):
        self.fonte = fonte
        self.backend = backend
        CapturaFake.abertas.append(fonte)
        self._aberta = fonte in (0, 1, "0")
        self.liberada = False

    def isOpened(self):
        return self._aberta

    def set(self, *a):
        pass

    def read(self):
        if not self._aberta:
            return False, None
        return True, np.zeros((48, 64, 3), dtype=np.uint8)

    def release(self):
        self.liberada = True
        self._aberta = False


@pytest.fixture(autouse=True)
def sem_camera_real(monkeypatch):
    CapturaFake.abertas = []
    CapturaVideo.esquecer_cameras()   # cache entre testes mascararia regressões
    monkeypatch.setattr(mod.cv2, "VideoCapture", CapturaFake)


def test_frame_velho_e_tratado_como_ausente():
    """Câmera caída não pode virar 'tudo certo'. Analisar um quadro congelado
    como se fosse ao vivo deixaria um furto passar."""
    c = CapturaVideo("0")
    c._frame = np.zeros((48, 64, 3), dtype=np.uint8)
    c._ts_frame = 0.0                      # muito antigo
    assert c.frame_atual() is None


def test_trocar_fonte_valida_antes_de_aplicar():
    """Trocar para uma câmera que não abre não pode deixar o sistema cego.
    A fonte antiga tem que continuar valendo."""
    c = CapturaVideo("0")
    assert c.trocar_fonte("7") is False    # 7 não abre no duplo
    assert c.fonte == 0                    # manteve a que funcionava


def test_trocar_fonte_aplica_quando_a_camera_abre():
    c = CapturaVideo("0")
    assert c.trocar_fonte("1") is True
    assert c.fonte == 1
    assert c._trocou.is_set()              # sinaliza o laço a reconectar


def test_trocar_para_a_mesma_fonte_nao_reconecta():
    c = CapturaVideo("0")
    assert c.trocar_fonte("0") is True
    assert not c._trocou.is_set()          # nada a fazer, sem piscar o vídeo


def test_fonte_rtsp_e_aceita_sem_teste_de_indice():
    """URLs RTSP levam segundos para abrir e validar aqui travaria o painel."""
    c = CapturaVideo("0")
    assert c.trocar_fonte("rtsp://cam/stream") is True
    assert c.fonte == "rtsp://cam/stream"


def test_frame_com_ts_devolve_o_carimbo_do_quadro():
    """A thread de vídeo usa o carimbo para não recomprimir o mesmo quadro
    30 vezes por segundo. Essa CPU faz falta na análise."""
    c = CapturaVideo("0")
    c._frame = np.zeros((48, 64, 3), dtype=np.uint8)
    c._ts_frame = time.time()
    frame, ts = c.frame_com_ts()
    assert frame is not None and ts == c._ts_frame


def test_frame_velho_nao_devolve_carimbo():
    c = CapturaVideo("0")
    c._frame = np.zeros((48, 64, 3), dtype=np.uint8)
    c._ts_frame = 0.0
    assert c.frame_com_ts() == (None, 0.0)


def test_conectada_so_apos_o_primeiro_quadro():
    """Abrir uma câmera e receber quadro dela são coisas diferentes. Pode
    levar dezenas de segundos entre uma e outra. Dizer 'Câmera OK' nesse
    intervalo é mentir."""
    c = CapturaVideo("0")
    assert c.conectada is False


def test_listar_cameras_encontra_as_que_abrem():
    disponiveis = CapturaVideo.listar_cameras(maximo=3)
    assert [d["indice"] for d in disponiveis] == [0, 1]
    assert all("nome" in d for d in disponiveis)


def test_camera_em_uso_entra_na_lista_sem_ser_sondada():
    """Sondar a câmera aberta pelo laço faz o driver recusar e ela sumia do
    seletor. O usuário via a lista vazia enquanto assistia ao vídeo dela."""
    disponiveis = CapturaVideo.listar_cameras(maximo=3, em_uso=1)
    assert [d["indice"] for d in disponiveis] == [0, 1]
    assert next(d for d in disponiveis if d["indice"] == 1)["em_uso"] is True
    assert 1 not in CapturaFake.abertas     # nunca foi aberta


def test_listagem_repetida_usa_cache():
    """A varredura é lenta e repetir a cada abertura do seletor trava o painel."""
    CapturaVideo.listar_cameras(maximo=3)
    primeiro = len(CapturaFake.abertas)
    CapturaVideo.listar_cameras(maximo=3)
    assert len(CapturaFake.abertas) == primeiro
    CapturaVideo.esquecer_cameras()
    CapturaVideo.listar_cameras(maximo=3)
    assert len(CapturaFake.abertas) > primeiro


def test_webcam_usa_backend_rapido_e_url_nao():
    """DirectShow abre uma webcam USB em ~1 s e o MSMF padrão leva até 30 s.
    Em URL o backend não se aplica e forçá-lo quebraria o RTSP.

    Comparar com `mod._BACKEND` seria comparar o valor consigo mesmo. O teste
    passaria com qualquer backend. Tem que ser a constante do cv2.
    """
    esperado = mod.cv2.CAP_DSHOW if sys.platform == "win32" else mod.cv2.CAP_ANY
    cap_webcam = mod._abrir(1)
    assert cap_webcam.backend == esperado
    cap_url = mod._abrir("rtsp://cam/stream")
    assert cap_url.backend is None


# ------------------------------------------- por que a câmera não abriu
def test_camera_ausente_e_camera_ocupada_dao_mensagens_diferentes(monkeypatch):
    """"Não consegui abrir essa câmera" manda o usuário adivinhar entre cabo
    solto, porta USB, driver e outro programa segurando o dispositivo. No caso
    real a webcam externa aparecia no Windows como CM_PROB_PHANTOM. Ela estava
    desconectada e o painel só dizia que não abriu."""
    from app.api import _porque_a_camera_nao_abriu

    class SistemaFalso:
        class captura:
            fonte = 0

    monkeypatch.setattr(CapturaVideo, "listar_cameras",
                        staticmethod(lambda maximo=5, em_uso=None: [{"indice": 0, "nome": "x"}]))

    ausente = _porque_a_camera_nao_abriu(SistemaFalso(), "1")
    assert "não está mais conectada" in ausente
    assert "cabo" in ausente

    monkeypatch.setattr(CapturaVideo, "listar_cameras",
                        staticmethod(lambda maximo=5, em_uso=None: [
                            {"indice": 0, "nome": "x"}, {"indice": 1, "nome": "y"}]))
    ocupada = _porque_a_camera_nao_abriu(SistemaFalso(), "1")
    assert "ocupada" in ocupada


def test_endereco_de_rede_invalido_nao_dispara_varredura(monkeypatch):
    """Varrer índices de USB não diz nada sobre um RTSP que não respondeu.
    E a varredura custa 3,6 s abrindo cada câmera da máquina."""
    from app.api import _porque_a_camera_nao_abriu

    def nao_deve_ser_chamada(*a, **k):
        raise AssertionError("varreu as câmeras para um endereço de rede")

    monkeypatch.setattr(CapturaVideo, "listar_cameras", staticmethod(nao_deve_ser_chamada))
    msg = _porque_a_camera_nao_abriu(None, "rtsp://cam/stream")
    assert "endereço de rede" in msg
