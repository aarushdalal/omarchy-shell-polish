#!/usr/bin/env bash
# Resolve the active Omarchy lock screen wallpaper path safely across symlinked
# theme directories, local Omarchy shares, user wallpaper folders, and mounts.
set -euo pipefail

HOME_DIR="${HOME:-}"
STATE_ROOT="${XDG_STATE_HOME:-$HOME_DIR/.local/state}/omarchy"
DATA_ROOT="${XDG_DATA_HOME:-$HOME_DIR/.local/share}/omarchy"
CONFIG_ROOT="${XDG_CONFIG_HOME:-$HOME_DIR/.config}/omarchy"
SHARE_ROOT="/usr/share/omarchy"
CURRENT_BG="${1:-$STATE_ROOT/current/background}"

resolved="$(/usr/bin/readlink -f "$CURRENT_BG" 2>/dev/null || true)"
[[ -n "$resolved" ]] || exit 0
[[ -f "$resolved" && ! -L "$resolved" ]] || exit 0

themes_real="$(/usr/bin/readlink -f "$CONFIG_ROOT/themes" 2>/dev/null || true)"
bgs_real="$(/usr/bin/readlink -f "$CONFIG_ROOT/backgrounds" 2>/dev/null || true)"

allowed=0
for root_dir in "$STATE_ROOT" "$SHARE_ROOT" "$DATA_ROOT" "$CONFIG_ROOT" "$HOME_DIR" "$themes_real" "$bgs_real" /mnt /run/media /media; do
  [[ -n "$root_dir" ]] || continue
  case "$resolved" in
    "$root_dir"/*) allowed=1; break ;;
  esac
done
[[ "$allowed" -eq 1 ]] || exit 0

lower="$(printf '%s' "$resolved" | /usr/bin/tr '[:upper:]' '[:lower:]')"
case "$lower" in
  *.png|*.jpg|*.jpeg|*.webp|*.bmp|*.gif|*.avif|*.tif|*.tiff) ;;
  *) exit 0 ;;
esac

size="$(/usr/bin/stat -c %s "$resolved" 2>/dev/null || echo 0)"
[[ "$size" -gt 0 && "$size" -le 67108864 ]] || exit 0

printf '%s' "$resolved"
