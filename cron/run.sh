#!/usr/bin/env bash
# Activate venv and run the fetch script. Designed to be called by cron.
# Append output to logs/fetch_rate.log in the project root.

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LOG_FILE="$PROJECT_DIR/logs/fetch_rate.log"

mkdir -p "$PROJECT_DIR/logs"
cd "$PROJECT_DIR"
source "$PROJECT_DIR/.venv/bin/activate"

python scripts/run_fetch.py >> "$LOG_FILE" 2>&1
