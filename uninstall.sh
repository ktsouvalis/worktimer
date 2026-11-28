#!/usr/bin/env bash
set -euo pipefail
pkill -x worktimer 2>/dev/null || true
rm -f "$HOME/.local/bin/worktimer" \
      "$HOME/.local/share/applications/worktimer.desktop" \
      "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/worktimer.desktop" \
      "$HOME/.local/share/icons/hicolor/256x256/apps/worktimer.png" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/worktimer.svg"
echo "Removed. Settings stay in ~/.config/worktimer/"
