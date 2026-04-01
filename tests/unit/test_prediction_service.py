"""Tests unitarios: predicción stub."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.application.prediction_service import PredictionService
from src.domain.models import MarketCurve, MarketPoint
from src.infrastructure.json_store import JsonCurveStore


@pytest.mark.unit
def test_predict_writes_stub_json(tmp_path: Path) -> None:
    store = JsonCurveStore()
    d = tmp_path / "a.curve.json"
    c = MarketCurve("x", [MarketPoint(0.0, 1.0)], {"extraction_mode": "stub"})
    store.write_curve(d, c)

    pred = PredictionService(store)
    out = tmp_path / "result.json"
    pred.run(tmp_path, out)

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["status"] == "stub"
    assert payload["curves_loaded"] == 1
