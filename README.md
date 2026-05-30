# Document Extractor

Извлечение **сокращений** и **терминов с определениями** из скан-PDF в PostgreSQL.

## Быстрый старт

```bash
cp .env.example .env   # для Docker Compose (подставляет переменные в контейнеры)
docker compose up --build
```

Конфигурация worker/migrate читается **только из переменных окружения** процесса
(Kubernetes Secret, `environment:` в Compose и т.д.). Файл `.env` приложение напрямую не открывает.

PDF-файлы кладите в `./books/`. Логи worker: `./logs/worker.log`.

Verbose-логи:

```bash
LOG_LEVEL=DEBUG docker compose up worker
```

Повторный запуск worker:

```bash
docker compose run --rm worker
```

## Сервисы

| Сервис | Назначение |
|--------|------------|
| `postgres` | PostgreSQL 16 |
| `vllm` | Qwen3.5-4B (OpenAI-compatible API) |
| `migrate` | Alembic migrations (one-shot) |
| `worker` | PDF processing (one-shot) |

## Примеры SQL

```sql
SELECT a.abbreviation, a.expansion, a.page_number
FROM abbreviations a
JOIN documents d ON d.id = a.document_id
WHERE d.filename = 'example.pdf';

SELECT t.item_number, t.term, t.definition, t.page_number
FROM terms t
JOIN documents d ON d.id = t.document_id
WHERE d.filename = 'example.pdf';
```

## Локальные тесты

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src pytest
```

## Кэш Hugging Face (vLLM)

По умолчанию модель кэшируется в Docker volume `hf_cache` (ничего на хосте настраивать не нужно).

Чтобы хранить веса на хосте или переиспользовать уже скачанный кэш, в `.env`:

```env
HF_CACHE_HOST_PATH=./hf_cache
# или уже существующий кэш:
# HF_CACHE_HOST_PATH=/home/you/.cache/huggingface
```

В контейнере vLLM кэш всегда в `/root/.cache/huggingface`.  
`HF_CACHE_HOST_PATH` — путь на хосте; если не задан, используется Docker volume `hf_cache`.

## TLS / SSL (опционально)

По умолчанию всё работает **без TLS** (демо из коробки).

Для production-подобного режима в `.env`:

```env
POSTGRES_SSL_ENABLED=true
POSTGRES_SSL_CA_CERT=/app/certs/postgres/ca.crt

VLLM_SSL_ENABLED=true
VLLM_SSL_CA_CERT=/app/certs/vllm/ca.crt
VLLM_BASE_URL=https://vllm:8000/v1
```

Опционально — mutual TLS (клиентский сертификат):

```env
POSTGRES_SSL_CERT=/app/certs/postgres/client.crt
POSTGRES_SSL_KEY=/app/certs/postgres/client.key
```

Готовый overlay для Docker (серверные сертификаты Postgres + vLLM):

```bash
docker compose -f docker-compose.yml -f docker-compose.ssl.yml up --build
```

См. `docker-compose.ssl.yml` и закомментированные пути в `.env.example`.

## Переменные окружения

См. `.env.example` (шаблон). В production задавайте те же ключи через ConfigMap/Secret или `environment` в манифесте.
