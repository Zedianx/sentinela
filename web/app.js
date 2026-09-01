/* SENTINELA · dashboard
   Sem frameworks. Faz polling leve da API, canvas para marcação,
   Web Audio para os sons de alerta. */

const $ = (id) => document.getElementById(id);

/* --------------------------------------------------------- saúde da conexão
   Um painel de vigilância NUNCA pode mentir. Se o servidor sumir ou a
   análise morrer, isso tem que gritar, não congelar num verde antigo. */
const conexao = { falhas: 0, caida: false };

async function pedir(url, opcoes) {
  // fetch não rejeita em 4xx/5xx. Sem esta checagem um erro 500 passava
  // como sucesso e a tela seguia mostrando dados velhos. A contabilidade de
  // saúde vive aqui para valer em TODO acesso, inclusive os de clique.
  let r;
  try {
    r = await fetch(url, opcoes);
  } catch (e) {
    registrarFalha();
    throw e;
  }
  if (!r.ok) {
    registrarFalha();
    throw new Error(`HTTP ${r.status} em ${url}`);
  }
  registrarSucesso();
  return r.json();
}

function registrarSucesso() {
  conexao.falhas = 0;
  if (conexao.caida) {
    conexao.caida = false;
    $("banner-conexao").classList.add("oculto");
    const video = $("video");
    if (!video.dataset.desligado) video.src = "/stream?t=" + Date.now();
  }
}

function registrarFalha() {
  conexao.falhas += 1;
  if (conexao.falhas >= 3 && !conexao.caida) {
    conexao.caida = true;
    $("banner-conexao").classList.remove("oculto");
    const pilula = $("pilula-estado");
    pilula.className = "pilula estado-inativo";
    pilula.textContent = "Sem conexão";
  }
}

/* Polling por setTimeout encadeado. Ele nunca empilha requisição quando o
   servidor demora e desacelera sozinho quando a conexão cai. Também hiberna com a
   aba em segundo plano. */
function pollar(fn, intervaloMs) {
  const passo = async () => {
    if (!document.hidden) {
      try { await fn(); } catch { /* pedir() já contabilizou a falha */ }
    }
    const espera = conexao.caida ? Math.max(intervaloMs, 4000) : intervaloMs;
    setTimeout(passo, espera);
  };
  passo();
}

/* aviso não-bloqueante: alert() congela os timers e até o som do alarme */
let _avisoTimer = null;
let _avisouIdentidade = false;

function avisar(texto, tom = "info") {
  const el = $("aviso");
  el.textContent = texto;
  el.className = `aviso aviso-${tom}`;
  clearTimeout(_avisoTimer);
  _avisoTimer = setTimeout(() => el.classList.add("oculto"), 6000);
}

const NOME_ESTADO = {
  MONITORANDO: "Monitorando",
  ATENCAO: "Atenção",
  MOVENDO: "Objeto em movimento",
  PROCURANDO: "Procurando objeto",
  CRITICO: "Crítico",
  VIOLADO: "Violado",
};
const COR_ESTADO = {
  MONITORANDO: "verde", ATENCAO: "ambar", MOVENDO: "ambar",
  PROCURANDO: "ambar", CRITICO: "vermelho", VIOLADO: "vermelho",
};
const NOME_EVENTO = {
  atencao: "Atenção", critico: "Crítico", violado: "Removido",
  restaurado: "De volta", movimento: "Movimento", procurando: "Procurando",
};

/* ------------------------------------------------------------ relógio OSD */
setInterval(() => {
  $("osd-relogio").textContent = new Date().toLocaleTimeString("pt-BR");
}, 500);

/* ------------------------------------------------------------- sons (Web Audio) */
const som = {
  ctx: null,
  ativo: localStorage.getItem("som_ativo") !== "0",
  volume: parseFloat(localStorage.getItem("som_volume") || "0.6"),

  destravar() {
    if (!this.ctx) {
      try { this.ctx = new (window.AudioContext || window.webkitAudioContext)(); }
      catch { return; }
    }
    if (this.ctx.state === "suspended") this.ctx.resume();
    $("banner-som").classList.add("oculto");
  },

  nota(freq, inicio, duracao, tipo = "sine", ganho = 1) {
    const t = this.ctx.currentTime + inicio;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    osc.type = tipo;
    osc.frequency.value = freq;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(this.volume * ganho * 0.5 + 0.0001, t + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, t + duracao);
    osc.connect(g).connect(this.ctx.destination);
    osc.start(t);
    osc.stop(t + duracao + 0.05);
  },

  tocar(tipo) {
    if (!this.ativo || !this.ctx || this.ctx.state !== "running") return;
    switch (tipo) {
      case "atencao":     // dois bipes suaves
        this.nota(880, 0, 0.14); this.nota(880, 0.22, 0.14); break;
      case "movimento":   // bipe único médio
        this.nota(660, 0, 0.18, "triangle"); break;
      case "procurando":  // dois bipes graves
        this.nota(440, 0, 0.16, "triangle"); this.nota(392, 0.24, 0.2, "triangle"); break;
      case "critico":     // sequência urgente
        for (let i = 0; i < 4; i++) {
          this.nota(i % 2 ? 990 : 660, i * 0.16, 0.12, "square", 0.7);
        }
        break;
      case "violado":     // alarme ~3 s
        for (let i = 0; i < 8; i++) {
          this.nota(i % 2 ? 880 : 587, i * 0.36, 0.3, "square", 0.8);
        }
        break;
      case "restaurado":  // acorde de resolução
        this.nota(523, 0, 0.3); this.nota(659, 0.10, 0.3); this.nota(784, 0.20, 0.45);
        break;
    }
  },
};

window.addEventListener("pointerdown", () => som.destravar(), { once: false });
if (som.ativo) $("banner-som").classList.remove("oculto");

function atualizarBotaoSom() {
  $("btn-som").classList.toggle("mudo", !som.ativo);
  $("btn-som").textContent = som.ativo ? "🔔" : "🔕";
}
$("btn-som").addEventListener("click", () => {
  som.ativo = !som.ativo;
  localStorage.setItem("som_ativo", som.ativo ? "1" : "0");
  atualizarBotaoSom();
  if (som.ativo) som.tocar("atencao"); // feedback imediato
});
$("cfg-volume").value = som.volume;
$("cfg-volume").addEventListener("input", () => {
  som.volume = parseFloat($("cfg-volume").value);
  localStorage.setItem("som_volume", som.volume);
});
$("cfg-volume").addEventListener("change", () => som.tocar("atencao"));
atualizarBotaoSom();

/* ----------------------------------------------------------- status */
async function atualizarStatus() {
  try {
    const status = await pedir("/api/status");

    // sem objeto marcado não há o que monitorar e dizer "Monitorando" mentiria.
    const rotuloEstado = status.objeto_definido
      ? (NOME_ESTADO[status.estado] || status.estado)
      : "Sem objeto";
    $("moldura").className = "moldura estado-" + status.estado.toLowerCase();
    const pilula = $("pilula-estado");
    if (status.saudavel === false) {
      // o servidor responde mas a THREAD DE ANÁLISE parou. É pior que ficar offline
      // porque tudo parece normal. Este aviso impede a mentira.
      pilula.className = "pilula estado-violado";
      pilula.textContent = "Análise parada";
    } else {
      pilula.className = "pilula estado-" + (status.objeto_definido ? status.estado.toLowerCase() : "inativo");
      pilula.textContent = rotuloEstado;
    }
    $("marca-ponto").className = "marca-ponto cor-" + (COR_ESTADO[status.estado] || "verde");

    marcarInfo($("info-camera"), status.camera_conectada, "Câmera OK", "Câmera offline");
    // duas taxas diferentes: a análise é o que protege o objeto, o vídeo é
    // só o que se vê. Mostrar uma só faria parecer que o sistema está lento
    // quando está fluido, ou fluido quando a análise parou.
    $("info-fps").textContent = `${status.fps} fps`;
    $("info-fps").title =
      `Análise (YOLO + rastreador): ${status.fps} fps\n` +
      `Vídeo do painel: ${status.fps_video} fps\n` +
      `Câmera entrega: ${status.fps_camera} fps` +
      (status.resolucao_camera && status.resolucao_camera[0]
        ? ` a ${status.resolucao_camera[0]}×${status.resolucao_camera[1]}` : "");
    marcarInfo($("info-telegram"), status.telegram, "Telegram OK", "Telegram offline");
    // só aparece quando está degradado. O sistema continua vendo pessoas
    // e para de saber quem é quem, e isso precisa ser dito.
    if (status.identidade_pessoas === false && !_avisouIdentidade) {
      _avisouIdentidade = true;
      avisar(
        "Não estou identificando as pessoas (rastreador indisponível). " +
        "Ainda detecto quem chega perto, mas não sei se é a mesma pessoa de antes.",
        "erro"
      );
    }

    if (status.objeto_definido) {
      const nome = capitalizar(status.rotulo || "objeto");
      const pct = Math.round((status.similaridade || 0) * 100);
      const extra = status.estado === "PROCURANDO" || status.estado === "VIOLADO"
        ? "fora de vista" : pct + "% conferido";
      // aviso permanente: um objeto pequeno demais não é reconhecível de volta,
      // e o usuário precisa saber disso o tempo todo e não num toast de 6 s.
      const alerta = status.identificavel === false ? " · ⚠ pequeno demais" : "";
      $("osd-objeto").textContent = `Protegendo: ${nome} · ${extra}${alerta}`;
      $("w-protegendo").textContent = nome;
    } else {
      $("osd-objeto").textContent = "Nenhum objeto protegido · use “Marcar objeto”";
      $("w-protegendo").textContent = "—";
    }
  } catch { /* servidor reiniciando: o próximo ciclo resolve */ }
}

function marcarInfo(el, ok, textoOk, textoOff) {
  el.textContent = ok ? textoOk : textoOff;
  el.className = "info-item " + (ok ? "ok" : "off");
}

const capitalizar = (t) => (t ? t.charAt(0).toUpperCase() + t.slice(1) : t);

const escapar = (t) =>
  String(t ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const PIXEL_VAZIO = "data:image/gif;base64,R0lGODlhAQABAAAAACw=";

/* Um snapshot pode ter sido apagado do disco (limpeza antiga, arquivo movido).
   Melhor um quadro cinza do que o ícone de imagem quebrada do navegador. */
function foto(arquivo, alt = "") {
  if (!arquivo) return `<img alt="" src="${PIXEL_VAZIO}">`;
  return (
    `<img src="/snapshots/${encodeURIComponent(arquivo)}" alt="${escapar(alt)}"` +
    ` loading="lazy" onerror="this.onerror=null;this.src='${PIXEL_VAZIO}';` +
    `this.classList.add('foto-ausente')">`
  );
}

/* ----------------------------------------------------------- eventos + som */
let ultimoEventoId = null;

async function atualizarEventos() {
  try {
    const eventos = await pedir("/api/eventos?limite=40");
    const log = $("log");
    if (!eventos.length) {
      log.innerHTML = '<li class="log-vazio">Nenhum evento ainda. Área segura.</li>';
      ultimoEventoId = 0;
      return;
    }
    if (eventos[0].id === ultimoEventoId) return;

    if (ultimoEventoId !== null) {
      // Toca o som do evento mais grave que chegou desde o último ciclo.
      //
      // A ordem aqui é do menos grave para o mais grave, então o `.pop()`
      // pega o último, que é o pior. Tipo que não estiver nesta lista faz o
      // `indexOf` devolver -1 e vai parar no começo, e aí o som dele nunca
      // toca. Quem acrescentar tipo de evento novo no guardião tem que
      // acrescentar aqui também, e o comentário-âncora de
      // `guardiao._evento_transicao` lista os outros lugares.
      const novos = eventos.filter((e) => e.id > ultimoEventoId);
      const gravidade = ["restaurado", "movimento", "procurando", "atencao", "critico", "violado"];
      const desconhecidos = novos.filter((e) => gravidade.indexOf(e.tipo) < 0);
      if (desconhecidos.length) {
        console.warn("tipo de evento sem gravidade definida", desconhecidos.map((e) => e.tipo));
      }
      const pior = novos
        .filter((e) => (regras[e.tipo] || {}).som !== false)
        .sort((a, b) => gravidade.indexOf(a.tipo) - gravidade.indexOf(b.tipo))
        .pop();
      if (pior) som.tocar(pior.tipo);
    }
    ultimoEventoId = eventos[0].id;

    log.innerHTML = eventos
      .map(
        (e) =>
          `<li class="t-${escapar(e.tipo)}"><span class="ponto t-${escapar(e.tipo)}"></span>` +
          `<span class="msg">${escapar(e.mensagem)}</span>` +
          `<span class="hora num">${escapar(e.hora)}</span></li>`
      )
      .join("");
  } catch { /* idem */ }
}

/* ------------------------------------------------------------- alerta de furto */
let furtoAtivo = false;
let furtoAdiado = false;  // usuário foi marcar outro objeto: não reabra o alerta

/* Com um furto em aberto o painel toma a tela e o vídeo é desligado de fato
   (sem src o navegador encerra a conexão do stream). A câmera só volta
   quando o usuário escolhe o que fazer. */
function aplicarModoFurto(ativo) {
  // a lupa (foto ampliada) tem z-index acima de tudo. Um furto que chega
  // com ela aberta ficaria escondido atrás da própria evidência.
  if (ativo) fecharLupa();
  document.body.classList.toggle("modo-furto", ativo);
  const video = $("video");
  if (ativo) {
    if (video.getAttribute("src")) {
      video.dataset.desligado = "1";
      video.removeAttribute("src");
    }
  } else if (video.dataset.desligado) {
    delete video.dataset.desligado;
    video.src = "/stream?t=" + Date.now();
  }
}

function sairDoFurto() {
  furtoAtivo = false;
  $("alerta-furto").classList.add("oculto");
  aplicarModoFurto(false);
}

async function atualizarFurto() {
  try {
    const r = await pedir("/api/furto");
    const mostrar = r.ativo && !furtoAdiado;
    const painel = $("alerta-furto");
    painel.classList.toggle("oculto", !mostrar);
    aplicarModoFurto(mostrar);
    if (!mostrar) { furtoAtivo = false; return; }

    const f = r.furto;
    if (!furtoAtivo) {
      furtoAtivo = true;
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
    $("furto-titulo").textContent =
      `${capitalizar(f.rotulo || "O objeto")} saiu da área protegida`;
    $("furto-quando").textContent = `${f.data} às ${f.hora}`;

    mostrarProva("prova-antes", "furto-antes", f.foto_antes);
    mostrarProva("prova-momento", "furto-momento", f.foto_momento);

    const ul = $("furto-suspeitos");
    if (!f.suspeitos.length) {
      ul.innerHTML =
        '<li class="vazio">Ninguém foi detectado na área nesse período.</li>';
      return;
    }
    ul.innerHTML = f.suspeitos
      .map((suspeito) => {
        const img = foto(suspeito.snapshot, "Pessoa registrada perto do objeto");
        const onde = suspeito.presente ? "estava na cena" : "já tinha saído da cena";
        return (
          `<li>${img}<span class="aprox-info">` +
          `<span class="aprox-titulo">${escapar(suspeito.quem || "Pessoa " + suspeito.pessoa_id)} · ${onde}</span>` +
          `<span class="aprox-detalhe">${proximidade(suspeito)}</span></span>` +
          `<span class="aprox-hora num">${escapar(suspeito.hora)}</span></li>`
        );
      })
      .join("");
  } catch { /* idem */ }
}

/* A distância é uma fração do quadro e "0.026" não diz nada a quem lê o
   dossiê. O que importa é se a pessoa estava ao alcance do objeto. */
function proximidade(suspeito) {
  const d = suspeito.dist_minima;
  if (d == null) return "esteve na cena";
  if (d <= 0.001) return "encostou no objeto";
  if (d <= 0.06) return "estava ao alcance do objeto";
  if (d <= 0.18) return "chegou perto do objeto";
  return "esteve na cena, longe do objeto";
}

function mostrarProva(idFigura, idImagem, arquivo) {
  const figura = $(idFigura);
  figura.classList.toggle("oculto", !arquivo);
  if (arquivo) $(idImagem).src = "/snapshots/" + encodeURIComponent(arquivo);
}

$("btn-furto-dispensar").addEventListener("click", async () => {
  // sair da tela SEMPRE, mesmo se o POST falhar. Sem o finally o usuário
  // ficava preso no alerta de tela cheia com a câmera desligada.
  try {
    await pedir("/api/furto/dispensar", { method: "POST" });
  } catch {
    avisar("Não consegui falar com o Sentinela. Tento de novo em instantes.", "erro");
  } finally {
    furtoAdiado = false;
    sairDoFurto();
    atualizarFurto();
    atualizarStatus();
  }
});

/* Marcar exige a câmera de volta. O próprio "Marcar objeto" já solta a
   marcação antiga e encerra o alerta no backend. */
function irMarcarNovoObjeto() {
  $("btn-editar").click();
}
$("btn-furto-novo").addEventListener("click", irMarcarNovoObjeto);
$("btn-furto-limpar").addEventListener("click", async () => {
  await limparHistorico();
  irMarcarNovoObjeto();
});

/* ------------------------------------------------------ visualizador de fotos */
const AMPLIAVEIS = ".prova img, .furto-suspeitos img, .lista-aproximacoes img, .lista-objetos img";

function abrirLupa(img) {
  const src = img.getAttribute("src");
  if (!src || src.startsWith("data:")) return;   // placeholder vazio
  $("lupa-img").src = src;
  $("lupa-img").alt = img.alt || "";
  const legenda = img.closest("figure")?.querySelector("figcaption")?.childNodes[0]
    || img.closest("li")?.querySelector(".aprox-titulo, .objeto-nome");
  $("lupa-legenda").textContent = legenda ? legenda.textContent.trim() : "";
  $("lupa").classList.remove("oculto");
  $("lupa-fechar").focus();
}

function fecharLupa() {
  $("lupa").classList.add("oculto");
  $("lupa-img").removeAttribute("src");
}

document.addEventListener("click", (e) => {
  const img = e.target.closest(AMPLIAVEIS);
  if (img) { abrirLupa(img); return; }
  // clicar no fundo (não na figura) fecha.
  if (e.target.id === "lupa" || e.target.id === "lupa-fechar") fecharLupa();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("lupa").classList.contains("oculto")) fecharLupa();
});

/* ---------------------------------------------------------- limpar histórico */
async function limparHistorico() {
  try {
    await pedir("/api/historico/limpar", { method: "POST" });
  } catch {
    avisar("A limpeza falhou. Verifique a conexão e tente de novo.", "erro");
    return;
  }
  ultimoEventoId = null;
  furtoAtivo = false;
  await Promise.allSettled([
    atualizarEventos(), atualizarFurto(),
    atualizarAproximacoes(), atualizarEstatisticas(),
  ]);
  avisar("Histórico limpo.", "ok");
}

$("btn-limpar").addEventListener("click", async () => {
  if (!confirm("Apagar todos os eventos, aproximações e fotos registradas?\n"
             + "Os objetos que você nomeou continuam salvos.")) return;
  await limparHistorico();
});

/* ------------------------------------------------------- memória de objetos */
let objetosConhecidos = [];

async function atualizarObjetos() {
  try {
    objetosConhecidos = await pedir("/api/objetos");
    const ul = $("lista-objetos");
    if (!objetosConhecidos.length) {
      ul.innerHTML = '<li class="vazio">Nenhum objeto nomeado ainda.</li>';
      return;
    }
    ul.innerHTML = objetosConhecidos
      .map((o) => {
        const vistas = o.vistas > 1 ? ` <span class="aprox-detalhe">${o.vistas} aparências</span>` : "";
        return (
          `<li>${foto(o.thumb, o.nome)}` +
          `<span class="objeto-nome">${escapar(o.nome)}${vistas}</span>` +
          `<button class="btn-esquecer" data-nome="${escapar(o.nome)}" ` +
          `title="Esquecer este objeto" aria-label="Esquecer ${escapar(o.nome)}">×</button></li>`
        );
      })
      .join("");
    ul.querySelectorAll(".btn-esquecer").forEach((b) =>
      b.addEventListener("click", async () => {
        await fetch("/api/objetos/" + encodeURIComponent(b.dataset.nome), { method: "DELETE" });
        atualizarObjetos();
      })
    );
  } catch { /* idem */ }
}

/* Não reconhecer não quer dizer que é um objeto novo. Pode ser o mesmo de
   sempre visto de outro jeito. Oferecer os nomes já conhecidos deixa o
   usuário confirmar, e o sistema aprende essa nova aparência. */
function mostrarSugestoesDeNome() {
  const alvo = $("sugestoes-lista");
  $("sugestoes-nome").classList.toggle("oculto", !objetosConhecidos.length);
  if (!objetosConhecidos.length) return;
  alvo.innerHTML = objetosConhecidos
    .slice(0, 6)
    .map((o) => `<button type="button" class="btn-sugestao">${escapar(o.nome)}</button>`)
    .join("");
  alvo.querySelectorAll(".btn-sugestao").forEach((b) =>
    b.addEventListener("click", () => {
      $("campo-nome").value = b.textContent;
      $("form-nome").requestSubmit();
    })
  );
}

$("form-nome").addEventListener("submit", async (e) => {
  e.preventDefault();
  const nome = $("campo-nome").value.trim();
  if (!nome) return;
  let r;
  try {
    r = await pedir("/api/objetos/nome", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nome }),
    });
  } catch {
    avisar("Não consegui salvar o nome. Verifique a conexão.", "erro");
    return;
  }
  if (!r.ok) { avisar(r.erro || "Não consegui salvar o nome.", "erro"); return; }
  avisar(`Aprendido: ${nome}.`, "ok");
  $("painel-nome").classList.add("oculto");
  $("sugestoes-nome").classList.add("oculto");
  $("campo-nome").value = "";
  await atualizarObjetos();
  atualizarStatus();
});
$("btn-nome-pular").addEventListener("click", () => {
  $("painel-nome").classList.add("oculto");
  $("sugestoes-nome").classList.add("oculto");
  $("campo-nome").value = "";
});

/* ------------------------------------------------------ estatísticas + aproximações */
function formatarDuracao(segundos) {
  if (segundos == null || segundos < 0) return "—";
  if (segundos < 60) return Math.round(segundos) + "s";
  const min = Math.floor(segundos / 60);
  if (min < 60) return min + " min";
  const h = Math.floor(min / 60);
  return `${h}h ${String(min % 60).padStart(2, "0")}min`;
}

async function atualizarEstatisticas() {
  try {
    const e = await pedir("/api/estatisticas?horas=24");
    $("w-seguro").textContent = e.seguro_desde
      ? formatarDuracao(Date.now() / 1000 - e.seguro_desde)
      : "agora não";
    $("w-aproximacoes").textContent = e.aproximacoes + (e.abertas ? ` (+${e.abertas})` : "");
    $("w-saidas").textContent = e.saidas;
  } catch { /* idem */ }
}

async function atualizarAproximacoes() {
  try {
    const lista = await pedir("/api/aproximacoes?limite=12");
    const ul = $("lista-aproximacoes");
    if (!lista.length) {
      ul.innerHTML = '<li class="vazio">Nenhuma aproximação registrada.</li>';
      return;
    }
    ul.innerHTML = lista
      .map((a) => {
        const img = foto(a.snapshot, "Registro da aproximação");
        const selo = a.zona_maxima === "critica"
          ? '<span class="selo critica">chegou perto</span>'
          : '<span class="selo atencao">na área</span>';
        const dur = a.duracao_s != null ? formatarDuracao(a.duracao_s) : "em andamento";
        return (
          `<li>${img}<span class="aprox-info">` +
          `<span class="aprox-titulo">${escapar(a.quem || "Pessoa " + a.pessoa_id)} ${selo}</span>` +
          `<span class="aprox-detalhe">ficou ${dur}</span></span>` +
          `<span class="aprox-hora num">${a.hora_entrada}</span></li>`
        );
      })
      .join("");
  } catch { /* idem */ }
}

/* ------------------------------------------------------------- regras de alerta */
let regras = {};
const ORDEM_REGRAS = ["atencao", "critico", "violado", "restaurado", "movimento", "procurando"];

async function carregarRegras() {
  try {
    regras = await pedir("/api/alertas");
    const alvo = $("linhas-alertas");
    alvo.innerHTML = ORDEM_REGRAS.filter((t) => regras[t])
      .map((t) => {
        const r = regras[t];
        return (
          `<div class="linha-alerta" data-tipo="${t}">` +
          `<span class="nome"><span class="ponto t-${t}"></span>${NOME_EVENTO[t] || t}</span>` +
          `<input type="checkbox" class="chave" data-campo="telegram" ${r.telegram ? "checked" : ""}` +
          ` aria-label="Telegram para ${NOME_EVENTO[t] || t}">` +
          `<input type="checkbox" class="chave" data-campo="som" ${r.som ? "checked" : ""}` +
          ` aria-label="Som para ${NOME_EVENTO[t] || t}">` +
          `</div>`
        );
      })
      .join("");
    alvo.querySelectorAll(".chave").forEach((chave) =>
      chave.addEventListener("change", async (ev) => {
        const linha = ev.target.closest(".linha-alerta");
        const tipo = linha.dataset.tipo;
        const campo = ev.target.dataset.campo;
        regras[tipo][campo] = ev.target.checked;
        try {
          await pedir("/api/alertas", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ regras }),
          });
        } catch {
          // um toggle verde que o servidor nunca recebeu é uma promessa
          // falsa de alerta. Reverter na tela é a única resposta honesta.
          regras[tipo][campo] = !ev.target.checked;
          ev.target.checked = regras[tipo][campo];
          avisar("A regra não foi salva. Verifique a conexão.", "erro");
        }
      })
    );
  } catch {
    // sem as regras o cartão ficaria vazio para sempre, então tenta de novo.
    setTimeout(() => carregarRegras().catch(() => {}), 10000);
  }
}

/* -------------------------------------------------------- editor de zonas */
const canvas = $("editor");
const ctx = canvas.getContext("2d");
let editando = false;
let arrastando = false;
let inicio = null;
let retangulo = null; // {x, y, w, h} normalizado

function redimensionarCanvas() {
  const video = $("video");
  // vindo do modo furto o vídeo acabou de religar e ainda não tem tamanho.
  if (!video.clientWidth || !video.clientHeight) {
    if (editando) setTimeout(redimensionarCanvas, 120);
    return;
  }
  canvas.width = video.clientWidth;
  canvas.height = video.clientHeight;
  desenhar();
}
window.addEventListener("resize", redimensionarCanvas);

function posicao(e) {
  const r = canvas.getBoundingClientRect();
  const cx = (e.touches ? e.touches[0].clientX : e.clientX) - r.left;
  const cy = (e.touches ? e.touches[0].clientY : e.clientY) - r.top;
  return { x: cx / r.width, y: cy / r.height };
}

function desenhar() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!retangulo) return;
  const W = canvas.width, H = canvas.height;
  const mc = parseFloat($("faixa-critica").value);
  const ma = parseFloat($("faixa-atencao").value);

  const zonas = [
    { m: ma, cor: "#FF9F0A", tracejado: true },
    { m: mc, cor: "#FF9F0A", tracejado: false },
    { m: 0, cor: "#FFFFFF", tracejado: false },
  ];
  for (const z of zonas) {
    const x = Math.max(0, retangulo.x - z.m) * W;
    const y = Math.max(0, retangulo.y - z.m) * H;
    const x2 = Math.min(1, retangulo.x + retangulo.w + z.m) * W;
    const y2 = Math.min(1, retangulo.y + retangulo.h + z.m) * H;
    ctx.strokeStyle = z.cor;
    ctx.lineWidth = 2;
    ctx.setLineDash(z.tracejado ? [8, 6] : []);
    ctx.strokeRect(x, y, x2 - x, y2 - y);
  }
  ctx.setLineDash([]);
}

canvas.addEventListener("pointerdown", (e) => {
  if (!editando) return;
  arrastando = true;
  inicio = posicao(e);
  retangulo = { x: inicio.x, y: inicio.y, w: 0, h: 0 };
});
canvas.addEventListener("pointermove", (e) => {
  if (!editando || !arrastando) return;
  const p = posicao(e);
  retangulo = {
    x: Math.min(inicio.x, p.x),
    y: Math.min(inicio.y, p.y),
    w: Math.abs(p.x - inicio.x),
    h: Math.abs(p.y - inicio.y),
  };
  desenhar();
});
window.addEventListener("pointerup", () => (arrastando = false));

["faixa-critica", "faixa-atencao"].forEach((id) =>
  $(id).addEventListener("input", () => {
    $("valor-critica").textContent = parseFloat($("faixa-critica").value).toFixed(3);
    $("valor-atencao").textContent = parseFloat($("faixa-atencao").value).toFixed(3);
    desenhar();
  })
);

function modoEdicao(ligado) {
  editando = ligado;
  canvas.classList.toggle("oculto", !ligado);
  $("painel-margens").classList.toggle("oculto", !ligado);
  $("btn-salvar").classList.toggle("oculto", !ligado);
  $("btn-cancelar").classList.toggle("oculto", !ligado);
  $("btn-editar").classList.toggle("oculto", ligado);
  if (ligado) redimensionarCanvas();
  else { retangulo = null; ctx.clearRect(0, 0, canvas.width, canvas.height); }
}

$("btn-editar").addEventListener("click", async () => {
  // Solta a marcação antiga antes de tudo. Ela continuaria vigiada enquanto
  // o usuário desenha a nova e alertaria por cima da tela de marcação. A
  // tela fica limpa e só as margens escolhidas são preservadas.
  furtoAdiado = true;          // segura o alerta enquanto o backend responde
  sairDoFurto();
  retangulo = null;
  modoEdicao(true);
  try {
    const z = await (await fetch("/api/zonas")).json();
    if (z.margem_critica) $("faixa-critica").value = z.margem_critica;
    if (z.margem_atencao) $("faixa-atencao").value = z.margem_atencao;
    await fetch("/api/marcacao/iniciar", { method: "POST" });
  } catch { /* segue mesmo assim: o pior caso é o alerta antigo persistir */ }
  desenhar();
  atualizarStatus();
});

$("btn-cancelar").addEventListener("click", () => {
  // a marcação antiga já foi solta ao abrir este modo. Cancelar deixa o
  // sistema sem objeto e aguardando uma nova escolha.
  modoEdicao(false);
  furtoAdiado = false;
  atualizarStatus();
  atualizarFurto();
});

$("btn-salvar").addEventListener("click", async () => {
  if (!retangulo || retangulo.w < 0.01 || retangulo.h < 0.01) {
    avisar("Arraste sobre o vídeo para marcar o objeto antes de salvar.", "erro");
    return;
  }
  let r;
  try {
    r = await pedir("/api/zonas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...retangulo,
        margem_critica: parseFloat($("faixa-critica").value),
        margem_atencao: parseFloat($("faixa-atencao").value),
      }),
    });
  } catch {
    // sem este catch uma falha aqui deixava `furtoAdiado` preso em true
    // e um furto REAL nunca mais abria o alerta nesta aba até um F5.
    avisar("Não consegui proteger o objeto. O sistema está SEM objeto marcado. " +
           "Tente marcar de novo.", "erro");
    modoEdicao(false);
    furtoAdiado = false;
    atualizarStatus();
    atualizarFurto();
    return;
  }
  modoEdicao(false);
  if (r.rotulo) {
    $("osd-objeto").textContent = `Protegendo: ${capitalizar(r.rotulo)}`;
    $("w-protegendo").textContent = capitalizar(r.rotulo);
  }
  // marcar um objeto encerra o alerta de furto anterior.
  furtoAdiado = false;
  sairDoFurto();
  atualizarFurto();
  // o YOLO não conhece esse objeto e a memória também não, então pergunte o nome.
  $("painel-nome").classList.toggle("oculto", !r.precisa_nome);
  if (r.precisa_nome) {
    mostrarSugestoesDeNome();
    $("campo-nome").focus();
  } else if (r.reconhecido_da_memoria) {
    $("osd-objeto").textContent = `Protegendo: ${capitalizar(r.rotulo)} (da memória)`;
    avisar(`Reconheci da memória: ${capitalizar(r.rotulo)}.`, "ok");
  }
  // poucos pixels = retrato interpolado, que casa com qualquer mancha parecida.
  // É a falha mais grave possível aqui (o sistema diz "tudo certo" com o objeto
  // já na mão do ladrão), então tem prioridade sobre o aviso de contraste.
  if (r.identificavel === false) {
    avisar(
      r.aviso || "Objeto pequeno demais para ser reconhecido. Aproxime a câmera.",
      "erro"
    );
  } else if (r.contraste_fundo !== undefined && r.contraste_fundo <= 0.25) {
    avisar(
      "O objeto se confunde com a superfície embaixo, e a confirmação de furto " +
      "será mais lenta. Se puder, use uma superfície de cor diferente.",
      "erro"
    );
  }
});

/* ---------------------------------------------------------------- ações */
$("btn-simular").addEventListener("click", async () => {
  try {
    await pedir("/api/simular", { method: "POST" });
    avisar("Invasão simulada. Observe o vídeo.", "ok");
  } catch { avisar("Não consegui iniciar a simulação.", "erro"); }
});
$("btn-silenciar").addEventListener("click", async () => {
  try {
    await pedir("/api/silenciar?minutos=5", { method: "POST" });
    avisar("Alertas silenciados por 5 minutos.", "ok");
  } catch { avisar("Não consegui silenciar os alertas.", "erro"); }
});
$("btn-testar").addEventListener("click", async () => {
  try {
    const r = await pedir("/api/testar-telegram", { method: "POST" });
    avisar(r.ok ? "Mensagem de teste enviada. Confira o Telegram."
                : "Falhou. Verifique TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID no .env.",
           r.ok ? "ok" : "erro");
  } catch { avisar("Não consegui falar com o Sentinela.", "erro"); }
});

/* Os campos refletem o SERVIDOR e não os defaults do HTML. Sem isso, "Aplicar"
   revertia silenciosamente a configuração real para os valores da tela. */
async function carregarAjustes() {
  const c = await pedir("/api/config");
  $("cfg-atencao").value = c.tempo_atencao_s;
  $("cfg-critico").value = c.tempo_critico_s;
  $("cfg-carencia").value = c.carencia_perda_s;
  $("cfg-removido").value = c.carencia_removido_s;
  $("cfg-coberto").value = c.carencia_coberto_s;
  $("cfg-confianca").value = c.confianca_minima;
  $("valor-confianca").textContent = c.confianca_minima;
}

$("btn-aplicar").addEventListener("click", async () => {
  const campos = {
    tempo_atencao_s: parseFloat($("cfg-atencao").value),
    tempo_critico_s: parseFloat($("cfg-critico").value),
    carencia_perda_s: parseFloat($("cfg-carencia").value),
    carencia_removido_s: parseFloat($("cfg-removido").value),
    carencia_coberto_s: parseFloat($("cfg-coberto").value),
    confianca_minima: parseFloat($("cfg-confianca").value),
  };
  if (Object.values(campos).some((v) => Number.isNaN(v))) {
    avisar("Preencha todos os campos com números antes de aplicar.", "erro");
    return;
  }
  $("btn-aplicar").disabled = true;
  try {
    await pedir("/api/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(campos),
    });
    avisar("Ajustes aplicados.", "ok");
  } catch {
    avisar("Os ajustes não foram salvos. Verifique os valores.", "erro");
    carregarAjustes().catch(() => {});
  } finally {
    $("btn-aplicar").disabled = false;
  }
});

$("cfg-confianca").addEventListener("input", () => {
  $("valor-confianca").textContent = $("cfg-confianca").value;
});

/* ------------------------------------------------------------- câmeras */
async function carregarCameras(redescobrir = false) {
  // A varredura é lenta (abre cada índice), então o servidor guarda o
  // resultado em cache. Isso tem um preço. Uma webcam plugada DEPOIS não
  // aparece sozinha na lista. Daí a opção "Procurar câmeras…", que manda
  // o servidor esquecer o cache e varrer de novo.
  const r = redescobrir
    ? await pedir("/api/cameras/redescobrir", { method: "POST" })
    : await pedir("/api/cameras");
  const sel = $("sel-camera");
  const opcoes = r.disponiveis.map(
    (c) => `<option value="${c.indice}">${escapar(c.nome)}</option>`
  );
  // a fonte atual pode ser uma URL de rede e ela não aparece na varredura.
  if (!r.disponiveis.some((c) => String(c.indice) === r.atual)) {
    opcoes.unshift(`<option value="${escapar(r.atual)}">${escapar(r.atual)}</option>`);
  }
  opcoes.push('<option value="__procurar__">Procurar câmeras…</option>');
  opcoes.push('<option value="__url__">Câmera de rede (RTSP)…</option>');
  sel.innerHTML = opcoes.join("");
  sel.value = r.atual;
  sel.dataset.atual = r.atual;
}

$("sel-camera").addEventListener("change", async (e) => {
  const sel = e.target;
  const anterior = sel.dataset.atual || "";
  let fonte = sel.value;
  if (fonte === "__procurar__") {
    sel.disabled = true;
    avisar("Procurando câmeras… isso leva alguns segundos.", "info");
    try {
      await carregarCameras(true);
      const n = sel.options.length - 2;   // fora as duas opções de ação
      avisar(`${n} câmera(s) encontrada(s).`, "ok");
    } catch {
      avisar("Não consegui procurar as câmeras.", "erro");
      sel.value = anterior;
    } finally {
      sel.disabled = false;
    }
    return;
  }
  if (fonte === "__url__") {
    fonte = prompt("Endereço da câmera de rede:", "rtsp://usuario:senha@192.168.0.10:554/onvif2");
    if (!fonte) { sel.value = anterior; return; }
  }
  sel.disabled = true;
  try {
    const r = await pedir("/api/camera", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fonte }),
    });
    if (r.ok) {
      avisar("Câmera trocada.", "ok");
      const video = $("video");
      if (!video.dataset.desligado) video.src = "/stream?t=" + Date.now();
    } else {
      avisar(r.erro || "Não consegui trocar de câmera.", "erro");
    }
  } catch {
    avisar("Não consegui trocar de câmera.", "erro");
  } finally {
    sel.disabled = false;
    await carregarCameras().catch(() => {});
    sel.dataset.atual = sel.value;
  }
});

/* o stream congela em silêncio quando a conexão cai, e religar sozinho */
$("video").addEventListener("error", () => {
  const video = $("video");
  if (video.dataset.desligado || conexao.caida) return;
  setTimeout(() => {
    if (!video.dataset.desligado) video.src = "/stream?t=" + Date.now();
  }, 2000);
});

/* ------------------------------------------------------------- polling */
pollar(atualizarStatus, 1000);
pollar(atualizarEventos, 1500);
pollar(atualizarFurto, 2000);
pollar(atualizarEstatisticas, 5000);
pollar(atualizarAproximacoes, 5000);
carregarRegras().catch(() => {});
atualizarObjetos().catch(() => {});
carregarAjustes().catch(() => {});
carregarCameras().catch(() => {});
