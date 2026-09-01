# O quadro de tarefas

O quadro vive nas **Issues do GitHub**. Cada item de trabalho é uma issue; cada
sprint é uma *milestone* com data de vencimento e barra de progresso.

**Onde:** [github.com/Zedianx/sentinela/issues](https://github.com/Zedianx/sentinela/issues)

---

## As colunas são rótulos

O documento [`como-trabalhamos.md`](como-trabalhamos.md) descreve cinco colunas.
No GitHub elas viram rótulos, e mover um cartão é trocar o rótulo:

| Coluna | Como aparece | Quem move |
|---|---|---|
| **Backlog** | issue aberta, **sem** rótulo de estado | Product Owner |
| **Preparado** | rótulo `preparado` | time, no Planning |
| **Fazendo** | rótulo `fazendo` + você se atribui a issue | quem pega |
| **Revisão** | rótulo `revisao` + pull request aberto | quem terminou |
| **Pronto** | **issue fechada** | o revisor |

Há um sexto rótulo, `bloqueado`, para quando algo trava e a equipe precisa
remover o impedimento. Ele acumula com o rótulo de estado — um item pode estar
`fazendo` e `bloqueado` ao mesmo tempo.

## Os outros rótulos

**Épico** — a que grande objetivo o item pertence: `epico: objeto`,
`epico: dossie`, `epico: identidade`, `epico: zonas`, `epico: operacao`,
`epico: processo`.

**Pontos** — o tamanho estimado: `1 pts` a `8 pts`. Item de 13 pontos não
existe: se você chegou nesse número, quebre em itens menores.

**Tipo** — `historia` (valor para um usuário), `tarefa` (trabalho técnico) ou
`bug` (algo que deveria funcionar e não funciona).

---

## Como ver o que interessa

O GitHub filtra por qualquer combinação. Alguns filtros úteis:

| Quero ver | Filtro |
|---|---|
| O que estou fazendo | `is:open assignee:@me` |
| A sprint atual | clique na milestone em **Issues → Milestones** |
| O que está travado | `is:open label:bloqueado` |
| O que espera revisão | `is:open label:revisao` |
| Pronto para pegar | `is:open label:preparado no:assignee` |
| Backlog puro | `is:open no:milestone` |

Na aba **Milestones** você vê a barra de progresso de cada sprint e quantos
dias faltam — é o que o Scrum Master olha na Daily.

---

## O ciclo de trabalho, na prática

**1. Pegar um item**

Abra o filtro `is:open label:preparado no:assignee`, pegue o **primeiro** da
lista (a ordem é do PO, não a sua preferência), atribua a si mesmo e troque o
rótulo `preparado` por `fazendo`.

Lembre do limite: **no máximo 2 itens em `fazendo` por pessoa**.

**2. Trabalhar**

Crie a branch com o número da issue no nome:

```
git checkout -b 9-vigia-de-zonas
```

O passo a passo técnico está em [`CONTRIBUTING.md`](../CONTRIBUTING.md): teste
primeiro, veja falhar, implemente, rode a suíte inteira.

**3. Mandar para revisão**

Abra o pull request e escreva `Resolve #9` na descrição — assim o GitHub fecha
a issue sozinho quando o PR for aceito. Troque o rótulo para `revisao` e chame
alguém.

**4. Revisar (do outro lado)**

Quem revisa confere a [Definição de Pronto](scrum.md). Se algo falta, comenta
no PR e devolve o rótulo para `fazendo` — não é rejeição, é o fluxo normal.

**5. Fechar**

PR aceito fecha a issue, a milestone anda, e a barra de progresso da sprint
sobe. Ninguém precisa mover nada à mão.

---

## Criar um item novo

Qualquer pessoa pode abrir uma issue. Se for uma história, escreva como valor:

> Como *[quem]*, quero *[o quê]*, para *[por quê]*.

E dê um critério de aceite **verificável**, de preferência com número:

> Pessoa que entra e sai três vezes aparece como uma identidade com 3 visitas.
> Inflação da galeria ≤ 1,5× (hoje é 6,5×).

"Melhorar a identificação" não é critério — não dá para dizer se aconteceu.

Item novo entra **sem milestone**, no backlog. Quem decide em qual sprint ele
entra é o PO, no Planning. Isso vale mesmo para a ideia mais óbvia do mundo: se
entrar no meio da sprint, a sprint nunca termina.

---

## Quadro visual (opcional)

O GitHub tem um modo de quadro com cartões arrastáveis, o **Projects**. Ele
mostra as mesmas issues em colunas, em vez de lista.

Para criar, alguém com acesso ao repositório precisa autorizar o escopo uma vez:

```
gh auth refresh -s project,read:project
gh project create --owner Zedianx --title "Sentinela"
```

Depois é só ligar o repositório ao projeto pela interface e criar as colunas
com os mesmos nomes dos rótulos.

É conveniência, não necessidade: as issues, os rótulos e as milestones já
sustentam o processo inteiro sozinhos.
