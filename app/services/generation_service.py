"""Сервис генерации ответов с помощью LLM."""

from __future__ import annotations

from app.llm.polza_client import PolzaClient
from app.llm.prompts import build_messages
from app.schemas.products import ProductResponse
from app.services.context_service import ContextService


class GenerationService:
    """Сервис генерации ответов на основе контекста из БД."""

    def __init__(self, context_service: ContextService, client: PolzaClient) -> None:
        """Создаёт сервис.

        Args:
            context_service: Сервис получения контекста.
            client: Клиент LLM.
        """
        self._context_service = context_service
        self._client = client

    async def generate(self, query: str) -> str:
        """Генерирует ответ модели, используя контекст из базы данных.

        Args:
            query: Вопрос пользователя.

        Returns:
            Текст ответа модели.
        """
        items = await self._context_service.get_context(query)
        context_texts = [self._format_item(item) for item in items]
        messages = build_messages(query, context_texts)
        return await self._client.generate(messages)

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
