# 0007. Fundir identidades ambíguas em vez de criar novas

**Estado:** aceita

## Contexto

O sistema não conseguia decidir entre dois candidatos parecidos da galeria de
pessoas. Nesses casos ele abria uma identidade nova. A intenção era prudente,
porque atribuir um furto à pessoa errada é pior do que dizer "não sei".

O efeito foi o contrário. Cada identidade criada por indecisão virava o
confusor da decisão seguinte. O log de produção registrou a cadeia.

```
#12 nasce do empate entre #8 e #9
#16 nasce do empate entre #12 e #11     ← #12 é a duplicata criada antes
#17 nasce do empate entre #16 e #11     ← #16 é a duplicata criada antes
#18 nasce do empate entre #16 e #17     ← ambas são duplicatas
#20 nasce do empate entre #19 e #8      ← #19 nasceu 6 segundos antes
```

Seis identidades em 44 segundos. A galeria se envenenava sozinha.

A gente mediu na mesma sessão. Foram 13 identidades para 2 pessoas reais e uma
inflação de 6,5 vezes. E **16 das 28 decisões estavam certas**, com notas de
0,71 a 0,93. O descritor acertava e a política é que falhava.

## Alternativas

1. Melhorar o descritor. Contraintuitivo e piora. Um descritor mais nítido faz
   duplicatas verdadeiras correlacionarem ainda mais entre si. Isso encolhe a
   margem entre primeiro e segundo colocado e dispara o empate com mais
   frequência.
2. Aumentar a margem de ambiguidade. Empata menos e cria identidade nova nos
   casos que sobram. Só reduz a frequência do mesmo mecanismo.
3. Fundir os dois candidatos quando ambos passam do limiar e nunca apareceram
   juntos em cena.

## Decisão

A terceira. Se os dois melhores candidatos passam do limiar, empatam dentro da
margem e nunca coexistiram, temos duas entradas da mesma pessoa. Elas foram
separadas por uma falha anterior. A gente funde as duas e remove o confusor, em
vez de criar um terceiro.

O vencedor é sempre o menor identificador. Ele é o mais antigo e já aparece no
histórico e nos dossiês. As visitas somam.

## Consequências

**A favor.** O laço se quebra. Cada fusão remove um confusor em vez de
adicionar um.

**Contra, e é o risco caro.** Fundir duas pessoas reais produz um dossiê que
acusa a errada. Por isso a fusão exige que o par nunca tenha aparecido junto em
cena. Esse registro precisou virar tabela no banco porque em memória ele morria
a cada reinício.

Existe ainda uma última linha de defesa. O armazenamento recusa a fusão de um
par marcado como distinto, mesmo que a política chame errado. São duas travas
para o mesmo erro, porque o custo dele é alto demais para uma só.

Fica pendente a validação em campo. A correção está implementada e coberta por
testes. Ainda não foi validada com câmera e duas pessoas reais. O critério de
aceite é direto. Pessoa que entra e sai três vezes aparece como **uma**
identidade com 3 visitas.
