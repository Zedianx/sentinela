"""Testes do detector — em especial o vocabulário amplo (YOLOE).

Nenhum modelo real é carregado aqui: o que se testa é a tradução de
resultado do ultralytics para `Deteccao`, o fallback quando o vocabulário
amplo não está disponível, e a escolha do rótulo.
"""
import os

import numpy as np
import pytest

from app.detector import DetectorPessoas, _rotulo_da_deteccao
from app.rotulos import ROTULO_GENERICO


class CaixasFake:
    def __init__(self, itens, ids=None):
        self._itens = itens
        self._ids = ids

    def __len__(self):
        return len(self._itens)

    def _col(self, i):
        return np.array([it[i] for it in self._itens], dtype=np.float32)

    @property
    def id(self):
        """None quando o tracker não confirmou trilha alguma — é assim que o
        ultralytics devolve, e tratar isso é o erro clássico da integração."""
        return _Tensor(np.array(self._ids, dtype=np.float32)) if self._ids else None

    @property
    def xyxy(self):
        return _Tensor(np.array([it[0] for it in self._itens], dtype=np.float32))

    @property
    def cls(self):
        return _Tensor(self._col(1))

    @property
    def conf(self):
        return _Tensor(self._col(2))


class _Tensor:
    def __init__(self, dados):
        self._dados = dados

    def cpu(self):
        return self

    def numpy(self):
        return self._dados


class ResultadoFake:
    def __init__(self, itens, names, ids=None):
        self.boxes = CaixasFake(itens, ids)
        self.names = names


class ModeloFake:
    """Modelo roteirizado com vocabulário próprio (como o YOLOE)."""

    def __init__(self, itens, names, ids=None, erro_no_track=None):
        self.itens = itens
        self.names = names
        self.ids = ids
        self.erro_no_track = erro_no_track
        self.chamadas = []
        self.chamadas_track = []

    def predict(self, frame, **kw):
        self.chamadas.append(kw)
        return [ResultadoFake(self.itens, self.names)]

    def track(self, frame, **kw):
        if self.erro_no_track:
            raise self.erro_no_track
        self.chamadas_track.append(kw)
        return [ResultadoFake(self.itens, self.names, self.ids)]


VOCAB_AMPLO = {3994: "sunglasses", 809: "smartphone", 1225: "cup"}
FRAME = np.zeros((200, 200, 3), dtype=np.uint8)


def test_rotulo_vem_do_vocabulario_do_modelo():
    """Com vocabulário amplo, o nome sai do próprio modelo — não da tabela
    COCO de 80 classes, que não conhece óculos nem a maioria das coisas
    que alguém quer proteger."""
    d = DetectorPessoas()
    d._modelo_objetos = ModeloFake([((10, 10, 60, 60), 3994, 0.8)], VOCAB_AMPLO)
    (det,) = d.detectar_objetos(FRAME)
    assert det.rotulo == "óculos de sol"      # traduzido
    assert det.classe_id == 3994
    assert 0.0 <= det.caixa.x <= 1.0


def test_termo_sem_traducao_usa_o_nome_original():
    """Melhor 'birdhouse' do que 'objeto genérico': o nome em inglês ainda
    identifica o objeto; o genérico não identifica nada. São 4585 termos —
    traduzir todos seria inútil, e a cauda longa vale mais crua."""
    d = DetectorPessoas()
    d._modelo_objetos = ModeloFake([((10, 10, 60, 60), 400, 0.7)], {400: "birdhouse"})
    (det,) = d.detectar_objetos(FRAME)
    assert det.rotulo == "birdhouse"


def test_sem_vocabulario_cai_na_tabela_coco():
    """Fallback: sem `names` no resultado, usa a tradução COCO de sempre."""
    d = DetectorPessoas()
    d._modelo_objetos = ModeloFake([((10, 10, 60, 60), 67, 0.9)], None)
    (det,) = d.detectar_objetos(FRAME)
    assert det.rotulo == "celular"            # classe 67 do COCO


def test_classe_desconhecida_vira_generico():
    d = DetectorPessoas()
    d._modelo_objetos = ModeloFake([((10, 10, 60, 60), 99999, 0.9)], {})
    (det,) = d.detectar_objetos(FRAME)
    assert det.rotulo == ROTULO_GENERICO


def test_filtro_de_classe_e_repassado_ao_modelo():
    d = DetectorPessoas()
    fake = ModeloFake([], VOCAB_AMPLO)
    d._modelo_objetos = fake
    d.detectar_objetos(FRAME, classes=[3994], confianca=0.3)
    assert fake.chamadas[0]["classes"] == [3994]
    assert fake.chamadas[0]["conf"] == 0.3


def test_falha_ao_carregar_vocabulario_amplo_nao_derruba_o_sistema(monkeypatch):
    """Sem internet ou sem os pesos, o detector precisa seguir funcionando
    com o modelo COCO — cegar o sistema seria pior que um rótulo pobre."""
    d = DetectorPessoas(usar_vocabulario_amplo=True)

    def explode(*a, **k):
        raise RuntimeError("sem rede")

    monkeypatch.setattr(d, "_carregar_amplo", explode)
    coco = ModeloFake([((10, 10, 60, 60), 67, 0.9)], None)
    monkeypatch.setattr(d, "_carregar_coco", lambda: coco)
    (det,) = d.detectar_objetos(FRAME)
    assert det.rotulo == "celular"
    assert d.usar_vocabulario_amplo is False   # desiste e não tenta de novo


def test_objetos_e_pessoas_nunca_compartilham_a_instancia(monkeypatch):
    """`predict` reconfigura `model.predictor` — que é onde o `track` guarda
    o estado do ByteTrack. Compartilhar a instância zeraria as trilhas de
    pessoas a cada validação periódica do objeto, e a identidade de quem
    chegou perto se perderia justamente durante a vigilância."""
    d = DetectorPessoas(usar_vocabulario_amplo=False)
    d._modelo = ModeloFake([], None)
    monkeypatch.setattr(d, "_carregar_coco", lambda: ModeloFake([], None))
    assert d._modelo_para_objetos() is not d._carregar()


# ----------------------------------------------- rastreio de pessoas
PESSOA = ((10, 10, 60, 180), 0, 0.8)


def test_rastrear_devolve_o_id_da_trilha():
    d = DetectorPessoas()
    d._modelo = ModeloFake([PESSOA], None, ids=[42])
    (p,) = d.rastrear(FRAME)
    assert p.trilha_id == 42
    assert d._modelo.chamadas_track[0]["persist"] is True


def test_rastrear_sem_id_nao_perde_a_pessoa():
    """`r.boxes.id` vem None enquanto o ByteTrack não confirma a trilha. Se
    isso apagasse a detecção, o sistema ficaria cego nos primeiros quadros
    de quem entra em cena — justo quem mais interessa."""
    d = DetectorPessoas()
    d._modelo = ModeloFake([PESSOA], None, ids=None)
    (p,) = d.rastrear(FRAME)
    assert p.trilha_id is None
    assert p.caixa.h > 0


def test_quadro_sem_ninguem_nao_quebra():
    d = DetectorPessoas()
    d._modelo = ModeloFake([], None, ids=None)
    assert d.rastrear(FRAME) == []


def test_falha_do_tracker_cai_para_deteccao_simples():
    """Sem `lapx` o ultralytics estoura na 1ª chamada de track. Perder a
    identidade é ruim; parar de ver pessoas seria muito pior."""
    d = DetectorPessoas()
    d._modelo = ModeloFake([PESSOA], None, erro_no_track=RuntimeError("sem lapx"))
    (p,) = d.rastrear(FRAME)
    assert p.trilha_id is None
    assert d._tracker_ok is False        # não tenta de novo a 9 fps
    d.rastrear(FRAME)
    assert d._modelo.chamadas                # seguiu pelo predict


def test_confianca_minima_baixa_alimenta_o_segundo_estagio():
    """0,45 apagava a pessoa em contraluz e ela renascia com ID novo. Quem
    decide abrir trilha é o `new_track_thresh` do bytetrack.yaml, não isto."""
    assert DetectorPessoas().confianca_minima == 0.25


@pytest.mark.parametrize("ingles,esperado", [
    ("sunglasses", "óculos de sol"),
    ("smartphone", "celular"),
    ("cup", "copo"),
    ("coisa que nao existe", "coisa que nao existe"),
])
def test_traducao_de_rotulos(ingles, esperado):
    assert _rotulo_da_deteccao(0, {0: ingles}) == esperado


# ------------------------------------------------------- operação offline
def test_pesos_presentes_desligam_a_rede(monkeypatch, tmp_path):
    """Este é um sistema de vigilância LOCAL, e o README promete isso. O
    ultralytics, ao ser importado, resolve DNS para decidir se está online,
    manda telemetria e baixa a fonte Arial na primeira anotação. Com dados
    móveis cada ida dessas é espera no arranque; sem internet, é timeout."""
    from app import detector as mod

    (tmp_path / "yolov8n.pt").write_bytes(b"pesos")
    monkeypatch.setattr(mod, "RAIZ", tmp_path)
    monkeypatch.delenv("YOLO_OFFLINE", raising=False)

    mod._isolar_da_rede()

    assert os.environ.get("YOLO_OFFLINE") == "1"


def test_sem_pesos_a_rede_continua_liberada(monkeypatch, tmp_path):
    """Numa instalação nova o download é justamente o que precisa acontecer.
    Forçar offline ali deixaria o sistema sem modelo nenhum — cego."""
    from app import detector as mod

    monkeypatch.setattr(mod, "RAIZ", tmp_path)      # pasta vazia
    monkeypatch.delenv("YOLO_OFFLINE", raising=False)

    mod._isolar_da_rede()

    assert "YOLO_OFFLINE" not in os.environ


def test_escolha_do_usuario_tem_prioridade(monkeypatch, tmp_path):
    """Quem definiu YOLO_OFFLINE=0 de propósito quer a rede ligada."""
    from app import detector as mod

    (tmp_path / "yolov8n.pt").write_bytes(b"pesos")
    monkeypatch.setattr(mod, "RAIZ", tmp_path)
    monkeypatch.setenv("YOLO_OFFLINE", "0")

    mod._isolar_da_rede()

    assert os.environ["YOLO_OFFLINE"] == "0"
