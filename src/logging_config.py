"""Configuración centralizada del logging (stdlib)."""

from __future__ import annotations

import logging
import sys
def configure_logging(
    level: str = "INFO",
    log_format: str = "text",
) -> None:
    """Configura el root logger una vez por proceso."""
    numeric = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(numeric)
    for h in root.handlers[:]:
        root.removeHandler(h)

    if log_format not in ("text", "json"):
        raise ValueError("log_format debe ser text o json")
    if log_format == "json":

        class JsonFormatter(logging.Formatter):
            def format(self, record: logging.LogRecord) -> str:
                import json

                payload = {
                    "level": record.levelname,
                    "logger": record.name,
                    "message": record.getMessage(),
                }
                return json.dumps(payload, ensure_ascii=False)

        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(JsonFormatter())
    else:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"),
        )
    root.addHandler(handler)
