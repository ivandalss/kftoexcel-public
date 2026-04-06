"""Carga de imágenes y extracción de curvas (OpenCV); OCR y escalado vía metadatos/mapper inyectable."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

import cv2
import numpy as np
from numpy.typing import NDArray

from src.domain.models import MarketCurve, MarketPoint

logger = logging.getLogger(__name__)

PixelToMarketFn = Callable[
    [float, float, tuple[int, ...], dict[str, Any]],
    MarketPoint,
]


def default_pixel_to_market(
    pixel_x: float,
    pixel_y: float,
    image_shape: tuple[int, ...],
    metadata: dict[str, Any],
) -> MarketPoint:
    """
    Mapeo por defecto: coordenadas en espacio de píxeles.

    Sustituir o componer con un mapper que use ``metadata`` (p. ej. escalas detectadas por OCR)
    para convertir a unidades de mercado reales en imágenes de distinto tamaño.
    """
    del image_shape
    scale = metadata.get("pixel_to_market_scale")
    if isinstance(scale, dict):
        sx = float(scale.get("x", 1.0))
        sy = float(scale.get("y", 1.0))
        ox = float(scale.get("origin_x", 0.0))
        oy = float(scale.get("origin_y", 0.0))
        return MarketPoint(x=ox + pixel_x * sx, y=oy + pixel_y * sy)
    return MarketPoint(x=pixel_x, y=pixel_y)


class ImageToCurveProcessor:
    """
    Convierte una imagen de gráfico en un ``MarketCurve``.

    La detección de ejes y de la curva está encapsulada en métodos placeholder;
    el paso pixel -> valor de mercado es inyectable mediante ``pixel_to_market``.
    """

    def __init__(
        self,
        pixel_to_market: Optional[PixelToMarketFn] = None,
        default_curve_name: str = "extracted",
    ) -> None:
        self._pixel_to_market: PixelToMarketFn = (
            pixel_to_market if pixel_to_market is not None else default_pixel_to_market
        )
        self._default_curve_name = default_curve_name

    def extract_curve(self, image_path: str) -> MarketCurve:
        logger.info("Cargando imagen para extracción de curva: %s", image_path)
        image = self._load_bgr(image_path)
        image_shape: tuple[int, ...] = tuple(int(x) for x in image.shape)

        metadata: dict[str, Any] = {
            "image_path": image_path,
            "image_shape": image_shape,
            "extraction_mode": "stub",
        }

        axis_hints = self._placeholder_detect_axes(image)
        metadata["axis_detection"] = axis_hints

        pixel_coords = self._placeholder_detect_curve_pixels(image)
        metadata["curve_pixel_count"] = len(pixel_coords)

        points: list[MarketPoint] = [
            self._pixel_to_market(float(px), float(py), image_shape, metadata)
            for px, py in pixel_coords
        ]

        return MarketCurve(
            name=self._default_curve_name,
            points=points,
            metadata=metadata,
        )

    def _load_bgr(self, image_path: str) -> NDArray[np.uint8]:
        image = cv2.imread(image_path, cv2.IMREAD_COLOR)
        if image is None:
            logger.error("No se pudo cargar la imagen: %s", image_path)
            raise FileNotFoundError(
                f"No se puede leer la imagen o no existe: {image_path}",
            )
        return image

    def _placeholder_detect_axes(self, image: NDArray[np.uint8]) -> dict[str, Any]:
        """EXTENSION POINT: reemplazar por detección real de ejes / OCR."""
        logger.debug(
            "Detección de ejes (placeholder): integrar OCR / líneas de grilla / Hough",
        )
        del image
        return {"status": "placeholder", "axes_found": False}

    def _placeholder_detect_curve_pixels(
        self,
        image: NDArray[np.uint8],
    ) -> list[tuple[float, float]]:
        """EXTENSION POINT: reemplazar por umbralización, contornos, extracción de color."""
        logger.debug(
            "Detección de curva (placeholder): umbralización, contornos, adelgazamiento",
        )
        del image
        return []
