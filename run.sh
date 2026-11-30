#!/usr/bin/env bash
# Start Clipper at http://127.0.0.1:8000/youtube-clip-maker (Linux / macOS version of run.ps1)
# Optional: export ANTHROPIC_API_KEY=... to let Claude pick the moments
# Optional: export CLIPPER_WHISPER_MODEL=small (default "base"; larger = more accurate, slower)
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -d .venv ]]; then
    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
fi
cd server
exec ../.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port "${PORT:-8000}"
