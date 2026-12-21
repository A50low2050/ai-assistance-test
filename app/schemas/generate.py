"""DTO для генерации ответа."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    """Запрос на генерацию ответа."""

    query: str = Field(..., min_length=1, description="Вопрос пользователя")


class GenerateResponse(BaseModel):
    """Ответ модели."""

    answer: str = Field(..., description="Сгенерированный ответ")
