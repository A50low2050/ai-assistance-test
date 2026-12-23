"""Зависимости FastAPI: сессия БД и сервис товаров."""

from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import llm_settings
from app.database.db import session_factory
from app.llm.embeddings import create_embedding_service
from app.llm.polza_client import PolzaClient
from app.repositories.product_repository import ProductRepository
from app.services.products import ProductService


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """Предоставляет асинхронную сессию БД на время запроса.

    Yields:
        Асинхронная сессия SQLAlchemy.
    """
    async with session_factory() as session:
        yield session


@lru_cache
def get_product_service() -> ProductService:
    """Возвращает singleton-сервис товаров.

    Returns:
        Экземпляр :class:`ProductService`.
    """
    repository = ProductRepository(session_factory)
    embedding_service = create_embedding_service(llm_settings)
    client = PolzaClient(
        api_key=llm_settings.LLM_API_KEY,
        base_url=llm_settings.LLM_BASE_URL,
        model=llm_settings.LLM_MODEL,
        timeout=llm_settings.LLM_TIMEOUT_SECONDS,
    )
    return ProductService(repository, embedding_service, client)
