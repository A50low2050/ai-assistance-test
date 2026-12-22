"""Сервисы генерации векторных представлений (эмбеддингов)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, cast

from app.core.logger import setup_logger
from app.llm.base import EmbeddingService, TextEncoder
from app.schemas.products import ProductSchema

if TYPE_CHECKING:
    from app.core.config import LLMSettings

logger = setup_logger(__name__)


def product_to_text(product: ProductSchema) -> str:
    """Сериализует текстовые поля товара в единую строку.

    Args:
        product: Товар.

    Returns:
        JSON-строка из названия, артикула, описания и характеристик.
    """
    return json.dumps(
        {
            "name": product.name,
            "sku": product.sku or "",
            "description": product.description,
            "characteristics": product.characteristics,
        },
        ensure_ascii=False,
    )


class HashEmbeddingService(EmbeddingService):
    """Детерминированный сервис эмбеддингов на основе хэширования.

    Не требует внешних моделей и используется только в тестах.
    """

    def __init__(self, dim: int) -> None:
        """Создаёт сервис.

        Args:
            dim: Размерность векторов.
        """
        self._dim = dim

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Генерирует векторы для списка текстов."""
        return self._embed(texts)

    async def embed_products(self, products: Sequence[ProductSchema]) -> list[ProductSchema]:
        """Генерирует эмбеддинги для товаров и возвращает обогащённые объекты."""
        texts = [product_to_text(product) for product in products]
        vectors = await self.embed_texts(texts)
        enriched = list(products)
        for product, vector in zip(enriched, vectors, strict=True):
            product.embedding = vector
        return enriched

    def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self._dim
        for token in text.lower().split():
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest, "big") % self._dim
            sign = 1.0 if digest[-1] & 1 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class SentenceTransformerEmbeddingService(EmbeddingService):
    """Сервис эмбеддингов на основе локальной модели sentence-transformers."""

    def __init__(self, model_name: str, token: str = "") -> None:
        """Загружает локальную модель.

        Args:
            model_name: Имя модели sentence-transformers.
            token: Токен Hugging Face для загрузки модели.
        """
        self._model = self._build_model(model_name, token)

    @staticmethod
    def _build_model(model_name: str, token: str) -> TextEncoder:
        from sentence_transformers import SentenceTransformer

        return cast(TextEncoder, SentenceTransformer(model_name, token=token or None))

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Генерирует векторы для списка текстов."""
        return await asyncio.to_thread(self._encode, list(texts))

    async def embed_products(self, products: Sequence[ProductSchema]) -> list[ProductSchema]:
        """Генерирует эмбеддинги для товаров и возвращает обогащённые объекты."""
        texts = [product_to_text(product) for product in products]
        vectors = await self.embed_texts(texts)
        enriched = list(products)
        for product, vector in zip(enriched, vectors, strict=True):
            product.embedding = vector
        return enriched

    def _encode(self, texts: list[str]) -> list[list[float]]:
        raw = self._model.encode(texts, normalize_embeddings=True)
        return [[float(value) for value in vector] for vector in raw]


def create_embedding_service(config: LLMSettings) -> EmbeddingService:
    """Создаёт сервис эмбеддингов на основе модели sentence-transformers.

    Args:
        config: Настройки модели эмбеддингов.

    Returns:
        Сервис эмбеддингов.
    """
    logger.info("Используется модель sentence-transformers: %s", config.EMBEDDING_MODEL)
    return SentenceTransformerEmbeddingService(config.EMBEDDING_MODEL, config.HF_TOKEN)
