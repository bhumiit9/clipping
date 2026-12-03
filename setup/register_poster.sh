#!/usr/bin/env bash
# Linux / macOS version of register_poster.ps1: a crontab line that runs the API poster every 10 minutes while
# this computer is on. It only posts what you approved (reels/post_api.py approve), when its time has come.
# Run once:  ./setup/register_poster.sh      Remove: crontab -e and delete the line ending in "# clipper-poster".
# See what it will do with:  .venv/bin/python -P reels/post_api.py status
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LINE="*/10 * * * * cd \"$ROOT\" && .venv/bin/python -P reels/post_api.py run >> \"$ROOT/poster.log\" 2>&1  # clipper-poster"
( crontab -l 2>/dev/null | grep -v '# clipper-poster' || true; echo "$LINE" ) | crontab -
echo "Registered: $LINE"
