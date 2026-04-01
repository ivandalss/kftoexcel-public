"""Configuración tipada (Pydantic Settings) — validación al arrancar."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Variables de entorno y archivos `.env` (el último definido gana)."""

    model_config = SettingsConfigDict(
        env_prefix="MARKET_TOOL_",
        env_file=(".env", ".env.development", ".env.production"),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    app_env: Literal["development", "production", "test"] = Field(
        default="development",
        description="Entorno lógico; selecciona `.env.<app_env>` si existe.",
    )
    log_level: str = Field(default="INFO", description="Nivel de logging (DEBUG, INFO, …).")
    log_format: Literal["text", "json"] = Field(default="text")

    default_raw_dir: Path = Field(
        default=Path("data/raw"),
        description="Directorio por defecto para imágenes de entrada.",
    )
    default_processed_dir: Path = Field(
        default=Path("data/processed"),
        description="Directorio por defecto para JSON y artefactos generados.",
    )

    mercadolibre_site_id: str = Field(
        default="mla",
        description="Sitio MercadoLibre (mla, mlb, mlm, ...). Ver listado en infrastructure/mercadolibre_scraper.",
    )
    mercadolibre_category_slug: str = Field(
        default="celulares-smartphones",
        description="Slug de categoría en listado (p. ej. celulares-smartphones).",
    )
    http_timeout_seconds: float = Field(
        default=30.0,
        ge=1.0,
        description="Timeout HTTP para scraping (segundos).",
    )


def load_settings() -> AppSettings:
    """Carga y valida settings (falla con error de Pydantic si algo no cierra)."""
    return AppSettings()
