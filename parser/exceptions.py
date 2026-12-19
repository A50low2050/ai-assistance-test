"""Кастомные исключения и асинхронный контекстный менеджер получения страниц."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import aiohttp
import httpx

logger = logging.getLogger(__name__)

RATE_LIMIT_HTTP_STATUSES = frozenset({429, 503})


class ParserError(Exception):
    """Базовый класс всех исключений парсера."""


class ParserConnectionError(ParserError):
    """Ошибка установления соединения с целевым ресурсом."""


class ParserTimeoutError(ParserError):
    """Превышение таймаута при обращении к целевому ресурсу."""


class ParserHTTPError(ParserError):
    """Целевой ресурс вернул HTTP-статус, отличный от 2xx."""

    def __init__(self, url: str, status: int, reason: str) -> None:
        """Создаёт исключение HTTP-статуса.

        Args:
            url: Адрес запроса.
            status: Код HTTP-статуса.
            reason: Текстовое пояснение статуса.
        """
        self.url = url
        self.status = status
        self.reason = reason
        super().__init__(f"HTTP {status} {reason} при запросе {url}")


class ParserParseError(ParserError):
    """Ошибка разбора HTML-разметки."""


class ParserValidationError(ParserError):
    """Ошибка валидации собранных данных."""


async def _fetch(url: str, session: aiohttp.ClientSession) -> str:
    """Выполняет GET-запрос и возвращает текст ответа.

    Args:
        url: Адрес запроса.
        session: Открытая aiohttp-сессия.

    Returns:
        Текст HTML-ответа.

    Raises:
        ParserHTTPError: Если сервер вернул HTTP-статус, отличный от 2xx.
        ParserConnectionError: Если не удалось установить соединение.
        ParserTimeoutError: Если запрос завершился по таймауту.
    """
    try:
        async with session.get(url) as response:
            if response.status >= 400:
                raise ParserHTTPError(url, response.status, response.reason or "")
            return await response.text()
    except aiohttp.ClientError as exc:
        raise ParserConnectionError(f"Не удалось получить {url}: {exc}") from exc
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise ParserTimeoutError(f"Таймаут при запросе {url}: {exc}") from exc
    raise ParserConnectionError(f"Не удалось получить {url}")


@asynccontextmanager
async def network_error_guard(
    url: str,
    session: aiohttp.ClientSession,
) -> AsyncIterator[str]:
    """Асинхронный контекстный менеджер получения страницы без повторных попыток.

    При входе в контекст выполняет GET-запрос к ``url``. Сетевые ошибки
    преобразуются в :class:`ParserConnectionError` или :class:`ParserTimeoutError`,
    HTTP-статусы, отличные от 2xx, — в :class:`ParserHTTPError`.

    Args:
        url: Адрес запроса.
        session: Открытая aiohttp-сессия.

    Yields:
        Текст HTML-ответа.

    Raises:
        ParserHTTPError: Если сервер вернул HTTP-статус, отличный от 2xx.
        ParserConnectionError: Если не удалось установить соединение.
        ParserTimeoutError: Если запрос завершился по таймауту.
    """
    html = await _fetch(url, session)
    yield html
