"""Тесты сервиса товаров с моками зависимостей."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.repositories.base import ProductRepository
from app.schemas.products import ProductResponse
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


async def test_search_returns_products() -> None:
    session = MagicMock()
    repository = MagicMock(spec=ProductRepository)
    repository.search_similar = AsyncMock(return_value=[MagicMock()])
    embedding_service = MagicMock()
    embedding_service.embed_texts = AsyncMock(return_value=[[0.1, 0.2, 0.3]])
    service = ProductService(repository, embedding_service, MagicMock())

    with patch("app.services.products.ProductResponse.model_validate", return_value=_ITEM):
        items = await service.search(session, "запрос", limit=3)

    embedding_service.embed_texts.assert_awaited_once_with(["запрос"])
    repository.search_similar.assert_awaited_once_with(session, [0.1, 0.2, 0.3], 3)
    assert items == [_ITEM]


async def test_generate_returns_answer() -> None:
    session = MagicMock()
    repository = MagicMock(spec=ProductRepository)
    repository.search_similar = AsyncMock(return_value=[MagicMock()])
    embedding_service = MagicMock()
    embedding_service.embed_texts = AsyncMock(return_value=[[0.1, 0.2, 0.3]])
    llm_client = MagicMock()
    llm_client.generate = AsyncMock(return_value="ответ")
    service = ProductService(repository, embedding_service, llm_client)

    with patch("app.services.products.ProductResponse.model_validate", return_value=_ITEM):
        answer = await service.generate(session, "вопрос")

    assert answer == "ответ"
    llm_client.generate.assert_awaited_once()
