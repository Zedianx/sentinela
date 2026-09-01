"""Mede a prosa do projeto contra o jeito da equipe escrever.

Existe porque "melhorou" vira opinião sem número. Na revisão anterior a
gente tirou 522 travessões e trocou um tique por outro e ninguém percebeu
porque não havia régua nenhuma.

Mede só PROSA. Fica de fora tabela e bloco de código e título e marcador de
lista. Em Python entra só comentário e docstring. O resto é sintaxe e não
diz nada sobre o jeito de escrever.

Uso:
    python ferramentas/medir_voz.py README.md docs/*.md
    python ferramentas/medir_voz.py --commits
    python ferramentas/medir_voz.py --tokens b741b64c
"""
from __future__ import annotations

import io
import re
import subprocess
import sys
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Alvos tirados do corpus real de 34 mensagens e 1.161 palavras. Ele nunca usa
# ponto e vírgula nem dois-pontos de suspense. A frase dele tem 11,8 palavras
# e ele põe 1,9 vírgula a cada 100 palavras.
ALVO_PALAVRAS_POR_FRASE = (8.0, 14.0)
ALVO_VIRGULAS_POR_100 = 3.0

# Nenhuma destas aparece uma vez sequer no corpus dele.
TIQUES = [
    r"\bportanto\b", r"\bcontudo\b", r"\btodavia\b", r"\bno entanto\b",
    r"\bsendo assim\b", r"\bdessa forma\b", r"\bdesta forma\b", r"\bisto é\b",
    r"\bou seja\b", r"\bademais\b", r"\boutrossim\b", r"\bmediante\b",
    r"\bperante\b", r"\bconquanto\b", r"\bcuj[ao]s?\b", r"\bos quais\b",
    r"\ba qual\b", r"\bo qual\b", r"\bas quais\b",
    r"\bvale ressaltar\b", r"\bvale destacar\b", r"\bvale notar\b",
    r"\bé importante notar\b", r"\bem resumo\b", r"\bem suma\b",
    r"\bpor fim\b", r"\bnote que\b", r"\brepare que\b", r"\bcabe destacar\b",
    r"\bprimeiramente\b",
    # impessoal com -se, voz de manual e não de pessoa
    r"\b(?:faz|trata|tem|diz|escreve|usa|funde|reporta|observa|verifica|"
    r"nota|percebe|pode|deve|registra|mede)-se\b",
    r"\brobusto\b", r"\babrangente\b", r"\bcrucial\b", r"\bfundamental\b",
]
_TIQUES = [re.compile(p, re.I) for p in TIQUES]

# "não é X, é Y" e parentes. Ele afirma direto e não passa pela negação.
_ANTITESE = re.compile(r"\bn[ãa]o é .{2,60}?, é\b", re.I)

_URL = re.compile(r"https?://\S+")
# Texto entre aspas é citação de outra coisa e não a voz de quem escreve.
# O painel mostra "Protegendo: Celular" e o README precisa poder citar isso
# sem a régua acusar dois-pontos de suspense.
_CITACAO = re.compile(r'"[^"]{1,120}"|“[^”]{1,120}”')
_HORA = re.compile(r"\b\d{1,2}:\d{2}\b")
_CODIGO_INLINE = re.compile(r"`[^`]*`")
# Rótulo no começo da linha, do tipo "**Prazo:** 07/09" ou "Estado: aceita".
# Serve para consultar correndo e fica. Não conta como dois-pontos.
#
# São duas formas e a diferença importa. Em negrito vale qualquer tamanho
# porque o negrito já diz que é rótulo. Sem negrito só até três palavras, e
# esse limite saiu de uma frase real do projeto. "Isso não é burocracia: o
# sistema já deixou um furto passar" tem quatro palavras antes do sinal e é
# exatamente o tique que a régua precisa pegar.
_ROTULO = re.compile(
    r"^\s*(?:[-*>]\s*)?(?:"
    r"\*\*[^*]{1,60}?:?\*\*\s*:?"                       # negrito, o **Prazo** e afins
    r"|[\wÀ-ÿ][\wÀ-ÿ()/.-]*(?:\s+[\wÀ-ÿ()/.-]+){0,2}\s*:"  # ate 3 palavras
    r")")


@dataclass
class Achado:
    linha: int
    tipo: str
    texto: str


@dataclass
class Metricas:
    nome: str
    palavras: int = 0
    frases: int = 0
    virgulas: int = 0
    achados: list[Achado] = field(default_factory=list)

    @property
    def palavras_por_frase(self) -> float:
        return self.palavras / self.frases if self.frases else 0.0

    @property
    def virgulas_por_100(self) -> float:
        return self.virgulas * 100 / self.palavras if self.palavras else 0.0

    def quantos(self, tipo: str) -> int:
        return sum(1 for a in self.achados if a.tipo == tipo)

    # True quando o arquivo tem conteúdo e a extração não achou prosa
    # nenhuma. Antes isso virava `passa` com 0 palavras, que é o modo de
    # falha que o projeto inteiro combate. A régua dizia que estava tudo
    # certo justamente onde ela não tinha lido nada.
    nao_lido: bool = False

    @property
    def passa(self) -> bool:
        if self.nao_lido:
            return False
        if self.quantos("ponto-e-virgula") or self.quantos("dois-pontos"):
            return False
        if self.quantos("tique") or self.quantos("antitese"):
            return False
        if self.palavras < 40:          # texto curto demais para julgar ritmo
            return True
        baixo, alto = ALVO_PALAVRAS_POR_FRASE
        return baixo <= self.palavras_por_frase <= alto and \
            self.virgulas_por_100 <= ALVO_VIRGULAS_POR_100


def prosa_de_markdown(texto: str) -> list[tuple[int, str]]:
    """Devolve (número da linha, texto) só do que é prosa mesmo.

    Fica de fora bloco de código e tabela e título e citação de bloco e a
    marca do item de lista. O texto DEPOIS da marca entra porque ali ele
    escreve frase de verdade.
    """
    saida, dentro_de_codigo = [], False
    for n, linha in enumerate(texto.splitlines(), 1):
        if linha.lstrip().startswith("```"):
            dentro_de_codigo = not dentro_de_codigo
            continue
        if dentro_de_codigo:
            continue
        cru = linha.strip()
        if not cru or cru.startswith(("|", "#", ">", "---", "===")):
            continue
        if re.fullmatch(r"[-*_ ]{3,}", cru):
            continue
        # tira a marca do item e o checkbox e mantém o que vem depois
        cru = re.sub(r"^(?:[-*+]|\d+\.)\s+(?:\[[ xX]\]\s*)?", "", cru)
        if cru:
            saida.append((n, cru))
    return saida


def prosa_de_python(texto: str) -> list[tuple[int, str]]:
    """Só comentário e docstring. O código em si não é prosa."""
    saida = []
    try:
        fluxo = tokenize.generate_tokens(io.StringIO(texto).readline)
        for t in fluxo:
            if t.type == tokenize.COMMENT:
                saida.append((t.start[0], t.string.lstrip("# ").strip()))
            elif t.type == tokenize.STRING and t.string.lstrip("rbfu")[:3] in ('"""', "'''"):
                for i, l in enumerate(t.string.splitlines()):
                    limpo = l.strip().strip('"' + "'").strip()
                    if limpo:
                        saida.append((t.start[0] + i, limpo))
    except (tokenize.TokenError, IndentationError, SyntaxError) as erro:
        print(f"  aviso: nao consegui tokenizar ({erro})", file=sys.stderr)
    return saida


def prosa_de_texto_simples(texto: str) -> list[tuple[int, str]]:
    """Para yaml, sh e bat. Só a linha de comentário."""
    saida = []
    for n, linha in enumerate(texto.splitlines(), 1):
        cru = linha.strip()
        if cru.startswith("#!"):     # shebang é diretiva do sistema, não prosa
            continue
        m = re.match(r"^(?:#|rem\s|//)\s*(.+)", cru, re.I)
        if m:
            saida.append((n, m.group(1).strip()))
    return saida


def prosa_de_marcacao(texto: str) -> list[tuple[int, str]]:
    """Comentário de HTML e de CSS, que é `<!-- -->` e `/* */`.

    Sem isto o extrator de markdown lia o markup inteiro como prosa. O
    `index.html` media 1071 palavras e 267 por frase, que é o arquivo todo
    contado como uma frase só.
    """
    saida: list[tuple[int, str]] = []
    dentro, buffer, inicio = False, [], 0
    for n, linha in enumerate(texto.splitlines(), 1):
        resto = linha
        while resto:
            if not dentro:
                for abre in ("<!--", "/*"):
                    if abre in resto:
                        dentro, inicio = True, n
                        resto = resto.split(abre, 1)[1]
                        break
                else:
                    break
            else:
                fecha = "-->" if "-->" in resto else ("*/" if "*/" in resto else None)
                if fecha:
                    buffer.append(resto.split(fecha, 1)[0])
                    texto_limpo = " ".join(" ".join(buffer).split()).strip("*- ")
                    if texto_limpo:
                        saida.append((inicio, texto_limpo))
                    buffer, dentro = [], False
                    resto = resto.split(fecha, 1)[1]
                else:
                    buffer.append(resto)
                    resto = ""
    return saida


def _sem_divisoria(linhas: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Tira comentário de até três palavras, que é divisória e não prosa.

    O `style.css` tem dezenas de `/* topo */` e `/* som */`, e a régua
    emendava todos num texto corrido, formando uma frase de 41 palavras e
    reprovando o arquivo por um ritmo que ninguém escreveu.

    Vale só para linguagem de marcação e de script. Docstring de Python
    entra inteira, porque lá uma linha de três palavras é frase de verdade
    e não etiqueta de seção.
    """
    return [(n, t) for n, t in linhas if len(t.split()) > 3]


def _limpar_para_contar(frase: str) -> str:
    """Tira o que não é prosa mas atrapalha a contagem de sinal."""
    frase = _CODIGO_INLINE.sub(" ", frase)
    frase = _CITACAO.sub(" citacao ", frase)
    frase = _URL.sub(" ", frase)
    return _HORA.sub(" ", frase)


def _juntar_citacao_quebrada(
    linhas: list[tuple[int, str]],
) -> list[tuple[int, str]]:
    """Cola a linha que abre uma citação com a que fecha.

    Citação longa quebra em duas linhas de comentário e a aspa de abrir fica
    numa e a de fechar na outra. Medindo linha a linha a régua acusava o
    dois-pontos de dentro da citação, e foi isso que fez um agente apagar
    "Protegendo: Celular" do README.

    Junta no máximo duas linhas de propósito. A primeira versão disto usava
    um estado que ia de linha em linha, e uma aspa solta lá em cima engolia
    o resto do arquivo. O `rastreador.py` caiu de 1870 palavras medidas para
    465 sem ninguém ter editado nada.
    """
    saida: list[tuple[int, str]] = []
    pular = False
    for i, (n, texto) in enumerate(linhas):
        if pular:
            pular = False
            continue
        if texto.count('"') % 2 and i + 1 < len(linhas):
            seguinte = linhas[i + 1][1]
            if seguinte.count('"') % 2:
                saida.append((n, texto + " " + seguinte))
                pular = True
                continue
        saida.append((n, texto))
    return saida


def medir(nome: str, linhas: list[tuple[int, str]]) -> Metricas:
    m = Metricas(nome=nome)
    corrido = []
    for n, bruto in _juntar_citacao_quebrada(linhas):
        limpo = _limpar_para_contar(bruto)
        m.palavras += len(limpo.split())
        m.virgulas += limpo.count(",")
        corrido.append(limpo)

        for _ in range(limpo.count(";")):
            m.achados.append(Achado(n, "ponto-e-virgula", bruto.strip()))

        # dois-pontos de rótulo fica e o de suspense sai
        sem_rotulo = _ROTULO.sub(" ", limpo, count=1)
        for _ in range(sem_rotulo.count(":")):
            m.achados.append(Achado(n, "dois-pontos", bruto.strip()))

        for _ in range(limpo.count("—")):
            m.achados.append(Achado(n, "travessao", bruto.strip()))
        for _ in range(limpo.count("!")):
            m.achados.append(Achado(n, "exclamacao", bruto.strip()))

        for rx in _TIQUES:
            for achado in rx.findall(limpo):
                m.achados.append(Achado(n, "tique", f"{achado!r} em: {bruto.strip()[:70]}"))

    texto = " ".join(corrido)
    m.frases = len([f for f in re.split(r"(?<=[.!?])\s+", texto) if len(f.split()) > 2])
    for achado in _ANTITESE.findall(texto):
        m.achados.append(Achado(0, "antitese", achado))
    return m


def medir_arquivo(caminho: Path) -> Metricas:
    texto = caminho.read_text(encoding="utf-8", errors="replace")
    if caminho.suffix == ".py":
        linhas = prosa_de_python(texto)
    elif caminho.suffix in (".html", ".htm", ".css"):
        linhas = _sem_divisoria(prosa_de_marcacao(texto))
    elif caminho.suffix == ".js":
        # JavaScript tem os dois estilos de comentário
        linhas = _sem_divisoria(prosa_de_texto_simples(texto)
                                + prosa_de_marcacao(texto))
    elif caminho.suffix in (".yaml", ".yml", ".sh", ".bat", ".cfg", ".ini",
                            ".gitignore", ".env"):
        linhas = _sem_divisoria(prosa_de_texto_simples(texto))
    else:
        # Extensão desconhecida entra como prosa e não como comentário. O
        # contrário deixava um arquivo `.novo` cheio de ponto e vírgula
        # passar com zero palavras medidas, porque `prosa_de_texto_simples`
        # só enxerga linha que começa com # ou rem.
        linhas = prosa_de_markdown(texto)
    try:
        nome = str(caminho.relative_to(RAIZ)).replace("\\", "/")
    except ValueError:
        nome = str(caminho)
    m = medir(nome, linhas)
    if texto.strip() and not linhas:
        m.nao_lido = True
    return m


def medir_commits() -> list[Metricas]:
    bruto = subprocess.run(
        ["git", "log", "--format=%H%x01%s%x01%b%x02"],
        capture_output=True, cwd=RAIZ).stdout.decode("utf-8", "replace")
    saida = []
    for bloco in bruto.split("\x02"):
        if not bloco.strip():
            continue
        partes = (bloco.strip().split("\x01") + ["", ""])[:3]
        sha, assunto, corpo = partes
        linhas = [(n, l.strip()) for n, l in
                  enumerate((assunto + "\n" + corpo).splitlines(), 1) if l.strip()]
        saida.append(medir(sha[:7], linhas))
    return saida


def fluxo_de_tokens(fonte: str) -> list[tuple[int, str]]:
    """Tudo menos comentário e string e espaço. É a lógica sem o texto."""
    fora = {tokenize.COMMENT, tokenize.STRING, tokenize.NL, tokenize.NEWLINE,
            tokenize.INDENT, tokenize.DEDENT, tokenize.FSTRING_MIDDLE}
    return [(t.type, t.string)
            for t in tokenize.generate_tokens(io.StringIO(fonte).readline)
            if t.type not in fora]


def comparar_tokens(sha: str) -> int:
    """Prova que a reescrita mexeu em texto e não em lógica."""
    arquivos = sorted(
        str(p.relative_to(RAIZ)).replace("\\", "/")
        for padrao in ("app/*.py", "tests/*.py", "ferramentas/*.py")
        for p in RAIZ.glob(padrao))
    iguais, diferentes = 0, 0
    for arq in arquivos:
        antes = subprocess.run(["git", "show", f"{sha}:{arq}"],
                               capture_output=True, cwd=RAIZ)
        if antes.returncode != 0:
            print(f"  novo    {arq}")
            continue
        try:
            a = fluxo_de_tokens(antes.stdout.decode("utf-8", "replace"))
            d = fluxo_de_tokens((RAIZ / arq).read_text(encoding="utf-8"))
        except Exception as erro:
            print(f"  ERRO    {arq}: {erro}")
            diferentes += 1
            continue
        if a == d:
            iguais += 1
        else:
            diferentes += 1
            print(f"  MUDOU   {arq}: {len(a)} -> {len(d)} tokens")
            for i, (x, y) in enumerate(zip(a, d)):
                if x != y:
                    print(f"          primeiro em {i}: {x[1]!r} virou {y[1]!r}")
                    break
    print(f"\n  {iguais} arquivos com logica intacta, {diferentes} alterados")
    return 1 if diferentes else 0


def relatar(metricas: list[Metricas], detalhe: bool = True) -> int:
    cab = f"  {'arquivo':44s} {'pal':>5s} {'p/fr':>5s} {'  ;':>3s} {'  :':>3s} {'vg/100':>6s} {'tiq':>3s}  veredito"
    print(cab)
    print("  " + "-" * (len(cab) - 2))
    ruins = 0
    for m in metricas:
        if not m.passa:
            ruins += 1
        print(f"  {m.nome[:44]:44s} {m.palavras:5d} {m.palavras_por_frase:5.1f} "
              f"{m.quantos('ponto-e-virgula'):3d} {m.quantos('dois-pontos'):3d} "
              f"{m.virgulas_por_100:6.1f} "
              f"{m.quantos('tique') + m.quantos('antitese'):3d}  "
              f"{'passa' if m.passa else ('NAO LIDO' if m.nao_lido else 'REVISAR')}")
    if detalhe:
        for m in metricas:
            if m.achados:
                print(f"\n  === {m.nome} ===")
                for a in m.achados:
                    print(f"    L{a.linha:<5d} {a.tipo:16s} {a.texto[:88]}")
    total = len(metricas)
    print(f"\n  {total - ruins}/{total} passam. "
          f"Alvo: 0 ponto-e-virgula, 0 dois-pontos de prosa, "
          f"{ALVO_PALAVRAS_POR_FRASE[0]:.0f} a {ALVO_PALAVRAS_POR_FRASE[1]:.0f} "
          f"palavras por frase, ate {ALVO_VIRGULAS_POR_100:.0f} virgulas por 100.")
    return 1 if ruins else 0


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--tokens":
        return comparar_tokens(argv[1] if len(argv) > 1 else "HEAD")
    if argv[0] == "--commits":
        return relatar(medir_commits(), detalhe="--resumo" not in argv)

    resumo = "--resumo" in argv
    caminhos = [Path(a) for a in argv if not a.startswith("--")]
    existentes = [c for c in caminhos if c.is_file()]
    if not existentes:
        print("  nenhum arquivo encontrado")
        return 2
    return relatar([medir_arquivo(c) for c in existentes], detalhe=not resumo)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
