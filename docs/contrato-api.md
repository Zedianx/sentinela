# O contrato entre o Python e o painel

O `web/app.js` é o único consumidor da API e ele lê JSON que nasce em quatro
arquivos diferentes. Renomear uma chave no Python não dá erro em lugar nenhum.
O painel escreve `undefined` no widget e segue em frente. Sem log e sem
teste vermelho.

Este documento responde duas perguntas que o código não responde sozinho.
Quais chaves o painel realmente usa e o que dá para apagar sem quebrar nada.

O [`tests/test_api.py`](../tests/test_api.py) trava as chaves marcadas como
obrigatórias em `/api/status`, `/api/config` e `/api/zonas`. Elas quebram um
teste antes de quebrar a tela de alguém. As outras não têm essa rede e a
tabela diz quais são.

## Como ler a tabela

**Obrigatória** quer dizer que o painel mostra informação errada ou some com
ela sem a chave. **Órfã** quer dizer que nenhuma linha de `web/app.js` lê
aquilo.

Chave órfã não é lixo por definição. Parte delas é diagnóstico que alguém
olha no navegador ou no `curl` e a coluna diz qual é qual.

---

## GET /api/status

São 26 chaves e o painel usa 13. Metade nasce em
[`Guardiao.status()`](../app/guardiao.py) e metade em `Sistema.status()`.

| Chave | Quem produz | Onde aparece na tela |
|---|---|---|
| `estado` | `guardiao.status` | cor da moldura do vídeo, texto da pílula e cor do ponto |
| `objeto_definido` | `guardiao.status` | decide o modo "sem objeto" |
| `rotulo` | `guardiao.status` | o "Protegendo: Celular" sobre o vídeo e o widget |
| `similaridade` | `guardiao.status` | o "% conferido" |
| `identificavel` | `api.Sistema.status` | o aviso de objeto pequeno demais |
| `camera_conectada` | `api.Sistema.status` | a pílula "Câmera OK" ou "Câmera offline" |
| `telegram` | `api.Sistema.status` | a pílula do Telegram |
| `saudavel` | `api.Sistema.status` | vira "Análise parada" quando a análise morre |
| `fps` | `api.Sistema.status` | o número no topo |
| `fps_video` | `api.Sistema.status` | tooltip do topo |
| `fps_camera` | `api.Sistema.status` | tooltip do topo |
| `resolucao_camera` | `api.Sistema.status` | tooltip do topo |
| `identidade_pessoas` | `api.Sistema.status` | liga o aviso de identidade degradada |

As treze acima são obrigatórias e estão travadas por teste.

### As órfãs de /api/status

| Chave | O que é | Julgamento |
|---|---|---|
| `nota_fundo` | nota da comparação com a superfície | diagnóstico, e o comentário no código diz isso |
| `ticks_fundo` | quantos ciclos seguidos deram fundo | diagnóstico, do mesmo subsistema |
| `diagnostico` | se a região virou fundo ou está coberta | diagnóstico, do mesmo subsistema |
| `tick_ms` | quanto custou cada parte do ciclo | diagnóstico, e o comentário no código diz isso |
| `alertas_enviados` | contador do notificador | diagnóstico, confere se o Telegram despacha |
| `alertas_pendentes` | fila do notificador | diagnóstico |
| `situacao_rastreio` | estado cru do rastreador, antes da histerese | diagnóstico, serve para separar o que o rastreador acha do que o guardião declarou |
| `frames_ausente` | contador de quadros sem o objeto | **provável resto.** Só é incrementado no caminho legado e no caminho novo fica travado em zero |
| `caixa_atual` | a caixa do objeto | **provável resto.** O desenho migrou para o servidor e o painel recebe as caixas já queimadas no vídeo |
| `contraste_fundo` | contraste entre objeto e superfície | **incerto.** Existe uma versão consumida na resposta de `POST /api/zonas`, e esta aqui pode ser diagnóstico contínuo ou redundância |
| `ativo_desde` | quando a vigilância começou | **incerto.** Daria um "no ar há" no rodapé, e esse widget não existe |
| `deslocamento` | distância entre a marcação e a posição de agora | **incerto.** Nenhum uso, nenhum teste e nenhum comentário explica |
| `violacao_confirmada` | se a trava de furto está armada | diagnóstico |

---

## Os outros endpoints

| Endpoint | Chaves obrigatórias | Órfãs |
|---|---|---|
| `GET /api/eventos` | `id`, `tipo`, `mensagem`, `hora` | `ts`, `snapshot`. O log é só texto por decisão, e foto aparece no dossiê |
| `GET /api/aproximacoes` | `pessoa_id`, `hora_entrada`, `duracao_s`, `zona_maxima`, `snapshot`, `quem` | `id`, `ts_entrada`, `ts_saida`, `hora_saida`, `dist_minima`, `pessoa_uid`. O `pessoa_uid` é consumido no servidor para montar o `quem` |
| `GET /api/estatisticas` | `seguro_desde`, `saidas`, `aproximacoes`, `abertas` | `tempo_seguro_pct`, `retornos`, `movimentos`, `duracao_media_aprox_s`, `rotulo`, `estado`. As quatro primeiras têm teste em Python e nunca ganharam widget |
| `GET /api/zonas` | `margem_critica`, `margem_atencao` | `objeto` |
| `POST /api/zonas` | `rotulo`, `precisa_nome`, `reconhecido_da_memoria`, `contraste_fundo`, `identificavel`, `aviso` | `ok`, `confianca`, `caixa` |
| `GET /api/config` | as seis, de `tempo_atencao_s` a `confianca_minima` | nenhuma |
| `GET /api/alertas` | `telegram`, `som`, e o `cooldown_s` que o painel devolve inteiro no POST seguinte | nenhuma |
| `GET /api/furto` | `ativo`, e dentro de `furto` vêm `rotulo`, `data`, `hora`, `foto_antes`, `foto_momento` e `suspeitos` | `id`, `ts` |
| `GET /api/cameras` | `atual`, `disponiveis`, e dentro deles `indice` e `nome` | `em_uso`, que só existe no item da câmera atual |
| `GET /api/objetos` | `nome`, `thumb`, `vistas` | `visto_em`, `criado_em` |
| `POST /api/camera` | `ok` e `erro` | `fonte`, porque o painel prefere rebuscar a lista |
| `POST /api/objetos/nome` | `ok` e `erro` | `rotulo` |
| `POST /api/testar-telegram` | `ok` | nenhuma |

Sete endpoints devolvem só `{"ok": true}` e ninguém lê a resposta. O painel
infere sucesso por não ter dado exceção.

```
POST /api/marcacao/iniciar     POST /api/furto/dispensar
POST /api/historico/limpar     POST /api/simular
POST /api/silenciar            POST /api/config
POST /api/alertas
```

### O caso do suspeito do dossiê

Cada item de `furto.suspeitos` é montado em **três** lugares diferentes de
`_registrar_furto` e depois unificado por `_unir_suspeitos`. O painel lê estas.

```
snapshot   presente   quem   pessoa_id   hora   dist_minima
```

Isso é o ponto mais frágil do arquivo. Se um dos três lugares perder uma
chave o defeito aparece só nos suspeitos que vieram daquele caminho. Um mesmo
dossiê pode mostrar alguns nomes certos e um "Pessoa undefined". E isso não
reproduz sempre.

---

## Onde o contrato quebra em silêncio

### O pior de todos, e ele já tem rede

`web/app.js` testa `if (status.saudavel === false)`. Se a chave sumisse do
Python o `status.saudavel` viraria `undefined`. E `undefined === false` vale
`false` em JavaScript. O código cairia no `else` e mostraria o estado
**normal**.

O painel de um antifurto diria que está tudo bem exatamente quando a análise
morreu. É o oposto do que o sistema promete e a chave está travada por teste
justamente por isso.

### Dois nomes iguais com produtores diferentes

`dist_minima` existe em `/api/aproximacoes` e dentro de
`furto.suspeitos`. Mesmo nome e mesma unidade de fração do quadro e dois
produtores independentes. O primeiro nasce no armazenamento e ninguém lê. O
segundo nasce dentro do `_registrar_furto` e decide o texto "estava ao alcance
do objeto" no dossiê.

Quem "arrumar" o cálculo no armazenamento achando que mexe no dossiê não vai
quebrar nada porque são funções diferentes.

`rotulo` e `estado` também aparecem em dois endpoints. Em `/api/status` são
lidos e em `/api/estatisticas` são órfãos. Uma substituição em massa no
`api.py` mexeria nos dois.

### O que não tem teste nenhum

Estas quebram sem aviso hoje.

```
/api/eventos          o endpoint inteiro
/api/aproximacoes     quem e hora_entrada
/api/furto            o envelope do dossie
/api/estatisticas     abertas
/api/cameras          atual
POST /api/zonas       identificavel e aviso
```

O caso do `identificavel` merece atenção. A propriedade tem teste no
rastreador, mas a string da chave dentro do dicionário de resposta não tem.
Renomear só a chave deixa a suíte verde e faz o painel nunca mais mostrar o
aviso de objeto pequeno demais.

---

## O que a validação dos POST deixa passar

Medido com o servidor de verdade e não por leitura.

| Endpoint | O que passa e não devia |
|---|---|
| `POST /api/zonas` | `x=0.99` junto com `w=1.0` devolve HTTP 200. Cada campo é válido sozinho e a soma dá 1,99, que estoura o quadro. Não quebra porque o recorte grampeia depois, mas o retângulo salvo no `config.yaml` fica inconsistente. Também aceita `margem_atencao` menor que `margem_critica`, invertendo a semântica das duas zonas |
| `POST /api/alertas` | aceita qualquer chave de dicionário como tipo de evento. Um `chave_inventada` devolve HTTP 200 e fica gravado no `config.yaml` para sempre, sem nunca disparar |
| `POST /api/config` | não confere `tempo_critico_s` contra `tempo_atencao_s`. Com o crítico menor que o de atenção, o estado ATENÇÃO fica quase inatingível porque o guardião testa o crítico primeiro |
| `POST /api/objetos/nome` | string só de espaços passa no Pydantic porque tem tamanho maior que zero. O handler pega depois com `strip`, então funciona, mas quem ler só o modelo se engana sobre o que é aceito |
| `DELETE /api/objetos/{nome}` | é a única rota sem modelo nenhum. O nome é parâmetro de rota cru, sem tamanho nem formato. Não é brecha de segurança porque a comparação é por igualdade e o SQL é parametrizado |

---

## Quando alguém disser que um número está errado no painel

| Reclamação | Por onde começar |
|---|---|
| o número de aproximações | `w-aproximacoes` vem de `/api/estatisticas`, com `aproximacoes` do banco e `abertas` do registrador |
| a lista de quem chegou perto | é outro caminho, e vem de `/api/aproximacoes` |
| o "seguro há" | `/api/estatisticas.seguro_desde`, que o `api.py` zera quando o estado é VIOLADO ou PROCURANDO |
| o nome do objeto | `/api/status.rotulo`, e no instante da marcação a resposta do `POST /api/zonas` sobrescreve |
| o relógio do painel | não vem do servidor. É o relógio do navegador |
| as caixas desenhadas no vídeo | não são JSON. Vêm queimadas no MJPEG do `/stream`, desenhadas por `Sistema._anotar` |
