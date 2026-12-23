# Changelog

## [1.12.3] - 2026-12-23

- **Async Lock Wallpaper Decode (`reference/modern-lock/LockView.qml`, `tests/test_lock_view_polish.py`)**:
  - Switched the blurred lock-screen wallpaper `Image` from `asynchronous: false` to `asynchronous: true` so lock/wake transitions never stall the QML main thread during sleep cycles.
  - Updated `reference/modern-lock/README.md` and added `compare(image.asynchronous, true)` regression coverage in `tests/test_lock_view_polish.py`.
- **Included Since `v1.12.2` (`4723ed1`)**:
  - Gated the bubble watchdog timer and removed duplicate `rust/boot-unlock` and Oct 30 showcase video assets.

## [1.12.2] - 2026-12-22

- **`systemd-boot` / `omarchy-boot-rebuild` Support (`reference/boot-unlock/`)**:
  - Updated `omarchy-plymouth-sync` to run `/usr/bin/omarchy-boot-rebuild` first (supporting Omarchy's `systemd-boot` + Secure Boot publishing pipeline), fall back to `limine-mkinitcpio`, guard `mkinitcpio -P` on `/etc/mkinitcpio.d/*.preset`, and propagate failures (non-zero exit) instead of masking them with `|| true`.
  - Updated `25-sddm-wallpaper-sync.sh` to emit a `"Boot Sync Failed"` notification if `omarchy-plymouth-sync` returns non-zero.
  - Added `omarchy-boot-systemd` and `systemd-boot-omarchy-signed` triggers to `85-plymouth-login-restore.hook`.

## [1.12.1] - 2026-12-18

- **Workspace-Mode Auto-Tiling Fix (`reference/shared-glass/fix-workspace-auto-tiling.sh`)**:
  - Fixed `workspace-modes.lua` (`tile_for_mode`) forcing every newly opened non-modal floating window (including `omacalc`, `EasyEffects`, and `org.omarchy.*` tools) back to tiled when `helpers.lua` lacked `o.floating_apps`, by aligning `tile_for_mode()` to only re-tile windows claimed with `omarchy-mode-floated` and adding `o.floating_apps` + `o.has_tag()` tracking to `helpers.lua`.
- **Shared Floating App, Preview & File-Picker Rules (`reference/shared-glass/floating-apps.lua`)**:
  - Added shared Hyprland Lua window rules for Folio spacebar previews (`folio-preview`), XDG Desktop Portal Open/Save/Location/Share pickers (`folio-chooser`, `xdg-desktop-portal-*`, `ch.wysbd.hyprland-preview-share-picker`), native Open/Save/Select Folder dialogs, `modal = true` dialogs, calculators (`omacalc` at native compact size, `gnome-calculator`, `qalculate-gtk`, `kcalc`, `galculator`), `omaview`, `org.gnome.Papers*`, auth/system dialogs (`zenity`, `gcr-prompter`, `pinentry-qt`, `polkit`, `swappy`, `pavucontrol`, `blueman-manager`, `nm-connection-editor`), and upstream Omarchy floating apps (`1Password`, `Bitwarden`, `LocalSend`, `captive-portal`, `Steam` dialogs/Proton games, `Hermes HUD`, `magnitude-desktop`).
- **Documentation & Regression Coverage**:
  - Updated `docs/FLOATING-MODE.md`, `reference/shared-glass/README.md`, `docs/RELEASE-NOTES.md`, `README.md`, and `tests/test_floating_mode.py`.

## [1.12.0] - 2026-12-14

- **Motion-Driven Lock Screen Choreography (`reference/modern-lock/LockView.qml`)**:
  - Added preset-aware `enterAnim` / `exitAnim` (`lockProgress`, `unlocking`, `unlockedPulse`, `unlockAnimationFinished`), password-error horizontal `shakeAnim`, and animated `MultiEffect` backdrop blur & scale transitions wired to `Motion` with full `effectiveReducedMotion` fallback.
- **Shared Glass & Fullscreen Ghostty-Cava Polish (`reference/shared-glass/`)**:
  - Updated `visual-polish.lua` blur calibration (`size = 5`, `passes = 2`), added `fullscreen-opaque` (`fullscreen_state_internal = 2`), `sonora-no-compositor-glass`, `screensaver-no-double-blur`, and frameless companion rules, and expanded layer blur namespace coverage.
  - Added `ghostty-cava-fullscreen.lua` to drop Ghostty background opacity and hide the cursor while fullscreen `cava` is active, automatically restoring them on focus loss, overlay popups, or shutdown.
- **Notification & Menu Polish (`plugins/community.notifications/`, `plugins/community.menu/`)**:
  - Added 15s default critical popup timeout (`criticalPopupDuration`), `remainingLifetime` forwarding, and GPU `transform: Translate` slide animations in `Service.qml` / `NotificationCard.qml`.
  - Mapped update channel indicators to vector SVG glyphs (`svg:channel-*`) in `MenuModel.js`.

## [1.11.3] - 2026-12-14

- **Workstation Config Git Tree, Real-Time Snapshots & Live Auto-Rollback Guard (`reference/workstation-config-git/`)**:
  - Added unified workstation configuration Git tree engine (`workstation_git.py`, `workstation-git` / `config-git` CLI, portable `install.sh` with `--dry-run`) mirroring user dotfiles, `~/.config/*`, `~/.local/{bin,share,state}`, theme configs, AI harness configs, readable `/etc`, `/usr/local`, `/usr/share/wayland-sessions`, `dconf` dumps, and `pacman`/systemd manifests with strict secret, cache, nested `.git`, and ELF/media binary exclusions.
  - Added real-time `inotifywait` watcher (`systemd/workstation-config-git-watch.service`, 8s debounce, zero commits on idle) and 15-minute full sweep timer (`systemd/workstation-config-git-sync.timer`).
  - Added live config validation (`JSON`, `JSONC`, `TOML`, `YAML`, `Lua`, `Python`, `Bash`/`Fish`, `QML`, `systemd-analyze verify`, `hyprctl configerrors`, Quickshell ping), `refs/heads/known-good` tracking, broken-draft quarantine, and automatic rollback (`workstation-git checkpoint|validate|guard|rollback`).
  - Added portable AI agent `PreToolUse`/`PostToolUse` guard hooks and policy rules (`agent-hooks/hook-guard-snippet.ts`, `agent-hooks/workstation-config-git-guard.md`), plus regression coverage in `tests/test_workstation_config_git.py`.

## [1.11.2] - 2026-12-13

- **Update-Resilient Boot Unlock & SDDM Wayland HiDPI Guards (`reference/boot-unlock/`)**:
  - Added isolated `omarchy-monolith.plymouth` theme descriptor so upstream `omarchy-settings` upgrades never overwrite LUKS unlock assets inside `/usr/share/plymouth/themes/omarchy/`.
  - Added `zz-plymouth-restore.conf`, pre-initramfs `pacman` hook `85-plymouth-login-restore.hook` (`--no-initramfs` mode in `omarchy-plymouth-sync`), and `99-zz-multienv-wayland.conf` / `sddm-hyprland.lua` so OS updates preserve the Plymouth LUKS prompt and Wayland HiDPI SDDM greeter.
  - Updated `SecurePanel.qml` with adaptive `Screen.devicePixelRatio` (`uiScale`/`px()`) scaling and contrast guards, and made `25-sddm-wallpaper-sync.sh` write palette/SVG assets before launching background Plymouth sync.

## [1.11.1] - 2026-12-08

- **Lock Screen Wallpaper Visibility & Symlinked Theme Fix (`reference/modern-lock/`)**:
  - **Symlinked & External Theme Path Resolution (`resolve-lock-background.sh`)**: Added portable reference resolver (and documented host `Service.qml` fix) supporting symlinked `~/.config/omarchy/themes` directories, `~/.local/share/omarchy`, user wallpaper folders, and mounted storage (`/mnt/*`, `/run/media/*`, `/media/*`) with regular-file, image-extension, and 64 MiB checks.
  - **Instant Cached Wallpaper & 10px Layer Blur (`LockView.qml`)**: Switched wallpaper blur onto `Image.layer.effect` (`blurMax: 10`), enabled texture caching (`cache: true`), guarded `sourceSize.width` against initial `1px` pre-layout decoding, and added a load-state fallback backdrop (`visible: wallpaper.status !== Image.Ready`) preventing desktop bleed-through during async decode.
  - **View Revision & Tests**: Bumped `viewRevision` to `minimal-stats-live-20261208` and added regression tests for symlinked wallpaper resolution and `LockView.qml` loading in `tests/test_lock_view_polish.py`.

## [1.11.0] - 2026-12-07

- **Native Rust Lock Screen & Reminder Tools (`omarchy-tools`)**:
  - Added scrubbed Rust source (`rust/crates/omarchy-core`, `rust/crates/omarchy-tools`) and prebuilt `omarchy-tools-linux-x86_64.tar.gz` asset powering `omarchy-lock-prepare` (`52.8 ms -> 6.7 ms`, **7.9x** faster), `omarchy-lock-gen-aurora`, `omarchy-reminder` (`41.9 ms -> 4.3 ms`, **9.7x** faster), and `daemonos-backup-check` (`114.1 ms -> 16.9 ms`, **6.8x** faster).
  - Reset `SIGPIPE` to `SIG_DFL` in `omarchy-tools` for clean pipe termination.
  - Added `install.sh install-rust` helper supporting local Cargo build or prebuilt x86_64 binary installation.
- **Refined Motion Timing Calibration (`caelestia/services/Motion.qml`)**:
  - Tightened preset curve durations and intensity multipliers across motion presets (`snappy`..`morph`) for snappier shell transitions without altering UI layout.

## [1.10.1] - 2026-11-21

- **Frosted Glass Wallpaper Visibility & Opacity Override Calibration (`snippets/looknfeel-glass.lua`, `reference/shared-glass/`)**:
  - **Calibrated Frosted Glass Opacity**: Configured explicit compositor `override` opacity rules for terminals (`kitty`, `foot`, `Alacritty`, `ghostty`, `org.omarchy.agent`) and file managers (`org.gnome.Nautilus`, `thunar`, file dialogs) at `0.75 active / 0.65 inactive / 0.75 fullscreen`.
  - **Removed Blanket Opaque Override**: Eliminated the catch-all `class = ".*"` `1.0 override` window rule that was neutralizing individual app transparency rules and default opacity tags.
  - **High-Fidelity Blur Tuning**: Upgraded Hyprland compositor blur preset to `size = 7`, `passes = 3`, `vibrancy = 0.30`, and `ignore_opacity = true` for a rich, noise-free frosted glass aesthetic.
  - **Ecosystem Transparency Parity**: Extended matching translucent glass rules to code editors & IDEs (`Antigravity`, `antigravity-ide`, `VSCode`, `obsidian`), chat & AI tools (`chatgpt`, `discord`, `WhatsApp`), Spotify, and floating utilities (`btop`, `LazyGit`, `System Monitor`, `AI Scratchpad`).
  - **Legibility & Media Protection**: Preserved strict opacity (`1.0 override`) on web browsers, media players (`mpv`, `vlc`), photo viewers (`imv`), and games to avoid washing out web content or video rendering.

## [1.10.0] - 2026-11-21

- **Encrypted Disk Boot Unlock UI & Automated Background Sync (`reference/boot-unlock/`)**:
  - **Frosted Monolith Early-Boot Screen**: Centers a frosted glass container (`card.png`) with 26px rounded corners, specular highlight rim, and ambient Gaussian blur (`0x18`) over the active desktop wallpaper for early-boot Linux LUKS encrypted storage unlock.
  - **100% Automated Background Sync Engine**: Installs non-interactive sync script (`omarchy-plymouth-sync`) and Omarchy theme hook (`25-sddm-wallpaper-sync.sh`) that rebuilds the unified kernel image via `limine-mkinitcpio` silently in the background with zero terminal interruptions.
  - **Real-Time Desktop Notification Alerts**: Emits transient desktop notifications (`notify-send`) when wallpaper sync starts and updates in-place to "Sync Complete" upon initramfs rebuild.
  - **Zero Security or Encryption Changes**: Preserves existing LUKS keys, crypttab configurations, PAM stack, and desktop lock screen (`hyprlock`).
  - **Automated Test Coverage**: Added `tests/test_boot_unlock.py` validating asset integrity, Plymouth script syntax, and clean-room compliance.

## [1.9.0] - 2026-11-19

- **Virtualized 11-Delegate Arc Deck & Instant Gallery (`community.image-picker`)**:
  - Re-architected \`ImagePicker.qml\` arc deck repeater to use an 11-delegate ring buffer pool (\`Math.min(11, root.imageArray.length > 0 ? 11 : 0)\`), dropping active QML card allocations from 50,000+ items down to 11 live delegates.
  - Dropped opening and initialization time from 2–3s down to instantaneous sub-100ms with zero memory bloat or GC frame drops across large catalogs.
  - Preserved continuous card relativeIndex calculations and smooth Qt Quick physics across track navigation.
- **Space-in-Search & Multi-Term Token Filtering (`community.image-picker`)**:
  - Fixed Space key interception: typing a space while searching now smoothly appends to the search filter query instead of triggering peek mode.
  - Peek mode dynamically maps to \`Space\` when the search query is empty, and \`Ctrl+Space\` when actively typing a query.
  - Added multi-token whitespace-separated keyword matching in \`ImagePickerModel.js\`: searches like \"tokyo night\" or \"nord polar\" match all tokens across titles, labels, and slugs.
  - Bottom shortcuts dock dynamically adapts key badge between \`Space Peek\` and \`Ctrl+Space Peek\`.

## [1.8.1] - 2026-11-19

- **Lock Screen Visual Refinement (`reference/modern-lock/LockView.qml`)**:
  - **Transparent Backdrop**: Eliminated opaque black backdrop and scrim overlay under and around wallpaper surface, enabling transparent blur integration.
  - **12px Blur Precision**: Reduced MultiEffect blur from 48px to 12px (`blurMax: 12`, `blurMultiplier: 1`, `contrast: 0.0`), keeping the active wallpaper clearly visible with a clean frosted glass effect.
  - **View Revision**: Bumped `viewRevision` to `minimal-stats-live-20261119`.

## [1.8.0] - 2026-11-17

- **Pixel Minimized Bubble Plugin (`community.floating-bubble`)**:
  - Adds a Google Pixel / Material 3 circular floating bubble in the bottom-right corner.
  - Strictly application icons only (zero text clutter), adapting dynamically to system scale and theme tokens.
  - Smooth horizontal expansion on hover with spring physics (`Easing.OutBack`).
  - Single-click restore, middle/double-click restore & maximize, right-click restore all.
  - **Maximized Window Guard**: Automatically hides when any window on the active workspace is maximized or fullscreen, ensuring zero overlap with active work.
  - **Multi-Workspace Isolation**: Remembers which workspace each window was minimized from. Each workspace maintains its own isolated bubble, allowing smooth multitasking between floating and tiling desktops without losing minimized windows across workspace switches.
- **macOS Traffic Light Titlebars (`hyprbars` / `snippets/floating-mode.lua`)**:
  - Left-aligned traffic light dots: Red (`🔴 Close`), Yellow (`🟡 Minimize`), and Green (`🟢 Maximize/Restore`).
  - Circular rounding (`button_rounding = 12`) and glyphs displayed on mouse hover (`icon_on_hover = true`).
  - Double-clicking the titlebar toggles maximized state.
- **Native Border & Diagonal Corner Resizing**:
  - Edge and corner grab areas enabled via `resize_on_border = true` and `extend_border_grab_area = 18`.
  - Comprehensive keyboard resizing shortcuts (<kbd>SUPER</kbd> + <kbd>CTRL</kbd> + Arrows for width/height, <kbd>SUPER</kbd> + <kbd>CTRL</kbd> + `+`/`-` for diagonal whole size).
- **Smart Window Snapping & Unsnapping (`omarchy-hyprland-window-snap` & `snippets/bindings-ergonomic.lua`)**:
  - Half-screen snap left/right (<kbd>SUPER</kbd> + <kbd>ALT</kbd> + <kbd>Left</kbd>/<kbd>Right</kbd>), center (<kbd>SUPER</kbd> + <kbd>ALT</kbd> + <kbd>Down</kbd>), and maximize (<kbd>SUPER</kbd> + <kbd>ALT</kbd> + <kbd>Up</kbd>).
  - Geometry memory toggles back to previous floating size when repeating the same shortcut.
  - Strict layout isolation: snapping commands safely no-op in dwindle or scrolling workspaces.
- **Dedicated CLI Tools (`bin/`)**:
  - `omarchy-hyprland-window-restore`: Restores individual, latest, or all minimized windows with per-workspace targeting.
  - `omarchy-hyprland-window-minimize`: Minimizes floating windows to `special:minimized` and tags them with originating workspace metadata.
  - `omarchy-hyprland-window-snap`: Snaps and unsnaps floating windows with geometry caching.

## [1.7.0] - 2026-11-12

- **Windows & macOS-style Floating Desktop Experience** (`snippets/floating-mode.lua` & `docs/FLOATING-MODE.md`):
  - **Freeform Floating Window Management**: Enables fluid, unconstrained floating window layouts on any workspace, offering an intuitive experience for multi-window triage, authoring, and casual browsing familiar from Windows 11 and macOS Sequoia.
  - **Native Window Titlebars (`hyprbars`)**: Adds theme-integrated titlebars with right-aligned window action buttons:
    - Close (`×` -> `hl.dsp.window.close`)
    - Maximize / Restore (`□` -> toggle maximized fullscreen), with titlebar double-click maximization support
    - Minimize (`−` -> `omarchy-hyprland-window-minimize`)
  - **Interactive Desktop Dock Integration (`omarchy.dock` / `snippets/shell-dock-layout.json`)**:
    - Automatically hosts minimized windows as a dedicated desktop shelf (macOS Dock / Windows Taskbar paradigm).
    - Supports pinned applications, position adjustment (`top|bottom|left|right`), and auto-hide toggling (`omarchy dock autohide on`).
  - **Drop Shadow & Visual Elevation**: Configures 16px soft drop shadows (`decoration.shadow`) to provide clear visual depth and natural layering between overlapping windows.
  - **Solid Opacity Overrides**: Enforces crisp, fully opaque (`1.0`) surface content on floating workspace windows so overlapping documents never suffer from bleed-through text or contrast loss.
  - **Ergonomic Layout Switching Shortcuts (`snippets/bindings-ergonomic.lua`)**:
    - `SUPER + L`: Cycles workspace layout forward (Dwindle -> Scrolling -> Floating) with on-screen HUD notification.
    - `SUPER + ALT + L`: Cycles workspace layout backward.
    - `SUPER + T`: Instant toggle for floating an individual window.
    - `SUPER + Left-Click Drag` / `SUPER + Right-Click Drag`: Freeform window movement and border resizing.
  - **Documentation & Verification**: Authored `docs/FLOATING-MODE.md`, updated `docs/BAR-POLISH.md` and `docs/KEYBINDING-AUDIT.md`, and added automated regression tests in `tests/test_floating_mode.py`.

## [1.6.1] - 2026-11-05

- Preserve an existing Files glass CSS recipe during automatic scans while still adding a missing import.
- Add a regression for custom Files tint/alpha preservation.

## [1.6.0] - 2026-11-05

- Add a capability-aware universal monitor for current/future apps, native recipe setup and once-per-app compatibility notifications.
- Add native background-only glass references, solid foreground content and shared gentle blur.
- Replace embedded Spotify wallpaper with native alpha; remove decorative gradients and fix cinema backdrop/navigation layering while preserving text masks.
- Include Files, ChatGPT, AntiGravity app and Foot settings, guarded runtime recipes and source-only licensed Spotify helper.
- Add private recovery-kit tools and portable setup documentation. AntiGravity IDE and pet changes are excluded.

## [1.5.0] - 2026-11-03

- **Project Daemon — Spotify Live Theme Synchronization Suite** (`reference/spotify-sync/`):
  - **Zero-Restart Live Synchronization**: Injects `daemon-spotify-sync.js` into Spotify via Spicetify, updating design tokens and CSS variables over Server-Sent Events (`http://127.0.0.1:8974/events`) in < 2ms without interrupting audio playback or restarting Spotify.
  - **Live Desktop Wallpaper Aura Integration**: Streams the active desktop wallpaper (`~/.local/state/omarchy/current/background`) via loopback HTTP (`/wallpaper`) into a hardware-accelerated fixed background canvas with reduced blur (`blur(2px)`) and OLED contrast optimization.
  - **Seamless Edge-to-Edge Layout**: Fully unifies the left navigation bar, right sidebar panel, bottom playback bar, and top bar to transparent backings, displaying an unbroken desktop wallpaper canvas across the entire application.
  - **Dynamic Gradient Purge & Plugin Precedence Enforcer**:
    - Automatically strips Spotify's dynamic color extraction gradients from recommendation rails and album shelves.
    - Neutralizes recommendation hero/billboard colored boxes, letting text and artwork float directly over the wallpaper.
    - Monitors `document.head` via `MutationObserver` to enforce stylesheet precedence over third-party Spicetify extensions and Marketplace snippets, guaranteeing unbroken visual consistency.
  - **Zero-Flash Local Caching**: Persists active palette in `localStorage` for instant correct styling on launch before the SSE handshake completes.
  - **Omarchy Theme Sync Adapter**: Adds `SpotifyAdapter` in `~/.local/lib/omarchy-theme-sync/adapters/spotify.py`, connecting desktop theme changes directly to the bridge.
  - **Systemd User Service & Management CLI**: Deploys `daemon-spotify-sync.service` and `daemon-spotify-sync` CLI for one-command status checks, live triggers, and logs.

## [1.4.0] - 2026-11-02
