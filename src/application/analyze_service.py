"""Caso de uso: analizar screenshots de Kingfisher en batch y exportar a Excel."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.domain.models import KingfisherResult
from src.infrastructure.kingfisher_analyzer import KingfisherAnalyzer

logger = logging.getLogger(__name__)

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class AnalyzeService:
    """Procesa una carpeta de screenshots de Kingfisher y genera un Excel con metricas."""

    def __init__(self, analyzer: KingfisherAnalyzer) -> None:
        self._analyzer = analyzer

    def run(
        self,
        input_path: Path,
        output_xlsx: Path,
        pattern: str = "*",
        debug_dir: str | None = None,
    ) -> list[KingfisherResult]:
        """
        Analiza todas las imagenes en ``input_path`` y escribe el Excel en ``output_xlsx``.

        Devuelve la lista de resultados (uno por imagen procesada con exito).
        """
        image_paths = self._collect_images(input_path, pattern)
        if not image_paths:
            logger.warning("No se encontraron imagenes en %s (patron: %s)", input_path, pattern)
            return []

        logger.info("Encontradas %d imagenes para analizar", len(image_paths))

        results: list[KingfisherResult] = []
        errors: list[tuple[str, str]] = []

        for idx, img_path in enumerate(image_paths, 1):
            logger.info("[%d/%d] %s", idx, len(image_paths), img_path.name)
            try:
                result = self._analyzer.analyze(str(img_path), debug_dir=debug_dir)
                results.append(result)
            except Exception as exc:
                logger.error("Error procesando %s: %s", img_path.name, exc)
                errors.append((img_path.name, str(exc)))

        if errors:
            logger.warning("%d imagen(es) fallaron:", len(errors))
            for name, err in errors:
                logger.warning("  %s: %s", name, err)

        if results:
            self._export_excel(results, output_xlsx)
            logger.info("Excel escrito: %s (%d filas)", output_xlsx, len(results))

        return results

    @staticmethod
    def _collect_images(input_path: Path, pattern: str) -> list[Path]:
        if input_path.is_file():
            if input_path.suffix.lower() in IMAGE_SUFFIXES:
                return [input_path]
            return []
        if not input_path.is_dir():
            raise FileNotFoundError(f"No existe la ruta: {input_path}")
        paths = sorted(input_path.glob(pattern))
        return [p for p in paths if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]

    @staticmethod
    def _export_excel(results: list[KingfisherResult], output_xlsx: Path) -> None:
        output_xlsx.parent.mkdir(parents=True, exist_ok=True)

        rows = [
            {
                "filename": r.filename,
                "datetime": r.datetime,
                "short_cum_max": r.short_cum_max,
                "long_cum_max": r.long_cum_max,
                "Pshort100": r.pshort100,
                "Pshort50": r.pshort50,
                "Pshort25": r.pshort25,
                "Pshort12_5": r.pshort12_5,
                "current_price": r.current_price,
                "Plong12_5": r.plong12_5,
                "Plong25": r.plong25,
                "Plong50": r.plong50,
                "Plong100": r.plong100,
            }
            for r in results
        ]

        df = pd.DataFrame(rows)
        df.to_excel(output_xlsx, index=False, engine="openpyxl")
