"""Testes da memória de objetos nomeados pelo usuário."""
import cv2
import numpy as np
import pytest

from app.armazenamento import Armazenamento
from app.geometria import Retangulo
from app.memoria import MemoriaObjetos
from app.rastreador import _histograma_hsv, _recorte_cinza

CAIXA = Retangulo(0.3, 0.3, 0.4, 0.4)


def frame_texturizado(cor, semente: int) -> np.ndarray:
    """Frame sintético com um objeto de cor e textura próprias."""
    rng = np.random.default_rng(semente)
    f = np.full((200, 200, 3), 30, dtype=np.uint8)
    x1, y1, x2, y2 = CAIXA.em_pixels(200, 200)
    bloco = np.full((y2 - y1, x2 - x1, 3), cor, dtype=np.uint8)
    ruido = rng.integers(-25, 25, bloco.shape, dtype=np.int16)
    f[y1:y2, x1:x2] = np.clip(bloco.astype(np.int16) + ruido, 0, 255).astype(np.uint8)
    return f


def assinatura(frame):
    return _recorte_cinza(frame, CAIXA), _histograma_hsv(frame, CAIXA)


@pytest.fixture()
def memoria(tmp_path):
    return MemoriaObjetos(Armazenamento(tmp_path / "t.db", tmp_path / "snaps"))


def test_memoria_vazia_nao_reconhece(memoria):
    ncc, hist = assinatura(frame_texturizado((200, 80, 40), 1))
    assert memoria.reconhecer(ncc, hist, agora=0.0) is None


def test_objeto_memorizado_e_reconhecido_depois(memoria):
    frame = frame_texturizado((200, 80, 40), 1)
    ncc, hist = assinatura(frame)
    memoria.memorizar("carteira do João", ncc, hist, b"jpegfake", agora=100.0)

    # mesma cena e nova marcação. O nome tem que voltar
    lembrado = memoria.reconhecer(*assinatura(frame), agora=200.0)
    assert lembrado is not None
    assert lembrado.nome == "carteira do João"
    assert lembrado.semelhanca > 0.6


def test_objeto_diferente_nao_e_confundido(memoria):
    memoria.memorizar("carteira do João", *assinatura(frame_texturizado((200, 80, 40), 1)),
                      thumb_jpg=None, agora=100.0)
    outro = frame_texturizado((40, 220, 220), 7)  # cor e textura diferentes
    assert memoria.reconhecer(*assinatura(outro), agora=200.0) is None


def test_listar_e_esquecer(memoria):
    ncc, hist = assinatura(frame_texturizado((200, 80, 40), 1))
    memoria.memorizar("chaves", ncc, hist, None, agora=10.0)
    lista = memoria.listar()
    assert len(lista) == 1 and lista[0]["nome"] == "chaves"
    assert "ncc" not in lista[0]  # blobs não vazam para a API

    assert memoria.esquecer("chaves") == 1
    assert memoria.listar() == []
    assert memoria.reconhecer(ncc, hist, agora=20.0) is None


def test_mesmo_objeto_aprende_varias_aparencias(memoria):
    """Marcar o mesmo objeto de novo ensina uma aparência nova.
    O enquadramento muda e o painel continua mostrando um objeto só."""
    frente = frame_texturizado((200, 80, 40), 1)
    lado = frame_texturizado((190, 90, 50), 4)
    memoria.memorizar("Oculos", *assinatura(frente), thumb_jpg=b"a", agora=10.0)
    memoria.memorizar("Oculos", *assinatura(lado), thumb_jpg=b"b", agora=20.0)

    lista = memoria.listar()
    assert len(lista) == 1
    assert lista[0]["nome"] == "Oculos" and lista[0]["vistas"] == 2

    # qualquer uma das aparências reconhece
    assert memoria.reconhecer(*assinatura(frente), agora=30.0).nome == "Oculos"
    assert memoria.reconhecer(*assinatura(lado), agora=31.0).nome == "Oculos"

    assert memoria.esquecer("Oculos") == 2
    assert memoria.listar() == []


def test_assinatura_de_formato_antigo_e_ignorada_sem_quebrar(memoria):
    """Um registro gravado por uma versão anterior tem outro tamanho de
    histograma. Ele não pode derrubar o reconhecimento e só deixa de casar."""
    memoria.armazenamento.salvar_objeto_conhecido(
        "formato antigo", b"\x00" * 40, b"\x00" * 40, None, agora=1.0
    )
    ncc, hist = assinatura(frame_texturizado((200, 80, 40), 1))
    assert memoria.reconhecer(ncc, hist, agora=2.0) is None  # sem exceção


def test_reconhecimento_atualiza_visto_em(memoria):
    ncc, hist = assinatura(frame_texturizado((200, 80, 40), 1))
    memoria.memorizar("mochila azul", ncc, hist, None, agora=100.0)
    memoria.reconhecer(ncc, hist, agora=500.0)
    assert memoria.listar()[0]["visto_em"] == 500.0
