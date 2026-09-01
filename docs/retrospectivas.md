# Retrospectivas das sprints

**Entrega 2, Tarefa 6** · vale 1,0 ponto

Cada retrospectiva registra três coisas, na ordem que a disciplina pede:

1. **Reforço positivo** — ocorrências que influenciaram positivamente o
   resultado;
2. **A aprimorar** — o que não foi bom, **sem culpados nem punições**;
3. **Plano de ação** — tarefas concretas para a próxima sprint.

Formato usado: **Continuar / Parar / Começar**, uma das variações do
[funretrospectives.com](https://www.funretrospectives.com/category/retrospective/).

---

## Sprint 0 — 01/09 a 07/09

**Meta:** a equipe inteira consegue rodar o projeto e sabe o que vai construir.

### 1. Reforço positivo

**Chegamos na Sprint 0 com um sistema que já funciona.** A base do projeto —
proteção de objeto, detecção de furto, dossiê com fotos — foi construída antes
do início formal das sprints. Isso significa que as três sprints do calendário
são de melhoria e não de partida do zero, o que reduz muito o risco de chegar
em 05/10 sem nada para demonstrar.

**A decisão de medir antes de mexer se pagou.** Antes de tentar melhorar a
identificação de pessoas, construímos uma ferramenta que mede a qualidade dela
a partir de uma sessão real. O baseline mostrou 13 identidades criadas para 2
pessoas — inflação de 6,5 vezes. Sem esse número, "melhorou" seria opinião.

**A análise do log encontrou a causa certa, que não era a esperada.** A
suspeita inicial era que o descritor de aparência fosse ruim. O log mostrou o
contrário: **16 das 28 decisões estavam corretas**, com notas de 0,71 a 0,93. O
que falhava era a política — uma trava que criava identidade nova a cada empate,
e cada nova virava o confusor da seguinte. Seis identidades nasceram em 44
segundos assim. Trocar o descritor teria piorado.

**A disciplina de teste pegou defeitos que a suíte verde escondia.** Um teste de
mutação — quebrar cada regra de propósito e ver se algum teste reclama —
revelou 5 invariantes desprotegidas, incluindo uma asserção que comparava um
valor consigo mesmo e passaria com qualquer resultado.

### 2. A aprimorar

**Trabalhamos sobre a data errada.** O calendário assumia apresentação em 07/10,
quando o edital marca **05/10**. O plano previa dois dias de ensaio que não
existiam. Descoberto ao reler o edital com atenção, não por acaso.

**Documentamos o processo antes de conferir o que era pedido.** Escrevemos um
5W2H (sete perguntas) quando a disciplina pede **5W+1H** (seis), e deixamos de
fora dois requisitos obrigatórios do item 1 do edital: indicar o grau de
inovação e tratar de materiais reciclados ou de baixo custo. Também faltava a
Tarefa 2 inteira.

**Uma frase da nossa documentação contradizia a disciplina.** O texto dizia
"slide não conta como entrega" — regra saudável para a Review interna, mas o
entregável formal da disciplina **é um slide em PDF**. Quem lesse o repositório
encontraria a equipe desqualificando o formato exigido.

**Os papéis do Scrum ainda não foram definidos.** A Sprint 0 termina em 07/09 e
nenhum dos cinco nomes está no repositório. Sem Product Owner, não há quem
priorize; sem Scrum Master, não há quem conduza a Daily.

**A validação com câmera ficou pendente.** A correção da identificação está
implementada e coberta por testes, mas ninguém validou com duas pessoas reais
em frente à câmera. E este projeto já teve um caso em que a suíte inteira
passava **e** o objeto estava na mão de quem o levou.

### 3. Plano de ação para a Sprint 1

Duas ações, conforme a nossa própria regra — dez ações significam zero ações.

| # | Ação | Responsável | Prazo |
|---|---|---|---|
| 1 | Definir os cinco papéis e registrar no `scrum.md` | equipe | 07/09 |
| 2 | Conferir toda entrega contra o edital usando o [`entregas.md`](entregas.md) como checklist, **antes** de postar | Scrum Master | a cada entrega |

As demais pendências levantadas viraram **itens de backlog**, não ações da
retrospectiva: validar a identificação com câmera ([issue #6](https://github.com/Zedianx/sentinela/issues/6)),
perguntar ao professor o número do grupo e o turno, e decidir como o professor
verá o quadro de tarefas.

**Continuar** · medir antes de mexer · escrever no commit o *porquê*, não o quê
· teste de mutação ao fim de cada etapa

**Parar** · assumir requisito de memória sem reler o edital · marcar item como
pronto sem testar com câmera

**Começar** · conferir o `entregas.md` antes de cada postagem · escrever a
retrospectiva no último dia da sprint, e não depois

---

## Sprint 1 — 08/09 a 21/09

> A preencher na retrospectiva de **21/09**, logo após a Sprint Review.

### 1. Reforço positivo

*(o que funcionou e deve ser repetido)*

### 2. A aprimorar

*(o que atrapalhou — sem culpados nem punições)*

### 3. Plano de ação para a Sprint 2

| # | Ação | Responsável | Prazo |
|---|---|---|---|
| | | | |

---

## Sprint 2 — 22/09 a 03/10

> A preencher em **03/10**. É esta que vai nos slides da ENTREGA-2.

### 1. Reforço positivo

### 2. A aprimorar

### 3. Plano de ação

---

## Como conduzir a retrospectiva

Trinta minutos, logo depois da Review. O Scrum Master conduz.

1. **Cinco minutos em silêncio**, cada um escreve em três colunas: Continuar,
   Parar, Começar. Escrever antes de falar evita que a primeira opinião
   contamine as outras.
2. **Agrupar** o que se repete.
3. **Discutir** os agrupamentos maiores.
4. **Escolher no máximo duas ações**, com responsável e prazo. Dez ações
   significam zero ações.

**A regra que não se quebra:** retrospectiva não é para reclamar de pessoa, é
para melhorar o processo. *"Fulano atrasou"* não é item. *"A gente não percebeu
o atraso até o fim da sprint"* é — e a ação vira *"avisar na Daily quando um
item passar de dois dias"*.
