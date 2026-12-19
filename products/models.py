"""Модели данных SQLAlchemy."""

from __future__ import annotations

import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from config import llm_settings


class Base(DeclarativeBase):
    """Базовый класс декларативных моделей."""


class Product(Base):
    """Модель таблицы товаров."""

    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(500))
    price: Mapped[str | None] = mapped_column(String(64))
    stock: Mapped[str | None] = mapped_column(String(64))
    sku: Mapped[str | None] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(Text, default="")
    characteristics: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(llm_settings.EMBEDDING_DIM))
