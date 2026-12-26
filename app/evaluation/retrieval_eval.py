"""Оценка качества retrieval и генерации метриками RAGAS.

Retrieval-метрики (Context Recall и Context Precision) вычисляются детерминированно
по золотому набору ``relevant_sku``. Генерация оценивается LLM-судьёй по двум
метрикам: Answer Relevance и Factual Correctness. Режим с судьёй включается
флагом ``--judge`` и запускается вручную через workflow ``llm_judge``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
from pathlib import Path
from typing import Final, TypedDict, cast

from app.core.logger import setup_logger
from app.llm.embeddings import HashEmbeddingService, product_to_text
from app.llm.judge_client import JudgeClient, JudgeScore
from app.llm.polza_client import PolzaClient
from app.schemas.products import ProductSchema

logger = setup_logger("retrieval_eval")

DATA_DIR: Final = Path("data/products")
PRODUCTS_FILE: Final = "products.json"
QA_FILE: Final = "qa.json"
REPORT_FILE: Final = "report.md"
THRESHOLD: Final = 0.6
LIMIT: Final = 3
EMBEDDING_DIM: Final = 384
GENERATION_EVAL_COUNT: Final = 10
JUDGE_MODEL: Final = "qwen/qwen4-35b-a3b"

_GENERATION_SYSTEM_PROMPT: Final = (
    "Ты — помощник интернет-магазина. Отвечай на вопрос покупателя кратко и по существу."
)


class EvalDetail(TypedDict):
    """Деталь оценки retrieval."""

    question: str
    relevant_sku: str
    retrieved: list[str]
    rank: int
    recall: float
    precision: float


class GenerationDetail(TypedDict):
    """Деталь оценки генерации."""

    question: str
    reference: str
    answer: str
    relevance: float
    factual_correctness: float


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


async def _generate_answers(client: PolzaClient, questions: list[str]) -> list[str]:
    """Генерирует ответы для списка вопросов.

    Args:
        client: Клиент генерации.
        questions: Список вопросов.

    Returns:
        Список сгенерированных ответов.
    """
    answers: list[str] = []
    for question in questions:
        messages = [
            {"role": "system", "content": _GENERATION_SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ]
        answers.append(await client.generate(messages))
    return answers


async def evaluate_generation(
    judge_client: JudgeClient,
    generation_client: PolzaClient,
    qa: list[dict[str, str]],
) -> tuple[float, float, list[GenerationDetail]]:
    """Оценивает генерацию LLM-судьёй по релевантности и фактической точности.

    Args:
        judge_client: Клиент LLM-судьи.
        generation_client: Клиент генерации.
        qa: Список вопросов и эталонных ответов.

    Returns:
        Кортеж из средних значений relevance, factual_correctness и деталей.
    """
    subset = qa[:GENERATION_EVAL_COUNT]
    questions = [item["question"] for item in subset]
    answers = await _generate_answers(generation_client, questions)

    judge_items = [
        {"question": item["question"], "answer": answers[index], "reference": item["answer"]}
        for index, item in enumerate(subset)
    ]
    scores: list[JudgeScore] = await judge_client.judge_batch(judge_items)

    relevance_total = 0.0
    factual_total = 0.0
    details: list[GenerationDetail] = []
    for item, answer, score in zip(subset, answers, scores, strict=True):
        relevance_total += score["relevance"]
        factual_total += score["factual_correctness"]
        details.append(
            {
                "question": item["question"],
                "reference": item["answer"],
                "answer": answer,
                "relevance": score["relevance"],
                "factual_correctness": score["factual_correctness"],
            }
        )

    count = len(subset)
    return relevance_total / count, factual_total / count, details


def _write_report(
    recall: float,
    precision: float,
    retrieval_details: list[EvalDetail],
    generation: tuple[float, float, list[GenerationDetail]] | None,
) -> None:
    """Записывает отчёт об оценке в Markdown.

    Args:
        recall: Средний Context Recall.
        precision: Средний Context Precision.
        retrieval_details: Детали по каждому вопросу retrieval.
        generation: Метрики генерации и детали, либо ``None``.
    """
    lines = [
        "# Отчёт о качестве retrieval (RAGAS)",
        "",
        f"- Context Recall (полнота): **{recall:.3f}**",
        f"- Context Precision (точность): **{precision:.3f}**",
        f"- Порог прохождения: **{THRESHOLD}**",
        f"- Количество вопросов: {len(retrieval_details)}",
        "",
        "## Детали retrieval",
        "",
        "| Вопрос | Релевантный SKU | Найден | Ранг | Recall | Precision |",
        "|---|---|---|---|---|---|",
    ]
    for item in retrieval_details:
        found = "Да" if item["rank"] > 0 else "Нет"
        lines.append(
            f"| {item['question']} | {item['relevant_sku']} | {found} | "
            f"{item['rank']} | {item['recall']:.2f} | {item['precision']:.2f} |"
        )

    if generation is not None:
        relevance, factual, generation_details = generation
        lines.extend(
            [
                "",
                "# Отчёт о качестве генерации (LLM Judge)",
                "",
                f"- Answer Relevance (релевантность ответа): **{relevance:.3f}**",
                f"- Factual Correctness (фактическая точность): **{factual:.3f}**",
                f"- Порог прохождения: **{THRESHOLD}**",
                f"- Количество вопросов: {len(generation_details)}",
                "",
                "## Детали генерации",
                "",
                "| Вопрос | Эталонный ответ | Сгенерированный ответ | Relevance | Factual |",
                "|---|---|---|---|---|",
            ]
        )
        for gen_item in generation_details:
            reference = gen_item["reference"].replace("|", "\\|")[:80]
            answer = gen_item["answer"].replace("|", "\\|")[:80]
            lines.append(
                f"| {gen_item['question']} | {reference} | {answer} | "
                f"{gen_item['relevance']:.2f} | {gen_item['factual_correctness']:.2f} |"
            )

    (DATA_DIR / REPORT_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_argument_parser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов командной строки.

    Returns:
        Настроенный экземпляр :class:`argparse.ArgumentParser`.
    """
    parser = argparse.ArgumentParser(description="Оценка качества retrieval и генерации")
    parser.add_argument(
        "--judge",
        action="store_true",
        help="Запустить оценку генерации через LLM-судью",
    )
    return parser


async def main() -> None:
    """Точка входа: вычисляет метрики, пишет отчёт и падает при низком качестве."""
    args = _build_argument_parser().parse_args()
    recall, precision, retrieval_details = await evaluate()

    generation: tuple[float, float, list[GenerationDetail]] | None = None
    if args.judge:
        from app.core.config import llm_settings

        generation_client = PolzaClient(
            api_key=llm_settings.LLM_API_KEY,
            base_url=llm_settings.LLM_BASE_URL,
            model=llm_settings.LLM_MODEL,
            timeout=llm_settings.LLM_TIMEOUT_SECONDS,
        )
        judge_client = JudgeClient(
            api_key=llm_settings.LLM_API_KEY,
            base_url=llm_settings.LLM_BASE_URL,
            model=JUDGE_MODEL,
        )
        relevance, factual, generation_details = await evaluate_generation(
            judge_client, generation_client, _load_qa()
        )
        generation = (relevance, factual, generation_details)

    _write_report(recall, precision, retrieval_details, generation)
    logger.info("Context Recall: %.3f, Context Precision: %.3f", recall, precision)

    failures: list[tuple[str, float]] = []
    if recall < THRESHOLD:
        failures.append(("Context Recall", recall))
    if precision < THRESHOLD:
        failures.append(("Context Precision", precision))
    if generation is not None:
        relevance, factual, _ = generation
        logger.info("Answer Relevance: %.3f, Factual Correctness: %.3f", relevance, factual)
        if relevance < THRESHOLD:
            failures.append(("Answer Relevance", relevance))
        if factual < THRESHOLD:
            failures.append(("Factual Correctness", factual))

    if failures:
        for name, value in failures:
            logger.error("Метрика %s ниже порога %.2f: %.3f", name, THRESHOLD, value)
        sys.exit(1)
    logger.info("Все метрики соответствуют порогу %.2f", THRESHOLD)


if __name__ == "__main__":
    asyncio.run(main())
