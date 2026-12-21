"""Сервис генерации ответов с помощью LLM."""

from __future__ import annotations

from collections.abc import Sequence

from app.llm.polza_client import PolzaClient
from app.llm.prompts import build_messages


class GenerationService:
    """Сервис генерации ответов на основе контекста."""

    def __init__(self, client: PolzaClient) -> None:
        """Создаёт сервис.

        Args:
            client: Клиент LLM.
        """
        self._client = client

    async def generate(self, query: str, context: Sequence[str]) -> str:
        """Генерирует ответ модели.

        Args:
            query: Вопрос пользователя.
            context: Список строк контекста.

        Returns:
            Текст ответа модели.
        """
        messages = build_messages(query, context)
        return await self._client.generate(messages)
