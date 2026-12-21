"""Тесты сборки промптов."""

from __future__ import annotations

from app.llm.prompts import SYSTEM_PROMPT, build_messages


def test_build_messages_with_context() -> None:
    messages = build_messages("Вопрос", ["контекст 1", "контекст 2"])

    assert messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    user = messages[1]
    assert user["role"] == "user"
    assert "Вопрос" in user["content"]
    assert "контекст 1" in user["content"]
    assert "контекст 2" in user["content"]


def test_build_messages_without_context() -> None:
    messages = build_messages("Вопрос", [])

    assert messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert messages[1]["role"] == "user"
    assert "Контекст:" not in messages[1]["content"]
