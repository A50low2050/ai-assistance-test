"""Доменные ошибки LLM-слоя."""

from __future__ import annotations


class LLMError(Exception):
    """Базовый класс ошибок LLM."""


class LLMUnavailable(LLMError):
    """LLM недоступен."""


class LLMTimeout(LLMError):
    """Превышен таймаут запроса к LLM."""


class LLMRateLimited(LLMError):
    """Превышен лимит запросов к LLM."""
