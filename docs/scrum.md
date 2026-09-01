# Scrum: como a equipe trabalha

São cinco pessoas e três sprints, e a entrega final é em 05/10. Este
documento é o **combinado** da equipe. Ele diz quem faz o quê e quando a
gente se reúne. E diz o que conta como pronto.

> Para o dia a dia, comece por [Como trabalhamos](como-trabalhamos.md). Lá
> está o que fazer na segunda de manhã e o que falar na reunião, e também o
> que fazer quando algo dá errado.

## Papéis

| Papel | Quem | Responsabilidade |
|---|---|---|
| Product Owner | *a confirmar* | Dono do backlog. Decide a ordem das entregas e aceita ou recusa cada item. É quem testa o sistema com a câmera e diz se resolveu. |
| Scrum Master | *a confirmar* | Cuida do processo, não do código. Conduz as cerimônias, remove impedimentos e protege a sprint de mudanças no meio do caminho. |
| Dev: visão computacional | *a confirmar* | Detector, rastreador, identidade de pessoas. A parte que decide se houve furto. |
| Dev: interface e API | *a confirmar* | Painel web, endpoints, fluxo de marcação do objeto e o dossiê que o operador lê. |
| Dev: testes e documentação | *a confirmar* | Suíte automatizada, medições e os documentos que a banca vai ler. |

**Equipe:** Erick Melogo · Hugo Martins · Gustavo Carvalho · Juan Pablo ·
Johnny Henrique

A distribuição dos papéis é a primeira decisão da Sprint 0
([issue #1](https://github.com/Zedianx/sentinela/issues/1)). Vale escolher
pelo que cada um quer aprender e não só pelo que já sabe.

Os três papéis de desenvolvimento são áreas de foco e não muros. Quem termina
a sua parte pega o item seguinte do backlog, qualquer que seja ele.

## Cerimônias

| Cerimônia | Quando | Duração | O que acontece |
|---|---|---|---|
| Sprint Planning | 1º dia da sprint | 1 h | O PO apresenta os itens em ordem e o time estima e assume o que cabe. O que entra vira o Sprint Backlog e não muda até o fim. |
| Daily Scrum | Todo dia, mesma hora | 15 min | Três perguntas por pessoa: o que fiz, o que farei, o que me trava. Não é reunião de status para o professor, e sim sincronização entre nós. |
| Sprint Review | Último dia da sprint | 45 min | Demonstração do que funciona, rodando. Código que ninguém demonstrou não conta como incremento. |
| Sprint Retrospective | Depois da Review | 30 min | O que manter, o que mudar. Sai com no máximo duas ações concretas para a próxima sprint. |
| Refinement | Meio da sprint | 30 min | O PO e o time detalham os itens da sprint seguinte, para o Planning não virar descoberta. |

A Daily de 15 minutos é a que mais costuma esticar. E é a que mais custa
quando estica. Se um assunto precisa de discussão, ele sai da Daily. Vira
conversa entre os dois ou três que interessam.

## Calendário

| Sprint | Período | Objetivo | Entrega |
|---|---|---|---|
| Sprint 0 | 01/09 – 07/09 | Preparar o terreno | 5W+1H, papéis, backlog priorizado, ambiente rodando nas 5 máquinas |
| Sprint 1 | 08/09 – 21/09 | O sistema sabe quem é quem | Identificação de pessoas validada com câmera real |
| Sprint 2 | 22/09 – 03/10 | O sistema vigia áreas | Zonas de intrusão, documentação final, roteiro de demonstração |
| ENTREGA-2 | **05/10** | Entregar e apresentar | Protótipo ao vivo (12 min), backlog, quadro e retrospectiva |

A Sprint 2 fecha em **03/10** e a entrega vem dois dias depois. Esses dois
dias são de ensaio e não de desenvolvimento. Código novo na véspera de
apresentação quebra o que já funcionava.

## Definição de Pronto

Um item só sai do quadro quando **todas** estas afirmações são verdadeiras.

- [ ] Existe teste automatizado cobrindo o comportamento novo e ele falhava antes.
- [ ] A suíte inteira passa (`.venv\Scripts\python.exe -m pytest tests/ -q`).
- [ ] O código foi lido por outra pessoa da equipe.
- [ ] Funciona no sistema rodando com câmera e não só no teste automatizado.
- [ ] Está no `main` com mensagem de commit que explica o **porquê**.
- [ ] A documentação foi atualizada junto se o comportamento visível mudou.

A quarta linha existe por causa de um caso real deste projeto. A suíte inteira
passava e o sistema falhava na frente da câmera. O objeto estava na mão de
quem levou e o painel dizia "monitorando". Teste verde não prova que o
sistema funciona.

## Definição de Preparado

Um item só entra numa sprint quando as quatro afirmações abaixo valem.

- [ ] Está escrito como valor para alguém e não como tarefa técnica solta.
- [ ] Tem critério de aceite verificável e de preferência um número.
- [ ] O time entende o que precisa ser feito e sabe estimar.
- [ ] Não depende de nada que ainda não exista.

## Estimativa

Os pontos de história seguem a sequência de Fibonacci. São 1, 2, 3, 5, 8 e 13.

Um ponto é a menor coisa que vale rastrear. Pontos medem tamanho relativo e
não horas. A pergunta é "isso é maior ou menor que aquilo?". Item de 13 pontos
não entra na sprint porque precisa ser quebrado antes.

A gente só vai conhecer a velocidade da equipe ao fim da Sprint 1. Até lá, o
Planning assume o mínimo.

## Quadro de tarefas

Colunas: **Backlog → Preparado → Fazendo → Revisão → Pronto**

Regra de limite: no máximo **2 itens em "Fazendo"** por pessoa. Trabalho
começado e não terminado não entrega valor a ninguém e ainda esconde
impedimento.

## Riscos conhecidos

Registrados no começo porque todos já apareceram durante o desenvolvimento.

| Risco | Impacto | Como reduzimos |
|---|---|---|
| Câmera falha na apresentação | Alto | Modo de simulação injeta uma pessoa virtual e aciona a máquina de estados real, sem câmera |
| Ambiente escuro degrada a detecção | Alto | Ensaiar no local, com a iluminação da apresentação |
| Máquina lenta durante a demo | Médio | Vídeo do painel roda separado da análise, e a imagem continua fluida mesmo com a análise lenta |
| Integrante impedido na semana da entrega | Médio | Nenhuma área tem dono único, e o Refinement mantém todos cientes do próximo item |
| Escopo crescendo perto do prazo | Alto | Sprint fechada: item novo entra no backlog, não na sprint em andamento |
