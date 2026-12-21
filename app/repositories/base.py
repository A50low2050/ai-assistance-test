"""Интерфейс репозитория товаров."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.products import Product
    from app.schemas.products import ProductSchema


class ProductRepository(ABC):
    """Интерфейс репозитория товаров."""

    @abstractmethod
    async def add_batch(self, products: Sequence[ProductSchema]) -> None:
        """Сохраняет список товаров одной транзакцией.

        Args:
            products: Список товаров с заполненным полем ``embedding``.
        """

    @abstractmethod
    async def find_existing_skus(self, skus: Sequence[str]) -> set[str]:
        """Возвращает артикулы, которые уже есть в базе данных.

        Args:
            skus: Список артикулов для проверки.

        Returns:
            Множество артикулов, найденных в базе данных.
        """

    @abstractmethod
    async def search_similar(self, embedding: Sequence[float], limit: int) -> list[Product]:
        """Ищет товары по косинусной близости эмбеддингов.

        Args:
            embedding: Вектор запроса.
            limit: Максимальное число результатов.

        Returns:
            Список товаров, отсортированный по близости.
        """
