import os

from celery import Celery
from celery.schedules import crontab

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

app = Celery("scheduled_tasks", broker=REDIS_URL, backend=REDIS_URL)

app.conf.beat_schedule = {
    "fetch-rates-hourly": {
        "task": "tasks.fetch_rates",
        "schedule": crontab(minute=0),  # every hour at :00
    },
}
app.conf.timezone = "UTC"
