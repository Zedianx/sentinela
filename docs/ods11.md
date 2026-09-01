# ODS 11.4 — patrimônio cultural

## A meta que o projeto endereça

> **11.4** — Fortalecer os esforços para proteger e salvaguardar o patrimônio
> cultural e natural do mundo.
> *(Objetivos de Desenvolvimento Sustentável, ONU — ODS 11: Cidades e
> Comunidades Sustentáveis)*

Patrimônio cultural não é abstração: são acervos que existem fisicamente, em
salas que qualquer pessoa atravessa. O Museu Nacional queimou em 2018 e levou
20 milhões de itens. Em 2022, três obras foram furtadas da Pinacoteca de São
Paulo em plena luz do dia. O que essas perdas têm em comum não é falta de
câmeras — é que **ninguém estava olhando para a câmera certa no minuto certo**.

Uma sala de museu tem dezenas de objetos e uma pessoa vigiando dezenas de
telas. O Sentinela inverte a pergunta. Em vez de "o que está acontecendo nesta
sala?", ele responde **"aquele objeto ainda está ali?"** — e avisa em segundos
quando a resposta muda.

## Por que este recorte, e não outro

A meta 11.4 fala de *salvaguardar*. Vigilância genérica não salvaguarda nada:
grava o furto para você assistir depois. O que protege é reduzir o tempo entre
o objeto sair e alguém saber disso.

É por isso que o sistema mede esse tempo e trata como requisito, não como
detalhe. A pior reação medida em teste real foi de 26 segundos; hoje o teto é
de 1,5 a 6 segundos, dependendo da evidência disponível. Um sistema que
demora um minuto não protege patrimônio — documenta a perda.

## Stakeholders

Quem é afetado, o que cada um precisa, e como o sistema entrega isso.

| Stakeholder | O que ele precisa | O que o sistema entrega | Interesse | Influência |
|---|---|---|---|---|
| **Museus e instituições culturais** | Saber que uma peça saiu do lugar antes que ela saia do prédio | Alerta em segundos, com foto do antes e do momento | Alto | Alto |
| **Curadores e técnicos de acervo** | Distinguir manuseio autorizado de furto; histórico de quem chegou perto | Estados separados: "movendo" ≠ "removido"; registro de aproximações com duração | Alto | Médio |
| **Seguranças de sala** | Um aviso que valha a pena interromper a ronda | Alerta com hierarquia (atenção → crítico → violado) e som distinto por nível | Alto | Baixo |
| **Polícia Civil** | Prova utilizável em inquérito: quando, o quê, quem estava perto | Dossiê com duas fotos, horário, e recortes das pessoas em cena | Médio | Alto |
| **Exército / Polícia Militar** *(guarda de acervos militares e históricos)* | Operar sem depender de internet nem de nuvem | Sistema 100% local; a rede só é usada se o operador configurar o Telegram | Médio | Médio |
| **Visitantes** | Não ser vigiado nominalmente por estar num museu | **Sem reconhecimento facial**, por decisão de projeto; o descritor é de roupa e expira em 12 h | Médio | Baixo |
| **Encarregado de dados (LGPD)** | Garantir que o sistema não crie base biométrica | Nenhum template facial é gerado ou armazenado; ver `docs/decisoes/0004-sem-reconhecimento-facial.md` | Baixo | Alto |
| **Equipe de TI da instituição** | Instalar sem servidor, sem GPU, sem contrato de nuvem | Roda num notebook comum; dependências instaladas por um script | Baixo | Médio |

A linha do visitante e a do encarregado de dados existem de propósito. É
tentador tratar stakeholder como "quem paga", mas quem é **filmado** também é
parte interessada — e é dele que vem a restrição mais dura do projeto.

## Mapa de valor

Estrutura do Canvas de Proposta de Valor (Osterwalder), no formato usado em
aula.

### Perfil: técnico de acervo / segurança de sala

**Tarefas do usuário**
- *Funcional:* garantir que N peças expostas continuem expostas ao fim do turno.
- *Funcional:* saber, depois de um incidente, o que aconteceu e quem estava lá.
- *Social/Emocional:* não ser responsabilizado por uma perda que ninguém tinha
  como perceber a tempo.

**Dores reais**
- Uma pessoa vigiando muitas telas não consegue olhar todas — e o furto
  acontece justamente na tela que ela não estava olhando.
- Gravação só serve depois. Quando alguém revê a fita, o objeto já saiu do
  prédio.
- Alarme que dispara à toa é pior que alarme nenhum: em uma semana a equipe
  aprende a ignorá-lo.
- Sistemas de vigilância inteligente pressupõem nuvem, GPU e contrato mensal —
  fora do orçamento de museu pequeno e de acervo público.

**Ganhos almejados**
- Saber em segundos, não em horas.
- Ser avisado no celular, mesmo longe da sala.
- Ter, no dia seguinte, um documento que o delegado aceite olhar.

### Mapa de valor (solução de engenharia)

**Produtos e serviços**
- Sistema local de proteção de objeto por visão computacional, rodando num
  notebook comum, com painel web acessível por qualquer navegador da rede.
- Dossiê automático de furto: duas fotos de prova (objeto no lugar e o
  instante em que sumiu) mais o recorte de cada pessoa que esteve em cena.
- Notificação por Telegram com as fotos, para quem não está diante do painel.

**Aliviadores de dores**
- O sistema olha um objeto por vez, sem cansar: substitui "vigiar muitas telas"
  por "responder uma pergunta".
- Distingue *levaram* de *está tapado* olhando a superfície embaixo do objeto —
  é isso que evita o alarme falso quando alguém passa na frente.
- Na dúvida, espera: toda incerteza cai no caminho lento, nunca em falso
  positivo. Quem passa reto não gera alerta; quem ronda, gera.
- Sem nuvem, sem GPU, sem mensalidade. As dependências são livres.

**Criadores de ganho**
- Confirmação de remoção em 1,5 s quando a evidência é clara (a superfície de
  baixo reapareceu); até 6 s quando algo cobre a cena.
- Identidade das pessoas que se aproximaram, sem reconhecimento facial —
  o painel diz "Pessoa #3 · 4ª visita" em vez de um número novo a cada vez.
- Histórico consultável: quanto tempo o objeto ficou seguro, quem chegou
  perto, por quanto tempo e a que distância.

## Indicadores

O que a equipe vai medir para afirmar que a meta 11.4 foi endereçada. Os
valores de referência foram medidos em teste real, não estimados.

| Indicador | Baseline | Meta |
|---|---|---|
| Tempo entre o objeto sair e o alerta | 26 s (versão inicial) | ≤ 6 s |
| Falsos positivos por hora de operação | não medido | 0 em 2 h de cena com movimento |
| Identidades criadas por pessoa real | 6,5× | ≤ 1,5× |
| Dossiês com contagem correta de pessoas | inflava para 3 com 1 pessoa | 100% |
| Operação sem internet | dependia de rede no arranque | 100% offline após instalação |
