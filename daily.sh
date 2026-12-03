#!/usr/bin/env bash
# Daily clip run (Linux / macOS version of daily.ps1). Output: clips/<date>/ in the project folder.
# Schedule it with ./register-task.sh, or run it by hand: ./daily.sh --clips 10 --videos 3
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/server"
exec "$ROOT/.venv/bin/python" daily.py "$@"
