# Como a gente escreve no Sentinela

Este perfil saiu de um corpus real de 34 mensagens e 1.161 palavras escritas
pelo dono do projeto. Isso é medição e não preferência de gosto.

## Os quatro números que definem o jeito

| O quê | Alvo |
|---|---|
| palavras por frase | 8 a 14, média 11,8 |
| vírgulas a cada 100 palavras | até 3 |
| ponto e vírgula | zero |
| dois-pontos no meio da frase | zero |

A palavra mais usada dele é `e`, 52 vezes em 1.161 palavras. Ele encadeia
oração com `e` onde a maioria usaria vírgula, ponto e vírgula ou dois-pontos.
Essa é a assinatura e é a coisa mais importante desta página.

## O que fazer

Frase curta de 8 a 14 palavras. Duas frases curtas quase sempre batem uma
comprida.

Começa pelo fato ou pelo pedido e a justificativa vem depois com `pois` ou
`porque`. Ele não prepara o terreno antes de dizer o que quer.

Usa `a gente` e `vamos` no lugar de `nós` e da voz impessoal.

Muda de assunto com `Outra coisa` ou `Uma coisa importante` ou `Além disso`,
em parágrafo novo.

Elogia com `ficou bom` e cobra na mesma frase com `só` ou `entretanto`.
Exemplo dele: *"ficou bom só o tempo de reação que demorou muito"*.

Aponta para a tela com `ai` e `assim` e `dessa forma`.

Varia o tamanho do parágrafo. Um de uma linha depois de um de quatro é o que
soa gente.

## O que não fazer

Cada item abaixo tem **contagem zero** nas 1.161 palavras dele.

**Sinais**
- `;` ponto e vírgula
- `:` dois-pontos no meio da frase, o do tipo "afirmação curta: explicação"
- `—` travessão
- `!` exclamação

**Palavras**

```
portanto      contudo        todavia          no entanto
sendo assim   dessa forma    desta forma      isto é
ou seja       ademais        outrossim        mediante
perante       conquanto      cujo             cuja
o qual        a qual         os quais

Vale ressaltar        Vale destacar     É importante notar
Em resumo             Em suma           Por fim
Note que              Repare que        Cabe destacar
Primeiramente

robusto       abrangente     eficiente        crucial
fundamental   essencial      otimizar         aprimorar
```

**Construções**

```
faz-se     trata-se     deve-se      pode-se
funde-se   reporta-se   escreve-se   observa-se

por favor  obrigado  talvez  possivelmente
```

A antítese "não é X, é Y" também sai. A gente afirma direto.

Nada de recapitular o que já foi dito nem de resumir o próprio texto no fim.

## O que este guia não manda mudar

Nunca mexer em número nem medição nem data. Nome de pessoa e link e caminho
de arquivo ficam. Nome de função e de variável também. E tabela e checkbox e
bloco de código e diagrama mermaid ficam como estão.

Tabela e título e checkbox e rótulo do tipo `**Prazo:** 07/09` ficam como
estão. Eles servem quem consulta correndo e a voz muda só o texto corrido
entre eles.

Ortografia e acentuação ficam corretas. O corpus dele tem erro de digitação
porque ele escreve rápido e isso não se imita. Documento de faculdade é
corrigido e erro de acentuação custa nota. O que soa humano é o ritmo e não
o erro.

Mensagem de commit é a única exceção e vai sem acentuação. Esse já é o padrão
do repositório.

## Antes e depois, tirados dos arquivos de verdade

**Ponto e vírgula ligando duas orações**

> antes: `O tracker perdeu o objeto; a busca por aparência assume.`
> depois: `O tracker perdeu o objeto e a busca por aparência assume.`

**Dois-pontos de suspense**

> antes: `Nada entra no main sem teste e sem revisão. Não é burocracia: este sistema já deixou um furto passar.`
> depois: `Nada entra no main sem teste e sem revisão. Isso não é burocracia, o sistema já deixou um furto passar uma vez.`

**Frase comprida com pontuação organizada**

> antes: `O YOLO identifica a classe ("Protegendo: Celular") e ajusta a caixa; se não reconhecer, o objeto entra como genérico e o painel pede um nome.`
> depois: `O YOLO identifica a classe ("Protegendo: Celular") e ajusta a caixa. Se não reconhecer, o objeto entra como genérico e o painel pede um nome.`

A citação entre aspas fica. Ela é o texto que a tela mostra de verdade e
apagar ela para agradar a régua deixa o documento menos preciso. A régua já
sabe disso e não conta sinal de dentro de aspas.

**Elipse sustentada por ponto e vírgula**

Dez casos no projeto são deste tipo e trocar o sinal por vírgula deixa a
frase truncada. Devolva o verbo.

> antes: `vem do rastreador; sem, vale o caminho legado do retângulo fixo.`
> depois: `vem do rastreador. Sem ele, vale o caminho legado do retângulo fixo.`

**Impessoal com -se**

> antes: `Funde-se, removendo o confusor em vez de criar um terceiro.`
> depois: `A gente funde as duas e remove o confusor, em vez de criar um terceiro.`

## Como conferir

Nunca diga que ficou bom sem rodar a régua.

```bash
cd "c:/Users/Diretoria/Documents/sentinela/sentinela"
.venv/Scripts/python.exe ferramentas/medir_voz.py <arquivos>
```

Ela lista cada ponto e vírgula e cada dois-pontos de prosa e cada tique, com
a linha. O veredito é `passa` ou `REVISAR`.

Para as mensagens de commit use `--commits`. E `--tokens <sha>` compara o
fluxo de tokens de todo arquivo Python ignorando comentário e string. Ele
prova que uma reescrita de comentário não encostou na lógica.

Depois de mexer em arquivo Python rode também a suíte.

```bash
.venv/Scripts/python.exe -m pytest tests/ -q
```
