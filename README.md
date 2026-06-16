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
- [x] Phase 2 — cron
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

## Вариант 1 — cron

Самый простой способ: cron запускает `cron/run.sh` по расписанию. Скрипт
активирует venv и вызывает `scripts/run_fetch.py`, весь вывод пишется в
`logs/fetch_rate.log`.

### Установка

```bash
chmod +x cron/run.sh

# Открой редактор crontab
crontab -e

# Добавь строку (замени путь на реальный):
0 * * * * /absolute/path/to/scheduled-tasks/cron/run.sh
```

Синтаксис crontab — пять полей перед командой: `minute hour day month weekday`.
Примеры с разными интервалами есть в `cron/crontab.example`.

### Логи

```bash
# Последние записи
tail -f logs/fetch_rate.log

# Посмотреть системный лог cron (Debian/Ubuntu)
grep CRON /var/log/syslog | tail -20
```

### Плюсы и минусы

| | |
|---|---|
| ✅ | Есть на любом Unix без установки |
| ✅ | Одна строка конфига |
| ❌ | Нет retry при падении — если скрипт упал, cron просто пропустил запуск |
| ❌ | Нет встроенного алертинга — о сбоях узнаёшь только из лога |
| ❌ | Нет зависимостей между задачами и контроля порядка запуска |

**Когда использовать**: простые одиночные задачи на одном сервере, где потеря
одного запуска не критична.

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
