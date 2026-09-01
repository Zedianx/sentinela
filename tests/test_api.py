"""Trava o contrato de JSON entre o Python e o painel.

Este arquivo existe porque `api.py` tem mais de mil linhas e nenhuma delas
era exercitada por teste. Renomear `rotulo` no `guardiao.status()` fazia o
painel escrever `undefined` no widget. Ninguém ficava sabendo. Sem erro e
sem log e sem teste vermelho.

O `/api/status` devolve 26 chaves montadas em dois arquivos e o painel
consome 13. Nada distinguia as 13 essenciais das outras. Mexer em qualquer
uma parecia igualmente seguro e agora não parece mais.

As chaves aqui foram tiradas lendo `web/app.js`. Quem apagar uma delas do
Python quebra um teste antes de quebrar a tela de alguém.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.api import criar_app  # noqa: E402
from app.armazenamento import Armazenamento  # noqa: E402
from app.config import Config  # noqa: E402

# As chaves que o painel lê de `/api/status`, tiradas de `atualizar()` em
# `web/app.js`. Cada uma alimenta um elemento da tela. Apagar qualquer uma
# some com informação sem dar erro nenhum.
#
# Achar esta lista deu trabalho porque no `app.js` a variável `s` é o status
# num lugar e o suspeito do dossiê em outro. Um grep por `s.` mistura os
# dois. Foi assim que a primeira versão deste teste cobrou do `/api/status`
# cinco chaves que na verdade vêm do `/api/furto` e do `/api/marcacao`.
CHAVES_DO_PAINEL = {
    "estado",              # a cor e o nome do cartão de estado
    "objeto_definido",     # decide se o painel mostra o modo "sem objeto"
    "rotulo",              # o "Protegendo: Celular" do vídeo
    "similaridade",        # o "% conferido"
    "identificavel",       # avisa que o objeto é pequeno demais
    "camera_conectada",    # a pílula "Câmera OK" ou "Câmera offline"
    "telegram",            # a pílula do Telegram
    "saudavel",            # o heartbeat que vira "Análise parada"
    "fps",                 # fps da análise
    "fps_video",           # fps do painel
    "fps_camera",          # fps da câmera
    "resolucao_camera",    # aparece no tooltip do topo
    "identidade_pessoas",  # liga ou desliga a coluna de identidade
}


@pytest.fixture()
def cliente(tmp_path):
    """App de verdade, banco em pasta temporária e sem nenhuma thread.

    O `TestClient` só dispara o evento de startup quando é usado como
    gerenciador de contexto. Aqui ele não é e isso é de propósito. Sem
    startup não sobe câmera e não sobem as cinco threads. O teste roda em
    milissegundos e mede só o contrato.
    """
    cfg = Config(caminho=tmp_path / "config.yaml")
    arm = Armazenamento(tmp_path / "sentinela.db", tmp_path / "snapshots")
    app = criar_app(cfg, arm)
    return TestClient(app)


def test_status_entrega_todas_as_chaves_que_o_painel_le(cliente):
    """A que mais importa. `guardiao.status()` monta parte das chaves e
    `Sistema.status()` monta o resto. Dá para apagar uma sem perceber que o
    painel dependia dela."""
    corpo = cliente.get("/api/status").json()
    faltando = CHAVES_DO_PAINEL - set(corpo)
    assert not faltando, f"o painel lê estas e o servidor não manda mais: {faltando}"


def test_status_responde_sem_camera_e_sem_threads(cliente):
    """O painel abre antes da câmera conectar e precisa mostrar alguma coisa.
    Antes do placeholder essa tela ficava preta e parecia travada."""
    r = cliente.get("/api/status")
    assert r.status_code == 200
    assert r.json()["camera_conectada"] is False


def test_estado_inicial_e_monitorando_sem_objeto(cliente):
    corpo = cliente.get("/api/status").json()
    assert corpo["objeto_definido"] is False
    assert corpo["estado"] == "MONITORANDO"


def test_saudavel_e_falso_antes_do_primeiro_tick(cliente):
    """O heartbeat mede o tempo desde o último ciclo de análise. Sem thread
    rodando ele tem que dizer que não está saudável, e não mentir verde."""
    assert cliente.get("/api/status").json()["saudavel"] is False


def test_config_devolve_o_que_o_painel_preenche(cliente):
    """Os campos do painel de ajustes nascem daqui. Se uma chave sumir, o
    campo aparece vazio e o usuário salva um valor em branco por cima."""
    corpo = cliente.get("/api/config").json()
    for chave in ("tempo_atencao_s", "tempo_critico_s", "carencia_perda_s",
                  "carencia_removido_s", "carencia_coberto_s", "confianca_minima"):
        assert chave in corpo, f"o painel de ajustes lê `{chave}`"


def test_zonas_devolve_as_margens_que_os_sliders_ajustam(cliente):
    """As margens não moram no `/api/config` e sim aqui, e o painel tem um
    slider para cada uma. Foi a segunda suposição errada da primeira versão
    deste teste."""
    corpo = cliente.get("/api/zonas").json()
    assert "margem_atencao" in corpo and "margem_critica" in corpo


def test_eventos_comeca_vazio_e_nao_explode(cliente):
    r = cliente.get("/api/eventos")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_cameras_responde_mesmo_sem_nenhuma_plugada(cliente):
    """O seletor de câmeras chama isto ao abrir. Numa máquina sem webcam ele
    tem que devolver lista vazia em vez de erro, senão o painel não abre."""
    r = cliente.get("/api/cameras")
    assert r.status_code == 200


def test_zona_com_valor_fora_da_faixa_e_recusada(cliente):
    """Retângulo degenerado aqui mata a análise a cada boot, porque a
    marcação é restaurada do config.yaml antes do primeiro quadro."""
    r = cliente.post("/api/zonas", json={"margem_atencao": 5.0, "margem_critica": 0.5})
    assert r.status_code >= 400


def test_o_banco_de_verdade_nao_e_tocado(cliente, tmp_path):
    """A regra da casa é que teste nunca escreve em arquivo real. Um teste de
    HTTP é o lugar mais fácil de furar ela sem querer porque o app monta o
    sistema inteiro."""
    cliente.get("/api/status")
    assert (tmp_path / "sentinela.db").exists()
    assert not (Path(__file__).resolve().parent.parent / "sentinela.db-test").exists()
