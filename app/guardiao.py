"""Guardião, a máquina de estados que decide o nível de risco.

Ele faz três coisas e só elas.

- Manter as zonas (objeto, crítica, atenção) derivadas do retângulo do objeto
- Avaliar cada tick, pessoas detectadas + similaridade do objeto → estado
- Emitir eventos nas transições (ATENÇÃO, CRÍTICO, VIOLADO, RESTAURADO)

Este módulo NÃO conhece Telegram, banco de dados nem HTTP. Recebe o tempo
por parâmetro (`agora`) para ser 100% testável com relógio falso.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum

import cv2
import numpy as np

from .geometria import Retangulo
from .rastreador import DiagnosticoRegiao, ResultadoRastreio, SituacaoRastreio

log = logging.getLogger(__name__)

_TAMANHO_REF = (64, 64)  # tamanho padrão do retrato de referência do objeto.


class Estado(str, Enum):
    MONITORANDO = "MONITORANDO"
    ATENCAO = "ATENCAO"
    MOVENDO = "MOVENDO"        # objeto rastreado em deslocamento.
    PROCURANDO = "PROCURANDO"  # tracker perdeu e corre a carência antes de VIOLADO.
    CRITICO = "CRITICO"
    VIOLADO = "VIOLADO"


# quando estado "do objeto" e "das pessoas" divergem, vale o mais grave.
# Ordena a gravidade dos estados. Duas armadilhas moram aqui.
#
# `Estado` herda de `str`, então um `max()` sem o `key=` compararia por
# ordem alfabética e devolveria uma resposta plausível e errada.
#
# E este dicionário não tem valor padrão. Estado novo que não entrar aqui
# faz o `_PRIORIDADE.get` devolver None e o `max()` levantar TypeError, que
# o `except` do ciclo de análise engole. O sistema segue "vivo", o painel
# segue verde e a exceção repete a 10 por segundo no log.
_PRIORIDADE = {
    Estado.MONITORANDO: 0,
    Estado.ATENCAO: 1,
    Estado.MOVENDO: 2,
    Estado.PROCURANDO: 3,
    Estado.CRITICO: 4,
    Estado.VIOLADO: 5,
}


@dataclass(frozen=True)
class Evento:
    """Um fato relevante emitido pelo guardião em uma transição de estado."""

    tipo: str        # atencao | critico | violado | restaurado | normalizado
    mensagem: str
    timestamp: float


@dataclass
class ConfigGuardiao:
    margem_critica: float = 0.06      # fração da largura do frame.
    margem_atencao: float = 0.16
    tempo_atencao_s: float = 1.5      # dwell mínimo p/ ATENÇÃO.
    tempo_critico_s: float = 5.0      # dwell na atenção que escala p/ CRÍTICO.
    # Prazo desde a perda confirmada quando não há evidência de nenhum lado.
    # Não é mais a "carência acumulada fora de oclusão" e o significado mudou.
    carencia_perda_s: float = 3.0
    carencia_removido_s: float = 1.5    # a superfície de baixo apareceu e levaram.
    carencia_coberto_s: float = 6.0     # algo cobrindo de fato e é o pior caso.
    carencia_pos_oclusao_s: float = 1.5 # a oclusão acabou e o objeto não voltou.
    ticks_perda_minimos: int = 3        # anti-blip para perda isolada não contar.
    ticks_diagnostico_minimos: int = 3  # prova exigida só p/ encurtar o prazo.
    tempo_desescalada_s: float = 2.0  # estabilidade exigida para baixar o alerta.
    fracao_oclusao: float = 0.55      # quanto do objeto a pessoa precisa cobrir.
    frames_ausencia: int = 25         # legado com os frames de "não parece estar lá".
    limiar_similaridade: float = 0.55 # abaixo disso o recorte não parece o objeto.
    recalibracao_s: float = 60.0      # tempo em MONITORANDO p/ recalibrar a referência.


@dataclass
class Guardiao:
    config: ConfigGuardiao = field(default_factory=ConfigGuardiao)
    objeto: Retangulo | None = None          # posição ORIGINAL de marcação.
    estado: Estado = Estado.MONITORANDO
    rotulo: str = "objeto"                   # nome pt-BR vindo do rastreador.

    _referencia: np.ndarray | None = field(default=None, repr=False)
    _entrada_atencao: float | None = None      # quando a 1ª pessoa entrou na zona.
    _frames_ausente: int = 0
    _ultimo_estado_seguro: float = 0.0
    _similaridade_atual: float = 1.0
    _caixa_atual: Retangulo | None = None      # posição ATUAL e viaja com o objeto.
    _inicio_perda: float | None = None         # quando a sequência de perda começou.
    _ticks_perdido: int = 0                    # perdas consecutivas (anti-blip).
    _ticks_fundo: int = 0                      # leituras "virou fundo" consecutivas.
    _oclusao_anterior: bool = False
    _fim_oclusao: float | None = None          # quando pararam de cobrir o objeto.
    situacao_rastreio: str = ""
    diagnostico: str = ""                      # último veredito sobre a região.
    nota_fundo: float = 0.0                    # telemetria p/ calibrar limiares.
    _queda_candidata: Estado | None = None     # estado menos grave aguardando.
    _queda_desde: float = 0.0

    # Furto confirmado trava o sistema até o usuário intervir. Sem isso, o
    # rastreador reencontraria "algo parecido" no mesmo lugar e o alerta de
    # furto sumiria sozinho, exatamente o que um antifurto não pode fazer.
    violacao_confirmada: bool = False

    # ------------------------------------------------------------------ zonas
    @property
    def caixa_atual(self) -> Retangulo | None:
        return self._caixa_atual or self.objeto

    @property
    def zona_critica(self) -> Retangulo | None:
        base = self.caixa_atual
        return base.expandir(self.config.margem_critica) if base else None

    @property
    def zona_atencao(self) -> Retangulo | None:
        base = self.caixa_atual
        return base.expandir(self.config.margem_atencao) if base else None

    # ------------------------------------------------------- configuração
    def definir_objeto(self, ret: Retangulo, frame: np.ndarray | None) -> None:
        """Define o objeto protegido e captura seu retrato de referência."""
        self.objeto = ret
        self._caixa_atual = ret
        self._frames_ausente = 0
        self._reiniciar_perda()
        self._oclusao_anterior = False
        self._entrada_atencao = None
        self._queda_candidata = None
        self.violacao_confirmada = False
        self.diagnostico = ""
        self.estado = Estado.MONITORANDO
        if frame is not None:
            self._referencia = self._recorte(frame, ret)
            log.info("Objeto definido em %s, referência capturada", ret)

    def esquecer_objeto(self) -> None:
        """Deixa de vigiar. Volta ao estado 'nenhum objeto protegido'."""
        self.objeto = None
        self._caixa_atual = None
        self._referencia = None
        self._frames_ausente = 0
        self._reiniciar_perda()
        self._oclusao_anterior = False
        self._entrada_atencao = None
        self._queda_candidata = None
        self.violacao_confirmada = False
        self.situacao_rastreio = ""
        self.diagnostico = ""
        self.rotulo = "objeto"
        self.estado = Estado.MONITORANDO

    # ---------------------------------------------------------- avaliação
    def avaliar(
        self,
        frame: np.ndarray | None,
        pessoas: list[Retangulo],
        agora: float,
        rastreio: ResultadoRastreio | None = None,
    ) -> list[Evento]:
        """Avalia um tick e retorna os eventos gerados (vazio na maioria).

        Com `rastreio`, as zonas seguem a posição atual do objeto e a
        presença vem do rastreador. Sem ele, vale o caminho legado do
        retângulo fixo.
        """
        if self.objeto is None:
            return []
        if self.violacao_confirmada:
            return []  # furto em aberto e só sai daqui marcando um objeto de novo
        if rastreio is not None:
            return self._avaliar_rastreado(pessoas, agora, rastreio)
        return self._avaliar_legado(frame, pessoas, agora)

    def _avaliar_rastreado(
        self, pessoas: list[Retangulo], agora: float, rastreio: ResultadoRastreio
    ) -> list[Evento]:
        """Junta o estado do objeto com o das pessoas e vale o mais grave.

        Roda a cada tick da análise enquanto o rastreador está armado. É
        aqui que o furto é decidido. O objeto vira VIOLADO quando a perda
        passa do prazo. As pessoas sobem para CRÍTICO por alcance ou por
        permanência na zona.

        Os dois estados andam separados e quem escolhe é o `_PRIORIDADE`.
        Nenhum deles esconde o outro. A perda ainda precisa de
        `ticks_perda_minimos` seguidos e assim um frame ruim sozinho nunca
        vira furto.
        """
        if rastreio.caixa is not None:
            self._caixa_atual = rastreio.caixa
        self._similaridade_atual = rastreio.similaridade
        self.situacao_rastreio = rastreio.situacao.value

        base = self.caixa_atual
        na_atencao = any(p.sobrepoe(self.zona_atencao) for p in pessoas)
        na_critica = any(p.sobrepoe(self.zona_critica) for p in pessoas)
        # Cobrir o objeto é diferente de encostar nele. A caixa de uma pessoa
        # ocupa meio quadro e toca quase tudo. Exigir cobertura real evita que
        # a simples presença de alguém congele a detecção para sempre. É
        # justamente com alguém em cena que um furto acontece.
        oclusao = any(
            base.fracao_coberta_por(p) >= self.config.fracao_oclusao for p in pessoas
        )

        perdido = rastreio.situacao is SituacaoRastreio.PERDIDO
        self.diagnostico = rastreio.diagnostico.value if perdido else ""
        self.nota_fundo = rastreio.nota_fundo if perdido else 0.0
        if perdido:
            self._ticks_perdido += 1
            if self._inicio_perda is None:
                self._inicio_perda = agora
            self._ticks_fundo = (
                self._ticks_fundo + 1
                if rastreio.diagnostico is DiagnosticoRegiao.FUNDO
                else 0
            )
            # a pessoa saiu de cima e o objeto não voltou. Não há mais dúvida
            # a resolver esperando. Registra uma vez só e nunca relaxa.
            if self._oclusao_anterior and not oclusao and self._fim_oclusao is None:
                self._fim_oclusao = agora
        else:
            self._reiniciar_perda()
        self._oclusao_anterior = oclusao

        objeto_ausente = (
            perdido
            and self._ticks_perdido >= self.config.ticks_perda_minimos
            and (agora - self._inicio_perda)
            >= self._prazo_perda(oclusao, rastreio.diagnostico)
        )
        movendo = rastreio.situacao is SituacaoRastreio.MOVENDO

        # estado do OBJETO
        if objeto_ausente:
            estado_objeto = Estado.VIOLADO
        elif perdido:
            estado_objeto = Estado.PROCURANDO
        elif movendo:
            estado_objeto = Estado.MOVENDO
        else:
            estado_objeto = Estado.MONITORANDO

        # estado das PESSOAS (dwell como no caminho legado)
        anterior = self.estado
        if na_atencao or na_critica:
            if self._entrada_atencao is None:
                self._entrada_atencao = agora
        else:
            self._entrada_atencao = None

        estado_pessoas = Estado.MONITORANDO
        if na_critica or (movendo and na_atencao):
            estado_pessoas = Estado.CRITICO  # alcance do objeto ou objeto sendo levado.
        elif na_atencao:
            permanencia = agora - self._entrada_atencao
            if permanencia >= self.config.tempo_critico_s:
                estado_pessoas = Estado.CRITICO
            elif permanencia >= self.config.tempo_atencao_s:
                estado_pessoas = Estado.ATENCAO
            elif anterior in (Estado.ATENCAO, Estado.CRITICO):
                estado_pessoas = anterior

        novo = max(estado_objeto, estado_pessoas, key=_PRIORIDADE.get)

        return self._transicionar(anterior, novo, agora)

    def _avaliar_legado(
        self, frame: np.ndarray | None, pessoas: list[Retangulo], agora: float
    ) -> list[Evento]:
        """Máquina de estados paralela para quando não vem rastreio nenhum.

        Isso não é código morto. O `avaliar` desvia para cá sempre que o
        `rastreio` chega None. Quem manda None é o `_tick` com o rastreador
        parado.

        Hoje nenhum caminho do `api.py` produz essa combinação. A marcação
        arma o tracker antes de definir o objeto no guardião. Quem entra
        aqui são os sete testes do `tests/test_guardiao.py`. Cortar as 61
        linhas tira o único caminho que chega a VIOLADO sem tracker.

        A presença sai da correlação contra o retrato guardado. Frame em
        oclusão nunca é contado e um braço na frente não vira furto.
        """
        eventos: list[Evento] = []
        na_atencao = any(p.sobrepoe(self.zona_atencao) for p in pessoas)
        na_critica = any(p.sobrepoe(self.zona_critica) for p in pessoas)
        # cobertura real como no caminho novo. Encostar não é tapar. Com
        # `sobrepoe` qualquer pessoa em cena congelava a contagem de ausência.
        oclusao = any(
            self.objeto.fracao_coberta_por(p) >= self.config.fracao_oclusao
            for p in pessoas
        )

        # --- presença do objeto (nunca conta frames em oclusão) ---
        if frame is not None and self._referencia is not None:
            if oclusao:
                pass  # pessoa na frente e não dá pra afirmar nada, a gente aguarda.
            else:
                self._similaridade_atual = self._similaridade(frame)
                if self._similaridade_atual < self.config.limiar_similaridade:
                    self._frames_ausente += 1
                else:
                    if self._frames_ausente > 0:
                        log.debug("Objeto reapareceu (similaridade %.2f)", self._similaridade_atual)
                    self._frames_ausente = 0

        objeto_ausente = self._frames_ausente >= self.config.frames_ausencia

        # --- transições ---
        anterior = self.estado

        if objeto_ausente:
            novo = Estado.VIOLADO
        elif self.estado is Estado.VIOLADO:
            # objeto voltou (contador zerou) → restaura.
            novo = Estado.MONITORANDO
        elif na_atencao or na_critica:
            if self._entrada_atencao is None:
                self._entrada_atencao = agora
            permanencia = agora - self._entrada_atencao
            if na_critica or permanencia >= self.config.tempo_critico_s:
                novo = Estado.CRITICO
            elif permanencia >= self.config.tempo_atencao_s:
                novo = Estado.ATENCAO
            else:
                novo = self.estado if self.estado is not Estado.VIOLADO else Estado.MONITORANDO
        else:
            self._entrada_atencao = None
            novo = Estado.MONITORANDO

        eventos += self._transicionar(anterior, novo, agora)

        # --- recalibração lenta da referência (só em segurança prolongada) ---
        if self.estado is Estado.MONITORANDO and not pessoas:
            if agora - self._ultimo_estado_seguro > self.config.recalibracao_s:
                self._recalibrar(frame)
                self._ultimo_estado_seguro = agora
        else:
            self._ultimo_estado_seguro = agora

        return eventos

    # ------------------------------------------------------------ interno
    def _reiniciar_perda(self) -> None:
        self._inicio_perda = None
        self._ticks_perdido = 0
        self._ticks_fundo = 0
        self._fim_oclusao = None

    def _prazo_perda(self, oclusao: bool, diagnostico: DiagnosticoRegiao) -> float:
        """Quantos segundos de ausência bastam para declarar furto agora.

        É um prazo só e a melhor evidência disponível escolhe qual. Antes
        eram dois relógios que se somavam no pior caso e chegavam a 26 s.
        Um corria e o outro segurava.

        O teste de FUNDO vem primeiro DE PROPÓSITO. A caixa que o detector
        desenha para alguém sentado engloba o objeto e deixa `oclusao` presa
        em True. Quando os pixels mostram a superfície de baixo, o pixel
        ganha da caixa. Senão o furto cometido na frente da câmera nunca
        seria detectado.
        """
        cfg = self.config
        if (
            diagnostico is DiagnosticoRegiao.FUNDO
            and self._ticks_fundo >= cfg.ticks_diagnostico_minimos
        ):
            return cfg.carencia_removido_s
        prazo = cfg.carencia_coberto_s if oclusao else cfg.carencia_perda_s
        if self._fim_oclusao is not None and self._inicio_perda is not None:
            desde_a_perda = self._fim_oclusao - self._inicio_perda
            prazo = min(prazo, desde_a_perda + cfg.carencia_pos_oclusao_s)
        return prazo

    def _transicionar(self, anterior: Estado, novo: Estado, agora: float) -> list[Evento]:
        """Aplica a mudança de estado.

        É o ponto ÚNICO de entrada em VIOLADO. Os dois caminhos de avaliação
        passam por aqui, então nenhum deles pode esquecer de armar a trava
        do furto.
        """
        novo = self._com_histerese(novo, agora)
        if novo is anterior:
            return []
        evento = self._evento_transicao(anterior, novo, agora)
        self.estado = novo
        log.info("Estado: %s → %s", anterior.value, novo.value)
        if novo is Estado.VIOLADO:
            self.violacao_confirmada = True
        return [evento]

    def _com_histerese(self, novo: Estado, agora: float) -> Estado:
        """Sobe na hora e desce só depois de estabilizar.

        Detecção de pessoa e tracker piscam entre frames. Sem isso o estado
        oscila a cada tick e enche o registro (e o Telegram) de eventos
        repetidos. Escalar nunca espera, porque segurança não admite atraso.
        """
        if _PRIORIDADE[novo] >= _PRIORIDADE[self.estado]:
            self._queda_candidata = None
            return novo
        if self._queda_candidata is not novo:
            self._queda_candidata = novo
            self._queda_desde = agora
            return self.estado
        if agora - self._queda_desde >= self.config.tempo_desescalada_s:
            self._queda_candidata = None
            return novo
        return self.estado

    def _evento_transicao(self, de: Estado, para: Estado, agora: float) -> Evento:
        permanencia = (agora - self._entrada_atencao) if self._entrada_atencao else 0.0
        nome = self.rotulo or "objeto"
        # "há 0s" é ruído e só vale contar o tempo quando ele diz algo.
        ronda = f" há {permanencia:.0f}s" if permanencia >= 1.0 else ""
        # ESTE MAPA É A FONTE DA VERDADE DOS TIPOS DE EVENTO, e o mesmo
        # vocabulário vive em outros seis lugares. Quem acrescentar um tipo
        # aqui tem que mexer nos seis, e esquecer um deles não dá erro
        # nenhum.
        #
        #   app/config.py            `_regras_padrao`, senão o evento nasce
        #                            sem regra de telegram nem de som
        #   app/api.py               `com_foto`, senão o alerta vai sem foto
        #   app/notificador.py       `_EMOJI`, senão a mensagem vai sem ícone
        #   web/app.js               `NOME_EVENTO`, senão o painel mostra a
        #                            chave crua no lugar do nome
        #   web/app.js               `gravidade`, e este é o pior. O
        #                            `indexOf` devolve -1 para tipo
        #                            desconhecido e o som NUNCA toca
        #   web/app.js               `ORDEM_REGRAS`, e o usuário nunca vê o
        #                            botão para ligar ou desligar o alerta
        mapa = {
            Estado.ATENCAO: ("atencao", f"Pessoa se aproximou do {nome} protegido"),
            Estado.CRITICO: (
                "critico",
                f"Risco de furto: pessoa em alcance do {nome}{ronda}",
            ),
            Estado.MOVENDO: ("movimento", f"O {nome} está se movendo"),
            Estado.PROCURANDO: (
                "procurando", f"Perdi o {nome} de vista, tentando reencontrar"
            ),
            Estado.VIOLADO: ("violado", f"O {nome} foi removido da área protegida"),
        }
        if para in mapa:
            tipo, msg = mapa[para]
        elif de is Estado.VIOLADO:
            tipo, msg = "restaurado", f"{nome.capitalize()} de volta à área protegida"
        else:
            tipo, msg = "normalizado", "Área segura: monitoramento normal"
        return Evento(tipo=tipo, mensagem=msg, timestamp=agora)

    def _recorte(self, frame: np.ndarray, ret: Retangulo) -> np.ndarray:
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = ret.em_pixels(w, h)
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 - x1 < 2 or y2 - y1 < 2:
            # caixa degenerada de 1 px ou fora do quadro. Um cv2.error aqui
            # mataria a thread de análise inteira.
            return np.zeros(_TAMANHO_REF, dtype=np.float32)
        cinza = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
        return cv2.resize(cinza, _TAMANHO_REF).astype(np.float32)

    def _similaridade(self, frame: np.ndarray) -> float:
        """Correlação normalizada entre o recorte atual e a referência (−1..1).

        Tem um caso extremo importante. Se o recorte atual é uma superfície
        uniforme, a correlação fica indefinida. Isso acontece com a mesa
        vazia depois que o objeto sai. A resposta certa é "não parece o
        objeto" (0.0) e nunca 1.0.
        """
        atual = self._recorte(frame, self.objeto)
        ref = self._referencia
        std_atual = float(atual.std())
        std_ref = float(ref.std())
        if std_atual < 1.0 and std_ref < 1.0:
            # ambos uniformes e aí compara só o brilho médio.
            return 1.0 if abs(float(atual.mean() - ref.mean())) < 20.0 else 0.0
        if std_atual < 1.0 or std_ref < 1.0:
            return 0.0  # um tem textura e o outro não → não é o mesmo conteúdo.
        a = atual - atual.mean()
        b = ref - ref.mean()
        denom = float(np.sqrt((a * a).sum() * (b * b).sum()))
        return float((a * b).sum() / denom)

    def _recalibrar(self, frame: np.ndarray | None) -> None:
        """Mistura 2% do frame atual na referência p/ acompanhar a iluminação."""
        if frame is None or self._referencia is None:
            return
        if self._similaridade_atual >= self.config.limiar_similaridade:
            atual = self._recorte(frame, self.objeto)
            self._referencia = 0.98 * self._referencia + 0.02 * atual

    # ------------------------------------------------------------- status
    def status(self) -> dict:
        """As 12 chaves que o guardião põe no `/api/status`.

        O `Sistema.status` espalha este dicionário e acrescenta outras 14.
        Ele roda sob o `_lock_estado` e o painel pede uma vez por segundo.

        Quatro delas estão na lista de chaves que o `tests/test_api.py`
        trava. Renomear uma escreve `undefined` no painel sem erro nenhum.
        """
        caixa = self.caixa_atual
        deslocamento = (
            caixa.distancia_centros(self.objeto) if caixa and self.objeto else 0.0
        )
        return {
            "estado": self.estado.value,
            "similaridade": round(self._similaridade_atual, 3),
            "frames_ausente": self._frames_ausente,
            "objeto_definido": self.objeto is not None,
            "rotulo": self.rotulo,
            "situacao_rastreio": self.situacao_rastreio,
            "violacao_confirmada": self.violacao_confirmada,
            "diagnostico": self.diagnostico,
            "nota_fundo": round(self.nota_fundo, 3),
            "ticks_fundo": self._ticks_fundo,
            "caixa_atual": vars(caixa) if caixa else None,
            "deslocamento": round(deslocamento, 3),
        }
