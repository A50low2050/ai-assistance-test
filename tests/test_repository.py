"""Тесты репозитория товаров."""

from __future__ import annotations

from unittest.mock import AsyncMock, Mock

from app.repositories.product_repository import ProductRepository
from app.schemas.products import ProductSchema


async def test_add_batch_persists_via_session() -> None:
    session = AsyncMock()
    session.__aenter__.return_value = session
    session.add_all = Mock()
    factory = Mock(return_value=session)

    repository = ProductRepository(factory)
    product = ProductSchema(name="Тест", embedding=[0.1, 0.2, 0.3])
    await repository.add_batch([product])

    session.add_all.assert_called_once()
    session.commit.assert_awaited_once()


async def test_find_existing_skus() -> None:
    session = AsyncMock()
    session.__aenter__.return_value = session
    result = Mock()
    result.all.return_value = [("1010",), ("1012",)]
    session.execute = AsyncMock(return_value=result)
    factory = Mock(return_value=session)

    repository = ProductRepository(factory)
    existing = await repository.find_existing_skus(["1010", "1011", "1012"])

    assert existing == {"1010", "1012"}
    session.execute.assert_awaited_once()


async def test_find_existing_skus_empty() -> None:
    session = AsyncMock()
    session.__aenter__.return_value = session
    factory = Mock(return_value=session)

    repository = ProductRepository(factory)
    existing = await repository.find_existing_skus([])

    assert existing == set()
    session.execute.assert_not_awaited()


def test_to_model_converts_types() -> None:
    product = ProductSchema(
        name="Тест",
        price=670.0,
        stock="3 шт.",
        sku="1010",
        description="Описание",
        characteristics={"Цвет": "чёрный"},
        embedding=[0.1],
    )

    model = ProductRepository._to_model(product)

    assert model.name == "Тест"
    assert model.price == "670.0"
    assert model.stock == "3 шт."
    assert model.sku == "1010"
    assert model.characteristics == {"Цвет": "чёрный"}
    assert model.embedding == [0.1]
