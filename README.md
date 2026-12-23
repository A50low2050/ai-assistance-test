# AI Assistance Test

Асинхронный проект из двух частей:

1. **Парсер каталога** товаров (beautyservice.ru) на `asyncio` + `aiohttp`:
   собирает название, цену, остаток, артикул, описание и характеристики,
   генерирует эмбеддинги и сохраняет данные в PostgreSQL 17 + pgvector.
2. **REST API** на FastAPI для получения контекста из БД и генерации ответов
   через LLM (qwen/qwen3.5-9b, OpenAI-совместимый API Polza).

Целевой ресурс парсера: https://beautyservice.ru/catalog/dlya_volos/kraska_dlya_volos/

## Запуск через Docker (рекомендуется)

Требуется Docker и Docker Compose.

```bash
git clone https://github.com/A50low2050/ai-assistance-test.git
cd ai-assistance-test

cp .env.example .env   # заполните значения (POSTGRES_*, HF_TOKEN, LLM_API_KEY, LLM_BASE_URL)

docker compose up -d --build
```

Поднимутся два контейнера: PostgreSQL (`db`) и FastAPI-приложение (`app`),
которое стартует после того, как база станет здоровой.

После запуска:

| Что | Адрес |
|-----|-------|
| API | http://localhost:8025 |
| Интерактивная документация (Swagger UI) | http://localhost:8025/docs |
| Альтернативная документация (ReDoc) | http://localhost:8025/redoc |
| Проверка статуса | http://localhost:8025/v1/health |

Основные маршруты API:

| Метод | Путь | Назначение |
|-------|------|------------|
| `GET`  | `/v1/health`            | проверка статуса сервиса |
| `POST` | `/v1/products/search`   | поиск товаров по контексту из БД |
| `POST` | `/v1/products/generate` | генерация ответа моделью ИИ (контекст берётся из БД автоматически) |

Остановить контейнеры (с удалением данных):

```bash
docker compose down -v
```

## Локальная разработка (без Docker)

Требуется Python 3.12 и Docker (для PostgreSQL).

```bash
git clone https://github.com/A50low2050/ai-assistance-test.git
cd ai-assistance-test

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
pre-commit install
```

Скопируйте `.env.example` в `.env` и заполните значения.

### База данных

```bash
docker compose up -d ai-assistance-test
```

### Запуск API

```bash
uvicorn app.main:app --reload --port 8025
```

Документация доступна на http://localhost:8025/docs.

### Запуск парсера

Сбор всех товаров со всех страниц каталога:

```bash
python -m parser.main --max-pages 0 --concurrency 10
```

Без БД (только JSON): `python -m parser.main --max-pages 0 --no-db`.

| Параметр | Описание | По умолчанию |
|----------|----------|--------------|
| `--url` | URL каталога | целевой URL |
| `--max-pages` | максимум страниц каталога (`0` — без ограничения) | `1` |
| `--max-products` | максимум товаров (`0` — без ограничения) | `0` |
| `--concurrency` | число одновременных запросов | `5` |
| `--timeout` | таймаут одного запроса, сек | `20` |
| `--output` | путь к выходному JSON | `output/products.json` |

## Проверка кода

```bash
ruff format .          # форматирование
ruff check .           # линт
mypy                   # статическая типизация
pytest -v              # тесты
```

## CI и pre-commit

- **GitHub Actions** (`.github/workflows/ci.yml`) — `ruff format --check`,
  `ruff check`, `mypy`, `pytest` и сборка Docker-образа.
- **pre-commit** (`.pre-commit-config.yaml`) — `ruff format`, `ruff check --fix`
  и `mypy` перед каждым коммитом (после `pre-commit install`).

## Структура проекта

Приложение (`app/`):

- `core/` — конфигурация (`config.py`) и логгер (`logger.py`).
- `database/` — `base.py` (декларативный `Base`), `db.py` (движок и сессии).
- `models/` — ORM-модели (`products.py`).
- `repositories/` — интерфейс (`base.py`) и реализация (`product_repository.py`).
- `services/` — сервисы продуктов, контекста и генерации.
- `llm/` — эмбеддинги, промпты, клиент Polza и доменные ошибки.
- `api/` — зависимости (`deps.py`), обработчики ошибок и маршруты (`routers/`).
- `schemas/` — Pydantic v2 DTO (контракты API).

Парсер (`parser/`):

- `main.py` — точка входа CLI (`python -m parser.main`).
- `base.py` — абстрактный `BaseParser`.
- `beauty_service.py` — парсер beautyservice.ru.
- `exceptions.py` — исключения и контекстный менеджер получения страниц.
- `utils.py` — HTTP-клиент, семафор, нормализация, декоратор замера времени.

Инфраструктура:

- `docker-compose.yml` — PostgreSQL 17 + pgvector и FastAPI-приложение.
- `Dockerfile` — образ приложения на Python 3.12.
- `.dockerignore` — исключения для контекста сборки образа.
