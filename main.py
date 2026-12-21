"""Точка входа: запуск асинхронного парсера каталога товаров.

Запуск: ``python -m main`` (из корня проекта) либо ``python main.py``.
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from typing import Final

from app.core.config import llm_settings
from app.core.logger import setup_logger
from app.database.db import init_db, session_factory
from app.llm.embeddings import create_embedding_service
from app.repositories.product_repository import ProductRepository
from app.schemas.products import ProductSchema
from parser.beauty_service import CATALOG_URL, BeautyServiceParser
from parser.utils import (
    DEFAULT_SEMAPHORE_LIMIT,
    DEFAULT_TIMEOUT_SECONDS,
    save_links,
    save_products,
)

logger = setup_logger("main")

DEFAULT_MAX_PAGES: Final = 1
DEFAULT_MAX_PRODUCTS: Final = 0
DEFAULT_OUTPUT: Final = "output/products.json"
BROKEN_LINKS_FILENAME: Final = "broken_links.json"
RATE_LIMITED_FILENAME: Final = "rate_limited.json"


def build_argument_parser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов командной строки.

    Returns:
        Настроенный экземпляр :class:`argparse.ArgumentParser`.
    """
    parser = argparse.ArgumentParser(
        description="Асинхронный парсер каталога товаров beautyservice.ru.",
    )
    parser.add_argument("--url", default=CATALOG_URL, help="URL каталога.")
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help="Максимум страниц каталога (0 — без ограничения).",
    )
    parser.add_argument(
        "--max-products",
        type=int,
        default=DEFAULT_MAX_PRODUCTS,
        help="Максимум товаров (0 — без ограничения).",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=DEFAULT_SEMAPHORE_LIMIT,
        help="Количество одновременных запросов к серверу.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="Таймаут одного запроса, секунды.",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help="Путь к выходному JSON-файлу.",
    )
    parser.add_argument(
        "--no-db",
        action="store_true",
        help="Не сохранять данные в базу данных (только JSON).",
    )
    return parser


async def run_parser(
    args: argparse.Namespace,
) -> tuple[list[ProductSchema], list[str], list[str]]:
    """Запускает парсер и возвращает товары, битые и ограниченные ссылки.

    Args:
        args: Параметры командной строки.

    Returns:
        Кортеж из товаров, битых ссылок (404) и ссылок с ограничением запросов (429/503).
    """
    repository = None
    embedding_service = None
    if not args.no_db:
        await init_db()
        repository = ProductRepository(session_factory)
        embedding_service = create_embedding_service(llm_settings)
    async with BeautyServiceParser(
        catalog_url=args.url,
        max_pages=args.max_pages or None,
        max_products=args.max_products or None,
        semaphore_limit=args.concurrency,
        timeout=args.timeout,
        repository=repository,
        embedding_service=embedding_service,
    ) as parser:
        products = await parser.run()
        return products, parser.broken_links, parser.rate_limited_links


def main() -> None:
    """Основная точка входа."""
    args = build_argument_parser().parse_args()
    products, broken_links, rate_limited_links = asyncio.run(run_parser(args))
    output_path = Path(args.output)
    save_products(products, output_path)
    broken_links_path = output_path.parent / BROKEN_LINKS_FILENAME
    save_links(broken_links, broken_links_path)
    rate_limited_path = output_path.parent / RATE_LIMITED_FILENAME
    save_links(rate_limited_links, rate_limited_path)
    logger.info("Собрано товаров: %d -> %s", len(products), output_path)
    logger.info("Битых ссылок (404): %d -> %s", len(broken_links), broken_links_path)
    logger.info(
        "Ссылок с ограничением (429/503): %d -> %s", len(rate_limited_links), rate_limited_path
    )


if __name__ == "__main__":
    main()
