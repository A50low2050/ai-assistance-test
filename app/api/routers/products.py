"""Маршруты работы с товарами: поиск и генерация."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_session, get_product_service
from app.schemas.context import ContextRequest, ContextResponse
from app.schemas.generate import GenerateRequest, GenerateResponse
from app.services.products import ProductService

router = APIRouter(prefix="/v1/products", tags=["products"])


@router.post("/search", response_model=ContextResponse)
async def search(
    request: ContextRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> ContextResponse:
    """Ищет товары, релевантные запросу.

    Args:
        request: Поисковый запрос и лимит результатов.
        session: Асинхронная сессия БД.
        service: Сервис товаров.

    Returns:
        Ответ со списком товаров.
    """
    items = await service.search(session, request.query, request.limit)
    return ContextResponse(items=items)


@router.post("/generate", response_model=GenerateResponse)
async def generate(
    request: GenerateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> GenerateResponse:
    """Генерирует ответ модели, самостоятельно получая контекст из БД.

    Args:
        request: Вопрос пользователя.
        session: Асинхронная сессия БД.
        service: Сервис товаров.

    Returns:
        Ответ модели.
    """
    answer = await service.generate(session, request.query)
    return GenerateResponse(answer=answer)
