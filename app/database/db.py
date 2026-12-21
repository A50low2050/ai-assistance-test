"""Асинхронный движок SQLAlchemy и инициализация базы данных."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.database.base import Base

engine: AsyncEngine = create_async_engine(settings.database_url, echo=False)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def init_db() -> None:
    """Включает расширение pgvector и создаёт таблицы.

    Raises:
        SQLAlchemyError: Если подключение или миграция не удалась.
    """
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
