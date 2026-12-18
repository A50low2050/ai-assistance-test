# Асинхронный парсер каталога товаров

Высоконагруженный асинхронный парсер каталога товаров на `asyncio` + `aiohttp`.
Собирает с каждой карточки товара: название, цену, остаток, артикул, описание
и характеристики, валидирует их через `pydantic` и сохраняет в JSON.

Целевой ресурс: https://beautyservice.ru/catalog/dlya_volos/kraska_dlya_volos/

## Установка

Требуется Python 3.12.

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

## Запуск

Сбор всех товаров со всех страниц каталога:

```bash
python -m main --max-pages 0 --concurrency 10
```

Результат сохраняется в `output/products.json`, а битые ссылки (HTTP 404) —
в `output/broken_links.json`.

| Параметр         | Описание                                              | По умолчанию |
|------------------|-------------------------------------------------------|--------------|
| `--url`          | URL каталога                                          | целевой URL  |
| `--max-pages`    | максимум страниц каталога (`0` — без ограничения)     | `1`          |
| `--max-products` | максимум товаров (`0` — без ограничения)              | `0`          |
| `--concurrency`  | число одновременных запросов (semaphore)              | `5`          |
| `--retries`      | число повторных попыток при сетевой ошибке            | `3`          |
| `--timeout`      | таймаут одного запроса, сек                           | `20`         |
| `--output`       | путь к выходному JSON                                 | `output/products.json` |

## Проверка кода

```bash
ruff format .          # форматирование
ruff check .           # линт
mypy                   # статическая типизация
pytest -v              # тесты
```

## CI и pre-commit

Проверки запускаются автоматически:

- **GitHub Actions** (`.github/workflows/ci.yml`) — `ruff format --check`,
  `ruff check`, `mypy` и `pytest` на push в ветки `main`/`dev` и в pull request.
- **pre-commit** (`.pre-commit-config.yaml`) — `ruff format`, `ruff check --fix`
  и `mypy` перед каждым коммитом (после `pre-commit install`).

## Структура

Вся бизнес-логика находится в директории `parser/`:

- `base.py` — абстрактный класс `BaseParser` (шаблонный метод).
- `beauty_service.py` — конкретный парсер beautyservice.ru.
- `schemas.py` — pydantic-схемы.
- `exceptions.py` — исключения и асинхронный контекстный менеджер с retry.
- `utils.py` — HTTP-клиент, семафор, нормализация значений, декоратор замера времени.
- `logger.py` — настройка логгера.
