"""Serialización de curvas al formato JSON en disco (schema versionado)."""

from __future__ import annotations

from typing import Any

from src.domain.models import MarketCurve, MarketPoint

CURRENT_SCHEMA_VERSION = 1


def curve_to_dict(curve: MarketCurve) -> dict[str, Any]:
    """Convierte ``MarketCurve`` a dict JSON-serializable."""
    meta = dict(curve.metadata)
    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "name": curve.name,
        "points": [{"x": p.x, "y": p.y} for p in curve.points],
        "metadata": meta,
    }


def curve_from_dict(data: dict[str, Any]) -> MarketCurve:
    """Parsea el dict persistido a ``MarketCurve``."""
    ver = data.get("schema_version", 1)
    if ver != CURRENT_SCHEMA_VERSION:
        raise ValueError(f"schema_version no soportada: {ver}")
    points_data = data.get("points") or []
    points = [MarketPoint(x=float(p["x"]), y=float(p["y"])) for p in points_data]
    return MarketCurve(
        name=str(data.get("name", "extracted")),
        points=points,
        metadata=dict(data.get("metadata") or {}),
    )
