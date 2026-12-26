"""Тесты клиента LLM-судьи с моками AsyncOpenAI."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openai import RateLimitError

from app.llm.errors import LLMRateLimited
from app.llm.judge_client import JudgeClient


def _make_client() -> tuple[JudgeClient, MagicMock]:
    fake_client = MagicMock()
    with patch("app.llm.judge_client.AsyncOpenAI", return_value=fake_client):
        client = JudgeClient("key", "https://example.test/v1")
    return client, fake_client


def _response_with(content: str) -> MagicMock:
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content=content))]
    return response


async def test_judge_batch_parses_scores() -> None:
    client, fake = _make_client()
    fake.chat.completions.create = AsyncMock(
        return_value=_response_with('[{"relevance": 0.8, "factual_correctness": 0.9}]')
    )

    scores = await client.judge_batch(
        [{"question": "вопрос", "answer": "ответ", "reference": "эталон"}]
    )

    assert scores == [{"relevance": 0.8, "factual_correctness": 0.9}]
    fake.chat.completions.create.assert_awaited_once()


async def test_judge_batch_maps_rate_limit() -> None:
    client, fake = _make_client()
    fake.chat.completions.create = AsyncMock(
        side_effect=RateLimitError("limit", response=MagicMock(), body=None)
    )

    with pytest.raises(LLMRateLimited):
        await client.judge_batch([{"question": "вопрос", "answer": "ответ", "reference": "эталон"}])
