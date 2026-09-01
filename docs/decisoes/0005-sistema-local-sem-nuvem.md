# 0005 — Sistema local, sem nuvem

**Estado:** aceita

## Contexto

Toda a análise poderia rodar num servidor: enviar os quadros, receber os
alertas. Isso permitiria modelos maiores, GPU compartilhada e acesso remoto de
graça.

## Alternativas

1. **Processar na nuvem.** Modelos melhores, custo mensal, latência de rede, e
   o vídeo do acervo trafegando para fora da instituição.
2. **Híbrido:** análise local, histórico e painel remoto num serviço externo.
3. **Tudo local.** O computador da instituição faz tudo.

## Decisão

A terceira.

O motivo decisivo é técnico antes de ser filosófico: **a análise não é
paralelizável para a nuvem**. O rastreador treina filtros quadro a quadro e
carrega estado que não se serializa; mandar quadros para fora significaria
reconstruir esse estado a cada requisição. A latência de rede entraria
justamente no caminho onde o projeto luta por segundos.

O segundo motivo é de acesso. Museu pequeno e acervo público municipal não têm
orçamento para mensalidade de nuvem. Um sistema que exige contrato exclui
exatamente quem mais precisa dele.

O terceiro é de privacidade: vídeo de sala de exposição não sai do prédio.

## Consequências

**A favor.** Custo recorrente zero. Funciona sem internet. Nenhum vídeo
trafega para fora.

**Contra.** O desempenho é o do computador disponível. Medido num notebook
comum sem GPU: 7 a 10 ciclos de análise por segundo. Suficiente, porque a
máquina de estados raciocina em segundos, não em quadros.

**Consequência que exigiu trabalho.** "Local" precisou ser levado a sério: a
biblioteca de detecção consultava a rede ao ser carregada, enviava telemetria
de uso e baixava uma fonte na primeira anotação. Com internet ruim isso é
espera; sem internet, é travamento. Hoje o sistema desliga essas idas assim que
percebe que os modelos já estão em disco — mas **só** nesse caso, porque numa
instalação nova o download é justamente o que precisa acontecer.

**O que ficou de fora.** Acesso remoto continua sendo responsabilidade de quem
instala — um túnel ou VPN resolve, e o alerta por Telegram já cobre o caso de
"preciso saber mesmo estando longe".
