"""Caso de uso: listado de precios de celulares desde MercadoLibre -> JSON."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from src.config.settings import AppSettings
from src.domain.phone_listing import PhoneListing
from src.infrastructure.mercadolibre_scraper import MercadoLibrePhoneScraper

logger = logging.getLogger(__name__)


class PhoneScrapeService:
    """Orquesta el scraper y persiste resultados en JSON."""

    def __init__(self, settings: AppSettings, scraper: MercadoLibrePhoneScraper) -> None:
        self._settings = settings
        self._scraper = scraper

    def run(
        self,
        output: Path,
        *,
        site_id: str | None = None,
        category_slug: str | None = None,
        limit: int = 20,
    ) -> list[PhoneListing]:
        sid = site_id or self._settings.mercadolibre_site_id
        cat = category_slug or self._settings.mercadolibre_category_slug
        items = self._scraper.fetch_phone_listings(sid, cat, limit=limit)
        output.parent.mkdir(parents=True, exist_ok=True)
        payload = [m.model_dump() for m in items]
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Guardados %s ítems en %s", len(items), output)
        return items
