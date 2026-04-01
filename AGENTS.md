# Guía para humanos y asistentes de código (market-tool)

## Qué es

CLI en Python que toma **imágenes** de gráficos, produce **JSON** de curvas (`MarketCurve`), opcionalmente **Excel** y un paso **predict** (stub). Los algoritmos de visión y de predicción están **sin implementar** de propósito: el valor del repo es el **pipeline** y los **puntos de extensión**.

## Mapa de carpetas

| Ruta | Rol |
|------|-----|
| `src/domain/` | Modelos: `MarketPoint`, `MarketCurve` |
| `src/application/` | Casos de uso: extract, export, predict, serialización |
| `src/infrastructure/` | OpenCV, JSON en disco, Excel, `ImageToCurveProcessor` |
| `src/cli/` | Typer: `market-tool` |
| `src/config/` | `AppSettings` (Pydantic Settings + `.env`) |
| `src/analysis/` | Algoritmos numéricos / predicción (futuro) |
| `tests/unit/` | Tests rápidos |
| `tests/integration/` | Pipeline con archivos reales en `tmp_path` |

## Cómo ejecutar

- Atajos (Poe): `poe start`, `poe test`, `poe pytest`, `poe extract`, `poe export`, `poe predict` — ver `[tool.poe.tasks]` en `pyproject.toml`.
- Sin `poe`: `python -m src.cli.main …` o `market-tool …` si está en PATH.
- `market-tool test` / `poe test` equivale a pytest sobre `tests/`.
- CI: `poe pytest` o `python -m pytest -m integration`

## Convenciones

- Type hints, `logging` (no `print` en lógica reutilizable).
- Nuevas variables: `AppSettings` + `.env.example`.
- DI por constructor en servicios; tests con fakes/mocks.

## Dónde meter el dedo (extensiones)

| Objetivo | Archivo / método | Comando |
|----------|-------------------|---------|
| Curva desde imagen (OpenCV) | `src/infrastructure/processor.py` — `_placeholder_detect_curve_pixels`, `_placeholder_detect_axes`; `extract_curve` como fachada | `extract` |
| Píxeles → mercado (OCR/escala) | `processor.py` — `pixel_to_market` o `metadata` | `extract` |
| Formato JSON en disco | `src/application/serialization.py` | todos |
| Otro formato de salida | `infrastructure/` + `application/` + nuevo subcomando Typer | nuevo |
| Predicción / series | `src/analysis/` + `src/application/prediction_service.py` | `predict` |
| Opciones globales | `src/config/settings.py` + `.env.example` | — |
| Nuevo paso de pipeline | servicio en `application/` + `cli/main.py` + tests | nuevo |

Buscar en el repo: **`EXTENSION POINT:`** en docstrings.

## Checklist al cerrar un cambio

- Tests afectados pasan (`market-tool test` o `pytest`).
- Si hay nueva variable de entorno, actualizar `.env.example`.
- No meter lógica gorda en `cli/main.py` (solo orquestación).
