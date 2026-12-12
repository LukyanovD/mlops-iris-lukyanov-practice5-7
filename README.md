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