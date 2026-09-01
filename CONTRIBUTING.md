# Como trabalhar neste projeto

Guia para quem vai mexer no código. Assume que você programa, mas não conhece
este sistema nem as armadilhas que ele já pisou.

## Preparar a máquina

```bash
git clone https://github.com/Zedianx/sentinela.git
cd sentinela
```

No Windows, `iniciar.bat` faz o resto: cria o ambiente Python, instala as
dependências e sobe o sistema. No Linux ou macOS, use `iniciar.sh`.

A primeira execução baixa cerca de 2 GB de dependências e 6 MB do modelo de
detecção. Depois disso o sistema roda sem internet — ele desliga sozinho as
idas à rede quando percebe que os modelos já estão na pasta.

Painel em `http://localhost:8000`.

### Uma armadilha de instalação

`opencv-python` e `opencv-contrib-python` brigam pelo mesmo módulo `cv2`, e o
projeto precisa do **contrib** (é dele que vem o rastreador CSRT). Se algo
instalar o primeiro, o rastreador some sem erro claro. Os scripts de
inicialização removem o conflitante à força; se você instalar dependências à
mão, faça o mesmo.

## Rodar os testes

```bash
python -m pytest tests/ -q          # tudo
.venv\Scripts\python.exe -m pytest tests/ -v -k pessoa # um recorte
```

A suíte não abre câmera, não carrega modelo e não acessa a rede. Roda em
segundos. Se demorar minutos, algo está carregando o que não devia.

## O ciclo de trabalho

1. **Branch a partir do `main`**, com nome que diga o assunto:
   `git checkout -b identidade-pessoas`
2. **Escreva o teste primeiro** e rode para vê-lo falhar. Um teste que nunca
   falhou não prova nada.
3. **Implemente o mínimo** para o teste passar.
4. **Rode a suíte inteira.**
5. **Commit**, com mensagem que explica o *porquê*.
6. **Abra o pull request** e peça revisão de alguém da equipe.

Nada entra no `main` sem teste e sem revisão. Não é burocracia: este sistema já
teve uma falha em que a suíte passava e o objeto estava na mão de quem o levou.

## Convenções

**Tudo em português.** Nome de módulo, classe, função, variável, docstring,
comentário, mensagem de log, chave de JSON e coluna de banco. Não é preferência
estética — é para que qualquer pessoa da equipe leia o código na mesma língua
em que discute o problema.

**O tempo entra por parâmetro.** Nenhum módulo de lógica chama `time.time()`.
Quem precisa do relógio recebe `agora: float`. É o que permite testar um
cenário de 26 segundos sem esperar 26 segundos.

**Módulos puros continuam puros.** `geometria.py`, `rotulos.py`,
`identidades.py` e `registrador.py` não importam OpenCV, não fazem I/O e não
conhecem HTTP nem banco. Se você precisa de OpenCV neles, o desenho está
errado — a operação pertence a outro lugar.

**Comentário diz por quê, não o quê.** A linha já mostra o que faz. O
comentário existe para registrar a decisão, e de preferência o modo de falha
que ela evita:

```python
# Cobrir o objeto é diferente de encostar nele: a caixa de uma pessoa
# ocupa meio quadro e toca quase tudo. Exigir cobertura real evita que a
# simples presença de alguém congele a detecção para sempre — e é
# justamente com alguém em cena que um furto acontece.
```

**Número em comentário é medido, com a origem.** "É lento" não ajuda ninguém;
"28 ms nesta máquina, medido com o servidor parado" ajuda.

## Como escrever um teste aqui

O padrão da casa é a docstring contar **o incidente que motivou o teste**:

```python
def test_objeto_minusculo_e_declarado_nao_identificavel():
    """O fone do teste real tinha 26x16 px. O retrato é reamostrado para
    64x64, então cada pixel dele vinha de 0,4 px real — um retrato
    INTERPOLADO, não medido. Aceitar isso em silêncio foi o que deixou um
    furto real passar como 'tudo certo'."""
```

Quem ler daqui a seis meses vai entender por que aquela linha não pode ser
apagada. Uma docstring que só repete o nome da função não informa nada.

Os testes usam dublês locais e roteirizados — nada de biblioteca de mock. As
cenas são geradas por função, com quadros sintéticos que exercitam de verdade
o descritor (fundo chapado tem Laplaciano zero e não testa nada).

E teste nunca toca arquivo real: `Config(caminho=tmp_path / "config.yaml")` e
`Armazenamento(tmp_path / "t.db", tmp_path / "s")`.

## Invariantes que não se quebram

Se você precisar violar alguma destas, pare e converse com a equipe. Cada uma
existe por causa de um defeito que já aconteceu.

| Invariante | Por quê |
|---|---|
| `_transicionar` é o único caminho para `VIOLADO` | senão um dos caminhos de avaliação esquece de armar a trava e o furto se apaga sozinho |
| Proximidade se mede com `fracao_coberta_por`, nunca `sobrepoe` | a caixa de uma pessoa encosta em quase tudo no quadro; esta armadilha já apareceu três vezes |
| O quadro de análise fica limpo; quem recebe cópia é o desenho | senão as marcações desenhadas entram nas assinaturas de aparência e o sistema passa a medir o próprio desenho |
| `RegistradorTemporal.ttl_saida_s` ≤ `RastreadorPessoas.ttl_s` | a desigualdade invertida fazia a mesma pessoa abrir duas aproximações e o dossiê acusar "3 pessoas" havendo uma |
| Caixas passam por `Retangulo.de_pixels` | senão um `numpy.float32` vaza e vira BLOB no banco |
| Nada degrada em silêncio | toda falha vira aviso visível no painel |

## Testar de verdade, não só no pytest

A suíte cobre a lógica. Ela **não** cobre iluminação, foco, pose e oclusão
real. Antes de dizer que algo funciona:

1. Suba o sistema com câmera.
2. Marque um objeto e provoque o cenário — inclusive o caso ruim.
3. Confira o painel **e** o `sentinela.log`.

Há uma ferramenta para medir a qualidade da identificação de pessoas a partir
de uma sessão real:

```bash
.venv\Scripts\python.exe ferramentas/medir_identidade.py --pessoas 2
```

## Mensagens de commit

Assunto no imperativo, até 72 caracteres. Corpo explicando o problema que a
mudança resolve — não o que ela faz, que o diff já mostra.

```
Fundir identidades empatadas em vez de criar uma terceira

Quando dois candidatos empatavam, o sistema abria uma identidade nova, que
virava o confusor da decisão seguinte. Seis identidades nasceram em 44 s
assim, cada uma filha do empate anterior.

Se as duas passam do limiar e nunca apareceram juntas em cena, não são duas
pessoas parecidas — são duas entradas da mesma pessoa.
```

## Onde ler mais

| Documento | O que responde |
|---|---|
| [`README.md`](README.md) | como usar o sistema |
| [`docs/arquitetura.md`](docs/arquitetura.md) | como as peças se encaixam |
| [`docs/decisoes/`](docs/decisoes/) | por que cada decisão difícil foi tomada |
| [`docs/como-trabalhamos.md`](docs/como-trabalhamos.md) | o dia a dia da equipe |
| [`docs/scrum.md`](docs/scrum.md) | papéis, datas e Definição de Pronto |
| [`docs/backlog.md`](docs/backlog.md) | o que falta fazer |
