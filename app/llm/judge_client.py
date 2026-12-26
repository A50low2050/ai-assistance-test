"""Клиент LLM-судьи для оценки качества генерации ответов."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Final, TypedDict, cast

from openai import APIConnectionError, APIError, APITimeoutError, AsyncOpenAI, RateLimitError
from openai.types.chat import ChatCompletionMessageParam

from app.llm.errors import LLMRateLimited, LLMTimeout, LLMUnavailable

DEFAULT_MODEL: Final = "qwen/qwen4-35b-a3b"

_JUDGE_SYSTEM_PROMPT: Final = (
    "Ты — строгий LLM-судья. Для каждого элемента списка даны вопрос, сгенерированный "
    "ответ и эталонный ответ. Оцени две метрики от 0.0 до 1.0: relevance — насколько "
    "сгенерированный ответ релевантен вопросу; factual_correctness — насколько ответ "
    "фактически точен относительно эталона. Верни ТОЛЬКО JSON-массив объектов "
    '{"relevance": число, "factual_correctness": число} в том же порядке, что и элементы.'
)


class JudgeScore(TypedDict):
    """Оценка LLM-судьи для одного ответа."""

    relevance: float
    factual_correctness: float


class JudgeClient:
    """Клиент LLM-судьи через OpenAI-совместимый API."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = DEFAULT_MODEL,
        timeout: float = 120.0,
    ) -> None:
        """Создаёт клиент судьи.

        Args:
            api_key: Ключ API.
            base_url: Базовый URL OpenAI-совместимого API.
            model: Идентификатор модели-судьи.
            timeout: Таймаут одного запроса, секунды.
        """
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=0,
        )
        self._model = model

    async def judge_batch(self, items: Sequence[dict[str, str]]) -> list[JudgeScore]:
        """Оценивает несколько ответов одним запросом к API.

        Args:
            items: Список элементов с ключами ``question``, ``answer``, ``reference``.

        Returns:
            Список оценок в том же порядке, что и входные элементы.

        Raises:
            LLMRateLimited: Если превышен лимит запросов.
            LLMTimeout: Если запрос завершился по таймауту.
            LLMUnavailable: Если LLM-судья недоступен или вернул некорректный ответ.
        """
        payload = json.dumps(list(items), ensure_ascii=False)
        messages = [
            {"role": "system", "content": _JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": payload},
        ]
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=cast(list[ChatCompletionMessageParam], messages),
            )
        except RateLimitError as exc:
            raise LLMRateLimited("Превышен лимит запросов к LLM-судье") from exc
        except APITimeoutError as exc:
            raise LLMTimeout("Таймаут запроса к LLM-судье") from exc
        except APIConnectionError as exc:
            raise LLMUnavailable(f"LLM-судья недоступен: {exc}") from exc
        except APIError as exc:
            raise LLMUnavailable(f"Ошибка LLM-судьи: {exc}") from exc

        content = response.choices[0].message.content
        if content is None:
            raise LLMUnavailable("LLM-судья вернул пустой ответ")
        return self._parse_scores(content)

    @staticmethod
    def _parse_scores(content: str) -> list[JudgeScore]:
        """Разбирает JSON-ответ судьи в список оценок.

        Args:
            content: Текст ответа модели.

        Returns:
            Список оценок.

        Raises:
            LLMUnavailable: Если ответ не удалось разобрать как JSON.
        """
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
        try:
            raw = cast(list[dict[str, float]], json.loads(cleaned))
        except json.JSONDecodeError as exc:
            raise LLMUnavailable(f"Некорректный JSON от LLM-судьи: {cleaned[:200]}") from exc
        return [
            {
                "relevance": float(item["relevance"]),
                "factual_correctness": float(item["factual_correctness"]),
            }
            for item in raw
        ]
