"""Registrador temporal. Transforma ticks em fatos com duração.

Mantém em memória as "aproximações" abertas (pessoa X está na zona desde T)
e devolve os registros fechados quando a pessoa vai embora. Quem persiste
os fatos é o chamador. Módulo puro sem I/O e sem cv2, com relógio injetado.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .geometria import Retangulo
from .identidades import PessoaRastreada


@dataclass
class Presenca:
    """Alguém visível na cena, tenha chegado perto do objeto ou não.

    Existe porque a zona de atenção é pequena e a caixa do YOLO envolve o
    TORSO. Quem estica o braço para pegar o objeto pode nunca sobrepor a
    zona. Um dossiê que dizia "ninguém foi detectado na área" com o ladrão
    visível nas duas fotos é pior que dossiê nenhum. Ele desmente a própria
    prova que está exibindo.
    """

    pessoa_id: int
    primeira_vez: float
    ultima_vez: float
    dist_minima: float = 1.0
    snapshot_jpeg: bytes | None = None
    pessoa_uid: int | None = None


@dataclass
class Aproximacao:
    pessoa_id: int                      # a trilha é efêmera e morre com a cena.
    ts_entrada: float
    ts_saida: float | None = None
    zona_maxima: str = "atencao"        # 'atencao' | 'critica'
    dist_minima: float = 1.0            # menor distância pessoa↔objeto (fração).
    snapshot_jpeg: bytes | None = None  # foto do momento de maior proximidade.
    pessoa_uid: int | None = None       # identidade durável que vem da MemoriaPessoas.

    @property
    def duracao_s(self) -> float:
        fim = self.ts_saida
        return (fim - self.ts_entrada) if fim is not None else 0.0


@dataclass
class RegistradorTemporal:
    # INVARIANTE: ttl_saida_s <= RastreadorPessoas.ttl_s.
    #
    # Se a aproximação demorasse MAIS para fechar do que a trilha para
    # morrer, a mesma pessoa reapareceria com um ID novo e abriria uma
    # segunda aproximação. Por um instante haveria duas abertas para uma
    # pessoa só. Foi assim que um dossiê de furto acusou "3 pessoas na
    # área" havendo uma. A trilha morre primeiro e o registro fecha junto
    # ou antes.
    ttl_saida_s: float = 1.5

    # Abaixo disso a foto não vale o arquivo em disco. Alguém que atravessou
    # a zona em 0,3 s rende um borrão. O fato fica registrado e só o JPEG sai.
    duracao_minima_foto_s: float = 0.5

    # ...MAS quem chegou a esta distância do objeto fica com a foto, por mais
    # rápido que tenha sido. Um furto real gerou uma aproximação de 0,0 s a
    # 0,026 do objeto. A regra de duração descartou exatamente a foto do
    # ladrão, e o dossiê saiu com a miniatura quebrada.
    dist_sempre_fotografa: float = 0.08

    # Quanto tempo alguém que saiu de cena ainda conta como suspeito.
    # Tem que ser MAIOR OU IGUAL ao `janela_suspeitos_s` do config.yaml e
    # hoje os dois estão em 120,0. O dossiê pede as presenças daquela janela
    # e o registrador já apagou tudo que passou desta aqui. Subir a janela
    # para 300 no config sem subir esta faz o dossiê continuar vendo 120 s
    # em silêncio e sem erro nenhum no log.
    memoria_presenca_s: float = 120.0

    _abertas: dict[int, Aproximacao] = field(default_factory=dict)
    _ultimo_na_zona: dict[int, float] = field(default_factory=dict)
    _presentes: dict[int, Presenca] = field(default_factory=dict)

    def tick(
        self,
        pessoas: list[PessoaRastreada],
        zona_atencao: Retangulo | None,
        zona_critica: Retangulo | None,
        caixa_objeto: Retangulo | None,
        agora: float,
        jpeg: bytes | None = None,
        recorte: Callable[[PessoaRastreada], bytes | None] | None = None,
        uids: dict[int, int] | None = None,
    ) -> list[Aproximacao]:
        """Processa um tick e devolve as aproximações que se ENCERRARAM agora.

        `recorte` produz a foto SÓ da pessoa e só é chamado no instante de
        maior proximidade. Um recorte é ~20× menor que o quadro inteiro e
        mostra o suspeito em vez da sala.
        """
        # TODO MUNDO que aparece entra aqui, com zona ou sem zona. É desta
        # lista que sai o dossiê quando ninguém chegou a sobrepor a zona.
        for p in pessoas:
            pres = self._presentes.get(p.id)
            if pres is None:
                pres = Presenca(p.id, primeira_vez=agora, ultima_vez=agora)
                self._presentes[p.id] = pres
            pres.ultima_vez = agora
            if uids and p.id in uids:
                pres.pessoa_uid = uids[p.id]
            if caixa_objeto is not None:
                dist = p.caixa.distancia_bordas(caixa_objeto)
                if dist < pres.dist_minima:
                    pres.dist_minima = dist
                    # só no instante de maior aproximação. A sequência é
                    # decrescente, então isso custa pouquíssimos recortes.
                    if recorte is not None:
                        pres.snapshot_jpeg = recorte(p) or pres.snapshot_jpeg
        self._esquecer_presencas(agora)

        if zona_atencao is not None and caixa_objeto is not None:
            for p in pessoas:
                if not p.caixa.sobrepoe(zona_atencao):
                    continue
                ap = self._abertas.get(p.id)
                if ap is None:
                    ap = Aproximacao(pessoa_id=p.id, ts_entrada=agora)
                    self._abertas[p.id] = ap
                self._ultimo_na_zona[p.id] = agora
                if uids and p.id in uids:
                    ap.pessoa_uid = uids[p.id]
                dist = p.caixa.distancia_bordas(caixa_objeto)
                if dist < ap.dist_minima:
                    ap.dist_minima = dist
                    ap.snapshot_jpeg = recorte(p) if recorte is not None else jpeg
                if zona_critica is not None and p.caixa.sobrepoe(zona_critica):
                    ap.zona_maxima = "critica"

        fechadas: list[Aproximacao] = []
        for pid in list(self._abertas):
            visto = self._ultimo_na_zona.get(pid, agora)
            if agora - visto > self.ttl_saida_s:
                ap = self._abertas.pop(pid)
                ap.ts_saida = visto
                del self._ultimo_na_zona[pid]
                if (
                    ap.duracao_s < self.duracao_minima_foto_s
                    and ap.dist_minima > self.dist_sempre_fotografa
                ):
                    ap.snapshot_jpeg = None
                fechadas.append(ap)
        return fechadas

    def abertas(self) -> list[Aproximacao]:
        return list(self._abertas.values())

    def _esquecer_presencas(self, agora: float) -> None:
        for pid in [
            p for p, pr in self._presentes.items()
            if agora - pr.ultima_vez > self.memoria_presenca_s
        ]:
            del self._presentes[pid]

    def presencas(self, agora: float, janela: float) -> list[Presenca]:
        """Quem esteve na cena na janela, do mais próximo ao mais distante."""
        return sorted(
            (
                p for p in self._presentes.values()
                if agora - p.ultima_vez <= janela
            ),
            key=lambda p: p.dist_minima,
        )
