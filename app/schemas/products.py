"""Pydantic-схемы товаров."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field


class ProductSchema(BaseModel):
    """Валидированная модель одного товара каталога."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    name: str = Field(..., min_length=1, description="Название товара")
    price: float | str | None = Field(
        default=None,
        description="Цена: число либо строка, например «Узнать цену»",
    )
    stock: str | float | None = Field(
        default=None,
        description="Остаток на складе: число либо строка, например «Много», «3 шт.»",
    )
    sku: str | None = Field(default=None, description="Артикул / SKU")
    description: str = Field(default="", description="Описание товара")
    characteristics: dict[str, str] = Field(
        default_factory=dict,
        description="Характеристики в виде пар «ключ: значение»",
    )
    embedding: list[float] | None = Field(
        default=None,
        description="Векторное представление товара",
    )


class ProductResponse(BaseModel):
    """DTO товара для API-ответов."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    price: str | None
    stock: str | None
    sku: str | None
    description: str
    characteristics: dict[str, str]
