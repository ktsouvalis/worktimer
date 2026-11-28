#!/usr/bin/env bash
# Build a single-file Linux executable in dist/worktimer
set -euo pipefail
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip pyinstaller
# gi (GTK / XApp for the panel icon) is not bundled: the app uses the system python3-gi,
# so only the standard library modules that gi imports are added here
STDLIB_FOR_GI="pkgutil inspect optparse contextlib fcntl threading warnings signal
  importlib.util importlib.machinery collections.abc __future__"
HIDDEN=(); for m in $STDLIB_FOR_GI; do HIDDEN+=(--hidden-import "$m"); done
.venv/bin/pyinstaller --noconfirm --clean --onefile --windowed \
  --name worktimer \
  --exclude-module gi "${HIDDEN[@]}" \
  --add-data "worktimer/icon.png:." \
  run.py
echo "Built: dist/worktimer"
