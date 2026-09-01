# 0002 — Perguntar pela superfície, não só pelo objeto

**Estado:** aceita

## Contexto

A pergunta óbvia é "a região ainda parece o objeto?". Ela tem um ponto cego
grande: um objeto **tapado** por uma manga também deixa de parecer o objeto. O
sistema não distinguia "levaram" de "está coberto".

Com uma pergunta só, restava uma defesa contra alarme falso: esperar muito. E
esperar muito é o oposto do que o sistema promete — houve um caso real de
**60 segundos** sem alerta, com o objeto já removido.

## Alternativas

1. **Um prazo único e longo**, calibrado para o pior caso. Seguro contra falso
   positivo, inútil contra furto rápido.
2. **Detectar mãos ou braços** entrando na cena. Exige outro modelo, outro
   custo por quadro, e falha com objetos removidos por trás.
3. **Descrever a superfície embaixo do objeto** enquanto ele ainda está lá, e
   perguntar depois se ela reapareceu.

## Decisão

A terceira. Enquanto o objeto está no lugar, o sistema aprende a aparência do
**anel** ao redor dele — cor, brilho e textura. Quando o objeto some, ele
pergunta se aquilo que apareceu é a superfície esperada.

A nota é o **menor** dos três indícios, não a média: para afirmar "a mesa
apareceu", cor, brilho e textura precisam concordar. Uma manga bege sobre uma
mesa bege engana os dois primeiros; não engana o terceiro.

O prazo depende da evidência:

| Evidência | Prazo |
|---|---|
| a superfície de baixo reapareceu | 1,5 s |
| não dá para afirmar, ninguém cobrindo | 3 s |
| algo ou alguém cobrindo o lugar | 6 s |

**Regra-mestra:** a prova só é exigida na direção que **encurta** o prazo.
Alongar é sempre o lado seguro.

## Consequências

**A favor.** A pior latência caiu de 26 s para a faixa de 1,5 a 6 s, sem
introduzir falso positivo.

**Contra.** Um objeto que se confunde com a superfície embaixo dele desliga o
caminho rápido. O sistema mede esse contraste na marcação e **avisa** o
operador quando ele é baixo, em vez de fingir que vai funcionar igual.

**Cuidado que só apareceu na prática.** O anel precisa ser atualizado enquanto
o objeto está lá, porque a luz muda ao longo do dia. Mas atualizá-lo com
alguém encostado contamina a referência com a roupa da pessoa — e aí o sistema
deixa de reconhecer a própria mesa.
