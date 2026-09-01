# Como trabalhamos

Manual prático da equipe. Se você nunca participou de um projeto com Scrum,
leia daqui até o fim uma vez — depois use como consulta.

O documento [`scrum.md`](scrum.md) é o **combinado**: quem faz o quê, as datas,
as regras. Este aqui é o **como**: o que você faz no primeiro dia da sprint, o que
falar na reunião, e o que fazer quando algo dá errado.

---

## A ideia em um parágrafo

Em vez de planejar tudo em setembro e entregar tudo em outubro, dividimos o
trabalho em ciclos de duas semanas chamados **sprints**. No começo de cada
sprint escolhemos um punhado de coisas para fazer; no fim, mostramos essas
coisas **funcionando**. Se algo deu errado, descobrimos em duas semanas, não em
dois meses.

O que muda na prática: ninguém trabalha sozinho por semanas e aparece com uma
surpresa no fim. Todo dia a equipe sabe onde cada um está.

---

## O ciclo

```mermaid
flowchart LR
    A[Product Backlog<br/>tudo que queremos] --> B[Planning<br/>escolhemos o que cabe]
    B --> C[Sprint Backlog<br/>o que vamos fazer<br/>nestas 2 semanas]
    C --> D[Trabalho diario<br/>+ Daily de 15 min]
    D --> E[Incremento<br/>algo que FUNCIONA]
    E --> F[Review<br/>mostramos rodando]
    F --> G[Retrospectiva<br/>o que melhorar]
    G --> B
    D -.->|item novo aparece| A
```

Repare na seta pontilhada: item novo que aparece no meio da sprint vai para o
**backlog**, não para a sprint em andamento. Isso é o que impede a sprint de
inchar até não terminar nunca.

---

## A semana típica

| Dia | O que acontece | Quanto tempo |
|---|---|---|
| **1º dia da sprint** | **Planning** — escolhemos o trabalho da sprint | 1 h |
| Dias seguintes | Trabalho + **Daily** todo dia | 15 min/dia |
| **Meio da 2ª semana** | **Refinement** — detalhamos a sprint seguinte | 30 min |
| Quinta em diante | Trabalho + Daily | 15 min/dia |
| **Último dia da sprint** | **Review** e depois **Retrospectiva** | 45 + 30 min |

Total de reunião por sprint: cerca de **4 horas em 10 dias**. O resto é
trabalho.

A Daily é no mesmo horário todo dia. Escolham um que funcione para os cinco e
não mudem — horário que muda vira horário que ninguém lembra.

---

## As reuniões, com roteiro

### Planning — 1º dia da sprint, 1 hora

**Objetivo:** sair com a lista do que vamos fazer nestas duas semanas.

Como funciona:

1. O **Product Owner** lê o objetivo da sprint em uma frase.
   *Exemplo real: "Ao fim desta sprint, o sistema reconhece a mesma pessoa
   quando ela sai e volta."*
2. Ele apresenta os itens do backlog **em ordem de importância**.
3. Para cada item, o time pergunta o que não entendeu e **estima** (ver
   "Como estimar" abaixo).
4. O time vai puxando itens até dizer "chega" — quem decide quanto cabe é
   quem vai fazer, não quem pediu.
5. Cada item puxado ganha um responsável e vai para o quadro.

**O que sai da reunião:** o Sprint Backlog escrito, com nomes.

> **Não faça:** o PO dizer "precisa caber tudo". Se não cabe, não cabe — e
> descobrir isso na segunda é muito melhor que descobrir na sexta seguinte.

### Daily — todo dia, 15 minutos

Cada pessoa responde três perguntas, em pé (a postura ajuda a não esticar):

1. O que eu terminei desde ontem?
2. O que vou fazer hoje?
3. O que está me travando?

**Exemplo bom:**

> "Ontem terminei a persistência dos pares de pessoas distintas, com teste.
> Hoje começo a fusão de identidades. Não estou travado."

**Exemplo ruim:**

> "Ontem mexi no código de pessoas. Hoje continuo."

A diferença é que o primeiro deixa qualquer um saber se pode contar com aquilo.

> **A Daily não é reunião de status para o professor.** É sincronização entre
> vocês. Se um assunto precisa de discussão, ele **sai** da Daily: os dois ou
> três interessados conversam depois. Senão os outros ficam quarenta minutos
> ouvindo um problema que não é deles.

### Refinement — meio da 2ª semana, 30 minutos

Olhamos os itens da **próxima** sprint e respondemos: está claro? dá para
estimar? falta alguma coisa antes?

Serve para o Planning não virar uma reunião de descoberta.

### Review — último dia da sprint, 45 minutos

**Mostramos o que funciona, rodando.** A Review é a demonstração ao vivo do
sistema — código no `main` que ninguém demonstrou não conta como concluído.

> Isso vale para a Review **interna** da equipe. Os artefatos que a disciplina
> pede (slides em PDF, banner, infográfico) são entregas próprias, com peso na
> nota, e estão mapeados em [`entregas.md`](entregas.md).

Roteiro:

1. Cada responsável abre o sistema e mostra o que fez.
2. O PO diz "aceito" ou "não aceito", item por item.
3. Item não aceito **volta para o backlog**. Não é fracasso — é informação.

*Exemplo de demonstração real: entrar em cena, sair, voltar três vezes, e
mostrar que o painel diz "Pessoa #1 · 3ª visita" e que o banco tem uma linha,
não três.*

### Retrospectiva — logo depois da Review, 30 minutos

Três colunas num quadro, cada um escreve:

| Continuar | Parar | Começar |
|---|---|---|
| o que funcionou | o que atrapalhou | o que queremos tentar |

Sai da reunião com **no máximo duas ações concretas**, com responsável. Dez
ações significam zero ações.

> Retrospectiva não é para reclamar de pessoa. É para melhorar o processo.
> "Fulano atrasou" não é item; "a gente não percebeu o atraso até a sexta" é —
> e a ação vira "avisar na Daily quando um item passar de dois dias".

---

## O caminho de uma tarefa

Cinco colunas no quadro. Um item anda da esquerda para a direita, nunca pula.

```mermaid
flowchart LR
    A[Backlog] --> B[Preparado]
    B --> C[Fazendo]
    C --> D[Revisao]
    D --> E[Pronto]
    D -.->|revisor pediu mudanca| C
```

| Coluna | Significa | Quem move |
|---|---|---|
| **Backlog** | queremos fazer um dia | PO |
| **Preparado** | está claro e estimado, pode começar | time, no Planning |
| **Fazendo** | alguém está trabalhando nisso agora | quem pega |
| **Revisão** | pronto, esperando outra pessoa ler | quem terminou |
| **Pronto** | passou na Definição de Pronto | o revisor |

O quadro vive nas **Issues do GitHub**, e as colunas são rótulos. O passo a
passo — como pegar um item, mandar para revisão, fechar — está em
[**O quadro de tarefas**](quadro.md).

**Regra de limite: no máximo 2 itens em "Fazendo" por pessoa.**

Isso incomoda no começo e é o ponto mais importante do quadro. Trabalho
começado e não terminado não entrega valor a ninguém — e esconde impedimento.
Se você está travado em três coisas ao mesmo tempo, ninguém percebe que você
está travado.

---

## Um exemplo completo

Como o item **"a mesma pessoa mantém o mesmo identificador"** atravessou o
fluxo de verdade neste projeto:

**1. Nasceu no backlog** porque o sistema criou 13 identidades para 2 pessoas.
O PO escreveu como valor, não como tarefa técnica:

> *Como técnico de acervo, quero que a mesma pessoa mantenha o mesmo
> identificador ao sair e voltar, para que o dossiê de furto não invente
> gente que não existe.*

**2. Ficou Preparado** quando ganhou critério de aceite verificável:

> Pessoa que entra e sai três vezes aparece como **uma** identidade com 3
> visitas. Inflação da galeria ≤ 1,5× (hoje é 6,5×).

Repare que o critério tem **número**. "Melhorar a identificação" não é critério
— não dá para dizer se aconteceu.

**3. Em Fazendo**, virou quatro tarefas menores:

- medir o baseline antes de mexer, senão "melhorou" vira opinião
- não usar pessoa cortada pela borda do quadro como amostra
- guardar no banco quem apareceu junto com quem
- fundir identidades duplicadas em vez de criar novas

**4. Em Revisão**, outra pessoa leu o código e rodou a suíte.

**5. Ainda não está Pronto** — falta a última linha da Definição de Pronto:
*funciona no sistema rodando, testado com câmera*. Os testes passam, mas
ninguém validou com duas pessoas reais na frente da câmera.

Esse último passo não é burocracia. Este projeto já teve um caso em que a suíte
inteira passava **e** o objeto estava na mão de quem o levou, com o painel
dizendo "monitorando". Teste verde não é prova de que funciona.

---

## Como estimar

Usamos pontos, não horas. Pontos medem **tamanho relativo**, e a pergunta é
"isso é maior ou menor que aquilo?", não "quantas horas leva?".

Por que não horas: cinco pessoas com experiências diferentes dão estimativas
diferentes em horas para a mesma coisa, e ninguém acerta. Tamanho relativo é
mais fácil de acertar, e é o que precisamos para saber quanto cabe na sprint.

| Pontos | Tamanho | Exemplo deste projeto |
|---|---|---|
| **1** | trivial | mensagem clara quando a porta já está em uso |
| **2** | pequeno | câmera plugada depois aparecer na lista |
| **3** | uma tarde | não amostrar pessoa cortada pela borda |
| **5** | um ou dois dias | ferramenta de medição da identificação |
| **8** | quase a sprint inteira de uma pessoa | fundir identidades duplicadas |
| **13** | **grande demais** | quebre em itens menores antes de estimar |

**Como estimar em grupo (Planning Poker):**

1. O PO lê o item.
2. Todo mundo pensa e mostra o número **ao mesmo tempo** — para ninguém ser
   influenciado pelo primeiro que falar.
3. Se os números baterem, anota e segue.
4. Se alguém disse 2 e outro disse 8, **esses dois explicam por quê**. Quase
   sempre um deles sabe algo que o outro não sabia. Estima de novo.

A discordância é o valor da técnica. Um "2 contra 8" quase sempre significa que
o item não está claro o bastante.

---

## Situações comuns

**"Terminei minha tarefa, e agora?"**
Move para Revisão, avisa alguém para revisar, e puxa o próximo item **do topo**
do Preparado — não o que você acha mais interessante. A ordem é do PO.

**"Estou travado há duas horas."**
Fala na Daily seguinte. Se não pode esperar até lá, chama alguém agora. Ficar
travado em silêncio é o único erro que não tem desculpa aqui.

**"Descobri que o item é bem maior do que estimamos."**
Avisa na Daily. O time decide: quebra o item, tira outra coisa da sprint, ou
aceita que não vai terminar. As três são respostas válidas — esconder não é.

**"Apareceu uma ideia nova ótima no meio da sprint."**
Vai para o Backlog. O PO decide se entra na próxima. A sprint em andamento não
muda; se mudar, ela nunca termina.

**"O PO quer trocar a prioridade no meio da sprint."**
Só acontece se algo estiver realmente quebrado. Nesse caso é o Scrum Master que
conduz: tira um item de tamanho equivalente para o novo entrar.

**"Ninguém revisou meu código há dois dias."**
Isso é um impedimento e vale falar na Daily. Código parado em Revisão não é
código pronto.

**"Não vou conseguir trabalhar esta semana."**
Avisa **antes**, não depois. O time redistribui. Nenhuma área tem dono único
justamente por isso.

---

## Antes de dizer que terminou

A [Definição de Pronto](scrum.md), em resumo:

- [ ] Tem teste automatizado, e ele **falhava antes** da sua mudança
- [ ] A suíte inteira passa: `.venv\Scripts\python.exe -m pytest tests/ -q`
- [ ] Outra pessoa leu o código
- [ ] Funciona no sistema rodando, testado com câmera
- [ ] Está no `main`, com mensagem de commit que explica o **porquê**
- [ ] Se mudou algo visível, a documentação foi junto

O passo a passo técnico — como criar a branch, escrever o teste, fazer o commit
— está em [`CONTRIBUTING.md`](../CONTRIBUTING.md).

---

## O que medimos

No fim de cada sprint anotamos três números. Não é para cobrar ninguém: é para
o Planning seguinte ser baseado em fato, não em otimismo.

| | O quê |
|---|---|
| **Velocidade** | pontos concluídos na sprint |
| **Itens não terminados** | quantos voltaram para o backlog |
| **Ações da retrospectiva** | quantas realmente aconteceram |

A velocidade da primeira sprint é um chute. A da segunda já vale como
referência. **Velocidade não é meta** — subir o número forçando qualidade é a
forma mais fácil de estragar o processo.

---

## Glossário

| Termo | O que é |
|---|---|
| **Sprint** | ciclo de duas semanas com uma entrega funcionando no fim |
| **Product Backlog** | lista de tudo que queremos, em ordem de importância |
| **Sprint Backlog** | o pedaço que escolhemos para esta sprint |
| **Incremento** | o que funciona ao fim da sprint, somado ao que já funcionava |
| **História de usuário** | item escrito como valor: "como X, quero Y, para Z" |
| **Ponto de história** | unidade de tamanho relativo, não de tempo |
| **Impedimento** | qualquer coisa que trava alguém e que a equipe pode remover |
| **Definição de Pronto** | a lista que todo item cumpre antes de sair do quadro |
| **Velocidade** | pontos que a equipe conclui por sprint |
