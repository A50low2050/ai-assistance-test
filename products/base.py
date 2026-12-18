"""Интерфейс репозитория товаров."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from parser.schemas import ProductSchema


class ProductRepository(ABC):
    """Интерфейс репозитория товаров."""

    @abstractmethod
    async def add_batch(self, products: Sequence[ProductSchema]) -> None:
        """Сохраняет список товаров одной транзакцией.

        Args:
            products: Список товаров с заполненным полем ``embedding``.
        """
