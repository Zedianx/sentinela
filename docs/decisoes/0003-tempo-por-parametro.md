# 0003. O relógio entra por parâmetro

**Estado:** aceita

## Contexto

Quase toda decisão do sistema depende de tempo: há quanto tempo o objeto sumiu,
por quanto tempo a pessoa ficou perto, quando o estado pode baixar de nível.

Se cada módulo lesse `time.time()` sozinho, testar um cenário de 26 segundos
exigiria esperar 26 segundos. Uma suíte assim não seria rodada a cada mudança.
E uma suíte que não se roda não protege nada.

## Alternativas

1. Ler o relógio direto e usar `sleep` nos testes. Simples de escrever, suíte
   de minutos, ninguém roda.
2. Substituir o relógio nos testes com uma biblioteca de mock. Funciona, mas
   espalha configuração de teste por todo lado e falha quando alguém importa
   `time` de outro jeito.
3. Passar `agora: float` como argumento para todo método que precisa saber as
   horas.

## Decisão

A terceira. Quem precisa das horas recebe o instante:
`Guardiao.avaliar(frame, pessoas, agora)`,
`RastreadorObjeto.atualizar(frame, agora, pessoas)`,
`RegistradorTemporal.tick(..., agora)`.

Só as bordas do sistema leem o relógio de verdade: o laço de análise e as
threads de vídeo e de captura.

## Consequências

**A favor.** A suíte inteira roda em segundos. Um teste pode simular uma hora
de operação numa lista de instantes. E ficou possível cravar requisitos de
tempo como asserção: há testes que falham se a reação voltar a demorar mais que
o teto acordado.

**Contra.** As assinaturas ficam mais longas, e é preciso lembrar de repassar
`agora` na cadeia inteira. Em troca, ficou impossível um módulo de lógica
depender do relógio sem que isso apareça no tipo.
