#!/usr/bin/env bash
# One-time setup on Linux or macOS (the Windows steps are in README.md).
# Installs ffmpeg and the caption fonts, creates .venv and installs requirements.txt.
#   ./setup.sh
set -euo pipefail
cd "$(dirname "$0")"

if [[ "$(uname)" == "Darwin" ]]; then
    command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
    command -v ffmpeg >/dev/null || brew install ffmpeg
    # Montserrat Black is the long-video caption font; Arial and Apple Color Emoji ship with macOS
    brew list --cask font-montserrat >/dev/null 2>&1 || brew install --cask font-montserrat
elif command -v apt-get >/dev/null; then
    SUDO=""; [[ $EUID -ne 0 ]] && SUDO="sudo"
    $SUDO apt-get update -q
    # Liberation Sans stands in for Arial (same widths), Noto Color Emoji for Segoe UI Emoji
    $SUDO apt-get install -y -q ffmpeg fonts-liberation fonts-dejavu-core fonts-noto-color-emoji fonts-montserrat \
        libegl1   # libegl1: mediapipe, for the optional reels/sound_events.py
else
    echo "Install ffmpeg and a bold sans font (Liberation Sans or Arial) with your package manager, then rerun."
    command -v ffmpeg >/dev/null || exit 1
fi

PY=${PYTHON:-python3}
"$PY" -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11 or newer is required"'
[[ -d .venv ]] || "$PY" -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
echo "Done. Start the long-video engine with ./run.sh"
