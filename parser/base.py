"""Абстрактный базовый класс парсеров каталогов товаров."""

from __future__ import annotations

import asyncio
import random
import time
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from types import TracebackType
from typing import Final, Self

from app.core.logger import setup_logger
from app.llm.base import EmbeddingService
from app.repositories.base import ProductRepository
from app.schemas.products import ProductSchema
from parser.exceptions import RATE_LIMIT_HTTP_STATUSES, ParserError, ParserHTTPError
from parser.utils import (
    DEFAULT_SEMAPHORE_LIMIT,
    DEFAULT_TIMEOUT_SECONDS,
    Fetcher,
    measure_time,
)

MIN_PAGE_SLEEP_SECONDS: Final = 1.5
MAX_PAGE_SLEEP_SECONDS: Final = 3.5


class BaseParser(ABC):
    """Абстрактный базовый класс асинхронного парсера каталога.

    Реализует шаблонный метод :meth:`run`, обрабатывающий каталог по одной
    странице за раз: парсинг товаров, отсев уже сохранённых по артикулу,
    пакетная запись в БД и случайная пауза между страницами.
    """

    def __init__(
        self,
        base_url: str,
        *,
        semaphore_limit: int = DEFAULT_SEMAPHORE_LIMIT,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        headers: dict[str, str] | None = None,
        repository: ProductRepository | None = None,
        embedding_service: EmbeddingService | None = None,
        min_page_sleep: float = MIN_PAGE_SLEEP_SECONDS,
        max_page_sleep: float = MAX_PAGE_SLEEP_SECONDS,
    ) -> None:
        """Создаёт парсер с общим HTTP-клиентом и семафором.

        Args:
            base_url: Базовый URL каталога.
            semaphore_limit: Максимальное число одновременных запросов.
            timeout: Таймаут одного запроса, секунды.
            headers: Дополнительные HTTP-заголовки.
            repository: Репозиторий для пакетного сохранения в БД.
            embedding_service: Сервис генерации эмбеддингов.
            min_page_sleep: Минимальная пауза между страницами, секунды.
            max_page_sleep: Максимальная пауза между страницами, секунды.
        """
        self.base_url = base_url
        self.broken_links: list[str] = []
        self.rate_limited_links: list[str] = []
        self.logger = setup_logger(self.__class__.__name__)
        self._fetcher = Fetcher(
            semaphore_limit=semaphore_limit,
            timeout=timeout,
            headers=headers,
        )
        self.repository = repository
        self.embedding_service = embedding_service
        self.min_page_sleep = min_page_sleep
        self.max_page_sleep = max_page_sleep

    async def __aenter__(self) -> Self:
        """Открывает HTTP-сессию.

        Returns:
            Текущий экземпляр парсера.
        """
        await self._fetcher.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Закрывает HTTP-сессию."""
        await self._fetcher.__aexit__(exc_type, exc_val, exc_tb)

    @abstractmethod
    def iter_page_product_urls(self) -> AsyncIterator[list[str]]:
        """Возвращает URL карточек товаров по одной странице каталога за раз.

        Yields:
            Список абсолютных URL карточек товаров на очередной странице.
        """

    @abstractmethod
    async def parse_product_page(self, html: str, url: str) -> ProductSchema:
        """Разбирает HTML карточки товара в валидированную схему.

        Args:
            html: HTML-разметка карточки товара.
            url: URL карточки (для контекста в сообщениях об ошибках).

        Returns:
            Валидированная схема товара.
        """

    @measure_time
    async def run(self) -> list[ProductSchema]:
        """Обрабатывает каталог постранично и сохраняет прогресс после каждой страницы.

        Returns:
            Список успешно распарсенных и валидированных товаров.
        """
        self.broken_links.clear()
        self.rate_limited_links.clear()
        products: list[ProductSchema] = []

        async for page_urls in self.iter_page_product_urls():
            page_products = await self._process_page(page_urls)
            products.extend(page_products)
            pause = random.uniform(self.min_page_sleep, self.max_page_sleep)
            self.logger.info("Пауза между страницами: %.2f сек", pause)
            await asyncio.sleep(pause)

        self.logger.info("Собрано товаров: %d", len(products))
        return products

    async def _process_page(self, urls: list[str]) -> list[ProductSchema]:
        """Обрабатывает товары одной страницы: парсинг, отсев, запись.

        Args:
            urls: Список URL карточек товаров на странице.

        Returns:
            Список новых товаров, сохранённых в базе данных.
        """
        parsed: list[ProductSchema] = []
        async with asyncio.TaskGroup() as task_group:
            tasks = [task_group.create_task(self._process_product(url)) for url in urls]
        for task in tasks:
            product = task.result()
            if product is not None:
                parsed.append(product)

        new_products = await self._filter_existing(parsed)
        await self._flush_batch(new_products)
        return new_products

    async def _filter_existing(self, products: list[ProductSchema]) -> list[ProductSchema]:
        """Отфильтровывает товары, уже сохранённые в БД по артикулу.

        Args:
            products: Распарсенные товары.

        Returns:
            Список товаров, которых ещё нет в базе данных.
        """
        if self.repository is None or not products:
            return products
        skus = [product.sku for product in products if product.sku is not None]
        if not skus:
            return products
        existing = await self.repository.find_existing_skus(skus)
        return [product for product in products if product.sku not in existing]

    async def _process_product(self, url: str) -> ProductSchema | None:
        """Обрабатывает один товар и изолирует его ошибки от остальных.

        При любой ошибке товар пропускается (возвращается ``None``), а работа
        парсера в целом не прерывается.

        Args:
            url: URL карточки товара.

        Returns:
            Валидированная схема товара либо ``None`` при пропуске.
        """
        try:
            html = await self._fetcher.fetch(url)
            return await self.parse_product_page(html, url)
        except ParserHTTPError as exc:
            if exc.status == 404:
                self.broken_links.append(url)
                self.logger.warning("Битая ссылка (404): %s", url)
            elif exc.status in RATE_LIMIT_HTTP_STATUSES:
                self.rate_limited_links.append(url)
                self.logger.warning("Сервер ограничил запрос (%d): %s", exc.status, url)
            else:
                self.logger.error("Пропуск товара %s: %s", url, exc)
            return None
        except ParserError as exc:
            self.logger.error("Пропуск товара %s: %s", url, exc)
            return None
        except Exception:
            self.logger.exception("Непредвиденная ошибка при обработке %s", url)
            return None

    async def _flush_batch(self, products: list[ProductSchema]) -> None:
        """Обогащает товары эмбеддингами и сохраняет их в базу данных.

        Args:
            products: Список товаров.
        """
        if self.repository is None:
            return
        if self.embedding_service is None:
            raise ValueError("Для сохранения в БД требуется сервис эмбеддингов")
        if not products:
            return
        self.logger.info("Начало пакетной вставки: %d товаров", len(products))
        started_at = time.perf_counter()
        try:
            embedding_started = time.perf_counter()
            enriched = await self.embedding_service.embed_products(products)
            embedding_elapsed = time.perf_counter() - embedding_started

            write_started = time.perf_counter()
            await self.repository.add_batch(enriched)
            write_elapsed = time.perf_counter() - write_started
        except Exception as exc:
            self.logger.exception("Ошибка пакетной вставки (%d товаров): %s", len(products), exc)
            return
        total_elapsed = time.perf_counter() - started_at
        self.logger.info(
            "Пакет из %d товаров сохранён: эмбеддинги %.3f с, запись в БД %.3f с, всего %.3f с",
            len(products),
            embedding_elapsed,
            write_elapsed,
            total_elapsed,
        )
