# Product Backlog

Ordenado por valor para o stakeholder, não por facilidade técnica. O Product
Owner mantém esta ordem; o time escolhe quanto cabe em cada sprint.

**Legenda de estado:** ✅ pronto · 🔄 em andamento · ⬜ não iniciado

---

## Épico 1 — Proteger um objeto do acervo

| # | História | Pts | Estado |
|---|---|---|---|
| 1.1 | Como técnico de acervo, quero **marcar um objeto no vídeo** para que o sistema passe a vigiá-lo | 5 | ✅ |
| 1.2 | Como técnico, quero que o sistema **siga o objeto se ele for movido**, e não uma área fixa da tela | 8 | ✅ |
| 1.3 | Como segurança, quero ser avisado **em segundos** quando o objeto for removido | 8 | ✅ |
| 1.4 | Como segurança, quero que **passar na frente do objeto não gere alarme** | 8 | ✅ |
| 1.5 | Como técnico, quero **ensinar o nome** de um objeto que o sistema não conhece | 3 | ✅ |
| 1.6 | Como técnico, quero ser avisado quando o objeto for **pequeno demais** para ser reconhecido de volta | 3 | ✅ |

**Critério de aceite do épico:** objeto removido em cena com pessoa presente
gera alerta em no máximo 6 s, sem falso positivo em 2 h de operação com
movimento na sala.

## Épico 2 — Documentar o incidente

| # | História | Pts | Estado |
|---|---|---|---|
| 2.1 | Como delegado, quero **duas fotos** — o objeto no lugar e o instante em que sumiu | 5 | ✅ |
| 2.2 | Como delegado, quero saber **quem estava em cena** no momento do furto | 8 | ✅ |
| 2.3 | Como delegado, quero que o dossiê **não infle a contagem de pessoas** | 5 | ✅ |
| 2.4 | Como segurança longe da sala, quero receber o alerta **no celular** | 5 | ✅ |
| 2.5 | Como técnico, quero que o furto **não se apague sozinho** quando algo parecido reaparece | 3 | ✅ |

**Critério de aceite:** furto com uma pessoa em cena produz dossiê com
exatamente um suspeito, com foto, e o alerta permanece até alguém dispensá-lo.

## Épico 3 — Saber quem é quem

| # | História | Pts | Estado |
|---|---|---|---|
| 3.1 | Como técnico, quero que a mesma pessoa **mantenha o mesmo identificador** ao sair e voltar | 8 | 🔄 |
| 3.2 | Como encarregado de dados, quero que **nenhum dado biométrico facial** seja gerado | 5 | ✅ |
| 3.3 | Como técnico, quero ver **quantas vezes** aquela pessoa já esteve aqui hoje | 3 | ✅ |
| 3.4 | Como técnico, quero que **duas pessoas nunca sejam fundidas** numa só | 5 | ✅ |
| 3.5 | Como equipe, queremos **medir** a qualidade da identificação para saber se melhorou | 5 | ✅ |

**Critério de aceite:** pessoa que entra e sai três vezes aparece como **uma**
identidade com 3 visitas. Inflação da galeria ≤ 1,5×; cobertura de reencontro
≥ 85%. Medição pela ferramenta `ferramentas/medir_identidade.py`.

**Baseline medido antes da correção:** inflação 6,5× · cobertura 55% ·
9 trilhas por pessoa.

## Épico 4 — Vigiar áreas, não só objetos

| # | História | Pts | Estado |
|---|---|---|---|
| 4.1 | Como curador, quero **desenhar uma área** no vídeo que ninguém deve pisar | 8 | ⬜ |
| 4.2 | Como segurança, quero ser avisado quando alguém **entrar na área**, mesmo sem objeto marcado | 8 | ⬜ |
| 4.3 | Como curador, quero **nomear cada área** para saber onde foi a intrusão | 3 | ⬜ |
| 4.4 | Como curador, quero ver **por onde as pessoas circulam** ao longo do dia | 8 | ⬜ |

**Critério de aceite:** área desenhada sem objeto marcado gera evento de
intrusão ao ser pisada, com foto, e continua alertando mesmo depois de um
furto confirmado.

## Épico 5 — Operar sem susto

| # | História | Pts | Estado |
|---|---|---|---|
| 5.1 | Como operador, quero que o painel **nunca minta** sobre o estado do sistema | 5 | ✅ |
| 5.2 | Como operador, quero **trocar de câmera** sem editar arquivo | 3 | ✅ |
| 5.3 | Como operador, quero que uma câmera plugada depois **apareça na lista** | 2 | ✅ |
| 5.4 | Como operador, quero saber **por que** a câmera não abriu | 2 | ✅ |
| 5.5 | Como instituição, queremos operar **sem internet** depois de instalado | 3 | ✅ |
| 5.6 | Como operador, quero uma mensagem clara quando o sistema **já está rodando** | 1 | ✅ |
| 5.7 | Como TI, quero que o histórico **não encha o disco** | 3 | ✅ |

## Épico 6 — Reconhecer quem já veio antes

Fase posterior. Não entra nas Sprints 1 e 2.

| # | História | Pts | Estado |
|---|---|---|---|
| 6.1 | Como técnico, quero **cadastrar uma ficha** de pessoa com registro na instituição | 5 | ⬜ |
| 6.2 | Como delegado, quero que o dossiê mostre a **ficha do suspeito**, se houver correspondência | 8 | ⬜ |
| 6.3 | Como encarregado de dados, quero que a comparação só aconteça **após furto confirmado**, nunca de forma contínua | 5 | ⬜ |
| 6.4 | Como técnico, quero ver o **grau de confiança** da correspondência e a foto ao lado da ficha | 3 | ⬜ |
| 6.5 | Como equipe, queremos **dados fictícios** no protótipo, sem nenhuma pessoa real cadastrada | 2 | ⬜ |

**Critério de aceite:** furto confirmado com pessoa cadastrada mostra a ficha
como **hipótese a verificar**, com a foto ao lado e o grau de confiança
visível. Abaixo do limiar, a ficha não aparece. A decisão final é humana e o
dossiê registra isso.

As condições de 6.3 a 6.5 não são refinamentos: são o que separa esta feature
do reconhecimento facial indiscriminado que o projeto recusou. Ver
[`decisoes/0008`](decisoes/0008-ficha-de-reincidente.md).

## Épico 7 — Ampliar o que o sistema detecta

Ideias levantadas pela equipe, ainda sem estimativa firme.

| # | História | Pts | Estado |
|---|---|---|---|
| 7.1 | Como segurança, quero ser avisado sobre **objetos perigosos** em cena | 8 | ⬜ |
| 7.2 | Como segurança, quero **níveis de ameaça** que combinem os sinais disponíveis | 5 | ⬜ |

> **Descartado:** integração com banco de dados da Polícia Civil. Não há
> interface pública para isso, consultar base policial a partir de sistema
> privado sem previsão legal esbarra na LGPD, e a consulta externa contradiz a
> decisão de o sistema funcionar sem rede. O banco **interno** do Épico 6
> resolve a mesma necessidade sem nenhum desses problemas.

---

# Sprint Backlogs

## Sprint 0 — 01/09 a 07/09

**Meta:** a equipe inteira consegue rodar o projeto e sabe o que vai construir.

| Tarefa | Responsável | Pts |
|---|---|---|
| Escrever o 5W+1H | PO + time | 3 |
| Definir papéis e assinar o combinado do Scrum | todos | 1 |
| Clonar e rodar o sistema nas 5 máquinas | todos | 3 |
| Mapear stakeholders e o vínculo com a ODS 11.4 | PO | 3 |
| Priorizar o backlog | PO | 2 |

**Entrega:** 5W+1H apresentado em 07/09.

## Sprint 1 — 08/09 a 21/09

**Meta:** o sistema reconhece a mesma pessoa quando ela sai e volta.

| Tarefa | História | Pts | Estado |
|---|---|---|---|
| Ferramenta de medição da identificação | 3.5 | 5 | ✅ |
| Não amostrar pessoa cortada pela borda do quadro | 3.1 | 3 | ✅ |
| Persistir quem apareceu junto com quem | 3.4 | 5 | ✅ |
| Fundir identidades duplicadas em vez de criar novas | 3.1 | 8 | ✅ |
| **Validar com câmera real e 2 pessoas** | 3.1 | 3 | 🔄 |
| Reavaliar identidade enquanto a trilha é jovem | 3.1 | 5 | ⬜ |

**Como demonstrar na Review:** uma pessoa entra e sai três vezes; o painel
mostra "Pessoa #1 · 3ª visita" e o banco tem **uma** linha, não três.

## Sprint 2 — 22/09 a 03/10

**Meta:** o sistema vigia áreas desenhadas e a documentação está completa.

| Tarefa | História | Pts |
|---|---|---|
| Estrutura geométrica de polígono | 4.1 | 5 |
| Vigia de zonas, independente do objeto protegido | 4.2 | 8 |
| Desenhar e nomear zonas no painel | 4.1 / 4.3 | 8 |
| Alerta de intrusão com foto e som | 4.2 | 5 |
| Mapa de permanência | 4.4 | 8 |
| Documentação de arquitetura e decisões | — | 5 |
| Roteiro e ensaio da apresentação | — | 3 |

**Como demonstrar na Review:** desenhar uma área **sem objeto marcado**, pisar
nela, e o alerta disparar com foto.
