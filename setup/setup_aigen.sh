#!/usr/bin/env bash
# Linux / macOS version of setup_aigen.ps1: installs the open-higgsfield-skills pack (MIT) for ORGANIC posts only,
# at the reviewed commit, into vendor/open-higgsfield-skills, and copies its skills to aigen/.claude/skills.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DST="$ROOT/vendor/open-higgsfield-skills"
COMMIT=5a1a2d492540d349a2d84d413e4b71f88aa94519   # reviewed 30 Nov 2026
[[ -d "$DST/.git" ]] || git clone https://github.com/mojomast/open-higgsfield-skills "$DST"
git -C "$DST" fetch --quiet origin
git -C "$DST" checkout --quiet "$COMMIT"
mkdir -p "$ROOT/aigen/.claude/skills"
cp -R "$DST/skills/." "$ROOT/aigen/.claude/skills/"
echo "Installed $(find "$ROOT/aigen/.claude/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ') skills."
echo "Next: open Claude Code in $ROOT/aigen and read README.md there."
