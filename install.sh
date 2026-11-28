#!/usr/bin/env bash
# Install dist/worktimer for the current user, with a menu entry and icon.
#   ./install.sh               install / update
#   ./install.sh --autostart   also start it at login, hidden in the panel
set -euo pipefail
cd "$(dirname "$0")"
[ -x dist/worktimer ] || ./build.sh
BIN="$HOME/.local/bin/worktimer"
APPS="$HOME/.local/share/applications"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"

install -Dm755 dist/worktimer "$BIN"
install -Dm644 worktimer/icon.png "$HOME/.local/share/icons/hicolor/256x256/apps/worktimer.png"
install -Dm644 assets/worktimer.svg "$HOME/.local/share/icons/hicolor/scalable/apps/worktimer.svg"
mkdir -p "$APPS"
# absolute icon path: the menu shows it even when the icon theme cache is stale
ICON="$HOME/.local/share/icons/hicolor/scalable/apps/worktimer.svg"
sed -e "s|^Exec=.*|Exec=$BIN|" -e "s|^Icon=.*|Icon=$ICON|" assets/worktimer.desktop > "$APPS/worktimer.desktop"
update-desktop-database "$APPS" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
echo "Installed: $BIN (menu: Worktimer)"

if [ "${1:-}" = "--autostart" ]; then
  mkdir -p "$AUTOSTART"
  sed -e "s|^Exec=.*|Exec=$BIN --hidden|" -e "s|^Icon=.*|Icon=$ICON|" assets/worktimer.desktop > "$AUTOSTART/worktimer.desktop"
  printf 'X-GNOME-Autostart-enabled=true\nX-GNOME-Autostart-Delay=5\n' >> "$AUTOSTART/worktimer.desktop"
  echo "Autostart: $AUTOSTART/worktimer.desktop (starts hidden in the panel at login)"
fi
