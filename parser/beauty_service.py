"""Конкретный парсер каталога «Краска для волос» сайта beautyservice.ru."""

from __future__ import annotations

from typing import Final
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from llm.base import EmbeddingService
from parser.base import DEFAULT_BATCH_SIZE, BaseParser
from parser.exceptions import DEFAULT_RETRIES, ParserParseError
from parser.schemas import ProductSchema
from parser.utils import (
    DEFAULT_SEMAPHORE_LIMIT,
    DEFAULT_TIMEOUT_SECONDS,
    clean_multiline,
    clean_text,
    parse_price,
    parse_stock,
)
from products.base import ProductRepository

CATALOG_URL: Final = "https://beautyservice.ru/catalog/dlya_volos/kraska_dlya_volos/"

_PRODUCT_LINK_SELECTOR: Final = "div.catalog_item .item-title a[href]"
_PAGINATION_SELECTOR: Final = ".module-pagination"


class BeautyServiceParser(BaseParser):
    """Парсер каталога красок для волос с сайта beautyservice.ru."""

    def __init__(
        self,
        *,
        catalog_url: str = CATALOG_URL,
        max_pages: int | None = None,
        max_products: int | None = None,
        semaphore_limit: int = DEFAULT_SEMAPHORE_LIMIT,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        retries: int = DEFAULT_RETRIES,
        headers: dict[str, str] | None = None,
        repository: ProductRepository | None = None,
        embedding_service: EmbeddingService | None = None,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        """Создаёт парсер каталога beautyservice.ru.

        Args:
            catalog_url: URL первой страницы каталога.
            max_pages: Максимум страниц каталога для обхода; ``None`` — все.
            max_products: Максимум карточек для сбора; ``None`` — без ограничения.
            semaphore_limit: Максимальное число одновременных запросов.
            timeout: Таймаут одного запроса, секунды.
            retries: Число повторных попыток при временной сетевой ошибке.
            headers: Дополнительные HTTP-заголовки.
            repository: Репозиторий для пакетного сохранения в БД.
            embedding_service: Сервис генерации эмбеддингов.
            batch_size: Размер батча для пакетной вставки.
        """
        super().__init__(
            base_url=catalog_url,
            semaphore_limit=semaphore_limit,
            timeout=timeout,
            retries=retries,
            headers=headers,
            repository=repository,
            embedding_service=embedding_service,
            batch_size=batch_size,
        )
        self.catalog_url = catalog_url
        self.max_pages = max_pages
        self.max_products = max_products

    async def collect_product_urls(self) -> list[str]:
        """Обходит страницы каталога и собирает ссылки на карточки товаров.

        Число страниц берётся из блока пагинации на первой странице, поэтому
        обход не зависит от нестабильного тега ``rel="next"``.

        Returns:
            Дедуплицированный список абсолютных URL карточек товаров.
        """
        urls: list[str] = []
        seen: set[str] = set()

        self.logger.info("Обход страницы каталога #1: %s", self.catalog_url)
        html = await self._fetch_catalog_page(self.catalog_url)
        self._collect_product_links(urls, seen, html)
        total_pages = self._parse_total_pages(html)
        page_limit = total_pages if self.max_pages is None else min(total_pages, self.max_pages)

        for page_number in range(2, page_limit + 1):
            if self.max_products is not None and len(urls) >= self.max_products:
                break
            page_url = self._build_page_url(page_number)
            self.logger.info("Обход страницы каталога #%d: %s", page_number, page_url)
            html = await self._fetch_catalog_page(page_url)
            self._collect_product_links(urls, seen, html)

        return urls[: self.max_products] if self.max_products is not None else urls

    async def _fetch_catalog_page(self, page_url: str) -> str:
        """Получает страницу каталога, повторяя запрос при пустой выдаче.

        Args:
            page_url: URL страницы каталога.

        Returns:
            Текст HTML страницы каталога.
        """
        html = await self._fetcher.fetch(page_url)
        if not self._parse_product_links(html):
            self.logger.warning("Пустая страница каталога %s, повторяю запрос", page_url)
            html = await self._fetcher.fetch(page_url)
        return html

    def _collect_product_links(self, urls: list[str], seen: set[str], html: str) -> None:
        """Добавляет ссылки на карточки товаров в накопленный список без дублей.

        Args:
            urls: Накопленный список URL.
            seen: Множество уже добавленных URL.
            html: HTML страницы каталога.
        """
        for product_url in self._parse_product_links(html):
            if product_url not in seen:
                seen.add(product_url)
                urls.append(product_url)

    async def parse_product_page(self, html: str, url: str) -> ProductSchema:
        """Разбирает HTML карточки товара в схему :class:`ProductSchema`.

        Args:
            html: HTML-разметка карточки товара.
            url: URL карточки (для контекста в сообщениях об ошибках).

        Returns:
            Валидированная схема товара.

        Raises:
            ParserParseError: Если на странице не найдено название товара.
        """
        soup = BeautifulSoup(html, "lxml")
        name = self._parse_name(soup)
        if not name:
            raise ParserParseError(f"Не найдено название товара на странице {url}")
        return ProductSchema(
            name=name,
            price=parse_price(self._parse_price(soup)),
            stock=parse_stock(self._parse_stock(soup)),
            sku=self._parse_sku(soup),
            description=self._parse_description(soup),
            characteristics=self._parse_characteristics(soup),
        )

    def _parse_product_links(self, html: str) -> list[str]:
        """Извлекает ссылки на карточки товаров из HTML страницы каталога."""
        soup = BeautifulSoup(html, "lxml")
        links: list[str] = []
        for anchor in soup.select(_PRODUCT_LINK_SELECTOR):
            href = anchor.get("href")
            if isinstance(href, str):
                links.append(urljoin(self.catalog_url, href))
        return links

    @staticmethod
    def _parse_total_pages(html: str) -> int:
        """Определяет общее число страниц каталога по блоку пагинации.

        Args:
            html: HTML страницы каталога.

        Returns:
            Число страниц каталога (минимум 1).
        """
        soup = BeautifulSoup(html, "lxml")
        pagination = soup.select_one(_PAGINATION_SELECTOR)
        if pagination is None:
            return 1
        page_numbers = [
            int(anchor.get_text(strip=True))
            for anchor in pagination.select("a")
            if anchor.get_text(strip=True).isdigit()
        ]
        return max(page_numbers) if page_numbers else 1

    def _build_page_url(self, page_number: int) -> str:
        """Формирует URL страницы каталога по её номеру.

        Args:
            page_number: Номер страницы (начиная с 1).

        Returns:
            URL страницы каталога.
        """
        separator = "&" if "?" in self.catalog_url else "?"
        return f"{self.catalog_url}{separator}PAGEN_1={page_number}"

    @staticmethod
    def _parse_name(soup: BeautifulSoup) -> str:
        """Извлекает название товара из заголовка страницы."""
        heading = soup.select_one("h1#pagetitle") or soup.select_one("h1")
        if heading is not None:
            return clean_text(heading.get_text(" ", strip=True))
        meta = soup.select_one('meta[property="og:title"]')
        if meta is not None:
            content = meta.get("content")
            if isinstance(content, str):
                return clean_text(content.split("—", 1)[0])
        return ""

    @staticmethod
    def _parse_price(soup: BeautifulSoup) -> str | None:
        """Извлекает сырое значение цены."""
        price_block = soup.select_one(".price[data-value]")
        if price_block is not None:
            value = price_block.get("data-value")
            if isinstance(value, str) and value.strip():
                return value
        price_value = soup.select_one(".price_value")
        if price_value is not None:
            return price_value.get_text(" ", strip=True)
        register = soup.select_one(".register-for-price")
        if register is not None:
            return register.get_text(" ", strip=True)
        return None

    @staticmethod
    def _parse_stock(soup: BeautifulSoup) -> str | None:
        """Извлекает сырое значение остатка на складе."""
        stock = soup.select_one(".item-stock .value")
        if stock is None:
            return None
        return stock.get_text(" ", strip=True)

    @staticmethod
    def _parse_sku(soup: BeautifulSoup) -> str | None:
        """Извлекает артикул / SKU."""
        article = soup.select_one(".article .value")
        if article is None:
            return None
        return clean_text(article.get_text(" ", strip=True))

    @staticmethod
    def _parse_description(soup: BeautifulSoup) -> str:
        """Извлекает описание товара из блока «Описание»."""
        for heading in soup.select(".tabs_section h4"):
            if clean_text(heading.get_text(" ", strip=True)).lower() == "описание":
                block = heading.find_parent("div")
                if block is not None:
                    for nested_heading in block.find_all("h4"):
                        nested_heading.decompose()
                    return clean_multiline(block.get_text("\n", strip=True))
        preview = soup.select_one(".preview_text")
        if preview is not None:
            return clean_multiline(preview.get_text("\n", strip=True))
        return ""

    @staticmethod
    def _parse_characteristics(soup: BeautifulSoup) -> dict[str, str]:
        """Извлекает характеристики товара из таблицы свойств."""
        characteristics: dict[str, str] = {}
        for row in soup.select(".char_block table.props_list tr"):
            name_cell = row.select_one("td.char_name")
            value_cell = row.select_one("td.char_value")
            if name_cell is None or value_cell is None:
                continue
            name = clean_text(name_cell.get_text(" ", strip=True))
            value = clean_text(value_cell.get_text(" ", strip=True))
            if name and value:
                characteristics[name] = value
        return characteristics
