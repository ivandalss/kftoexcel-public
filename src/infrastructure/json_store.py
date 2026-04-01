"""Lectura/escritura de curvas como JSON UTF-8."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from src.application.serialization import curve_from_dict, curve_to_dict
from src.domain.models import MarketCurve

logger = logging.getLogger(__name__)


class JsonCurveStore:
    """Persistencia simple de ``MarketCurve`` en archivos `.json`."""

    def write_curve(self, path: Path, curve: MarketCurve) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = curve_to_dict(curve)
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        path.write_text(text, encoding="utf-8")
        logger.info("Curva escrita: %s", path)

    def read_curve(self, path: Path) -> MarketCurve:
        text = path.read_text(encoding="utf-8")
        data: dict[str, Any] = json.loads(text)
        return curve_from_dict(data)

    def list_curve_files(self, directory: Path) -> list[Path]:
        if not directory.is_dir():
            return []
        return sorted(directory.glob("*.json"))
