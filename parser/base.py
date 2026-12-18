"""Абстрактный базовый класс парсеров каталогов товаров."""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from types import TracebackType
from typing import Final, Self

from llm.base import EmbeddingService
from logger import setup_logger
from parser.exceptions import DEFAULT_RETRIES, ParserError, ParserHTTPError
from parser.schemas import ProductSchema
from parser.utils import (
    DEFAULT_SEMAPHORE_LIMIT,
    DEFAULT_TIMEOUT_SECONDS,
    Fetcher,
    measure_time,
)
from products.base import ProductRepository

DEFAULT_BATCH_SIZE: Final = 20


class BaseParser(ABC):
    """Абстрактный базовый класс асинхронного парсера каталога.

    Реализует шаблонный метод :meth:`run`, скрывая общий конвейер
    «сбор URL → параллельная загрузка → парсинг → валидация». Конкретным
    парсерам достаточно реализовать :meth:`collect_product_urls` и
    :meth:`parse_product_page`.
    """

    def __init__(
        self,
        base_url: str,
        *,
        semaphore_limit: int = DEFAULT_SEMAPHORE_LIMIT,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        retries: int = DEFAULT_RETRIES,
        headers: dict[str, str] | None = None,
        repository: ProductRepository | None = None,
        embedding_service: EmbeddingService | None = None,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        """Создаёт парсер с общим HTTP-клиентом и семафором.

        Args:
            base_url: Базовый URL каталога.
            semaphore_limit: Максимальное число одновременных запросов.
            timeout: Таймаут одного запроса, секунды.
            retries: Число повторных попыток при временной сетевой ошибке.
            headers: Дополнительные HTTP-заголовки.
            repository: Репозиторий для пакетного сохранения в БД.
            embedding_service: Сервис генерации эмбеддингов.
            batch_size: Размер батча для пакетной вставки.
        """
        self.base_url = base_url
        self.broken_links: list[str] = []
        self.logger = setup_logger(self.__class__.__name__)
        self._fetcher = Fetcher(
            semaphore_limit=semaphore_limit,
            timeout=timeout,
            retries=retries,
            headers=headers,
        )
        self.repository = repository
        self.embedding_service = embedding_service
        self.batch_size = batch_size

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
    async def collect_product_urls(self) -> list[str]:
        """Собирает URL-адреса карточек товаров.

        Returns:
            Список абсолютных URL карточек товаров.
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
        """Запускает конвейер: сбор URL, параллельный парсинг, возврат результатов.

        Returns:
            Список успешно распарсенных и валидированных товаров.
        """
        urls = await self.collect_product_urls()
        self.logger.info("Найдено карточек товаров: %d", len(urls))
        self.broken_links.clear()
        products: list[ProductSchema] = []
        batch: list[ProductSchema] = []
        async with asyncio.TaskGroup() as task_group:
            tasks = [task_group.create_task(self._process_product(url)) for url in urls]
        for task in tasks:
            product = task.result()
            if product is None:
                continue
            products.append(product)
            batch.append(product)
            if len(batch) >= self.batch_size:
                await self._flush_batch(batch)
                batch = []
        if batch:
            await self._flush_batch(batch)
        self.logger.info("Успешно обработано %d из %d", len(products), len(urls))
        return products

    async def _flush_batch(self, products: list[ProductSchema]) -> None:
        """Обогащает батч эмбеддингами и сохраняет его в базу данных.

        Args:
            products: Батч товаров.
        """
        if self.repository is None:
            return
        if self.embedding_service is None:
            raise ValueError("Для сохранения в БД требуется сервис эмбеддингов")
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
            else:
                self.logger.error("Пропуск товара %s: %s", url, exc)
            return None
        except ParserError as exc:
            self.logger.error("Пропуск товара %s: %s", url, exc)
            return None
        except Exception:
            self.logger.exception("Непредвиденная ошибка при обработке %s", url)
            return None
