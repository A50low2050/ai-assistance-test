"""DTO для получения контекста."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.products import ProductResponse


class ContextRequest(BaseModel):
    """Запрос на получение контекста."""

    query: str = Field(..., min_length=1, description="Поисковый запрос")
    limit: int = Field(default=3, ge=1, le=50, description="Максимум товаров в контексте")


class ContextResponse(BaseModel):
    """Ответ с контекстом (товарами)."""

    items: list[ProductResponse] = Field(default_factory=list, description="Список товаров")
