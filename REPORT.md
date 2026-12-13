# Практика 7. CI для Iris API

CI выполнен в GitHub Actions. Workflow находится в [`.github/workflows/ci.yml`](.github/workflows/ci.yml), проверка запуска API — в [`smoke_test.py`](smoke_test.py).

- [Общий репозиторий практик 5–7](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7)
- [Pull request № 1](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/pull/1)
- [Диагностический запуск Python и Poetry](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49004817864)
- [Успешный запуск после слияния в main](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49081974626), коммит `e1894a3d47022691ea103635d3bcacdb83f76cda`

## Окружение и порядок проверок

Используется GitHub-hosted runner `ubuntu-24.04`. Python jobs выполняются в контейнере `python:3.12.12-slim` с Poetry `2.5.1`. Зависимости устанавливаются из общего `poetry.lock`. Для сборки на Linux-runner запускается Docker CE `29.6.1` с Buildx `0.30.1` и драйвером `docker`.

```text
Choose workflow checks
          ├── Ruff ───┐
          └── pytest ─┴── Docker build and smoke test
```

Ruff проверяет код и форматирование. pytest проверяет обучение и API. Порог покрытия пакета `app` — 80%. При локальной проверке прошли 16 тестов, покрытие составило 93,94%. Синтаксис итогового `ci.yml` проверен через `actionlint`.

## Блокирующие проверки

| Проверка | Как вызвано падение | Результат | Исправление |
|---|---|---|---|
| Ruff | В `smoke_test.py` добавлен неиспользуемый `import os` | Ruff вернул `F401`, pytest прошёл, Docker пропущен | Импорт удалён отдельным коммитом |
| pytest | В `test_health` ожидаемый статус заменён с `ok` на `wrong` | `test_health` упал, Ruff прошёл, Docker пропущен | Ожидание `ok` восстановлено отдельным коммитом |

- [Намеренное падение Ruff](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49080039958)
- [Намеренное падение pytest](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49080538910)
- [Успешный запуск после исправления pytest](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49080650054)

## Кеш и отчёты

Кеш содержит загруженные Poetry-пакеты. Ключ зависит от `poetry.lock`, версии Python и имени проверки. `.venv` создаётся для каждой job отдельно. На коммите `b33408d` обе попытки с восстановленным кешем показали время установки зависимостей 3,549 с и 2,222 с соответственно. [Запуск для сравнения](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49078946302)

[Вставить результат после удаления кеша: номер попытки, `Cache not found`, время `poetry install` и итоговый статус workflow.]

Артефакты содержат результаты конкретного запуска. В `test-and-coverage-reports` сохраняются JUnit `junit.xml`, Cobertura `coverage.xml` и HTML-отчёт `html/index.html`. Срок хранения — 14 дней. Отчёт JUnit сохранился и при намеренном падении pytest. [Артефакты успешного запуска](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49081974626/artifacts/16662388545)

## Сборка и smoke test

Docker-job запускается после успешных Ruff и pytest. Она собирает `iris-trainer` из `Dockerfile.train` и `iris-api` из `Dockerfile`, присваивая обоим тег с SHA коммита. Обучающий контейнер записывает модель и метрики во временный volume. Сервис подключает тот же volume только для чтения.

Успешная сборка подтверждает, что образ создан. Smoke test дополнительно подтверждает, что сервис загрузил модель и отвечает на `GET /health` кодом `200`, статусом `ok` и версией модели из текущего обучения. Имена временных контейнеров и volume зависят от ID запуска и номера попытки. При выходе из шага они удаляются.

## Проверка событий

| Событие | Наблюдаемый результат |
|---|---|
| Push в `feature/ci` до открытия PR | Все проверки прошли. [Запуск](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49081221639) |
| Push в `feature/ci` при открытом PR | В записи `push` отработала только job выбора, основные проверки пропущены. [Запуск push](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49081754601) |
| Событие `pull_request` после того же push | Ruff, pytest и Docker прошли. Полный набор проверок выполнен один раз. [Запуск PR](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49081758148) |
| Слияние в `main` | Все проверки прошли. [Запуск main](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49081974626) |
| Push тега `v0.1.0` | Все проверки прошли на том же коммите. [Запуск тега](https://github.com/LukyanovD/mlops-iris-lukyanov-practice5-7/actions/runs/49082449780) |