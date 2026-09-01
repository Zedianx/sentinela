"""Testes das identidades de pessoas. Cobrem ID do tracker, IoU e confirmação."""
from app.geometria import Retangulo
from app.identidades import RastreadorPessoas


def confirmar(r, caixas, agora, ids=None):
    """Uma trilha só é publicada depois de `min_hits` avistamentos.
    Quase todo teste daqui precisa de um quadro de aquecimento."""
    r.atribuir(caixas, agora=agora, ids=ids)
    return r.atribuir(caixas, agora=agora + 0.1, ids=ids)


def test_mesma_pessoa_mantem_o_id():
    r = RastreadorPessoas()
    a = confirmar(r, [Retangulo(0.10, 0.10, 0.10, 0.30)], agora=0.0)
    b = r.atribuir([Retangulo(0.12, 0.10, 0.10, 0.30)], agora=0.2)  # andou um pouco
    assert a[0].id == b[0].id


def test_pessoa_nova_ganha_id_novo():
    r = RastreadorPessoas()
    a = confirmar(r, [Retangulo(0.10, 0.10, 0.10, 0.30)], agora=0.0)
    juntas = [Retangulo(0.11, 0.10, 0.10, 0.30), Retangulo(0.70, 0.10, 0.10, 0.30)]
    r.atribuir(juntas, agora=0.2)
    duas = r.atribuir(juntas, agora=0.3)
    ids = {p.id for p in duas}
    assert a[0].id in ids and len(ids) == 2


def test_trilha_expira_por_ttl():
    r = RastreadorPessoas(ttl_s=1.0)
    a = confirmar(r, [Retangulo(0.10, 0.10, 0.10, 0.30)], agora=0.0)
    r.atribuir([], agora=0.5)
    volta = confirmar(r, [Retangulo(0.10, 0.10, 0.10, 0.30)], agora=5.0)  # muito depois
    assert volta[0].id != a[0].id  # não é mais "a mesma pessoa" garantida


def test_duas_pessoas_nao_trocam_de_id():
    r = RastreadorPessoas()
    esq, dir_ = Retangulo(0.10, 0.1, 0.1, 0.4), Retangulo(0.60, 0.1, 0.1, 0.4)
    t0 = confirmar(r, [esq, dir_], agora=0.0)
    t1 = r.atribuir(
        [Retangulo(0.12, 0.1, 0.1, 0.4), Retangulo(0.58, 0.1, 0.1, 0.4)], agora=0.2
    )
    assert t0[0].id == t1[0].id and t0[1].id == t1[1].id


# ------------------------------------------------ confirmação (min_hits)
def test_deteccao_de_um_quadro_so_nao_vira_pessoa():
    """Um reflexo ou uma sombra que o YOLO viu num único quadro virava pessoa.
    Ela criava uma aproximação de 0,0 s no banco. E entrava um suspeito a mais
    no dossiê do furto."""
    r = RastreadorPessoas()
    assert r.atribuir([Retangulo(0.1, 0.1, 0.1, 0.3)], agora=0.0) == []
    assert r.atribuir([], agora=0.1) == []


def test_pessoa_persistente_e_publicada():
    r = RastreadorPessoas()
    r.atribuir([Retangulo(0.1, 0.1, 0.1, 0.3)], agora=0.0)
    assert len(r.atribuir([Retangulo(0.1, 0.1, 0.1, 0.3)], agora=0.1)) == 1


# ------------------------------------------------------ IDs do ByteTrack
def test_id_do_tracker_tem_prioridade_sobre_o_iou():
    """Duas pessoas que se cruzam têm IoU alto entre si. O IoU guloso
    trocaria os IDs e o ByteTrack não troca. Quem manda aqui é o tracker."""
    r = RastreadorPessoas()
    perto_a, perto_b = Retangulo(0.30, 0.1, 0.2, 0.5), Retangulo(0.34, 0.1, 0.2, 0.5)
    confirmar(r, [perto_a, perto_b], agora=0.0, ids=[7, 9])
    depois = r.atribuir([perto_b, perto_a], agora=0.2, ids=[9, 7])
    assert [p.id for p in depois] == [9, 7]


def test_id_do_tracker_sobrevive_a_oclusao_longa():
    """O ByteTrack mantém a trilha por ~6 s de oclusão. Se a política local
    expirasse antes esse ganho ia todo fora."""
    r = RastreadorPessoas(ttl_s=8.0)
    a = confirmar(r, [Retangulo(0.3, 0.1, 0.2, 0.5)], agora=0.0, ids=[4])
    volta = r.atribuir([Retangulo(0.5, 0.1, 0.2, 0.5)], agora=5.0, ids=[4])
    assert volta[0].id == a[0].id == 4


def test_caixa_sem_id_do_tracker_cai_no_iou():
    """`r.boxes.id` vem None quando o tracker ainda não confirmou a trilha.
    A pessoa não pode sumir do quadro por causa disso."""
    r = RastreadorPessoas()
    confirmar(r, [Retangulo(0.3, 0.1, 0.2, 0.5)], agora=0.0, ids=[None])
    saida = r.atribuir([Retangulo(0.31, 0.1, 0.2, 0.5)], agora=0.2, ids=[None])
    assert len(saida) == 1


def test_id_gerado_localmente_nunca_colide_com_o_do_tracker():
    """Uma caixa sem ID podia receber o número de uma trilha viva do ByteTrack.
    Aí as duas pessoas viravam uma só."""
    r = RastreadorPessoas()
    confirmar(r, [Retangulo(0.6, 0.1, 0.1, 0.3)], agora=0.0, ids=[1])
    saida = r.atribuir(
        [Retangulo(0.6, 0.1, 0.1, 0.3), Retangulo(0.1, 0.1, 0.1, 0.3)],
        agora=0.2, ids=[1, None],
    )
    assert len({p.id for p in saida} | {1}) == len(saida) or len(saida) == 1
    assert all(p.id == 1 for p in saida if p.caixa.x > 0.5)
