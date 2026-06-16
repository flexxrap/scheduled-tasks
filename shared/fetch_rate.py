import datetime
import os
import sqlite3

import requests

API_URL = "https://api.frankfurter.app/latest"


def _init_db(db_path: str) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS rates (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                base        TEXT NOT NULL,
                currency    TEXT NOT NULL,
                rate        REAL NOT NULL,
                fetched_at  TEXT NOT NULL
            )
        """)


def fetch_rate(
    base: str | None = None,
    targets: list[str] | None = None,
    db_path: str | None = None,
) -> list[dict]:
    """Fetch exchange rates and save them to SQLite. Returns saved rows."""
    base = base or os.getenv("BASE_CURRENCY", "USD")
    targets = targets or os.getenv("TARGET_CURRENCIES", "EUR,GBP,JPY").split(",")
    db_path = db_path or os.getenv("DB_PATH", "rates.db")

    resp = requests.get(API_URL, params={"from": base, "to": ",".join(targets)}, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    fetched_at = datetime.datetime.utcnow().isoformat()
    _init_db(db_path)

    rows = []
    with sqlite3.connect(db_path) as conn:
        for currency, rate in data["rates"].items():
            conn.execute(
                "INSERT INTO rates (base, currency, rate, fetched_at) VALUES (?, ?, ?, ?)",
                (base, currency, rate, fetched_at),
            )
            rows.append({"base": base, "currency": currency, "rate": rate, "fetched_at": fetched_at})

    return rows
