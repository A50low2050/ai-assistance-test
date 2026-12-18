"""Утилиты: HTTP-клиент с семафором, нормализация значений, декоратор замера времени."""

from __future__ import annotations

import asyncio
import functools
import json
import re
import time
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from types import TracebackType
from typing import TYPE_CHECKING, Final, Self

import aiohttp

from logger import setup_logger
from parser.exceptions import DEFAULT_RETRIES, network_error_guard

if TYPE_CHECKING:
    from parser.schemas import ProductSchema

DEFAULT_TIMEOUT_SECONDS: Final = 20.0
DEFAULT_SEMAPHORE_LIMIT: Final = 5
DEFAULT_USER_AGENT: Final = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
DEFAULT_HEADERS: Final = {
    "User-Agent": DEFAULT_USER_AGENT,
    "Accept-Language": "ru-RU,ru;q=0.9",
    "Accept": "text/html,application/xhtml+xml",
}

_PRICE_ON_REQUEST_KEYWORDS: Final = ("узнать цену", "по запросу", "под заказ")
_STOCK_PLENTY_KEYWORDS: Final = ("много", "достаточно", "в наличии", "есть в наличии")
_STOCK_OUT_KEYWORDS: Final = ("нет в наличии", "отсутствует", "под заказ", "нет")

_NUMBER_PATTERN = re.compile(r"\d[\d\s.,]*")

_TIMING_LOGGER = setup_logger("parser.timing")


def measure_time[**P, R](func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
    """Декоратор, замеряющий время выполнения асинхронной функции.

    Args:
        func: Асинхронная функция, время выполнения которой замеряется.

    Returns:
        Обёрнутая функция с прежней сигнатурой и возвращаемым значением.
    """

    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        started_at = time.perf_counter()
        try:
            return await func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - started_at
            _TIMING_LOGGER.info("Функция %s отработала за %.3f секунд", func.__qualname__, elapsed)

    return wrapper


def clean_text(value: str | None) -> str:
    """Нормализует текст: убирает лишние и неразрывные пробелы.

    Args:
        value: Исходная строка (может быть ``None``).

    Returns:
        Строка с одиночными пробелами либо пустая строка.
    """
    if not value:
        return ""
    return " ".join(value.replace("\xa0", " ").split())


def clean_multiline(value: str | None) -> str:
    """Нормализует многострочный текст, сохраняя переносы строк.

    Args:
        value: Исходная строка (может быть ``None``).

    Returns:
        Текст, в котором каждая строка очищена от лишних пробелов.
    """
    if not value:
        return ""
    lines = (line.strip() for line in value.replace("\xa0", " ").splitlines())
    return "\n".join(line for line in lines if line)


def parse_price(raw: str | None) -> float | str | None:
    """Преобразует сырое значение цены в число либо строку «Узнать цену».

    Args:
        raw: Строка с ценой, например ``"670 руб."`` или ``"Узнать цену"``.

    Returns:
        Число, строка ``"Узнать цену"`` для цены по запросу, либо ``None``.
    """
    value = clean_text(raw)
    if not value:
        return None
    lowered = value.lower()
    if any(keyword in lowered for keyword in _PRICE_ON_REQUEST_KEYWORDS):
        return "Узнать цену"
    match = _NUMBER_PATTERN.search(value)
    if match is None:
        return value
    digits = match.group(0).replace(" ", "").replace("\xa0", "").replace(",", ".")
    try:
        return float(digits)
    except ValueError:
        return value


def parse_stock(raw: str | None) -> str | float | None:
    """Преобразует сырое значение остатка в число либо строку-индикатор.

    Args:
        raw: Строка с остатком, например ``"3 шт."``, ``"Много"``, ``"12"``.

    Returns:
        Число для чисто числового значения, ``"Много"``/``"Нет"`` для
        словесных индикаторов, либо исходную строку (например, ``"3 шт."``).
    """
    value = clean_text(raw)
    if not value:
        return None
    lowered = value.lower()
    if any(keyword in lowered for keyword in _STOCK_OUT_KEYWORDS):
        return "Нет"
    if any(keyword in lowered for keyword in _STOCK_PLENTY_KEYWORDS):
        return "Много"
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return value


class Fetcher:
    """Асинхронный HTTP-клиент с семафором и повторными попытками.

    Объединяет получение HTML (ответственность за сетевой ввод-вывод),
    ограничение числа одновременных запросов через :class:`asyncio.Semaphore`
    и перехват сетевых ошибок через :func:`network_error_guard`.
    """

    def __init__(
        self,
        *,
        semaphore_limit: int = DEFAULT_SEMAPHORE_LIMIT,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        retries: int = DEFAULT_RETRIES,
        headers: dict[str, str] | None = None,
    ) -> None:
        """Создаёт HTTP-клиент.

        Args:
            semaphore_limit: Максимальное число одновременных запросов.
            timeout: Общий таймаут одного запроса, секунды.
            retries: Число повторных попыток при временной сетевой ошибке.
            headers: Заголовки запросов; по умолчанию — браузерный User-Agent.
        """
        self._semaphore = asyncio.Semaphore(semaphore_limit)
        self._timeout = timeout
        self._retries = retries
        self._headers = headers if headers is not None else dict(DEFAULT_HEADERS)
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> Self:
        """Открывает HTTP-сессию.

        Returns:
            Текущий экземпляр :class:`Fetcher`.
        """
        self._session = aiohttp.ClientSession(
            headers=self._headers,
            timeout=aiohttp.ClientTimeout(total=self._timeout),
        )
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Закрывает HTTP-сессию."""
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def fetch(self, url: str) -> str:
        """Получает HTML-страницу по URL.

        Args:
            url: Адрес страницы.

        Returns:
            Текст HTML-страницы.

        Raises:
            RuntimeError: Если сессия не открыта (не используется ``async with``).
            ParserHTTPError: Если сервер вернул HTTP-статус, отличный от 2xx.
            ParserConnectionError: Если не удалось установить соединение.
            ParserTimeoutError: Если запрос завершился по таймауту.
        """
        if self._session is None:
            raise RuntimeError("Fetcher не инициализирован: используйте")
        async with (
            self._semaphore,
            network_error_guard(url, self._session, retries=self._retries) as html,
        ):
            return html


def save_products(products: Sequence[ProductSchema], path: Path) -> None:
    """Сохраняет список товаров в JSON-файл.

    Args:
        products: Список объектов с методом ``model_dump``.
        path: Путь к выходному файлу.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [product.model_dump(exclude={"embedding"}) for product in products]
    with path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)


def save_broken_links(links: Sequence[str], path: Path) -> None:
    """Сохраняет список битых ссылок в JSON-файл.

    Args:
        links: Список URL битых ссылок.
        path: Путь к выходному файлу.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(list(links), file, ensure_ascii=False, indent=2)
