#!/usr/bin/env bash
# Install dist/worktimer for the current user, with a menu entry and icon
set -euo pipefail
cd "$(dirname "$0")"
[ -x dist/worktimer ] || ./build.sh
install -Dm755 dist/worktimer "$HOME/.local/bin/worktimer"
install -Dm644 worktimer/icon.png "$HOME/.local/share/icons/hicolor/256x256/apps/worktimer.png"
install -Dm644 assets/worktimer.svg "$HOME/.local/share/icons/hicolor/scalable/apps/worktimer.svg"
sed "s|^Exec=.*|Exec=$HOME/.local/bin/worktimer|" assets/worktimer.desktop \
  > "$HOME/.local/share/applications/worktimer.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
echo "Installed: ~/.local/bin/worktimer (menu: Worktimer)"
