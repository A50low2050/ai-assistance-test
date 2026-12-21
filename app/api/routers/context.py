"""Маршрут получения контекста из базы данных."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_context_service
from app.schemas.context import ContextRequest, ContextResponse
from app.services.context_service import ContextService

router = APIRouter(prefix="/v1/context", tags=["context"])


@router.post("", response_model=ContextResponse)
async def get_context(
    request: ContextRequest,
    service: Annotated[ContextService, Depends(get_context_service)],
) -> ContextResponse:
    """Возвращает контекст (товары), релевантный запросу.

    Args:
        request: Поисковый запрос и лимит результатов.
        service: Сервис контекста.

    Returns:
        Ответ со списком товаров.
    """
    items = await service.get_context(request.query, request.limit)
    return ContextResponse(items=items)
