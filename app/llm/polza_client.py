"""Асинхронный клиент OpenAI-совместимого API Polza."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final, cast

from openai import APIConnectionError, APIError, APITimeoutError, AsyncOpenAI, RateLimitError
from openai.types.chat import ChatCompletionMessageParam

from app.llm.errors import LLMRateLimited, LLMTimeout, LLMUnavailable

DEFAULT_MODEL: Final = "qwen/qwen3.5-9b"


class PolzaClient:
    """Клиент генерации ответов через OpenAI-совместимый API."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = DEFAULT_MODEL,
        timeout: float = 60.0,
    ) -> None:
        """Создаёт клиент.

        Args:
            api_key: Ключ API.
            base_url: Базовый URL OpenAI-совместимого API.
            model: Идентификатор модели.
            timeout: Таймаут одного запроса, секунды.
        """
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=0,
        )
        self._model = model

    async def generate(self, messages: Sequence[dict[str, str]]) -> str:
        """Генерирует ответ модели на список сообщений.

        Args:
            messages: Список сообщений в формате OpenAI.

        Returns:
            Текст ответа модели.

        Raises:
            LLMRateLimited: Если превышен лимит запросов.
            LLMTimeout: Если запрос завершился по таймауту.
            LLMUnavailable: Если сервис LLM недоступен.
        """
        message_params = cast(list[ChatCompletionMessageParam], list(messages))
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=message_params,
            )
        except RateLimitError as exc:
            raise LLMRateLimited("Превышен лимит запросов к LLM") from exc
        except APITimeoutError as exc:
            raise LLMTimeout("Таймаут запроса к LLM") from exc
        except APIConnectionError as exc:
            raise LLMUnavailable(f"LLM недоступен: {exc}") from exc
        except APIError as exc:
            raise LLMUnavailable(f"Ошибка LLM: {exc}") from exc

        content = response.choices[0].message.content
        if content is None:
            raise LLMUnavailable("LLM вернул пустой ответ")
        return content
