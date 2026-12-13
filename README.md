## Практика 5. Обучение Iris в Docker

### Окружение и тесты

Локальные тесты используют Python 3.12 и Poetry 2.5.1. Образ собран на `python:3.12.12-slim` с Docker Engine 29.6.1.

```powershell
poetry install --with test --no-root
poetry run python -m pytest -q
```

Результат — `7 passed in 1.65s`. Тесты проверяют создание и структуру метрик, сохранение и загрузку модели, предсказание, чтение переменных окружения и отказ при неверных настройках.

### Сборка и проверка образа

```powershell
docker build -f Dockerfile.train -t iris-trainer:1.0 .
docker image inspect iris-trainer:1.0
docker image history iris-trainer:1.0
docker run --rm --entrypoint id iris-trainer:1.0
```

- Сборка завершилась успешно за 143,9 с.
- `inspect` показал пользователя `10001:10001`, рабочий каталог `/app` и команду `["python", "train_model.py"]`.
- `history` показал, что `pyproject.toml` и `poetry.lock` копируются перед установкой зависимостей, а `train_model.py` — после неё. При изменении только скрипта слой зависимостей можно переиспользовать.
- `id` вернул `uid=10001(appuser) gid=10001(appuser) groups=10001(appuser)`.

### Запуск с именованным volume

```powershell
docker volume create iris-models
docker run --rm --mount "type=volume,source=iris-models,target=/app/models" iris-trainer:1.0
docker run --rm --mount "type=volume,source=iris-models,target=/app/models,readonly" --entrypoint ls iris-trainer:1.0 -l /app/models
```

Запуск завершился с кодом `0`. После удаления контейнера в `iris-models` остались `iris_random_forest.joblib` и `metrics.json`. Этот volume используется для запуска сервиса в практике 6.

Сохранение метрик:

```powershell
New-Item -ItemType Directory -Force reports
docker run --rm --mount "type=volume,source=iris-models,target=/app/models,readonly" --entrypoint cat iris-trainer:1.0 /app/models/metrics.json | Set-Content -Encoding ascii .\reports\metrics-default.json
```

### Запуск с bind mount

```powershell
New-Item -ItemType Directory -Force models
docker run --rm --mount "type=bind,source=$((Resolve-Path .\models).Path),target=/app/models" -e N_ESTIMATORS=50 -e RANDOM_STATE=7 iris-trainer:1.0
Get-ChildItem .\models
Copy-Item .\models\metrics.json .\reports\metrics-alternative.json
```

Запуск завершился с кодом `0`. Модель и метрики сохранились в локальной папке `models/`.

### Сравнение результатов

| Запуск | `N_ESTIMATORS` | `RANDOM_STATE` | `TEST_SIZE` | Train / test | Accuracy | Отчёт |
|---|---:|---:|---:|---:|---:|---|
| По умолчанию, volume | 100 | 42 | 0.3 | 105 / 45 | 0.8889 | [metrics-default.json](reports/metrics-default.json) |
| Альтернативный, bind mount | 50 | 7 | 0.3 | 105 / 45 | 0.9556 | [metrics-alternative.json](reports/metrics-alternative.json) |

Во втором запуске модель правильно классифицировала 43 из 45 объектов, в первом — 40 из 45. Вместе с числом деревьев изменился `RANDOM_STATE`, поэтому модели оценивались на разных тестовых выборках. По этим двум запускам нельзя определить эффект одного только числа деревьев.


## Практика 6. Сервис Iris на FastAPI

Сервис загружает `iris_random_forest.joblib` и `metrics.json` один раз при старте. При локальном запуске файлы берутся из `models/`, заполненной вторым запуском практики 5. В Docker используется volume `iris-models` с файлами первого запуска.

### Локальная проверка и запуск

```powershell
poetry install --with test --no-root
poetry run python -m pytest -q
poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Результат тестов — `16 passed, 1 warning in 1.95s`. Тесты API обучают модель во временной папке и передают её путь через `MODEL_DIR`.

### Сборка и запуск в Docker

Оба образа используют общий `poetry.lock`. Для запуска сервиса нужен volume `iris-models`, заполненный командой обучения из практики 5.

```powershell
docker build -f Dockerfile.train -t iris-trainer:1.0 .
docker build -f Dockerfile -t iris-api:1.0 .
docker run --rm --entrypoint id iris-api:1.0
docker run --rm --name iris-api -p 127.0.0.1:8000:8000 --mount "type=volume,source=iris-models,target=/app/models,readonly" iris-api:1.0
```

Сервис настроен на запуск от пользователя с UID и GID `10001`. Volume с моделью подключается только для чтения. После запуска контейнера следующие запросы выполняются из второго терминала.

### Проверка HTTP API

Проверка готовности:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health | ConvertTo-Json
```

Одиночное предсказание:

```powershell
$sample = '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/predict -ContentType "application/json" -Body $sample | ConvertTo-Json
```

Батч из двух объектов:

```powershell
$batch = '{"items":[{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2},{"sepal_length":6.3,"sepal_width":3.3,"petal_length":6.0,"petal_width":2.5}]}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/predict-batch -ContentType "application/json" -Body $batch | ConvertTo-Json -Depth 4
```

Проверка Swagger UI:

```powershell
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/docs).StatusCode
```

При запуске контейнера `/health`, `/api/v1/predict` и `/docs` вернули `200 OK`. `/health` вернул `status: "ok"` и `model_version: "1.0.0"`. Одиночное предсказание вернуло ту же версию модели. Порядок ответов батча и один вызов модели для всего батча проверены автоматически в `test_batch_preserves_order`.


## Практика 7. GitHub Actions

Workflow [`Iris CI`](.github/workflows/ci.yml) проверяет Ruff и pytest, собирает оба Docker-образа и проверяет запуск API на модели, обученной в CI. Ссылки на запуски и результаты приведены в [REPORT.md](REPORT.md).

Локальный запуск проверок:

```powershell
poetry install --with test,dev --no-root
poetry run ruff check app tests train_model.py smoke_test.py
poetry run ruff format --check app tests train_model.py smoke_test.py
poetry run python -m pytest -q --cov=app --cov-fail-under=80
```