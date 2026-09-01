# Mapas de empatia

O mapa de empatia ajuda a entender como cada parte interessada pensa, sente,
fala e age diante do problema. Ele existe para impedir que a equipe projete o
sistema para si mesma em vez de para quem vai usá-lo.

Fizemos três mapas e cada um cobre uma parte interessada principal. O primeiro
é de quem *opera* o sistema. O segundo é de quem é *filmado* por ele. O
terceiro é da comunidade que perde quando o acervo se esvazia.

O do visitante é o que mais mudou o projeto. Dele veio a decisão de *não* usar
reconhecimento facial e ela não teria surgido do mapa do operador.

---

## 1. Marina, técnica de acervo do museu

*42 anos e formada em Museologia, com 11 anos na instituição. Responde por 340
peças em exposição permanente. Trabalha com dois seguranças por turno e um
sistema de câmeras instalado em 2016.*

### O que ela VÊ

- Uma sala de monitoramento com dezesseis telas e uma pessoa olhando para elas.
- Visitantes que encostam nas peças o tempo todo e sem má intenção.
- Câmeras que gravam tudo e não avisam nada.
- O relatório do último inventário com duas peças em "localização a confirmar"
  há oito meses.
- Notícias de furtos em outros museus e em todas a mesma frase, *"as imagens
  estão sendo analisadas"*.

### O que ela OUVE

- Da direção: *"não temos orçamento para mais segurança este ano."*
- Do fornecedor: *"o nosso sistema inteligente de vigilância custa R$ 4.000
  por mês, mais a instalação."*
- Dos colegas: *"se sumir alguma coisa no seu turno, a responsabilidade é sua."*
- Dos seguranças: *"o alarme dispara tanto à toa que a gente já nem corre mais."*

### O que ela PENSA e SENTE

- *"Eu confio na minha equipe, mas confiança não é controle."*
- Sente um peso constante porque o acervo é insubstituível e a vigilância é
  humana e falha.
- Desconfia de tecnologia que promete demais porque já viu sistema caro virar
  enfeite na parede.
- Tem medo específico de descobrir uma perda *tarde* e sem ter mais o que
  fazer.

### O que ela FALA e FAZ

- Faz rondas extras nos dias de maior movimento e mesmo fora da função.
- Fotografa as peças mais delicadas com o celular no início e no fim do turno.
- Pede à equipe que avise "qualquer coisa estranha" e não consegue definir o
  que é estranho.
- Evita prometer à direção o que não pode garantir.

### DORES

- Uma pessoa não consegue olhar dezesseis telas. O furto acontece na tela que
  ninguém estava olhando.
- Gravação não é proteção. Quando alguém revê a fita, a peça já saiu do prédio.
- Alarme falso destrói a confiança no alarme. Em uma semana a equipe aprende a
  ignorá-lo.
- Solução de mercado pressupõe nuvem, GPU e mensalidade. Nada disso cabe no
  orçamento de museu público.
- A responsabilidade é dela mesmo quando não havia como perceber a tempo.

### GANHOS

- Saber em **segundos** e não em horas.
- Ser avisada no celular mesmo estando em outra ala.
- Ter no dia seguinte um documento que o delegado aceite olhar.
- Poder dizer à direção com números que a proteção melhorou.
- Um sistema que ela mesma instala e opera sem depender de contrato.

---

## 2. Rafael, visitante do museu

*24 anos e estudante de História. Visita museus com frequência e às vezes
sozinho e às vezes levando amigos. Nunca furtou nada e nunca pensou em ser
filmado.*

### O que ele VÊ

- Placas de "sorria, você está sendo filmado" que ele já nem lê.
- Câmeras nos cantos do teto e algumas visivelmente desligadas.
- Seguranças que o acompanham com o olhar quando ele se aproxima demais de uma
  peça.
- Notícias sobre reconhecimento facial em estádios, metrô e shoppings.

### O que ele OUVE

- *"Não pode encostar."*
- Reportagens sobre vazamento de dados biométricos.
- Amigos dizendo que reconhecimento facial erra mais com pessoas negras.
- A discussão pública sobre LGPD sem entender direito o que ela protege.

### O que ele PENSA e SENTE

- *"Eu não fiz nada, mas por que estão me identificando?"*
- Aceita ser filmado e *não* aceita virar registro permanente num banco.
- Sente-se vigiado quando um segurança o segue de perto e isso estraga a
  visita.
- Não se opõe à proteção do acervo. O que ele não aceita é ser tratado como
  suspeito.

### O que ele FALA e FAZ

- Mantém distância maior que a necessária das peças para evitar
  constrangimento.
- Evita voltar a lugares onde se sentiu vigiado demais.
- Comenta nas redes quando acha uma medida invasiva.
- Não pergunta como os dados são tratados porque não sabe a quem perguntar.

### DORES

- Ser identificado nominalmente sem consentimento nem finalidade clara.
- Não ter como saber se sua imagem virou dado biométrico nem por quanto tempo.
- Vigilância ostensiva transformando uma visita cultural em experiência
  desconfortável.
- Ser confundido com suspeito por causa de um algoritmo que ninguém explica.

### GANHOS

- Um acervo protegido que continua existindo para ele visitar.
- **Nenhum dado biométrico** gerado a partir dele.
- Vigilância dirigida ao objeto e com as pessoas fora do foco.
- Descarte automático: o que o sistema guarda expira em horas e não fica para
  sempre.

> **Este mapa produziu a decisão mais restritiva do projeto.** O sistema não
> faz reconhecimento facial, por escolha registrada em
> [`decisoes/0004-sem-reconhecimento-facial.md`](decisoes/0004-sem-reconhecimento-facial.md).
> O descritor usado identifica roupa e perde a validade em 12 horas. Sem este
> mapa, a equipe teria projetado a solução tecnicamente mais precisa, e ela é
> também a legalmente mais arriscada.

---

## 3. Dona Ivete, moradora do entorno

*68 anos e mora a três quadras do museu desde que nasceu. Estudou lá quando
criança e levou os filhos e agora leva os netos.*

### O que ela VÊ

- O prédio do museu como parte da paisagem da vida dela.
- Salas que fecharam por falta de verba.
- A reportagem do incêndio do Museu Nacional, que ela assistiu chorando.

### O que ela OUVE

- Vizinhos dizendo que "aquilo ali vive abandonado".
- Na igreja e na associação de moradores o orgulho vem misturado com
  resignação.
- Netos perguntando por que uma sala está fechada.

### O que ela PENSA e SENTE

- *"Aquilo ali é da gente."*
- Sente que patrimônio perdido não volta e isso é diferente de qualquer outro
  roubo.
- Orgulho do bairro ligado à existência do museu.
- Impotência: acha que não há nada que ela possa fazer a respeito.

### O que ela FALA e FAZ

- Leva visita de fora para conhecer.
- Reclama na associação de moradores quando o museu reduz horário.
- Conta aos netos histórias ligadas às peças.

### DORES

- Perda irreversível. Peça furtada raramente volta e nunca volta igual.
- Ver o acervo do bairro se esvaziar aos poucos e sem ninguém dar notícia.
- Saber que falta dinheiro para proteção e que a alternativa cara não virá.

### GANHOS

- O acervo continua existindo para os netos.
- Uma solução barata que instituições pequenas consigam adotar de fato.
- Menos peças perdidas e mais salas abertas.

> Este mapa é o que liga o projeto à **ODS 11**. Patrimônio cultural não
> pertence só a quem administra o prédio. Ele é a memória de uma comunidade, e
> a meta 11.4 fala exatamente em salvaguardá-la.

---

## O que os mapas mudaram no projeto

Um mapa de empatia que não muda decisão nenhuma foi feito por obrigação. Estes
três produziram quatro exigências concretas.

| Veio do mapa de | Virou esta exigência |
|---|---|
| Marina (técnica de acervo) | Alerta em **segundos**, e não gravação para consulta posterior |
| Marina (técnica de acervo) | Sem alarme falso: quem passa na frente não dispara nada |
| Rafael (visitante) | **Sem reconhecimento facial**, com descritor que expira em 12 h |
| Dona Ivete (comunidade) | Custo zero de software e execução em computador reaproveitado |
