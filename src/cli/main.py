"""CLI principal (Typer): extract, export, predict, test."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import httpx
import typer

from src.application.phone_scrape_service import PhoneScrapeService
from src.cli.deps import build_analyze_service, build_services, load_settings
from src.config.settings import AppSettings
from src.infrastructure.mercadolibre_scraper import MercadoLibrePhoneScraper
from src.logging_config import configure_logging

app = typer.Typer(
    name="market-tool",
    help="Herramienta: imagenes de graficos -> JSON -> Excel -> prediccion (stub).",
    no_args_is_help=True,
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


@app.callback()
def main_callback(
    ctx: typer.Context,
    log_level: Optional[str] = typer.Option(
        None,
        "--log-level",
        help="Sobreescribe MARKET_TOOL_LOG_LEVEL (DEBUG, INFO, ...).",
    ),
    log_format: Optional[str] = typer.Option(
        None,
        "--log-format",
        help="text o json",
    ),
) -> None:
    if ctx.invoked_subcommand == "test":
        return
    settings = load_settings()
    if log_level:
        settings = settings.model_copy(update={"log_level": log_level})
    if log_format in ("text", "json"):
        settings = settings.model_copy(update={"log_format": log_format})  # type: ignore[arg-type]
    configure_logging(settings.log_level, settings.log_format)  # type: ignore[arg-type]
    ctx.obj = ctx.obj or {}
    ctx.obj["settings"] = settings


@app.command("extract")
def cmd_extract(
    ctx: typer.Context,
    input_path: Optional[Path] = typer.Option(
        None,
        "--input",
        "-i",
        help="Archivo imagen o directorio; por defecto data/raw",
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Directorio para JSON; por defecto data/processed",
    ),
    pattern: str = typer.Option("*.png", "--pattern", help="Glob si input es directorio"),
) -> None:
    """Extrae curvas (stub) desde imágenes y guarda un JSON por archivo."""
    settings: AppSettings = ctx.obj["settings"]
    inp = input_path or settings.default_raw_dir
    out = output_dir or settings.default_processed_dir
    extract, _, _ = build_services(settings)
    try:
        written = extract.run(inp, out, pattern)
    except (FileNotFoundError, ValueError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo(f"OK: {len(written)} archivo(s) JSON en {out}")


@app.command("export")
def cmd_export(
    ctx: typer.Context,
    input_path: Path = typer.Option(
        ...,
        "--input",
        "-i",
        help="Directorio con *.curve.json o un .json",
    ),
    output_xlsx: Path = typer.Option(
        ...,
        "--output",
        "-o",
        help="Ruta del .xlsx de salida",
    ),
) -> None:
    """Exporta curvas JSON a Excel."""
    settings: AppSettings = ctx.obj["settings"]
    _, export, _ = build_services(settings)
    try:
        export.run(input_path, output_xlsx)
    except OSError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo(f"OK: {output_xlsx}")


@app.command("scrape-phones")
def cmd_scrape_phones(
    ctx: typer.Context,
    output: Path = typer.Option(
        Path("data/processed/ml_celulares.json"),
        "--output",
        "-o",
        help="Archivo JSON de salida",
    ),
    site: Optional[str] = typer.Option(
        None,
        "--site",
        "-s",
        help="Site ID ML (mla, mlb, mlm, ...); por defecto MARKET_TOOL_MERCADOLIBRE_SITE_ID",
    ),
    category: Optional[str] = typer.Option(
        None,
        "--category",
        "-c",
        help="Slug de categoría en listado; por defecto celulares-smartphones",
    ),
    limit: int = typer.Option(
        20,
        "--limit",
        "-n",
        min=1,
        max=100,
        help="Cantidad máxima de publicaciones",
    ),
) -> None:
    """Descarga precios de celulares desde un listado de MercadoLibre (HTML; puede fallar si cambia el sitio)."""
    settings: AppSettings = ctx.obj["settings"]
    scraper = MercadoLibrePhoneScraper(timeout_seconds=settings.http_timeout_seconds)
    service = PhoneScrapeService(settings, scraper)
    try:
        items = service.run(
            output,
            site_id=site,
            category_slug=category,
            limit=limit,
        )
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2) from e
    except httpx.HTTPError as e:
        typer.echo(f"Error HTTP: {e}", err=True)
        raise typer.Exit(1) from e
    except OSError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo(f"OK: {len(items)} publicaciones en {output}")


@app.command("analyze")
def cmd_analyze(
    ctx: typer.Context,
    input_path: Path = typer.Option(
        Path("data/raw"),
        "--input",
        "-i",
        help="Carpeta con screenshots de Kingfisher (o un archivo)",
    ),
    output_xlsx: Path = typer.Option(
        Path("data/processed/kingfisher.xlsx"),
        "--output",
        "-o",
        help="Ruta del .xlsx de salida",
    ),
    pattern: str = typer.Option("*", "--pattern", help="Glob para filtrar archivos"),
    tesseract_cmd: Optional[str] = typer.Option(
        None,
        "--tesseract-cmd",
        help="Ruta al binario de Tesseract si no esta en PATH",
    ),
    debug_dir: Optional[Path] = typer.Option(
        None,
        "--debug-dir",
        help="Carpeta para guardar imagenes debug con puntos de curva anotados",
    ),
) -> None:
    """Analiza screenshots de Kingfisher y exporta metricas de liquidacion a Excel."""
    service = build_analyze_service(tesseract_cmd=tesseract_cmd)
    try:
        results = service.run(
            input_path, output_xlsx, pattern,
            debug_dir=str(debug_dir) if debug_dir else None,
        )
    except FileNotFoundError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    except ImportError as e:
        typer.echo(f"Dependencia faltante: {e}", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"OK: {len(results)} imagen(es) procesadas -> {output_xlsx}")


@app.command("predict")
def cmd_predict(
    ctx: typer.Context,
    input_dir: Path = typer.Option(
        ...,
        "--input",
        "-i",
        help="Directorio con JSON de curvas",
    ),
    output_json: Path = typer.Option(
        ...,
        "--output",
        "-o",
        help="Archivo JSON de resultado (stub)",
    ),
) -> None:
    """Ejecuta el paso de predicción (stub) sobre los JSON del directorio."""
    settings: AppSettings = ctx.obj["settings"]
    _, _, predict = build_services(settings)
    try:
        predict.run(input_dir, output_json)
    except OSError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo(f"OK: {output_json}")


@app.command("test")
def cmd_test(
    only: str = typer.Option(
        "all",
        "--only",
        help="all | unit | integration",
    ),
) -> None:
    """Ejecuta pytest (config en pyproject.toml). Para opciones avanzadas: python -m pytest ..."""
    import pytest

    root = _repo_root()
    if only not in ("all", "unit", "integration"):
        typer.echo("--only debe ser all, unit o integration", err=True)
        raise typer.Exit(2)
    args: list[str] = [str(root / "tests")]
    if only == "unit":
        args = ["-m", "unit", str(root / "tests")]
    elif only == "integration":
        args = ["-m", "integration", str(root / "tests")]
    prev = os.getcwd()
    os.chdir(root)
    try:
        code = pytest.main(args)
    finally:
        os.chdir(prev)
    raise typer.Exit(code)


def main() -> None:
    app(obj={})


if __name__ == "__main__":
    main()
