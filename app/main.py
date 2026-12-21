"""Точка входа FastAPI-приложения."""

from __future__ import annotations

from fastapi import FastAPI

from app.api.error_handlers import register_error_handlers
from app.api.routers import context, generate, health

app = FastAPI(title="AI Assistant API", version="1.0.0")

app.include_router(health.router)
app.include_router(context.router)
app.include_router(generate.router)
register_error_handlers(app)
