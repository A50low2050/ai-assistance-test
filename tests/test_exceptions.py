"""Тесты контекстного менеджера получения страницы."""

from __future__ import annotations

from typing import cast

import aiohttp
import pytest

from parser.exceptions import (
    ParserConnectionError,
    ParserHTTPError,
    ParserTimeoutError,
    network_error_guard,
)


class _FakeResponse:
    """Минимальная имитация ``aiohttp.ClientResponse``."""

    def __init__(self, status: int = 200, reason: str = "OK") -> None:
        self.status = status
        self.reason = reason

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def text(self) -> str:
        return "<html></html>"


class _FlakySession:
    """Сессия, которая падает при установлении соединения."""

    def get(self, url: str) -> _FakeResponse:
        raise aiohttp.ClientConnectionError("connection failed")


class _TimeoutSession:
    """Сессия, которая всегда завершается таймаутом."""

    def get(self, url: str) -> _FakeResponse:
        raise TimeoutError()


class _StatusSession:
    """Сессия, которая возвращает заданный HTTP-статус."""

    def __init__(self, status: int, reason: str = "OK") -> None:
        self._status = status
        self._reason = reason
        self.calls = 0

    def get(self, url: str) -> _FakeResponse:
        self.calls += 1
        return _FakeResponse(status=self._status, reason=self._reason)


async def test_network_error_guard_returns_html() -> None:
    session = _StatusSession(status=200)

    async with network_error_guard(
        "http://example.test", cast(aiohttp.ClientSession, session)
    ) as html:
        assert html == "<html></html>"


async def test_network_error_guard_raises_connection_error() -> None:
    session = _FlakySession()

    with pytest.raises(ParserConnectionError):
        async with network_error_guard("http://example.test", cast(aiohttp.ClientSession, session)):
            pass


async def test_network_error_guard_raises_timeout_error() -> None:
    session = _TimeoutSession()

    with pytest.raises(ParserTimeoutError):
        async with network_error_guard("http://example.test", cast(aiohttp.ClientSession, session)):
            pass


async def test_network_error_guard_raises_http_error_without_retry() -> None:
    session = _StatusSession(status=503, reason="Service Unavailable")

    with pytest.raises(ParserHTTPError):
        async with network_error_guard("http://example.test", cast(aiohttp.ClientSession, session)):
            pass

    assert session.calls == 1
