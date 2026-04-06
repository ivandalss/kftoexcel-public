"""Ensamblado de dependencias (settings + servicios) para el CLI y tests."""

from __future__ import annotations

from typing import Optional

from src.application.analyze_service import AnalyzeService
from src.application.export_service import ExportService
from src.application.extract_service import ExtractService
from src.application.prediction_service import PredictionService
from src.config.settings import AppSettings, load_settings
from src.infrastructure.excel_export import ExcelExporter
from src.infrastructure.json_store import JsonCurveStore
from src.infrastructure.kingfisher_analyzer import KingfisherAnalyzer
from src.infrastructure.processor import ImageToCurveProcessor


def build_services(settings: AppSettings) -> tuple[ExtractService, ExportService, PredictionService]:
    processor = ImageToCurveProcessor()
    store = JsonCurveStore()
    excel = ExcelExporter()
    extract = ExtractService(processor=processor, store=store)
    export = ExportService(store=store, excel=excel)
    predict = PredictionService(store=store)
    return extract, export, predict


def build_analyze_service(tesseract_cmd: Optional[str] = None) -> AnalyzeService:
    analyzer = KingfisherAnalyzer(tesseract_cmd=tesseract_cmd)
    return AnalyzeService(analyzer=analyzer)


__all__ = ["AppSettings", "build_services", "build_analyze_service", "load_settings"]
