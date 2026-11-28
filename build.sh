#!/usr/bin/env bash
# Build a single-file Linux executable in dist/worktimer
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip pyinstaller
.venv/bin/pyinstaller --noconfirm --clean --onefile --windowed \
  --name worktimer \
  --add-data "worktimer/icon.png:." \
  run.py
echo "Built: dist/worktimer"
