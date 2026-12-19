#!/usr/bin/env bash
# Removes the app and (with sudo) the udev rule. Your profiles/macros in ~/.config/attack-shark-r1 are kept.
set -euo pipefail
APP_ID="io.github.attacksharkr1"
rm -rf "$HOME/.local/share/attack-shark-r1" "$HOME/.local/bin/attack-shark-r1"
rm -f "$HOME/.local/share/applications/$APP_ID.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/$APP_ID.svg" \
      "$HOME/.local/share/icons/hicolor/512x512/apps/$APP_ID.png"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
if [ -e /etc/udev/rules.d/70-attack-shark.rules ]; then
  sudo rm -f /etc/udev/rules.d/70-attack-shark.rules && sudo udevadm control --reload-rules
fi
echo "Removed."
