"""Exportación de curvas a Excel (pandas + openpyxl)."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.domain.models import MarketCurve

logger = logging.getLogger(__name__)


class ExcelExporter:
    """Genera un `.xlsx` con columnas curve_name, x, y, extraction_mode."""

    def export_curves(self, curves: list[tuple[str, MarketCurve]], output_path: Path) -> None:
        """
        ``curves``: lista de (nombre_hoja_o_id, MarketCurve).
        Una hoja ``all_curves`` con columnas curve_name, x, y, y metadata serializada.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rows: list[dict[str, object]] = []
        for curve_id, curve in curves:
            if not curve.points:
                rows.append(
                    {
                        "curve_name": curve_id,
                        "x": None,
                        "y": None,
                        "extraction_mode": curve.metadata.get("extraction_mode"),
                    },
                )
            else:
                for p in curve.points:
                    rows.append(
                        {
                            "curve_name": curve_id,
                            "x": p.x,
                            "y": p.y,
                            "extraction_mode": curve.metadata.get("extraction_mode"),
                        },
                    )
        if not rows:
            df = pd.DataFrame(
                columns=["curve_name", "x", "y", "extraction_mode"],
            )
        else:
            df = pd.DataFrame(rows)
        df.to_excel(output_path, index=False, engine="openpyxl")
        logger.info("Excel escrito: %s (%s filas)", output_path, len(df))
