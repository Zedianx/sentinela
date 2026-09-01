# O quadro de tarefas

O quadro vive nas **Issues do GitHub**. Cada item de trabalho é uma issue e
cada sprint é uma *milestone* com data de vencimento e barra de progresso.

Onde: [github.com/Zedianx/sentinela/issues](https://github.com/Zedianx/sentinela/issues)

---

## As colunas são rótulos

O documento [`como-trabalhamos.md`](como-trabalhamos.md) descreve cinco colunas.
No GitHub elas viram rótulos e mover um cartão é trocar o rótulo.

| Coluna | Como aparece | Quem move |
|---|---|---|
| Backlog | issue aberta, sem rótulo de estado | Product Owner |
| Preparado | rótulo `preparado` | time, no Planning |
| Fazendo | rótulo `fazendo` + você se atribui a issue | quem pega |
| Revisão | rótulo `revisao` + pull request aberto | quem terminou |
| Pronto | issue fechada | o revisor |

O sexto rótulo é o `bloqueado` e ele entra quando algo trava e a equipe precisa
remover o impedimento. Ele acumula com o rótulo de estado e um item pode estar
`fazendo` e `bloqueado` ao mesmo tempo.

## Os outros rótulos

Épico: a que grande objetivo o item pertence. São seis.

- `epico: objeto`
- `epico: dossie`
- `epico: identidade`
- `epico: zonas`
- `epico: operacao`
- `epico: processo`

Pontos: o tamanho estimado. Vai de `1 pts` a `8 pts` e item de 13 pontos não
existe. Quem chegou nesse número quebra o item em pedaços menores.

Tipo: `historia` é valor para um usuário, `tarefa` é trabalho técnico e `bug` é
algo que deveria funcionar e não funciona.

---

## Como ver o que interessa

O GitHub filtra por qualquer combinação e estes aqui dão conta do dia a dia.

| Quero ver | Filtro |
|---|---|
| O que estou fazendo | `is:open assignee:@me` |
| A sprint atual | clique na milestone em Issues → Milestones |
| O que está travado | `is:open label:bloqueado` |
| O que espera revisão | `is:open label:revisao` |
| Pronto para pegar | `is:open label:preparado no:assignee` |
| Backlog puro | `is:open no:milestone` |

Na aba Milestones você vê a barra de progresso de cada sprint e quantos dias
faltam. É o que o Scrum Master olha na Daily.

---

## O ciclo de trabalho, na prática

**1. Pegar um item**

Abra o filtro `is:open label:preparado no:assignee` e pegue o primeiro da lista.
A ordem é do PO e não a sua preferência. Depois atribua a issue a si mesmo e
troque o rótulo `preparado` por `fazendo`.

Lembre do limite: **no máximo 2 itens em `fazendo` por pessoa**.

**2. Trabalhar**

Crie a branch com o número da issue no nome.

```
git checkout -b 9-vigia-de-zonas
```

O passo a passo técnico está em [`CONTRIBUTING.md`](../CONTRIBUTING.md). Teste
primeiro e veja falhar e só então implemente. Depois rode a suíte inteira.

**3. Mandar para revisão**

Abra o pull request e escreva `Resolve #9` na descrição. Assim o GitHub fecha a
issue sozinho quando o PR for aceito. Troque o rótulo para `revisao` e chame
alguém.

**4. Revisar (do outro lado)**

Quem revisa confere a [Definição de Pronto](scrum.md). Se algo falta, ele
comenta no PR e devolve o rótulo para `fazendo`. Isso é o fluxo normal e não
uma rejeição.

**5. Fechar**

PR aceito fecha a issue e a milestone anda e a barra de progresso da sprint
sobe. Ninguém precisa mover nada à mão.

---

## Criar um item novo

Qualquer pessoa pode abrir uma issue. Se for uma história, ela vai escrita como
valor.

> Como *[quem]*, quero *[o quê]*, para *[por quê]*.

E vai também com um critério de aceite verificável, de preferência com número.

> Pessoa que entra e sai três vezes aparece como uma identidade com 3 visitas.
> Inflação da galeria ≤ 1,5× (hoje é 6,5×).

"Melhorar a identificação" não serve como critério porque não dá para dizer se
aconteceu.

Item novo entra no backlog e **sem milestone**. Quem decide em qual sprint ele
entra é o PO, no Planning. Isso vale até para a ideia mais óbvia do mundo.
Ideia que entra no meio da sprint faz a sprint nunca terminar.

---

## Quadro visual (opcional)

O GitHub tem um modo de quadro com cartões arrastáveis chamado Projects. Ele
mostra as mesmas issues em colunas e não em lista.

Para criar o quadro, alguém com acesso ao repositório autoriza o escopo uma vez.

```
gh auth refresh -s project,read:project
gh project create --owner Zedianx --title "Sentinela"
```

Depois é só ligar o repositório ao projeto pela interface e criar as colunas
com os mesmos nomes dos rótulos.

Serve como conveniência. As issues e os rótulos e as milestones já sustentam o
processo inteiro sozinhos.
