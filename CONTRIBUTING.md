# Como trabalhar neste projeto

Guia para quem vai mexer no código. Assume que você programa e não conhece este
sistema nem as armadilhas que ele já pisou.

## Preparar a máquina

```bash
git clone https://github.com/Zedianx/sentinela.git
cd sentinela
```

No Windows o `iniciar.bat` faz o resto. Ele cria o ambiente Python e instala as
dependências e sobe o sistema. No Linux ou macOS use o `iniciar.sh`.

A primeira execução baixa cerca de 2 GB de dependências e 6 MB do modelo de
detecção. Depois disso o sistema roda sem internet. Ele desliga sozinho as idas
à rede assim que percebe que os modelos já estão na pasta.

Painel em `http://localhost:8000`.

### Uma armadilha de instalação

`opencv-python` e `opencv-contrib-python` brigam pelo mesmo módulo `cv2` e o
projeto precisa do **contrib**. É dele que vem o rastreador CSRT. Se algo
instalar o primeiro, o rastreador some sem erro claro. Os scripts de
inicialização removem o conflitante à força. Se você instalar dependências à
mão, faça o mesmo.

## Rodar os testes

```bash
python -m pytest tests/ -q          # tudo
.venv\Scripts\python.exe -m pytest tests/ -v -k pessoa # um recorte
```

A suíte não abre câmera, não carrega modelo e não acessa a rede. Roda em
segundos. Se demorar minutos, algo está carregando o que não devia.

## O ciclo de trabalho

1. Branch a partir do `main` com nome que diga o assunto.
   `git checkout -b identidade-pessoas`
2. Escreva o teste primeiro e rode para vê-lo falhar. Um teste que nunca falhou
   não prova nada.
3. Implemente o mínimo para o teste passar.
4. Rode a suíte inteira.
5. Faça o commit com mensagem que explica o *porquê*.
6. Abra o pull request e peça revisão de alguém da equipe.

Nada entra no `main` sem teste e sem revisão. Isso não é burocracia, o sistema
já teve uma falha em que a suíte passava e o objeto estava na mão de quem o
levou.

## Convenções

**Tudo em português.** Nome de módulo e classe e função e variável. Docstring,
comentário e mensagem de log. Chave de JSON e coluna de banco. Assim qualquer
pessoa da equipe lê o código na mesma língua em que discute o problema.

**O tempo entra por parâmetro.** Nenhum módulo de lógica chama `time.time()`.
Quem precisa do relógio recebe `agora: float`. É o que permite testar um
cenário de 26 segundos sem esperar 26 segundos.

**Módulos puros continuam puros.** `geometria.py` e `rotulos.py` e
`identidades.py` e `registrador.py` não importam OpenCV, não fazem I/O e não
conhecem HTTP nem banco. Se você precisa de OpenCV neles, o desenho está
errado. A operação pertence a outro lugar.

**Comentário diz por quê, não o quê.** A linha já mostra o que faz. O
comentário existe para registrar a decisão e de preferência o modo de falha que
ela evita.

```python
# Cobrir o objeto é diferente de encostar nele. A caixa de uma pessoa
# ocupa meio quadro e toca quase tudo. Exigir cobertura real evita que
# a simples presença de alguém congele a detecção para sempre. É
# justamente com alguém em cena que um furto acontece.
```

**Número em comentário é medido, com a origem.** "É lento" não ajuda ninguém.
"28 ms nesta máquina, medido com o servidor parado" ajuda.

## Como escrever um teste aqui

O padrão da casa é a docstring contar o incidente que motivou o teste.

```python
def test_objeto_minusculo_e_declarado_nao_identificavel():
    """O fone do teste real tinha 26x16 px. O retrato é reamostrado para
    64x64, então cada pixel dele vinha de 0,4 px real: um retrato
    INTERPOLADO, não medido. Aceitar isso em silêncio foi o que deixou um
    furto real passar como 'tudo certo'."""
```

Quem ler daqui a seis meses vai entender por que aquela linha não pode ser
apagada. Uma docstring que só repete o nome da função não informa nada.

Os testes usam dublês locais e roteirizados e não usam biblioteca de mock. As
cenas são geradas por função e usam quadros sintéticos que exercitam de verdade
o descritor (fundo chapado tem Laplaciano zero e não testa nada).

E teste nunca toca arquivo real. Vale `Config(caminho=tmp_path / "config.yaml")`
e `Armazenamento(tmp_path / "t.db", tmp_path / "s")`.

## Por onde começar a ler o código

São 5.500 linhas e a ordem em que você lê muda tudo. O caminho natural
parece ser `app/main.py`, mas ele tem 78 linhas quase vazias e joga você
direto no `api.py`, que tem 1.143 e é o mais difícil de todos. É a pior
ordem possível.

Leia nesta ordem e cada arquivo vai explicar o próximo.

| # | Arquivo | Linhas | O que você aprende ali |
|---|---|---|---|
| 1 | [`app/geometria.py`](app/geometria.py) | 103 | o vocabulário. Retângulo normalizado, `fracao_coberta_por` e por que ele não é `sobrepoe` |
| 2 | [`app/guardiao.py`](app/guardiao.py) | 500 | a máquina de estados, a histerese e o ponto único de entrada em `VIOLADO` |
| 3 | [`app/rastreador.py`](app/rastreador.py) | 935 | as duas perguntas que decidem furto, e o anel que responde a segunda |
| 4 | `app/api.py`, só o `_tick` | 1.143 | a cola. Como um ciclo de análise junta detector, rastreador e guardião |
| 5 | [`web/app.js`](web/app.js) | 978 | o que o painel faz com o JSON, e o contrato que o `tests/test_api.py` trava |

Os módulos puros são `geometria.py`, `rotulos.py`, `identidades.py` e
`registrador.py`. Eles não importam OpenCV e não fazem entrada nem saída, e
por isso dá para ler e testar cada um sozinho. Comece por eles se a
arquitetura ainda não fizer sentido.

Duas coisas que valem ler antes de mexer em qualquer thread. O comentário
dos locks no `__init__` do `Sistema` em `app/api.py` diz qual trava guarda o
quê e em que ordem pegar. E a seção de concorrência do
[`docs/arquitetura.md`](docs/arquitetura.md) mostra as cinco threads.

## Invariantes que não se quebram

Se você precisar violar alguma destas, pare e converse com a equipe. Cada uma
existe por causa de um defeito que já aconteceu.

| Invariante | Por quê |
|---|---|
| `_transicionar` é o único caminho para `VIOLADO` | senão um dos caminhos de avaliação esquece de armar a trava e o furto se apaga sozinho |
| Proximidade se mede com `fracao_coberta_por`, nunca `sobrepoe` | a caixa de uma pessoa encosta em quase tudo no quadro, e esta armadilha já apareceu três vezes |
| O quadro de análise fica limpo, e quem recebe cópia é o desenho | senão as marcações desenhadas entram nas assinaturas de aparência e o sistema passa a medir o próprio desenho |
| `RegistradorTemporal.ttl_saida_s` ≤ `RastreadorPessoas.ttl_s` | a desigualdade invertida fazia a mesma pessoa abrir duas aproximações e o dossiê acusar "3 pessoas" havendo uma |
| Caixas passam por `Retangulo.de_pixels` | senão um `numpy.float32` vaza e vira BLOB no banco |
| `RegistradorTemporal.memoria_presenca_s` ≥ `alertas.janela_suspeitos_s` | o dossiê pede as presenças da janela e o registrador já apagou o que passou da memória, então subir uma sem a outra encolhe o dossiê sem avisar |
| Locks sempre nesta ordem, `_lock_estado` > `_lock` > `Armazenamento._lock` > `Config._lock` | a ordem inversa trava o sistema, e o travamento só aparece com duas abas do painel abertas |
| Tipo de evento novo entra nos sete lugares de uma vez | o mapa em `guardiao._evento_transicao` lista os outros seis, e esquecer o `gravidade` do `app.js` faz o som nunca tocar |
| Nada degrada em silêncio | toda falha vira aviso visível no painel |

## Testar de verdade, não só no pytest

A suíte cobre a lógica. Ela não cobre iluminação e foco e pose e oclusão real.
Antes de dizer que algo funciona, faça três coisas.

1. Suba o sistema com câmera.
2. Marque um objeto e provoque o cenário, inclusive o caso ruim.
3. Confira o painel e também o `sentinela.log`.

Há uma ferramenta para medir a qualidade da identificação de pessoas a partir
de uma sessão real.

```bash
.venv\Scripts\python.exe ferramentas/medir_identidade.py --pessoas 2
```

## Mensagens de commit

Assunto no imperativo e até 72 caracteres. No corpo vem o problema que a
mudança resolve. O que ela faz o diff já mostra.

```
Fundir identidades empatadas em vez de criar uma terceira

Quando dois candidatos empatavam, o sistema abria uma identidade nova, que
virava o confusor da decisão seguinte. Seis identidades nasceram em 44 s
assim, cada uma filha do empate anterior.

Se as duas passam do limiar e nunca apareceram juntas em cena, não são duas
pessoas parecidas. São duas entradas da mesma pessoa.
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
| [`docs/estilo.md`](docs/estilo.md) | como a gente escreve, e como conferir |
| [`docs/contrato-api.md`](docs/contrato-api.md) | o que o painel lê do servidor |
