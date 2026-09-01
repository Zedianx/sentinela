"""Testes do registrador temporal de aproximações."""
from app.geometria import Retangulo
from app.identidades import PessoaRastreada
from app.registrador import RegistradorTemporal

OBJETO = Retangulo(0.45, 0.45, 0.10, 0.10)
ZONA_CRITICA = OBJETO.expandir(0.06)
ZONA_ATENCAO = OBJETO.expandir(0.16)

NA_ATENCAO = PessoaRastreada(1, Retangulo(0.30, 0.45, 0.06, 0.25))
NA_CRITICA = PessoaRastreada(1, Retangulo(0.41, 0.45, 0.06, 0.25))
LONGE = PessoaRastreada(1, Retangulo(0.02, 0.02, 0.05, 0.20))


def tick(reg, pessoas, agora, jpeg=None):
    return reg.tick(pessoas, ZONA_ATENCAO, ZONA_CRITICA, OBJETO, agora, jpeg)


def test_aproximacao_abre_fecha_e_mede_duracao():
    reg = RegistradorTemporal(ttl_saida_s=1.0)
    assert tick(reg, [NA_ATENCAO], 0.0) == []
    assert len(reg.abertas()) == 1
    tick(reg, [NA_ATENCAO], 3.0)
    tick(reg, [LONGE], 3.5)                    # saiu da zona
    fechadas = tick(reg, [LONGE], 5.0)         # ttl vencido → encerra
    assert len(fechadas) == 1
    ap = fechadas[0]
    assert ap.pessoa_id == 1
    assert ap.ts_entrada == 0.0 and ap.ts_saida == 3.0
    assert abs(ap.duracao_s - 3.0) < 1e-9
    assert reg.abertas() == []


def test_zona_maxima_e_distancia_minima():
    reg = RegistradorTemporal(ttl_saida_s=1.0)
    tick(reg, [NA_ATENCAO], 0.0, jpeg=b"longe")
    tick(reg, [NA_CRITICA], 1.0, jpeg=b"perto")   # chegou mais perto
    fechadas = tick(reg, [], 10.0)
    ap = fechadas[0]
    assert ap.zona_maxima == "critica"
    assert ap.snapshot_jpeg == b"perto"           # foto do momento mais próximo
    assert ap.dist_minima == 0.0                  # encostou na zona do objeto


def test_pessoa_que_pisca_nao_duplica_aproximacao():
    """Detecção que falha por 1 tick não deve encerrar e reabrir o registro."""
    reg = RegistradorTemporal(ttl_saida_s=2.0)
    tick(reg, [NA_ATENCAO], 0.0)
    tick(reg, [], 0.5)                # sumiu por 1 tick (falha do detector)
    tick(reg, [NA_ATENCAO], 1.0)      # voltou dentro do ttl
    assert len(reg.abertas()) == 1
    fechadas = tick(reg, [], 10.0)
    assert len(fechadas) == 1


def test_ttl_de_saida_nao_passa_do_ttl_da_trilha():
    """INVARIANTE. A aproximação não pode demorar mais para fechar do que a
    trilha para morrer. Senão a mesma pessoa voltaria com ID novo e abriria
    uma segunda aproximação. Por um instante haveria duas abertas para uma
    pessoa só. Foi assim que um dossiê acusou '3 pessoas' havendo uma."""
    from app.identidades import RastreadorPessoas

    assert RegistradorTemporal().ttl_saida_s <= RastreadorPessoas().ttl_s


def test_aproximacao_relampago_e_distante_nao_guarda_foto():
    """Quem roçou a borda da zona em 0,2 s rende um borrão. É alguém que
    passou longe. O fato fica registrado e o JPEG só enche o disco."""
    reg = RegistradorTemporal(ttl_saida_s=1.0, duracao_minima_foto_s=0.5)
    tick(reg, [NA_ATENCAO], 0.0, jpeg=b"borrao")
    tick(reg, [NA_ATENCAO], 0.2, jpeg=b"borrao")
    (ap,) = tick(reg, [], 5.0)
    assert ap.dist_minima > 0.08
    assert ap.snapshot_jpeg is None
    assert ap.ts_entrada == 0.0        # o fato continua no banco


def test_aproximacao_relampago_mas_colada_guarda_a_foto():
    """Uma regressão estragou um dossiê real. O ladrão gerou uma aproximação
    de 0,0 s a 0,026 do objeto. A regra de duração jogou fora exatamente a
    foto dele. E o dossiê saiu com a miniatura vazia."""
    reg = RegistradorTemporal(ttl_saida_s=1.0, duracao_minima_foto_s=0.5)
    tick(reg, [NA_CRITICA], 0.0, jpeg=b"o ladrao")
    (ap,) = tick(reg, [], 5.0)
    assert ap.duracao_s == 0.0          # um único tick na zona
    assert ap.snapshot_jpeg == b"o ladrao"


def test_aproximacao_demorada_guarda_a_foto():
    reg = RegistradorTemporal(ttl_saida_s=1.0, duracao_minima_foto_s=0.5)
    tick(reg, [NA_CRITICA], 0.0, jpeg=b"foto")
    tick(reg, [NA_CRITICA], 3.0, jpeg=b"foto")
    (ap,) = tick(reg, [], 10.0)
    assert ap.snapshot_jpeg == b"foto"


def test_recorte_substitui_o_quadro_inteiro():
    """A foto do suspeito tem que mostrar o suspeito e não a sala. O recorte
    pesa ~20× menos e é o que serve de prova."""
    reg = RegistradorTemporal(ttl_saida_s=1.0)
    reg.tick([NA_CRITICA], ZONA_ATENCAO, ZONA_CRITICA, OBJETO, 0.0,
             b"sala inteira", recorte=lambda p: b"so a pessoa")
    reg.tick([NA_CRITICA], ZONA_ATENCAO, ZONA_CRITICA, OBJETO, 3.0,
             b"sala inteira", recorte=lambda p: b"so a pessoa")
    (ap,) = reg.tick([], ZONA_ATENCAO, ZONA_CRITICA, OBJETO, 10.0)
    assert ap.snapshot_jpeg == b"so a pessoa"


# ------------------------------------------- quem estava na cena (dossiê)
def test_pessoa_fora_da_zona_ainda_e_registrada_como_presente():
    """Este buraco esvaziou um dossiê real. A zona é pequena e a caixa do YOLO
    envolve o TORSO. Quem estica o braço para pegar o objeto pode nunca
    sobrepor a zona. O sistema dizia 'ninguém foi detectado na área'. E o
    ladrão estava visível nas duas fotos que ele mesmo exibia."""
    reg = RegistradorTemporal()
    tick(reg, [LONGE], 0.0)
    assert reg.abertas() == []                       # nunca tocou a zona
    (pr,) = reg.presencas(agora=0.0, janela=120.0)
    assert pr.pessoa_id == LONGE.id
    assert pr.dist_minima < 1.0                      # mediu a distância mesmo assim


def test_presenca_guarda_o_recorte_do_momento_mais_proximo():
    reg = RegistradorTemporal()
    reg.tick([LONGE], ZONA_ATENCAO, ZONA_CRITICA, OBJETO, 0.0,
             recorte=lambda p: b"longe")
    reg.tick([NA_ATENCAO], ZONA_ATENCAO, ZONA_CRITICA, OBJETO, 1.0,
             recorte=lambda p: b"perto")
    (pr,) = reg.presencas(agora=1.0, janela=120.0)
    assert pr.snapshot_jpeg == b"perto"


def test_presencas_saem_ordenadas_da_mais_proxima():
    reg = RegistradorTemporal()
    outra = PessoaRastreada(2, Retangulo(0.02, 0.02, 0.05, 0.20))
    tick(reg, [NA_CRITICA, outra], 0.0)
    assert [p.pessoa_id for p in reg.presencas(0.0, 120.0)] == [1, 2]


def test_presenca_antiga_e_esquecida():
    """Quem passou por ali há 10 minutos não é suspeito do furto de agora."""
    reg = RegistradorTemporal(memoria_presenca_s=60.0)
    tick(reg, [NA_ATENCAO], 0.0)
    tick(reg, [], 600.0)
    assert reg.presencas(600.0, 120.0) == []


def test_uid_da_pessoa_e_gravado_na_aproximacao():
    """`pessoa_id` é a trilha e não sobrevive a um restart. Quem identifica a
    pessoa no banco e no dossiê é o uid."""
    reg = RegistradorTemporal(ttl_saida_s=1.0)
    reg.tick([NA_ATENCAO], ZONA_ATENCAO, ZONA_CRITICA, OBJETO, 0.0, uids={1: 42})
    (ap,) = reg.tick([], ZONA_ATENCAO, ZONA_CRITICA, OBJETO, 10.0)
    assert ap.pessoa_uid == 42
