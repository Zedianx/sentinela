"""Testes do notificador — o canal que leva a evidência para fora da máquina.

Nada de rede: o envio é substituído por um espião. O que se testa é a
política (o que sai, o que é filtrado, o que nunca pode ser engolido).
"""
import pytest

from app.config import RegraAlerta
from app.guardiao import Evento
from app.notificador import NotificadorTelegram


@pytest.fixture()
def notificador():
    n = NotificadorTelegram("token-falso", "chat-falso", {
        "violado": RegraAlerta(telegram=True, som=True, cooldown_s=0.0),
        "atencao": RegraAlerta(telegram=True, som=True, cooldown_s=30.0),
        "movimento": RegraAlerta(telegram=False, som=True, cooldown_s=0.0),
    })
    n.enviados_espiao = []
    n._enviar_texto = lambda t: (n.enviados_espiao.append(("texto", t)), True)[1]
    n._enviar_foto = lambda leg, foto: (n.enviados_espiao.append(("foto", leg, foto)), True)[1]
    return n


def drenar(n):
    """Processa a fila como a thread faria, sem precisar iniciá-la."""
    itens = []
    while not n._fila.empty():
        itens.append(n._fila.get_nowait())
    for evento, foto in itens:
        n._despachar(evento, foto)


def test_dossie_do_furto_sai_inteiro_da_maquina(notificador):
    """Se levarem o notebook, as fotos precisam já estar fora. Antes só a
    foto do instante do alerta saía; o resto morria no disco local."""
    notificador.enviar_dossie(
        rotulo="óculos",
        quando="29/08/2026 às 18:45",
        fotos=[("Objeto no lugar", b"antes"), ("No momento em que sumiu", b"momento")],
        suspeitos=[("Pessoa 3 · encostou no objeto", b"suspeito1")],
    )
    drenar(notificador)
    tipos = [e[0] for e in notificador.enviados_espiao]
    assert tipos.count("foto") == 3, "as 3 fotos do dossiê têm que sair"
    legendas = " ".join(e[1] for e in notificador.enviados_espiao if e[0] == "foto")
    assert "óculos" in legendas and "Pessoa 3" in legendas


def test_dossie_ignora_cooldown_e_silencio(notificador):
    """Um furto é o evento que o sistema existe para relatar: silenciar
    alertas de rotina não pode calar a evidência."""
    notificador.silenciar(60.0)
    notificador.enviar_dossie("celular", "hoje", [("cena", b"x")], [])
    drenar(notificador)
    assert any(e[0] == "foto" for e in notificador.enviados_espiao)


def test_heartbeat_avisa_que_a_vigilancia_morreu(notificador):
    """Um antifurto que morre calado é pior que nenhum: o painel local
    mostra 'análise parada', mas quem está fora de casa não vê o painel."""
    assert notificador.avisar_saude(saudavel=False, agora=100.0) is True
    drenar(notificador)
    assert "PAROU" in notificador.enviados_espiao[-1][1].upper()

    # não repete o mesmo aviso a cada tick
    assert notificador.avisar_saude(saudavel=False, agora=130.0) is False

    # a recuperação é anunciada uma vez
    assert notificador.avisar_saude(saudavel=True, agora=200.0) is True
    drenar(notificador)
    assert "voltou" in notificador.enviados_espiao[-1][1].lower()


def test_heartbeat_em_dia_nao_manda_nada(notificador):
    assert notificador.avisar_saude(saudavel=True, agora=10.0) is False
    assert notificador.enviados_espiao == []


def test_regra_desligada_continua_filtrando_eventos_de_rotina(notificador):
    assert notificador.notificar(Evento("movimento", "objeto se moveu", 1.0)) is False
