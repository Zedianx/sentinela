"""Geometria de zonas, com retângulos normalizados (0–1) e operações entre eles.

Módulo puro sem OpenCV e sem estado. É a base testável do sistema.
Coordenada normalizada deixa a zona independente da resolução do stream.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Retangulo:
    """Retângulo em coordenadas normalizadas de 0–1, frações do frame."""

    x: float
    y: float
    w: float
    h: float

    def expandir(self, margem: float) -> "Retangulo":
        """Expande o retângulo por `margem` em todas as direções.

        O resultado fica limitado às bordas do frame.
        """
        x = max(0.0, self.x - margem)
        y = max(0.0, self.y - margem)
        x2 = min(1.0, self.x + self.w + margem)
        y2 = min(1.0, self.y + self.h + margem)
        return Retangulo(x, y, x2 - x, y2 - y)

    def sobrepoe(self, outro: "Retangulo") -> bool:
        """True se há qualquer interseção entre os dois retângulos.

        Usa tolerância de 1e-9 para borda exatamente colada não contar.
        Ponto flutuante erra e 0.1 + 0.2 não dá 0.3 na conta.
        """
        eps = 1e-9
        return not (
            self.x + self.w <= outro.x + eps
            or outro.x + outro.w <= self.x + eps
            or self.y + self.h <= outro.y + eps
            or outro.y + outro.h <= self.y + eps
        )

    def area_intersecao(self, outro: "Retangulo") -> float:
        """Área da interseção (em fração do frame ao quadrado)."""
        ix = max(0.0, min(self.x + self.w, outro.x + outro.w) - max(self.x, outro.x))
        iy = max(0.0, min(self.y + self.h, outro.y + outro.h) - max(self.y, outro.y))
        return ix * iy

    def fracao_coberta_por(self, outro: "Retangulo") -> float:
        """Quanto da MINHA área o outro retângulo cobre (0–1).

        Isso é diferente de `sobrepoe`. A caixa de uma pessoa encosta em
        quase tudo no quadro e cobrir de fato é outra história.
        """
        area = self.w * self.h
        return self.area_intersecao(outro) / area if area > 0.0 else 0.0

    def iou(self, outro: "Retangulo") -> float:
        """Interseção sobre união (0–1). É a medida padrão de casar caixas."""
        intersecao = self.area_intersecao(outro)
        uniao = self.w * self.h + outro.w * outro.h - intersecao
        return intersecao / uniao if uniao > 0.0 else 0.0

    def centro(self) -> tuple[float, float]:
        return (self.x + self.w / 2.0, self.y + self.h / 2.0)

    def distancia_centros(self, outro: "Retangulo") -> float:
        """Distância euclidiana entre os centros (fração do frame)."""
        ax, ay = self.centro()
        bx, by = outro.centro()
        return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5

    def distancia_bordas(self, outro: "Retangulo") -> float:
        """Menor distância entre as bordas dos retângulos. Vale 0.0 se sobrepõem."""
        dx = max(0.0, max(outro.x - (self.x + self.w), self.x - (outro.x + outro.w)))
        dy = max(0.0, max(outro.y - (self.y + self.h), self.y - (outro.y + outro.h)))
        return (dx * dx + dy * dy) ** 0.5

    def em_pixels(self, largura: int, altura: int) -> tuple[int, int, int, int]:
        """Converte para `(x1, y1, x2, y2)` em pixels de um frame LxA."""
        x1 = int(self.x * largura)
        y1 = int(self.y * altura)
        x2 = int((self.x + self.w) * largura)
        y2 = int((self.y + self.h) * altura)
        return x1, y1, x2, y2

    @staticmethod
    def de_pixels(
        x1: float, y1: float, x2: float, y2: float, largura: int, altura: int
    ) -> "Retangulo":
        """Cria um retângulo normalizado a partir de coordenadas em pixels.

        Converte para float NATIVO porque o YOLO devolve numpy.float32.
        Esse tipo quebra o yaml.safe_dump e vira BLOB no SQLite se vazar daqui.
        """
        return Retangulo(
            x=float(min(x1, x2) / largura),
            y=float(min(y1, y2) / altura),
            w=float(abs(x2 - x1) / largura),
            h=float(abs(y2 - y1) / altura),
        )
