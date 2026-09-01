# 0005. Sistema local, sem nuvem

**Estado:** aceita

## Contexto

Toda a análise poderia rodar num servidor. Manda os quadros e recebe os
alertas. Isso permitiria modelos maiores, GPU compartilhada e acesso remoto de
graça.

## Alternativas

1. Processar na nuvem. Modelos melhores, custo mensal e latência de rede. E o
   vídeo do acervo trafega para fora da instituição.
2. Híbrido, com análise local e com histórico e painel num serviço externo.
3. Tudo local. O computador da instituição faz tudo.

## Decisão

A terceira.

O motivo decisivo é técnico antes de ser filosófico. **A análise não é
paralelizável para a nuvem.** O rastreador treina filtros quadro a quadro e
carrega estado que não serializa. Mandar quadros para fora significaria
reconstruir esse estado a cada requisição. A latência de rede entraria
justamente no caminho onde o projeto luta por segundos.

Depois vem o acesso. Museu pequeno e acervo público municipal não têm orçamento
para mensalidade de nuvem. Um sistema que exige contrato exclui exatamente quem
mais precisa dele.

E tem a privacidade. Vídeo de sala de exposição não sai do prédio.

## Consequências

**A favor.** Custo recorrente zero. Funciona sem internet. Nenhum vídeo trafega
para fora.

**Contra.** O desempenho é o do computador disponível. Num notebook comum sem
GPU a gente mediu 7 a 10 ciclos de análise por segundo. Isso basta, porque a
máquina de estados raciocina em segundos e não em quadros.

Uma das consequências exigiu trabalho de verdade. "Local" precisou ser levado a
sério. A biblioteca de detecção consultava a rede ao ser carregada, enviava
telemetria de uso e baixava uma fonte na primeira anotação. Com internet ruim
isso é espera. Sem internet é travamento. Hoje o sistema desliga essas idas
assim que percebe que os modelos já estão em disco. E só nesse caso, porque
numa instalação nova o download é justamente o que precisa acontecer.

Ficou de fora o acesso remoto, que continua sendo responsabilidade de quem
instala. Um túnel ou VPN resolve, e o alerta por Telegram já cobre o caso de
"preciso saber mesmo estando longe".
