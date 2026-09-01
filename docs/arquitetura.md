# Arquitetura

O ponto de entrada é `app/main.py` e é ele que os scripts de inicialização
chamam. Ele é curto de propósito e só sobe o servidor e sai da frente. O sistema
de verdade é uma cadeia de módulos pequenos ligados por uma thread de
análise, e cada um tem uma responsabilidade só. Este documento mostra a
cadeia e explica por que ela tem essa forma.

## Visão geral

```mermaid
flowchart LR
    CAM[Câmera] --> CAP[captura.py<br/>thread própria]
    CAP -->|quadro limpo| TICK[api.py · _tick<br/>thread de análise]
    CAP -->|quadro limpo| VID[api.py · _loop_video<br/>thread de vídeo]

    TICK --> DET[detector.py<br/>pessoas]
    TICK --> IDS[identidades.py<br/>trilhas]
    TICK --> PES[pessoas.py<br/>identidade durável]
    TICK --> RAS[rastreador.py<br/>o objeto]
    TICK --> GUA[guardiao.py<br/>máquina de estados]
    TICK --> REG[registrador.py<br/>aproximações]

    GUA -->|Evento| NOT[notificador.py<br/>Telegram]
    GUA -->|Evento| ARM[armazenamento.py<br/>SQLite + fotos]
    TICK -.->|sobreposição| VID
    VID --> WEB[Painel web]
    ARM --> WEB
```

São cinco threads e os ritmos diferentes são de propósito.

| Thread | Onde nasce | O que faz | Ritmo |
|---|---|---|---|
| `captura` | `CapturaVideo` | lê da câmera e guarda sempre o quadro mais recente | o da câmera (~30/s) |
| `processamento` | `Sistema.iniciar` | a análise inteira, detectar, rastrear e decidir | 7 a 10/s |
| `video` | `Sistema.iniciar` | desenha as marcações e comprime para o painel | ~30/s |
| `vigia` | `Sistema.iniciar` | confere de fora se a análise ainda bate | a cada 5 s |
| `notificador` | `NotificadorTelegram` | esvazia a fila de mensagens do Telegram | quando tem fila |

Falta uma sexta que não aparece na tabela porque não é nossa. Os endpoints
do FastAPI são `def` e não `async def`, então cada requisição roda numa
thread do pool do Starlette. Duas abas abertas no painel dão dois
`/api/status` ao mesmo tempo em threads diferentes. E um `/stream` segura
uma thread do pool o tempo inteiro. Quem escrever endpoint novo tem que
contar com isso.

A separação entre análise e vídeo existe porque elas custam coisas diferentes.
A análise é limitada pelo detector (28 ms) e pelo rastreador (75–88 ms), e
desenhar e comprimir custa 5 ms. Enquanto as duas estavam juntas, o painel
herdava a lentidão da análise e parecia travado. Hoje o vídeo corre solto e as
marcações são as do último ciclo, no pior caso 200 ms atrás. Ninguém que
assiste percebe.

As fotos de prova continuam saindo da análise e nunca do vídeo. Evidência tem
que ser o quadro que o sistema realmente examinou.

## A máquina de estados

```mermaid
stateDiagram-v2
    [*] --> MONITORANDO
    MONITORANDO --> ATENCAO: pessoa se aproximou
    ATENCAO --> CRITICO: pessoa ao alcance
    MONITORANDO --> MOVENDO: objeto se deslocou
    CRITICO --> PROCURANDO: perdeu o objeto de vista
    MOVENDO --> PROCURANDO: perdeu o objeto de vista
    MONITORANDO --> PROCURANDO: perdeu o objeto de vista
    PROCURANDO --> MONITORANDO: reencontrou
    PROCURANDO --> VIOLADO: prazo esgotado
    ATENCAO --> MONITORANDO: cena estável por 2s
    CRITICO --> ATENCAO: cena estável por 2s
    VIOLADO --> [*]: só o operador tira daqui
```

Duas regras governam esse desenho.

A primeira é subir na hora e descer devagar. Escalar de atenção para crítico é
imediato, porque segurança não admite atraso. Baixar exige que a cena fique
estável por 2 segundos. Sem essa assimetria o estado oscilava e enchia o log.

A segunda é que furto é definitivo. `VIOLADO` é estado absorvente. Existe um único
ponto de entrada nele em todo o código, para que nenhum caminho de avaliação
esqueça de armar a trava. Sem isso o sistema reencontrava "algo parecido" no
mesmo lugar e o alerta sumia sozinho. É exatamente o que um antifurto não pode
fazer.

## Como o sistema decide que houve furto

Este é o coração do projeto e a parte que mais custou a acertar.

```mermaid
flowchart TD
    A[O rastreador perdeu o objeto] --> B{A superfície de baixo<br/>reapareceu?}
    B -->|sim, com contraste| C[1,5 s<br/>levaram]
    B -->|não dá para afirmar| D{Alguém está<br/>cobrindo o lugar?}
    D -->|sim| E[6 s<br/>pode estar tapado]
    D -->|não| F[3 s<br/>incerteza comum]
    C --> G{Objeto voltou<br/>dentro do prazo?}
    E --> G
    F --> G
    G -->|sim| H[MONITORANDO]
    G -->|não| I[VIOLADO<br/>monta o dossiê]
```

A pergunta do meio é a que distingue este sistema de um detector comum. Não
basta perguntar "a região ainda parece o objeto?", porque um objeto tapado por
uma manga também deixa de parecer. A segunda pergunta é **"a região virou a
superfície que estava embaixo dele?"**, e a referência dessa superfície vem do
anel ao redor do objeto, capturado enquanto ele ainda estava lá.

A regra-mestra: **a prova só é exigida na direção que encurta o prazo.**
Alongar é sempre o lado seguro. Na dúvida, o sistema espera.

## Os módulos

| Arquivo | Responsabilidade | Puro? |
|---|---|---|
| `geometria.py` | retângulos normalizados, distâncias, sobreposição | ✅ |
| `rotulos.py` | nomes das classes traduzidos | ✅ |
| `identidades.py` | trilhas de pessoas entre quadros | ✅ |
| `registrador.py` | aproximações com duração e distância | ✅ |
| `captura.py` | thread de vídeo, reconexão, troca de câmera | |
| `detector.py` | dois modelos: pessoas a cada ciclo, objetos sob demanda | |
| `rastreador.py` | segue o objeto, reencontra, descreve a superfície | |
| `pessoas.py` | identidade durável por aparência de roupa | |
| `guardiao.py` | máquina de estados e prazos | |
| `memoria.py` | objetos que o operador nomeou | |
| `armazenamento.py` | SQLite e fotos em disco | |
| `notificador.py` | Telegram, fila com teto, cooldowns | |
| `config.py` | parâmetros no YAML, segredos no `.env` | |
| `api.py` | orquestra tudo e serve o painel | |
| `main.py` | ponto de entrada, com logging, servidor e checagem de porta | |

**Módulo puro** é o que não importa OpenCV e não faz entrada nem saída. Ele
não conhece HTTP nem banco e recebe o tempo por parâmetro. São eles que sustentam
a suíte de testes. Dá para exercitar a lógica inteira com relógio falso, sem
câmera e sem esperar nada.

A disciplina se paga na hora de testar. O sistema decide coisas que dependem de
tempo ("o objeto sumiu há quanto tempo?"), e se cada módulo lesse o relógio
sozinho, testar um cenário de 26 segundos exigiria esperar 26 segundos.

## Onde ficam os dados

| Onde | O quê | Some quando |
|---|---|---|
| `config.yaml` | parâmetros e o objeto marcado | nunca (é reescrito, não versionado) |
| `.env` | token do Telegram | nunca (ignorado pelo git) |
| `sentinela.db` | eventos, aproximações, furtos, galerias | expurgo após 7 dias, exceto furtos |
| `snapshots/` | as fotos | junto com o registro que as referencia |
| `sentinela.log` | diagnóstico | rotação a cada 2 MB, 3 arquivos |

Furtos e objetos memorizados nunca são expurgados. Eles são evidência e
conhecimento e não histórico.
