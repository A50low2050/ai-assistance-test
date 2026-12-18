"""Тесты контекстного менеджера обработки сетевых ошибок."""

from __future__ import annotations

from typing import cast

import aiohttp
import pytest

from parser.exceptions import ParserConnectionError, ParserTimeoutError, network_error_guard


class _FakeResponse:
    """Минимальная имитация ``aiohttp.ClientResponse``."""

    status: int = 200
    reason: str = "OK"

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def text(self) -> str:
        return "<html></html>"


class _FlakySession:
    """Сессия, которая заданное число раз падает при установлении соединения."""

    def __init__(self, fail_times: int) -> None:
        self._fail_times = fail_times
        self.calls = 0

    def get(self, url: str) -> _FakeResponse:
        self.calls += 1
        if self.calls <= self._fail_times:
            raise aiohttp.ClientConnectionError("connection failed")
        return _FakeResponse()


class _TimeoutSession:
    """Сессия, которая всегда завершается таймаутом."""

    def get(self, url: str) -> _FakeResponse:
        raise TimeoutError()


async def test_network_error_guard_retries_then_succeeds() -> None:
    session = _FlakySession(fail_times=1)

    async with network_error_guard(
        "http://example.test",
        cast(aiohttp.ClientSession, session),
        retries=3,
        backoff_min=0.001,
    ) as html:
        assert html == "<html></html>"

    assert session.calls == 2


async def test_network_error_guard_raises_connection_error() -> None:
    session = _FlakySession(fail_times=10)

    with pytest.raises(ParserConnectionError):
        async with network_error_guard(
            "http://example.test",
            cast(aiohttp.ClientSession, session),
            retries=2,
            backoff_min=0.001,
        ):
            pass

    assert session.calls == 2


async def test_network_error_guard_raises_timeout_error() -> None:
    session = _TimeoutSession()

    with pytest.raises(ParserTimeoutError):
        async with network_error_guard(
            "http://example.test",
            cast(aiohttp.ClientSession, session),
            retries=2,
            backoff_min=0.001,
        ):
            pass
