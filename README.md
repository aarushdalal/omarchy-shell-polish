# Omarchy Shell Polish (`omarchy-shell-polish`)

> **Unofficial / Community Refinement**: A curated collection of Hyprland and Omarchy shell configuration snippets for frosted glass aesthetics, floating bar layout, Pixel floating bubble, macOS traffic-light window controls, ergonomic keybinding polish, theme-synchronized early-boot storage unlock, and automated workstation configuration Git snapshots with auto-rollback.

## Showcase (14 December 2026)

[![Latest Omarchy Shell Polish showcase](assets/showcase/desktop-showcase-2026-12-14.gif)](https://aarushdalal.github.io/omarchy-shell-polish/#showcase)

[**▶ Watch Full Showcase (WebM · 1080p 60 FPS)**](https://aarushdalal.github.io/omarchy-shell-polish/#showcase) · [**Play / Stream Raw WebM**](https://aarushdalal.github.io/omarchy-shell-polish/assets/showcase/desktop-showcase-2026-12-14.webm) · [**Recording Breakdown**](docs/SHOWCASE.md)

*3 min 52 sec · 1920×1080 at 60 FPS · Synced soundtrack (`-18 LUFS`)* — Covers the 2-mode Theme Gallery, all 8 Layer-0 GPU theme transition shaders, 6 kinetic motion presets + Omaland editor, Dwindle / Scrolling / Floating modes (`hyprbars`, bubble minimize, snap/resize), EasyEffects 8 + 5.8s fullscreen transparent Cava, full Quickshell widget suite, Screensaver Studio (`System Cockpit`, `Floating Clock`, `Audio Visualizer`), and Modern Lock/Unlock. *(Click the preview or Watch link above to play the WebM directly in the HTML5 player.)*

---

### Menu Search & Theme Alpha Update (27 December 2026)

![Updated Omarchy Menu](assets/showcase/menu-update-2026-12-27.png)

*Updated `community.menu` (`Menu.qml` + `MenuModel.js`): indexed search with deferred rebuilds & incremental `syncDisplayModel`, `shell.toml [menu]` background/scrim alpha integration, context-aware submenu expansion, inline `svg:` palette icon tinting, and cleaner search bar layout. (Rendered offscreen from the live QML component with sample state.)*

---

Version 1.12.1 fixes the **Workspace-Mode Auto-Tiling Bug & Floating App Rules** (`reference/shared-glass/`):
- **Auto-Tiling Fix (`reference/shared-glass/fix-workspace-auto-tiling.sh`)**: Prevents `workspace-modes.lua` (`tile_for_mode`) from forcing rule-floated apps (`omacalc`, `EasyEffects`, previews, file pickers) back to tiled on `window.open` when `helpers.lua` lacks `o.floating_apps`, and adds `o.floating_apps` + `o.has_tag()` tracking.
- **Shared Floating Rules (`reference/shared-glass/floating-apps.lua`)**: Covers Folio spacebar previews (`folio-preview`), portal and native Open/Save/Location pickers (`folio-chooser`, `xdg-desktop-portal-*`, `hyprland-preview-share-picker`), calculators (`omacalc` & others), `omaview`, `org.gnome.Papers*`, system/auth dialogs, and Omarchy floating utilities across both Omarchy and DaemonOS.

Version 1.11.3 adds the **Workstation Config Git Tree & Auto-Rollback Guard** (`reference/workstation-config-git/`):
- **Unified Workstation Git Tree (`workstation-git` / `config-git`)**: Mirrors user dotfiles, `~/.config/*`, `~/.local/{bin,share,state}`, theme configs, AI agent configs, readable `/etc` & `/usr/share` configs, `dconf`, and `pacman`/systemd manifests into a private (`chmod 700`) Git tree while filtering out secrets, browser/Electron caches, nested `.git` folders, and binaries.
- **Real-Time Snapshots & Zero-Idle-Bloat History**: `workstation-config-git-watch.service` (`inotifywait`, 8s debounce) + `workstation-config-git-sync.timer` (15-min full sweep) commit only when tracked config files actually change.
- **Live Validation, Quarantine & Automatic Rollback**: Validates JSON/JSONC/TOML/YAML/Lua/Python/Shell/QML/systemd syntax plus live `hyprctl configerrors` and Quickshell health; quarantines broken edits and automatically reverts to `refs/heads/known-good`, with portable `PreToolUse`/`PostToolUse` AI agent guard hooks.

Version 1.10 adds the **Encrypted Disk Boot Unlock UI & Automated Background Sync** (`reference/boot-unlock/`):
- **Frosted Monolith Early-Boot Screen**: Centers a frosted glass container (`card.png`) with 26px rounded corners, specular highlight rim, and ambient Gaussian blur (`0x18`) over the active desktop wallpaper for early-boot Linux LUKS encrypted storage unlock.
- **100% Automated Background Sync Engine**: Installs non-interactive sync script (`omarchy-plymouth-sync`) and Omarchy theme hook (`25-sddm-wallpaper-sync.sh`) that rebuilds the unified kernel image via `limine-mkinitcpio` silently in the background with zero terminal interruptions.
- **Real-Time Desktop Notification Alerts**: Emits transient desktop notifications (`notify-send`) when wallpaper sync starts and updates in-place to "Sync Complete" upon initramfs rebuild.
- **Zero Security or Encryption Changes**: Preserves existing LUKS keys, crypttab configurations, PAM stack, and desktop lock screen (`hyprlock`).

Version 1.9 adds the **Virtualized 11-Delegate Arc Deck & Space-in-Search Filtering** (`plugins/community.image-picker/`):
- **Virtualized Ring Buffer Pool**: Re-architects `ImagePicker.qml` to instantiate an 11-delegate ring buffer pool (`Math.min(11, count)`), reducing GUI thread QML allocations by 99.6% across large libraries (from 50,000+ objects down to 11 live delegates) and eliminating opening freeze (<100ms instant presentation).
- **Space-in-Search & Multi-Term Matching**: Solves space key interception by allowing space character entry during active search without triggering peek mode. Dynamically routes Peek to `Space` when idle and `Ctrl+Space` when typing, with an adaptive bottom shortcut dock. Adds multi-token keyword searching in `ImagePickerModel.js`.

Version 1.8 adds the **Pixel Minimized Bubble & macOS Window Controls**: a Google Pixel / Material 3 floating minimized app bubble with horizontal hover expansion and multi-workspace isolation, macOS traffic-light window buttons (🔴 Close, 🟡 Minimize, 🟢 Maximize), native border and diagonal corner mouse resizing, keyboard resize shortcuts, smart snapping with toggle-unsnap memory, and clean layout isolation. See [Floating Mode Guide](docs/FLOATING-MODE.md).

Version 1.7 adds the **Windows & macOS-style Floating Desktop Experience**: freeform floating window management, native `hyprbars` titlebars with Close (`×`), Maximize (`□`), and Minimize (`−`) buttons, titlebar double-click maximization, an interactive bottom desktop dock (`omarchy.dock`) acting as the minimization shelf and pinned app launcher, drop shadows for depth, solid opacity overrides, and seamless layout cycling (`SUPER + L` / `SUPER + ALT + L`).

Version 1.6 adds native background-only glass for Spotify, Files, ChatGPT, the AntiGravity app and Foot, with solid foreground content and gentle compositor blur. Spotify fullscreen color backdrops and decorative gradients are removed. See [background glass setup](reference/background-glass/README.md) and [Spotify live sync](reference/spotify-sync/README.md). The optional [universal monitor](reference/background-glass/universal/README.md) covers current/future installed desktop apps and notifies when a native theme recipe is missing. Pet changes are excluded.

Version 1.4 adds a quieter shared glass material, compact menu motion, a Caelestia SearchBar refinement and an optional minimal live-status lock view. See [balanced glass references](reference/shared-glass/README.md) and [lock integration boundaries](reference/modern-lock/README.md).

Version 1.1 adds preset-aware native controls for Omarchy and a Caelestia overlay for DaemonOS. It preserves both desktop identities and retains the original optional snippets. See [Refinement and rollback](docs/REFINEMENT.md) and [component licensing](docs/COMPONENT-PROVENANCE.md).

This project was developed through an AI-assisted workflow. The concept, customization, configuration, testing, integration, and final iteration were directed and carried out by me.

---

## My Contribution

I did not write Omarchy, Quickshell, or Hyprland from scratch. What I contributed:

- **Pixel Minimized Bubble Plugin** (`plugins/community.floating-bubble/` & `docs/FLOATING-MODE.md`): Designed and built the Material 3 / Pixel floating bubble in Quickshell QML. Features icons-only display, smooth horizontal hover expansion, strict collision avoidance against maximized windows, and complete multi-workspace isolation so each workspace remembers only its own minimized apps.
- **Encrypted Disk Boot Unlock & Sync** (`reference/boot-unlock/`): Built the Frosted Monolith early-boot kernel storage unlock UI for Plymouth LUKS and automated background wallpaper sync engine with `limine-mkinitcpio` and real-time desktop notification feedback.
- **Virtualized Community Arc Deck Plugin** (`plugins/community.image-picker/`): Engineered the 11-delegate ring buffer pool algorithm and space-in-search multi-term filtering, dropping QML items by 99.6% across large catalogs and enabling instant deck presentation without compositor freeze.
- **macOS Traffic Light Titlebars** (`snippets/floating-mode.lua`): Integrated circular traffic-light window controls (🔴 Close, 🟡 Minimize, 🟢 Maximize) with hover icons and titlebar double-click maximization.
- **Native Window Resizing Polish**: Configured `resize_on_border = true` and `extend_border_grab_area = 18` for effortless mouse edge and corner dragging, plus directional keyboard resize bindings (<kbd>SUPER</kbd> + <kbd>CTRL</kbd> + Arrows/`+`/`-`).
- **Smart Snapping & Unsnapping Engine** (`bin/omarchy-hyprland-window-snap`): Built snapping with toggle geometry memory, returning windows to their exact pre-snap floating position when re-triggered.
- **Minimization & Restore Tools** (`bin/omarchy-hyprland-window-minimize` & `bin/omarchy-hyprland-window-restore`): Implemented reliable workspace tagging and restore dispatching across special workspaces.
- **Ergonomic Keybindings Snippet** (`snippets/bindings-ergonomic.lua`): Audited and wired workspace layout cycling (`SUPER + L` / `SUPER + ALT + L` for Tiling -> Scrolling -> Floating), snapping, resizing, and window restore.
- **Frosted Glass Snippet** (`snippets/looknfeel-glass.lua`): Tuned Hyprland `decoration` parameters — blur radius, passes, layerrule blur targets, window opacity, and shadow settings — to produce a frosted glass aesthetic on Wayland.
- **Floating Bar Layout Snippet** (`snippets/shell-bar-layout.json`): Designed a `shell.json` layout configuration placing a center island telemetry widget (`daemon0.system-pulse`) with balanced left and right widget clusters for the Omarchy Quickshell bar.
- **Interactive Dock Layout Snippet** (`snippets/shell-dock-layout.json`): Configured the Quickshell desktop dock for pinned apps and minimization shelf.
- **Testing & Verification**: Automated unit tests and test suites covering all snippets, plugins, and helper scripts.

---

## Based On / Credits

- **[Omarchy](https://github.com/basecamp/omarchy)** — The open-source Arch Linux desktop environment by Basecamp. All snippets are designed as drop-in complements to Omarchy's configuration files (`looknfeel.lua`, `shell.json`, `bindings.lua`). No Omarchy core files are replaced.
- **[Hyprland](https://hyprland.org)** — The Wayland tiling compositor whose configuration system (`decoration`, `animations`, `binds`) these snippets target.
- **[Quickshell](https://quickshell.outfoxxed.me)** — The Qt6 QML desktop shell. The bar layout snippet targets Quickshell's `shell.json` widget configuration.

**Related Repos**:
- [omarchy-motion-presets](https://github.com/aarushdalal/omarchy-motion-presets) — 19 Hyprland animation preset Lua files
- [omarchy-theme-transitions](https://github.com/aarushdalal/omarchy-theme-transitions) — GPU GLSL theme transition shaders
- [omarchy-system-pulse](https://github.com/aarushdalal/omarchy-system-pulse) — System telemetry center-island widget
- [omarchy-aesthetic-themes](https://github.com/aarushdalal/omarchy-aesthetic-themes) — Anime color themes and live wallpapers

---

## Repository Structure

```
omarchy-shell-polish/
├── bin/
│   ├── omarchy-hyprland-window-minimize    # Tag and minimize floating windows
│   ├── omarchy-hyprland-window-restore     # Restore latest, all, or specific windows
│   └── omarchy-hyprland-window-snap        # Snap left/right/center with unsnap memory
├── plugins/
│   └── community.floating-bubble/          # Pixel / Material 3 floating minimized bubble
│       ├── manifest.json
│       ├── Service.qml
│       └── FloatingBubbleWindow.qml
├── snippets/
│   ├── floating-mode.lua                   # macOS traffic lights, edge resizing, shadows
│   ├── shell-dock-layout.json              # Interactive dock configuration & pinned apps
│   ├── looknfeel-glass.lua                 # Frosted glass blur + opacity parameters
│   ├── shell-bar-layout.json               # Center island floating bar layout
│   └── bindings-ergonomic.lua              # Ergonomic keybindings (Super+L, resize, snap)
├── docs/
│   ├── FLOATING-MODE.md                    # Comprehensive Floating Desktop UX guide
│   ├── RELEASE-NOTES.md                    # Version release highlights
│   ├── BAR-POLISH.md                       # Top bar and bottom dock layout guide
│   └── KEYBINDING-AUDIT.md                 # Conflict-free keybinding audit table
├── tests/                                  # Automated regression test suites
├── install.sh
├── VERSION
└── CHANGELOG.md
```

---

## Snippets Overview

### 1. Floating Desktop Mode (`snippets/floating-mode.lua`)

Transforms any workspace into a freeform floating desktop experience:

- Native `hyprbars` window titlebars with macOS traffic light controls: Close (`🔴 ×`), Minimize (`🟡 −`), and Maximize (`🟢 ＋`).
- Double-clicking titlebars toggles maximized state.
- Native border and corner grab areas for smooth mouse resizing (`resize_on_border = true`).
- Drop shadows (`range: 16`, `render_power: 3`) for natural visual depth across overlapping windows.
- Solid opacity override (`1.0`) ensuring background documents never bleed through.
- Detailed guide: [docs/FLOATING-MODE.md](docs/FLOATING-MODE.md).

### 2. Ergonomic Keybindings (`snippets/bindings-ergonomic.lua`)

A conflict-free, fully-audited Hyprland keybinding set:

- **Workspace Layout Cycling**: `SUPER + L` (Cycle forward: Tiling → Scrolling → **Floating**), `SUPER + ALT + L` (Cycle backward).
- **Window Snapping**: `SUPER + ALT + Left/Right/Down/Up` (Snap left/right, center/unsnap, maximize).
- **Keyboard Resizing**: `SUPER + CTRL + Arrows` (width/height), `SUPER + CTRL + =/-` (diagonal whole size).
- **Window Restore Engine**: `SUPER + CTRL + M` (restore latest), `SUPER + CTRL + SHIFT + M` (restore all on workspace).
- **Window Management**: `SUPER + T` (float single window), `SUPER + P` (pseudo), `SUPER + S` (scratchpad), `SUPER + SHIFT + SPACE` (top bar toggle).

### 3. Frosted Glass (`snippets/looknfeel-glass.lua`)

Hyprland `decoration` parameters for frosted glass window and layer blur:

- Blur radius, passes, and `layerrule blur` targets for the Omarchy top bar and pop-ups.
- Window opacity tuned for terminals and editors.
- Shadow spread and color matched to active Omarchy theme accent.

Apply by merging into `~/.config/hypr/looknfeel.lua` and running `hyprctl reload`.

### 4. Floating Bar Layout (`snippets/shell-bar-layout.json`)

A `shell.json` layout snippet for the Omarchy Quickshell bar:

- Places `daemon0.system-pulse` as the center anchor.
- Balances left cluster (workspaces, active window) and right cluster (cloud sync, config time machine, tray, clock).

Merge into `~/.config/omarchy/shell.json` and run `omarchy-restart-shell`.

### 5. Interactive Desktop Dock (`snippets/shell-dock-layout.json`)

A `shell.json` dock snippet for floating workspaces:

- Surfaces on floating workspaces as the dedicated shelf for minimized windows and pinned quick-launch applications.
- Supports bottom, top, left, or right positioning and auto-hide mode.

Merge into `~/.config/omarchy/shell.json` under `"dock"` and run `omarchy-restart-shell`.

### 6. Encrypted Disk Boot Unlock & Automated Sync (`reference/boot-unlock/`)

![Encrypted Disk Unlock Screen](reference/boot-unlock/boot-unlock-preview.png)

#### What It Does
- **Theme-Synchronized Bootloader**: Mirrors your active Omarchy desktop wallpaper to the Plymouth early-boot kernel unlock screen (LUKS encrypted disk passphrase prompt) and SDDM login greeter.
- **Frosted Monolith Aesthetic**: Renders a centered frosted glass card with 26px rounded corners, ambient Gaussian blur (`0x18`), and a minimalist masked password field.
- **Zero-Prompt Automation**: Fully automated through an unprivileged cache (`/var/cache/multienv/background.png`) and background `limine-mkinitcpio` trigger—no terminal popups or root password requests when switching wallpapers.
- **Real-Time Desktop Feedback**: Fires transient desktop notifications (`notify-send`) when the sync starts and updates in-place upon successful completion.

#### What Changes After Installing It
- **Plymouth Theme**: Sets active theme in `/etc/plymouth/plymouthd.conf` to `omarchy`.
- **System Sync Script**: Installs `/usr/local/bin/omarchy-plymouth-sync` and sudoers rule `/etc/sudoers.d/99-omarchy-plymouth-sync`.
- **Theme-Set Hook**: Adds `~/.config/omarchy/hooks/theme-set.d/25-sddm-wallpaper-sync.sh` to trigger on wallpaper changes.
- **Initramfs Rebuilds**: The system initramfs is updated automatically in the background via `limine-mkinitcpio` whenever a wallpaper changes.
- **Zero Breaking Changes**: Your LUKS encryption keys, crypttab parameters, kernel command line, and in-session lock screen (`hyprlock`) remain completely untouched.

See [reference/boot-unlock/README.md](reference/boot-unlock/README.md) for step-by-step setup instructions.

---

## Requirements

- **Omarchy** `4.5.0` / Hyprland `0.56.2` / Quickshell `0.3.1`
- Arch Linux rolling base
