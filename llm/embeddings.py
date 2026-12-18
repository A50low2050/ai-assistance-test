"""Сервисы генерации векторных представлений (эмбеддингов)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
from collections.abc import Sequence
from typing import Protocol, cast

from config import Settings
from llm.base import EmbeddingService
from parser.schemas import ProductSchema

logger = logging.getLogger(__name__)


class _TextEncoder(Protocol):
    """Минимальный протокол локальной модели sentence-transformers."""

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

    Не требует внешних моделей и пригоден для тестов и лёгкого запуска.
    """

    def __init__(self, dim: int) -> None:
        """Создаёт сервис.

        Args:
            dim: Размерность векторов.
        """
        self._dim = dim

    async def embed_products(self, products: Sequence[ProductSchema]) -> list[ProductSchema]:
        """Генерирует эмбеддинги для товаров и возвращает обогащённые объекты."""
        texts = [product_to_text(product) for product in products]
        vectors = self._embed(texts)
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

    def __init__(self, model_name: str) -> None:
        """Загружает локальную модель.

        Args:
            model_name: Имя модели sentence-transformers.
        """
        self._model = self._build_model(model_name)

    @staticmethod
    def _build_model(model_name: str) -> _TextEncoder:
        from sentence_transformers import SentenceTransformer

        return cast(_TextEncoder, SentenceTransformer(model_name))

    async def embed_products(self, products: Sequence[ProductSchema]) -> list[ProductSchema]:
        """Генерирует эмбеддинги для товаров и возвращает обогащённые объекты."""
        texts = [product_to_text(product) for product in products]
        vectors = await asyncio.to_thread(self._encode, texts)
        enriched = list(products)
        for product, vector in zip(enriched, vectors, strict=True):
            product.embedding = vector
        return enriched

    def _encode(self, texts: list[str]) -> list[list[float]]:
        raw = self._model.encode(texts, normalize_embeddings=True)
        return [[float(value) for value in vector] for vector in raw]


def create_embedding_service(config: Settings) -> EmbeddingService:
    """Создаёт сервис эмбеддингов по конфигурации.

    Args:
        config: Настройки приложения.

    Returns:
        Сервис эмбеддингов.
    """
    if config.EMBEDDING_MODEL == "hash":
        logger.info("Используется хэш-эмбеддинг размерности %d", config.EMBEDDING_DIM)
        return HashEmbeddingService(config.EMBEDDING_DIM)
    logger.info("Используется модель sentence-transformers: %s", config.EMBEDDING_MODEL)
    return SentenceTransformerEmbeddingService(config.EMBEDDING_MODEL)
