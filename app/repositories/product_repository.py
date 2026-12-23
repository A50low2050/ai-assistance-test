"""Репозиторий для работы с товарами в базе данных."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logger import setup_logger
from app.models.products import Product
from app.repositories.base import ProductRepository as BaseProductRepository
from app.schemas.products import ProductSchema

logger = setup_logger(__name__)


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

    async def find_existing_skus(self, skus: Sequence[str]) -> set[str]:
        """Возвращает артикулы, которые уже есть в базе данных.

        Args:
            skus: Список артикулов для проверки.

        Returns:
            Множество артикулов, найденных в базе данных.
        """
        if not skus:
            return set()
        async with self._session_factory() as session:
            result = await session.execute(select(Product.sku).where(Product.sku.in_(skus)))
            return {sku for (sku,) in result.all() if sku is not None}

    async def search_similar(
        self,
        session: AsyncSession,
        embedding: Sequence[float],
        limit: int,
    ) -> list[Product]:
        """Ищет товары по косинусной близости эмбеддингов в переданной сессии.

        Args:
            session: Асинхронная сессия БД.
            embedding: Вектор запроса.
            limit: Максимальное число результатов.

        Returns:
            Список товаров, отсортированный по близости.
        """
        result = await session.execute(
            select(Product)
            .where(Product.embedding.is_not(None))
            .order_by(Product.embedding.cosine_distance(embedding))
            .limit(limit)
        )
        return list(result.scalars())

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
