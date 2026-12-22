"""Оценка качества retrieval метриками Context Recall и Context Precision.

Метрики следуют определениям фреймворка RAGAS, но вычисляются детерминированно
по золотому набору (``relevant_sku``), без LLM-судьи, чтобы оценка была быстрой
и воспроизводимой в CI/CD.
"""

from __future__ import annotations

import asyncio
import json
import math
import sys
from pathlib import Path
from typing import Final, TypedDict, cast

from app.core.logger import setup_logger
from app.llm.embeddings import HashEmbeddingService, product_to_text
from app.schemas.products import ProductSchema

logger = setup_logger("retrieval_eval")

DATA_DIR: Final = Path("data/products")
PRODUCTS_FILE: Final = "products.json"
QA_FILE: Final = "qa.json"
REPORT_FILE: Final = "report.md"
THRESHOLD: Final = 0.6
LIMIT: Final = 3
EMBEDDING_DIM: Final = 384


class EvalDetail(TypedDict):
    """Деталь оценки одного вопроса."""

    question: str
    relevant_sku: str
    retrieved: list[str]
    rank: int
    recall: float
    precision: float


def _load_products() -> list[ProductSchema]:
    """Загружает эталонные товары из JSON.

    Returns:
        Список схем товаров.
    """
    with open(DATA_DIR / PRODUCTS_FILE, encoding="utf-8") as file:
        raw = json.load(file)
    return [ProductSchema.model_validate(item) for item in raw]


def _load_qa() -> list[dict[str, str]]:
    """Загружает пары вопрос-ответ с релевантным артикулом.

    Returns:
        Список записей ``question``/``answer``/``relevant_sku``.
    """
    with open(DATA_DIR / QA_FILE, encoding="utf-8") as file:
        return cast(list[dict[str, str]], json.load(file))


def _cosine(first: list[float], second: list[float]) -> float:
    """Косинусная близость двух нормализованных векторов.

    Args:
        first: Первый вектор.
        second: Второй вектор.

    Returns:
        Значение близости.
    """
    return math.fsum(a * b for a, b in zip(first, second, strict=True))


def _retrieve(
    query_vector: list[float],
    product_vectors: list[list[float]],
    skus: list[str],
) -> list[str]:
    """Возвращает артикулы товаров, отсортированные по близости к запросу.

    Args:
        query_vector: Вектор запроса.
        product_vectors: Векторы товаров.
        skus: Артикулы товаров.

    Returns:
        Артикулы товаров (по убыванию близости).
    """
    scored = sorted(
        (
            (_cosine(query_vector, vector), sku)
            for vector, sku in zip(product_vectors, skus, strict=True)
        ),
        reverse=True,
    )
    return [sku for _, sku in scored[:LIMIT]]


async def evaluate() -> tuple[float, float, list[EvalDetail]]:
    """Вычисляет Context Recall и Context Precision по золотому набору.

    Returns:
        Кортеж из средних значений recall и precision и деталей по вопросам.
    """
    products = _load_products()
    qa = _load_qa()
    service = HashEmbeddingService(dim=EMBEDDING_DIM)

    skus = [product.sku for product in products if product.sku is not None]
    product_vectors = await service.embed_texts([product_to_text(product) for product in products])

    recall_total = 0.0
    precision_total = 0.0
    details: list[EvalDetail] = []

    for item in qa:
        relevant_sku = item["relevant_sku"]
        query_vector = (await service.embed_texts([item["question"]]))[0]
        retrieved = _retrieve(query_vector, product_vectors, skus)
        rank = retrieved.index(relevant_sku) + 1 if relevant_sku in retrieved else 0

        recall = 1.0 if rank > 0 else 0.0
        precision = 1.0 / rank if rank > 0 else 0.0
        recall_total += recall
        precision_total += precision
        details.append(
            {
                "question": item["question"],
                "relevant_sku": relevant_sku,
                "retrieved": retrieved,
                "rank": rank,
                "recall": recall,
                "precision": precision,
            }
        )

    count = len(qa)
    return recall_total / count, precision_total / count, details


def _write_report(recall: float, precision: float, details: list[EvalDetail]) -> None:
    """Записывает отчёт об оценке в Markdown.

    Args:
        recall: Средний Context Recall.
        precision: Средний Context Precision.
        details: Детали по каждому вопросу.
    """
    lines = [
        "# Отчёт о качестве retrieval (RAGAS)",
        "",
        f"- Context Recall (полнота): **{recall:.3f}**",
        f"- Context Precision (точность): **{precision:.3f}**",
        f"- Порог прохождения: **{THRESHOLD}**",
        f"- Количество вопросов: {len(details)}",
        "",
        "## Детали",
        "",
        "| Вопрос | Релевантный SKU | Найден | Ранг | Recall | Precision |",
        "|---|---|---|---|---|---|",
    ]
    for item in details:
        found = "Да" if item["rank"] > 0 else "Нет"
        lines.append(
            f"| {item['question']} | {item['relevant_sku']} | {found} | "
            f"{item['rank']} | {item['recall']:.2f} | {item['precision']:.2f} |"
        )
    (DATA_DIR / REPORT_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")


async def main() -> None:
    """Точка входа: вычисляет метрики, пишет отчёт и падает при низком качестве."""
    recall, precision, details = await evaluate()
    _write_report(recall, precision, details)
    logger.info("Context Recall: %.3f, Context Precision: %.3f", recall, precision)
    if recall < THRESHOLD or precision < THRESHOLD:
        logger.error(
            "Метрики ниже порога %.2f: Recall=%.3f, Precision=%.3f",
            THRESHOLD,
            recall,
            precision,
        )
        sys.exit(1)
    logger.info("Метрики retrieval соответствуют порогу %.2f", THRESHOLD)


if __name__ == "__main__":
    asyncio.run(main())
