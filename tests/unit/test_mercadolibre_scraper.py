"""Tests del parseo HTML de listados MercadoLibre (sin red)."""

from __future__ import annotations

import pytest

from src.infrastructure.mercadolibre_scraper import (
    build_category_url,
    listado_base_url,
    parse_listings_from_html,
)


@pytest.mark.unit
def test_listado_base_url_mla() -> None:
    assert listado_base_url("mla") == "https://listado.mercadolibre.com.ar"


@pytest.mark.unit
def test_listado_base_url_unknown() -> None:
    with pytest.raises(ValueError, match="desconocido"):
        listado_base_url("xyz")


@pytest.mark.unit
def test_build_category_url() -> None:
    u = build_category_url("mla", "celulares-smartphones")
    assert u == "https://listado.mercadolibre.com.ar/celulares-smartphones"


@pytest.mark.unit
def test_parse_listings_from_html_minimal() -> None:
    html = """
    <html><body>
    <li class="ui-search-layout__item">
      <div class="ui-search-result__wrapper">
        <a class="poly-component__title" href="https://articulo.mercadolibre.com.ar/MLA-1">
          Samsung Galaxy
        </a>
        <span class="andes-money-amount__currency-symbol">$</span>
        <span class="andes-money-amount__fraction">150</span>
        <span class="andes-money-amount__cents">000</span>
      </div>
    </li>
    </body></html>
    """
    items = parse_listings_from_html(
        html,
        "https://listado.mercadolibre.com.ar/celulares-smartphones",
        limit=10,
    )
    assert len(items) == 1
    assert items[0].title == "Samsung Galaxy"
    assert "150" in items[0].price_label or items[0].price_label.startswith("$")
    assert items[0].url.startswith("https://")
