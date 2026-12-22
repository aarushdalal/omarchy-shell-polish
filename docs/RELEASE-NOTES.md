# Omarchy Shell Polish 1.12.2

### `systemd-boot` / `omarchy-boot-rebuild` Boot Unlock Sync Fix

Release `1.12.2` fixes Plymouth LUKS unlock screens staying stuck on the old theme after Omarchy migrated from Limine to `systemd-boot` (`omarchy-boot-systemd`):
- Calls `/usr/bin/omarchy-boot-rebuild` first in `omarchy-plymouth-sync` (falling back to `limine-mkinitcpio` and preset-guarded `mkinitcpio -P`) and fails loudly on errors instead of swallowing them.
- Adds `"Boot Sync Failed"` notification in `25-sddm-wallpaper-sync.sh` and `omarchy-boot-systemd` / `systemd-boot-omarchy-signed` triggers in `85-plymouth-login-restore.hook`.

---

# Omarchy Shell Polish 1.12.1

### Auto-Tiling Bug Fix & Complete Floating App / Preview / File-Picker Rules

- **Workspace-Mode Auto-Tiling Bug Fix (`reference/shared-glass/fix-workspace-auto-tiling.sh`)**: Fixes `workspace-modes.lua` (`tile_for_mode`) un-floating rule-based floating apps (`omacalc`, `EasyEffects`, `org.omarchy.about`, etc.) on `window.open` when `helpers.lua` lacks `o.floating_apps`, restricting `tile_for_mode()` to windows claimed by `omarchy-mode-floated` and adding `o.floating_apps` + `o.has_tag()` tracking.
- **Shared Floating Rules (`reference/shared-glass/floating-apps.lua`)**: Ensures Folio spacebar previews (`folio-preview`), Save/Open/Location pickers (`folio-chooser`, `xdg-desktop-portal-*`, `ch.wysbd.hyprland-preview-share-picker`, native file choosers, `modal = true`), calculators (`omacalc`, `gnome-calculator`, `qalculate-gtk`, `kcalc`, `galculator`), `omaview`, `org.gnome.Papers*`, system/auth prompts, and Omarchy floating tools open floating cleanly in both Omarchy and DaemonOS.

---

# Omarchy Shell Polish 1.12.0

### Lock Screen Motion Choreography, Ghostty-Cava Glass Polish & Notification Refinements

- **Lock Screen Motion Choreography (`reference/modern-lock/LockView.qml`)**: Preset-driven `enterAnim` / `exitAnim` (`lockProgress`, `unlockedPulse`, `unlockAnimationFinished`), error `shakeAnim`, and animated `MultiEffect` blur & scale with `effectiveReducedMotion` support.
- **Shared Glass & Fullscreen Ghostty-Cava (`reference/shared-glass/`)**: Tuned `visual-polish.lua` (`size = 5, passes = 2`), added `fullscreen-opaque`, `sonora-no-compositor-glass`, and `screensaver-no-double-blur` rules, and added `ghostty-cava-fullscreen.lua` for clean fullscreen `cava` over wallpaper.
- **Notification & Menu Refinements**: Critical toast 15s timeout + GPU `Translate` slide animations (`community.notifications`) and vector update-channel icons (`community.menu`).

---

# Omarchy Shell Polish 1.11.2

### Update-Resilient Frosted Boot Unlock & SDDM Wayland HiDPI Scaling

Release `1.11.2` hardens `reference/boot-unlock/` against upstream `omarchy` / `omarchy-settings` updates and fixes greeter scaling:
- **Isolated Plymouth Theme (`omarchy-monolith`)**: Decouples the active theme from `/usr/share/plymouth/themes/omarchy/` so `pacman` package upgrades cannot reset LUKS assets.
- **Pre-Initramfs `pacman` Hook & `mkinitcpio` Override**: `85-plymouth-login-restore.hook` + `zz-plymouth-restore.conf` run `omarchy-plymouth-sync --no-initramfs` before `90-*` initramfs/UKI rebuilds, restoring `plymouth` hooks and `sddm.service` automatically.
- **Adaptive SDDM Wayland HiDPI Scaling**: `99-zz-multienv-wayland.conf` / `sddm-hyprland.lua` and `Screen.devicePixelRatio`-aware `SecurePanel.qml` (`px()`) keep the login card properly sized across Wayland and X11 displays.

---

# Omarchy Shell Polish 1.10.0

### Encrypted Disk Boot Unlock UI & Automated Wallpaper Sync

This release introduces the **Encrypted Disk Boot Unlock UI & Automated Background Sync Engine** under `reference/boot-unlock/`.

![Encrypted Disk Unlock Screen](reference/boot-unlock/boot-unlock-preview.png)

### What It Does
- **Theme-Synchronized Bootloader**: Mirrors your active Omarchy desktop wallpaper to the Plymouth early-boot kernel unlock screen (LUKS encrypted disk passphrase prompt) and SDDM login greeter.
- **Frosted Monolith Aesthetic**: Renders a centered frosted glass card with 26px rounded corners, ambient Gaussian blur, and a minimalist masked password field.
- **Zero-Prompt Automation**: Fully automated through an unprivileged cache (`/var/cache/multienv/background.png`) and background `limine-mkinitcpio` trigger—no terminal popups or root password requests when switching wallpapers.
- **Real-Time Desktop Feedback**: Fires transient desktop notifications (`notify-send`) when the sync starts and updates in-place upon successful completion.

### What Changes After Installing It
- **Plymouth Theme**: Sets active theme in `/etc/plymouth/plymouthd.conf` to `omarchy`.
- **System Sync Script**: Installs `/usr/local/bin/omarchy-plymouth-sync` and sudoers rule `/etc/sudoers.d/99-omarchy-plymouth-sync`.
- **Theme-Set Hook**: Adds `~/.config/omarchy/hooks/theme-set.d/25-sddm-wallpaper-sync.sh` to trigger on wallpaper changes.
- **Initramfs Rebuilds**: The system initramfs is updated automatically in the background via `limine-mkinitcpio` whenever a wallpaper changes.
- **Zero Breaking Changes**: Your LUKS encryption keys, crypttab parameters, kernel command line, and in-session lock screen (`hyprlock`) remain completely untouched.
