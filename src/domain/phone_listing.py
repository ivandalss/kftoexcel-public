"""Modelo de publicación listada (MercadoLibre u otro listado de precios)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PhoneListing(BaseModel):
    """Un ítem de listado con título, precio mostrado y enlace."""

    title: str = Field(description="Título de la publicación")
    price_label: str = Field(default="", description="Texto del precio tal como aparece en la página")
    price_amount: float | None = Field(default=None, description="Monto numérico si se pudo parsear")
    currency: str = Field(default="", description="Moneda (p. ej. ARS, BRL)")
    url: str = Field(description="URL absoluta de la publicación")
