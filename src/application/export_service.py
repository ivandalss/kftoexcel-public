"""Caso de uso: leer JSON de curvas y exportar a Excel."""

from __future__ import annotations

import logging
from pathlib import Path

from src.domain.models import MarketCurve
from src.infrastructure.excel_export import ExcelExporter
from src.infrastructure.json_store import JsonCurveStore

logger = logging.getLogger(__name__)


class ExportService:
    def __init__(
        self,
        store: JsonCurveStore,
        excel: ExcelExporter,
    ) -> None:
        self._store = store
        self._excel = excel

    def run(self, input_path: Path, output_xlsx: Path) -> None:
        """Si ``input_path`` es directorio, exporta todos los ``*.json``; si es archivo, solo ese."""
        curves: list[tuple[str, MarketCurve]] = []
        if input_path.is_file():
            curve = self._store.read_curve(input_path)
            curves.append((input_path.stem, curve))
        elif input_path.is_dir():
            for jf in self._store.list_curve_files(input_path):
                curve = self._store.read_curve(jf)
                curves.append((jf.stem, curve))
        else:
            raise FileNotFoundError(f"No existe: {input_path}")
        if not curves:
            logger.warning("No hay JSON de curvas en %s", input_path)
        self._excel.export_curves(curves, output_xlsx)
