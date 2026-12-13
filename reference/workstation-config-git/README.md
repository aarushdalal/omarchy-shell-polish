# Workstation Config Git Tree & Auto-Rollback Guard

Mirrors every discoverable user, desktop, AI-agent, and readable system configuration on the workstation into a private (`chmod 700`) versioned Git tree at `~/.local/share/workstation-config-git`, with:

- **Real-time change snapshots:** `workstation-config-git-watch.service` watches config trees via `inotifywait` (8-second debounce) and commits only when tracked files actually change.
- **Periodic full sweeps:** `workstation-config-git-sync.timer` runs every 15 minutes to capture `/etc`, `/usr/local`, `/usr/share`, `themes/`, `dconf dump /`, and `pacman` package manifests.
- **Strict secret, cache, and binary exclusions:** Skips SSH/GPG/PKI keys, `rclone.conf`, `gh/hosts.yml`, `.env*`, `*token*`, `*secret*`, `*oauth*`, `*credential*`, `shadow*`, `sudoers*`, browser caches, `node_modules`, `*.sqlite*`/`*.db*`, ELF binaries, wallpaper media, and files `> 2 MiB`. Nested `.git` directories inside plugins are omitted during mirroring so plugin files are tracked directly instead of broken gitlinks.
- **Live validation & automatic `known-good` rollback:** Validates JSON, JSONC, TOML, YAML, Lua (`luac -p`), Python (`ast.parse`), Bash/sh (`bash -n`), Fish (`fish -n`), QML (`qmllint`), systemd user units (`systemd-analyze verify --user`), `hyprctl configerrors`, and Quickshell responsiveness (`omarchy-shell shell ping`). Broken edits are quarantined under `~/.local/state/workstation-config-git/quarantine/` and automatically reverted to `refs/heads/known-good`.
- **AI Agent `PreToolUse` / `PostToolUse` Guard:** `agent-hooks/hook-guard-snippet.ts` and `agent-hooks/workstation-config-git-guard.md` automatically take a pre-edit `checkpoint` before an agent edits a config and run `guard` afterward.

## Commands

```bash
workstation-git status
workstation-git log 20
workstation-git diff HEAD~1
workstation-git sync -m "manual checkpoint"
workstation-git checkpoint --path ~/.config/hypr/bindings.lua
workstation-git validate ~/.config/hypr/bindings.lua
workstation-git guard --path ~/.config/hypr/bindings.lua --agent claude
workstation-git rollback config/hypr --to known-good
workstation-git restore config/git/config HEAD~1 --dry-run
```

## Installation

```bash
./install.sh check
./install.sh install --dry-run
./install.sh install
```
