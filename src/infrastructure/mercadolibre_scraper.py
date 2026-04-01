"""HTTP + parseo HTML de listados MercadoLibre (EXTENSIÓN: selectores pueden cambiar).

Respetá los términos de uso del sitio y no abuses del endpoint (rate limiting implícito).
"""

from __future__ import annotations

import json
import logging
from json import JSONDecoder
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from src.domain.phone_listing import PhoneListing

logger = logging.getLogger(__name__)

_LISTADO_HOSTS: dict[str, str] = {
    "mla": "https://listado.mercadolibre.com.ar",
    "mlb": "https://listado.mercadolibre.com.br",
    "mlm": "https://listado.mercadolibre.com.mx",
    "mlc": "https://listado.mercadolibre.cl",
    "mco": "https://listado.mercadolibre.com.co",
    "mpe": "https://listado.mercadolibre.com.pe",
    "mlu": "https://listado.mercadolibre.com.uy",
    "mpe": "https://listado.mercadolibre.com.pe",
}

_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def listado_base_url(site_id: str) -> str:
    sid = site_id.lower().strip()
    if sid not in _LISTADO_HOSTS:
        raise ValueError(
            f"site_id desconocido: {site_id!r}. Usá uno de: {', '.join(sorted(_LISTADO_HOSTS))}"
        )
    return _LISTADO_HOSTS[sid]


def build_category_url(site_id: str, category_slug: str) -> str:
    base = listado_base_url(site_id).rstrip("/")
    slug = category_slug.strip().strip("/")
    return f"{base}/{slug}"


def _extract_preloaded_state(html: str) -> dict[str, Any] | None:
    marker = "__PRELOADED_STATE__"
    i = html.find(marker)
    if i == -1:
        return None
    j = html.find("{", i)
    if j == -1:
        return None
    decoder = JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(html[j:])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _walk_for_listings(obj: Any, out: list[dict[str, Any]], depth: int = 0) -> None:
    if depth > 30:
        return
    if isinstance(obj, dict):
        if "permalink" in obj and ("title" in obj or "name" in obj):
            out.append(obj)
        for v in obj.values():
            _walk_for_listings(v, out, depth + 1)
    elif isinstance(obj, list):
        for item in obj:
            _walk_for_listings(item, out, depth + 1)


def _parse_price_from_state(item: dict[str, Any]) -> tuple[str, float | None, str]:
    price_label = ""
    amount: float | None = None
    currency = ""
    price_info = item.get("price") or item.get("prices") or {}
    if isinstance(price_info, dict):
        if "value" in price_info:
            try:
                amount = float(price_info["value"])
            except (TypeError, ValueError):
                pass
        currency = str(price_info.get("currency_id") or price_info.get("currency") or "")
    if not price_label and amount is not None:
        price_label = f"{currency} {amount:,.0f}".strip()
    return price_label, amount, currency


def parse_listings_from_preloaded(state: dict[str, Any], limit: int) -> list[PhoneListing]:
    raw: list[dict[str, Any]] = []
    _walk_for_listings(state, raw)
    seen: set[str] = set()
    results: list[PhoneListing] = []
    for item in raw:
        url = str(item.get("permalink") or item.get("url") or "").strip()
        if not url or url in seen:
            continue
        title = str(item.get("title") or item.get("name") or "").strip()
        if not title:
            continue
        seen.add(url)
        plabel, amount, cur = _parse_price_from_state(item)
        results.append(
            PhoneListing(
                title=title,
                price_label=plabel,
                price_amount=amount,
                currency=cur,
                url=url,
            )
        )
        if len(results) >= limit:
            break
    return results


def _text_one(soup: BeautifulSoup, selector: str) -> str:
    el = soup.select_one(selector)
    return el.get_text(strip=True) if el else ""


def parse_listings_from_html(html: str, page_url: str, limit: int) -> list[PhoneListing]:
    """Parsea HTML de un listado; usa selectores típicos de resultados de búsqueda ML."""
    soup = BeautifulSoup(html, "html.parser")
    items = soup.select("li.ui-search-layout__item")
    if not items:
        items = soup.select("div.ui-search-result__wrapper")
    results: list[PhoneListing] = []
    base = f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}"

    for block in items:
        if len(results) >= limit:
            break
        link_el = (
            block.select_one("h2.ui-search-item__title a")
            or block.select_one("a.poly-component__title")
            or block.select_one("a[href*='articulo.mercadolibre']")
            or block.select_one("a[href*='mercadolibre']")
        )
        if not link_el or not link_el.get("href"):
            continue
        href = link_el["href"].split("#")[0]
        url = href if href.startswith("http") else urljoin(base, href)

        title_el = block.select_one("h2.ui-search-item__title") or block.select_one(
            "a.poly-component__title"
        )
        title = ""
        if title_el:
            title = title_el.get_text(strip=True)
        if not title and link_el:
            title = link_el.get_text(strip=True)
        if not title:
            continue

        fraction = _text_one(block, ".andes-money-amount__fraction")
        cents = _text_one(block, ".andes-money-amount__cents")
        symbol = _text_one(block, ".andes-money-amount__currency-symbol")
        price_label = ""
        if fraction:
            price_label = f"{symbol}{fraction},{cents}".replace(",,", ",").strip(",")
        amount: float | None = None
        if fraction:
            try:
                whole = fraction.replace(".", "").replace(",", "")
                if cents:
                    amount = float(f"{whole}.{cents}")
                else:
                    amount = float(whole)
            except ValueError:
                amount = None

        results.append(
            PhoneListing(
                title=title,
                price_label=price_label,
                price_amount=amount,
                currency="",
                url=url,
            )
        )

    return results


class MercadoLibrePhoneScraper:
    """Descarga un listado de categoría y devuelve publicaciones parseadas."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 30.0,
        user_agent: str = _DEFAULT_UA,
    ) -> None:
        self._timeout = timeout_seconds
        self._user_agent = user_agent

    def fetch_phone_listings(
        self,
        site_id: str,
        category_slug: str = "celulares-smartphones",
        *,
        limit: int = 20,
    ) -> list[PhoneListing]:
        url = build_category_url(site_id, category_slug)
        headers = {"User-Agent": self._user_agent, "Accept-Language": "es-AR,es;q=0.9"}
        with httpx.Client(timeout=self._timeout, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            html = resp.text

        state = _extract_preloaded_state(html)
        if state:
            from_json = parse_listings_from_preloaded(state, limit)
            if from_json:
                logger.debug("Listings from __PRELOADED_STATE__: %s", len(from_json))
                return from_json

        from_html = parse_listings_from_html(html, str(resp.url), limit)
        logger.debug("Listings from HTML: %s", len(from_html))
        return from_html
