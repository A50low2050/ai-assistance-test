"""Сервис товаров."""

from __future__ import annotations

from collections.abc import Sequence

from app.repositories.base import ProductRepository
from app.schemas.products import ProductResponse, ProductSchema


class ProductService:
    """Бизнес-логика работы с товарами."""

    def __init__(self, repository: ProductRepository) -> None:
        """Создаёт сервис.

        Args:
            repository: Репозиторий товаров.
        """
        self._repository = repository

    async def add_batch(self, products: Sequence[ProductSchema]) -> None:
        """Сохраняет список товаров.

        Args:
            products: Список товаров.
        """
        await self._repository.add_batch(products)

    async def find_existing_skus(self, skus: Sequence[str]) -> set[str]:
        """Возвращает артикулы, уже имеющиеся в базе данных.

        Args:
            skus: Список артикулов.

        Returns:
            Множество артикулов из базы данных.
        """
        return await self._repository.find_existing_skus(skus)

    async def search_similar(self, embedding: Sequence[float], limit: int) -> list[ProductResponse]:
        """Ищет похожие товары по вектору.

        Args:
            embedding: Вектор запроса.
            limit: Максимальное число результатов.

        Returns:
            Список DTO товаров, отсортированный по близости.
        """
        products = await self._repository.search_similar(embedding, limit)
        return [ProductResponse.model_validate(product) for product in products]
