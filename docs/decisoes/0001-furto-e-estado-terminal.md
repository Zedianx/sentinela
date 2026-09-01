# 0001. Furto é estado terminal, com ponto único de entrada

**Estado:** aceita

## Contexto

O sistema declarava furto e voltava sozinho para "monitorando" segundos depois.
O rastreador achava no mesmo lugar algo parecido com o objeto e dava tudo por
certo. Um retalho da mesa servia, e uma sombra também.

Do ponto de vista do operador o alerta simplesmente sumia. Ele via um aviso
vermelho de relance e olhava de novo com tudo verde. Sem saber se o engano foi
do sistema ou dele.

## Alternativas

1. Aumentar o rigor da re-aquisição para o sistema não cair em retalho
   parecido. Reduz a frequência do problema e não elimina. E um antifurto não
   pode depender de "quase nunca".
2. Exigir confirmação humana para sair do alerta, mas deixar o sistema sair
   sozinho nos casos claros. Sobra a ambiguidade de quando é "claro o bastante".
3. Tornar o estado absorvente. Uma vez em furto só o operador tira.

## Decisão

A terceira. `VIOLADO` é estado absorvente e tem um único ponto de entrada em
todo o código. Os dois caminhos de avaliação passam por `_transicionar`, e
assim nenhum deles esquece de armar a trava.

## Consequências

**A favor.** O alerta não se apaga sozinho. Quem chega depois vê o que
aconteceu. A saída é sempre por ação humana, e existe sempre alguém que
decidiu. Isso importa quando o registro vira documento.

**Contra.** Um falso positivo trava o sistema até alguém intervir. A precisão
do detector deixa de ser conveniência e vira exigência. Foi isso que motivou
toda a lógica de prazos da decisão 0002.

Houve ainda um efeito colateral. "Dispensar alerta" precisou virar também
"esquecer o objeto". Só soltar a trava fazia o sistema declarar furto de novo
no segundo seguinte, em laço.
