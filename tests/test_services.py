"""Тесты сервисов приложения с моками зависимостей."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

from app.repositories.base import ProductRepository
from app.schemas.products import ProductResponse, ProductSchema
from app.services.context_service import ContextService
from app.services.generation_service import GenerationService
from app.services.products import ProductService

_ITEM = ProductResponse(
    id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
    name="Товар 1",
    price=None,
    stock=None,
    sku=None,
    description="",
    characteristics={},
)


async def test_product_service_add_batch_delegates() -> None:
    repository = MagicMock(spec=ProductRepository)
    repository.add_batch = AsyncMock()
    service = ProductService(repository)
    products = [ProductSchema(name="Товар")]

    await service.add_batch(products)

    repository.add_batch.assert_awaited_once_with(products)


async def test_context_service_returns_products() -> None:
    product_service = MagicMock()
    product_service.search_similar = AsyncMock(return_value=[_ITEM])
    embedding_service = MagicMock()
    embedding_service.embed_texts = AsyncMock(return_value=[[0.1, 0.2, 0.3]])
    service = ContextService(product_service, embedding_service)

    items = await service.get_context("запрос", limit=3)

    embedding_service.embed_texts.assert_awaited_once_with(["запрос"])
    product_service.search_similar.assert_awaited_once_with([0.1, 0.2, 0.3], 3)
    assert items == [_ITEM]


async def test_generation_service_returns_answer() -> None:
    context_service = MagicMock()
    context_service.get_context = AsyncMock(return_value=[_ITEM])
    client = MagicMock()
    client.generate = AsyncMock(return_value="ответ")
    service = GenerationService(context_service, client)

    answer = await service.generate("вопрос")

    assert answer == "ответ"
    context_service.get_context.assert_awaited_once_with("вопрос")
    client.generate.assert_awaited_once()
