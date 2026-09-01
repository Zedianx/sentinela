# 0006. Vídeo do painel separado da análise

**Estado:** aceita

## Contexto

O painel exibia o resultado da análise, e cada quadro mostrado era um quadro
analisado. A análise entrega 7 a 10 ciclos por segundo, e o vídeo herdava essa
taxa e parecia travado. Quem assistia concluía que o sistema estava lento.

## Alternativas

1. Acelerar a análise. A gente mediu. O detector custa 28 ms e o rastreador de
   75 a 88 ms. Mesmo com o detector instantâneo o ciclo iria de 121 ms para
   93 ms, de 8 para 10 por segundo. Não resolve.
2. Trocar o rastreador por um mais rápido. Existem opções de 10 a 50 vezes mais
   rápidas e bem menos precisas. Precisão de rastreamento é o que separa
   "levaram" de "alguém passou na frente", e é o núcleo do projeto.
3. Desacoplar. O vídeo mostra o quadro fresco da câmera com as marcações do
   último ciclo de análise.

## Decisão

A terceira. Uma thread dedicada pega o quadro mais recente e desenha por cima
dele o retrato do último ciclo. Desenhar e comprimir custa 5 ms, e assim o
vídeo acompanha a câmera.

As marcações ficam no máximo 200 ms atrasadas em relação à imagem. Ninguém que
assiste percebe.

O retrato é um objeto imutável e trocado por referência. Sem isso a thread de
vídeo teria que ler o estado ao vivo, e o bloqueio fica retido durante o ciclo
inteiro. O vídeo voltaria a travar no ritmo da análise.

## Consequências

**A favor.** Vídeo em 30 quadros por segundo com análise em 10. O painel deixou
de parecer quebrado.

**Contra.** Existem duas taxas e o painel precisa mostrar as duas. Senão alguém
lê "30 fps" e acha que a análise está rápida. O indicador de FPS mostra a taxa
de análise. O detalhe abre as três, análise e vídeo e câmera.

As fotos de prova continuam saindo da análise. Evidência tem que ser o quadro
que o sistema realmente examinou e não o que estava bonito na tela.

Houve um efeito colateral e a gente mediu. A biblioteca de inferência usava
todos os núcleos por padrão e a thread de captura ficava sem CPU. A câmera
entregava 26 quadros por segundo e só 15 chegavam ao painel. Reservar um núcleo
resolveu, e o detector nem ficou mais lento (27,8 ms com 3 threads contra
30,7 ms com 4).
