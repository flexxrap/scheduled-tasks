# ScheduledTasks Runner

[![CI](https://github.com/flexxrap/scheduled-tasks/actions/workflows/ci.yml/badge.svg)](https://github.com/flexxrap/scheduled-tasks/actions/workflows/ci.yml)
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
- [x] Phase 3 — systemd timer
- [x] Phase 4 — Celery Beat + CI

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

## Вариант 2 — systemd timer

Два файла: `.service` описывает что запускать, `.timer` — когда. systemd сам
следит за состоянием, ведёт структурированный лог через journald и умеет
запускать пропущенные задачи после перезагрузки (`Persistent=true`).

### Установка

```bash
# 1. Вставь реальный путь к проекту вместо /opt/scheduled-tasks
sed -i "s|/opt/scheduled-tasks|$(pwd)|g" systemd/fetch-rate.service

# 2. Скопируй юниты
sudo cp systemd/fetch-rate.service /etc/systemd/system/
sudo cp systemd/fetch-rate.timer   /etc/systemd/system/

# 3. Перезагрузи конфиги и запусти таймер
sudo systemctl daemon-reload
sudo systemctl enable --now fetch-rate.timer

# Проверь, что таймер активен и видно следующее срабатывание
systemctl status fetch-rate.timer
```

### Логи

```bash
# Следить за логами в реальном времени
journalctl -u fetch-rate.service -f

# Последние 50 строк
journalctl -u fetch-rate.service -n 50

# Все запуски с момента последней загрузки
journalctl -u fetch-rate.service -b

# Только ошибки
journalctl -u fetch-rate.service -p err
```

### Плюсы и минусы

| | |
|---|---|
| ✅ | Структурированный лог через journald — фильтрация, приоритеты, временны́е метки |
| ✅ | `Persistent=true` — пропущенный запуск выполнится сразу после перезагрузки |
| ✅ | `After=network-online.target` — не стартует пока нет сети |
| ✅ | `systemctl status` сразу показывает статус и код последнего выхода |
| ❌ | Два файла вместо одной строки crontab |
| ❌ | Требует root для установки в `/etc/systemd/system/` |
| ❌ | Только Linux |

**Когда использовать**: задачи на Linux-сервере, где важно видеть историю
запусков, получить нотификацию при сбое (`OnFailure=`), или гарантировать
запуск после перезагрузки.

## Вариант 3 — Celery Beat

Celery Beat — это планировщик внутри самого Celery. Beat кладёт задачу в
Redis-очередь по расписанию, один или несколько воркеров забирают её и
выполняют. Задача — та же `fetch_rate()` из `shared/`, обёрнутая в
`@app.task` в `celery/tasks.py`.

Beat и воркер запускаются как отдельные процессы. Для локального запуска
поднимает всё `docker-compose.yml` (redis + worker + beat).

### Запуск через Docker

```bash
cp .env.example .env
docker compose up --build
```

Worker и Beat стартуют автоматически вместе с Redis.

### Запуск вручную (без Docker)

```bash
# В одном терминале — воркер
PYTHONPATH=celery:. celery -A celery_app worker --loglevel=info

# В другом — beat (планировщик)
PYTHONPATH=celery:. celery -A celery_app beat --loglevel=info
```

`PYTHONPATH=celery:.` нужен, чтобы Python видел `celery_app.py` (из папки
`celery/`) и `shared/` (из корня проекта) — без конфликта с пакетом
`celery`.

### Мониторинг через Flower

```bash
pip install flower
PYTHONPATH=celery:. celery -A celery_app flower
# открой http://localhost:5555 — список задач, статусы, история
```

### Плюсы и минусы

| | |
|---|---|
| ✅ | Retry из коробки — `@app.task(autoretry_for=(Exception,), max_retries=3)` |
| ✅ | Несколько воркеров — горизонтальное масштабирование |
| ✅ | Flower UI — видно каждый запуск, очередь, время выполнения |
| ✅ | Разные задачи в одном приложении с разными расписаниями |
| ❌ | Нужен Redis (или другой брокер) |
| ❌ | Два отдельных процесса (worker + beat) вместо одной строки crontab |
| ❌ | Избыточно для одной простой задачи на одном сервере |

**Когда использовать**: несколько задач с разными расписаниями, нужен retry
при сбоях, планируется масштабирование на несколько воркеров, или важен
визуальный мониторинг.

## Сравнение подходов

| | cron | systemd timer | Celery Beat |
|---|---|---|---|
| Зависимости | нет | нет (только Linux) | Redis + Celery |
| Retry при сбое | ❌ | через `Restart=` | ✅ встроенный |
| Логи | файл / syslog | journald (структур.) | stdout / Flower |
| Мониторинг | ❌ | `systemctl status` | Flower UI |
| Несколько воркеров | ❌ | ❌ | ✅ |
| Пропущенный запуск | пропущен | наверстает (`Persistent=true`) | зависит от конфига |
| Сложность настройки | ⭐ | ⭐⭐ | ⭐⭐⭐ |
| **Когда выбрать** | Простая задача, один сервер, не критична потеря запуска | Linux-сервер, важна надёжность и видимость состояния | Много задач, нужен retry, масштабирование или мониторинг |

## Тесты

```bash
pip install -r requirements-dev.txt
pytest
```

Тесты покрывают `shared/fetch_rate.py` — HTTP-запрос замокан через
`unittest.mock`, SQLite проверяется через `tmp_path` (реальная БД во временной
папке). Redis и Celery в тестах не нужны.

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
