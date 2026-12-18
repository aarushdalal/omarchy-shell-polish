# Optional shared glass references

Version 1.10.1 configures high-fidelity frosted glass opacity and compositor blur, enabling wallpaper visibility through terminals, file managers, code editors, and utility palettes while keeping web browsers and media players opaque. Merge visual-polish.lua last into the desired Hyprland 0.56 Lua profiles; retain a before copy and validate both profiles plus hyprctl configerrors. The general installer does not apply this reference.

Shared blur uses size 7 / three passes, optimization enabled, vibrancy 0.30, and ignore_opacity enabled. The GTK 4.24 workaround disables its empty background-effect region advertisement, allowing the compositor to supply blur. Native background settings are in [background-glass](../background-glass/README.md). Applications without native alpha remain opaque. No pet window rule is included.

shell-materials.toml remains an optional semantic material reference. Merge its keys into existing sections and retain theme RGB, type, borders and per-theme roles. picker-layout.ini is a layout-only Fuzzel reference: retain current colors and a readable translucent backing; validate with fuzzel --check-config.

No compositor FPS, power saving or universal performance improvement is claimed. Session-lock privacy and authentication remain separate; the adjacent modern-lock reference does not change the authentication host.

## Floating App Rules & Auto-Tiling Bug Fix (`v1.12.1`)

- **`floating-apps.lua`**: Copy to `~/.config/hypr/shared/floating-apps.lua` and `require("hypr.shared.floating-apps")` right before `require("hypr.shared.visual-polish")` in both `~/.config/hypr/hyprland.lua` (Omarchy) and `~/.config/hypr/daemon-os/hyprland.lua` (DaemonOS). Restores and extends floating behavior for Folio spacebar previews (`folio-preview`), portal file choosers (`folio-chooser`, `xdg-desktop-portal-*`, `ch.wysbd.hyprland-preview-share-picker`), native Open/Save/Location dialogs, `modal = true` dialogs, calculators (`omacalc`, `gnome-calculator`, `qalculate-gtk`, `kcalc`, `galculator`), `omaview`, `org.gnome.Papers*`, `zenity`/`pinentry-qt`/`gcr-prompter`/`polkit`, and Omarchy/app floating tools (`1Password`, `Bitwarden`, `LocalSend`, `captive-portal`, `Steam` dialogs/Proton games, `Hermes HUD`, `magnitude-desktop`).
- **`fix-workspace-auto-tiling.sh`**: Resolves an auto-tiling bug when a user-local `~/.local/share/omarchy/default/hypr/` tree mixes an older `helpers.lua` (missing `o.floating_apps`) with a `workspace-modes.lua` whose `tile_for_mode()` calls `floating_on_its_own()` and forces every non-modal floating window back to tiled on `window.open`. Run `./reference/shared-glass/fix-workspace-auto-tiling.sh --check` to inspect or `--apply` to patch `tile_for_mode()` (only re-tiling `omarchy-mode-floated` windows) and add `o.floating_apps` / `o.has_tag()` tracking to `helpers.lua`.

Syntax: https://wiki.hypr.land/configuring/core/rules/window-rules/ and https://wiki.hypr.land/configuring/core/config-options/
