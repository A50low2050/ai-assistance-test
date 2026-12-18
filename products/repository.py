"""Репозиторий для работы с товарами в базе данных."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from parser.schemas import ProductSchema
from products.base import ProductRepository as BaseProductRepository
from products.models import Product

logger = logging.getLogger(__name__)


class ProductRepository(BaseProductRepository):
    """Асинхронный репозиторий товаров на SQLAlchemy (asyncpg)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Создаёт репозиторий.

        Args:
            session_factory: Фабрика асинхронных сессий SQLAlchemy.
        """
        self._session_factory = session_factory

    async def add_batch(self, products: Sequence[ProductSchema]) -> None:
        """Сохраняет список товаров одной транзакцией.

        Args:
            products: Список товаров с заполненным полем ``embedding``.

        Raises:
            SQLAlchemyError: Если вставка не удалась.
        """
        async with self._session_factory() as session:
            session.add_all([self._to_model(product) for product in products])
            await session.commit()
            logger.info("Вставлено %d товаров", len(products))

    @staticmethod
    def _to_model(product: ProductSchema) -> Product:
        """Преобразует pydantic-схему товара в ORM-модель.

        Args:
            product: Валидированная схема товара.

        Returns:
            ORM-объект :class:`Product`.
        """
        return Product(
            name=product.name,
            price=str(product.price) if product.price is not None else None,
            stock=str(product.stock) if product.stock is not None else None,
            sku=product.sku,
            description=product.description,
            characteristics=dict(product.characteristics),
            embedding=list(product.embedding) if product.embedding is not None else None,
        )
