"""Тесты API-маршрутов с моками через dependency_overrides."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_db_session, get_product_service
from app.llm.errors import LLMRateLimited
from app.main import app
from app.schemas.products import ProductResponse


@pytest.fixture(autouse=True)
def _mock_init_db() -> Iterator[None]:
    with patch("app.main.init_db", new=AsyncMock()):
        yield


_ITEM = ProductResponse(
    id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
    name="Товар 1",
    price=None,
    stock=None,
    sku=None,
    description="",
    characteristics={},
)


def test_health_returns_ok() -> None:
    with TestClient(app) as client:
        response = client.get("/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_search_endpoint_returns_items() -> None:
    service = MagicMock()
    service.search = AsyncMock(return_value=[_ITEM])
    app.dependency_overrides[get_db_session] = lambda: MagicMock()
    app.dependency_overrides[get_product_service] = lambda: service
    try:
        with TestClient(app) as client:
            response = client.post("/v1/products/search", json={"query": "краска", "limit": 3})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["name"] == "Товар 1"


def test_generate_endpoint_returns_answer() -> None:
    service = MagicMock()
    service.generate = AsyncMock(return_value="ответ модели")
    app.dependency_overrides[get_db_session] = lambda: MagicMock()
    app.dependency_overrides[get_product_service] = lambda: service
    try:
        with TestClient(app) as client:
            response = client.post("/v1/products/generate", json={"query": "вопрос"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"answer": "ответ модели"}


def test_generate_returns_429_on_rate_limit() -> None:
    service = MagicMock()
    service.generate = AsyncMock(side_effect=LLMRateLimited("лимит"))
    app.dependency_overrides[get_db_session] = lambda: MagicMock()
    app.dependency_overrides[get_product_service] = lambda: service
    try:
        with TestClient(app) as client:
            response = client.post("/v1/products/generate", json={"query": "вопрос"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 429
