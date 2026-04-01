"""Tests unitarios: serialización de curvas."""

from __future__ import annotations

import pytest

from src.application.serialization import curve_from_dict, curve_to_dict
from src.domain.models import MarketCurve, MarketPoint


@pytest.mark.unit
def test_curve_roundtrip() -> None:
    c = MarketCurve(
        name="t",
        points=[MarketPoint(1.0, 2.0)],
        metadata={"extraction_mode": "stub"},
    )
    d = curve_to_dict(c)
    assert d["schema_version"] == 1
    assert d["metadata"]["extraction_mode"] == "stub"
    c2 = curve_from_dict(d)
    assert c2.name == "t"
    assert len(c2.points) == 1
    assert c2.points[0].x == 1.0


@pytest.mark.unit
def test_curve_from_dict_bad_version() -> None:
    with pytest.raises(ValueError):
        curve_from_dict({"schema_version": 999, "name": "x", "points": [], "metadata": {}})
