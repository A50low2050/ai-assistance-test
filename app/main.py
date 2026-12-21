"""Точка входа FastAPI-приложения."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.error_handlers import register_error_handlers
from app.api.routers import context, generate, health
from app.database.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Инициализирует схему БД при старте приложения.

    Args:
        app: Экземпляр FastAPI.
    """
    await init_db()
    yield


app = FastAPI(title="AI Assistant API", version="1.0.0", lifespan=lifespan)

app.include_router(health.router)
app.include_router(context.router)
app.include_router(generate.router)
register_error_handlers(app)
