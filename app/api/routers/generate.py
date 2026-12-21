"""Маршрут генерации ответа с помощью LLM."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_generation_service
from app.schemas.generate import GenerateRequest, GenerateResponse
from app.services.generation_service import GenerationService

router = APIRouter(prefix="/v1/generate", tags=["generate"])


@router.post("", response_model=GenerateResponse)
async def generate(
    request: GenerateRequest,
    service: Annotated[GenerationService, Depends(get_generation_service)],
) -> GenerateResponse:
    """Генерирует ответ модели, самостоятельно получая контекст из БД.

    Args:
        request: Вопрос пользователя.
        service: Сервис генерации.

    Returns:
        Ответ модели.
    """
    answer = await service.generate(request.query)
    return GenerateResponse(answer=answer)
