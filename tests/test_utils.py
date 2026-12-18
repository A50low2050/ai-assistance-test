"""Тесты утилит нормализации значений."""

from __future__ import annotations

from parser.utils import clean_multiline, clean_text, parse_price, parse_stock


def test_parse_price_numeric() -> None:
    assert parse_price("670") == 670.0
    assert parse_price("670 руб.") == 670.0
    assert parse_price("1 234 руб.") == 1234.0
    assert parse_price("1 234,50 руб.") == 1234.5


def test_parse_price_on_request() -> None:
    assert parse_price("Узнать цену") == "Узнать цену"
    assert parse_price("Цена по запросу") == "Узнать цену"


def test_parse_price_empty() -> None:
    assert parse_price(None) is None
    assert parse_price("") is None
    assert parse_price("   ") is None


def test_parse_stock_variants() -> None:
    assert parse_stock("3 шт.") == "3 шт."
    assert parse_stock("Много") == "Много"
    assert parse_stock("Нет в наличии") == "Нет"
    assert parse_stock("12") == 12.0
    assert parse_stock(None) is None


def test_clean_text_and_multiline() -> None:
    assert clean_text("  a\t b \xa0 c ") == "a b c"
    assert clean_text(None) == ""
    assert clean_multiline("a\n\n b \n") == "a\nb"
