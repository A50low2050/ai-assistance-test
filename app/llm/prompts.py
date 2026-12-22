"""Промпты для генерации ответов."""

from __future__ import annotations

from collections.abc import Sequence

SYSTEM_PROMPT: str = (
    "Ты — помощник интернет-магазина товаров косметики. Отвечай на вопросы пользователя, "
    "опираясь только на предоставленный контекст. Если контекста недостаточно, "
    "честно сообщи об этом."
)


def build_messages(query: str, context: Sequence[str]) -> list[dict[str, str]]:
    """Формирует сообщения для чат-модели.

    Args:
        query: Вопрос пользователя.
        context: Список строк контекста.

    Returns:
        Список сообщений в формате OpenAI.
    """
    parts: list[str] = []
    if context:
        parts.append("Контекст:\n" + "\n".join(f"- {item}" for item in context))
    parts.append(f"Вопрос: {query}")
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n\n".join(parts)},
    ]
