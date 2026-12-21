"""Тесты сервиса эмбеддингов."""

from __future__ import annotations

from app.llm.embeddings import HashEmbeddingService, product_to_text
from app.schemas.products import ProductSchema


def test_product_to_text_serializes_fields() -> None:
    product = ProductSchema(
        name="Тест",
        sku="123",
        description="Описание",
        characteristics={"Цвет": "чёрный"},
    )

    text = product_to_text(product)

    assert "Тест" in text
    assert "123" in text
    assert "Описание" in text
    assert "чёрный" in text


async def test_hash_embedding_fills_fixed_dimension() -> None:
    service = HashEmbeddingService(dim=8)
    products = [ProductSchema(name="Товар 1"), ProductSchema(name="Товар 2")]

    enriched = await service.embed_products(products)

    assert len(enriched) == 2
    for product in enriched:
        assert product.embedding is not None
        assert len(product.embedding) == 8
        assert all(isinstance(value, float) for value in product.embedding)
