#!/usr/bin/env bash
# Linux / macOS version of register-task.ps1: adds a crontab line that runs daily.sh every day at 08:00 local time.
# Unlike Windows Task Scheduler, cron does not catch up on a run missed while the machine was off or asleep.
# To remove: crontab -e and delete the line ending in "# clipper-daily".
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
LINE="0 8 * * * cd \"$ROOT\" && ./daily.sh >> \"$ROOT/clips/cron.log\" 2>&1  # clipper-daily"
mkdir -p "$ROOT/clips"
( crontab -l 2>/dev/null | grep -v '# clipper-daily' || true; echo "$LINE" ) | crontab -
echo "Scheduled: $LINE"
