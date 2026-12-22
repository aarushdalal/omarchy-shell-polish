#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${1:-check}" in
 check|status) exec python3 "$SCRIPT_DIR/tools/install_refinement.py" ;;
 apply) shift; exec python3 "$SCRIPT_DIR/tools/install_refinement.py" --apply "$@" ;;
 rollback) shift; exec python3 "$SCRIPT_DIR/tools/install_refinement.py" --rollback "$@" ;;
 install-rust)
   BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
   RUST_LIB="${XDG_DATA_HOME:-$HOME/.local/lib}/daemonos-rust"
   DAEMONOS_RUST_SRC="${DAEMONOS_RUST_SRC:-$HOME/Projects/daemonos-rust}"
   mkdir -p "$BIN_DIR" "$RUST_LIB"
   if [[ -x "$RUST_LIB/omarchy-tools" ]]; then
     :
   elif [[ -f "$DAEMONOS_RUST_SRC/Cargo.toml" ]] && command -v cargo >/dev/null 2>&1; then
     cargo build --release --manifest-path "$DAEMONOS_RUST_SRC/Cargo.toml" -p omarchy-tools
     install -m 0755 "$DAEMONOS_RUST_SRC/target/release/omarchy-tools" "$RUST_LIB/omarchy-tools"
   elif [[ "$(uname -m)" == "x86_64" ]] && command -v curl >/dev/null 2>&1; then
     curl -fsSL "https://github.com/aarushdalal/omarchy-shell-polish/releases/download/v1.11.0/omarchy-tools-linux-x86_64.tar.gz" | tar -xz -C "$RUST_LIB"
     chmod +x "$RUST_LIB/omarchy-tools"
   fi
   for cmd in omarchy-lock-prepare omarchy-lock-gen-aurora omarchy-reminder daemonos-backup-check; do
     printf '#!/bin/sh\nexec "%s/omarchy-tools" --multicall "%s" "$@"\n' "$RUST_LIB" "$cmd" > "$BIN_DIR/$cmd"
     chmod +x "$BIN_DIR/$cmd"
   done
   ;;
 *) echo "Usage: $0 {check|apply|rollback JOURNAL_DIRECTORY|install-rust}" >&2; exit 1 ;;
esac
