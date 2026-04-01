"""Caso de uso: extraer curvas desde imágenes y guardar JSON."""

from __future__ import annotations

import logging
from pathlib import Path

from src.domain.models import MarketCurve
from src.infrastructure.json_store import JsonCurveStore
from src.infrastructure.processor import ImageToCurveProcessor

logger = logging.getLogger(__name__)

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class ExtractService:
    def __init__(
        self,
        processor: ImageToCurveProcessor,
        store: JsonCurveStore,
    ) -> None:
        self._processor = processor
        self._store = store

    def collect_image_paths(self, input_path: Path, pattern: str) -> list[Path]:
        if input_path.is_file():
            if input_path.suffix.lower() not in IMAGE_SUFFIXES:
                raise ValueError(
                    f"No es una imagen soportada ({', '.join(sorted(IMAGE_SUFFIXES))}): {input_path}",
                )
            return [input_path]
        if not input_path.is_dir():
            raise FileNotFoundError(f"No existe la ruta: {input_path}")
        paths = sorted(input_path.glob(pattern))
        return [p for p in paths if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]

    def run(self, input_path: Path, output_dir: Path, pattern: str) -> list[Path]:
        """Procesa cada imagen y escribe un JSON por archivo. Devuelve paths escritos."""
        paths = self.collect_image_paths(input_path, pattern)
        if not paths:
            logger.warning("No se encontraron imágenes con patrón %s en %s", pattern, input_path)
            return []
        written: list[Path] = []
        output_dir.mkdir(parents=True, exist_ok=True)
        for img in paths:
            curve = self._processor.extract_curve(str(img))
            out_name = f"{img.stem}.curve.json"
            out_path = output_dir / out_name
            self._store.write_curve(out_path, curve)
            written.append(out_path)
        return written
