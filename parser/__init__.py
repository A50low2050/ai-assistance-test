"""Пакет асинхронных парсеров каталогов товаров."""

from app.schemas.products import ProductSchema
from parser.base import BaseParser
from parser.beauty_service import CATALOG_URL, BeautyServiceParser
from parser.exceptions import (
    ParserConnectionError,
    ParserError,
    ParserHTTPError,
    ParserParseError,
    ParserTimeoutError,
    ParserValidationError,
    network_error_guard,
)

__all__ = [
    "BaseParser",
    "BeautyServiceParser",
    "CATALOG_URL",
    "ParserConnectionError",
    "ParserError",
    "ParserHTTPError",
    "ParserParseError",
    "ParserTimeoutError",
    "ParserValidationError",
    "ProductSchema",
    "network_error_guard",
]
