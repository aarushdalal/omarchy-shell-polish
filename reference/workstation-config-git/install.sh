#!/usr/bin/env bash
# Safe user-scope installer for Workstation Config Git Tree & Auto-Rollback Guard
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DRY_RUN=0
ACTION="${1:-check}"
for arg in "$@"; do
  [[ "$arg" == "--dry-run" ]] && DRY_RUN=1
done

LIB_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/../lib/workstation-git"
LIB_DIR="$HOME/.local/lib/workstation-git"
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
SYSTEMD_USER_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
GIT_CFG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/git"

run_cmd() {
  if (( DRY_RUN )); then
    echo "[DRY-RUN] $*"
  else
    "$@"
  fi
}

check_deps() {
  local missing=0
  for bin in git python3 inotifywait; do
    if command -v "$bin" >/dev/null 2>&1; then
      echo "  [OK] $bin ($(command -v "$bin"))"
    else
      echo "  [FAIL] $bin is required" >&2
      missing=1
    fi
  done
  for opt in hyprctl qmllint luac systemd-analyze notify-send; do
    if command -v "$opt" >/dev/null 2>&1; then
      echo "  [OK] optional validator: $opt"
    else
      echo "  [INFO] optional validator not found: $opt"
    fi
  done
  return "$missing"
}

do_install() {
  check_deps
  run_cmd mkdir -p "$LIB_DIR" "$BIN_DIR" "$SYSTEMD_USER_DIR" "$GIT_CFG_DIR"
  run_cmd install -m 0755 "$SCRIPT_DIR/workstation_git.py" "$LIB_DIR/workstation_git.py"
  run_cmd install -m 0755 "$SCRIPT_DIR/workstation-git" "$BIN_DIR/workstation-git"
  run_cmd ln -sf workstation-git "$BIN_DIR/config-git"

  if [[ ! -f "$GIT_CFG_DIR/ignore" ]]; then
    run_cmd install -m 0644 "$SCRIPT_DIR/git-ignore" "$GIT_CFG_DIR/ignore"
  fi

  for unit in workstation-config-git-watch.service workstation-config-git-sync.service workstation-config-git-sync.timer; do
    run_cmd install -m 0644 "$SCRIPT_DIR/systemd/$unit" "$SYSTEMD_USER_DIR/$unit"
  done

  if (( ! DRY_RUN )); then
    systemctl --user daemon-reload
    "$BIN_DIR/workstation-git" sync
    systemctl --user enable --now workstation-config-git-watch.service workstation-config-git-sync.timer
  else
    echo "[DRY-RUN] systemctl --user daemon-reload && workstation-git sync && systemctl --user enable --now workstation-config-git-watch.service workstation-config-git-sync.timer"
  fi
  echo "Workstation Config Git Tree & Guard installed."
}

do_status() {
  if [[ -x "$BIN_DIR/workstation-git" ]]; then
    "$BIN_DIR/workstation-git" status
  else
    echo "workstation-git is not installed at $BIN_DIR/workstation-git"
  fi
}

do_uninstall() {
  if (( ! DRY_RUN )); then
    systemctl --user disable --now workstation-config-git-watch.service workstation-config-git-sync.timer >/dev/null 2>&1 || true
  fi
  for unit in workstation-config-git-watch.service workstation-config-git-sync.service workstation-config-git-sync.timer; do
    run_cmd rm -f "$SYSTEMD_USER_DIR/$unit"
  done
  run_cmd rm -f "$BIN_DIR/workstation-git" "$BIN_DIR/config-git"
  run_cmd rm -rf "$LIB_DIR"
  if (( ! DRY_RUN )); then
    systemctl --user daemon-reload >/dev/null 2>&1 || true
  fi
  echo "Uninstalled binaries and systemd units. Git snapshot history preserved at ~/.local/share/workstation-config-git."
}

case "$ACTION" in
  check) check_deps ;;
  install|update) do_install ;;
  status) do_status ;;
  uninstall) do_uninstall ;;
  *) echo "Usage: $0 {check|install|update|status|uninstall} [--dry-run]" >&2; exit 1 ;;
esac
