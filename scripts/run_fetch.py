"""Entry point: run once, log results. Called by cron/systemd/Celery."""
import datetime
import sys

from shared.fetch_rate import fetch_rate


def main() -> None:
    ts = datetime.datetime.utcnow().isoformat(timespec="seconds")
    print(f"[{ts}] Fetching exchange rates...")
    try:
        rows = fetch_rate()
        for row in rows:
            print(f"  {row['base']}/{row['currency']}: {row['rate']}")
        print(f"[{ts}] Done. Saved {len(rows)} rate(s).")
    except Exception as e:
        print(f"[{ts}] Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
