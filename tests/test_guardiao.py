"""Testes da máquina de estados do guardião com relógio falso.

Cobrem exatamente os cenários difíceis.
- pessoa que só passa reto NÃO gera alerta (dwell time).
- pessoa que fica rondando escala ATENÇÃO → CRÍTICO.
- pessoa NA FRENTE do objeto (oclusão) não vira falso "objeto sumiu".
- objeto realmente removido gera VIOLADO e a volta gera RESTAURADO.
"""
import numpy as np
import pytest

from app.geometria import Retangulo
from app.guardiao import ConfigGuardiao, Estado, Guardiao

OBJETO = Retangulo(0.45, 0.45, 0.10, 0.10)
LONGE = Retangulo(0.02, 0.02, 0.05, 0.20)          # canto oposto do frame
NA_ATENCAO = Retangulo(0.30, 0.45, 0.06, 0.25)     # dentro da zona de atenção
NA_CRITICA = Retangulo(0.41, 0.45, 0.06, 0.25)     # colado no objeto
SOBRE_OBJETO = Retangulo(0.44, 0.40, 0.12, 0.30)   # oclusão total


def frame_com_quadrado(claro: bool = True) -> np.ndarray:
    """Frame sintético de fundo escuro com (ou sem) um quadrado claro no centro."""
    f = np.full((200, 200, 3), 30, dtype=np.uint8)
    if claro:
        f[90:110, 90:110] = 220  # "objeto" dentro do retângulo protegido
    return f


@pytest.fixture()
def guardiao() -> Guardiao:
    g = Guardiao(ConfigGuardiao(tempo_atencao_s=1.5, tempo_critico_s=5.0, frames_ausencia=3))
    g.definir_objeto(OBJETO, frame_com_quadrado(claro=True))
    return g


def test_pessoa_passando_reto_nao_alerta(guardiao):
    """Menos de 1,5s na zona → nenhum evento (evita alarme falso de passagem)."""
    frame = frame_com_quadrado()
    eventos = guardiao.avaliar(frame, [NA_ATENCAO], agora=0.0)
    eventos += guardiao.avaliar(frame, [NA_ATENCAO], agora=1.0)
    eventos += guardiao.avaliar(frame, [LONGE], agora=1.2)  # já foi embora.
    assert eventos == []
    assert guardiao.estado is Estado.MONITORANDO


def test_permanencia_gera_atencao_depois_critico(guardiao):
    frame = frame_com_quadrado()
    guardiao.avaliar(frame, [NA_ATENCAO], agora=0.0)
    ev1 = guardiao.avaliar(frame, [NA_ATENCAO], agora=2.0)   # >1,5s → ATENÇÃO
    assert guardiao.estado is Estado.ATENCAO
    assert ev1 and ev1[0].tipo == "atencao"

    ev2 = guardiao.avaliar(frame, [NA_ATENCAO], agora=6.0)   # >5s → CRÍTICO
    assert guardiao.estado is Estado.CRITICO
    assert ev2 and ev2[0].tipo == "critico"


def test_zona_critica_escala_direto(guardiao):
    frame = frame_com_quadrado()
    guardiao.avaliar(frame, [NA_CRITICA], agora=0.0)
    guardiao.avaliar(frame, [NA_CRITICA], agora=0.2)
    assert guardiao.estado is Estado.CRITICO  # alcance de braço não espera dwell.


def test_oclusao_nao_gera_falso_sumico(guardiao):
    """Pessoa na frente do objeto por muitos frames derruba a similaridade.
    Mesmo assim o guardião NÃO pode declarar o objeto removido."""
    frame_ocluso = frame_com_quadrado(claro=False)  # objeto invisível (tapado)
    for i in range(20):
        guardiao.avaliar(frame_ocluso, [SOBRE_OBJETO], agora=float(i) * 0.1)
    assert guardiao.estado is not Estado.VIOLADO
    assert guardiao._frames_ausente == 0  # nenhum frame de ausência contado.


def test_legado_detecta_furto_mesmo_com_pessoa_em_cena(guardiao):
    """O caminho legado roda sempre que o tracker está parado. Com `sobrepoe`
    como teste de oclusão a caixa de qualquer pessoa em cena congelava a
    contagem. Furto nenhum era detectado por esse caminho."""
    pessoa_ao_lado = Retangulo(0.60, 0.10, 0.35, 0.85)  # encosta, não cobre
    assert pessoa_ao_lado.sobrepoe(OBJETO.expandir(0.16))
    assert OBJETO.fracao_coberta_por(pessoa_ao_lado) < 0.55

    sem_objeto = frame_com_quadrado(claro=False)
    for i in range(6):
        guardiao.avaliar(sem_objeto, [pessoa_ao_lado], agora=10.0 + i * 0.1)
    assert guardiao.estado is Estado.VIOLADO


def test_furto_pelo_caminho_legado_tambem_trava(guardiao):
    """Sem rastreio (tracker parado ou indisponível) o furto é igualmente
    definitivo. Foi por aqui que o alerta se apagava sozinho."""
    sem_objeto = frame_com_quadrado(claro=False)
    for i in range(5):
        guardiao.avaliar(sem_objeto, [], agora=10.0 + i * 0.1)
    assert guardiao.estado is Estado.VIOLADO
    assert guardiao.violacao_confirmada

    # a cena "volta ao normal" e o alerta NÃO pode desaparecer sozinho.
    com_objeto = frame_com_quadrado(claro=True)
    eventos = guardiao.avaliar(com_objeto, [], agora=20.0)
    assert eventos == []
    assert guardiao.estado is Estado.VIOLADO


def test_remocao_real_gera_violado_e_so_o_usuario_reabre(guardiao):
    sem_objeto = frame_com_quadrado(claro=False)
    eventos: list = []
    for i in range(5):  # frames_ausencia=3 → confirma na 3ª checagem.
        eventos += guardiao.avaliar(sem_objeto, [], agora=10.0 + i * 0.1)
    assert guardiao.estado is Estado.VIOLADO
    assert any(e.tipo == "violado" for e in eventos)

    # a volta do objeto por si só não desfaz o alerta (ver o teste do legado).
    com_objeto = frame_com_quadrado(claro=True)
    assert guardiao.avaliar(com_objeto, [], agora=20.0) == []
    assert guardiao.estado is Estado.VIOLADO

    # marcar de novo é a intervenção que reabre a vigilância.
    guardiao.definir_objeto(OBJETO, com_objeto)
    assert guardiao.estado is Estado.MONITORANDO
    assert not guardiao.violacao_confirmada


def test_sem_objeto_definido_nunca_avalia():
    g = Guardiao(ConfigGuardiao())
    assert g.avaliar(frame_com_quadrado(), [NA_CRITICA], agora=0.0) == []


# =================== caminho novo com rastreamento do objeto ===================
from app.rastreador import (  # noqa: E402
    DiagnosticoRegiao,
    ResultadoRastreio,
    SituacaoRastreio,
)


def rastreio(situacao, caixa=OBJETO, sim=0.9, desloc=0.0,
             diag=DiagnosticoRegiao.INDEFINIDA, fundo=0.0):
    return ResultadoRastreio(
        caixa=caixa, situacao=situacao, similaridade=sim, deslocamento=desloc,
        diagnostico=diag, nota_fundo=fundo,
    )


def perdido(diag=DiagnosticoRegiao.INDEFINIDA, caixa=OBJETO):
    return rastreio(SituacaoRastreio.PERDIDO, caixa=caixa, sim=0.0, diag=diag)


@pytest.fixture()
def guardiao_rastreado() -> Guardiao:
    g = Guardiao(ConfigGuardiao(tempo_atencao_s=1.5, tempo_critico_s=5.0))
    g.definir_objeto(OBJETO, frame_com_quadrado(claro=True))
    return g


def test_movimento_gera_evento_e_nao_violado(guardiao_rastreado):
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    movida = Retangulo(0.55, 0.45, 0.10, 0.10)
    ev = g.avaliar(frame, [], 0.1,
                   rastreio(SituacaoRastreio.MOVENDO, caixa=movida, desloc=0.1))
    assert g.estado is Estado.MOVENDO
    assert ev and ev[0].tipo == "movimento"

    # a volta ao normal confirma estabilidade antes de ser anunciada.
    g.avaliar(frame, [], 1.0, rastreio(SituacaoRastreio.RASTREANDO, caixa=movida))
    assert g.estado is Estado.MOVENDO
    ev2 = g.avaliar(frame, [], 4.0, rastreio(SituacaoRastreio.RASTREANDO, caixa=movida))
    assert g.estado is Estado.MONITORANDO
    assert ev2 and ev2[0].tipo == "normalizado"


def test_zonas_acompanham_o_objeto(guardiao_rastreado):
    """A pessoa está longe da marcação ORIGINAL e perto da posição atual."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    movida = Retangulo(0.05, 0.45, 0.10, 0.10)      # objeto foi para a esquerda.
    pessoa_perto_da_nova = Retangulo(0.01, 0.45, 0.05, 0.25)
    g.avaliar(frame, [pessoa_perto_da_nova], 0.0,
              rastreio(SituacaoRastreio.RASTREANDO, caixa=movida))
    g.avaliar(frame, [pessoa_perto_da_nova], 0.2,
              rastreio(SituacaoRastreio.RASTREANDO, caixa=movida))
    assert g.estado is Estado.CRITICO  # zona crítica viajou com o objeto.


def test_movimento_com_pessoa_perto_escala_critico(guardiao_rastreado):
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    ev = g.avaliar(frame, [NA_ATENCAO], 0.0,
                   rastreio(SituacaoRastreio.MOVENDO, desloc=0.05))
    assert g.estado is Estado.CRITICO  # objeto sendo levado e não espera dwell.
    assert ev and ev[0].tipo == "critico"


def test_perda_vira_procurando_depois_violado(guardiao_rastreado):
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    ev = g.avaliar(frame, [], 1.0, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.estado is Estado.PROCURANDO
    assert ev and ev[0].tipo == "procurando"

    eventos = []
    for t in (2.0, 4.0, 8.0):  # carência de 6s esgota em t=8 (perdido desde t=1).
        eventos += g.avaliar(frame, [], t, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.estado is Estado.VIOLADO
    assert any(e.tipo == "violado" for e in eventos)


def test_pessoa_englobando_o_objeto_nao_atrasa_quando_a_mesa_aparece(guardiao_rastreado):
    """O caso relatado virou teste. A caixa que o detector desenha para alguém
    sentado ENGLOBA o objeto e a oclusão geométrica fica presa em True para
    sempre. Quando os pixels mostram a superfície de baixo o pixel tem de
    ganhar da caixa. Senão o furto cometido na frente da câmera é justamente
    o que nunca é detectado."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    corpo = Retangulo(0.05, 0.05, 0.90, 0.92)
    assert OBJETO.fracao_coberta_por(corpo) > 0.99

    g.avaliar(frame, [corpo], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.2, 0.3, 1.9):
        g.avaliar(frame, [corpo], t, perdido(DiagnosticoRegiao.FUNDO))
    assert g.estado is Estado.VIOLADO, "a mesa apareceu: não há por que esperar"


def test_regiao_virou_fundo_confirma_em_dois_segundos(guardiao_rastreado):
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.2, 0.3):
        g.avaliar(frame, [], t, perdido(DiagnosticoRegiao.FUNDO))
    assert g.estado is not Estado.VIOLADO      # ainda dentro da carência curta.
    g.avaliar(frame, [], 1.7, perdido(DiagnosticoRegiao.FUNDO))
    assert g.estado is Estado.VIOLADO


def test_regiao_obstruida_espera_a_carencia_longa(guardiao_rastreado):
    """Algo cobrindo o lugar do objeto é dúvida real e espera o prazo longo."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [SOBRE_OBJETO], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.2, 0.3, 3.0):
        g.avaliar(frame, [SOBRE_OBJETO], t, perdido(DiagnosticoRegiao.OBSTRUIDA))
    assert g.estado is not Estado.VIOLADO
    g.avaliar(frame, [SOBRE_OBJETO], 6.5, perdido(DiagnosticoRegiao.OBSTRUIDA))
    assert g.estado is Estado.VIOLADO


def test_mao_passando_na_frente_nao_gera_furto(guardiao_rastreado):
    """Passar a mão sobre o objeto obstrui por instantes e o objeto volta."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.3, 0.6, 0.9, 1.2):
        g.avaliar(frame, [SOBRE_OBJETO], t, perdido(DiagnosticoRegiao.OBSTRUIDA))
    g.avaliar(frame, [], 1.5, rastreio(SituacaoRastreio.REAQUIRIDO))
    assert g.estado is not Estado.VIOLADO
    assert not g.violacao_confirmada

    # e o relógio zerou. Uma nova perda recomeça a contagem do início.
    for t in (2.0, 2.1, 2.2):
        g.avaliar(frame, [], t, perdido(DiagnosticoRegiao.OBSTRUIDA))
    assert g.estado is not Estado.VIOLADO


def test_blip_de_um_frame_nao_arma_a_carencia(guardiao_rastreado):
    """O tracker pisca entre quadros e um único tick perdido não conta."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    t = 0.0
    for _ in range(20):
        g.avaliar(frame, [], t, perdido(DiagnosticoRegiao.FUNDO))
        t += 0.1
        g.avaliar(frame, [], t, rastreio(SituacaoRastreio.RASTREANDO))
        t += 0.1
    assert g.estado is not Estado.VIOLADO


def test_diagnostico_de_fundo_precisa_de_ticks_consecutivos(guardiao_rastreado):
    """Só a direção que ENCURTA o prazo precisa de prova. Um FUNDO isolado
    entre leituras obstruídas não pode engatar o caminho rápido."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.2, 0.3, 0.4, 1.8):
        diag = (DiagnosticoRegiao.FUNDO if int(t * 10) % 2 else DiagnosticoRegiao.OBSTRUIDA)
        g.avaliar(frame, [], t, perdido(diag))
    assert g.estado is not Estado.VIOLADO


def test_fim_da_oclusao_curta_antecipa_a_confirmacao(guardiao_rastreado):
    """Encostou, pegou e saiu. Quando a oclusão acaba e o objeto não volta
    não há mais motivo para esperar o prazo cheio."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [SOBRE_OBJETO], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.2, 0.3):
        g.avaliar(frame, [SOBRE_OBJETO], t, perdido(DiagnosticoRegiao.OBSTRUIDA))
    g.avaliar(frame, [], 0.5, perdido(DiagnosticoRegiao.OBSTRUIDA))  # ela saiu.
    assert g.estado is not Estado.VIOLADO
    g.avaliar(frame, [], 1.4, perdido(DiagnosticoRegiao.OBSTRUIDA))
    assert g.estado is not Estado.VIOLADO
    g.avaliar(frame, [], 2.1, perdido(DiagnosticoRegiao.OBSTRUIDA))
    assert g.estado is Estado.VIOLADO


def test_objeto_parecido_com_a_mesa_usa_a_carencia_media(guardiao_rastreado):
    """O objeto fica indistinguível da superfície e ninguém está cobrindo.
    Aí vale o prazo intermediário e nunca o caminho rápido."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.2, 0.3, 1.6):
        g.avaliar(frame, [], t, perdido(DiagnosticoRegiao.INDEFINIDA))
    assert g.estado is not Estado.VIOLADO
    g.avaliar(frame, [], 3.1, perdido(DiagnosticoRegiao.INDEFINIDA))
    assert g.estado is Estado.VIOLADO


def test_pessoa_ao_lado_nao_conta_como_oclusao(guardiao_rastreado):
    """A caixa do YOLO para uma pessoa cobre meio quadro e encosta em tudo.
    Se qualquer toque congelasse a contagem o furto nunca seria detectado.
    Quem leva o objeto está sempre na cena."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    # pessoa alta e larga ao lado, encostando só na borda do objeto.
    pessoa = Retangulo(0.53, 0.10, 0.40, 0.85)
    assert pessoa.sobrepoe(OBJETO)          # as caixas se tocam...
    assert OBJETO.fracao_coberta_por(pessoa) < 0.6   # ...mas não a cobrem

    g.avaliar(frame, [pessoa], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (1.0, 3.0, 6.0, 9.0):
        g.avaliar(frame, [pessoa], t, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.estado is Estado.VIOLADO


def test_oclusao_prolongada_acaba_confirmando_o_furto(guardiao_rastreado):
    """Alguém parado exatamente em cima do objeto adia a decisão. Não adia
    para sempre e passado o teto o sistema assume o pior."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [SOBRE_OBJETO], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    g.avaliar(frame, [SOBRE_OBJETO], 5.0, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.estado is not Estado.VIOLADO   # ainda em dúvida e pode ser oclusão.

    for t in (10.0, 20.0, 30.0, 40.0):
        g.avaliar(frame, [SOBRE_OBJETO], t, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.estado is Estado.VIOLADO


def test_oclusao_adia_mas_nao_congela_a_confirmacao(guardiao_rastreado):
    """Pessoa cobrindo o objeto compra tempo e não compra impunidade. A
    espera é generosa (prazo coberto) e finita."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (0.1, 0.2, 0.3, 3.0):
        g.avaliar(frame, [SOBRE_OBJETO], t, perdido(DiagnosticoRegiao.OBSTRUIDA))
    assert g.estado is not Estado.VIOLADO      # ainda dentro do prazo coberto.

    g.avaliar(frame, [SOBRE_OBJETO], 7.5, perdido(DiagnosticoRegiao.OBSTRUIDA))
    assert g.estado is Estado.VIOLADO


def test_reaquisicao_durante_a_carencia_restaura(guardiao_rastreado):
    """Perda breve (mão na frente ou tracker escorregando) se recupera
    sozinha e isso acontece ANTES do furto ser confirmado."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    g.avaliar(frame, [], 1.0, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.estado is Estado.PROCURANDO

    g.avaliar(frame, [], 3.0, rastreio(SituacaoRastreio.REAQUIRIDO))
    ev = g.avaliar(frame, [], 6.0, rastreio(SituacaoRastreio.RASTREANDO))
    assert g.estado is Estado.MONITORANDO
    assert ev and ev[0].tipo == "normalizado"
    assert not g.violacao_confirmada


def test_furto_confirmado_e_terminal(guardiao_rastreado):
    """Este é o ponto crítico. Depois do furto confirmado o sistema NÃO pode
    voltar ao normal sozinho. O rastreador grudando em outro objeto parecido
    na mesma posição não desfaz um furto."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    for t in (1.0, 8.0, 9.0):
        g.avaliar(frame, [], t, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.estado is Estado.VIOLADO
    assert g.violacao_confirmada

    # o rastreador "reencontra" algo e o alerta de furto continua de pé.
    ev = g.avaliar(frame, [], 10.0, rastreio(SituacaoRastreio.REAQUIRIDO))
    assert g.estado is Estado.VIOLADO
    assert ev == []

    # nem pessoas na cena tiram o sistema do estado de furto.
    ev = g.avaliar(frame, [NA_CRITICA], 12.0, rastreio(SituacaoRastreio.RASTREANDO))
    assert g.estado is Estado.VIOLADO
    assert ev == []


def test_estado_nao_oscila_com_deteccao_intermitente(guardiao_rastreado):
    """O YOLO falha em frames isolados e o tracker pisca. Sem histerese o
    estado pula a cada tick e inunda o log (e o Telegram) de eventos."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [NA_CRITICA], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    assert g.estado is Estado.CRITICO

    # a pessoa "some" por um frame e volta. Nada deve ser emitido.
    eventos = g.avaliar(frame, [], 0.1, rastreio(SituacaoRastreio.PERDIDO))
    eventos += g.avaliar(frame, [NA_CRITICA], 0.2, rastreio(SituacaoRastreio.RASTREANDO))
    eventos += g.avaliar(frame, [], 0.3, rastreio(SituacaoRastreio.PERDIDO))
    eventos += g.avaliar(frame, [NA_CRITICA], 0.4, rastreio(SituacaoRastreio.RASTREANDO))
    assert eventos == []
    assert g.estado is Estado.CRITICO


def test_desescalada_acontece_quando_a_cena_estabiliza(guardiao_rastreado):
    """A histerese atrasa a queda e não chega a impedir."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    g.avaliar(frame, [NA_CRITICA], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    assert g.estado is Estado.CRITICO

    g.avaliar(frame, [], 1.0, rastreio(SituacaoRastreio.RASTREANDO))
    ev = g.avaliar(frame, [], 4.0, rastreio(SituacaoRastreio.RASTREANDO))
    assert g.estado is Estado.MONITORANDO
    assert ev and ev[0].tipo == "normalizado"


def test_escalada_e_sempre_imediata(guardiao_rastreado):
    """Subir de gravidade nunca espera. Segurança não pode ter atraso."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    ev = g.avaliar(frame, [NA_CRITICA], 0.0, rastreio(SituacaoRastreio.RASTREANDO))
    assert g.estado is Estado.CRITICO
    assert ev and ev[0].tipo == "critico"


def test_marcar_novo_objeto_encerra_o_alerta_de_furto(guardiao_rastreado):
    """Só a intervenção do usuário (marcar de novo) tira do estado de furto."""
    g = guardiao_rastreado
    frame = frame_com_quadrado()
    for t in (0.0, 1.0, 8.0, 9.0):
        g.avaliar(frame, [], t, rastreio(SituacaoRastreio.PERDIDO, sim=0.0))
    assert g.violacao_confirmada

    g.definir_objeto(OBJETO, frame)
    assert not g.violacao_confirmada
    assert g.estado is Estado.MONITORANDO
