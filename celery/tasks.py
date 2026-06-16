from celery_app import app
from shared.fetch_rate import fetch_rate


@app.task
def fetch_rates() -> list[str]:
    rows = fetch_rate()
    return [f"{r['base']}/{r['currency']}: {r['rate']}" for r in rows]
