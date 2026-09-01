# 0004 — Sem reconhecimento facial

**Estado:** aceita, com emenda
**Emendada por:** [0008 — Ficha de reincidente](0008-ficha-de-reincidente.md), que abre
uma exceção estreita: comparação **sob gatilho** (só após furto confirmado) contra
um banco **interno** da instituição. O caso descrito aqui — reconhecimento facial
contínuo e indiscriminado de visitantes — segue recusado.

## Contexto

O sistema precisa dizer se a pessoa que está em cena agora é a mesma de dez
minutos atrás. Isso importa para o dossiê: um relatório que acusa "3 pessoas na
área" havendo uma é pior do que relatório nenhum.

Reconhecimento facial resolveria isso com folga. É a técnica mais precisa
disponível, e há bibliotecas livres e maduras.

## Alternativas

1. **Reconhecimento facial.** Precisão alta, funciona com pouca luz, tolera
   troca de roupa.
2. **Nenhuma identidade.** Cada aparição é uma pessoa nova. Simples, e foi
   assim que o dossiê passou a mentir.
3. **Descritor de aparência de roupa.** Histograma de cor em três faixas do
   corpo. Bem menos preciso, e perde a validade quando a pessoa se troca.

## Decisão

A terceira, e a recusa da primeira é deliberada.

Template facial é dado biométrico e cai no regime mais restrito da LGPD. Este
sistema roda em museu, sala de exposição, espaço aberto ao público — gente que
não sabe que está sendo filmada, muito menos que sua face virou vetor num
banco. Guardar isso num computador de instituição, sem encarregado de dados
nem base legal explícita, é um risco que o projeto não precisa correr para
cumprir o que promete.

O descritor de roupa identifica "a pessoa de camisa vermelha que passou às 14h"
e esquece no dia seguinte. É menos poderoso — e é exatamente o suficiente para
o que o dossiê precisa dizer.

## Consequências

**A favor.** Nenhum dado biométrico é gerado ou armazenado. A galeria expira em
12 horas e é apagada no expurgo. Um stakeholder que perguntar "vocês fazem
reconhecimento facial?" recebe um não verificável no código.

**Contra.** O descritor é fraco. Na primeira medição, comparando as assinaturas
guardadas na galeria, a mesma pessoa pontuava entre 0,60 e 0,70 e pessoas
diferentes entre 0,05 e 0,44 — vão estreito. Depois de corrigir a amostragem
(ver [0007](0007-fundir-em-vez-de-acrescentar.md)), os reconhecimentos corretos
em operação real ficaram entre 0,71 e 0,93. O sinal melhorou, mas continua
fraco no pior caso: duas pessoas de preto correlacionam acima de 0,9.

**Trava obrigatória.** Como o sinal é fraco, ele nunca reassocia sozinho: duas
trilhas visíveis no mesmo quadro **jamais** são fundidas, por mais parecidas
que sejam as roupas. Quem apareceu junto são duas pessoas, ponto. Esse registro
é persistido em banco justamente para sobreviver a um reinício.
