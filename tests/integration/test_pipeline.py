"""Integración: imagen en disco → JSON → Excel (stubs)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from src.application.export_service import ExportService
from src.application.extract_service import ExtractService
from src.infrastructure.excel_export import ExcelExporter
from src.infrastructure.json_store import JsonCurveStore
from src.infrastructure.processor import ImageToCurveProcessor


@pytest.mark.integration
def test_extract_then_export_xlsx(tmp_path: Path) -> None:
    base = tmp_path
    img_path = base / "chart.png"
    cv2.imwrite(str(img_path), np.zeros((4, 4, 3), dtype=np.uint8))

    extract = ExtractService(ImageToCurveProcessor(), JsonCurveStore())
    json_dir = base / "json"
    written = extract.run(img_path, json_dir, "*.png")
    assert len(written) == 1
    assert written[0].name == "chart.curve.json"

    data = (json_dir / "chart.curve.json").read_text(encoding="utf-8")
    assert "stub" in data
    assert "schema_version" in data

    export = ExportService(JsonCurveStore(), ExcelExporter())
    xlsx = base / "curves.xlsx"
    export.run(json_dir, xlsx)
    assert xlsx.is_file()
    assert xlsx.stat().st_size > 0
