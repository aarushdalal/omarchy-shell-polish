# Minimal Modern Lock view with quiet status

Optional view overlay for an existing compatible `daemon0.modern-lock` host. Copy `LockView.qml`, `LockTelemetry.qml`, `LockStats.js` and `LICENSE` together. It is not installed automatically. Keep the host service, PAM and fingerprint policy in place.

## Features & Fixes
- **Instant Cached Wallpaper & 10px Layer Blur (`LockView.qml`)**: Uses `layer.effect: MultiEffect` (`blurMax: 10`) on the `Image`, decodes asynchronously (`asynchronous: true`) so lock/wake transitions never stall the QML main thread, caches the decoded 1280px texture (`cache: true`, avoiding 1px initial decode before layout), and displays the theme background color only while `wallpaper.status !== Image.Ready` so desktop windows never flash through while decoding.
- **Symlinked Theme & External Mount Background Resolution (`resolve-lock-background.sh`)**: Reference background resolver for host `Service.qml` implementations. Resolves `~/.local/state/omarchy/current/background` cleanly across symlinked `~/.config/omarchy/themes` directories, `~/.local/share/omarchy`, user directories, and external mounts (`/mnt/*`, `/run/media/*`, `/media/*`), while still enforcing regular-file, image-extension, and 64 MiB size checks.
- **Quiet System Status**: Read-only `/proc/stat` deltas and `/proc/meminfo` available memory provide CPU and RAM; UPower supplies battery presence/percentage and external-power state. Sampling starts only while the view has a visible window at a one-second interval.

Tests exercise parser boundaries, real read-only measurements, masked input, keyboard focus, busy/error feedback, compact layout, reduced motion, and symlinked wallpaper resolution. User-specific power and authentication service code is excluded from this reference.
