# SENTINELA · unidade-01

Sistema local de proteção de objeto por visão computacional. Você marca um
objeto na imagem da câmera e o sistema identifica o que ele é. O vocabulário
tem milhares de termos e não só as 80 classes básicas. Depois ele segue o
objeto pela cena com um tracker visual. As zonas de proximidade viajam junto
com o objeto e não ficam presas a um lugar fixo do quadro.

O aviso vem por Telegram e por som no navegador. Ele dispara quando alguém se
aproxima, quando o objeto se move e quando ele some. Cada aviso traz a foto do
momento exato. O histórico guarda quem chegou perto e por quanto tempo.

Roda 100% na sua máquina, na sua rede. Nada vai para a nuvem.

---

## Sobre o projeto

Sistema local de proteção de acervo por visão computacional. É um projeto
acadêmico vinculado ao ODS 11 (Cidades e Comunidades Sustentáveis). A meta
11.4 pede *fortalecer os esforços para proteger e salvaguardar o patrimônio
cultural e natural do mundo*.

Museus e acervos públicos não perdem peças por falta de câmera. Perdem por
falta de alguém olhando a câmera certa no minuto certo. Gravação sem alerta só
documenta a perda. O Sentinela inverte a pergunta. Ele responde *"aquele
objeto ainda está ali?"* em vez de *"o que está acontecendo nesta sala?"*. E
avisa em segundos quando a resposta muda.

Roda num computador comum, sem GPU, sem nuvem e sem mensalidade.

| | |
|---|---|
| Entregas da disciplina | [`docs/entregas.md`](docs/entregas.md) |
| Stakeholders, mapa de valor e empatia | [`docs/ods11.md`](docs/ods11.md) · [`docs/mapa-empatia.md`](docs/mapa-empatia.md) |
| Planejamento (5W+1H) | [`docs/5w1h.md`](docs/5w1h.md) |
| Retrospectivas | [`docs/retrospectivas.md`](docs/retrospectivas.md) |
| Como a equipe trabalha | [`docs/como-trabalhamos.md`](docs/como-trabalhamos.md) |
| Quadro de tarefas | [Issues](https://github.com/Zedianx/sentinela/issues) · [`docs/quadro.md`](docs/quadro.md) |
| Processo e backlog | [`docs/scrum.md`](docs/scrum.md) · [`docs/backlog.md`](docs/backlog.md) |
| Arquitetura e decisões | [`docs/arquitetura.md`](docs/arquitetura.md) · [`docs/decisoes/`](docs/decisoes/) |
| Contribuir com o código | [`CONTRIBUTING.md`](CONTRIBUTING.md) |

---

## Requisitos

- Python 3.10+ instalado. Baixe em https://www.python.org e marque "Add to
  PATH" no Windows.
- Câmera com RTSP habilitado (a QC09/Yoosee funciona) ou uma webcam comum.
- PC e câmera na mesma rede Wi-Fi.

## Como executar

**Windows:** dê dois cliques em `iniciar.bat`.
**Mac/Linux:** `chmod +x iniciar.sh && ./iniciar.sh`

Na primeira execução ele cria o ambiente e instala as dependências. Também
baixa os modelos de detecção (~60 MB no total). Depois o navegador abre
sozinho em `http://localhost:8000`. Para ver do celular, acesse
`http://IP-DO-SEU-PC:8000`. Descubra o IP com `ipconfig` no Windows ou
`ifconfig` no Mac/Linux.

## Configurar a câmera

O `config.yaml` nasce na primeira execução. Escolha a fonte da câmera ali.

```yaml
camera:
  fonte: "rtsp://admin:SENHA@192.168.0.XX:554/onvif2"
```

- `"0"` é a webcam do notebook e serve para testar tudo antes da câmera.
- Na QC09/Yoosee, habilite o RTSP nas configurações do dispositivo dentro do
  app Yoosee e use o IP local da câmera. O caminho `/onvif2` é o substream e
  pesa menos, então prefira ele. O `/onvif1` é o stream principal em alta
  resolução.
- Teste a URL no VLC antes de tudo, em Mídia → Abrir fluxo de rede.

## Configurar o Telegram

1. No Telegram, fale com o **@BotFather** → `/newbot` → guarde o token.
2. Envie `/start` para o seu bot recém-criado.
3. Abra `https://api.telegram.org/bot<SEU_TOKEN>/getUpdates` no navegador e
   copie o número em `"chat":{"id": ...}`.
4. Preencha `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID` no arquivo `.env`.
5. No dashboard, clique em **Testar Telegram** para confirmar.

## Usando o dashboard

1. **Marcar objeto** → arraste um retângulo justo ao redor do objeto no vídeo.
   O YOLO identifica a classe ("Protegendo: Celular") e ajusta a caixa. Se não reconhecer, segue como
   "objeto genérico" só com o tracker visual.
2. Ajuste os dois perímetros (alcance crítico e zona de atenção) nos sliders.
3. **Proteger objeto**: arma o tracker e as zonas passam a acompanhar o
   objeto. Faça a marcação com a cena limpa, sem ninguém na frente.
4. A pílula no topo e o anel do vídeo mostram o estado. Verde é monitorando.
   Âmbar é atenção, movendo ou procurando. Vermelho pulsando é crítico ou
   violado.

Estados e alertas. Todos os padrões abaixo são configuráveis no cartão
Alertas.

| Estado | Gatilho | Telegram | Som |
|---|---|---|---|
| ATENÇÃO | pessoa na zona externa por mais de 1,5 s | ⚠️ + foto (cooldown 30 s) | 2 bipes |
| MOVENDO | o objeto se deslocou (tracker) | não envia | bipe |
| PROCURANDO | tracker perdeu o objeto e busca via YOLO | não envia | bipes graves |
| CRÍTICO | pessoa em alcance, rondando por 5 s, ou objeto em movimento com gente perto | 🚨 + foto (cooldown 15 s) | urgente |
| VIOLADO | objeto ausente confirmado (carência de 6 s, com tratamento de oclusão) | ❌ + foto | alarme |
| RESTAURADO | objeto reencontrado dentro da carência | ✅ | silencioso por padrão |

O alerta sobe na hora e desce devagar. Para baixar de nível o sistema exige
que a cena fique estável por 2 s (`tempo_desescalada_s`). Sem isso, uma
detecção que pisca entre quadros faria o estado oscilar e inundar o registro.

Quanto tempo até confirmar um furto? É um prazo só, escolhido pela melhor
evidência disponível. Dá para ajustar em **Ajustes**.

| o que está no lugar do objeto | prazo | parâmetro |
|---|---|---|
| a superfície de baixo reapareceu → levaram | 1,5 s | `carencia_removido_s` |
| não dá para afirmar, e ninguém cobrindo | 3 s | `carencia_perda_s` |
| algo/alguém cobrindo o lugar | 6 s | `carencia_coberto_s` |
| a pessoa saiu de cima e o objeto não voltou | +1,5 s | `carencia_pos_oclusao_s` |

Perda de um quadro isolado não conta (`ticks_perda_minimos`). O veredito
"levaram" precisa de três leituras seguidas. A gente só exige prova na direção
que *encurta* o prazo. Alongar é sempre o lado seguro.

## Quando o objeto é levado

Um furto confirmado interrompe o monitoramento e abre um dossiê no painel. O
sistema não volta a vigiar sozinho e nenhuma re-aquisição apaga o alerta. A
gente decidiu assim de propósito. Um antifurto que "esquece" o furto porque
achou algo parecido no mesmo lugar não serve para nada.

O dossiê traz o quadro com o objeto ainda no lugar e o quadro do instante em
que ele saiu de vista. Traz também as pessoas que estiveram na área nos
últimos 2 minutos (`janela_suspeitos_s`), na ordem de quem chegou mais perto.

Enquanto o alerta está aberto, o painel ocupa a tela sozinho e a câmera
desliga. O vídeo ao vivo não compete com a evidência do que aconteceu. O
stream para de verdade e o navegador encerra a conexão. A câmera volta quando
você escolhe uma das saídas abaixo.

- **Marcar novo objeto**: religa a câmera e já abre o modo de marcação.
- **Marcar e limpar histórico**: o mesmo, zerando o registro antes.
- **Dispensar alerta**: encerra a vigilância e volta ao estado "sem objeto".
  Dispensar não pode só fechar o aviso. O objeto continua ausente e o sistema
  declararia furto de novo no mesmo instante, em loop.

Toda foto do painel abre ampliada ao clique. Vale para provas, suspeitos,
aproximações e objetos lembrados. Feche com Esc ou clicando fora.

## Ensinando objetos ao sistema

O detector conhece milhares de termos, mas não conhece todos. Quando ele não
sabe nomear o que você marcou, o painel pergunta *"que objeto é esse?"*. Dê um
nome e o sistema guarda a assinatura visual (forma + cor). Na próxima vez ele
reconhece sozinho e mostra "Protegendo: carteira do João (da memória)".

Às vezes ele pergunta de novo por algo que você já ensinou. Isso acontece
quando o enquadramento muda demais e não bate com o que estava guardado. Basta
clicar no nome em **Já conheço**. O objeto ganha mais uma aparência aprendida
e o reconhecimento melhora com o uso.

Os objetos nomeados aparecem no cartão "Objetos que eu conheço" e sobrevivem à
limpeza de histórico. Dá para esquecer um a um pelo ×.

O dashboard também mostra estatísticas, como "seguro há" e as aproximações e
remoções nas últimas 24 h. A lista "Quem chegou perto" registra entrada,
saída, duração e zona máxima de cada aproximação. Junto vem a foto do momento
de maior proximidade, com o recorte da pessoa e não o quadro inteiro.

O som usa Web Audio. Clique uma vez em qualquer lugar da página para liberar o
áudio, que é a regra dos navegadores.

### Quem é quem

O ByteTrack segue as pessoas e dá um identificador a cada uma. Esse número
sobrevive a sair e voltar da cena. O painel diz "Pessoa #3 · 4ª visita" em vez
de um número novo a cada vez.

**Não há reconhecimento facial**, e isso é escolha nossa. Template facial é
dado biométrico e cai no regime mais restrito da LGPD. O sistema guarda um
descritor de roupa, que é um histograma de cor em três faixas do corpo. Ele
identifica "a pessoa de camisa vermelha que passou às 14h" e perde a validade
no dia seguinte, quando ela trocar de roupa. O sistema nunca funde duas
pessoas vistas no mesmo quadro, por mais parecida que seja a roupa.

Os tempos e as sensibilidades você ajusta ao vivo no painel de Ajustes.

## Modo demonstração (plano B da apresentação)

O botão **Simular invasão** injeta uma "pessoa virtual" no vídeo. Ela se
aproxima do objeto e atravessa as zonas, e com isso aciona a máquina de
estados real e os alertas reais. Se o Wi-Fi do local falhar com a câmera, a
demonstração continua de pé com a webcam (`fonte: "0"`) ou só com a simulação.

## Arquitetura

O sistema é uma cadeia de módulos pequenos ligados por uma thread de análise.
O mapa completo está em [`docs/arquitetura.md`](docs/arquitetura.md), com
diagramas e o raciocínio por trás de cada peça.

```
app/
├── captura.py        thread de vídeo · reconexão · troca de câmera
├── detector.py       reconhece pessoas a cada ciclo, objetos sob demanda
├── rastreador.py     segue o objeto e descreve a superfície embaixo dele
├── identidades.py    trilhas de pessoas entre quadros (módulo puro)
├── pessoas.py        identidade durável por aparência, sem rosto
├── guardiao.py       máquina de estados · prazos · trava do furto
├── registrador.py    aproximações com duração e distância (módulo puro)
├── geometria.py      retângulos normalizados e distâncias (módulo puro)
├── notificador.py    Telegram · fila com teto · cooldowns
├── armazenamento.py  SQLite e fotos em disco
├── api.py            orquestra tudo e serve o painel
└── config.py         parâmetros no YAML, segredos no .env
web/                  painel (HTML/CSS/JS puros)
ferramentas/          medição da qualidade da identificação
docs/                 arquitetura, decisões, ODS e processo
tests/                suíte automatizada
```

## Testes

```
python -m pytest tests/ -v
```

## Confiabilidade

- O painel não mente. Se a conexão com o servidor cair, um banner vermelho
  "SEM CONEXÃO" toma o topo. A thread de análise morre e a pílula vira
  "Análise parada" (heartbeat `saudavel` no `/api/status`). A câmera para de
  entregar quadros e o vídeo vira "SEM SINAL". Ele nunca reanalisa o último
  quadro congelado como se fosse ao vivo.
- Nada morre calado. O loop de análise, a captura e o envio de alertas
  sobrevivem a exceções e registram o erro no log. A fila do Telegram tem
  teto (200) e descarta o mais antigo.
- O histórico não enche o disco. A cada hora o sistema apaga eventos,
  aproximações e fotos com mais de `retencao_dias` (7 por padrão). Furtos e a
  memória de objetos ficam guardados.

> **Risco aceito:** o servidor escuta na rede local (`0.0.0.0:8000`) sem
> autenticação. Qualquer aparelho no mesmo Wi-Fi pode ver as fotos e desarmar
> a vigilância. A gente aceitou isso para rede doméstica de confiança. Se o
> ambiente mudar, adicione uma senha ou restrinja a `127.0.0.1`.

## Solução de problemas

- **"SEM SINAL" no vídeo** → confira a URL RTSP no VLC. Veja se o PC e a
  câmera estão na mesma rede. Tente `/onvif1` no lugar de `/onvif2`.
- **Vídeo lento** → use o substream (`/onvif2`). Se continuar lento, reduza
  `largura_processamento` no `config.yaml` para 640.
- **Alertas de sumiço falsos** → diminua a "Sensibilidade do sumiço" no
  painel e salve as zonas de novo com a iluminação atual.
- **Telegram não envia** → o botão "Testar Telegram" mostra o diagnóstico.
  Revise o token e o chat_id no `.env`.
