"""Testes do rastreador híbrido com tracker e detector FALSOS e roteirizados.

Nenhum CSRT real aqui e no fim tem um teste de integração opcional. A gente
testa a lógica de identificação, movimento, perda e re-aquisição.
"""
import numpy as np
import pytest

from app.detector import Deteccao
from app.geometria import Retangulo
from app.rastreador import (
    ConfigRastreamento,
    DiagnosticoRegiao,
    RastreadorObjeto,
    SituacaoRastreio,
    _assinatura_anel,
    _assinatura_fundo,
    _parece_fundo,
    _razao_textura,
)
from app.rotulos import ROTULO_GENERICO

MARCACAO = Retangulo(0.40, 0.40, 0.20, 0.20)


def frame_com_bloco(
    ret: Retangulo, cor=(200, 80, 40), tamanho=200, textura=False
) -> np.ndarray:
    """Frame sintético com um bloco colorido dentro de `ret`."""
    f = np.full((tamanho, tamanho, 3), 30, dtype=np.uint8)
    x1, y1, x2, y2 = ret.em_pixels(tamanho, tamanho)
    f[y1:y2, x1:x2] = cor
    if textura:  # cantos contrastantes dão features para trackers reais.
        q = max(2, (x2 - x1) // 4)
        f[y1 : y1 + q, x1 : x1 + q] = (255, 255, 255)
        f[y2 - q : y2, x2 - q : x2] = (0, 0, 0)
    return f


def mesa(tamanho=240, base=(120, 140, 165), veio=18) -> np.ndarray:
    """Uma superfície com veios tem textura de verdade. Um fundo chapado
    tem Laplaciano zero e não exercita o descritor."""
    f = np.full((tamanho, tamanho, 3), base, dtype=np.uint8)
    f[::7, :] = np.clip(np.array(base, dtype=np.int16) + veio, 0, 255).astype(np.uint8)
    f[::11, :] = np.clip(np.array(base, dtype=np.int16) - veio, 0, 255).astype(np.uint8)
    return f


def pintar(frame, ret, cor, textura=False):
    """Desenha um bloco dentro de `ret` (opcionalmente com textura própria)."""
    f = frame.copy()
    t = f.shape[0]
    x1, y1, x2, y2 = ret.em_pixels(t, t)
    f[y1:y2, x1:x2] = cor
    if textura:
        f[y1:y2:5, x1:x2] = np.clip(np.array(cor, dtype=np.int16) - 60, 0, 255)
        f[y1:y2, x1:x2:5] = np.clip(np.array(cor, dtype=np.int16) + 60, 0, 255)
    return f


def sofa_com_oculos(com_objeto=True, tamanho=240) -> np.ndarray:
    """Sofá liso escuro com um 'óculos' fino e texturizado. É o cenário real
    do bug, com objeto pequeno e caixa de marcação folgada e fundo parecido."""
    f = np.full((tamanho, tamanho, 3), (60, 55, 50), dtype=np.uint8)
    f[::9, :] = (70, 64, 58)                       # trama sutil do tecido
    if com_objeto:
        x1, y1, x2, y2 = OCULOS.em_pixels(tamanho, tamanho)
        f[y1:y2, x1:x2] = (20, 20, 22)             # armação escura
        f[y1:y2:2, x1:x2] = (140, 140, 150)        # reflexo das lentes
        f[y1:y2, x1:x2:3] = (95, 95, 105)
    return f


OCULOS = Retangulo(0.44, 0.47, 0.12, 0.05)         # objeto fino
MARCACAO_FOLGADA = Retangulo(0.36, 0.38, 0.28, 0.24)  # caixa 3x maior


def test_referencia_diluida_nao_engana_mais_o_sistema():
    """O furto dos óculos passou em silêncio e virou teste.

    Com a caixa folgada a referência era ~2/3 sofá. Ao tirar os óculos o NCC
    seguia em ~0,8 e o sistema jurava que estava tudo bem por minutos. A
    caixa apertada + NCC mascarado fazem a similaridade desabar."""
    frame = sofa_com_oculos()
    detector = DetectorFake([[], [], [], []])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO_FOLGADA)

    # a marcação deve ter sido apertada para perto do objeto real.
    assert r.caixa_atual.iou(OCULOS) > 0.4, f"caixa nao apertou: {r.caixa_atual}"

    # objeto presente e o tracker valida com folga.
    r._tracker = TrackerFake([r.caixa_atual, r.caixa_atual])
    res = r.atualizar(frame, agora=0.0)
    assert res.situacao is not SituacaoRastreio.PERDIDO
    assert res.similaridade > 0.5

    # objeto REMOVIDO com o mesmo sofá no lugar. A similaridade tem que desabar.
    sem = sofa_com_oculos(com_objeto=False)
    res2 = r.atualizar(sem, agora=0.5)
    assert res2.situacao is SituacaoRastreio.PERDIDO, (
        f"seguiu 'rastreando' o sofá com similaridade {res2.similaridade:.2f}"
    )


MINUSCULO = Retangulo(0.42, 0.47, 0.042, 0.031)   # 26x16 px num quadro 640x480


def test_objeto_minusculo_e_declarado_nao_identificavel():
    """O fone do teste real tinha 26x16 px. O retrato é reamostrado para
    64x64 e cada pixel dele vinha de 0,4 px real. O retrato saía INTERPOLADO
    e não medido. Aceitar isso em silêncio foi o que deixou um furto real
    passar como 'tudo certo'."""
    frame = sofa_com_oculos(tamanho=640)
    r = RastreadorObjeto(DetectorFake([[], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MINUSCULO)
    assert r.identificavel is False
    q = r.qualidade
    assert q["lado_min_px"] < 32 and q["motivo"]


def test_objeto_de_tamanho_normal_e_identificavel():
    frame = sofa_com_oculos(tamanho=640)
    r = RastreadorObjeto(DetectorFake([[], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, Retangulo(0.35, 0.35, 0.20, 0.20))
    assert r.identificavel is True
    assert r.qualidade["motivo"] == ""


def qualidade_de(ret: Retangulo) -> dict:
    r = RastreadorObjeto(DetectorFake([[], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(sofa_com_oculos(tamanho=640), ret)
    return r.qualidade


def test_objeto_fino_e_recusado_pelo_lado_ainda_que_tenha_area():
    """Os dois critérios do piso se cobrem no caso do fone. Nenhum teste
    dizia qual estava trabalhando e apagar um deles passava batido. Uma fita
    de 25x64 px tem área de sobra e mesmo assim é irreconhecível. O retrato
    64x64 esticaria os 25 px de largura em 64."""
    q = qualidade_de(Retangulo(0.40, 0.40, 0.040, 0.100))
    assert q["area_px"] >= 1200          # a área sozinha aprovaria.
    assert q["lado_min_px"] < 32         # é o lado que reprova.
    assert q["identificavel"] is False


def test_objeto_quadradinho_e_recusado_pela_area_ainda_que_o_lado_passe():
    """É o espelho do anterior. 33x33 px passa no lado mínimo e mesmo assim
    tem pixels de menos para um retrato de 64x64."""
    q = qualidade_de(Retangulo(0.40, 0.40, 0.0525, 0.0525))
    assert q["lado_min_px"] >= 32        # o lado sozinho aprovaria.
    assert q["area_px"] < 1200           # é a área que reprova.
    assert q["identificavel"] is False


def test_objeto_minusculo_nunca_e_reaquirido_por_aparencia():
    """A regra que faltava. Com 26x16 px o modelo é uma manchinha escura e
    uma bolsa cheia de roupa escura oferece dezenas de casamentos 0,94. Não
    re-adquirir e deixar o furto ser confirmado é mais honesto. Grudar num
    retalho qualquer e jurar que está tudo bem é pior."""
    frame = sofa_com_oculos(tamanho=640)
    r = RastreadorObjeto(DetectorFake([[], [], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MINUSCULO)
    r._tracker = TrackerFake([None])
    assert r.atualizar(frame, agora=0.0).situacao is SituacaoRastreio.PERDIDO
    # mesmo com a cena inteira disponível para casar, ele se recusa.
    res = r.atualizar(frame, agora=2.0)
    assert res.situacao is SituacaoRastreio.PERDIDO, (
        "objeto pequeno demais não pode ser 'reencontrado' por aparência"
    )


def test_reaquisicao_exige_ganho_claro_sobre_a_posicao_atual():
    """O log flagrou uma contradição. O mesmo tick mediu sim=0.00 na posição
    do tracker e aceitou 0.94 em outro lugar. A segunda medida só vale se
    for claramente melhor que a primeira."""
    frame = frame_com_bloco(MARCACAO, textura=True)
    r = RastreadorObjeto(DetectorFake([[], [], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])
    r.atualizar(frame, agora=0.0)
    # o objeto continua exatamente onde estava e não há ganho em "mudar".
    res = r.atualizar(frame, agora=2.0)
    if res.situacao is SituacaoRastreio.REAQUIRIDO:
        assert res.caixa.iou(MARCACAO) > 0.5, "re-adquiriu longe sem ganho real"


def test_limiar_adaptativo_elimina_a_zona_morta():
    """Com máscara boa o objeto presente dá ~0,9+ de similaridade. Manter o
    limiar fixo de 0,35 criava uma ZONA MORTA. O sofá pós-remoção ficava em
    ~0,4-0,6, baixo demais para ser o objeto e alto demais para disparar
    PERDIDO. Foi ela que custou 60 segundos no teste real."""
    frame = sofa_com_oculos()
    r = RastreadorObjeto(DetectorFake([[], [], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO_FOLGADA)
    assert r._mascara_objeto is not None
    assert r._limiar_manutencao > 0.45, "o limiar deve subir com máscara boa"

    caixa = r.caixa_atual
    r._tracker = TrackerFake([caixa, caixa])
    assert r.atualizar(frame, agora=0.0).situacao is not SituacaoRastreio.PERDIDO

    sem = sofa_com_oculos(com_objeto=False)
    res = r.atualizar(sem, agora=0.1)
    assert res.situacao is SituacaoRastreio.PERDIDO, (
        f"zona morta: sim={res.similaridade:.2f} passou no limiar adaptativo"
    )


def test_pos_contato_exige_confirmacao_positiva():
    """Depois que alguém COBRIU o objeto e saiu presumir presença é
    imprudência. Sem confirmação forte em 2 ticks o rastreador reabre a
    busca. O ônus da prova inverte como faria um vigia humano."""
    frame = frame_com_bloco(MARCACAO, textura=True)
    r = RastreadorObjeto(DetectorFake([[], [], [], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([MARCACAO] * 6)
    # força um limiar de confirmação alto (máscara sintética cheia).
    r._mascara_objeto = np.ones((64, 64), dtype=bool)
    r._limiar_manutencao = 0.75

    cobre = Retangulo(0.35, 0.30, 0.30, 0.40)   # mão sobre o objeto
    assert MARCACAO.fracao_coberta_por(cobre) >= 0.55
    r.atualizar(frame, agora=0.0, pessoas=[cobre])   # contato
    # a mão saiu e levou o objeto. Ficou um bloco liso sem a textura dele.
    parecido = frame_com_bloco(MARCACAO, cor=(160, 100, 60), textura=False)
    r.atualizar(parecido, agora=0.5, pessoas=[])
    res = r.atualizar(parecido, agora=0.6, pessoas=[])
    assert res.situacao is SituacaoRastreio.PERDIDO, (
        f"pós-contato sem confirmação (sim={res.similaridade:.2f}) tinha que reabrir a busca"
    )


def test_pos_contato_objeto_intacto_confirma_sem_alarme():
    frame = frame_com_bloco(MARCACAO, textura=True)
    r = RastreadorObjeto(DetectorFake([[], [], [], []]), config_teste(),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([MARCACAO] * 6)

    cobre = Retangulo(0.35, 0.30, 0.30, 0.40)
    r.atualizar(frame, agora=0.0, pessoas=[cobre])
    r.atualizar(frame, agora=0.5, pessoas=[])        # saiu e o objeto está lá.
    res = r.atualizar(frame, agora=0.6, pessoas=[])
    assert res.situacao is not SituacaoRastreio.PERDIDO


def test_tracker_derivado_e_reprovado_pela_validacao_generica():
    """O CSRT escorrega para um pedaço parecido do cenário e 'assenta' lá.
    Sem classe YOLO não havia validação nenhuma. A periódica por template
    precisa perceber que o retrato está longe da caixa do tracker."""
    frame = frame_com_bloco(MARCACAO, textura=True)
    detector = DetectorFake([[], [], []])
    r = RastreadorObjeto(
        detector,
        config_teste(validacao_periodica_s=1.0, raio_reaquisicao=0.30),
        criar_tracker=lambda: TrackerFake([]),
    )
    r.iniciar(frame, MARCACAO)

    derivada = Retangulo(0.60, 0.62, 0.20, 0.20)   # tracker foi parar longe.
    r._tracker = TrackerFake([derivada] * 10)
    r._mascara_objeto = None                        # aparência crua o aceita…
    r.atualizar(frame, agora=0.0, pessoas=[])
    r._caixa = derivada                             # …e ele assenta lá

    # o período vence e a validação roda. O retrato verdadeiro está longe da
    # caixa derivada → reprova o tracker → a re-aquisição reencontra o objeto
    # VERDADEIRO no mesmo ciclo (o final feliz completo).
    res = r.atualizar(frame, agora=2.0, pessoas=[])
    if res.situacao is SituacaoRastreio.REAQUIRIDO:
        assert res.caixa.iou(MARCACAO) > 0.5, "re-adquiriu no lugar errado"
    else:
        assert res.situacao is SituacaoRastreio.PERDIDO


def test_grabcut_com_cena_degenerada_mantem_a_caixa_original():
    """Com fundo 100% uniforme o GrabCut não tem o que separar. O sistema cai
    no comportamento antigo em vez de inventar uma caixa."""
    frame = np.full((240, 240, 3), 128, dtype=np.uint8)
    detector = DetectorFake([[]])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO_FOLGADA)
    assert r.caixa_atual == MARCACAO_FOLGADA


# ------------------------------------------------- funções puras do anel
def test_anel_exclui_a_area_do_objeto():
    """O anel descreve a superfície EM VOLTA e o objeto não pode entrar nela."""
    frame = pintar(mesa(), MARCACAO, (30, 220, 30))     # objeto verde na mesa
    anel = _assinatura_anel(frame, MARCACAO, fator=0.6)
    objeto = _assinatura_fundo(frame, MARCACAO)
    assert anel is not None and objeto is not None
    assert _parece_fundo(anel, objeto) < 0.4            # verde ≠ mesa


def test_parece_fundo_aprova_a_propria_superficie():
    frame = mesa()
    anel = _assinatura_anel(frame, MARCACAO, fator=0.6)
    regiao = _assinatura_fundo(frame, MARCACAO)         # mesa nua no lugar
    assert _parece_fundo(anel, regiao) > 0.7


def test_parece_fundo_reprova_por_textura_com_cor_igual():
    """A manga bege sobre a mesa bege engana cor e brilho. Ela não engana a
    textura. É por isso que a nota é o MENOR dos três indícios e não a média."""
    fundo = mesa()
    liso = pintar(fundo, MARCACAO, (120, 140, 165))     # mesma cor, sem veios
    anel = _assinatura_anel(fundo, MARCACAO, fator=0.6)
    regiao = _assinatura_fundo(liso, MARCACAO)
    assert _parece_fundo(anel, regiao) < 0.55


def test_sombra_residual_nao_bloqueia_o_veredito_de_fundo():
    """Onde o objeto ficou meses há uma marca/sombra levemente mais escura.
    Isso não pode empurrar um furto real para o caminho lento. A tolerância
    de brilho existe para absorver exatamente essa perturbação local."""
    fundo = mesa()
    anel = _assinatura_anel(fundo, MARCACAO, fator=0.6)
    sombreado = fundo.copy()
    t = sombreado.shape[0]
    x1, y1, x2, y2 = MARCACAO.em_pixels(t, t)
    regiao = sombreado[y1:y2, x1:x2].astype(np.int16)
    sombreado[y1:y2, x1:x2] = np.clip(regiao * 0.8, 0, 255).astype(np.uint8)  # -20%
    nota = _parece_fundo(anel, _assinatura_fundo(sombreado, MARCACAO))
    assert nota >= 0.55, f"sombra de 20% derrubou a nota para {nota:.2f}"


def test_parece_fundo_reprova_por_brilho():
    fundo = mesa()
    escuro = pintar(fundo, MARCACAO, (40, 47, 55))      # mesmo matiz, escuro
    anel = _assinatura_anel(fundo, MARCACAO, fator=0.6)
    assert _parece_fundo(anel, _assinatura_fundo(escuro, MARCACAO)) < 0.5


def test_razao_textura_trata_dois_lisos_como_iguais():
    """Mesma convenção que _ncc já usa para superfícies uniformes. Quando a
    textura não distingue nada ela também não acusa nada."""
    assert _razao_textura(0.2, 0.3) == 1.0
    assert _razao_textura(10.0, 10.0) == 1.0
    assert _razao_textura(10.0, 2.0) < 0.3


def test_assinatura_recusa_regiao_pequena_demais():
    minusculo = Retangulo(0.5, 0.5, 0.004, 0.004)
    assert _assinatura_fundo(mesa(), minusculo) is None


class TrackerFake:
    """Tracker roteirizado. Devolve a próxima caixa da lista ou falha."""

    def __init__(self, roteiro):
        self.roteiro = list(roteiro)  # cada item é Retangulo (normalizado) ou None.

    def init(self, frame, bbox):
        self.iniciado_em = bbox

    def update(self, frame):
        if not self.roteiro:
            return False, (0, 0, 0, 0)
        prox = self.roteiro.pop(0)
        if prox is None:
            return False, (0, 0, 0, 0)
        # converte usando o tamanho REAL do frame. Um tamanho fixo aqui já
        # deslocou caixas em silêncio e mascarou um bug de congelamento do anel.
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = prox.em_pixels(w, h)
        return True, (x1, y1, x2 - x1, y2 - y1)


class DetectorFake:
    """Detector roteirizado. Cada chamada devolve a próxima lista de detecções."""

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = 0

    def detectar_objetos(self, frame, classes=None, confianca=0.25):
        self.chamadas += 1
        if not self.respostas:
            return []
        dets = self.respostas.pop(0)
        if classes is not None:
            dets = [d for d in dets if d.classe_id in classes]
        return dets


def det(ret, classe_id=67, rotulo="celular", conf=0.9):
    return Deteccao(caixa=ret, classe_id=classe_id, rotulo=rotulo, confianca=conf)


def config_teste(**kw):
    padrao = dict(validacao_periodica_s=0.0, intervalo_reaquisicao_s=0.0)
    padrao.update(kw)
    return ConfigRastreamento(**padrao)


# --------------------------------------------------------------- identificação
def test_iniciar_casa_com_deteccao_e_ajusta_caixa():
    caixa_yolo = Retangulo(0.42, 0.42, 0.18, 0.18)  # IoU alto com a marcação
    detector = DetectorFake([[det(caixa_yolo)]])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    info = r.iniciar(frame_com_bloco(MARCACAO), MARCACAO)
    assert info.rotulo == "celular"
    assert info.classe_id == 67
    assert r.caixa_atual == caixa_yolo  # caixa ajustada para a detecção.


def test_iniciar_sem_match_vira_generico():
    longe = Retangulo(0.05, 0.05, 0.10, 0.10)
    detector = DetectorFake([[det(longe)]])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    info = r.iniciar(frame_com_bloco(MARCACAO), MARCACAO)
    assert info.rotulo == ROTULO_GENERICO
    assert info.classe_id is None
    assert r.caixa_atual == MARCACAO


def test_iniciar_ignora_pessoas_no_casamento():
    pessoa = Deteccao(caixa=MARCACAO, classe_id=0, rotulo="pessoa", confianca=0.95)
    detector = DetectorFake([[pessoa]])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    info = r.iniciar(frame_com_bloco(MARCACAO), MARCACAO)
    assert info.classe_id is None  # pessoa nunca vira o objeto protegido.


# ------------------------------------------------------------------ movimento
def test_rastreando_e_movendo_com_histerese():
    parado = MARCACAO
    movido = Retangulo(0.47, 0.40, 0.20, 0.20)  # passo de 0.07 > limiar
    frame = frame_com_bloco(parado)
    frame_movido = frame_com_bloco(movido)
    tracker = TrackerFake([parado, movido, movido, movido])
    detector = DetectorFake([[]])
    r = RastreadorObjeto(detector, config_teste(histerese_movimento_s=0.5),
                         criar_tracker=lambda: tracker)
    r.iniciar(frame, MARCACAO)

    r1 = r.atualizar(frame, agora=0.0)
    assert r1.situacao is SituacaoRastreio.RASTREANDO

    r2 = r.atualizar(frame_movido, agora=0.1)  # deslocou → MOVENDO
    assert r2.situacao is SituacaoRastreio.MOVENDO
    assert r2.caixa == movido
    assert r2.deslocamento > 0.05

    r3 = r.atualizar(frame_movido, agora=0.3)  # parado, mas dentro da histerese
    assert r3.situacao is SituacaoRastreio.MOVENDO

    r4 = r.atualizar(frame_movido, agora=1.0)  # histerese vencida → estável
    assert r4.situacao is SituacaoRastreio.RASTREANDO


# ------------------------------------------------------------ perda/re-aquisição
def test_perda_e_reaquisicao_da_mesma_classe():
    nova_pos = Retangulo(0.55, 0.45, 0.20, 0.20)  # perto da última posição
    frame = frame_com_bloco(MARCACAO)
    tracker = TrackerFake([None])  # update falha na 1ª chamada.
    detector = DetectorFake([
        [det(MARCACAO)],                     # iniciar
        [det(nova_pos)],                     # re-aquisição
    ])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = tracker  # injeta o roteiro de falha.

    r1 = r.atualizar(frame, agora=0.0)
    assert r1.situacao is SituacaoRastreio.PERDIDO

    frame_novo = frame_com_bloco(nova_pos)
    r2 = r.atualizar(frame_novo, agora=1.0)
    assert r2.situacao is SituacaoRastreio.REAQUIRIDO
    assert r2.caixa == nova_pos


def test_reaquisicao_rejeita_aparencia_diferente():
    nova_pos = Retangulo(0.55, 0.45, 0.20, 0.20)
    frame = frame_com_bloco(MARCACAO, cor=(200, 80, 40))
    detector = DetectorFake([
        [det(MARCACAO)],
        [det(nova_pos)],  # mesma classe, mas o frame mostra cor diferente ali.
    ])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])

    r.atualizar(frame, agora=0.0)
    frame_impostor = frame_com_bloco(nova_pos, cor=(40, 220, 220))  # cor oposta
    r2 = r.atualizar(frame_impostor, agora=1.0)
    assert r2.situacao is SituacaoRastreio.PERDIDO  # não gruda no impostor.


def test_reaquisicao_ambigua_nao_adquire():
    pos_a = Retangulo(0.55, 0.45, 0.20, 0.20)
    pos_b = Retangulo(0.25, 0.45, 0.20, 0.20)
    frame = frame_com_bloco(MARCACAO)
    detector = DetectorFake([
        [det(MARCACAO)],
        [det(pos_a), det(pos_b)],  # dois candidatos válidos → ambíguo
    ])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])

    r.atualizar(frame, agora=0.0)
    frame_dois = frame_com_bloco(pos_a)
    x1, y1, x2, y2 = pos_b.em_pixels(200, 200)
    frame_dois[y1:y2, x1:x2] = (200, 80, 40)  # os dois com a cara do objeto
    r2 = r.atualizar(frame_dois, agora=1.0)
    assert r2.situacao is SituacaoRastreio.PERDIDO


def test_objeto_generico_e_reencontrado_sem_ajuda_do_yolo():
    """Óculos, chaves e carteira não existem nas 80 classes do COCO. A busca
    por detecção nunca traria candidato. O objeto precisa ser reencontrado
    pela própria aparência."""
    frame = frame_com_bloco(MARCACAO, textura=True)
    detector = DetectorFake([[], [], [], []])          # YOLO nunca acha nada.
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])

    assert r.atualizar(frame, agora=0.0).situacao is SituacaoRastreio.PERDIDO

    # o objeto reaparece um pouco deslocado.
    nova = Retangulo(0.46, 0.44, 0.20, 0.20)
    res = r.atualizar(frame_com_bloco(nova, textura=True), agora=1.0)
    assert res.situacao is SituacaoRastreio.REAQUIRIDO
    assert res.caixa is not None
    assert abs(res.caixa.x - nova.x) < 0.06


def test_generico_e_reencontrado_mesmo_com_outros_objetos_na_cena():
    """Numa mesa real o YOLO sempre vê algo (teclado, copo, monitor). Uma
    detecção irrelevante no canto não pode desligar a busca por aparência.
    E era exatamente o que acontecia."""
    laptop_no_canto = det(Retangulo(0.02, 0.02, 0.15, 0.10), classe_id=63,
                          rotulo="notebook")
    frame = frame_com_bloco(MARCACAO, textura=True)
    detector = DetectorFake([[], [laptop_no_canto], [laptop_no_canto]])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])

    assert r.atualizar(frame, agora=0.0).situacao is SituacaoRastreio.PERDIDO
    nova = Retangulo(0.46, 0.44, 0.20, 0.20)
    res = r.atualizar(frame_com_bloco(nova, textura=True), agora=1.0)
    assert res.situacao is SituacaoRastreio.REAQUIRIDO


def test_generico_nao_se_agarra_a_qualquer_coisa():
    """A busca por aparência não pode grudar num pedaço qualquer da cena."""
    frame = frame_com_bloco(MARCACAO, cor=(200, 80, 40), textura=True)
    detector = DetectorFake([[], [], []])
    r = RastreadorObjeto(detector, config_teste(), criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])
    r.atualizar(frame, agora=0.0)

    vazio = np.full((200, 200, 3), 30, dtype=np.uint8)   # cena limpa e sumiu mesmo.
    assert r.atualizar(vazio, agora=1.0).situacao is SituacaoRastreio.PERDIDO


def test_reaquisicao_respeita_raio():
    canto_oposto = Retangulo(0.02, 0.02, 0.20, 0.20)  # longe demais
    frame = frame_com_bloco(MARCACAO)
    detector = DetectorFake([
        [det(MARCACAO)],
        [det(canto_oposto)],
    ])
    r = RastreadorObjeto(detector, config_teste(raio_reaquisicao=0.30),
                         criar_tracker=lambda: TrackerFake([]))
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])

    r.atualizar(frame, agora=0.0)
    r2 = r.atualizar(frame_com_bloco(canto_oposto), agora=1.0)
    assert r2.situacao is SituacaoRastreio.PERDIDO


# ------------------------------------------ diagnóstico da região perdida
def rastreador_na_mesa(frame, **kw):
    """Rastreador com o objeto marcado sobre a mesa, tracker já perdido."""
    r = RastreadorObjeto(
        DetectorFake([[], [], [], [], []]), config_teste(**kw),
        criar_tracker=lambda: TrackerFake([]),
    )
    r.iniciar(frame, MARCACAO)
    r._tracker = TrackerFake([None])
    return r


def test_contraste_separa_objeto_distinto_da_mesa():
    frame = pintar(mesa(), MARCACAO, (30, 220, 30), textura=True)
    r = rastreador_na_mesa(frame)
    assert r.contraste_fundo > 0.5


def test_objeto_da_cor_da_mesa_tem_contraste_baixo():
    """Objeto indistinguível da superfície. O sistema precisa SABER que não
    consegue responder a pergunta."""
    frame = mesa()  # "objeto" idêntico à mesa
    r = rastreador_na_mesa(frame)
    assert r.contraste_fundo < 0.25


def test_regiao_que_virou_mesa_e_diagnosticada_como_fundo():
    com_objeto = pintar(mesa(), MARCACAO, (30, 220, 30), textura=True)
    r = rastreador_na_mesa(com_objeto)
    res = r.atualizar(mesa(), agora=1.0)      # objeto sumiu e sobrou mesa nua.
    assert res.diagnostico is DiagnosticoRegiao.FUNDO
    assert res.nota_fundo > 0.55


def test_regiao_coberta_por_algo_diferente_e_obstruida():
    com_objeto = pintar(mesa(), MARCACAO, (30, 220, 30), textura=True)
    r = rastreador_na_mesa(com_objeto)
    coberto = pintar(mesa(), MARCACAO.expandir(0.03), (150, 170, 200))  # "manga"
    res = r.atualizar(coberto, agora=1.0)
    assert res.diagnostico is DiagnosticoRegiao.OBSTRUIDA


def test_objeto_da_cor_da_mesa_nunca_afirma_fundo():
    """É a válvula de segurança. Sem contraste o caminho rápido fica desligado
    mesmo com a região lendo como fundo."""
    frame = mesa()
    r = rastreador_na_mesa(frame)
    res = r.atualizar(mesa(), agora=1.0)
    assert res.diagnostico is DiagnosticoRegiao.INDEFINIDA


def test_anel_nao_aprende_com_gente_por_perto():
    """A referência de fundo é o critério de furto. Ela não pode aprender uma
    manga que passou por cima da mesa."""
    frame = pintar(mesa(), MARCACAO, (30, 220, 30), textura=True)
    r = rastreador_na_mesa(frame)
    contraste_inicial = r.contraste_fundo
    r._perdido = False
    r._tracker = TrackerFake([MARCACAO] * 8)

    outra_mesa = pintar(mesa(base=(40, 60, 200)), MARCACAO, (30, 220, 30), textura=True)
    pessoa = Retangulo(0.30, 0.20, 0.50, 0.70)
    for i in range(8):
        r.atualizar(outra_mesa, agora=1.0 + i, pessoas=[pessoa])
    assert abs(r.contraste_fundo - contraste_inicial) < 0.1


def test_anel_atualiza_com_pessoa_sentada_ao_lado():
    """O bug dos 6,9s em produção foi esse. A caixa de alguém sentado ENCOSTA
    na vizinhança do anel sem cobri-la e isso congelava o anel para sempre.
    Com o anel congelado e a luz derivando o caminho rápido nunca engatava.
    E era justamente o cenário central do produto."""
    frame = pintar(mesa(), MARCACAO, (30, 220, 30), textura=True)
    r = rastreador_na_mesa(frame)
    r._perdido = False
    r._tracker = TrackerFake([MARCACAO] * 40)

    # pessoa sentada ao lado. Toca a vizinhança e cobre pouco dela.
    pessoa = Retangulo(0.64, 0.10, 0.34, 0.85)
    vizinhanca = MARCACAO.expandir(0.10)
    assert pessoa.sobrepoe(vizinhanca)
    assert vizinhanca.fracao_coberta_por(pessoa) < 0.35

    for i in range(40):   # a luz deriva ~30 níveis COM a pessoa presente.
        clara = mesa(base=(120 + i, 140 + i, 165 + i))
        r.atualizar(pintar(clara, MARCACAO, (30, 220, 30), textura=True),
                    agora=1.0 + i * 0.5, pessoas=[pessoa])

    r._perdido = True
    res = r.atualizar(mesa(base=(159, 179, 204)), agora=30.0)
    assert res.diagnostico is DiagnosticoRegiao.FUNDO, (
        "o anel deve ter acompanhado a luz mesmo com a pessoa ao lado"
    )


def test_manga_cobrindo_o_anel_ainda_bloqueia_a_atualizacao():
    """É o simétrico. Quem cobre BOA PARTE da vizinhança tem que continuar
    bloqueando e a proteção original contra aprender uma manga fica de pé."""
    frame = pintar(mesa(), MARCACAO, (30, 220, 30), textura=True)
    r = rastreador_na_mesa(frame)
    contraste_inicial = r.contraste_fundo
    r._perdido = False
    r._tracker = TrackerFake([MARCACAO] * 8)

    manga = Retangulo(0.25, 0.25, 0.50, 0.50)     # cobre o anel quase todo.
    assert MARCACAO.expandir(0.10).fracao_coberta_por(manga) > 0.5
    outra_mesa = pintar(mesa(base=(40, 60, 200)), MARCACAO, (30, 220, 30), textura=True)
    for i in range(8):
        r.atualizar(outra_mesa, agora=1.0 + i, pessoas=[manga])
    assert abs(r.contraste_fundo - contraste_inicial) < 0.1


def test_anel_acompanha_iluminacao_quando_a_cena_esta_livre():
    frame = pintar(mesa(), MARCACAO, (30, 220, 30), textura=True)
    r = rastreador_na_mesa(frame)
    r._perdido = False
    r._tracker = TrackerFake([MARCACAO] * 40)

    for i in range(40):   # a mesa vai clareando devagar, sem ninguém em cena.
        clara = mesa(base=(120 + i, 140 + i, 165 + i))
        r.atualizar(pintar(clara, MARCACAO, (30, 220, 30), textura=True),
                    agora=1.0 + i * 0.5, pessoas=[])

    r._perdido = True
    res = r.atualizar(mesa(base=(159, 179, 204)), agora=30.0)
    assert res.diagnostico is DiagnosticoRegiao.FUNDO


# ----------------------------------------------------------- integração (real)
def test_csrt_real_segue_bloco_em_movimento():
    import cv2

    if not (hasattr(cv2, "TrackerCSRT_create")
            or (hasattr(cv2, "legacy") and hasattr(cv2.legacy, "TrackerCSRT_create"))):
        pytest.skip("opencv-contrib ausente")

    detector = DetectorFake([[]])  # sem YOLO e o objeto é genérico.
    r = RastreadorObjeto(detector, config_teste())
    pos = Retangulo(0.30, 0.40, 0.20, 0.20)
    r.iniciar(frame_com_bloco(pos, tamanho=320, textura=True), pos)
    for passo in range(1, 6):  # bloco desliza para a direita.
        pos_i = Retangulo(0.30 + 0.01 * passo, 0.40, 0.20, 0.20)
        res = r.atualizar(
            frame_com_bloco(pos_i, tamanho=320, textura=True), agora=passo * 0.1
        )
        assert res.caixa is not None
    assert abs(res.caixa.x - pos_i.x) < 0.04  # acompanhou o movimento.
