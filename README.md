# SENTINELA · unidade-01

Sistema local de proteção de objeto por visão computacional. Marque um objeto
na imagem da câmera: o sistema identifica **o que ele é** (YOLO, 80 classes —
"celular", "garrafa", "mochila"…) e passa a **segui-lo pela cena** com um
tracker visual — as zonas de proximidade viajam com o objeto, não ficam presas
a um lugar fixo do quadro. Alertas por Telegram e por som no navegador quando
alguém se aproxima, quando o objeto se move e quando ele some — com foto do
momento exato, histórico de quem chegou perto e por quanto tempo.

Roda 100% na sua máquina, na sua rede. Nada vai para a nuvem.

## Requisitos

- Python 3.10+ instalado (https://www.python.org — marque "Add to PATH" no Windows)
- Câmera com RTSP habilitado (QC09/Yoosee funciona) **ou** uma webcam comum
- PC e câmera na **mesma rede Wi-Fi**

## Como executar

**Windows:** dê dois cliques em `iniciar.bat`.
**Mac/Linux:** `chmod +x iniciar.sh && ./iniciar.sh`

Na primeira execução ele cria o ambiente, instala as dependências e baixa o
modelo de detecção (~6 MB). Depois o navegador abre sozinho em
`http://localhost:8000`. Para ver do celular, acesse `http://IP-DO-SEU-PC:8000`
(descubra o IP com `ipconfig` no Windows ou `ifconfig` no Mac/Linux).

## Configurar a câmera

Edite o `config.yaml` (criado na primeira execução):

```yaml
camera:
  fonte: "rtsp://admin:SENHA@192.168.0.XX:554/onvif2"
```

- `"0"` = webcam do notebook (ótimo para testar tudo antes da câmera)
- Na QC09/Yoosee: habilite o RTSP nas configurações do dispositivo dentro do
  app Yoosee e use o IP local da câmera. O caminho `/onvif2` é o substream
  (mais leve, recomendado); `/onvif1` é o stream principal em alta resolução.
- Teste a URL no VLC (Mídia → Abrir fluxo de rede) antes, se quiser confirmar.

## Configurar o Telegram

1. No Telegram, fale com o **@BotFather** → `/newbot` → guarde o token.
2. Envie `/start` para o seu bot recém-criado.
3. Abra no navegador: `https://api.telegram.org/bot<SEU_TOKEN>/getUpdates`
   e copie o número em `"chat":{"id": ...}`.
4. Preencha `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID` no arquivo `.env`.
5. No dashboard, clique em **Testar Telegram** para confirmar.

## Usando o dashboard

1. **Marcar objeto** → arraste um retângulo justo ao redor do objeto no vídeo.
   O YOLO identifica a classe ("Protegendo: Celular") e ajusta a caixa; se não
   reconhecer, segue como "objeto genérico" só com o tracker visual.
2. Ajuste os dois perímetros (alcance crítico e zona de atenção) nos sliders.
3. **Proteger objeto** — o tracker é armado e as zonas passam a acompanhar o
   objeto (faça a marcação com a cena limpa, sem ninguém na frente).
4. A pílula no topo e o anel do vídeo indicam o estado — verde (monitorando),
   âmbar (atenção/movendo/procurando), vermelho pulsando (crítico/violado).

Estados e alertas (padrões — tudo configurável no cartão **Alertas**):

| Estado | Gatilho | Telegram | Som |
|---|---|---|---|
| ATENÇÃO | pessoa na zona externa por mais de 1,5 s | ⚠️ + foto (cooldown 30 s) | 2 bipes |
| MOVENDO | o objeto se deslocou (tracker) | — | bipe |
| PROCURANDO | tracker perdeu o objeto; buscando via YOLO | — | bipes graves |
| CRÍTICO | pessoa em alcance, rondando por 5 s, ou objeto em movimento com gente perto | 🚨 + foto (cooldown 15 s) | urgente |
| VIOLADO | objeto ausente confirmado (carência de 6 s, com tratamento de oclusão) | ❌ + foto | alarme |
| RESTAURADO | objeto reencontrado dentro da carência | ✅ | acorde |

O alerta sobe na hora e desce devagar: para baixar de nível o sistema exige
que a cena fique estável por 2 s (`tempo_desescalada_s`). Sem isso, uma
detecção que pisca entre quadros faria o estado oscilar e inundar o registro.

**Quanto tempo até confirmar um furto** — um prazo só, escolhido pela melhor
evidência disponível (ajustável em **Ajustes**):

| o que está no lugar do objeto | prazo | parâmetro |
|---|---|---|
| a superfície de baixo reapareceu → levaram | 1,5 s | `carencia_removido_s` |
| não dá para afirmar, e ninguém cobrindo | 3 s | `carencia_perda_s` |
| algo/alguém cobrindo o lugar | 6 s | `carencia_coberto_s` |
| a pessoa saiu de cima e o objeto não voltou | +1,5 s | `carencia_pos_oclusao_s` |

Perdas de um quadro isolado não contam (`ticks_perda_minimos`), e o veredito
"levaram" precisa de três leituras seguidas — a prova só é exigida na direção
que *encurta* o prazo; alongar é sempre o lado seguro.

## Quando o objeto é levado

Furto confirmado **para o monitoramento** e abre um dossiê no painel — o
sistema não volta a vigiar sozinho, e nenhuma re-aquisição apaga o alerta.
Essa é uma decisão deliberada: um antifurto que "esquece" o furto porque
encontrou algo parecido no mesmo lugar não serve para nada.

O dossiê traz o quadro com o objeto ainda no lugar, o quadro do instante em
que ele saiu de vista, e as pessoas que estiveram na área nos últimos 2
minutos (`janela_suspeitos_s`) — ordenadas de quem chegou mais perto.

Enquanto o alerta está aberto o painel ocupa a tela sozinho e **a câmera é
desligada** — o vídeo ao vivo não compete com a evidência do que aconteceu, e
o stream para de verdade (o navegador encerra a conexão). A câmera volta
quando você escolhe uma das três saídas:

- **Marcar novo objeto** — religa a câmera e já abre o modo de marcação.
- **Marcar e limpar histórico** — o mesmo, zerando o registro antes.
- **Dispensar alerta** — encerra a vigilância e volta ao estado "sem objeto".
  Dispensar não pode apenas fechar o aviso: o objeto continua ausente, e o
  sistema declararia furto de novo no mesmo instante, em loop.

Qualquer foto do painel (provas, suspeitos, aproximações, objetos lembrados)
abre ampliada ao clique; feche com Esc ou clicando fora.

## Ensinando objetos ao sistema

O YOLO conhece 80 classes. Quando você marca algo fora dessa lista, o painel
pergunta *"que objeto é esse?"* — dê um nome e o sistema guarda a assinatura
visual (forma + cor). Nas próximas marcações ele reconhece sozinho e mostra
"Protegendo: carteira do João (da memória)".

Se ele perguntar de novo por algo que você já ensinou, é porque o
enquadramento mudou o bastante para não bater com o que estava guardado.
Basta clicar no nome em **Já conheço** — o objeto passa a ter mais uma
aparência aprendida, e o reconhecimento melhora com o uso.

Os objetos nomeados aparecem no cartão **Objetos que eu conheço**, sobrevivem
à limpeza de histórico, e podem ser esquecidos um a um pelo ×.

O dashboard também mostra **estatísticas** ("seguro há", aproximações e
remoções nas últimas 24 h) e a lista **Quem chegou perto** — cada aproximação
registra entrada, saída, duração, zona máxima e a foto do momento de maior
proximidade (o recorte da pessoa, não o quadro inteiro). Sons via Web Audio:
clique em qualquer lugar da página uma vez para liberar o áudio (regra dos
navegadores).

### Quem é quem

As pessoas são seguidas por **ByteTrack** e recebem um identificador que
sobrevive a sair e voltar da cena — o painel diz "Pessoa #3 · 4ª visita" em
vez de um número novo a cada vez.

**Não há reconhecimento facial**, por escolha deliberada: template facial é
dado biométrico e cai no regime mais restrito da LGPD. O que o sistema guarda
é um descritor de **roupa** (histograma de cor em três faixas do corpo), que
identifica "a pessoa de camisa vermelha que passou às 14h" e perde a validade
no dia seguinte, quando ela trocar de roupa. Duas pessoas vistas no mesmo
quadro nunca são fundidas numa só, por mais parecida que seja a roupa.

Os tempos e sensibilidades são ajustáveis ao vivo no painel **Ajustes**.

## Modo demonstração (plano B da apresentação)

O botão **Simular invasão** injeta uma "pessoa virtual" que se aproxima do
objeto e atravessa as zonas — acionando a máquina de estados **real** e os
alertas reais. Se o Wi-Fi do local falhar com a câmera, a demonstração
continua funcionando com a webcam (`fonte: "0"`) ou só com a simulação.

## Arquitetura

```
app/
├── captura.py        thread RTSP · reconexão com backoff · frame mais recente
├── detector.py       YOLOv8n — pessoas a cada tick · 80 classes sob demanda
├── rotulos.py        classes COCO traduzidas para pt-BR (módulo puro)
├── geometria.py      retângulos normalizados, IoU e distâncias (módulo puro)
├── rastreador.py     tracker CSRT · identificação do objeto · re-aquisição YOLO
├── identidades.py    trilhas de pessoas: IDs do ByteTrack + IoU (módulo puro)
├── pessoas.py        identidade durável por aparência de roupa (sem rosto)
├── bytetrack.yaml    config do tracker, versionada e comentada
├── memoria.py        objetos nomeados pelo usuário · reconhecimento por assinatura
├── guardiao.py       máquina de estados · dwell · histerese · trava do furto
├── registrador.py    aproximações com duração e distância mínima (módulo puro)
├── notificador.py    Telegram · fila assíncrona · regras/cooldowns · silenciar
├── armazenamento.py  SQLite: eventos, aproximações, estados, furtos, memória
├── api.py            FastAPI · stream MJPEG · endpoints · modo demo
└── config.py         config.yaml (parâmetros) + .env (segredos)
web/                  dashboard estilo Apple (HTML/CSS/JS puros · Web Audio)
tests/                testes automatizados, incluindo o ciclo completo de um furto
```

Decisões de projeto que valem destacar na apresentação:

- **Rastreamento híbrido**: YOLO identifica o que é o objeto; um tracker CSRT
  o segue quadro a quadro; quando perde, o YOLO reencontra (mesma classe,
  perto da última posição, validação dupla de aparência). Em ambiguidade —
  dois objetos parecidos — o sistema prefere NÃO re-adquirir.
- **Furto é definitivo**: confirmado o sumiço, o sistema congela e exige
  intervenção. Só existe um ponto de entrada em VIOLADO no código, para que
  nenhum caminho de avaliação possa esquecer de armar essa trava.
- **Máquina de estados explícita** em vez de ifs soltos: comportamento
  previsível e testável (a suíte cobre os cenários difíceis).
- **Dwell time**: quem passa reto não gera alerta; quem ronda, sim. Objeto em
  movimento com gente por perto escala direto para CRÍTICO.
- **Duas perguntas, não uma.** Além de "a região ainda parece o objeto?", o
  sistema pergunta "a região virou a superfície que estava embaixo dele?".
  Com uma pergunta só, a única defesa contra alarme falso é esperar muito; com
  duas, ele distingue *levaram* (a mesa apareceu → ~1,5 s) de *está tapado*
  (virou pele ou roupa → espera). A referência de fundo vem do **anel** ao
  redor do objeto, atualizado enquanto a cena está livre.
- **A evidência de pixel vence a caixa.** A caixa que o detector desenha para
  alguém sentado à mesa engloba o objeto, o que deixaria a "oclusão" ligada
  para sempre. Quando os pixels mostram a mesa onde estava o objeto, isso
  anula a oclusão geométrica — senão o furto cometido na frente da câmera
  seria justamente o que nunca se detecta.
- **Na dúvida, devagar — nunca alarme.** Objeto da cor da mesa, sombra, anel
  contaminado: toda incerteza cai no caminho lento (3–6 s), jamais em falso
  positivo. O `contraste_fundo` medido na marcação é a medida de "eu consigo
  responder essa pergunta?"; abaixo de 0,25 o caminho rápido fica desligado.
- **Reconhecimento sem detector**: objetos fora das 80 classes do COCO
  (óculos, chaves, carteira) são reencontrados pela própria aparência, com
  busca por template na vizinhança da última posição.
- **Memória temporal**: cada pessoa ganha uma identidade que sobrevive a sair
  e voltar; aproximações viram registros com duração, zona máxima, distância
  mínima e foto.
- **Objeto pequeno demais é dito na hora.** Abaixo de ~32 px de lado, o retrato
  de referência é interpolado e casa com qualquer mancha parecida — o sistema
  avisa na marcação e recusa re-adquirir por aparência, em vez de fingir que
  achou. Um furto real passou como "tudo certo" antes dessa trava existir.
- **Captura desacoplada**: a thread de vídeo sempre entrega o frame mais
  recente, evitando o atraso acumulado típico de RTSP.
- **Segredos fora do código**: token do bot no `.env`, ignorado pelo git.

> **Nota de instalação**: o tracker CSRT vem do `opencv-contrib-python`.
> Não deixe `opencv-python` (sem contrib) no mesmo ambiente — os dois brigam
> pelo módulo `cv2`. Os scripts `iniciar.bat`/`iniciar.sh` já cuidam disso.

## Testes

```
python -m pytest tests/ -v
```

## Confiabilidade

- **O painel não mente.** Se a conexão com o servidor cair, um banner vermelho
  "SEM CONEXÃO" toma o topo; se a thread de análise morrer, a pílula vira
  "Análise parada" (heartbeat `saudavel` no `/api/status`); se a câmera parar
  de entregar quadros, o vídeo vira "SEM SINAL" em vez de reanalisar o último
  quadro congelado como se fosse ao vivo.
- **Nada morre calado.** O loop de análise, a captura e o envio de alertas
  sobrevivem a exceções e registram o erro no log. A fila do Telegram tem
  teto (200) e descarta o mais antigo.
- **O histórico não enche o disco.** Eventos, aproximações e fotos com mais
  de `retencao_dias` (7 por padrão) são expurgados a cada hora. Furtos e a
  memória de objetos são preservados.

> **Risco aceito:** o servidor escuta na rede local (`0.0.0.0:8000`) **sem
> autenticação** — qualquer aparelho no mesmo Wi-Fi pode ver as fotos e
> desarmar a vigilância. Decisão consciente para rede doméstica de confiança;
> se o ambiente mudar, adicione uma senha ou restrinja a `127.0.0.1`.

## Solução de problemas

- **"SEM SINAL" no vídeo** → confira a URL RTSP no VLC; veja se PC e câmera
  estão na mesma rede; tente `/onvif1` no lugar de `/onvif2`.
- **Vídeo lento** → use o substream (`/onvif2`) e/ou reduza
  `largura_processamento` no `config.yaml` para 640.
- **Alertas de sumiço falsos** → diminua a "Sensibilidade do sumiço" no
  painel, e salve as zonas novamente com a iluminação atual.
- **Telegram não envia** → botão "Testar Telegram" mostra o diagnóstico;
  revise token e chat_id no `.env`.
