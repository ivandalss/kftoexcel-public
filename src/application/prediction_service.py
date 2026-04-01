"""Caso de uso: leer curvas JSON y escribir resultado de predicción (stub)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from src.infrastructure.json_store import JsonCurveStore

logger = logging.getLogger(__name__)


class PredictionService:
    def __init__(self, store: JsonCurveStore) -> None:
        self._store = store

    def run(self, input_dir: Path, output_json: Path) -> None:
        """Carga todos los ``*.json`` del directorio y escribe un resumen mock."""
        if not input_dir.is_dir():
            raise NotADirectoryError(f"No es un directorio: {input_dir}")
        n = 0
        for _ in self._store.list_curve_files(input_dir):
            n += 1
        result = {
            "status": "stub",
            "message": "Predicción no implementada; el pipeline cargó las curvas correctamente.",
            "curves_loaded": n,
        }
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Resultado predict escrito: %s (curvas: %s)", output_json, n)
