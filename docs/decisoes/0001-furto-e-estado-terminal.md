# 0001 — Furto é estado terminal, com ponto único de entrada

**Estado:** aceita

## Contexto

O sistema declarava furto e, segundos depois, voltava sozinho para
"monitorando". Acontecia porque o rastreador encontrava no mesmo lugar algo
parecido com o objeto — um retalho da mesa, uma sombra — e concluía que estava
tudo bem.

Do ponto de vista do operador, o alerta simplesmente desaparecia. Ele via um
aviso vermelho de relance e, ao olhar de novo, tudo verde. Sem saber se tinha
sido engano do sistema ou dele.

## Alternativas

1. **Aumentar o rigor da re-aquisição** para que o sistema não caísse em
   retalhos parecidos. Reduz a frequência do problema, não o elimina — e um
   antifurto não pode depender de "quase nunca".
2. **Exigir confirmação humana para sair do alerta**, mas permitindo que o
   sistema saísse sozinho em casos claros. Mantém a ambiguidade de quando é
   "claro o bastante".
3. **Tornar o estado absorvente:** uma vez em furto, só o operador tira.

## Decisão

A terceira. `VIOLADO` é estado absorvente, e existe **um único ponto de
entrada** nele em todo o código — os dois caminhos de avaliação passam por lá,
de modo que nenhum possa esquecer de armar a trava.

## Consequências

**A favor.** O alerta não se apaga sozinho. Quem chega depois vê o que
aconteceu. E, como a saída é sempre por ação humana, existe sempre alguém que
decidiu — o que importa quando o registro vira documento.

**Contra.** Um falso positivo trava o sistema até alguém intervir. Isso torna
a precisão do detector uma exigência, não uma conveniência, e foi o que
motivou toda a lógica de prazos da decisão 0002.

**Efeito colateral.** "Dispensar alerta" precisou virar também "esquecer o
objeto": só soltar a trava fazia o sistema declarar furto de novo no segundo
seguinte, em laço.
