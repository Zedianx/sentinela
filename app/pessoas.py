"""Memória de pessoas por aparência e sem reconhecimento facial.

## Por que existe

O sistema sabia dizer "alguém chegou perto", mas não "foi a mesma pessoa de
antes". E tinha coisa pior. O número que ele gravava como `pessoa_id` era um
contador em memória do rastreador. Depois de reiniciar "Pessoa 5" era outra
pessoa. O dossiê de um furto chegou a acusar "3 pessoas na área" havendo
uma só.

Aqui a gente separa dois conceitos que estavam colapsados num número só.

- **trilha_id**: efêmero e do ByteTrack. Serve para desenhar a caixa e
  seguir alguém enquanto está em cena. Some quando a pessoa sai.
- **pessoa_uid**: persistente e desta galeria. É o que o banco e o dossiê
  devem referenciar com "essa pessoa já esteve aqui 4 vezes hoje".

## Por que NÃO é reconhecimento facial

Escolha explícita do dono do sistema. Template facial é dado biométrico e
cai no regime mais restrito da LGPD. Guardar isso num notebook doméstico é
um risco que o sistema não precisa correr para cumprir o que promete. E a
gente ainda estaria guardando gente que nem sabe que foi filmada.

O que a gente guarda é um descritor de **roupa**. É um histograma HSV em
três faixas verticais do corpo. Ele identifica "a pessoa de camisa vermelha
e calça escura que passou às 14h" e esquece no dia seguinte quando ela
trocar de roupa. Isso é bem menos poderoso que um rosto e já basta para o
que o dossiê precisa dizer.

## A regra que impede o descritor de mentir

Cor de roupa é um sinal FRACO e duas pessoas de preto correlacionam acima
de 0,9. Por isso ele nunca reassocia sozinho. Ele só desempata e nunca
entre trilhas que estiveram visíveis ao mesmo tempo (`_coexistiram`). Duas
pessoas vistas juntas no mesmo quadro são duas pessoas com certeza.

Módulo com uma única dependência de I/O e é o armazenamento injetado. O
relógio vem sempre por parâmetro como no resto do projeto.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import cv2
import numpy as np

from .geometria import Retangulo
from .rastreador import _correlacao_hist

log = logging.getLogger(__name__)

# Três faixas verticais. São cabeça e ombros, tronco e pernas. O tronco é
# o que menos varia com a pose e o que mais carrega a cor da roupa. Por
# isso ele pesa mais. Uma faixa só misturaria cabelo, camisa e calça num
# borrão médio que casa com qualquer um.
_FAIXAS = ((0.00, 0.30), (0.30, 0.65), (0.65, 1.00))
_PESOS = (0.20, 0.55, 0.25)
_FORMA_FAIXA = (12, 12)      # menor que o do objeto porque roupa é textura grossa.
_TAMANHO_ASSINATURA = len(_FAIXAS) * _FORMA_FAIXA[0] * _FORMA_FAIXA[1]

# Área mínima do recorte para a assinatura valer alguma coisa. Uma pessoa
# de 30 px no fundo do quadro vira três borrões de cor de parede.
_LADO_MINIMO_PX = 40

_ALFA = 0.20                 # a EMA faz a galeria aprender devagar como o anel.

# Tolerância para "encostada na borda" versus "cortada pela borda". Quem
# está colado na parede toca x=0 sem estar cortado. Recusar esse caso
# deixaria de identificar quem fica no canto do quadro.
_FOLGA_BORDA = 0.004


@dataclass(frozen=True)
class PessoaLembrada:
    uid: int
    rotulo: str          # "Pessoa #3"
    semelhanca: float
    visitas: int


@dataclass
class _Ativa:
    """Uma trilha em cena e o que sabemos dela agora."""

    uid: int | None = None
    assinatura: np.ndarray | None = None
    primeira_vez: float = 0.0
    ultima_vez: float = 0.0
    ultima_amostra: float = 0.0
    amostras: int = 0


def assinatura_de(frame: np.ndarray, caixa: Retangulo) -> np.ndarray | None:
    """Histograma HSV concatenado das três faixas verticais do corpo.

    Devolve None quando o recorte é pequeno demais para dizer qualquer
    coisa. O silêncio honesto é melhor que um descritor que casa com todo
    mundo.
    """
    # Quem está ENTRANDO ou SAINDO pelo quadro não serve de amostra. O
    # grampeamento logo abaixo é silencioso. Uma caixa que começa em
    # x=-0,055 vira uma caixa que começa em 0, e as três faixas passam a
    # medir 75% do corpo com os pesos de 100%. O tronco cai na faixa que
    # devia medir as pernas. No log de produção isso apareceu como notas de
    # 0,42 a 0,53, logo abaixo do limiar de 0,55, e cada uma abriu uma
    # identidade nova.
    if (caixa.x < -_FOLGA_BORDA
            or caixa.y < -_FOLGA_BORDA
            or caixa.x + caixa.w > 1.0 + _FOLGA_BORDA
            or caixa.y + caixa.h > 1.0 + _FOLGA_BORDA):
        return None

    h, w = frame.shape[:2]
    x1, y1, x2, y2 = caixa.em_pixels(w, h)
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 - x1 < _LADO_MINIMO_PX // 2 or y2 - y1 < _LADO_MINIMO_PX:
        return None

    recorte = frame[y1:y2, x1:x2]
    hsv = cv2.cvtColor(recorte, cv2.COLOR_BGR2HSV)
    alt = hsv.shape[0]
    partes: list[np.ndarray] = []
    for inicio, fim in _FAIXAS:
        fa, fb = int(alt * inicio), max(int(alt * fim), int(alt * inicio) + 1)
        faixa = hsv[fa:fb]
        if faixa.size == 0:
            return None
        hist = cv2.calcHist(
            [faixa], [0, 1], None, list(_FORMA_FAIXA), [0, 180, 0, 256]
        )
        cv2.GaussianBlur(hist, (3, 3), 0, dst=hist)  # tolera variação de luz.
        cv2.normalize(hist, hist)
        partes.append(hist.flatten())
    return np.concatenate(partes).astype(np.float32)


def semelhanca(a: np.ndarray | None, b: np.ndarray | None) -> float:
    """Correlação faixa a faixa e ponderada pelo peso de cada uma."""
    if a is None or b is None or a.shape != b.shape:
        return 0.0
    n = _FORMA_FAIXA[0] * _FORMA_FAIXA[1]
    total = 0.0
    for i, peso in enumerate(_PESOS):
        fa = a[i * n:(i + 1) * n].reshape(_FORMA_FAIXA)
        fb = b[i * n:(i + 1) * n].reshape(_FORMA_FAIXA)
        total += peso * _correlacao_hist(fa, fb)
    return float(total)


def _serializar(v: np.ndarray | None) -> bytes:
    return b"" if v is None else v.astype(np.float32).tobytes()


def _desserializar(dados: bytes) -> np.ndarray | None:
    if not dados:
        return None
    v = np.frombuffer(dados, dtype=np.float32)
    return v.copy() if v.size == _TAMANHO_ASSINATURA else None


class MemoriaPessoas:
    """Usa a roupa para dar um identificador durável a cada pessoa vista."""

    def __init__(
        self,
        armazenamento,
        # Medido em imagem real desta câmera num teste com duas pessoas.
        #
        #   mesma pessoa em trilhas diferentes .... 0,60 a 0,70
        #   pessoas diferentes .................... 0,05 a 0,44
        #
        # A separação existe e é larga. Só que o limiar de 0,70 caía bem em
        # cima da faixa boa. Um reencontro real foi rejeitado por 0,698.
        # 0,55 fica no meio do vão e longe das duas pontas. O par mais
        # parecido entre pessoas distintas (0,44) segue com folga de 0,11.
        limiar: float = 0.55,
        # Ambiguidade não vira chute. Se o segundo melhor candidato está
        # colado no primeiro, não dá para dizer qual é. Atribuir o furto à
        # pessoa errada é bem pior que abrir uma identidade nova e dizer
        # "1ª vez aqui". Seria um estranho aparecendo como "Pessoa #3 · 5ª
        # visita". É a mesma regra que o rastreador de objetos usa para não
        # re-adquirir.
        margem_ambiguidade: float = 0.08,
        intervalo_amostra_s: float = 0.5,
        validade_galeria_s: float = 12 * 3600.0,
        # Não decidir a identidade na PRIMEIRA amostra. Quem acabou de
        # entrar no quadro aparece cortado, borrado ou de costas. Uma
        # assinatura ruim ou vira uma pessoa falsa na galeria ou casa com a
        # pessoa errada. Duas amostras custam ~0,5 s e a EMA já suavizou.
        # É a mesma assimetria do resto do projeto e entrar é caro.
        amostras_minimas: int = 2,
    ) -> None:
        self.armazenamento = armazenamento
        self.limiar = limiar
        self.margem_ambiguidade = margem_ambiguidade
        self.intervalo_amostra_s = intervalo_amostra_s
        self.amostras_minimas = amostras_minimas
        self.validade_galeria_s = validade_galeria_s
        self._ativas: dict[int, _Ativa] = {}
        self._coexistiram: dict[int, set[int]] = {}
        self._avisou_falha_distintas = False
        self._pares_gravados: set[tuple[int, int]] = set()

    # ------------------------------------------------------------- por tick
    def observar(
        self,
        frame: np.ndarray | None,
        pessoas: list,
        agora: float,
    ) -> dict[int, int]:
        """Processa um tick e devolve `trilha_id → pessoa_uid`.

        `frame` precisa ser o quadro LIMPO. Recortar do quadro anotado
        gravaria os cantos desenhados e o texto "P74" dentro da assinatura.
        Aí o descritor passaria a medir o desenho do próprio sistema.
        """
        vistos = [p.id for p in pessoas]
        for tid in vistos:
            self._coexistiram.setdefault(tid, set()).update(
                t for t in vistos if t != tid
            )

        mapa: dict[int, int] = {}
        for p in pessoas:
            ativa = self._ativas.get(p.id)
            if ativa is None:
                ativa = _Ativa(primeira_vez=agora, ultima_vez=agora)
                self._ativas[p.id] = ativa
            ativa.ultima_vez = agora

            if frame is not None:
                self._amostrar(ativa, frame, p.caixa, agora)
            if (
                ativa.uid is None
                and ativa.assinatura is not None
                and ativa.amostras >= self.amostras_minimas
            ):
                ativa.uid = self._identificar(p.id, ativa.assinatura, agora)
            if ativa.uid is not None:
                mapa[p.id] = ativa.uid
        self._gravar_distintas(mapa, agora)
        self._encerrar_ausentes(vistos, agora)
        return mapa

    def _gravar_distintas(self, mapa: dict[int, int], agora: float) -> None:
        """Persiste que estes uids apareceram juntos e por isso são pessoas
        diferentes.

        Em memória (`_coexistiram`) esse fato morre no restart. A fusão da
        galeria precisa dele DURÁVEL. Fundir duas pessoas reais produziria
        um dossiê que acusa a pessoa errada. Esse é o erro mais caro deste
        sistema.
        """
        uids = sorted(set(mapa.values()))
        if len(uids) < 2:
            return
        for i, a in enumerate(uids):
            for b in uids[i + 1:]:
                # Gravar o mesmo par a cada tick custa 4,9 ms de commit no
                # SQLite. Dá 49 ms por segundo a 10 fps e cresce com o
                # quadrado do número de pessoas. O fato é imutável. Se as
                # duas apareceram juntas uma vez, apareceram juntas. Basta
                # gravar uma vez por sessão.
                if (a, b) in self._pares_gravados:
                    continue
                try:
                    self.armazenamento.registrar_distintas(a, b, agora)
                    self._pares_gravados.add((a, b))
                except Exception:  # banco indisponível não pode matar o tick.
                    if self._avisou_falha_distintas:
                        return
                    self._avisou_falha_distintas = True  # senão o log enche a 10 fps.
                    log.exception(
                        "Não consegui registrar que %d e %d são pessoas distintas. "
                        "A fusão da galeria fica desligada até o banco voltar.", a, b
                    )
                    return

    def _amostrar(
        self, ativa: _Ativa, frame: np.ndarray, caixa: Retangulo, agora: float
    ) -> None:
        # amostrar a cada quadro custaria ~1 ms × 9 fps sem ganho nenhum.
        # A roupa não muda entre um quadro e o seguinte.
        if ativa.amostras and agora - ativa.ultima_amostra < self.intervalo_amostra_s:
            return
        nova = assinatura_de(frame, caixa)
        if nova is None:
            return
        ativa.ultima_amostra = agora
        ativa.amostras += 1
        if ativa.assinatura is None:
            ativa.assinatura = nova
        else:
            # a EMA impede que uma pose ruim isolada reescreva a assinatura.
            ativa.assinatura = (
                (1 - _ALFA) * ativa.assinatura + _ALFA * nova
            ).astype(np.float32)

    def _identificar(
        self, trilha_id: int, assinatura: np.ndarray, agora: float
    ) -> int | None:
        """Casa contra a galeria e cria uma pessoa nova se nada bater."""
        proibidos = self._uids_coexistentes(trilha_id)
        notas: list[tuple[float, int]] = []
        for r in self.armazenamento.listar_pessoas_conhecidas():
            if agora - r["visto_em"] > self.validade_galeria_s:
                continue  # roupa de ontem não identifica ninguém hoje.
            if r["id"] in proibidos:
                continue  # estiveram juntas em cena e são duas pessoas mesmo.
            notas.append(
                (semelhanca(_desserializar(r["assinatura"]), assinatura), r["id"])
            )
        notas.sort(reverse=True)

        motivo = ""
        if not notas:
            motivo = "galeria vazia"
        elif notas[0][0] < self.limiar:
            motivo = f"melhor casamento {notas[0][0]:.2f} < {self.limiar:.2f}"
        elif (
            len(notas) > 1
            and notas[0][0] - notas[1][0] < self.margem_ambiguidade
        ):
            # Empate ACIMA do limiar. A leitura ingênua é "não sei qual das
            # duas é". A reação antiga era abrir uma identidade nova, que
            # virava o confusor da decisão seguinte. No log de produção isso
            # gerou seis identidades em 44 s e cada uma era filha do empate
            # anterior. A galeria se envenenava sozinha.
            #
            # A leitura certa é outra. Se as duas passam do limiar e NUNCA
            # apareceram juntas em cena, elas são duas entradas da MESMA
            # pessoa. Uma falha anterior separou as duas. A gente funde as
            # duas e remove o confusor, em vez de criar um terceiro. Quem
            # já apareceu junto continua intocado. Aí são duas pessoas
            # mesmo e fundi-las acusaria a errada no dossiê.
            melhor, segundo = notas[0][1], notas[1][1]
            if notas[1][0] >= self.limiar:
                vencedor = self._fundir(melhor, segundo, agora)
                if vencedor is not None:
                    self.armazenamento.tocar_pessoa_conhecida(
                        vencedor, _serializar(assinatura), agora
                    )
                    return vencedor
            motivo = (
                f"ambíguo: #{melhor} ({notas[0][0]:.2f}) e "
                f"#{segundo} ({notas[1][0]:.2f}) empatados"
            )
        else:
            uid = notas[0][1]
            self.armazenamento.tocar_pessoa_conhecida(
                uid, _serializar(assinatura), agora
            )
            log.info(
                "Pessoa reconhecida: #%d (%.2f), trilha %d", uid, notas[0][0], trilha_id
            )
            return uid

        uid = self.armazenamento.salvar_pessoa_conhecida(
            _serializar(assinatura), agora
        )
        # O motivo é o que torna o próximo teste diagnosticável. Sem ele uma
        # galeria inflando parece um mistério em vez de um limiar mal posto.
        log.info(
            "Pessoa nova na galeria: #%d (trilha %d), %s", uid, trilha_id, motivo
        )
        return uid

    def _fundir(self, a: int, b: int, agora: float) -> int | None:
        """Junta duas entradas que são a mesma pessoa e devolve o uid vencedor.

        O vencedor é sempre o MENOR uid. É o mais antigo e o que já aparece
        no histórico e nos dossiês. Devolver o de maior nota faria a pessoa
        trocar de número a cada fusão.

        O armazenamento tem a última palavra. Ele recusa o par que já foi
        visto junto em cena, mesmo que a política aqui chame errado.
        """
        vencedor, absorvido = min(a, b), max(a, b)
        try:
            if self.armazenamento.fundir_pessoas(vencedor, absorvido):
                return vencedor
        except Exception:
            log.exception("Falha ao fundir #%d e #%d, seguindo", vencedor, absorvido)
        return None

    def _uids_coexistentes(self, trilha_id: int) -> set[int]:
        return {
            a.uid
            for t, a in self._ativas.items()
            if a.uid is not None and t in self._coexistiram.get(trilha_id, set())
        }

    def _encerrar_ausentes(self, vistos: list[int], agora: float) -> None:
        # A trilha morre no rastreador antes disto. Segurar a entrada por
        # mais tempo aqui só faria a memória inchar sem utilidade.
        for tid in [
            t for t, a in self._ativas.items()
            if t not in vistos and agora - a.ultima_vez > 30.0
        ]:
            del self._ativas[tid]
            self._coexistiram.pop(tid, None)

    # -------------------------------------------------------------- leitura
    def descrever(self, uid: int | None, agora: float) -> str:
        """Como a pessoa aparece para quem lê o painel."""
        if uid is None:
            return "Pessoa não identificada"
        registro = self.armazenamento.buscar_pessoa_conhecida(uid)
        if registro is None:
            return f"Pessoa #{uid}"
        visitas = int(registro.get("visitas") or 1)
        if visitas <= 1:
            return f"Pessoa #{uid} · 1ª vez aqui"
        return f"Pessoa #{uid} · {visitas}ª visita"
