"""Кастомные исключения и асинхронный контекстный менеджер обработки сетевых ошибок."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Final

import aiohttp
import httpx
from tenacity import (
    AsyncRetrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

DEFAULT_RETRIES: Final = 3
DEFAULT_BACKOFF_MIN_SECONDS: Final = 0.5
DEFAULT_BACKOFF_MAX_SECONDS: Final = 5.0

NETWORK_ERROR_TYPES: Final[tuple[type[BaseException], ...]] = (
    aiohttp.ClientConnectionError,
    aiohttp.ClientPayloadError,
    TimeoutError,
    httpx.TimeoutException,
)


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


async def _fetch_with_retries(
    url: str,
    session: aiohttp.ClientSession,
    *,
    retries: int,
    backoff_min: float,
    backoff_max: float,
) -> str:
    """Выполняет GET-запрос, повторяя его при временных сетевых ошибках.

    Args:
        url: Адрес запроса.
        session: Открытая aiohttp-сессия.
        retries: Максимальное количество попыток (включая первую).
        backoff_min: Минимальная задержка между попытками, секунды.
        backoff_max: Максимальная задержка между попытками, секунды.

    Returns:
        Текст HTML-ответа.

    Raises:
        ParserHTTPError: Если сервер вернул HTTP-статус, отличный от 2xx.
        ParserConnectionError: Если соединение не удалось после всех попыток.
        ParserTimeoutError: Если запрос завершался по таймауту после всех попыток.
    """
    retrying = AsyncRetrying(
        stop=stop_after_attempt(retries),
        wait=wait_exponential(multiplier=backoff_min, max=backoff_max),
        retry=retry_if_exception_type(NETWORK_ERROR_TYPES),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    try:
        async for attempt in retrying:
            with attempt:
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
    *,
    retries: int = DEFAULT_RETRIES,
    backoff_min: float = DEFAULT_BACKOFF_MIN_SECONDS,
    backoff_max: float = DEFAULT_BACKOFF_MAX_SECONDS,
) -> AsyncIterator[str]:
    """Асинхронный контекстный менеджер перехвата сетевых ошибок с повторными попытками.

    При входе в контекст выполняет GET-запрос к ``url``, перехватывая временные
    сетевые ошибки (обрыв соединения, таймаут и их аналоги) и повторяя запрос
    с экспоненциальной паузой. После исчерпания лимита попыток ошибка
    преобразуется в :class:`ParserConnectionError` или :class:`ParserTimeoutError`.

    Args:
        url: Адрес запроса.
        session: Открытая aiohttp-сессия.
        retries: Максимальное количество попыток (включая первую).
        backoff_min: Минимальная задержка между попытками, секунды.
        backoff_max: Максимальная задержка между попытками, секунды.

    Yields:
        Текст HTML-ответа.

    Raises:
        ParserHTTPError: Если сервер вернул HTTP-статус, отличный от 2xx.
        ParserConnectionError: Если соединение не удалось после всех попыток.
        ParserTimeoutError: Если запрос завершался по таймауту после всех попыток.
    """
    html = await _fetch_with_retries(
        url=url,
        session=session,
        retries=retries,
        backoff_min=backoff_min,
        backoff_max=backoff_max,
    )
    yield html
