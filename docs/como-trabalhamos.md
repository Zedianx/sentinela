# Como trabalhamos

Manual prático da equipe. Quem nunca participou de um projeto com Scrum lê
daqui até o fim uma vez. Depois isso aqui vira consulta.

O documento [`scrum.md`](scrum.md) é o **combinado**. Ele diz quem faz o quê e
guarda as datas e as regras. Este aqui é o **como**. Ele conta o que você faz
no primeiro dia da sprint e o que falar na reunião. Conta também o que fazer
quando algo dá errado.

---

## A ideia em um parágrafo

A gente não planeja tudo em setembro para entregar tudo em outubro. O trabalho
vai em ciclos de duas semanas chamados **sprints**. No começo de cada sprint
escolhemos um punhado de coisas para fazer. No fim mostramos essas coisas
funcionando. Se algo deu errado, a gente descobre em duas semanas e não em
dois meses.

Na prática ninguém trabalha sozinho por semanas e aparece com uma surpresa no
fim. Todo dia a equipe sabe onde cada um está.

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

A seta pontilhada é o detalhe que costuma passar batido. Item novo que aparece
no meio da sprint vai para o backlog e não para a sprint em andamento. É o que
impede a sprint de inchar até não terminar nunca.

---

## A semana típica

| Dia | O que acontece | Quanto tempo |
|---|---|---|
| 1º dia da sprint | **Planning**, escolhemos o trabalho da sprint | 1 h |
| Dias seguintes | Trabalho + **Daily** todo dia | 15 min/dia |
| Meio da 2ª semana | **Refinement**, detalhamos a sprint seguinte | 30 min |
| Quinta em diante | Trabalho + Daily | 15 min/dia |
| Último dia da sprint | **Review** e depois **Retrospectiva** | 45 + 30 min |

Reunião come cerca de **4 horas em 10 dias** de sprint. O resto é trabalho.

A Daily é no mesmo horário todo dia. A gente escolhe um horário que funcione
para os cinco e não muda mais. Horário que muda vira horário que ninguém
lembra.

---

## As reuniões, com roteiro

### Planning: 1º dia da sprint, 1 hora

Objetivo: sair com a lista do que vamos fazer nestas duas semanas.

Como funciona:

1. O **Product Owner** lê o objetivo da sprint em uma frase.
   *Exemplo real: "Ao fim desta sprint o sistema reconhece a mesma pessoa
   quando ela sai e volta."*
2. Ele apresenta os itens do backlog em ordem de importância.
3. Para cada item o time pergunta o que não entendeu e estima (ver "Como
   estimar" abaixo).
4. O time vai puxando itens até dizer "chega". Quem decide quanto cabe é quem
   vai fazer e não quem pediu.
5. Cada item puxado ganha um responsável e vai para o quadro.

Da reunião sai o Sprint Backlog escrito e com nome em cada item.

> **Não faça:** o PO dizer "precisa caber tudo". Se não cabe, não cabe. E
> descobrir isso na segunda é muito melhor que descobrir na sexta seguinte.

### Daily: todo dia, 15 minutos

Cada pessoa responde três perguntas de pé. A postura ajuda a não esticar a
reunião.

1. O que eu terminei desde ontem?
2. O que vou fazer hoje?
3. O que está me travando?

**Exemplo bom:**

> "Ontem terminei a persistência dos pares de pessoas distintas, com teste.
> Hoje começo a fusão de identidades. Não estou travado."

**Exemplo ruim:**

> "Ontem mexi no código de pessoas. Hoje continuo."

A diferença é que o primeiro deixa qualquer um saber se pode contar com aquilo.

> A Daily existe para vocês se sincronizarem. Ninguém está prestando contas ao
> professor ali. Se um assunto precisa de discussão, ele sai da Daily e os dois
> ou três interessados conversam depois. Senão os outros ficam quarenta minutos
> ouvindo um problema que não é deles.

### Refinement: meio da 2ª semana, 30 minutos

Olhamos os itens da próxima sprint e perguntamos se está claro e se dá para
estimar e se falta alguma coisa antes.

Serve para o Planning não virar uma reunião de descoberta.

### Review: último dia da sprint, 45 minutos

Mostramos o que funciona rodando. A Review é a demonstração ao vivo do sistema
e código no `main` que ninguém demonstrou não conta como concluído.

> Isso vale para a Review interna da equipe. Os artefatos que a disciplina pede
> (slides em PDF, banner, infográfico) são entregas próprias e têm peso na
> nota, e estão mapeados em [`entregas.md`](entregas.md).

Roteiro:

1. Cada responsável abre o sistema e mostra o que fez.
2. O PO diz "aceito" ou "não aceito" item por item.
3. Item não aceito volta para o backlog. Isso acontece e o que a recusa ensina
   costuma valer mais do que a marcação de concluído.

*Numa demonstração real a pessoa entra em cena, sai e volta três vezes. Depois
mostra que o painel diz "Pessoa #1 · 3ª visita" e que o banco tem uma linha e
não três.*

### Retrospectiva: logo depois da Review, 30 minutos

São três colunas num quadro e todo mundo escreve nas três.

| Continuar | Parar | Começar |
|---|---|---|
| o que funcionou | o que atrapalhou | o que queremos tentar |

A reunião sai com **no máximo duas ações concretas** e cada uma tem
responsável. Dez ações significam zero ações.

> Retrospectiva não é para reclamar de pessoa. É para melhorar o processo.
> "Fulano atrasou" não vira item. "A gente não percebeu o atraso até a sexta"
> vira, e a ação que sai dele é "avisar na Daily quando um item passar de dois
> dias".

---

## O caminho de uma tarefa

Cinco colunas no quadro. Um item anda da esquerda para a direita e nunca pula.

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
| Backlog | queremos fazer um dia | PO |
| Preparado | está claro e estimado, pode começar | time, no Planning |
| Fazendo | alguém está trabalhando nisso agora | quem pega |
| Revisão | pronto, esperando outra pessoa ler | quem terminou |
| Pronto | passou na Definição de Pronto | o revisor |

O quadro vive nas Issues do GitHub e as colunas são rótulos. O passo a passo de
pegar um item, mandar para revisão e fechar está em
[O quadro de tarefas](quadro.md).

Regra de limite: **no máximo 2 itens em "Fazendo" por pessoa**.

Isso incomoda no começo e é o ponto mais importante do quadro. Trabalho
começado e não terminado não entrega valor a ninguém e ainda esconde
impedimento. Se você está travado em três coisas ao mesmo tempo, ninguém
percebe que você está travado.

---

## Um exemplo completo

O item "a mesma pessoa mantém o mesmo identificador" atravessou o fluxo de
verdade neste projeto e o caminho foi assim.

**1. Nasceu no backlog** porque o sistema criou 13 identidades para 2 pessoas.
O PO escreveu o item como valor e não como tarefa técnica.

> *Como técnico de acervo, quero que a mesma pessoa mantenha o mesmo
> identificador ao sair e voltar, para que o dossiê de furto não invente
> gente que não existe.*

**2. Ficou Preparado** quando ganhou um critério de aceite verificável.

> Pessoa que entra e sai três vezes aparece como uma identidade com 3
> visitas. Inflação da galeria ≤ 1,5× (hoje é 6,5×).

O critério tem número e é isso que o torna verificável. "Melhorar a
identificação" não serve porque não dá para dizer se aconteceu.

**3. Em Fazendo** o item virou quatro tarefas menores.

- medir o baseline antes de mexer, senão "melhorou" vira opinião
- não usar pessoa cortada pela borda do quadro como amostra
- guardar no banco quem apareceu junto com quem
- fundir identidades duplicadas em vez de criar novas

**4. Em Revisão** outra pessoa leu o código e rodou a suíte.

**5. Ainda não está Pronto.** Falta a última linha da Definição de Pronto e ela
diz *funciona no sistema rodando, testado com câmera*. Os testes passam, só
que ninguém validou com duas pessoas reais na frente da câmera.

Esse último passo não é burocracia. Este projeto já teve um caso em que a suíte
inteira passava. O objeto estava na mão de quem o levou e o painel dizia
"monitorando". Teste verde não é prova de que funciona.

---

## Como estimar

Usamos pontos e não horas. Pontos medem tamanho relativo e a pergunta é "isso é
maior ou menor que aquilo?" e não "quantas horas leva?".

Cinco pessoas com experiências diferentes dão estimativas diferentes em horas
para a mesma coisa e ninguém acerta. Tamanho relativo é mais fácil de acertar e
é o que precisamos para saber quanto cabe na sprint.

| Pontos | Tamanho | Exemplo deste projeto |
|---|---|---|
| 1 | trivial | mensagem clara quando a porta já está em uso |
| 2 | pequeno | câmera plugada depois aparecer na lista |
| 3 | uma tarde | não amostrar pessoa cortada pela borda |
| 5 | um ou dois dias | ferramenta de medição da identificação |
| 8 | quase a sprint inteira de uma pessoa | fundir identidades duplicadas |
| 13 | **grande demais** | quebre em itens menores antes de estimar |

**Como estimar em grupo (Planning Poker):**

1. O PO lê o item.
2. Todo mundo pensa e mostra o número ao mesmo tempo para ninguém ser
   influenciado pelo primeiro que falar.
3. Se os números baterem, a gente anota e segue.
4. Se alguém disse 2 e outro disse 8, esses dois explicam por quê. Quase sempre
   um deles sabe algo que o outro não sabia. Aí todo mundo estima de novo.

A discordância é o valor da técnica. Um "2 contra 8" quase sempre significa que
o item não está claro o bastante.

---

## Situações comuns

**"Terminei minha tarefa, e agora?"**
Você move para Revisão e avisa alguém para revisar. Depois puxa o próximo item
do topo do Preparado e não o que você acha mais interessante. A ordem é do PO.

**"Estou travado há duas horas."**
O lugar disso é a Daily seguinte. Se não dá para esperar até lá, você chama
alguém agora. Ficar travado em silêncio é o único erro que não tem desculpa
aqui.

**"Descobri que o item é bem maior do que estimamos."**
Isso vai para a Daily. O time decide se quebra o item ou se tira outra coisa da
sprint ou se aceita que não vai terminar. Qualquer uma dessas três serve. O
problema é ficar quieto até a Review.

**"Apareceu uma ideia nova ótima no meio da sprint."**
Ela vai para o Backlog. O PO decide se entra na próxima. A sprint em andamento
não muda e se mudar ela nunca termina.

**"O PO quer trocar a prioridade no meio da sprint."**
Só acontece se algo estiver realmente quebrado. Nesse caso quem conduz é o
Scrum Master e ele tira um item de tamanho equivalente para o novo entrar.

**"Ninguém revisou meu código há dois dias."**
Isso é um impedimento e vale falar na Daily. Código parado em Revisão não é
código pronto.

**"Não vou conseguir trabalhar esta semana."**
Você avisa antes e não depois. O time redistribui. Nenhuma área tem dono único
justamente por isso.

---

## Antes de dizer que terminou

Esta é a [Definição de Pronto](scrum.md) resumida.

- [ ] Tem teste automatizado e ele falhava antes da sua mudança
- [ ] A suíte inteira passa com `.venv\Scripts\python.exe -m pytest tests/ -q`
- [ ] Outra pessoa leu o código
- [ ] Funciona no sistema rodando, testado com câmera
- [ ] Está no `main` com mensagem de commit que explica o **porquê**
- [ ] Se mudou algo visível, a documentação foi junto

O passo a passo técnico está em [`CONTRIBUTING.md`](../CONTRIBUTING.md) e vai
da branch ao commit.

---

## O que medimos

No fim de cada sprint anotamos três números. Ninguém vai ser cobrado por eles.
Eles servem para o Planning seguinte partir do que aconteceu de verdade.

| | O quê |
|---|---|
| Velocidade | pontos concluídos na sprint |
| Itens não terminados | quantos voltaram para o backlog |
| Ações da retrospectiva | quantas realmente aconteceram |

A velocidade da primeira sprint é um chute. A da segunda já vale como
referência. Velocidade não é meta e subir o número forçando qualidade é a forma
mais fácil de estragar o processo.

---

## Glossário

| Termo | O que é |
|---|---|
| Sprint | ciclo de duas semanas com uma entrega funcionando no fim |
| Product Backlog | lista de tudo que queremos, em ordem de importância |
| Sprint Backlog | o pedaço que escolhemos para esta sprint |
| Incremento | o que funciona ao fim da sprint, somado ao que já funcionava |
| História de usuário | item escrito como valor: "como X, quero Y, para Z" |
| Ponto de história | unidade de tamanho relativo, não de tempo |
| Impedimento | qualquer coisa que trava alguém e que a equipe pode remover |
| Definição de Pronto | a lista que todo item cumpre antes de sair do quadro |
| Velocidade | pontos que a equipe conclui por sprint |
