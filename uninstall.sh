#!/usr/bin/env bash
set -euo pipefail
rm -f "$HOME/.local/bin/worktimer" \
      "$HOME/.local/share/applications/worktimer.desktop" \
      "$HOME/.local/share/icons/hicolor/256x256/apps/worktimer.png" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/worktimer.svg"
echo "Removed. Settings stay in ~/.config/worktimer/"
