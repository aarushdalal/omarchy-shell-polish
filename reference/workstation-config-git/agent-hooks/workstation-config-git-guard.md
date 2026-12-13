# Workstation Config Git Guard & Auto-Rollback Protocol

Every AI agent modifying any workstation, desktop, shell, AI-harness, or `/etc` configuration file **MUST** ensure it is versioned in the Workstation Config Git Tree (`~/.local/share/workstation-config-git`) and protected against broken edits:

1. **Pre-Edit Snapshot (`workstation-git checkpoint`):**
   - Before modifying any config file, run `workstation-git checkpoint --path <file>` (or `workstation-git sync --fast` for multi-file edits) so the previous working state is guaranteed to be committed in Git.
2. **Post-Edit Validation & Auto-Rollback (`workstation-git guard`):**
   - After modifying any config file, run `workstation-git guard --path <file> --agent <agent-name>` (or `workstation-git validate <file>`).
   - If validation fails (broken JSON/JSONC/TOML/YAML/Lua/Python/Shell/QML/systemd syntax, `hyprctl configerrors`, or Quickshell crash), `workstation-git guard` quarantines the broken draft in `~/.local/state/workstation-config-git/quarantine/` and **automatically rolls back** to the `known-good` Git snapshot.
3. **Manual / Subtree Rollback:**
   - To revert a broken subsystem immediately: `workstation-git rollback <path-or-prefix> --to known-good`.
4. **Do Not Bypass:**
   - Never disable `workstation-config-git-watch.service` or `workstation-config-git-sync.timer`, and never commit secrets (`~/.ssh`, `~/.gnupg`, `rclone.conf`, `gh/hosts.yml`, `.env*`, tokens, keys).
