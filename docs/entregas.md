# Entregas da disciplina

**Engenharia: da Ideia à Concepção** · Universidade Veiga de Almeida, Campus
Tijuca · trimestre 2026.3 · turma 4169ECPM2A1 · prof. Rogerio Mandelli

Este documento liga cada tarefa exigida ao material do repositório que a
atende. A equipe monta os arquivos sem precisar reler o edital toda vez. E
confere o que ainda falta.

---

## Regras que valem para as duas entregas

- Postagem no grupo da turma no Telegram.
- Nome do arquivo: `EIC-<NN>-<AM|AN>_E-<1|2>.pdf`. O `<NN>` é o número do
  grupo e quem informa é o professor. `AM`/`AN` é turma e turno.
- Junto vai a planilha ADI de autoavaliação. O líder posta com nome e formato
  originais inalterados.
- **Atraso custa 25% da nota por dia.** Quatro dias de atraso zeram a atividade.
- A ENTREGA-1 é passaporte para a ENTREGA-2. Sem a primeira, a segunda não é
  validada.

---

## ENTREGA-1: 07/09, 3,0 pontos

Um único arquivo em formato de slide (.pdf) com as duas tarefas.

### Tarefa 1: 5W+1H · 2,0 pontos

| O edital pede | Onde está pronto |
|---|---|
| 1. Necessidade a ser atendida e problema definido | [`5w1h.md`](5w1h.md) § 1 |
| 2. Justificativa | [`5w1h.md`](5w1h.md) § 2 |
| 3. Onde ocorre o problema | [`5w1h.md`](5w1h.md) § 3 |
| 4. Quando (tempo de planejamento) | [`5w1h.md`](5w1h.md) § 4 |
| 5. Quem (partes interessadas, direta e indiretamente) | [`5w1h.md`](5w1h.md) § 5 · detalhe em [`ods11.md`](ods11.md) |
| 6. Como (possível solução) | [`5w1h.md`](5w1h.md) § 6 |

O mesmo documento traz os dois requisitos gerais do edital. Eles não são
numerados e são obrigatórios do mesmo jeito.

- Grau de inovação indicado explicitamente. Está em [`5w1h.md`](5w1h.md),
  seção "Grau de inovação".
- Materiais reciclados e/ou de baixo custo. Está em [`5w1h.md`](5w1h.md),
  seção "Materiais reciclados e de baixo custo".

### Tarefa 2: Scrum e mapa de valor · 1,0 ponto

O professor substituiu o mapa de empatia por esta dupla. Ele seguiu o formato
do exemplo prático de aula sobre a ODS 11.2 e transporte público.

| Parte | Onde está pronto |
|---|---|
| Estrutura do Scrum: papéis, eventos, artefatos | [`scrum.md`](scrum.md) |
| Como a equipe conduz cada cerimônia | [`como-trabalhamos.md`](como-trabalhamos.md) |
| Mapa de valor (produtos e serviços, aliviadores de dores, criadores de ganho) | [`ods11.md`](ods11.md), seção "Mapa de valor" |
| Perfil do usuário (tarefas, dores reais, ganhos almejados) | [`ods11.md`](ods11.md), seção "Perfil" |

> Os mapas de empatia dos três stakeholders principais ficaram em
> [`mapa-empatia.md`](mapa-empatia.md). Eles não são mais a tarefa exigida e
> foi deles que saíram as restrições do projeto. Se sobrar espaço no slide,
> vale citar um. Ele mostra de onde vieram os requisitos.

### O que ainda falta montar

- [ ] Slides em PDF com as duas tarefas e no nome padronizado.
- [ ] Nomes dos cinco no slide de capa. Erick Melogo · Hugo Martins ·
      Gustavo Carvalho · Juan Pablo · Johnny Henrique.
- [ ] Número do grupo (o professor ainda não informou).
- [ ] Planilha ADI preenchida por cada um.

---

## ENTREGA-2: 05/10, 7,0 pontos

Três arquivos e a apresentação de 12 minutos no mesmo dia.

### Tarefa 3: Sprint review, demonstração do produto · 2,0 pontos

Solução desenvolvida em formato digital com banner, infográfico ou vídeo.

| Parte | Situação |
|---|---|
| Sistema funcionando | ✅ pronto: protege objeto, alerta em segundos, monta dossiê |
| Roteiro da demonstração | ✅ em [issue #13](https://github.com/Zedianx/sentinela/issues/13) |
| Banner ou infográfico | ⬜ a produzir |
| Vídeo da demonstração | ⬜ a gravar, e serve de plano B se a câmera falhar |

O sistema tem **modo de simulação** que injeta uma pessoa virtual e aciona a
máquina de estados real sem câmera. Vale ensaiar com ele também.

### Tarefa 4: Product backlog com estimativas · 2,0 pontos

| Parte | Onde está pronto |
|---|---|
| Épicos e histórias | [`backlog.md`](backlog.md), 7 épicos e 34 histórias |
| Estimativas em pontos | [`backlog.md`](backlog.md), coluna `Pts` |
| Método de estimativa | [`como-trabalhamos.md`](como-trabalhamos.md), seção "Como estimar" |

### Tarefa 5: Sprint backlog em ferramenta · 2,0 pontos

O edital pede Trello ou aplicativo similar. A gente usa **GitHub Issues +
Milestones** e ele cumpre a mesma função. E fica junto do código.

| Parte | Onde está pronto |
|---|---|
| Quadro com as colunas | [Issues do repositório](https://github.com/Zedianx/sentinela/issues) |
| Sprints como milestones, com data e progresso | [Milestones](https://github.com/Zedianx/sentinela/milestones) |
| Como usar o quadro | [`quadro.md`](quadro.md) |
| Sprint backlogs escritos | [`backlog.md`](backlog.md) |

> **Como o professor vai ver:** o repositório é privado e o quadro vai
> **exportado em PDF** nos slides desta tarefa. Os links da tabela servem para
> a equipe e o PDF é o que vai na entrega.

### Tarefa 6: Retrospectiva da sprint · 1,0 ponto

| O edital pede | Onde está pronto |
|---|---|
| 1. Ocorrências que influenciaram positivamente (reforço positivo) | [`retrospectivas.md`](retrospectivas.md) |
| 2. O que não foi bom e merece ser aprimorado, sem culpados | [`retrospectivas.md`](retrospectivas.md) |
| 3. Plano de ação para a próxima sprint | [`retrospectivas.md`](retrospectivas.md) |

### O que ainda falta montar

- [ ] Banner ou infográfico da solução.
- [ ] Vídeo da demonstração.
- [ ] Slides em PDF com as Tarefas 4, 5 e 6 **nesta ordem**.
- [ ] Retrospectiva da Sprint 2. A da Sprint 1 será escrita em 21/09.
- [ ] Ensaiar a apresentação dentro de 12 minutos.
- [ ] Planilha ADI.

---

## Calendário

| Data | O que acontece |
|---|---|
| 01/09 – 07/09 | Sprint 0: preparar o terreno |
| **07/09** | ENTREGA-1 no Telegram · *feriado, a entrega vale mesmo assim* |
| 08/09 – 21/09 | Sprint 1: identificação de pessoas |
| 21/09 | Retrospectiva da Sprint 1 |
| 22/09 – 03/10 | Sprint 2: zonas de intrusão |
| 03/10 | Retrospectiva da Sprint 2 |
| 04/10 – 05/10 | Ensaio. Sem código novo |
| **05/10** | ENTREGA-2 + apresentação de 12 min |

---

## Pontuação

| Tarefa | Peso |
|---|---|
| **ENTREGA-1**, 30% da média | **3,0** |
| Tarefa 1: 5W+1H | 2,0 |
| Tarefa 2: Scrum e mapa de valor | 1,0 |
| **ENTREGA-2**, 70% da média | **7,0** |
| Tarefa 3: Demonstração do produto | 2,0 |
| Tarefa 4: Product backlog | 2,0 |
| Tarefa 5: Sprint backlog em ferramenta | 2,0 |
| Tarefa 6: Retrospectiva | 1,0 |

A ADI é fator individualizante de 0,0 a 1,0 e multiplica a nota do grupo. Cada
integrante pode ter fator diferente.

Há **bônus de até 1,0 ponto** (10% da média) se a ENTREGA-2 for escolhida para
a Feira Maker da UVA.

A média mínima para aprovação é **6,0** e o arredondamento vale a partir de
5,75.

---

## Pendências que dependem de decisão da equipe

1. Visibilidade do repositório, resolvido. O repositório continua privado. O
   quadro de tarefas vai exportado em PDF nos slides da Tarefa 5. Assim o
   professor vê o quadro sem que o código precise ser aberto.

2. Número do grupo, turma e turno. O professor informa o número e falta
   confirmar o turno. É `AM` de manhã ou `AN` de noite. Sem os dois, a equipe
   não monta o nome do arquivo.

3. Distribuição dos papéis. Os cinco nomes estão registrados e ninguém assumiu
   um papel do Scrum ainda. É a primeira tarefa da Sprint 0.

4. 07/09 é feriado e a entrega vale mesmo assim. O professor confirmou que a
   postagem no Telegram acontece no feriado. Não há tolerância e o atraso
   custa 25% ao dia.
