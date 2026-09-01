"""A régua precisa ser confiável antes de reprovar texto de alguém.

Uma régua que conta o ponto e vírgula de dentro de um bloco de código
reprova arquivo certo e aí a equipe para de confiar nela e volta a
revisar no olho. Foi o que aconteceu na primeira revisão, quando dois
agentes afirmaram um defeito de glifo do OpenCV que não existia.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ferramentas.medir_voz import (  # noqa: E402
    fluxo_de_tokens,
    medir,
    medir_arquivo,
    prosa_de_markdown,
    prosa_de_python,
    prosa_de_texto_simples,
)


def _medir_md(texto: str, tmp_path: Path):
    arq = tmp_path / "amostra.md"
    arq.write_text(texto, encoding="utf-8")
    return medir_arquivo(arq)


def _medir_py(texto: str, tmp_path: Path):
    arq = tmp_path / "amostra.py"
    arq.write_text(texto, encoding="utf-8")
    return medir_arquivo(arq)


# ------------------------------------------------- o que ela precisa pegar

def test_ponto_e_virgula_em_prosa_reprova(tmp_path):
    """É o sinal que o dono apontou. Se escapar a régua não serve."""
    m = _medir_md("O tracker perdeu o objeto; a busca por aparência assume.", tmp_path)
    assert m.quantos("ponto-e-virgula") == 1
    assert not m.passa


def test_dois_pontos_de_suspense_reprova(tmp_path):
    """O tique mais denso do repositório e são 152 vezes só nos .md."""
    m = _medir_md("Isso não é burocracia: o sistema já deixou um furto passar.", tmp_path)
    assert m.quantos("dois-pontos") == 1
    assert not m.passa


def test_tique_formal_reprova(tmp_path):
    m = _medir_md("A trilha morreu, portanto o registro fecha junto.", tmp_path)
    assert m.quantos("tique") == 1


def test_impessoal_com_se_reprova(tmp_path):
    """`funde-se` aparece quatro vezes no projeto e nenhuma no corpus dele."""
    m = _medir_md("Quando os dois passam do limiar, funde-se a entrada antiga.", tmp_path)
    assert m.quantos("tique") == 1


def test_antitese_reprova(tmp_path):
    m = _medir_md("O problema não é o descritor de aparência, é a política.", tmp_path)
    assert m.quantos("antitese") == 1


def test_travessao_reprova(tmp_path):
    """Já foram 522 no repositório. A régua tem que impedir a volta."""
    m = _medir_md("A caixa tinha 18 px de lado — nada nesse tamanho se reconhece.", tmp_path)
    assert m.quantos("travessao") == 1


# -------------------------------------------- o que ela NÃO pode contar

def test_ponto_e_virgula_dentro_de_bloco_de_codigo_nao_conta(tmp_path):
    """JavaScript e CSS são feitos de ponto e vírgula. Contar isso reprovaria
    todo arquivo que documenta código e é a maioria deles."""
    m = _medir_md(
        "O painel busca o elemento assim.\n\n"
        "```js\n"
        "const el = document.getElementById('w-protegendo');\n"
        "el.textContent = rotulo;\n"
        "```\n",
        tmp_path)
    assert m.quantos("ponto-e-virgula") == 0
    assert m.passa


def test_tabela_nao_entra_na_prosa(tmp_path):
    """Tabela fica no projeto por decisão. Ela serve quem consulta correndo
    e o dois-pontos de uma célula não é voz de escrita."""
    m = _medir_md(
        "| Estado | O que quer dizer |\n"
        "|---|---|\n"
        "| PROCURANDO | tracker perdeu; buscando via YOLO |\n",
        tmp_path)
    assert m.quantos("ponto-e-virgula") == 0
    assert m.palavras == 0


def test_rotulo_com_dois_pontos_nao_conta(tmp_path):
    """`**Prazo:** 07/09` é rótulo e fica. O que sai é o dois-pontos que
    cria suspense no meio da frase."""
    m = _medir_md("**Prazo:** 07/09. É feriado e a entrega vale mesmo assim.", tmp_path)
    assert m.quantos("dois-pontos") == 0
    assert m.passa


def test_hora_e_url_nao_viram_dois_pontos(tmp_path):
    m = _medir_md(
        "O log das 23:09 mostra o empate. Baixe em https://python.org e teste.",
        tmp_path)
    assert m.quantos("dois-pontos") == 0


def test_titulo_e_separador_nao_entram(tmp_path):
    m = _medir_md("# Arquitetura\n\n---\n\n> nota de rodape\n", tmp_path)
    assert m.palavras == 0


# ------------------------------------------------------- Python

def test_em_python_so_comentario_e_docstring_entram(tmp_path):
    """O código tem ponto e vírgula legítimo e nome de variável com dois-pontos
    de anotação. Nada disso é jeito de escrever."""
    m = _medir_py(
        'def somar(a: int, b: int) -> int:\n'
        '    """Soma dois numeros."""\n'
        '    total: int = a + b\n'
        '    return total\n',
        tmp_path)
    assert m.quantos("dois-pontos") == 0
    assert m.palavras > 0, "a docstring tem que ser medida"


def test_ponto_e_virgula_em_comentario_python_conta(tmp_path):
    m = _medir_py("# a trilha morre antes; o registro fecha junto\nx = 1\n", tmp_path)
    assert m.quantos("ponto-e-virgula") == 1


def test_ponto_e_virgula_em_string_normal_nao_conta(tmp_path):
    """String de uma linha costuma ser dado e não prosa. Só docstring entra."""
    m = _medir_py('cabecalho = "text/html; charset=utf-8"\n', tmp_path)
    assert m.quantos("ponto-e-virgula") == 0


def test_arquivo_python_quebrado_nao_derruba_a_regua(tmp_path):
    """Rodar a régua no meio de uma edição não pode explodir."""
    arq = tmp_path / "quebrado.py"
    arq.write_text("def f(:\n", encoding="utf-8")
    m = medir_arquivo(arq)
    assert m is not None


# ------------------------------------------------------- ritmo

def test_frase_comprida_reprova(tmp_path):
    """O pior commit do histórico tem 78,5 palavras por frase e o alvo é 11,8."""
    longa = " ".join(["palavra"] * 60) + "."
    m = _medir_md(longa, tmp_path)
    assert m.palavras_por_frase > 14
    assert not m.passa


def test_texto_curto_nao_reprova_por_ritmo(tmp_path):
    """Menos de 40 palavras não dá para julgar ritmo e reprovar seria chute."""
    m = _medir_md("Roda tudo na sua maquina.", tmp_path)
    assert m.passa


def test_texto_no_jeito_dele_passa(tmp_path):
    """Frase curta encadeada com `e` e sem sinal formal nenhum. É o alvo."""
    m = _medir_md(
        "O museu perde a peça e só descobre depois. A câmera gravou tudo e "
        "ninguém estava olhando aquela tela na hora. O sistema avisa em "
        "segundos e a equipe consegue agir antes da peça sair do prédio. "
        "Roda num computador comum, sem GPU e sem mensalidade.",
        tmp_path)
    assert m.passa, [(a.tipo, a.texto) for a in m.achados]


# ------------------------------------------------------- fluxo de tokens

def test_mudar_so_comentario_mantem_o_fluxo_de_tokens():
    """É a prova que separa 'mexi no texto' de 'mexi na lógica'. Sem ela um
    agente pode reescrever uma condição achando que reescreveu um comentário."""
    antes = '# a trilha morre antes; o registro fecha\nx = 1 + 2\n'
    depois = '# a trilha morre antes e o registro fecha junto\nx = 1 + 2\n'
    assert fluxo_de_tokens(antes) == fluxo_de_tokens(depois)


def test_mudar_um_numero_quebra_o_fluxo_de_tokens():
    antes = "limiar = 0.55\n"
    depois = "limiar = 0.35\n"
    assert fluxo_de_tokens(antes) != fluxo_de_tokens(depois)


# ------------------------------------------------------- extratores

def test_marca_de_lista_sai_e_o_texto_fica():
    linhas = prosa_de_markdown("- O tracker perde o objeto e a busca assume.\n")
    assert linhas == [(1, "O tracker perde o objeto e a busca assume.")]


def test_checkbox_sai_e_o_texto_fica():
    linhas = prosa_de_markdown("- [ ] Conferir contra o entregas.md\n")
    assert linhas == [(1, "Conferir contra o entregas.md")]


def test_comentario_de_yaml_e_de_bat_entram():
    assert prosa_de_texto_simples("# calibrado em 9 fps\ntrack_buffer: 60\n") == [
        (1, "calibrado em 9 fps")]
    assert prosa_de_texto_simples("rem usa o Python do venv\n") == [
        (1, "usa o Python do venv")]


@pytest.mark.parametrize("fonte,esperado", [
    ('"""Docstring de modulo."""\n', True),
    ('x = "string comum"\n', False),
])
def test_so_docstring_vira_prosa(fonte, esperado):
    assert bool(prosa_de_python(fonte)) is esperado


# ------------------------------------------------------- citação

def test_dois_pontos_dentro_de_aspas_nao_conta(tmp_path):
    """O painel mostra `Protegendo: Celular` e o README cita isso. Contar aquele
    sinal fez um agente apagar a citação para agradar a régua e o documento
    ficou menos preciso sobre o que a tela mostra."""
    m = _medir_md('O YOLO identifica a classe ("Protegendo: Celular") e ajusta a caixa.',
                  tmp_path)
    assert m.quantos("dois-pontos") == 0
    assert m.passa


def test_ponto_e_virgula_dentro_de_aspas_nao_conta(tmp_path):
    """Citar uma linha de log não é escrever com ponto e vírgula."""
    m = _medir_md('O log diz "trilha 48; sem candidato" e a gente confere depois.',
                  tmp_path)
    assert m.quantos("ponto-e-virgula") == 0


def test_dois_pontos_fora_das_aspas_continua_contando(tmp_path):
    """A citação não pode virar esconderijo do tique."""
    m = _medir_md('Isso não é detalhe: o painel mostra "Protegendo" no topo.', tmp_path)
    assert m.quantos("dois-pontos") == 1


def test_citacao_quebrada_em_duas_linhas_nao_conta(tmp_path):
    """Comentário longo quebra a citação no meio e a aspa de abrir fica numa
    linha e a de fechar na outra. A régua media linha a linha e acusava o
    dois-pontos de dentro da citação."""
    m = _medir_py(
        '# esse limite saiu de uma frase real. "Isso não é burocracia: o\n'
        '# sistema já deixou um furto passar" tem quatro palavras antes.\n'
        'x = 1\n',
        tmp_path)
    assert m.quantos("dois-pontos") == 0


def test_aspa_solta_nao_engole_o_resto_do_arquivo(tmp_path):
    """A primeira versão da junção de citação usava um estado que ia de linha
    em linha. Uma aspa sozinha lá em cima abria e nunca fechava e o resto do
    arquivo sumia da medição. O rastreador.py caiu de 1870 palavras para 465
    sem ninguém ter editado uma linha dele."""
    fonte = '# ele mede a aspa " sozinha aqui\n' + \
            "".join(f'# linha {i} com texto de verdade para contar palavras\n'
                    for i in range(20)) + "x = 1\n"
    m = _medir_py(fonte, tmp_path)
    assert m.palavras > 140, f"so mediu {m.palavras} palavras, o resto foi engolido"


def test_shebang_nao_conta_como_prosa():
    """`#!/usr/bin/env bash` é diretiva do sistema. Contando ela, o iniciar.sh
    media 16,3 palavras por frase por causa de uma linha que ninguém escreveu
    como texto."""
    linhas = prosa_de_texto_simples("#!/usr/bin/env bash\n# sobe o servidor\n")
    assert linhas == [(2, "sobe o servidor")]


def test_arquivo_que_a_regua_nao_consegue_ler_nao_passa(tmp_path):
    """Extensão desconhecida caía no extrator de comentário, que só enxerga
    linha começando com # ou rem. Um arquivo de prosa cheio de ponto e vírgula
    devolvia zero palavras e a régua dava `passa` de graça. Era ela dizendo
    que estava tudo certo justamente onde não tinha lido nada."""
    arq = tmp_path / "mensagem.novo"
    arq.write_text("Consertar o seletor; a camera 1 sumia da lista.\n", encoding="utf-8")
    m = medir_arquivo(arq)
    assert m.palavras > 0, "prosa de extensao desconhecida tem que ser lida"
    assert m.quantos("ponto-e-virgula") == 1


def test_prosa_vazia_em_arquivo_com_conteudo_vira_nao_lido(tmp_path):
    """Se um dia a extração falhar por outro motivo, a régua tem que dizer
    que não leu, e nunca aprovar por omissão."""
    arq = tmp_path / "so_codigo.sh"
    arq.write_text("echo ola\nexit 0\n", encoding="utf-8")
    m = medir_arquivo(arq)
    assert m.nao_lido is True
    assert m.passa is False


def test_html_e_medido_pelo_comentario_e_nao_pelo_markup(tmp_path):
    """O extrator de markdown lia a marcação inteira como prosa. O index.html
    media 1071 palavras e 267 por frase, que é o arquivo todo contado como uma
    frase só."""
    arq = tmp_path / "pagina.html"
    arq.write_text(
        '<div class="cartao"><span id="w-protegendo">-</span></div>\n'
        "<!-- o traco aqui e o valor de campo vazio; nao e travessao -->\n",
        encoding="utf-8")
    m = medir_arquivo(arq)
    assert m.palavras < 20, "o markup nao pode entrar na contagem"
    assert m.quantos("ponto-e-virgula") == 1, "o comentario tem que ser lido"


def test_comentario_de_css_e_lido(tmp_path):
    arq = tmp_path / "estilo.css"
    arq.write_text("/* a lupa fica acima de tudo: senao o alerta some */\n"
                   ".lupa { z-index: 99; }\n", encoding="utf-8")
    m = medir_arquivo(arq)
    assert m.quantos("dois-pontos") == 1, "o z-index nao conta e o do texto sim"


def test_divisoria_de_secao_nao_entra_no_ritmo(tmp_path):
    """Comentário de uma ou duas palavras é divisória, e não frase. O style.css
    tem dezenas de `/* topo */` e `/* som */`, e a régua emendava todos numa
    frase só de 41 palavras, reprovando o arquivo por ritmo inventado."""
    arq = tmp_path / "estilo.css"
    arq.write_text("/* topo */\n/* som */\n/* grade */\n"
                   "/* a lupa fica acima de tudo porque o alerta precisa aparecer. */\n",
                   encoding="utf-8")
    m = medir_arquivo(arq)
    assert m.palavras == 11, f"contou {m.palavras}, so a frase de verdade valia"


def test_comentario_de_css_com_quatro_palavras_ainda_e_medido(tmp_path):
    """Ignorar divisória no ritmo não pode virar esconderijo de tique. O corte
    é de três palavras e a partir de quatro tudo continua valendo."""
    arq = tmp_path / "estilo.css"
    arq.write_text("/* a lupa fica acima de tudo: o alerta some atras dela */" + chr(10),
                   encoding="utf-8")
    m = medir_arquivo(arq)
    assert m.quantos("dois-pontos") == 1
