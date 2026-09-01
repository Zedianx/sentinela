"""Rastreador híbrido do objeto protegido.

A marcação deixa de ser um lugar fixo do frame e passa a ser O OBJETO.
- Na marcação o YOLO (80 classes) identifica o que é o objeto e ajusta
  a caixa para a detecção, que é mais justa que o desenho à mão.
- Um tracker visual (CSRT por padrão) segue o objeto quadro a quadro e
  as zonas de proteção viajam com ele.
- Quando o tracker perde o objeto, o YOLO tenta reencontrá-lo na mesma
  classe e perto da última posição, com validação dupla de aparência.
  Havendo dois candidatos plausíveis a gente prefere NÃO re-adquirir.
  Um falso "sumiu" é melhor do que grudar em silêncio no objeto errado.

Módulo sem relação com Telegram/HTTP/banco. O tempo entra por parâmetro
(`agora`) e o tracker é injetável, o que deixa tudo testável com fakes.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

import cv2
import numpy as np

from .geometria import Retangulo
from .rotulos import ROTULO_GENERICO

log = logging.getLogger(__name__)

_TAMANHO_REF = (64, 64)
_CLASSE_PESSOA = 0

# Bins do histograma matiz×saturação. São poucos bins de propósito. Com
# muitos (30×32) o histograma de um recorte pequeno fica esparso e a
# correlação oscila com o ruído da câmera. Ela chegava a cair para 0.36
# na mesma cena com 0,7 s de diferença e derrubava re-aquisição legítima.
_FORMA_HIST = (16, 16)

# Geometria do anel de fundo e tolerâncias do comparador de superfícies.
_MARGEM_ANEL_MIN = 0.02
_MARGEM_ANEL_MAX = 0.10
_FOLGA_ANEL = 0.01        # exclui a sombra de contato do próprio objeto.
_ALFA_ANEL = 0.10         # EMA a 2 Hz → acompanha a luz em ~5 s.
# Brilho é o indício mais sujeito a perturbação legítima, como sombra de
# contato residual e auto-exposição. A tolerância é larga para ele não
# vetar sozinho o veredito de FUNDO. A defesa contra "manga da cor da
# mesa" é a TEXTURA e por isso a nota continua sendo o mínimo dos três.
# Com a mediana, dois indícios enganados bastariam para um falso alarme.
_TOLERANCIA_BRILHO = 100.0
_TEXTURA_PLANA = 1.0      # abaixo disso a superfície é considerada lisa.

# Piso de identificabilidade. O retrato de referência é reamostrado para
# 64×64. Abaixo destes valores ele é INTERPOLADO e não medido. Vira uma
# manchinha que casa com qualquer coisa parecida na cena. Um furto real
# passou como "tudo certo" porque o objeto tinha 26×16 px e a re-aquisição
# encontrou 0,94 de casamento num retalho qualquer de uma bolsa.
_LADO_MINIMO_PX = 32
_AREA_MINIMA_PX = 1200
# ganho exigido sobre a aparência da posição atual para aceitar uma mudança
_GANHO_MINIMO_REAQUISICAO = 0.15
# Vantagem que a nota de fundo precisa ter sobre a do objeto. Acima dela
# o veredito vira FUNDO e o sistema afirma que levaram. É irmão do ganho
# acima e a pergunta é a mesma. A evidência nova compensa trocar de
# resposta? Um limiar absoluto aqui era armadilha e subir o
# `limiar_aparencia_ncc` alargava a faixa contraditória. O valor saiu do
# teste com câmera e não de medição de bancada.
_VANTAGEM_MINIMA_FUNDO = 0.20
# Limiar de manutenção adaptativo e são dois números do mesmo cálculo. O
# primeiro decide se a máscara é boa o bastante para valer. Com máscara
# boa o objeto presente rende 0,9 ou mais. O segundo diz quanto abaixo
# da nota inicial ainda conta como o objeto. O piso fixo de 0,35 abria
# uma zona morta. O fundo pós-remoção rendia perto de 0,5 e passava por
# objeto, e isso custou 60 segundos de atraso num furto real.
_SIM0_MINIMO_ADAPTATIVO = 0.8
_FRACAO_SIM0_MANUTENCAO = 0.6
# Objeto genérico não tem classe para filtrar e o YOLO devolve qualquer
# coisa. Sem esse filtro a aparência é a única defesa e ela sobe. Os
# dois só endurecem, pois entram por `max` sobre o valor do config. Eles
# foram calibrados na câmera e a gente não mediu em bancada.
_NCC_MINIMO_SEM_CLASSE = 0.60
_HIST_MINIMO_SEM_CLASSE = 0.75
# Faixa de área plausível na re-aquisição. O objeto pode chegar mais
# perto ou mais longe da câmera e a caixa muda de tamanho. Fora dela a
# detecção é outra coisa e nem vale olhar a aparência. A faixa foi
# calibrada na câmera e não sai de nenhuma medição.
_RAZAO_AREA_MINIMA = 0.4
_RAZAO_AREA_MAXIMA = 2.5
# Quanto da caixa uma pessoa precisa cobrir para valer como contato. É a
# MESMA pergunta que o `fracao_oclusao` do guardião responde, e os dois
# estão em 0,55 hoje. A diferença é que aquele sai do config.yaml e este
# não sai, então baixar o do guardião muda o prazo do furto e não muda
# quando o rastreador exige confirmação. Quem mexer num tem que olhar o
# outro, porque nenhum teste liga os dois.
_FRACAO_COBERTO_POS_CONTATO = 0.55


class SituacaoRastreio(str, Enum):
    RASTREANDO = "RASTREANDO"    # tracker firme e objeto parado.
    MOVENDO = "MOVENDO"          # tracker firme e objeto em deslocamento.
    PERDIDO = "PERDIDO"          # sem posição confiável neste tick.
    REAQUIRIDO = "REAQUIRIDO"    # o YOLO acabou de reencontrar o objeto.


class DiagnosticoRegiao(str, Enum):
    """O que ocupa AGORA o lugar onde o objeto estava.

    Saber isso é o que separa "levaram" de "está tapado". Sem essa segunda
    pergunta a única defesa contra alarme falso seria esperar muito tempo.
    """

    INDEFINIDA = "INDEFINIDA"    # sem veredito confiável.
    FUNDO = "FUNDO"              # a superfície de baixo apareceu → levaram.
    OBSTRUIDA = "OBSTRUIDA"      # virou outra coisa → algo ou alguém cobre.


@dataclass(frozen=True)
class ResultadoRastreio:
    caixa: Retangulo | None      # posição atual ou a última conhecida.
    situacao: SituacaoRastreio
    similaridade: float          # o recorte atual contra a referência (0–1).
    deslocamento: float          # distância do centro à posição de marcação.
    diagnostico: DiagnosticoRegiao = DiagnosticoRegiao.INDEFINIDA
    nota_fundo: float = 0.0      # quanto a região se parece com a superfície.


@dataclass(frozen=True)
class InfoObjeto:
    rotulo: str                  # "celular", "garrafa"… ou "objeto genérico".
    classe_id: int | None        # None quando genérico.
    confianca: float


@dataclass
class ConfigRastreamento:
    tracker: str = "csrt"                # "csrt" | "kcf" (fallback p/ CPU fraca)
    limiar_movimento: float = 0.02       # passo (fração do frame) p/ MOVENDO
    histerese_movimento_s: float = 0.5   # tempo parado p/ voltar a RASTREANDO
    # Cadências calibradas para o detector de objetos de vocabulário
    # amplo, que custa ~294 ms contra ~120 ms do de pessoas. A 5 s a
    # validação derrubava o FPS de 8 para 4. A 15 s ela ainda corrige
    # deriva de sobra.
    intervalo_reaquisicao_s: float = 1.0 # cadência do YOLO enquanto perdido
    validacao_periodica_s: float = 15.0  # re-ancoragem anti-drift (0 desliga)
    iou_minimo_marcacao: float = 0.30    # p/ casar a marcação com uma detecção
    raio_reaquisicao: float = 0.18       # busca em torno da última posição
    limiar_aparencia_ncc: float = 0.35
    limiar_aparencia_hist: float = 0.60
    limiar_reaquisicao_aparencia: float = 0.55  # busca por template (objeto genérico)
    fator_anel: float = 0.6              # margem do anel como fração do objeto
    intervalo_anel_s: float = 0.5        # cadência da atualização do fundo
    fracao_anel_bloqueado: float = 0.35  # cobertura da vizinhança que trava o anel
    idade_anel_maxima_s: float = 20.0    # anel velho demais força atualização.
    limiar_fundo: float = 0.55           # acima disso a região "é" o fundo.
    contraste_fundo_minimo: float = 0.25 # abaixo disso não afirmamos FUNDO.


def _fabrica_tracker(nome: str) -> Any:
    """Cria o tracker OpenCV lidando com as variações de API entre versões."""
    sufixo = {"csrt": "TrackerCSRT", "kcf": "TrackerKCF"}.get(nome.lower())
    if sufixo is None:
        raise ValueError(f"Tracker desconhecido: {nome!r} (use 'csrt' ou 'kcf')")
    for modulo in (getattr(cv2, "legacy", None), cv2):
        if modulo is None:
            continue
        criar = getattr(modulo, f"{sufixo}_create", None)
        if criar is not None:
            return criar()
        classe = getattr(modulo, sufixo, None)
        if classe is not None and hasattr(classe, "create"):
            return classe.create()
    raise RuntimeError(
        f"Tracker {sufixo} indisponível neste OpenCV: instale opencv-contrib-python "
        "(remova antes opencv-python para evitar conflito de pacotes)."
    )


# ------------------------------------------------------ aparência (funções puras)
def _recorte_cinza(frame: np.ndarray, ret: Retangulo) -> np.ndarray | None:
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = ret.em_pixels(w, h)
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return None
    cinza = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
    return cv2.resize(cinza, _TAMANHO_REF).astype(np.float32)


def _ncc(
    referencia: np.ndarray | None,
    atual: np.ndarray | None,
    mascara: np.ndarray | None = None,
) -> float:
    """Correlação normalizada (0–1) com o mesmo tratamento de superfícies
    uniformes do guardião original. Mesa vazia nunca "parece" o objeto.

    Com `mascara` (booleana 64×64) a conta usa SÓ os pixels do objeto. Sem
    ela uma marcação folgada fazia a referência ser 2/3 fundo. E qualquer
    retalho do mesmo fundo dava 80% de similaridade com o objeto já levado.
    """
    if referencia is None or atual is None:
        return 0.0
    if mascara is not None:
        if int(mascara.sum()) < 32:  # máscara degenerada sem sinal utilizável
            mascara = None
        else:
            referencia = referencia[mascara]
            atual = atual[mascara]
    std_a, std_r = float(atual.std()), float(referencia.std())
    if std_a < 1.0 and std_r < 1.0:
        return 1.0 if abs(float(atual.mean() - referencia.mean())) < 20.0 else 0.0
    if std_a < 1.0 or std_r < 1.0:
        return 0.0
    a = atual - atual.mean()
    b = referencia - referencia.mean()
    denom = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return max(0.0, float((a * b).sum() / denom))


def _apertar_caixa(frame: np.ndarray, ret: Retangulo) -> tuple[Retangulo, np.ndarray | None]:
    """Encolhe o retângulo do usuário para o objeto de fato (GrabCut).

    Devolve a caixa e a máscara 64×64 do objeto. Em qualquer situação
    duvidosa devolve a caixa original e None, pois inventar uma caixa é
    pior do que ficar com a folgada. Roda UMA vez na marcação e os
    ~100-300 ms são aceitáveis ali.
    """
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = ret.em_pixels(w, h)
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 - x1 < 12 or y2 - y1 < 12:
        return ret, None
    try:
        mascara = np.zeros((h, w), dtype=np.uint8)
        fundo = np.zeros((1, 65), np.float64)
        objeto = np.zeros((1, 65), np.float64)
        cv2.grabCut(
            frame, mascara, (x1, y1, x2 - x1, y2 - y1),
            fundo, objeto, 5, cv2.GC_INIT_WITH_RECT,
        )
    except cv2.error:
        return ret, None

    primeiro_plano = np.isin(mascara, (cv2.GC_FGD, cv2.GC_PR_FGD))
    area_ret = (x2 - x1) * (y2 - y1)
    fracao = primeiro_plano[y1:y2, x1:x2].sum() / max(1, area_ret)
    if not (0.05 <= fracao <= 0.90):
        # quase nada ou quase tudo virou "objeto" e o corte não convence.
        return ret, None

    ys, xs = np.nonzero(primeiro_plano)
    ax1, ax2 = max(x1, int(xs.min()) - 2), min(x2, int(xs.max()) + 3)
    ay1, ay2 = max(y1, int(ys.min()) - 2), min(y2, int(ys.max()) + 3)
    if ax2 - ax1 < 8 or ay2 - ay1 < 8:
        return ret, None

    recorte = primeiro_plano[ay1:ay2, ax1:ax2].astype(np.uint8)
    mascara_ref = cv2.resize(
        recorte, _TAMANHO_REF, interpolation=cv2.INTER_NEAREST
    ).astype(bool)
    return Retangulo.de_pixels(ax1, ay1, ax2, ay2, w, h), mascara_ref


def _histograma_hsv(frame: np.ndarray, ret: Retangulo) -> np.ndarray | None:
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = ret.em_pixels(w, h)
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return None
    hsv = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, list(_FORMA_HIST), [0, 180, 0, 256])
    cv2.GaussianBlur(hist, (3, 3), 0, dst=hist)  # tolera deslocamento de matiz
    cv2.normalize(hist, hist)
    return hist


def _correlacao_hist(a: np.ndarray | None, b: np.ndarray | None) -> float:
    if a is None or b is None:
        return 0.0
    return float(cv2.compareHist(a, b, cv2.HISTCMP_CORREL))


# --------------------------------------------- a superfície embaixo do objeto
@dataclass(frozen=True)
class AssinaturaFundo:
    """Como é uma superfície em cor, brilho e textura.

    Cor sozinha não basta. Um objeto translúcido (óculos) mostra a própria
    mesa através das lentes e o histograma H,S é cego a luminosidade. É a
    textura que denuncia a diferença. São as bordas, o aro e os reflexos.
    """

    hist: np.ndarray | None
    brilho: float      # média do cinza, 0–255
    textura: float     # média de |Laplaciano| e superfície lisa dá ≈ 0.


def _margem_anel(ret: Retangulo, fator: float) -> float:
    """Anel proporcional ao objeto. Uma margem fixa em torno de algo
    minúsculo amostraria meia mesa em vez da superfície logo em volta."""
    return min(_MARGEM_ANEL_MAX, max(_MARGEM_ANEL_MIN, fator * max(ret.w, ret.h)))


def _assinatura_fundo(
    frame: np.ndarray, externo: Retangulo, excluido: Retangulo | None = None
) -> AssinaturaFundo | None:
    """Descreve a superfície dentro de `externo`, ignorando `excluido`.

    Brilho e textura saem do recorte em resolução nativa. A magnitude do
    Laplaciano depende da escala e redimensionar um lado tornaria os
    números incomparáveis com o outro.
    """
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = externo.em_pixels(w, h)
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None

    recorte = frame[y1:y2, x1:x2]
    mascara = np.full(recorte.shape[:2], 255, dtype=np.uint8)
    if excluido is not None:
        ex1, ey1, ex2, ey2 = excluido.em_pixels(w, h)
        mascara[
            max(0, ey1 - y1) : max(0, ey2 - y1), max(0, ex1 - x1) : max(0, ex2 - x1)
        ] = 0
    if cv2.countNonZero(mascara) < 200:
        return None

    hsv = cv2.cvtColor(recorte, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], mascara, list(_FORMA_HIST), [0, 180, 0, 256])
    cv2.GaussianBlur(hist, (3, 3), 0, dst=hist)
    cv2.normalize(hist, hist)

    cinza = cv2.cvtColor(recorte, cv2.COLOR_BGR2GRAY)
    brilho = float(cv2.mean(cinza, mask=mascara)[0])
    bordas = cv2.convertScaleAbs(cv2.Laplacian(cinza, cv2.CV_16S, ksize=3))
    textura = float(cv2.mean(bordas, mask=mascara)[0])
    return AssinaturaFundo(hist=hist, brilho=brilho, textura=textura)


def _assinatura_anel(
    frame: np.ndarray, ret: Retangulo, fator: float
) -> AssinaturaFundo | None:
    """A superfície em volta do objeto e o retrato do que há embaixo dele.

    A folga interna mantém a sombra de contato e o halo de borda do próprio
    objeto fora da referência. Sem ela o anel aprenderia a sombra e a
    região limpa pareceria "diferente demais" quando o objeto saísse.
    """
    return _assinatura_fundo(
        frame, ret.expandir(_margem_anel(ret, fator)), ret.expandir(_FOLGA_ANEL)
    )


def _razao_textura(a: float, b: float) -> float:
    if a < _TEXTURA_PLANA and b < _TEXTURA_PLANA:
        return 1.0  # ambos lisos e a textura não separa nem acusa nada.
    return float(min(a, b) / max(a, b, 1e-6))


def _parece_fundo(
    anel: AssinaturaFundo | None, regiao: AssinaturaFundo | None
) -> float:
    """Nota de 0–1 de quanto a região se parece com a superfície em volta.

    É o MENOR dos três indícios e não a média. Para afirmar "a mesa
    apareceu", cor, brilho e textura precisam concordar. Uma manga bege
    sobre uma mesa bege engana os dois primeiros. Ela não engana o terceiro.
    """
    if anel is None or regiao is None:
        return 0.0
    cor = max(0.0, _correlacao_hist(anel.hist, regiao.hist))
    brilho = max(0.0, 1.0 - abs(anel.brilho - regiao.brilho) / _TOLERANCIA_BRILHO)
    return min(cor, brilho, _razao_textura(anel.textura, regiao.textura))


class RastreadorObjeto:
    """Segue o objeto marcado, sabe o que ele é e reencontra quando perde."""

    def __init__(
        self,
        detector,
        config: ConfigRastreamento,
        criar_tracker: Callable[[], Any] | None = None,
    ) -> None:
        self.detector = detector
        self.config = config
        self._criar_tracker = criar_tracker or (lambda: _fabrica_tracker(config.tracker))
        self.info = InfoObjeto(ROTULO_GENERICO, None, 0.0)
        self._tracker: Any | None = None
        self._caixa: Retangulo | None = None
        self._caixa_original: Retangulo | None = None
        self._ref_ncc: np.ndarray | None = None
        self._ref_hist: np.ndarray | None = None
        self._mascara_objeto: np.ndarray | None = None  # pixels que SÃO o objeto
        self._qualidade: dict = {"identificavel": True, "motivo": ""}
        self._limiar_manutencao: float = config.limiar_aparencia_ncc
        self._coberto_antes = False       # alguém estava cobrindo o objeto?
        self._confirmacoes_pendentes = 0  # ticks de prova exigidos pós-contato
        self._perdido = False
        self._ultimo_movimento = -1e12
        self._ultima_tentativa = -1e12
        self._ultima_validacao = -1e12
        self._ref_anel: AssinaturaFundo | None = None       # a superfície em volta
        self._assinatura_objeto: AssinaturaFundo | None = None
        self._contraste_fundo: float = 0.0
        self._ultimo_anel: float | None = None  # None = recém-capturado, sem idade

    # ------------------------------------------------------------- público
    @property
    def ativo(self) -> bool:
        return self._tracker is not None

    @property
    def caixa_atual(self) -> Retangulo | None:
        return self._caixa

    @property
    def assinatura(self) -> tuple[np.ndarray | None, np.ndarray | None]:
        """Retrato do objeto em forma e cor, usado pela memória de objetos."""
        return self._ref_ncc, self._ref_hist

    @property
    def identificavel(self) -> bool:
        """O objeto tem pixels suficientes para ser reconhecido de volta?

        Se não tem, o sistema precisa admitir isso em vez de fingir que
        rastreia. E recusa a re-aquisição por aparência, que só inventaria
        um objeto onde não há.
        """
        return self._qualidade.get("identificavel", True)

    @property
    def qualidade(self) -> dict:
        """Diagnóstico da marcação. Tamanho em pixels e o que atrapalha."""
        return dict(self._qualidade)

    def _avaliar_qualidade(self, frame: np.ndarray, caixa: Retangulo) -> None:
        """Mede o objeto em pixels e decide se dá para reconhecê-lo de volta.

        Roda uma vez na marcação e escreve o `_qualidade`. Dali saem o
        `identificavel` do painel e a recusa da re-aquisição por
        aparência. Objeto pequeno demais rende um retrato interpolado e
        ele casa com qualquer coisa parecida. Um furto real já passou
        daqui como se estivesse tudo certo.
        """
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = caixa.em_pixels(w, h)
        larg, alt = max(0, x2 - x1), max(0, y2 - y1)
        lado_min, area = min(larg, alt), larg * alt
        motivo = ""
        if lado_min < _LADO_MINIMO_PX or area < _AREA_MINIMA_PX:
            motivo = (
                f"objeto muito pequeno na imagem ({larg}×{alt} px): aproxime a "
                f"câmera ou marque algo maior; abaixo disso não consigo "
                f"reconhecê-lo de volta com segurança"
            )
        self._qualidade = {
            "larg_px": larg,
            "alt_px": alt,
            "area_px": area,
            "lado_min_px": lado_min,
            "identificavel": not motivo,
            "motivo": motivo,
        }
        if motivo:
            log.warning("Marcação de baixa qualidade: %s", motivo)

    @property
    def contraste_fundo(self) -> float:
        """Quão distinguível o objeto é da superfície em que está (0–1).

        É a medida de "eu consigo responder se levaram?". Perto de zero o
        objeto se confunde com a mesa e o sistema se recusa a afirmar
        remoção. Ele prefere demorar a errar.
        """
        return self._contraste_fundo

    def renomear(self, rotulo: str) -> None:
        """Troca só o nome exibido. A classe COCO detectada segue valendo."""
        self.info = InfoObjeto(rotulo, self.info.classe_id, self.info.confianca)

    def iniciar(self, frame: np.ndarray, ret: Retangulo) -> InfoObjeto:
        """Marca o objeto. Identifica a classe via YOLO e arma o tracker."""
        caixa = ret
        self.info = InfoObjeto(ROTULO_GENERICO, None, 0.0)
        try:
            deteccoes = self.detector.detectar_objetos(frame)
        except Exception as exc:  # YOLO indisponível não impede a marcação.
            log.warning("Detecção na marcação falhou (%s): objeto genérico", exc)
            deteccoes = []
        candidatas = [d for d in deteccoes if d.classe_id != _CLASSE_PESSOA]
        if candidatas:
            melhor = max(candidatas, key=lambda d: d.caixa.iou(ret))
            if melhor.caixa.iou(ret) >= self.config.iou_minimo_marcacao:
                caixa = melhor.caixa
                self.info = InfoObjeto(melhor.rotulo, melhor.classe_id, melhor.confianca)
                log.info(
                    "Objeto identificado: %s (%.0f%%), caixa ajustada",
                    melhor.rotulo, melhor.confianca * 100,
                )
        self._mascara_objeto = None
        if self.info.classe_id is None:
            log.info("Nenhuma classe casou com a marcação; seguindo como %s", ROTULO_GENERICO)
            # Sem o YOLO para apertar a caixa, o retângulo do usuário
            # costuma ser bem maior que o objeto. Uma referência diluída
            # em fundo foi o que deixou um furto passar em silêncio.
            caixa, self._mascara_objeto = _apertar_caixa(frame, caixa)
            if self._mascara_objeto is not None:
                log.info("Marcação apertada para o objeto: %s", caixa)

        self._caixa = caixa
        self._caixa_original = caixa
        self._perdido = False
        self._coberto_antes = False
        self._confirmacoes_pendentes = 0
        self._ultimo_movimento = -1e12
        self._avaliar_qualidade(frame, caixa)
        self._ref_ncc = _recorte_cinza(frame, caixa)
        self._ref_hist = _histograma_hsv(frame, caixa)
        # Limiar de manutenção ADAPTATIVO. Com máscara boa o "objeto
        # presente" rende ~0,9+. Manter o piso fixo de 0,35 abria uma zona
        # morta em que o fundo pós-remoção (~0,5) passava por objeto. Isso
        # custou 60 segundos de atraso num furto real.
        sim0 = _ncc(self._ref_ncc, _recorte_cinza(frame, caixa), self._mascara_objeto)
        if self._mascara_objeto is not None and sim0 > _SIM0_MINIMO_ADAPTATIVO:
            self._limiar_manutencao = max(
                self.config.limiar_aparencia_ncc, _FRACAO_SIM0_MANUTENCAO * sim0
            )
        else:
            self._limiar_manutencao = self.config.limiar_aparencia_ncc
        log.info(
            "Referência armada (sim0=%.2f, limiar de manutenção=%.2f, máscara=%s)",
            sim0, self._limiar_manutencao,
            "sim" if self._mascara_objeto is not None else "não",
        )
        self._capturar_fundo(frame, caixa)
        self._armar_tracker(frame, caixa)
        return self.info

    def atualizar(
        self,
        frame: np.ndarray,
        agora: float,
        pessoas: list[Retangulo] | None = None,
    ) -> ResultadoRastreio:
        """Um tick de rastreamento. Nunca levanta exceção para o loop de vídeo."""
        if self._tracker is None or self._caixa is None:
            return ResultadoRastreio(None, SituacaoRastreio.PERDIDO, 0.0, 0.0)

        if self._perdido:
            return self._tentar_reaquisicao(frame, agora)

        # Ônus da prova invertido após contato. Alguém cobriu o objeto e
        # saiu? Então a presença precisa ser CONFIRMADA com nota alta nos
        # próximos ticks. Depois que mexeram no objeto, presumir que está
        # lá é imprudência (foi assim que um furto ficou 60s sem alerta).
        coberto = bool(self._caixa) and any(
            self._caixa.fracao_coberta_por(p) >= _FRACAO_COBERTO_POS_CONTATO
            for p in (pessoas or [])
        )
        if self._coberto_antes and not coberto:
            self._confirmacoes_pendentes = 2
        self._coberto_antes = coberto

        ok, bbox = self._tracker.update(frame)
        if ok:
            h, w = frame.shape[:2]
            x, y, bw, bh = bbox
            nova = Retangulo.de_pixels(x, y, x + bw, y + bh, w, h)
            similaridade = _ncc(
                self._ref_ncc, _recorte_cinza(frame, nova), self._mascara_objeto
            )
            exigencia = self._limiar_manutencao
            if self._confirmacoes_pendentes > 0:
                if similaridade >= exigencia:
                    self._confirmacoes_pendentes -= 1
                else:
                    log.info(
                        "Pós-contato sem confirmação (sim %.2f < %.2f), "
                        "reabrindo a busca", similaridade, exigencia,
                    )
                    self._perdido = True
                    self._ultima_tentativa = -1e12
                    return self._resultado_perdido(frame)
            if similaridade >= exigencia:
                passo = nova.distancia_centros(self._caixa)
                self._caixa = nova
                if passo > self.config.limiar_movimento:
                    self._ultimo_movimento = agora
                em_movimento = (
                    agora - self._ultimo_movimento < self.config.histerese_movimento_s
                )
                situacao = (
                    SituacaoRastreio.MOVENDO if em_movimento else SituacaoRastreio.RASTREANDO
                )
                if situacao is SituacaoRastreio.RASTREANDO:
                    # com o objeto firme no lugar o entorno é fundo confiável.
                    self._atualizar_anel(frame, agora, pessoas)
                    self._reancorar_se_preciso(frame, agora)
                return ResultadoRastreio(
                    self._caixa, situacao, similaridade, self._deslocamento()
                )
            log.debug("Aparência despencou (%.2f): tracker perdido", similaridade)

        # update falhou ou o recorte não parece mais o objeto.
        self._perdido = True
        self._ultima_tentativa = agora  # 1ª tentativa só no próximo intervalo
        return self._resultado_perdido(frame)

    def parar(self) -> None:
        self._tracker = None
        self._caixa = None
        self._caixa_original = None
        self._perdido = False
        self._mascara_objeto = None
        self._ref_ncc = None
        self._ref_hist = None
        self._ref_anel = None
        self._assinatura_objeto = None
        self._contraste_fundo = 0.0
        self._qualidade = {"identificavel": True, "motivo": ""}
        self.info = InfoObjeto(ROTULO_GENERICO, None, 0.0)

    # ------------------------------------------------- superfície e veredito
    def _capturar_fundo(self, frame: np.ndarray, caixa: Retangulo) -> None:
        """Retrato completo da superfície em volta e do próprio objeto."""
        self._ref_anel = _assinatura_anel(frame, caixa, self.config.fator_anel)
        self._assinatura_objeto = _assinatura_fundo(frame, caixa)
        self._recalcular_contraste()
        self._ultimo_anel = None  # a âncora de idade vem no primeiro tick
        if self._contraste_fundo < self.config.contraste_fundo_minimo:
            log.info(
                "Objeto pouco distinguível da superfície (contraste %.2f): "
                "a confirmação de furto será mais lenta e conservadora",
                self._contraste_fundo,
            )

    def _recalcular_contraste(self) -> None:
        self._contraste_fundo = 1.0 - _parece_fundo(
            self._ref_anel, self._assinatura_objeto
        )

    def _alguem_perto(self, pessoas: list[Retangulo] | None) -> bool:
        """Alguém está COBRINDO a vizinhança do anel?

        O que vale é cobertura e não toque. A caixa de uma pessoa sentada
        ao lado encosta em quase tudo no quadro e com `sobrepoe` este
        portão ficava preso em True. O anel congelava para sempre e o
        contraste virava um número histórico. O caminho rápido de furto
        nunca engatava, e é a mesma armadilha já corrigida no guardião.
        """
        if not pessoas or self._caixa is None:
            return False
        vizinhanca = self._caixa.expandir(
            _margem_anel(self._caixa, self.config.fator_anel)
        )
        return any(
            vizinhanca.fracao_coberta_por(p) >= self.config.fracao_anel_bloqueado
            for p in pessoas
        )

    def _atualizar_anel(
        self, frame: np.ndarray, agora: float, pessoas: list[Retangulo] | None
    ) -> None:
        """Acompanha a iluminação da superfície, nunca com gente por perto.

        A referência de fundo é o critério de furto. Se ela aprender a
        manga de quem passou, o sistema deixa de reconhecer a própria mesa.
        """
        if self._caixa is None or self._ref_anel is None:
            return
        if self._ultimo_anel is None:
            self._ultimo_anel = agora  # âncora do anel recém-capturado
        if agora - self._ultimo_anel < self.config.intervalo_anel_s:
            return
        # Watchdog. Bloqueio prolongado (alguém trabalhando sobre a mesa)
        # não pode virar congelamento eterno. Com o objeto RASTREADO e
        # visível, atualizar mesmo com gente perto é menos arriscado que
        # decidir um furto futuro contra uma referência de 10 minutos.
        anel_vencido = agora - self._ultimo_anel > self.config.idade_anel_maxima_s
        if self._alguem_perto(pessoas) and not anel_vencido:
            return
        self._ultimo_anel = agora
        novo = _assinatura_anel(frame, self._caixa, self.config.fator_anel)
        if novo is None:
            return
        a = _ALFA_ANEL
        hist = self._ref_anel.hist
        if hist is not None and novo.hist is not None:
            hist = (1 - a) * hist + a * novo.hist
        self._ref_anel = AssinaturaFundo(
            hist=hist,
            brilho=(1 - a) * self._ref_anel.brilho + a * novo.brilho,
            textura=(1 - a) * self._ref_anel.textura + a * novo.textura,
        )
        self._recalcular_contraste()

    def _diagnosticar(
        self, frame: np.ndarray, nota_objeto: float
    ) -> tuple[DiagnosticoRegiao, float]:
        """O que ocupa AGORA o lugar onde o objeto estava?"""
        if self._caixa is None:
            return DiagnosticoRegiao.INDEFINIDA, 0.0
        if self._contraste_fundo < self.config.contraste_fundo_minimo:
            return DiagnosticoRegiao.INDEFINIDA, 0.0  # não dá para afirmar.

        nota_fundo = _parece_fundo(
            self._ref_anel, _assinatura_fundo(frame, self._caixa)
        )
        if nota_fundo >= self.config.limiar_fundo:
            # comparação RELATIVA. Para afirmar remoção, a região deve
            # parecer claramente mais com a mesa do que com o objeto. Um
            # limiar absoluto aqui era uma armadilha. Subir o
            # limiar_aparencia_ncc alargava a faixa "contraditório".
            if nota_fundo > nota_objeto + _VANTAGEM_MINIMA_FUNDO:
                return DiagnosticoRegiao.FUNDO, nota_fundo
            return DiagnosticoRegiao.INDEFINIDA, nota_fundo  # contraditório
        return DiagnosticoRegiao.OBSTRUIDA, nota_fundo

    def _resultado_perdido(self, frame: np.ndarray) -> ResultadoRastreio:
        """Único lugar que monta o veredito de perda, com a evidência junto."""
        similaridade = _ncc(
            self._ref_ncc, _recorte_cinza(frame, self._caixa), self._mascara_objeto
        )
        diagnostico, nota_fundo = self._diagnosticar(frame, similaridade)
        return ResultadoRastreio(
            self._caixa, SituacaoRastreio.PERDIDO, similaridade,
            self._deslocamento(), diagnostico, nota_fundo,
        )

    # ------------------------------------------------------------- interno
    def _armar_tracker(self, frame: np.ndarray, caixa: Retangulo) -> None:
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = caixa.em_pixels(w, h)
        self._tracker = self._criar_tracker()
        self._tracker.init(frame, (x1, y1, max(1, x2 - x1), max(1, y2 - y1)))

    def _deslocamento(self) -> float:
        if self._caixa is None or self._caixa_original is None:
            return 0.0
        return self._caixa.distancia_centros(self._caixa_original)

    def _tentar_reaquisicao(self, frame: np.ndarray, agora: float) -> ResultadoRastreio:
        """Reencontra o objeto perdido pelo YOLO, no ritmo do intervalo.

        Roda enquanto `_perdido` está ligado e o `atualizar` desvia para
        cá. Quatro filtros peneiram as detecções e são classe e raio e
        área e aparência. Sobrando exatamente um candidato o objeto volta
        e o tracker rearma. Com dois plausíveis a gente devolve a perda e
        segue procurando. Grudar calado no objeto errado é pior que um
        falso sumiço. Objeto genérico sem candidato nenhum cai no
        `_reaquisicao_por_aparencia`, que é a única saída dele.
        """
        perdido = self._resultado_perdido(frame)
        if agora - self._ultima_tentativa < self.config.intervalo_reaquisicao_s:
            return perdido
        self._ultima_tentativa = agora

        classe = self.info.classe_id
        try:
            deteccoes = self.detector.detectar_objetos(
                frame, classes=[classe] if classe is not None else None
            )
        except Exception as exc:
            log.warning("Re-aquisição: detecção falhou (%s)", exc)
            return perdido

        # objeto genérico sem filtro de classe → aparência mais exigente
        min_ncc = self.config.limiar_aparencia_ncc
        min_hist = self.config.limiar_aparencia_hist
        if classe is None:
            min_ncc = max(min_ncc, _NCC_MINIMO_SEM_CLASSE)
            min_hist = max(min_hist, _HIST_MINIMO_SEM_CLASSE)

        candidatos = []
        area_original = self._caixa.w * self._caixa.h if self._caixa else 0.0
        for d in deteccoes:
            if d.classe_id == _CLASSE_PESSOA:
                continue
            if self._caixa and d.caixa.distancia_centros(self._caixa) > self.config.raio_reaquisicao:
                continue
            if area_original > 0:
                razao = (d.caixa.w * d.caixa.h) / area_original
                if not (_RAZAO_AREA_MINIMA <= razao <= _RAZAO_AREA_MAXIMA):
                    continue
            ncc = _ncc(self._ref_ncc, _recorte_cinza(frame, d.caixa))
            hist = _correlacao_hist(self._ref_hist, _histograma_hsv(frame, d.caixa))
            if ncc >= min_ncc and hist >= min_hist:
                candidatos.append((d, ncc))

        if len(candidatos) != 1:
            if len(candidatos) > 1:
                log.info(
                    "Re-aquisição ambígua (%d candidatos), mantendo busca", len(candidatos)
                )
                return perdido
            if classe is None:
                # Óculos, chaves e carteira ficam fora das 80 classes do
                # COCO. O YOLO não devolve candidato PARA O OBJETO e
                # devolve teclado e copo e monitor. Exigir "nenhuma
                # detecção no quadro" mantinha a busca por aparência
                # desligada em qualquer mesa de verdade. E ela é a única
                # forma de recuperar um objeto genérico.
                return self._reaquisicao_por_aparencia(frame, agora) or perdido
            return perdido

        escolhido, ncc = candidatos[0]
        self._caixa = escolhido.caixa
        self._perdido = False
        self._ultimo_movimento = agora  # reapareceu e é um recém-movido.
        # o objeto pode ter ido parar sobre outra superfície. Retrato novo.
        self._capturar_fundo(frame, escolhido.caixa)
        self._armar_tracker(frame, escolhido.caixa)
        log.info("Objeto reencontrado em %s (aparência %.2f)", escolhido.caixa, ncc)
        return ResultadoRastreio(
            self._caixa, SituacaoRastreio.REAQUIRIDO, ncc, self._deslocamento()
        )

    def _casar_template(
        self, frame: np.ndarray
    ) -> tuple[float, Retangulo] | None:
        """Procura o retrato do objeto na vizinhança da caixa atual.

        Com máscara o casamento mede o OBJETO, com TM_SQDIFF_NORMED
        mascarado e convertido para 0–1. Sem ela vale o comportamento
        antigo, que é o TM_CCOEFF_NORMED. Um template 2/3 fundo casava com
        o próprio fundo. Era por aqui que um sofá "aprovava" o lugar de
        onde os óculos tinham sumido.
        """
        if self._ref_ncc is None or self._caixa is None:
            return None
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = self._caixa.em_pixels(w, h)
        larg, alt = x2 - x1, y2 - y1
        if larg < 8 or alt < 8:
            return None
        janela = self._caixa.expandir(self.config.raio_reaquisicao)
        jx1, jy1, jx2, jy2 = janela.em_pixels(w, h)
        jx1, jy1 = max(0, jx1), max(0, jy1)
        jx2, jy2 = min(w, jx2), min(h, jy2)
        recorte = frame[jy1:jy2, jx1:jx2]
        if recorte.shape[0] <= alt or recorte.shape[1] <= larg:
            return None

        cinza = cv2.cvtColor(recorte, cv2.COLOR_BGR2GRAY).astype(np.float32)
        modelo = cv2.resize(self._ref_ncc, (larg, alt)).astype(np.float32)
        try:
            if self._mascara_objeto is not None:
                mascara = cv2.resize(
                    self._mascara_objeto.astype(np.uint8), (larg, alt),
                    interpolation=cv2.INTER_NEAREST,
                ).astype(np.float32)
                mapa = cv2.matchTemplate(
                    cinza, modelo, cv2.TM_SQDIFF_NORMED, mask=mascara
                )
                mapa = np.nan_to_num(mapa, nan=1.0, posinf=1.0)
                menor, _, canto, _ = cv2.minMaxLoc(mapa)
                nota = 1.0 - float(menor)
            else:
                mapa = cv2.matchTemplate(cinza, modelo, cv2.TM_CCOEFF_NORMED)
                _, nota, _, canto = cv2.minMaxLoc(mapa)
                nota = float(nota)
        except cv2.error:
            return None
        pico = Retangulo.de_pixels(
            jx1 + canto[0], jy1 + canto[1],
            jx1 + canto[0] + larg, jy1 + canto[1] + alt, w, h,
        )
        return nota, pico

    def _reaquisicao_por_aparencia(
        self, frame: np.ndarray, agora: float
    ) -> ResultadoRastreio | None:
        """Procura o retrato do objeto numa janela ao redor de onde ele estava.

        É a única saída para objetos que nenhum detector conhece. A busca
        é estreita de propósito e só olha a vizinhança. E exige casamento
        forte para não grudar num pedaço qualquer do cenário.
        """
        if not self.identificavel:
            # Sem pixels suficientes o "retrato" é uma manchinha que casa
            # com qualquer coisa parecida. Ficar PROCURANDO e deixar o
            # furto ser confirmado é honesto. Inventar uma posição é o
            # pior erro que este sistema pode cometer.
            log.debug("Re-aquisição recusada: objeto pequeno demais para reconhecer")
            return None

        casamento = self._casar_template(frame)
        if casamento is None:
            return None
        nota, achado = casamento
        if nota < self.config.limiar_reaquisicao_aparencia:
            return None

        # Ganho claro sobre o que já está aqui. O log flagrou a
        # contradição. O mesmo tick mediu sim=0.00 na posição do tracker e
        # aceitou 0.94 em outro lugar. Só muda de lugar se valer a pena.
        aqui = _ncc(
            self._ref_ncc, _recorte_cinza(frame, self._caixa), self._mascara_objeto
        )
        if achado.iou(self._caixa) < 0.5 and nota < aqui + _GANHO_MINIMO_REAQUISICAO:
            log.debug(
                "Re-aquisição recusada: %.2f em outro lugar não supera %.2f aqui",
                nota, aqui,
            )
            return None

        # confirma pela cor também. Forma parecida com cor diferente não vale
        cor = _correlacao_hist(self._ref_hist, _histograma_hsv(frame, achado))
        if self._ref_hist is not None and cor < self.config.limiar_aparencia_hist:
            log.debug("Aparência encontrada (%.2f) mas cor não bate (%.2f)", nota, cor)
            return None

        self._caixa = achado
        self._perdido = False
        self._ultimo_movimento = agora
        self._capturar_fundo(frame, achado)
        self._armar_tracker(frame, achado)
        log.info("Objeto reencontrado pela aparência em %s (%.2f)", achado, nota)
        return ResultadoRastreio(
            achado, SituacaoRastreio.REAQUIRIDO, float(nota), self._deslocamento()
        )

    def _reancorar_se_preciso(self, frame: np.ndarray, agora: float) -> None:
        """Anti-drift. Realinha o tracker na melhor evidência disponível."""
        periodo = self.config.validacao_periodica_s
        if periodo <= 0 or self._caixa is None:
            return
        if agora - self._ultima_validacao < periodo:
            return
        self._ultima_validacao = agora
        if self.info.classe_id is None:
            self._validar_generico(frame)
            return
        try:
            deteccoes = self.detector.detectar_objetos(frame, classes=[self.info.classe_id])
        except Exception as exc:
            log.debug("Re-ancoragem: detecção falhou (%s)", exc)
            return
        if not deteccoes:
            return
        melhor = max(deteccoes, key=lambda d: d.caixa.iou(self._caixa))
        if melhor.caixa.iou(self._caixa) < 0.5:
            return
        self._caixa = melhor.caixa
        self._armar_tracker(frame, melhor.caixa)
        # recalibração lenta da aparência (acompanha iluminação)
        atual = _recorte_cinza(frame, melhor.caixa)
        if atual is not None and self._ref_ncc is not None:
            self._ref_ncc = 0.98 * self._ref_ncc + 0.02 * atual
        hist = _histograma_hsv(frame, melhor.caixa)
        if hist is not None:
            self._ref_hist = hist if self._ref_hist is None else (
                0.98 * self._ref_hist + 0.02 * hist
            )

    def _validar_generico(self, frame: np.ndarray) -> None:
        """Anti-drift do objeto genérico. O retrato de referência ainda
        está onde o tracker diz que o objeto está?

        Sem classe YOLO não havia validação nenhuma. O CSRT escorregava
        para um pedaço parecido do cenário e assentava lá com nota alta. O
        template match procura o retrato na vizinhança. Se o melhor
        casamento está LONGE da caixa do tracker, o tracker errou o alvo.
        """
        casamento = self._casar_template(frame)
        if casamento is None:
            return
        nota, pico = casamento
        deriva = pico.distancia_centros(self._caixa)
        if nota < self.config.limiar_reaquisicao_aparencia or deriva > 0.06:
            log.info(
                "Validação genérica reprovou o tracker (nota %.2f, deriva %.3f), "
                "reabrindo a busca", nota, deriva,
            )
            self._perdido = True
            self._ultima_tentativa = -1e12  # re-aquisição já no próximo tick
