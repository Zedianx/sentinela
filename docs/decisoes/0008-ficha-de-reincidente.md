# 0008 — Ficha de reincidente, com banco interno

**Estado:** aceita, para fase posterior
**Emenda a:** [0004 — Sem reconhecimento facial](0004-sem-reconhecimento-facial.md)

## Contexto

A decisão 0004 recusou reconhecimento facial. O argumento continua válido e não
foi abandonado: template facial é dado biométrico, cai no regime mais restrito
da LGPD, e gerar isso a partir de **todo visitante** de um museu — gente que não
sabe que está sendo filmada, muito menos que sua face virou vetor num banco — é
um risco que o sistema não precisa correr.

A equipe agora quer algo diferente: quando um furto for confirmado, o sistema
consulta um **banco interno da própria instituição** e, se houver
correspondência, apresenta a ficha da pessoa junto do dossiê. No protótipo os
dados são **fictícios**, criados pela equipe para a demonstração.

A pergunta é se isso repete o problema que a 0004 evitou. A resposta é: **não,
desde que três condições sejam respeitadas** — e é isso que esta decisão
registra.

## Alternativas

1. **Manter a proibição integral.** Mais seguro juridicamente, e descarta um
   recurso que a instituição pode legitimamente querer: saber que quem levou a
   peça hoje já tinha levado outra antes.
2. **Reconhecimento facial contínuo de todos os visitantes**, comparando cada
   rosto com o banco em tempo real. É o que a 0004 recusou, e continua recusado.
3. **Comparação sob gatilho**, restrita ao instante do furto e a um banco de
   pessoas com registro na própria instituição.

## Decisão

A terceira, com três condições que são parte da decisão e não recomendações.

**Condição 1 — só sob gatilho.** A comparação acontece **depois** de um furto
confirmado, sobre os recortes das pessoas que estavam em cena. Não há
comparação contínua, não há varredura de quem entra. A diferença é grande: um
é *investigar um incidente*, o outro é *vigiar todo mundo o tempo todo*.

**Condição 2 — nada é guardado de quem não é do banco.** O sistema não gera nem
armazena template facial de visitante. O que existe no banco são as fichas que a
instituição cadastrou deliberadamente; a face de quem passa pela sala continua
sem virar dado.

**Condição 3 — no protótipo, dados fictícios.** As fichas usadas na
demonstração são inventadas pela equipe. Nenhuma pessoa real é cadastrada, e
isso fica dito na apresentação.

## Consequências

**A favor.** A instituição ganha um recurso que ela pode usar de forma
legítima, e o projeto ganha o que a disciplina chama de grau de inovação: a
ficha aparece junto com a prova, no mesmo dossiê, sem exigir consulta a base
externa nem envio de dados para fora.

**Contra, e precisa ser dito na apresentação.** Reconhecimento facial erra, e
erra de forma desigual. Estudos do NIST e auditorias brasileiras mostram taxas
de falso positivo maiores para pessoas negras — e no Brasil já houve prisões
equivocadas a partir de identificação por câmera. Num sistema que produz
documento para inquérito, um falso positivo não é um número numa tabela: é
alguém acusado no lugar de outro.

Por isso, quando esta fase for implementada:

- a ficha é apresentada como **hipótese a verificar**, nunca como conclusão;
- a foto do suspeito aparece **sempre ao lado** da ficha, para quem lê poder
  discordar do sistema;
- o grau de confiança da correspondência é exibido, e abaixo de um limiar a
  ficha simplesmente não é mostrada;
- a decisão final é humana, e o dossiê registra que foi.

Esse tratamento é o mesmo que o sistema já aplica em outra parte: quando dois
candidatos de identidade empatam, ele prefere dizer "não sei" a chutar — porque
atribuir o furto à pessoa errada é o erro mais caro que ele pode cometer
([0007](0007-fundir-em-vez-de-acrescentar.md)).

**O que muda na 0004.** Ela continua valendo para o caso que descreve:
reconhecimento facial de visitantes, contínuo e indiscriminado, segue recusado.
Esta decisão abre uma exceção estreita e a delimita por escrito.

**Quando.** Fase posterior. Não entra nas Sprints 1 e 2, que já estão
comprometidas com identificação de pessoas e zonas de intrusão. Está registrada
no [backlog](../backlog.md) como Épico 6.

## O que foi descartado junto

A ideia inicial incluía **integração com banco de dados da Polícia Civil**.
Isso foi descartado por três motivos:

1. Não existe interface pública para consulta desse tipo, e supor uma numa
   apresentação acadêmica seria inventar requisito.
2. Consultar base policial a partir de um sistema privado, sem previsão legal,
   é exatamente o tipo de tratamento de dado que a LGPD restringe.
3. Contradiz a [decisão 0005](0005-sistema-local-sem-nuvem.md): o sistema não
   depende de rede para funcionar, e uma consulta externa colocaria a internet
   no caminho do dossiê.

O banco **interno**, da própria instituição, não tem nenhum desses problemas.
