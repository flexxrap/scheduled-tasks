# ScheduledTasks Runner

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)

Одна задача — три способа запустить её по расписанию. Задача простая: раз в
час забирать курсы валют через бесплатный публичный API
[frankfurter.app](https://www.frankfurter.app/) (без ключа) и записывать в
локальный SQLite. Вся логика живёт в `shared/fetch_rate.py` и не меняется ни
в одном из трёх вариантов. Меняется только то, **кто** её запускает и
**как** — cron, systemd timer или Celery Beat. Это позволяет на одном коде
увидеть реальную разницу в подходах и выбрать нужный под задачу.

## Статус

- [x] Phase 1 — shared logic + SQLite
- [ ] Phase 2 — cron
- [ ] Phase 3 — systemd timer
- [ ] Phase 4 — Celery Beat + CI

## Как устроено

```mermaid
flowchart LR
    API["frankfurter.app\n(free, no key)"] -->|GET /latest| Core["shared/fetch_rate.py"]
    Core -->|INSERT| DB[("rates.db\nSQLite")]

    Cron["cron / crontab"] -->|every hour| Script["scripts/run_fetch.py"]
    Timer["systemd timer"] -->|OnCalendar=hourly| Script
    Beat["Celery Beat"] -->|schedule| Worker["Celery Worker"]

    Script --> Core
    Worker --> Core
```

## Быстрый старт

```bash
git clone https://github.com/flexxrap/scheduled-tasks.git
cd scheduled-tasks
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python scripts/run_fetch.py
```

Пример вывода:

```
[2026-06-16T08:00:00] Fetching exchange rates...
  USD/EUR: 0.86155
  USD/GBP: 0.74509
  USD/JPY: 160.19
[2026-06-16T08:00:00] Done. Saved 3 rate(s).
```

Посмотреть последние записи в БД:

```bash
sqlite3 rates.db "SELECT * FROM rates ORDER BY id DESC LIMIT 10;"
```

## Тесты

```bash
pip install -r requirements-dev.txt
pytest
```

## Структура

```
├── shared/
│   └── fetch_rate.py      # core: fetch via API + save to SQLite
├── scripts/
│   └── run_fetch.py       # CLI wrapper — вызывается всеми тремя подходами
├── cron/                  # Phase 2: bash-обёртка + crontab.example
├── systemd/               # Phase 3: .service + .timer юниты
├── celery/                # Phase 4: celery_app.py + tasks.py + beat schedule
├── tests/
│   └── test_fetch_rate.py
└── docker-compose.yml     # Phase 4: Redis для Celery
```
