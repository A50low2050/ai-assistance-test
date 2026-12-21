"""Маршрут проверки статуса сервиса."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/v1/health")
async def health() -> dict[str, str]:
    """Возвращает статус сервиса.

    Returns:
        Словарь со статусом.
    """
    return {"status": "ok"}
