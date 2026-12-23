"""Сервис товаров: поиск по контексту и генерация ответов."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.base import EmbeddingService
from app.llm.polza_client import PolzaClient
from app.llm.prompts import build_messages
from app.repositories.base import ProductRepository
from app.schemas.products import ProductResponse


class ProductService:
    """Бизнес-логика работы с товарами: поиск и генерация."""

    def __init__(
        self,
        repository: ProductRepository,
        embedding_service: EmbeddingService,
        llm_client: PolzaClient,
    ) -> None:
        """Создаёт сервис.

        Args:
            repository: Репозиторий товаров.
            embedding_service: Сервис эмбеддингов.
            llm_client: Клиент LLM для генерации.
        """
        self._repository = repository
        self._embedding_service = embedding_service
        self._llm_client = llm_client

    async def search(
        self,
        session: AsyncSession,
        query: str,
        limit: int = 3,
    ) -> list[ProductResponse]:
        """Ищет товары, релевантные запросу.

        Args:
            session: Асинхронная сессия БД.
            query: Поисковый запрос.
            limit: Максимальное число результатов.

        Returns:
            Список DTO товаров.
        """
        vectors = await self._embedding_service.embed_texts([query])
        products = await self._repository.search_similar(session, vectors[0], limit)
        return [ProductResponse.model_validate(product) for product in products]

    async def generate(self, session: AsyncSession, query: str) -> str:
        """Генерирует ответ модели, используя найденный контекст.

        Args:
            session: Асинхронная сессия БД.
            query: Вопрос пользователя.

        Returns:
            Текст ответа модели.
        """
        items = await self.search(session, query)
        context_texts = [self._format_item(item) for item in items]
        messages = build_messages(query, context_texts)
        return await self._llm_client.generate(messages)

    @staticmethod
    def _format_item(item: ProductResponse) -> str:
        """Преобразует товар в текстовую строку контекста.

        Args:
            item: DTO товара.

        Returns:
            Текстовое описание товара.
        """
        parts = [f"Название: {item.name}"]
        if item.description:
            parts.append(f"Описание: {item.description}")
        if item.price is not None:
            parts.append(f"Цена: {item.price}")
        if item.characteristics:
            chars = ", ".join(f"{key}: {value}" for key, value in item.characteristics.items())
            parts.append(f"Характеристики: {chars}")
        return "\n".join(parts)
