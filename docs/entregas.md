# Entregas da disciplina

**Engenharia: da Ideia à Concepção** · Universidade Veiga de Almeida — Campus
Tijuca · trimestre 2026.3 · turma 4169ECPM2A1 · prof. Rogerio Mandelli

Este documento mapeia **cada tarefa exigida** ao material do repositório que a
atende. Serve para a equipe montar os arquivos sem precisar reler o edital, e
para conferir o que ainda falta.

---

## Regras que valem para as duas entregas

- Postagem no grupo da turma no **Telegram**.
- Nome do arquivo: `EIC-<NN>-<AM|AN>_E-<1|2>.pdf`, onde `<NN>` é o número do
  grupo (informado pelo professor) e `AM`/`AN` é turma e turno.
- Junto vai a planilha **ADI** (autoavaliação), com nome e formato originais
  **inalterados**, postada pelo líder.
- **Atraso custa 25% da nota por dia.** Quatro dias de atraso zeram a atividade.
- A **ENTREGA-1 é passaporte para a ENTREGA-2**: sem a primeira, a segunda não
  é validada.

---

## ENTREGA-1 — 07/09 — 3,0 pontos

Um único arquivo em formato de **slide (.pdf)**, com duas tarefas.

### Tarefa 1 — 5W+1H · 2,0 pontos

| O edital pede | Onde está pronto |
|---|---|
| 1. Necessidade a ser atendida e problema definido | [`5w1h.md`](5w1h.md) § 1 |
| 2. Justificativa | [`5w1h.md`](5w1h.md) § 2 |
| 3. Onde ocorre o problema | [`5w1h.md`](5w1h.md) § 3 |
| 4. Quando (tempo de planejamento) | [`5w1h.md`](5w1h.md) § 4 |
| 5. Quem (partes interessadas, direta e indiretamente) | [`5w1h.md`](5w1h.md) § 5 · detalhe em [`ods11.md`](ods11.md) |
| 6. Como (possível solução) | [`5w1h.md`](5w1h.md) § 6 |

O mesmo documento traz os dois requisitos gerais do edital, que não são
numerados mas são obrigatórios:

- **Grau de inovação, indicado explicitamente** — [`5w1h.md`](5w1h.md), seção
  "Grau de inovação"
- **Materiais reciclados e/ou de baixo custo** — [`5w1h.md`](5w1h.md), seção
  "Materiais reciclados e de baixo custo"

### Tarefa 2 — Scrum e mapa de valor · 1,0 ponto

O professor substituiu o mapa de empatia por esta dupla, seguindo o formato do
exemplo prático apresentado em aula (ODS 11.2, transporte público).

| Parte | Onde está pronto |
|---|---|
| Estrutura do Scrum: papéis, eventos, artefatos | [`scrum.md`](scrum.md) |
| Como a equipe conduz cada cerimônia | [`como-trabalhamos.md`](como-trabalhamos.md) |
| **Mapa de valor** (produtos e serviços, aliviadores de dores, criadores de ganho) | [`ods11.md`](ods11.md), seção "Mapa de valor" |
| **Perfil** do usuário (tarefas, dores reais, ganhos almejados) | [`ods11.md`](ods11.md), seção "Perfil" |

> Os **mapas de empatia** dos três stakeholders principais ficaram em
> [`mapa-empatia.md`](mapa-empatia.md). Não são mais a tarefa exigida, mas foram
> eles que produziram as restrições do projeto — vale citar um no slide se
> sobrar espaço, porque mostra de onde vieram os requisitos.

### O que ainda falta montar

- [ ] Slides em PDF com as duas tarefas, no nome padronizado
- [ ] Nomes no slide de capa: Erick Melogo, Hugo Martins, Gustavo Carvalho, Juan Pablo, Johnny Henrique
- [ ] Número do grupo (aguardando o professor)
- [ ] Planilha ADI preenchida por cada um

---

## ENTREGA-2 — 05/10 — 7,0 pontos

Três arquivos, e **apresentação de 12 minutos no mesmo dia**.

### Tarefa 3 — Sprint review: demonstração do produto · 2,0 pontos

Solução desenvolvida, em formato digital, com banner, infográfico ou vídeo.

| Parte | Situação |
|---|---|
| Sistema funcionando | ✅ pronto — protege objeto, alerta em segundos, monta dossiê |
| Roteiro da demonstração | ✅ em [issue #13](https://github.com/Zedianx/sentinela/issues/13) |
| **Banner ou infográfico** | ⬜ a produzir |
| **Vídeo da demonstração** | ⬜ a gravar — serve de plano B se a câmera falhar |

O sistema tem **modo de simulação** que injeta uma pessoa virtual e aciona a
máquina de estados real sem câmera. Ensaiar com ele também.

### Tarefa 4 — Product backlog com estimativas · 2,0 pontos

| Parte | Onde está pronto |
|---|---|
| Épicos e histórias | [`backlog.md`](backlog.md) — 7 épicos, 34 histórias |
| Estimativas em pontos | [`backlog.md`](backlog.md), coluna `Pts` |
| Método de estimativa | [`como-trabalhamos.md`](como-trabalhamos.md), seção "Como estimar" |

### Tarefa 5 — Sprint backlog em ferramenta · 2,0 pontos

O edital pede **Trello ou aplicativo similar**. Usamos **GitHub Issues +
Milestones**, que cumpre a mesma função e fica junto do código.

| Parte | Onde está pronto |
|---|---|
| Quadro com as colunas | [Issues do repositório](https://github.com/Zedianx/sentinela/issues) |
| Sprints como milestones, com data e progresso | [Milestones](https://github.com/Zedianx/sentinela/milestones) |
| Como usar o quadro | [`quadro.md`](quadro.md) |
| Sprint backlogs escritos | [`backlog.md`](backlog.md) |

> **Decisão pendente e importante:** o repositório é **privado**. Se o professor
> não conseguir abrir o quadro, esta tarefa fica inverificável — e vale 2,0
> pontos. Ver "Pendências" no fim deste documento.

### Tarefa 6 — Retrospectiva da sprint · 1,0 ponto

| O edital pede | Onde está pronto |
|---|---|
| 1. Ocorrências que influenciaram positivamente (reforço positivo) | [`retrospectivas.md`](retrospectivas.md) |
| 2. O que não foi bom e merece ser aprimorado, sem culpados | [`retrospectivas.md`](retrospectivas.md) |
| 3. Plano de ação para a próxima sprint | [`retrospectivas.md`](retrospectivas.md) |

### O que ainda falta montar

- [ ] Banner ou infográfico da solução
- [ ] Vídeo da demonstração
- [ ] Slides em PDF com as Tarefas 4, 5 e 6 **nesta ordem**
- [ ] Retrospectiva da Sprint 2 (a da Sprint 1 será escrita em 21/09)
- [ ] Ensaiar a apresentação dentro de 12 minutos
- [ ] Planilha ADI

---

## Calendário

| Data | O que acontece |
|---|---|
| 01/09 – 07/09 | **Sprint 0** — preparar o terreno |
| **07/09** | **ENTREGA-1** no Telegram |
| 08/09 – 21/09 | **Sprint 1** — identificação de pessoas |
| 21/09 | Retrospectiva da Sprint 1 |
| 22/09 – 03/10 | **Sprint 2** — zonas de intrusão |
| 03/10 | Retrospectiva da Sprint 2 |
| 04/10 – 05/10 | Ensaio. **Sem código novo** |
| **05/10** | **ENTREGA-2** + apresentação de 12 min |

---

## Pontuação

| Tarefa | Peso |
|---|---|
| **ENTREGA-1** — 30% da média | **3,0** |
| Tarefa 1 — 5W+1H | 2,0 |
| Tarefa 2 — Scrum e mapa de valor | 1,0 |
| **ENTREGA-2** — 70% da média | **7,0** |
| Tarefa 3 — Demonstração do produto | 2,0 |
| Tarefa 4 — Product backlog | 2,0 |
| Tarefa 5 — Sprint backlog em ferramenta | 2,0 |
| Tarefa 6 — Retrospectiva | 1,0 |

A **ADI** é fator individualizante de 0,0 a 1,0, multiplicado pela nota do
grupo. Cada integrante pode ter fator diferente.

Há **bônus de até 1,0 ponto** (10% da média) se a ENTREGA-2 for escolhida para
a Feira Maker da UVA.

Média mínima para aprovação: **6,0** (arredondamento a partir de 5,75).

---

## Pendências que dependem de decisão da equipe

**1. Visibilidade do repositório.** Ele é privado. A Tarefa 5 vale 2,0 pontos e
depende de o professor conseguir **ver** o quadro. Três saídas:

- tornar o repositório público durante o período de avaliação;
- convidar o professor como colaborador (o GitHub permite convidar por usuário);
- exportar o quadro para PDF e anexar aos slides.

A terceira funciona sozinha e não exige abrir o código.

**2. Número do grupo.** O professor informa. Sem ele, o nome do arquivo não
pode ser montado.

**3. Distribuição dos papéis.** Os cinco nomes estão registrados; falta decidir
quem assume cada papel do Scrum — primeira tarefa da Sprint 0.

**4. Turma e turno no nome do arquivo.** `AM` (manhã) ou `AN` (noite)?

**5. 07/09 é feriado nacional** (Independência) e cai numa segunda-feira.
Confirmar com o professor se a postagem no Telegram vale para o feriado ou se
há tolerância.
