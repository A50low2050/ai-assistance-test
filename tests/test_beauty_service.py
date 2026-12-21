"""Тесты конкретного парсера beautyservice.ru."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, patch

import pytest

from app.schemas.products import ProductSchema
from parser.beauty_service import BeautyServiceParser
from parser.exceptions import ParserConnectionError, ParserHTTPError, ParserParseError
from tests.fixtures import (
    CATALOG_PAGE_1_HTML,
    CATALOG_PAGE_2_HTML,
    PRODUCT_HTML,
    PRODUCT_NO_PRICE_HTML,
)

EXPECTED_URLS = [
    "https://beautyservice.ru/catalog/dlya_volos/kraska_dlya_volos/prod_1/",
    "https://beautyservice.ru/catalog/dlya_volos/kraska_dlya_volos/prod_2/",
    "https://beautyservice.ru/catalog/dlya_volos/kraska_dlya_volos/prod_3/",
]


@pytest.fixture
def parser() -> BeautyServiceParser:
    return BeautyServiceParser(max_pages=1, max_products=2)


async def collect_all(parser: BeautyServiceParser) -> list[str]:
    """Собирает все URL из генератора страниц."""
    urls: list[str] = []
    async for page_urls in parser.iter_page_product_urls():
        urls.extend(page_urls)
    return urls


async def test_parse_product_page_full(parser: BeautyServiceParser) -> None:
    product = await parser.parse_product_page(PRODUCT_HTML, "https://example.test/item/")

    assert isinstance(product, ProductSchema)
    assert product.name == "Стойкая крем-краска Farmavita Life Color Plus 1.0 чёрный 100 мл"
    assert product.price == 670.0
    assert product.stock == "3 шт."
    assert product.sku == "1010"
    assert "Перманентный краситель" in product.description
    assert product.characteristics == {"Объем": "100 мл", "Цвет": "черный"}


async def test_parse_product_price_on_request(parser: BeautyServiceParser) -> None:
    product = await parser.parse_product_page(PRODUCT_NO_PRICE_HTML, "https://example.test/item/")

    assert product.price == "Узнать цену"
    assert product.stock == "Много"


async def test_parse_product_page_missing_name(parser: BeautyServiceParser) -> None:
    with pytest.raises(ParserParseError):
        await parser.parse_product_page("<html></html>", "https://example.test/item/")


async def test_iter_page_product_urls_with_pagination(parser: BeautyServiceParser) -> None:
    parser.max_pages = None
    parser.max_products = None
    with patch.object(
        parser._fetcher,
        "fetch",
        new=AsyncMock(side_effect=[CATALOG_PAGE_1_HTML, CATALOG_PAGE_2_HTML]),
    ):
        urls = await collect_all(parser)

    assert urls == EXPECTED_URLS


async def test_iter_page_product_urls_respects_max_pages(parser: BeautyServiceParser) -> None:
    parser.max_pages = 1
    parser.max_products = None
    with patch.object(
        parser._fetcher,
        "fetch",
        new=AsyncMock(side_effect=[CATALOG_PAGE_1_HTML, CATALOG_PAGE_2_HTML]),
    ):
        urls = await collect_all(parser)

    assert urls == EXPECTED_URLS[:2]


async def test_iter_page_product_urls_collects_rate_limited_page(
    parser: BeautyServiceParser,
) -> None:
    parser.max_pages = None
    parser.max_products = None
    page2_url = "https://beautyservice.ru/catalog/dlya_volos/kraska_dlya_volos/?PAGEN_1=2"
    with patch.object(
        parser._fetcher,
        "fetch",
        new=AsyncMock(
            side_effect=[
                CATALOG_PAGE_1_HTML,
                ParserHTTPError(page2_url, 503, "Service Unavailable"),
            ]
        ),
    ):
        urls = await collect_all(parser)

    assert urls == EXPECTED_URLS[:2]
    assert parser.rate_limited_links == [page2_url]


async def test_process_product_skips_on_network_error(parser: BeautyServiceParser) -> None:
    with patch.object(
        parser._fetcher,
        "fetch",
        new=AsyncMock(side_effect=ParserConnectionError("boom")),
    ):
        result = await parser._process_product("https://example.test/item/")

    assert result is None


async def test_process_product_collects_broken_link(parser: BeautyServiceParser) -> None:
    url = "https://example.test/broken/"
    with patch.object(
        parser._fetcher,
        "fetch",
        new=AsyncMock(side_effect=ParserHTTPError(url, 404, "Not Found")),
    ):
        result = await parser._process_product(url)

    assert result is None
    assert parser.broken_links == [url]


async def test_process_product_collects_rate_limited_link(parser: BeautyServiceParser) -> None:
    url = "https://example.test/rate-limited/"
    with patch.object(
        parser._fetcher,
        "fetch",
        new=AsyncMock(side_effect=ParserHTTPError(url, 503, "Service Unavailable")),
    ):
        result = await parser._process_product(url)

    assert result is None
    assert parser.rate_limited_links == [url]


async def test_process_product_returns_schema(parser: BeautyServiceParser) -> None:
    with patch.object(
        parser._fetcher,
        "fetch",
        new=AsyncMock(return_value=PRODUCT_HTML),
    ):
        result = await parser._process_product("https://example.test/item/")

    assert isinstance(result, ProductSchema)
    assert result.sku == "1010"


async def test_run_collects_products_and_broken_links() -> None:
    parser = BeautyServiceParser()
    good_url = "https://example.test/good/"
    bad_url = "https://example.test/broken/"

    async def fake_fetch(url: str) -> str:
        if url == bad_url:
            raise ParserHTTPError(url, 404, "Not Found")
        return PRODUCT_HTML

    async def fake_iter() -> AsyncIterator[list[str]]:
        yield [good_url, bad_url]

    with (
        patch.object(parser, "iter_page_product_urls", new=fake_iter),
        patch.object(parser._fetcher, "fetch", new=AsyncMock(side_effect=fake_fetch)),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        products = await parser.run()

    assert len(products) == 1
    assert products[0].sku == "1010"
    assert parser.broken_links == [bad_url]
