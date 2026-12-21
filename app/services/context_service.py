"""Сервис получения контекста из базы данных."""

from __future__ import annotations

from app.llm.base import EmbeddingService
from app.schemas.products import ProductResponse
from app.services.products import ProductService


class ContextService:
    """Сервис получения контекста по поисковому запросу."""

    def __init__(
        self, product_service: ProductService, embedding_service: EmbeddingService
    ) -> None:
        """Создаёт сервис.

        Args:
            product_service: Сервис товаров.
            embedding_service: Сервис эмбеддингов.
        """
        self._product_service = product_service
        self._embedding_service = embedding_service

    async def get_context(self, query: str, limit: int = 5) -> list[ProductResponse]:
        """Возвращает список товаров, релевантных запросу.

        Args:
            query: Поисковый запрос.
            limit: Максимальное число товаров в контексте.

        Returns:
            Список DTO товаров.
        """
        vectors = await self._embedding_service.embed_texts([query])
        return await self._product_service.search_similar(vectors[0], limit)
