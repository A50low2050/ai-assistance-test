"""Тесты клиента Polza с моками AsyncOpenAI."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openai import APIError, APITimeoutError, RateLimitError

from app.llm.errors import LLMRateLimited, LLMTimeout, LLMUnavailable
from app.llm.polza_client import PolzaClient


def _make_client() -> tuple[PolzaClient, MagicMock]:
    fake_client = MagicMock()
    with patch("app.llm.polza_client.AsyncOpenAI", return_value=fake_client):
        client = PolzaClient("key", "https://example.test/v1")
    return client, fake_client


async def test_generate_returns_content() -> None:
    client, fake = _make_client()
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content="ответ"))]
    fake.chat.completions.create = AsyncMock(return_value=response)

    answer = await client.generate([{"role": "user", "content": "привет"}])

    assert answer == "ответ"
    fake.chat.completions.create.assert_awaited_once()


async def test_generate_maps_rate_limit_error() -> None:
    client, fake = _make_client()
    fake.chat.completions.create = AsyncMock(
        side_effect=RateLimitError("limit", response=MagicMock(), body=None)
    )

    with pytest.raises(LLMRateLimited):
        await client.generate([{"role": "user", "content": "привет"}])


async def test_generate_maps_timeout_error() -> None:
    client, fake = _make_client()
    fake.chat.completions.create = AsyncMock(side_effect=APITimeoutError(MagicMock()))

    with pytest.raises(LLMTimeout):
        await client.generate([{"role": "user", "content": "привет"}])


async def test_generate_maps_unavailable_error() -> None:
    client, fake = _make_client()
    fake.chat.completions.create = AsyncMock(side_effect=APIError("boom", MagicMock(), body=None))

    with pytest.raises(LLMUnavailable):
        await client.generate([{"role": "user", "content": "привет"}])


async def test_generate_raises_on_empty_content() -> None:
    client, fake = _make_client()
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content=None))]
    fake.chat.completions.create = AsyncMock(return_value=response)

    with pytest.raises(LLMUnavailable):
        await client.generate([{"role": "user", "content": "привет"}])
