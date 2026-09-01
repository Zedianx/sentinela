# Retrospectivas das sprints

**Entrega 2 · Tarefa 6** · vale 1,0 ponto

Cada retrospectiva registra três coisas na ordem que a disciplina pede.

1. Reforço positivo: ocorrências que influenciaram positivamente o resultado.
2. A aprimorar: o que não foi bom, sem culpados nem punições.
3. Plano de ação: tarefas concretas para a próxima sprint.

Formato usado: **Continuar / Parar / Começar**. É uma das variações do
[funretrospectives.com](https://www.funretrospectives.com/category/retrospective/).

---

## Sprint 0: 01/09 a 07/09

Meta: a equipe inteira consegue rodar o projeto e sabe o que vai construir.

### 1. Reforço positivo

Chegamos na Sprint 0 com um sistema que já funciona. A base do projeto ficou
pronta antes do início formal das sprints. Ela tem proteção de objeto,
detecção de furto e dossiê com fotos. As três sprints do calendário são de
melhoria e não de partida do zero. Isso reduz muito o risco de chegar em 05/10
sem nada para demonstrar.

A decisão de medir antes de mexer se pagou. Antes de mexer na identificação de
pessoas, a gente construiu uma ferramenta. Ela mede a qualidade da
identificação a partir de uma sessão real. O baseline mostrou 13 identidades
criadas para 2 pessoas. É uma inflação de 6,5 vezes. Sem esse número,
"melhorou" seria opinião.

A análise do log encontrou uma causa que ninguém esperava. A suspeita inicial
era que o descritor de aparência fosse ruim. O log mostrou o contrário.
**16 das 28 decisões estavam corretas** e com notas de 0,71 a 0,93. O que
falhava era a política. Uma trava criava identidade nova a cada empate e cada
nova virava o confusor da seguinte. Seis identidades nasceram em 44 segundos
assim. Trocar o descritor teria piorado.

A disciplina de teste pegou defeitos que a suíte verde escondia. Um teste de
mutação quebra cada regra de propósito e vê se algum teste reclama. Ele
revelou 5 invariantes desprotegidas. Uma delas era uma asserção que comparava
um valor consigo mesmo e passaria com qualquer resultado.

### 2. A aprimorar

A gente trabalhou sobre a data errada. O calendário assumia apresentação em
07/10 e o edital marca **05/10**. O plano previa dois dias de ensaio que não
existiam. Descobrimos relendo o edital com atenção e não por acaso.

A gente documentou o processo antes de conferir o que era pedido. Escrevemos
um 5W2H de sete perguntas quando a disciplina pede 5W+1H de seis. E deixamos
de fora dois requisitos obrigatórios do item 1 do edital. Faltou indicar o
grau de inovação e tratar de materiais reciclados ou de baixo custo. Faltava
também a Tarefa 2 inteira.

Uma frase da nossa documentação contradizia a disciplina. O texto dizia "slide
não conta como entrega". A regra é saudável para a Review interna, só que o
entregável formal da disciplina **é um slide em PDF**. Quem lesse o
repositório encontraria a equipe desqualificando o formato exigido.

Os papéis do Scrum ainda não foram definidos. A Sprint 0 termina em 07/09 e
nenhum dos cinco nomes está no repositório. Sem Product Owner, não há quem
priorize. E sem Scrum Master, não há quem conduza a Daily.

A validação com câmera ficou pendente. A correção da identificação está
implementada e coberta por testes. E ninguém validou com duas pessoas reais em
frente à câmera.

Este projeto já teve um caso em que a suíte inteira passava e o objeto estava
na mão de quem o levou.

### 3. Plano de ação para a Sprint 1

Duas ações, conforme a nossa própria regra. Dez ações significam zero ações.

| # | Ação | Responsável | Prazo |
|---|---|---|---|
| 1 | Definir os cinco papéis e registrar no `scrum.md` | equipe | 07/09 |
| 2 | Conferir toda entrega contra o edital usando o [`entregas.md`](entregas.md) como checklist, **antes** de postar | Scrum Master | a cada entrega |

As demais pendências levantadas viraram itens de backlog e não ações desta
retrospectiva. Uma é validar a identificação com câmera
([issue #6](https://github.com/Zedianx/sentinela/issues/6)). Outra é perguntar
ao professor o número do grupo e o turno. E a terceira é decidir como o
professor verá o quadro de tarefas.

**Continuar** · medir antes de mexer · escrever no commit o *porquê* e não o
quê · teste de mutação ao fim de cada etapa.

**Parar** · assumir requisito de memória sem reler o edital · marcar item como
pronto sem testar com câmera.

**Começar** · conferir o `entregas.md` antes de cada postagem · escrever a
retrospectiva no último dia da sprint e não depois.

---

## Sprint 1: 08/09 a 21/09

> A preencher na retrospectiva de **21/09**, logo após a Sprint Review.

### 1. Reforço positivo

*(o que funcionou e deve ser repetido)*

### 2. A aprimorar

*(o que atrapalhou, sem culpados nem punições)*

### 3. Plano de ação para a Sprint 2

| # | Ação | Responsável | Prazo |
|---|---|---|---|
| | | | |

---

## Sprint 2: 22/09 a 03/10

> A preencher em **03/10**. É esta que vai nos slides da ENTREGA-2.

### 1. Reforço positivo

### 2. A aprimorar

### 3. Plano de ação

---

## Como conduzir a retrospectiva

Trinta minutos e logo depois da Review. O Scrum Master conduz.

1. Cinco minutos em silêncio e cada um escrevendo em três colunas. As colunas
   são Continuar, Parar e Começar. Escrever antes de falar evita que a
   primeira opinião contamine as outras.
2. Agrupar o que se repete.
3. Discutir os agrupamentos maiores.
4. Escolher **no máximo duas ações** com responsável e prazo. Dez ações
   significam zero ações.

Tem uma regra que não se quebra. Retrospectiva serve para melhorar o processo
e não para reclamar de pessoa. *"Fulano atrasou"* não vira item. *"A gente não
percebeu o atraso até o fim da sprint"* vira. E a ação que sai dele é
*"avisar na Daily quando um item passar de dois dias"*.
