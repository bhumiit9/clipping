#!/usr/bin/env bash
# Linux / macOS version of setup_voice.ps1: a separate Python 3.11 environment for Chatterbox (MIT licence),
# so its own PyTorch version can't break the main .venv.   ./setup_voice.sh
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON311:-python3.11}
command -v "$PY" >/dev/null || { echo "Python 3.11 is required (Chatterbox is tested on 3.11). Set PYTHON311 to its path."; exit 1; }
[[ -d .venv-voice ]] || "$PY" -m venv .venv-voice
V=.venv-voice/bin/python
$V -m pip install --upgrade pip
if [[ "$(uname)" == "Linux" ]] && command -v nvidia-smi >/dev/null; then
    $V -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124
else
    $V -m pip install torch==2.6.0 torchaudio==2.6.0   # CPU, or Apple GPU (MPS) on a Mac
fi
$V -m pip install chatterbox-tts
mkdir -p likeness
echo "Done. Next: record 15-30 s of yourself talking, then: .venv/bin/python -P reels/voice.py enroll <recording>"
