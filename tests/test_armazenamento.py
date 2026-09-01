"""Testes do armazenamento. Aqui entram as tabelas novas de aproximações e estados."""
import numpy as np
import pytest

from app.armazenamento import Armazenamento


@pytest.fixture()
def arm(tmp_path):
    return Armazenamento(tmp_path / "teste.db", tmp_path / "snaps")


def test_aproximacao_persistida_com_snapshot(arm, tmp_path):
    arm.salvar_aproximacao(
        pessoa_id=7, ts_entrada=100.0, ts_saida=104.5,
        zona_maxima="critica", dist_minima=0.02, foto_jpg=b"jpegfake",
    )
    lista = arm.listar_aproximacoes()
    assert len(lista) == 1
    ap = lista[0]
    assert ap["pessoa_id"] == 7
    assert ap["duracao_s"] == 4.5
    assert ap["zona_maxima"] == "critica"
    assert (tmp_path / "snaps" / ap["snapshot"]).read_bytes() == b"jpegfake"


def test_aproximacao_com_numpy_float32_nao_vira_blob(arm):
    """Regressão antiga. dist_minima numpy.float32 era gravada como BLOB de
    4 bytes. Aí o round() da listagem explodia com TypeError."""
    arm.salvar_aproximacao(
        pessoa_id=1, ts_entrada=10.0, ts_saida=12.0,
        zona_maxima="atencao", dist_minima=np.float32(0.125),
    )
    ap = arm.listar_aproximacoes()[0]
    assert ap["dist_minima"] == 0.125
    assert type(ap["dist_minima"]) is float


def test_registrar_estado_fecha_o_vigente(arm):
    arm.registrar_estado("MONITORANDO", "celular", 0.0)
    arm.registrar_estado("VIOLADO", "celular", 50.0)
    arm.registrar_estado("MONITORANDO", "celular", 80.0)
    resumo = arm.resumo(desde_ts=0.0, agora=100.0)
    assert resumo["saidas"] == 1
    assert resumo["retornos"] == 1
    assert resumo["seguro_desde"] == 80.0   # desde o fim da última violação
    # 30s violado em 100s de janela → 70% seguro
    assert abs(resumo["tempo_seguro_pct"] - 70.0) < 0.2


def test_resumo_conta_aproximacoes(arm):
    arm.salvar_aproximacao(1, 10.0, 14.0, "atencao", 0.10)
    arm.salvar_aproximacao(2, 20.0, 26.0, "critica", 0.01)
    resumo = arm.resumo(desde_ts=0.0, agora=100.0)
    assert resumo["aproximacoes"] == 2
    assert abs(resumo["duracao_media_aprox_s"] - 5.0) < 1e-6


def test_sem_historico_resumo_nao_quebra(arm):
    resumo = arm.resumo(desde_ts=0.0, agora=10.0)
    assert resumo["tempo_seguro_pct"] == 100.0
    assert resumo["saidas"] == 0


# ---------------------------------------------------------------- furtos
def test_furto_guarda_dossie_com_fotos_e_suspeitos(arm, tmp_path):
    suspeitos = [{"pessoa_id": 3, "hora": "14:02:11", "dist_minima": 0.01,
                  "snapshot": "x.jpg"}]
    arm.salvar_furto(1000.0, "celular", b"antesjpg", b"momentojpg", suspeitos)
    furto = arm.furto_em_aberto()
    assert furto["rotulo"] == "celular"
    assert furto["suspeitos"][0]["pessoa_id"] == 3
    assert (tmp_path / "snaps" / furto["foto_antes"]).read_bytes() == b"antesjpg"
    assert (tmp_path / "snaps" / furto["foto_momento"]).read_bytes() == b"momentojpg"


def test_furto_dispensado_sai_de_aberto(arm):
    arm.salvar_furto(1000.0, "celular", None, None, [])
    assert arm.furto_em_aberto() is not None
    arm.dispensar_furtos()
    assert arm.furto_em_aberto() is None


def test_sem_furto_retorna_none(arm):
    assert arm.furto_em_aberto() is None


# ---------------------------------------------------------------- limpeza
def test_limpar_historico_apaga_tudo_e_os_snapshots(arm, tmp_path):
    from app.guardiao import Evento

    arm.salvar(Evento("critico", "alguém chegou perto", 10.0), b"foto")
    arm.salvar_aproximacao(1, 10.0, 12.0, "critica", 0.0, b"foto2")
    arm.registrar_estado("MONITORANDO", "celular", 5.0)
    arm.salvar_furto(20.0, "celular", b"a", b"b", [])
    assert list((tmp_path / "snaps").glob("*.jpg"))

    resumo = arm.limpar_historico()
    assert resumo["eventos"] == 1 and resumo["aproximacoes"] == 1
    assert resumo["furtos"] == 1 and resumo["snapshots"] >= 4
    assert arm.listar() == []
    assert arm.listar_aproximacoes() == []
    assert arm.furto_em_aberto() is None
    assert list((tmp_path / "snaps").glob("*.jpg")) == []


def test_snapshots_do_mesmo_instante_nao_colidem(arm, tmp_path):
    """Dois suspeitos registrados no mesmo tick tinham o mesmo timestamp.
    A segunda foto sobrescrevia a primeira e a evidência do furto sumia."""
    a = arm.gravar_snapshot(b"pessoa-um", "suspeito", 1000.0)
    b = arm.gravar_snapshot(b"pessoa-dois", "suspeito", 1000.0)
    assert a != b
    assert (tmp_path / "snaps" / a).read_bytes() == b"pessoa-um"
    assert (tmp_path / "snaps" / b).read_bytes() == b"pessoa-dois"


def test_expurgo_remove_o_antigo_e_preserva_furtos_e_memoria(arm, tmp_path):
    from app.guardiao import Evento

    velho = 1000.0
    recente = velho + 10 * 86400.0
    arm.salvar(Evento("critico", "antigo", velho), b"foto-velha")
    arm.salvar(Evento("critico", "novo", recente), b"foto-nova")
    arm.salvar_aproximacao(1, velho, velho + 5, "critica", 0.0, b"aprox-velha")
    arm.registrar_estado("MONITORANDO", "x", velho)
    arm.registrar_estado("VIOLADO", "x", velho + 50)      # fechado, antigo
    arm.salvar_furto(velho, "celular", b"prova-a", b"prova-b", [])
    arm.salvar_objeto_conhecido("chaves", b"\x00" * 4, b"\x00" * 4, None, velho)

    # snapshots ganham mtime antigo para o expurgo considerá-los velhos
    import os
    for f in (tmp_path / "snaps").glob("*.jpg"):
        os.utime(f, (velho, velho))

    resultado = arm.expurgar(dias=7.0, agora=recente)
    assert resultado["eventos"] == 1
    assert resultado["aproximacoes"] == 1

    assert [e["mensagem"] for e in arm.listar()] == ["novo"]
    assert arm.furto_em_aberto() is not None            # evidência preservada
    assert len(arm.listar_objetos_conhecidos()) == 1     # memória preservada
    restantes = {f.name for f in (tmp_path / "snaps").glob("*.jpg")}
    furto = arm.furto_em_aberto()
    assert furto["foto_antes"] in restantes and furto["foto_momento"] in restantes


def test_expurgo_preserva_o_estado_vigente_mesmo_antigo(arm):
    arm.registrar_estado("MONITORANDO", "x", 1000.0)     # vigente há 10 dias
    agora = 1000.0 + 10 * 86400.0
    arm.expurgar(dias=7.0, agora=agora)
    resumo = arm.resumo(desde_ts=agora - 3600, agora=agora)
    assert resumo["seguro_desde"] == 1000.0              # "seguro há" intacto


def test_esquecer_objeto_apaga_a_miniatura(arm, tmp_path):
    id_obj = arm.salvar_objeto_conhecido("caneta", b"\x00" * 4, b"\x00" * 4,
                                         b"thumbjpg", 10.0)
    thumb = arm.listar_objetos_conhecidos()[0]["thumb"]
    assert (tmp_path / "snaps" / thumb).exists()
    arm.esquecer_objeto(id_obj)
    assert not (tmp_path / "snaps" / thumb).exists()


def test_limpar_historico_preserva_objetos_memorizados(arm):
    """A memória de objetos é conhecimento do usuário e fica fora do histórico."""
    arm.salvar_objeto_conhecido("chaves", b"\x00" * 4, b"\x00" * 4, None, 1.0)
    arm.limpar_historico()
    assert len(arm.listar_objetos_conhecidos()) == 1


# ------------------------------------------- quem nunca pode ser a mesma pessoa
def test_pessoas_vistas_juntas_ficam_registradas_como_distintas(arm):
    """A trava de coexistência é a única defesa contra fundir duas pessoas
    numa só. Em memória ela morre no restart. A fusão da galeria precisa dela
    e o erro caro é um dossiê que acusa a pessoa errada."""
    arm.registrar_distintas(3, 7, agora=100.0)
    assert arm.sao_distintas(3, 7) is True
    assert arm.sao_distintas(7, 3) is True, "a ordem do par não pode importar"
    assert arm.sao_distintas(3, 9) is False


def test_par_repetido_nao_duplica(arm):
    """Os pares são gravados a cada tick em que as duas aparecem juntas. Sem
    chave primária normalizada a tabela enche de linhas idênticas. Dez minutos
    de duas pessoas em cena já davam milhares delas."""
    for t in range(20):
        arm.registrar_distintas(7, 3, agora=100.0 + t)
    assert arm.contar_distintas() == 1


def test_pares_antigos_saem_no_expurgo(arm):
    """A galeria de roupa vale 12 h e é expurgada em 7 dias. Um par de 'nunca
    são a mesma pessoa' não pode sobreviver aos dois lados. Ele impediria para
    sempre uma fusão legítima entre uids reciclados."""
    arm.registrar_distintas(1, 2, agora=0.0)
    arm.registrar_distintas(3, 4, agora=10 * 86400.0)
    arm.expurgar(dias=7.0, agora=10 * 86400.0)
    assert arm.sao_distintas(1, 2) is False
    assert arm.sao_distintas(3, 4) is True


# --------------------------------------------------- fusao de identidades
def test_fusao_soma_visitas_e_preserva_o_menor_uid(arm):
    """As visitas são o que o painel mostra ('4ª visita'). Fundir perdendo a
    contagem transformaria a correção num recomeço."""
    a = arm.salvar_pessoa_conhecida(b"x" * 1728, 100.0)
    b = arm.salvar_pessoa_conhecida(b"y" * 1728, 200.0)
    arm.tocar_pessoa_conhecida(b, b"y" * 1728, 300.0)      # b fica com 2 visitas

    assert arm.fundir_pessoas(a, b) is True

    vencedor = arm.buscar_pessoa_conhecida(a)
    assert vencedor["visitas"] == 3, "1 + 2"
    assert vencedor["criado_em"] == 100.0, "o mais antigo manda"
    assert vencedor["visto_em"] == 300.0, "o mais recente manda"
    assert arm.buscar_pessoa_conhecida(b) is None


def test_fusao_herda_a_coexistencia_do_absorvido(arm):
    """Se #7 nunca podia ser #3 e #7 foi absorvido por #5 então #5 não pode
    ser #3. Sem herdar isso a fusão abre a porta dos fundos para o erro caro.
    Duas pessoas reais viram uma."""
    a = arm.salvar_pessoa_conhecida(b"a" * 1728, 100.0)
    b = arm.salvar_pessoa_conhecida(b"b" * 1728, 100.0)
    c = arm.salvar_pessoa_conhecida(b"c" * 1728, 100.0)
    arm.registrar_distintas(c, b, agora=100.0)

    arm.fundir_pessoas(a, b)

    assert arm.sao_distintas(a, c) is True
    assert arm.sao_distintas(b, c) is False, "o par do absorvido some"


def test_fusao_reaponta_as_aproximacoes(arm):
    """`aproximacoes.pessoa_uid` é o que o dossiê usa para dizer 'a mesma
    pessoa de antes'. Registro apontando para um uid apagado quebra isso. O
    painel mostrava 'Pessoa não identificada' para quem estava identificado."""
    a = arm.salvar_pessoa_conhecida(b"a" * 1728, 100.0)
    b = arm.salvar_pessoa_conhecida(b"b" * 1728, 100.0)
    arm.salvar_aproximacao(pessoa_id=9, ts_entrada=1.0, ts_saida=2.0,
                           zona_maxima="atencao", dist_minima=0.1, pessoa_uid=b)

    arm.fundir_pessoas(a, b)

    assert arm.listar_aproximacoes()[0]["pessoa_uid"] == a


def test_fusao_recusa_par_marcado_como_distinto(arm):
    """A última linha de defesa. Mesmo que a política chame errado o
    armazenamento não funde quem já foi visto junto."""
    a = arm.salvar_pessoa_conhecida(b"a" * 1728, 100.0)
    b = arm.salvar_pessoa_conhecida(b"b" * 1728, 100.0)
    arm.registrar_distintas(a, b, agora=100.0)

    assert arm.fundir_pessoas(a, b) is False
    assert arm.buscar_pessoa_conhecida(b) is not None
