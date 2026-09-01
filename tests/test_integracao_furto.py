"""Integração do ciclo completo de um furto, sem rede e sem câmera.

Um cenário motivou esta suíte. O objeto sumia e o sistema avisava e em
seguida "reencontrava" outra coisa na mesma posição, apagando o alerta
sozinho. Aqui isso é travado por teste.
"""
import numpy as np
import pytest

from app.api import Sistema, _unir_suspeitos
from app.armazenamento import Armazenamento
from app.config import Config
from app.detector import PessoaDetectada
from app.geometria import Retangulo
from app.guardiao import Estado
from app.rastreador import ConfigRastreamento

OBJETO = Retangulo(0.40, 0.40, 0.20, 0.20)
PERTO = Retangulo(0.62, 0.35, 0.12, 0.45)   # pessoa colada na zona crítica


def cena(com_objeto: bool = True, tamanho: int = 240, cobertura=None) -> np.ndarray:
    """Mesa com veios (textura real) e o objeto opcional em cima.

    Um fundo chapado teria Laplaciano zero e H=S=0. Ele não exercitaria nada
    do descritor de superfície que decide "levaram" vs "está tapado".
    """
    base = (120, 140, 165)
    f = np.full((tamanho, tamanho, 3), base, dtype=np.uint8)
    f[::7, :] = np.clip(np.array(base, dtype=np.int16) + 18, 0, 255).astype(np.uint8)
    f[::11, :] = np.clip(np.array(base, dtype=np.int16) - 18, 0, 255).astype(np.uint8)
    if com_objeto:
        x1, y1, x2, y2 = OBJETO.em_pixels(tamanho, tamanho)
        f[y1:y2, x1:x2] = (30, 220, 30)
        f[y1:y2:5, x1:x2] = (10, 90, 10)
        f[y1:y2, x1:x2:5] = (120, 255, 120)
    if cobertura is not None:                     # uma "manga" sobre o lugar
        x1, y1, x2, y2 = cobertura.em_pixels(tamanho, tamanho)
        f[y1:y2, x1:x2] = (150, 170, 200)
    return f


def instante_do_furto(eventos: list) -> float | None:
    for ev in eventos:
        if ev.tipo == "violado":
            return ev.timestamp
    return None


class DetectorFake:
    """Devolve as pessoas que o teste mandar e nunca reconhece objetos.

    `trilhas` permite fixar o ID de cada pessoa, como faria o ByteTrack.
    Sem isso os IDs saem None e o matcher por IoU assume.
    """

    def __init__(self):
        self.pessoas: list[Retangulo] = []
        self.trilhas: list[int] | None = None

    def detectar(self, frame):
        return list(self.pessoas)

    def rastrear(self, frame):
        ids = self.trilhas or [None] * len(self.pessoas)
        return [
            PessoaDetectada(caixa=c, trilha_id=t)
            for c, t in zip(self.pessoas, ids)
        ]

    def detectar_objetos(self, frame, classes=None, confianca=0.25):
        return []


class TrackerFake:
    """Segue o objeto enquanto `vivo`. Depois falha, como um objeto levado."""

    def __init__(self, estado):
        self.estado = estado

    def init(self, frame, bbox):
        self.bbox = bbox

    def update(self, frame):
        if not self.estado["vivo"]:
            return False, (0, 0, 0, 0)
        return True, self.bbox


@pytest.fixture()
def sistema(tmp_path):
    # caminho isolado e um teste jamais pode reescrever o config.yaml real.
    config = Config(caminho=tmp_path / "config.yaml")
    config.rastreamento = ConfigRastreamento(
        validacao_periodica_s=0.0, intervalo_reaquisicao_s=0.0
    )
    config.guardiao.carencia_perda_s = 3.0
    s = Sistema(config, armazenamento=Armazenamento(tmp_path / "t.db", tmp_path / "s"))
    s.detector = DetectorFake()
    s.estado_tracker = {"vivo": True}
    s.rastreador.detector = s.detector
    s.rastreador._criar_tracker = lambda: TrackerFake(s.estado_tracker)
    s.rastreador.config = config.rastreamento
    return s


def test_furto_completo_gera_dossie_e_congela(sistema):
    # 1) objeto marcado e vigiado, com alguém rondando por perto.
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.detector.pessoas = [PERTO]
    for t in (0.0, 0.5, 1.0, 2.0, 3.0):
        sistema.tick(cena(), t)
    assert sistema.guardiao.estado is Estado.CRITICO

    # 2) a pessoa vai embora levando o objeto. O tracker perde e a cena esvazia.
    sistema.estado_tracker["vivo"] = False
    sistema.detector.pessoas = []
    for t in (4.0, 5.0, 6.0, 9.0, 10.0):
        sistema.tick(cena(com_objeto=False), t)
    assert sistema.guardiao.estado is Estado.VIOLADO

    # 3) o dossiê existe, com as fotos e o suspeito que estava por perto.
    furto = sistema.armazenamento.furto_em_aberto()
    assert furto is not None
    assert furto["foto_antes"] and furto["foto_momento"]
    assert len(furto["suspeitos"]) >= 1
    assert furto["suspeitos"][0]["pessoa_id"] == 1

    # 4) o rastreamento congelou e nada mais é "reencontrado" sozinho.
    assert not sistema.rastreador.ativo
    sistema.estado_tracker["vivo"] = True
    for t in (11.0, 12.0, 15.0, 30.0):
        sistema.tick(cena(), t)          # objeto "de volta" na mesma posição
    assert sistema.guardiao.estado is Estado.VIOLADO
    assert sistema.armazenamento.furto_em_aberto() is not None


def test_marcar_de_novo_encerra_o_alerta_e_volta_a_vigiar(sistema):
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.estado_tracker["vivo"] = False
    for t in (0.0, 1.0, 2.0, 5.0, 6.0):
        sistema.tick(cena(com_objeto=False), t)
    assert sistema.guardiao.estado is Estado.VIOLADO

    sistema.estado_tracker["vivo"] = True
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    assert sistema.armazenamento.furto_em_aberto() is None
    assert not sistema.guardiao.violacao_confirmada

    sistema.tick(cena(), 20.0)
    assert sistema.guardiao.estado is Estado.MONITORANDO


def test_objeto_desconhecido_pede_nome_e_depois_e_lembrado(sistema):
    r = sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    assert r["precisa_nome"] is True
    assert r["reconhecido_da_memoria"] is False

    sistema.nomear_objeto("carteira do João")
    assert sistema.guardiao.rotulo == "carteira do João"

    # marca de novo a mesma coisa. Agora vem da memória, sem perguntar.
    r2 = sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    assert r2["reconhecido_da_memoria"] is True
    assert r2["precisa_nome"] is False
    assert r2["rotulo"] == "carteira do João"


def test_furto_com_pessoa_sentada_e_confirmado_em_segundos(sistema):
    """O caso real que falhava, agora com prazo. A caixa do detector para
    alguém sentado ENGLOBA o objeto e a oclusão geométrica nunca acaba. O
    que decide é a mesa ter reaparecido onde o objeto estava.

    A asserção de TEMPO é o requisito do usuário virado teste. Sem ela a
    suíte passaria mesmo se a reação voltasse a levar 26 segundos.
    """
    corpo_inteiro = Retangulo(0.05, 0.05, 0.90, 0.92)
    assert OBJETO.fracao_coberta_por(corpo_inteiro) > 0.99

    r = sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    assert r["contraste_fundo"] > 0.25, "objeto precisa destoar da superfície"
    sistema.detector.pessoas = [corpo_inteiro]
    sistema.estado_tracker["vivo"] = False

    eventos = []
    t = 0.0
    while t < 12.0 and sistema.guardiao.estado is not Estado.VIOLADO:
        eventos += sistema.tick(cena(com_objeto=False), t)
        t += 0.1

    assert sistema.guardiao.estado is Estado.VIOLADO
    quando = instante_do_furto(eventos)
    assert quando is not None and quando <= 2.5, f"demorou {quando:.1f}s"

    furto = sistema.armazenamento.furto_em_aberto()
    assert furto is not None
    assert furto["suspeitos"], "quem estava na cena precisa entrar no dossiê"


def test_mao_passando_na_frente_nao_vira_furto(sistema):
    """Algo cobre o lugar por 2 s e o objeto reaparece. Nada aconteceu."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    coberto = cena(com_objeto=False, cobertura=OBJETO.expandir(0.03))

    eventos = []
    sistema.estado_tracker["vivo"] = False
    t = 0.0
    while t < 2.0:
        eventos += sistema.tick(coberto, t)
        t += 0.1
    sistema.estado_tracker["vivo"] = True        # a mão saiu e o objeto está lá.
    while t < 4.0:
        eventos += sistema.tick(cena(), t)
        t += 0.1

    assert instante_do_furto(eventos) is None
    assert sistema.guardiao.estado is not Estado.VIOLADO


def test_objeto_da_cor_da_mesa_nao_dispara_rapido(sistema):
    """Sem contraste com a superfície o sistema se recusa a usar o caminho
    rápido. Ele demora mais e não inventa um furto."""
    so_mesa = cena(com_objeto=False)
    r = sistema.marcar_objeto(OBJETO, so_mesa, persistir=False)
    assert r["contraste_fundo"] < 0.25

    sistema.estado_tracker["vivo"] = False
    eventos = []
    t = 0.0
    while t < 2.0:
        eventos += sistema.tick(so_mesa, t)
        t += 0.1
    assert instante_do_furto(eventos) is None, "não pode disparar no prazo curto"

    while t < 5.0 and sistema.guardiao.estado is not Estado.VIOLADO:
        eventos += sistema.tick(so_mesa, t)
        t += 0.1
    assert sistema.guardiao.estado is Estado.VIOLADO   # mas confirma depois


def test_comecar_a_marcar_para_de_vigiar_o_objeto_antigo(sistema):
    """Enquanto o usuário desenha o novo retângulo o objeto antigo não pode
    continuar sendo vigiado. Ele já não está mais lá e a vigilância seguia
    disparando alertas por cima da própria tela de marcação."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.estado_tracker["vivo"] = False

    sistema.desmarcar_objeto()          # é o que o painel faz ao abrir a marcação.
    assert sistema.guardiao.objeto is None
    assert not sistema.rastreador.ativo

    eventos = []
    t = 0.0
    while t < 15.0:                     # o usuário demora escolhendo.
        eventos += sistema.tick(cena(com_objeto=False), t)
        t += 0.5
    assert eventos == [], "nada pode ser alertado durante a marcação"
    assert sistema.armazenamento.furto_em_aberto() is None


def test_dispensar_alerta_para_de_vigiar_em_vez_de_realertar(sistema):
    """Dispensar não pode só apagar o aviso. O objeto continua sumido e o
    sistema declarava furto de novo no mesmo segundo, em loop."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.estado_tracker["vivo"] = False
    for t in (0.0, 1.0, 2.0, 5.0, 6.0):
        sistema.tick(cena(com_objeto=False), t)
    assert sistema.guardiao.estado is Estado.VIOLADO

    sistema.desmarcar_objeto()
    assert sistema.armazenamento.furto_em_aberto() is None
    assert sistema.guardiao.objeto is None

    # nenhum alerta novo nasce sozinho depois de dispensar.
    eventos = []
    for t in (7.0, 8.0, 15.0, 30.0, 60.0):
        eventos += sistema.tick(cena(com_objeto=False), t)
    assert eventos == []
    assert sistema.armazenamento.furto_em_aberto() is None


def test_limpar_historico_preserva_as_fotos_dos_objetos_lembrados(sistema, tmp_path):
    """A miniatura do objeto memorizado é parte da memória e não do
    histórico. Apagá-la deixava um ícone de imagem quebrada no painel."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.nomear_objeto("mochila")
    thumb = sistema.memoria.listar()[0]["thumb"]
    assert thumb and (tmp_path / "s" / thumb).exists()

    sistema.tick(cena(), 0.0)
    sistema.armazenamento.limpar_historico()
    assert (tmp_path / "s" / thumb).exists()   # a foto do objeto continua lá.


def cena_sofa(com_objeto=True, tamanho=240) -> np.ndarray:
    """Sofá liso com 'óculos' finos e texturizados. É o cenário real do bug."""
    f = np.full((tamanho, tamanho, 3), (60, 55, 50), dtype=np.uint8)
    f[::9, :] = (70, 64, 58)
    if com_objeto:
        x1, y1, x2, y2 = Retangulo(0.44, 0.47, 0.12, 0.05).em_pixels(tamanho, tamanho)
        f[y1:y2, x1:x2] = (20, 20, 22)
        f[y1:y2:2, x1:x2] = (140, 140, 150)
        f[y1:y2, x1:x2:3] = (95, 95, 105)
    return f


def test_oculos_no_sofa_confirma_em_segundos_mesmo_com_pessoa(sistema):
    """É a reprodução real. Óculos finos em sofá parecido, pessoa presente o
    tempo todo e tracker preso no lugar. Levou 60 s e o teto agora é 8 s."""
    corpo = Retangulo(0.05, 0.05, 0.90, 0.92)
    r = sistema.marcar_objeto(Retangulo(0.36, 0.38, 0.28, 0.24), cena_sofa(),
                              persistir=False)
    assert r["caixa"]["w"] < 0.28, "a caixa folgada devia ter sido apertada"
    sistema.detector.pessoas = [corpo]

    # o tracker segue "confiante" no lugar (o CSRT real fica preso no sofá).
    eventos = []
    t = 0.0
    while t < 1.0:                                    # objeto ainda lá
        eventos += sistema.tick(cena_sofa(), t)
        t += 0.1
    remocao = t
    while t < remocao + 12.0 and sistema.guardiao.estado is not Estado.VIOLADO:
        eventos += sistema.tick(cena_sofa(com_objeto=False), t)
        t += 0.1

    assert sistema.guardiao.estado is Estado.VIOLADO
    quando = instante_do_furto(eventos)
    assert quando is not None and quando - remocao <= 8.0, (
        f"furto confirmado {quando - remocao:.1f}s após a remoção"
    )


def test_limpar_historico_nao_ressuscita_o_furto(sistema):
    """Depois do furto limpar o histórico deixava o guardião em VIOLADO com
    a trava solta. O objeto voltando gerava 'restaurado' falso e um novo
    furto inventado segundos depois."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.estado_tracker["vivo"] = False
    t = 0.0
    while t < 10.0 and sistema.guardiao.estado is not Estado.VIOLADO:
        sistema.tick(cena(com_objeto=False), t)
        t += 0.1
    assert sistema.guardiao.estado is Estado.VIOLADO

    # o mesmo caminho do endpoint /api/historico/limpar.
    sistema.desmarcar_objeto()
    sistema.armazenamento.limpar_historico()
    sistema._estado_registrado = None

    sistema.estado_tracker["vivo"] = True
    eventos = []
    for _ in range(60):                      # objeto "volta" à cena
        eventos += sistema.tick(cena(), t)
        t += 0.1
    tipos = {e.tipo for e in eventos}
    assert "restaurado" not in tipos and "violado" not in tipos
    assert sistema.armazenamento.furto_em_aberto() is None


def test_tick_sobrevive_a_detector_e_tracker_quebrados(sistema):
    """Uma exceção no ciclo não pode matar a vigilância em silêncio."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)

    class DetectorQuebrado:
        def detectar(self, frame):
            raise RuntimeError("modelo corrompido")

        def rastrear(self, frame):
            raise RuntimeError("modelo corrompido")

        def detectar_objetos(self, frame, classes=None, confianca=0.25):
            return []

    detector_bom = sistema.detector
    sistema.detector = DetectorQuebrado()
    with pytest.raises(RuntimeError):
        sistema.tick(cena(), 0.0)            # tick propaga…

    sistema.detector = detector_bom          # …mas o _loop captura e segue
    eventos = sistema.tick(cena(), 1.0)      # o próximo tick funciona normal.
    assert isinstance(eventos, list)


def test_salvar_respeita_o_caminho_injetado(sistema, tmp_path):
    """É guarda-vidas. salvar() nunca pode escrever no config.yaml do projeto."""
    from app.config import ARQUIVO_CONFIG

    antes = ARQUIVO_CONFIG.read_text(encoding="utf-8") if ARQUIVO_CONFIG.exists() else None
    sistema.marcar_objeto(OBJETO, cena(), persistir=True)
    sistema.nomear_objeto("chaveiro")

    assert (tmp_path / "config.yaml").exists()
    depois = ARQUIVO_CONFIG.read_text(encoding="utf-8") if ARQUIVO_CONFIG.exists() else None
    assert depois == antes


def test_limpar_historico_preserva_a_memoria_de_objetos(sistema):
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.nomear_objeto("chaves")
    sistema.tick(cena(), 0.0)

    sistema.armazenamento.limpar_historico()
    assert sistema.armazenamento.listar() == []
    assert [o["nome"] for o in sistema.memoria.listar()] == ["chaves"]


# ------------------------------------------- quantas pessoas o dossiê acusa
def suspeito(pid, uid=None, dist=0.1, dur=1.0, snap=None, presente=False):
    return {
        "pessoa_id": pid, "pessoa_uid": uid, "dist_minima": dist,
        "duracao_s": dur, "snapshot": snap, "presente": presente,
        "hora": "10:00:00", "quem": "Pessoa",
    }


def test_dossie_nao_conta_a_mesma_pessoa_tres_vezes():
    """Era o erro mais grave que este relatório podia cometer. Um furto com
    UMA pessoa em cena saía no log como
    `FURTO registrado (...): 3 pessoa(s) na área`, porque a mesma pessoa
    entrava pela aproximação aberta e por duas fechadas."""
    unidos = _unir_suspeitos([
        suspeito(3, uid=7, dist=0.02, dur=2.0, presente=True),
        suspeito(9, uid=7, dist=0.30, dur=1.0),
        suspeito(14, uid=7, dist=0.50, dur=0.5),
    ])
    assert len(unidos) == 1
    assert unidos[0]["dist_minima"] == 0.02      # fica o registro mais próximo
    assert unidos[0]["duracao_s"] == 3.5         # somando o tempo total
    assert unidos[0]["presente"] is True


def test_duas_pessoas_de_verdade_continuam_duas():
    unidos = _unir_suspeitos([suspeito(1, uid=7), suspeito(2, uid=8)])
    assert len(unidos) == 2


def test_sem_uid_a_uniao_cai_na_trilha():
    """Bancos antigos e trilhas sem identidade ainda precisam ser unidos pelo
    que houver. A contagem nunca pode inflar por falta de uid."""
    unidos = _unir_suspeitos([suspeito(5), suspeito(5), suspeito(6)])
    assert len(unidos) == 2


def test_uniao_preserva_a_foto_de_quem_nao_tinha():
    unidos = _unir_suspeitos([
        suspeito(1, uid=7, dist=0.02, snap=None),
        suspeito(2, uid=7, dist=0.40, snap="rosto.jpg"),
    ])
    assert unidos[0]["snapshot"] == "rosto.jpg"


# ------------------------------ o dossiê tem que enxergar quem está na cena
# Fica fora da zona de atenção. É a caixa do TORSO de quem estica o braço
# para pegar o objeto. Foi exatamente esta a geometria de um furto real.
NA_CENA_LONGE = Retangulo(0.03, 0.30, 0.14, 0.55)


def test_dossie_acusa_quem_estava_na_cena_mesmo_sem_tocar_a_zona(sistema):
    """Foi o pior defeito que este relatório já teve. Dizia 'ninguém foi
    detectado na área' e exibia logo acima duas fotos com o ladrão."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.detector.pessoas = [NA_CENA_LONGE]
    for t in (0.0, 0.5, 1.0, 2.0, 3.0):
        sistema.tick(cena(), t)

    # ninguém chegou a sobrepor a zona e antes isso esvaziava o dossiê.
    assert sistema.registrador.abertas() == []

    sistema.estado_tracker["vivo"] = False
    for t in (4.0, 5.0, 6.0, 9.0, 10.0):
        sistema.tick(cena(com_objeto=False), t)
    assert sistema.guardiao.estado is Estado.VIOLADO

    furto = sistema.armazenamento.furto_em_aberto()
    (s,) = furto["suspeitos"]
    assert s["presente"] is True          # estava na cena no instante do furto
    assert s["snapshot"]                  # com a foto dele, não uma caixa vazia
    assert s["dist_minima"] < 1.0         # e a distância medida


def test_o_quadro_limpo_nao_e_contaminado_pela_anotacao(sistema):
    """`_anotar` desenha in-place. Se receber o quadro original em vez de uma
    cópia os cantos em 'L' e as etiquetas entram nas assinaturas de
    aparência do objeto e da roupa das pessoas. O sistema passa a medir o
    próprio desenho. A falha é silenciosa, nada quebra e tudo piora."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.detector.pessoas = [PERTO]
    entrada = cena()
    intocado = entrada.copy()

    sistema.tick(entrada, 0.0)

    assert np.array_equal(entrada, intocado), (
        "o tick desenhou no quadro que serve de fonte para as assinaturas"
    )
    assert np.array_equal(sistema._ultimo_frame, intocado)


def test_dossie_real_nao_lista_a_mesma_pessoa_duas_vezes(sistema):
    """`_unir_suspeitos` tinha teste próprio e nada garantia que ele fosse
    CHAMADO no caminho do furto. Era a função certa desligada da fiação.
    Aqui a mesma pessoa chega pela aproximação e pela presença em cena."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.detector.pessoas = [PERTO]
    for t in (0.0, 0.5, 1.0, 2.0):
        sistema.tick(cena(), t)
    assert sistema.registrador.abertas()                  # veio pela zona
    assert sistema.registrador.presencas(2.0, 120.0)      # e pela cena

    sistema.estado_tracker["vivo"] = False
    for t in (3.0, 4.0, 5.0, 8.0, 9.0):
        sistema.tick(cena(com_objeto=False), t)
    assert sistema.guardiao.estado is Estado.VIOLADO

    suspeitos = sistema.armazenamento.furto_em_aberto()["suspeitos"]
    assert len(suspeitos) == 1, (
        f"uma pessoa em cena virou {len(suspeitos)} suspeitos no dossiê"
    )


def test_suspeito_presente_nao_e_rotulado_como_tendo_saido(sistema):
    """Dizia 'saiu antes' com a pessoa na frente da câmera. A aproximação
    tinha fechado 1,5 s antes do furto ser confirmado e o rótulo seguia a
    aproximação em vez de seguir a cena."""
    sistema.marcar_objeto(OBJETO, cena(), persistir=False)
    sistema.detector.pessoas = [PERTO]
    for t in (0.0, 0.5, 1.0):
        sistema.tick(cena(), t)

    sistema.estado_tracker["vivo"] = False
    for t in (2.0, 3.0, 4.0, 5.0, 8.0, 9.0):
        sistema.tick(cena(com_objeto=False), t)   # ele continua ali.
    assert sistema.guardiao.estado is Estado.VIOLADO

    furto = sistema.armazenamento.furto_em_aberto()
    assert any(s["presente"] for s in furto["suspeitos"])
