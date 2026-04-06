"""Modelos de dominio para series y puntos de mercado."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class MarketPoint:
    """Un punto en el espacio de valores de mercado (p. ej. tiempo/precio o eje X/Y)."""

    x: float
    y: float


@dataclass
class MarketCurve:
    """Curva de mercado como secuencia ordenada de puntos y metadatos del proceso de extracción."""

    name: str
    points: list[MarketPoint]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class KingfisherResult:
    """Resultado del análisis de un screenshot de Kingfisher (liquidation heatmap)."""

    filename: str
    datetime: str
    short_cum_max: float
    long_cum_max: float
    pshort100: float
    pshort50: float
    pshort25: float
    pshort12_5: float
    current_price: float
    plong12_5: float
    plong25: float
    plong50: float
    plong100: float
