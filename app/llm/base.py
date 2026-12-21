"""Интерфейсы LLM-слоя."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.schemas.products import ProductSchema


class TextEncoder(ABC):
    """Минимальный интерфейс локальной модели sentence-transformers."""

    @abstractmethod
    def encode(
        self,
        sentences: list[str],
        normalize_embeddings: bool = ...,
    ) -> Sequence[Sequence[float]]:
        """Кодирует тексты в векторы.

        Args:
            sentences: Список текстов.
            normalize_embeddings: Нормализовать ли векторы.

        Returns:
            Матрица векторов.
        """


class EmbeddingService(ABC):
    """Интерфейс сервиса генерации эмбеддингов."""

    @abstractmethod
    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Генерирует векторы для списка текстов.

        Args:
            texts: Список текстов.

        Returns:
            Список векторов.
        """

    @abstractmethod
    async def embed_products(self, products: Sequence[ProductSchema]) -> list[ProductSchema]:
        """Генерирует эмбеддинги для товаров и возвращает обогащённые объекты.

        Args:
            products: Список товаров без эмбеддингов.

        Returns:
            Список тех же товаров с заполненным полем ``embedding``.
        """
