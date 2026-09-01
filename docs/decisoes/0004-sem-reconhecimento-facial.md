# 0004. Sem reconhecimento facial

**Estado:** aceita, com emenda
**Emendada por:** [0008. Ficha de reincidente](0008-ficha-de-reincidente.md).
Ela abre uma exceção estreita. A comparação acontece só depois de furto
confirmado e contra um banco interno da instituição. O caso descrito aqui é o
reconhecimento facial contínuo e indiscriminado de visitantes. Ele segue
recusado.

## Contexto

O sistema precisa dizer se a pessoa em cena agora é a mesma de dez minutos
atrás. Isso importa para o dossiê. Um relatório que acusa "3 pessoas na área"
havendo uma é pior do que relatório nenhum.

Reconhecimento facial resolveria isso com folga. É a técnica mais precisa
disponível e há bibliotecas livres e maduras.

## Alternativas

1. Reconhecimento facial. Precisão alta. Funciona com pouca luz e tolera troca
   de roupa.
2. Nenhuma identidade. Cada aparição é uma pessoa nova. Simples. E foi assim
   que o dossiê passou a mentir.
3. Descritor de aparência de roupa. Histograma de cor em três faixas do corpo.
   Bem menos preciso. Perde a validade quando a pessoa se troca.

## Decisão

A terceira, e a recusa da primeira é deliberada.

Template facial é dado biométrico e cai no regime mais restrito da LGPD. Este
sistema roda em museu e em sala de exposição, espaço aberto ao público. Gente
que não sabe que está sendo filmada e muito menos que sua face virou vetor num
banco. Guardar isso num computador de instituição sem encarregado de dados e
sem base legal explícita é um risco que o projeto não precisa correr.

O descritor de roupa identifica "a pessoa de camisa vermelha que passou às 14h"
e esquece no dia seguinte. É menos poderoso e dá exatamente o que o dossiê
precisa dizer.

## Consequências

**A favor.** Nenhum dado biométrico é gerado ou armazenado. A galeria expira em
12 horas e é apagada no expurgo. Um stakeholder que perguntar "vocês fazem
reconhecimento facial?" recebe um não verificável no código.

**Contra.** O descritor é fraco. Na primeira medição a mesma pessoa pontuava
entre 0,60 e 0,70 e pessoas diferentes entre 0,05 e 0,44. Vão estreito. Depois
de corrigir a amostragem (ver [0007](0007-fundir-em-vez-de-acrescentar.md)) os
reconhecimentos corretos em operação real ficaram entre 0,71 e 0,93. O sinal
melhorou e continua fraco no pior caso. Duas pessoas de preto correlacionam
acima de 0,9.

Daí uma trava obrigatória. O sinal é fraco e ele nunca reassocia sozinho. Duas
trilhas visíveis no mesmo quadro jamais são fundidas, por mais parecidas que
sejam as roupas. Quem apareceu junto são duas pessoas. Esse registro fica no
banco justamente para sobreviver a um reinício.
