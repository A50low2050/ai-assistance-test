"""Маппинг доменных ошибок в HTTP-статусы."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.llm.errors import LLMRateLimited, LLMTimeout, LLMUnavailable


def register_error_handlers(app: FastAPI) -> None:
    """Регистрирует обработчики доменных ошибок LLM.

    Args:
        app: Экземпляр FastAPI.
    """

    @app.exception_handler(LLMRateLimited)
    async def rate_limited_handler(request: Request, exc: LLMRateLimited) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc)})

    @app.exception_handler(LLMTimeout)
    async def timeout_handler(request: Request, exc: LLMTimeout) -> JSONResponse:
        return JSONResponse(status_code=504, content={"detail": str(exc)})

    @app.exception_handler(LLMUnavailable)
    async def unavailable_handler(request: Request, exc: LLMUnavailable) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})
