"""Tests unitarios: AppSettings."""

from __future__ import annotations

import pytest

from src.config.settings import AppSettings


@pytest.mark.unit
def test_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MARKET_TOOL_LOG_LEVEL", "DEBUG")
    s = AppSettings(_env_file=None)
    assert s.log_level == "DEBUG"


@pytest.mark.unit
def test_log_format_literal() -> None:
    s = AppSettings(log_format="text", _env_file=None)
    assert s.log_format == "text"
