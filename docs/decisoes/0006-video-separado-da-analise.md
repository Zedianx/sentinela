# 0006 — Vídeo do painel separado da análise

**Estado:** aceita

## Contexto

O painel exibia o resultado da análise: cada quadro mostrado era um quadro
analisado. Como a análise custa 7 a 10 ciclos por segundo, o vídeo herdava essa
taxa e parecia travado. Quem assistia concluía que o sistema estava lento.

## Alternativas

1. **Acelerar a análise.** Medido: o detector custa 28 ms e o rastreador de 75
   a 88 ms. Mesmo que o detector ficasse instantâneo, o ciclo iria de 121 ms
   para 93 ms — de 8 para 10 por segundo. Não resolve.
2. **Trocar o rastreador por um mais rápido.** Existem opções de 10 a 50 vezes
   mais rápidas, e bem menos precisas. Precisão de rastreamento é o que separa
   "levaram" de "alguém passou na frente" — é o núcleo do projeto.
3. **Desacoplar:** o vídeo mostra o quadro fresco da câmera com as marcações do
   último ciclo de análise.

## Decisão

A terceira. Uma thread dedicada pega o quadro mais recente e desenha por cima
dele o retrato do último ciclo. Desenhar e comprimir custa 5 ms, então o vídeo
acompanha a câmera.

As marcações ficam no máximo 200 ms atrasadas em relação à imagem —
imperceptível para quem assiste.

O retrato é um objeto imutável, trocado por referência. Sem isso a thread de
vídeo teria que ler o estado ao vivo, e o bloqueio fica retido durante o ciclo
inteiro — o vídeo voltaria a travar no ritmo da análise.

## Consequências

**A favor.** Vídeo em 30 quadros por segundo com análise em 10. O painel
deixou de parecer quebrado.

**Contra.** Existem duas taxas, e o painel precisa mostrar as duas — senão
alguém lê "30 fps" e acha que a análise está rápida. O indicador de FPS mostra
a taxa de análise, e o detalhe traz as três: análise, vídeo e câmera.

**As fotos de prova continuam saindo da análise.** Evidência tem que ser o
quadro que o sistema realmente examinou, não o que estava bonito na tela.

**Efeito colateral medido.** A biblioteca de inferência usava todos os núcleos
por padrão, e a thread de captura ficava sem CPU: a câmera entregava 26 quadros
por segundo e só 15 chegavam ao painel. Reservar um núcleo resolveu — e o
detector nem ficou mais lento (27,8 ms com 3 threads contra 30,7 ms com 4).
