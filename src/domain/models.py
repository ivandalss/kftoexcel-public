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
