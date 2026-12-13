#!/usr/bin/env python3
"""Workstation Config Git Tree Manager.

Mirrors every discoverable user, desktop, AI-agent, and readable system
configuration on the workstation into a single versioned Git tree at
~/.local/share/workstation-config-git, with strict secret/cache/binary
filtering, atomic snapshot commits, real-time inotify watching, and safe
restore support.
"""

from __future__ import annotations

import argparse
import ast
import datetime as dt
import errno
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

HOME = Path.home()
REPO_DIR = Path(
    os.environ.get(
        "WORKSTATION_GIT_REPO",
        str(HOME / ".local" / "share" / "workstation-config-git"),
    )
)
LOCK_FILE = Path(
    os.environ.get(
        "WORKSTATION_GIT_LOCK",
        str(HOME / ".local" / "state" / "workstation-config-git.lock"),
    )
)
STATE_DIR = HOME / ".local" / "state" / "workstation-config-git"
LOG_DIR = STATE_DIR
QUARANTINE_DIR = STATE_DIR / "quarantine"
GUARD_LOG = STATE_DIR / "guard.log"
KNOWN_GOOD_REF = "refs/heads/known-good"

MAX_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB max per config file

# Security denylist: matched against lowercase filename or relative path components.
SECRET_NAME_GLOBS = (
    "*id_rsa*",
    "*id_ed25519*",
    "*id_ecdsa*",
    "*id_dsa*",
    "*.pem",
    "*.key",
    "*.keystore",
    "*.p12",
    "*.pfx",
    "*.kdbx",
    "*keepass*",
    "*secret*",
    "*credential*",
    "*token*",
    "*password*",
    "*passwd-*",
    "shadow",
    "shadow-*",
    "gshadow",
    "gshadow-*",
    "tpasswd*",
    "*oauth*",
    "*auth.json",
    "*_auth.json",
    "*accounts.json",
    "rclone.conf",
    "rclone.conf.*",
    "hosts.yml",
    "*cookie*",
    ".pulse-cookie",
    ".netrc",
    ".npmrc",
    ".pypirc",
    ".git-credentials",
    ".env",
    ".env.*",
    "*.env",
    "*.env.*",
    ".envrc",
    "known_hosts*",
    "authorized_keys*",
    "*private-keys*",
    "*secring*",
    "*gnome-keyring*",
    "*kwallet*",
    "pairing.key",
    "daemon-music-session.js",
)

SECRET_DIR_NAMES = frozenset(
    {
        ".ssh",
        ".gnupg",
        ".pki",
        "keyrings",
        "private",
        "private-keys-v1.d",
        "system-connections",
        "rclone",
        "gnupg",
        "sudoers.d",
        "credstore",
        "credstore.encrypted",
        "daemon-tv-private",
    }
)

NOISE_DIR_NAMES = frozenset(
    {
        ".git",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
        "venv",
        "target",
        "dist",
        "build",
        "Cache",
        "Code Cache",
        "GPUCache",
        "GPUPersistentCache",
        "DawnGraphiteCache",
        "DawnWebGPUCache",
        "Crashpad",
        "CachedData",
        "CachedProfilesData",
        "CachedExtensionVSIXs",
        "blob_storage",
        "Service Worker",
        "WebStorage",
        "Local Storage",
        "Session Storage",
        "IndexedDB",
        "workspaceStorage",
        "globalStorage",
        "History",
        "Dictionaries",
        "Partitions",
        "logs",
        "log",
        "tmp",
        ".cache",
        "cloud-sync-stream",
        "cloud-sync-snapshots",
    }
)

BINARY_OR_MEDIA_EXTS = frozenset(
    {
        ".sqlite",
        ".sqlite3",
        ".sqlite-wal",
        ".sqlite-shm",
        ".db",
        ".db-wal",
        ".db-shm",
        ".rdb",
        ".asar",
        ".bin",
        ".dat",
        ".o",
        ".a",
        ".so",
        ".dll",
        ".dylib",
        ".exe",
        ".pyc",
        ".pyo",
        ".wasm",
        ".rkyv",
        ".pb",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".gif",
        ".bmp",
        ".ico",
        ".icns",
        ".mp4",
        ".mkv",
        ".webm",
        ".mov",
        ".avi",
        ".mp3",
        ".flac",
        ".wav",
        ".ogg",
        ".m4a",
        ".ttf",
        ".otf",
        ".woff",
        ".woff2",
        ".eot",
        ".zip",
        ".tar",
        ".gz",
        ".bz2",
        ".xz",
        ".zst",
        ".7z",
        ".rar",
        ".iso",
        ".img",
        ".qcow2",
        ".vdi",
        ".pdf",
        ".pack",
        ".idx",
        ".lock",
    }
)

NOISE_FILE_GLOBS = (
    "*.swp",
    "*.swo",
    "*~",
    "*.tmp",
    "*.bak",
    "*.bak.*",
    "*.backup*",
    "*.old*",
    "*.orig",
    "*.log",
    "*.pid",
    "*.sock",
    "*.so.*",
    "*.tar.*",
    "hwdb.bin",
    "ld.so.cache",
    "*.zwc",
)

# Top-level ~/.config entries whose main tree is browser/Electron profile storage
# (safe NativeMessagingHosts/*.json and obsidian/*.json are synced selectively).
CONFIG_HEAVY_EXCLUDES = frozenset(
    {
        "BraveSoftware",
        "google-chrome",
        "google-chrome-beta",
        "google-chrome-unstable",
        "google-chrome-for-testing",
        "google-chrome-headless",
        "chromium",
        "microsoft-edge",
        "microsoft-edge-dev",
        "opera",
        "vivaldi",
        "vivaldi-snapshot",
        "mozilla",
        "discord",
        "Crunchyroll",
        "heroic",
        "1Password",
        "basic-memory",
        "obsidian",
        "rclone",
        "pulse",
        "Antigravity",  # Large Electron storage; Antigravity IDE/User + ~/.gemini/antigravity-cli synced separately
        "Codex",  # Chromium/Electron app runtime; ~/.codex CLI config synced separately under ai-agents/
        "miopen",
        "go",
    }
)

THEME_CONFIG_EXTS = frozenset(
    {
        ".toml",
        ".lua",
        ".theme",
        ".json",
        ".jsonc",
        ".conf",
        ".css",
        ".rgb",
        ".ini",
        ".sh",
        ".yaml",
        ".yml",
        ".kvconfig",
        ".colors",
    }
)

ETC_EXCLUDE_SUBTREES = (
    "skel",
    "brltty",
    "ca-certificates",
    "ssl/certs",
    "ssl/private",
    "pacman.d/gnupg",
    "NetworkManager/system-connections",
    "credstore",
    "credstore.encrypted",
    "sudoers.d",
)


@dataclass
class SyncStats:
    copied: int = 0
    updated: int = 0
    symlinks: int = 0
    removed: int = 0
    skipped_secret: int = 0
    skipped_unreadable: int = 0
    skipped_heavy: int = 0
    errors: int = 0


def is_secret_name(name: str, rel_parts: tuple[str, ...] = ()) -> bool:
    """Return True if filename or any parent directory matches security denylist."""
    low = name.lower()
    for part in rel_parts:
        if part.lower() in SECRET_DIR_NAMES:
            return True
    if low in SECRET_DIR_NAMES:
        return True
    for pat in SECRET_NAME_GLOBS:
        if fnmatch.fnmatch(low, pat):
            return True
    if low.startswith("sudoers"):
        return True
    return False


def is_noise_file(name: str) -> bool:
    """Return True if file is a cache, binary, media, or temp artifact."""
    low = name.lower()
    for pat in NOISE_FILE_GLOBS:
        if fnmatch.fnmatch(low, pat):
            return True
    _, ext = os.path.splitext(low)
    if ext in BINARY_OR_MEDIA_EXTS:
        return True
    return False


def is_elf_or_binary_file(path: Path) -> bool:
    """Detect ELF binaries or NUL-containing binary blobs without loading whole file."""
    try:
        with path.open("rb") as fh:
            head = fh.read(4096)
    except OSError:
        return True
    if not head:
        return False
    if head.startswith(b"\x7fELF"):
        return True
    if b"\x00" in head:
        return True
    return False


def should_skip_file(
    src: Path,
    name: str,
    rel_parts: tuple[str, ...],
    stats: SyncStats,
    *,
    allow_small_svg: bool = True,
    max_bytes: int = MAX_FILE_BYTES,
) -> bool:
    """Fast metadata/name safety predicate for regular files."""
    if is_secret_name(name, rel_parts):
        stats.skipped_secret += 1
        return True
    if is_noise_file(name):
        stats.skipped_heavy += 1
        return True
    try:
        st = src.lstat()
    except OSError:
        stats.skipped_unreadable += 1
        return True
    if st.st_size > max_bytes:
        stats.skipped_heavy += 1
        return True
    if not os.access(src, os.R_OK):
        stats.skipped_unreadable += 1
        return True
    low = name.lower()
    if low.endswith(".svg") and not allow_small_svg:
        stats.skipped_heavy += 1
        return True
    return False


def ensure_parent(dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)


def sync_symlink(src: Path, dst: Path, expected_files: set[Path], stats: SyncStats) -> None:
    """Mirror a symlink cleanly without following its target."""
    try:
        target = os.readlink(src)
    except OSError:
        stats.skipped_unreadable += 1
        return
    expected_files.add(dst)
    ensure_parent(dst)
    if dst.is_symlink():
        try:
            if os.readlink(dst) == target:
                return
        except OSError:
            pass
        dst.unlink()
    elif dst.exists():
        if dst.is_dir():
            shutil.rmtree(dst)
        else:
            dst.unlink()
    try:
        os.symlink(target, dst)
        stats.symlinks += 1
    except OSError:
        stats.errors += 1


def sync_regular_file(
    src: Path,
    dst: Path,
    expected_files: set[Path],
    stats: SyncStats,
    *,
    normalize_mode: int | None = None,
) -> None:
    """Copy src to dst only when size, content, or executable bit differs."""
    try:
        src_stat = src.stat()
    except OSError:
        stats.skipped_unreadable += 1
        return

    src_mode = normalize_mode if normalize_mode is not None else (src_stat.st_mode & 0o777)
    is_exec = bool(src_mode & 0o111)
    target_mode = 0o755 if is_exec else 0o644

    if dst.is_symlink():
        if is_elf_or_binary_file(src):
            stats.skipped_heavy += 1
            return
        dst.unlink()
    elif dst.is_dir():
        if is_elf_or_binary_file(src):
            stats.skipped_heavy += 1
            return
        shutil.rmtree(dst)
    elif dst.exists():
        try:
            dst_stat = dst.stat()
            if (
                dst_stat.st_size == src_stat.st_size
                and (dst_stat.st_mode & 0o111) == (target_mode & 0o111)
                and int(dst_stat.st_mtime) == int(src_stat.st_mtime)
            ):
                expected_files.add(dst)
                return
            if is_elf_or_binary_file(src):
                stats.skipped_heavy += 1
                return
            if dst_stat.st_size == src_stat.st_size:
                if src.read_bytes() == dst.read_bytes():
                    expected_files.add(dst)
                    if (dst_stat.st_mode & 0o777) != target_mode:
                        os.chmod(dst, target_mode)
                        stats.updated += 1
                    os.utime(dst, (src_stat.st_atime, src_stat.st_mtime))
                    return
        except OSError:
            pass
    else:
        if is_elf_or_binary_file(src):
            stats.skipped_heavy += 1
            return

    expected_files.add(dst)
    ensure_parent(dst)
    existed = dst.exists()
    try:
        shutil.copyfile(src, dst)
        os.chmod(dst, target_mode)
        os.utime(dst, (src_stat.st_atime, src_stat.st_mtime))
        if existed:
            stats.updated += 1
        else:
            stats.copied += 1
    except OSError:
        stats.errors += 1


def sync_tree(
    src_root: Path,
    dst_root: Path,
    expected_files: set[Path],
    stats: SyncStats,
    *,
    rel_exclude_pred: Callable[[tuple[str, ...], bool], bool] | None = None,
    file_filter_pred: Callable[[Path, str, tuple[str, ...]], bool] | None = None,
    normalize_mode: int | None = None,
    follow_root_symlink: bool = True,
) -> None:
    """Recursively mirror src_root into dst_root with filtering."""
    if follow_root_symlink:
        if not src_root.exists():
            return
        walk_root = src_root.resolve() if src_root.is_symlink() else src_root
    else:
        if not src_root.exists() and not src_root.is_symlink():
            return
        walk_root = src_root

    if not walk_root.is_dir():
        return

    stack: list[tuple[Path, tuple[str, ...]]] = [(walk_root, ())]
    while stack:
        cur_dir, rel_parts = stack.pop()
        try:
            entries = list(os.scandir(cur_dir))
        except OSError:
            stats.skipped_unreadable += 1
            continue

        for entry in entries:
            name = entry.name
            child_parts = rel_parts + (name,)
            child_src = Path(entry.path)
            child_dst = dst_root.joinpath(*child_parts)

            try:
                is_link = entry.is_symlink()
                is_dir = False if is_link else entry.is_dir(follow_symlinks=False)
            except OSError:
                stats.skipped_unreadable += 1
                continue

            if is_link:
                if is_secret_name(name, rel_parts):
                    stats.skipped_secret += 1
                    continue
                if rel_exclude_pred and rel_exclude_pred(child_parts, False):
                    stats.skipped_heavy += 1
                    continue
                sync_symlink(child_src, child_dst, expected_files, stats)
                continue

            if is_dir:
                if name in NOISE_DIR_NAMES or name.lower() in SECRET_DIR_NAMES:
                    stats.skipped_heavy += 1
                    continue
                if rel_exclude_pred and rel_exclude_pred(child_parts, True):
                    stats.skipped_heavy += 1
                    continue
                stack.append((child_src, child_parts))
                continue

            # Regular file
            if rel_exclude_pred and rel_exclude_pred(child_parts, False):
                stats.skipped_heavy += 1
                continue
            if file_filter_pred and not file_filter_pred(child_src, name, rel_parts):
                continue
            if should_skip_file(child_src, name, rel_parts, stats):
                continue
            sync_regular_file(
                child_src,
                child_dst,
                expected_files,
                stats,
                normalize_mode=normalize_mode,
            )


def sync_single_file(
    src: Path,
    dst: Path,
    expected_files: set[Path],
    stats: SyncStats,
) -> None:
    """Sync a single file or symlink if it passes safety checks."""
    if not src.exists() and not src.is_symlink():
        return
    if src.is_symlink():
        if is_secret_name(src.name):
            stats.skipped_secret += 1
            return
        sync_symlink(src, dst, expected_files, stats)
        return
    if not src.is_file():
        return
    if should_skip_file(src, src.name, (), stats):
        return
    sync_regular_file(src, dst, expected_files, stats)


def write_text_if_changed(dst: Path, content: str, expected_files: set[Path], stats: SyncStats) -> None:
    """Write generated metadata file only if content differs."""
    expected_files.add(dst)
    ensure_parent(dst)
    if dst.exists() and not dst.is_symlink():
        try:
            if dst.read_text(encoding="utf-8") == content:
                return
        except OSError:
            pass
    existed = dst.exists()
    dst.write_text(content, encoding="utf-8")
    os.chmod(dst, 0o644)
    if existed:
        stats.updated += 1
    else:
        stats.copied += 1


def prune_unexpected(repo_root: Path, expected_files: set[Path], stats: SyncStats) -> None:
    """Delete files in the Git tree that are no longer in expected_files."""
    protected_top = {".git", ".gitignore", "README.md"}
    for root, dirs, files in os.walk(repo_root, topdown=False, followlinks=False):
        root_path = Path(root)
        rel_root = root_path.relative_to(repo_root)
        if rel_root.parts and rel_root.parts[0] == ".git":
            continue
        for fname in files:
            fpath = root_path / fname
            if rel_root == Path(".") and fname in protected_top:
                continue
            if fpath not in expected_files:
                try:
                    fpath.unlink()
                    stats.removed += 1
                except OSError:
                    stats.errors += 1
        for dname in dirs:
            dpath = root_path / dname
            if rel_root == Path(".") and dname == ".git":
                continue
            if dpath.is_symlink():
                if dpath not in expected_files:
                    try:
                        dpath.unlink()
                        stats.removed += 1
                    except OSError:
                        stats.errors += 1
                continue
            try:
                if not any(dpath.iterdir()):
                    dpath.rmdir()
            except OSError:
                pass


def run_cmd(cmd: list[str], timeout: int = 15) -> str:
    """Run a command cleanly and return stdout, or error note on failure."""
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ""


def sync_home_dotfiles(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Mirror home dotfiles and key top-level agent instruction files."""
    dst_home = repo / "home"
    explicit_files = (
        ".bashrc",
        ".zshrc",
        ".profile",
        ".bash_profile",
        ".bash_logout",
        ".XCompose",
        ".gitconfig",
        ".gitignore",
        ".lmstudio-home-pointer",
        ".tmux.conf",
        ".vimrc",
        ".inputrc",
        ".editorconfig",
        "AGENTS.md",
    )
    for rel in explicit_files:
        sync_single_file(HOME / rel, dst_home / rel, expected, stats)

    # Also auto-discover any other small dotfile configs (*rc, *profile, *.conf, *.toml, *.json)
    # in $HOME while excluding histories, cookies, credentials, and .claude.json (session state).
    skip_dot = {
        ".bash_history",
        ".zsh_history",
        ".python_history",
        ".viminfo",
        ".lesshst",
        ".wget-hsts",
        ".claude.json",
        ".guestfish",
        ".face",
        ".steampath",
        ".steampid",
    }
    try:
        for entry in os.scandir(HOME):
            name = entry.name
            if not name.startswith(".") or name in skip_dot or name in explicit_files:
                continue
            if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                continue
            if any(
                name.endswith(sfx)
                for sfx in ("rc", "profile", ".conf", ".toml", ".yaml", ".yml", ".ini")
            ):
                if ".backup" in name or "lifeos-backup" in name:
                    continue
                sync_single_file(Path(entry.path), dst_home / name, expected, stats)
    except OSError:
        pass

    if (HOME / "Work" / "AGENTS.md").is_file():
        sync_single_file(
            HOME / "Work" / "AGENTS.md",
            dst_home / "Work" / "AGENTS.md",
            expected,
            stats,
        )


def sync_xdg_config(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Mirror ~/.config with smart exclusions for heavy browser/IDE caches."""
    cfg_root = HOME / ".config"
    dst_cfg = repo / "config"
    if not cfg_root.is_dir():
        return

    def exclude_pred(parts: tuple[str, ...], is_dir: bool) -> bool:
        top = parts[0]
        if top in CONFIG_HEAVY_EXCLUDES:
            return True
        if top == "LIFEOS":
            # Backed up under ai-agents/claude/LIFEOS (and ~/.config/LIFEOS/USER)
            return len(parts) >= 2 and parts[1] in {"state", "logs", "cache"}
        if top == "omarchy":
            if len(parts) >= 2 and parts[1] in {
                "themes",  # Handled in themes/
                "extracted_wallpapers",
                "backgrounds",
                "ocr",
                "glass-apps",
                "wallpaper-library.json",
                "theme-names.json",
            }:
                return True
            if len(parts) >= 2 and parts[1].startswith("themes_backup_"):
                return True
            if len(parts) >= 3 and parts[1] == "theme-sync" and parts[2] == "backups":
                return True
            if (
                len(parts) >= 4
                and parts[1] == "plugins"
                and parts[2] == "radimsem.omafind"
                and parts[3] == "helper"
            ):
                return True
            if (
                len(parts) >= 4
                and parts[1] == "plugins"
                and parts[3] == "screenshots"
            ):
                return True
        if top in {"Code", "Antigravity IDE"}:
            # Track User/settings.json, keybindings.json, snippets, mcp.json, argv.json; skip workspace/globalStorage/History
            if len(parts) == 2 and parts[1] not in {"User", "argv.json", "languagepacks.json"}:
                return True
            if len(parts) >= 3 and parts[1] == "User" and parts[2] in {
                "History",
                "workspaceStorage",
                "globalStorage",
            }:
                return True
        if top == "ZCode" and len(parts) >= 2 and parts[1] in {"session", "cache"}:
            return True
        if top == "opencode" and len(parts) >= 2 and parts[1] == "node_modules":
            return True
        if top == "quickshell" and len(parts) >= 3 and parts[2] == "assets":
            # Keep small SVGs in assets; skip large images/fonts handled by should_skip_file
            return False
        if top == "gh" and len(parts) >= 2 and parts[1] == "hosts.yml":
            return True
        if top.startswith("kitty.pre-helm"):
            return True
        return False

    sync_tree(cfg_root, dst_cfg, expected, stats, rel_exclude_pred=exclude_pred)

    # Selectively recover safe browser NativeMessagingHosts and obsidian JSON configs
    for browser_rel in (
        "chromium/NativeMessagingHosts",
        "google-chrome/NativeMessagingHosts",
        "google-chrome-beta/NativeMessagingHosts",
        "google-chrome-unstable/NativeMessagingHosts",
        "BraveSoftware/Brave-Browser/NativeMessagingHosts",
        "BraveSoftware/Brave-Browser-Beta/NativeMessagingHosts",
        "BraveSoftware/Brave-Browser-Nightly/NativeMessagingHosts",
        "microsoft-edge/NativeMessagingHosts",
        "microsoft-edge-dev/NativeMessagingHosts",
    ):
        bdir = cfg_root / browser_rel
        if bdir.is_dir():
            sync_tree(bdir, dst_cfg / browser_rel, expected, stats)

    obs_dir = cfg_root / "obsidian"
    if obs_dir.is_dir():
        for name in ("obsidian.json",):
            sync_single_file(obs_dir / name, dst_cfg / "obsidian" / name, expected, stats)

    # Antigravity GUI User preferences (small JSONs only)
    agy_user = cfg_root / "Antigravity" / "User"
    if agy_user.is_dir():
        for name in ("settings.json", "keybindings.json", "mcp.json"):
            sync_single_file(
                agy_user / name,
                dst_cfg / "Antigravity" / "User" / name,
                expected,
                stats,
            )


def sync_themes_configs(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Mirror theme configuration files from ~/.config/omarchy/themes without media."""
    themes_root = HOME / ".config" / "omarchy" / "themes"
    dst_themes = repo / "themes"
    if not themes_root.exists():
        return

    def exclude_pred(parts: tuple[str, ...], is_dir: bool) -> bool:
        if is_dir and parts[-1] in {"backgrounds", "wallpapers", "preview"}:
            return True
        return False

    def file_pred(_src: Path, name: str, _rel: tuple[str, ...]) -> bool:
        low = name.lower()
        if low.startswith("preview") or low.startswith("unlock"):
            return False
        if name == ".aether-managed":
            return True
        _, ext = os.path.splitext(low)
        return ext in THEME_CONFIG_EXTS

    sync_tree(
        themes_root,
        dst_themes,
        expected,
        stats,
        rel_exclude_pred=exclude_pred,
        file_filter_pred=file_pred,
        normalize_mode=0o644,
        follow_root_symlink=True,
    )


def sync_local_bin(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Mirror text scripts/wrappers in ~/.local/bin and manifest compiled binaries."""
    bin_root = HOME / ".local" / "bin"
    dst_bin = repo / "local-bin"
    if not bin_root.is_dir():
        return

    binaries_manifest = ["# name\tkind\ttarget_or_sha256\tsize_bytes"]
    try:
        entries = sorted(os.scandir(bin_root), key=lambda e: e.name)
    except OSError:
        return

    for entry in entries:
        name = entry.name
        if name.startswith(".omarchy-stale-scripts-backup") or name.startswith("."):
            continue
        p = Path(entry.path)
        if entry.is_symlink():
            try:
                target = os.readlink(p)
            except OSError:
                continue
            sync_symlink(p, dst_bin / name, expected, stats)
            binaries_manifest.append(f"{name}\tsymlink\t{target}\t0")
            continue
        if entry.is_dir(follow_symlinks=False):
            continue
        if is_secret_name(name) or is_noise_file(name):
            continue
        if is_elf_or_binary_file(p):
            try:
                st = p.stat()
                digest = hashlib.sha256(p.read_bytes()).hexdigest()
                binaries_manifest.append(f"{name}\telf_binary\tsha256:{digest}\t{st.st_size}")
            except OSError:
                pass
            continue
        sync_single_file(p, dst_bin / name, expected, stats)

    write_text_if_changed(
        repo / "system-meta" / "local-bin-binaries.tsv",
        "\n".join(binaries_manifest) + "\n",
        expected,
        stats,
    )


def sync_local_share_and_state(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Mirror config-bearing trees under ~/.local/share and ~/.local/state."""
    share_root = HOME / ".local" / "share"
    dst_share = repo / "local-share"

    share_subtrees = (
        ("applications", None),
        ("easyeffects", None),
        ("folio/plugins", None),
        ("nautilus/scripts", None),
        ("nautilus-python", None),
        ("omarchy-screensaver", None),
        ("tablet-mode", None),
        ("xdg-desktop-portal", None),
        ("fontconfig", None),
        ("harness-mods", lambda parts, _d: parts[0] in {"node_modules", ".git"}),
        (
            "caelestia",
            lambda parts, _d: parts[0] in {"omarchy-wallpapers", "wallpapers"},
        ),
        (
            "omarchy",
            lambda parts, _d: parts[0]
            not in {"bin", "config", "default", "etc-overrides", "migrations", "shell"},
        ),
    )

    for rel, pred in share_subtrees:
        src = share_root / rel
        if src.exists():
            sync_tree(src, dst_share / rel, expected, stats, rel_exclude_pred=pred)

    state_root = HOME / ".local" / "state"
    dst_state = repo / "local-state"
    for rel in (
        "omarchy/animation-intensity",
        "omarchy/animation-style",
        "omarchy/reduced-motion",
        "omarchy/theme-transition-mode",
        "omarchy/live-wallpaper.env",
        "omarchy/current",
        "omarchy/workspace-layouts",
        "omarchy/toggles",
        "omarchy/powerprofiles",
        "caelestia",
        "wireplumber/stream-properties",
        "wireplumber/default-routes",
        "wireplumber/default-nodes",
        "desktop-refinement",
    ):
        src = state_root / rel
        if src.is_dir():
            sync_tree(src, dst_state / rel, expected, stats)
        elif src.exists() or src.is_symlink():
            sync_single_file(src, dst_state / rel, expected, stats)


def sync_ai_agents(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Mirror AI agent configs, rules, skills, and hooks (strictly local, zero secrets)."""
    dst_ai = repo / "ai-agents"

    # ~/.agents
    if (HOME / ".agents").is_dir():
        sync_tree(HOME / ".agents", dst_ai / "agents-global", expected, stats)

    # ~/.claude (configs, skills, agents, commands, hooks, themes, LIFEOS core without node_modules/state)
    claude_dir = HOME / ".claude"
    if claude_dir.is_dir():
        for sub in ("settings.json", "CLAUDE.md", "skills", "agents", "commands", "hooks", "themes"):
            src = claude_dir / sub
            if src.is_dir():
                sync_tree(src, dst_ai / "claude" / sub, expected, stats)
            elif src.exists():
                sync_single_file(src, dst_ai / "claude" / sub, expected, stats)

        lifeos_dir = claude_dir / "LIFEOS"
        if lifeos_dir.is_dir():
            def lifeos_exclude(parts: tuple[str, ...], _d: bool) -> bool:
                if parts[0] in {"RELAY", "USER"}:
                    return True  # USER is synced via ~/.config/LIFEOS/USER -> config/LIFEOS
                if len(parts) >= 2 and parts[0] == "PULSE" and parts[1] in {"state", "logs", "node_modules"}:
                    return True
                return False

            sync_tree(
                lifeos_dir,
                dst_ai / "claude" / "LIFEOS",
                expected,
                stats,
                rel_exclude_pred=lifeos_exclude,
            )

    # ~/.codex
    codex_dir = HOME / ".codex"
    if codex_dir.is_dir():
        for sub in ("config.toml", "instructions.md", "AGENTS.md", "hooks.json", "skills", "automations", "plugins"):
            src = codex_dir / sub
            if src.is_dir():
                sync_tree(src, dst_ai / "codex" / sub, expected, stats)
            elif src.exists():
                sync_single_file(src, dst_ai / "codex" / sub, expected, stats)

    # ~/.copilot
    copilot_dir = HOME / ".copilot"
    if copilot_dir.is_dir():
        for sub in ("config.json", "instructions.md", "settings.json", "mcp-config.json", "hooks", "skills"):
            src = copilot_dir / sub
            if src.is_dir():
                sync_tree(src, dst_ai / "copilot" / sub, expected, stats)
            elif src.exists():
                sync_single_file(src, dst_ai / "copilot" / sub, expected, stats)

    # ~/.gemini
    gemini_dir = HOME / ".gemini"
    if gemini_dir.is_dir():
        for sub in ("settings.json", "projects.json", "trustedFolders.json", "GEMINI.md", "config"):
            src = gemini_dir / sub
            if src.is_dir():
                sync_tree(
                    src,
                    dst_ai / "gemini" / sub,
                    expected,
                    stats,
                    rel_exclude_pred=lambda parts, _d: parts[0] in {"cache", "tmp"},
                )
            elif src.exists():
                sync_single_file(src, dst_ai / "gemini" / sub, expected, stats)
        for sub in ("antigravity-cli/settings.json", "antigravity/mcp_config.json"):
            src = gemini_dir / sub
            if src.exists():
                sync_single_file(src, dst_ai / "gemini" / sub, expected, stats)

    # Remaining agent homes
    agent_trees = (
        (HOME / ".grok", "grok", ("config.toml", "hooks", "skills")),
        (HOME / ".hermes", "hermes", ("config.yaml", "plugins", "skills")),
        (HOME / ".kimi", "kimi", ("skills", "config.toml")),
        (HOME / ".omp" / "agent", "omp", ("skills", "settings.json")),
        (HOME / ".pi" / "agent", "pi", None),
        (HOME / ".qwen", "qwen", ("skills", "settings.json")),
        (HOME / ".zcode", "zcode", ("instructions.md", "skills", "cli/config.json", "cli/instructions.md", "cli/agents")),
        (HOME / ".herdr", "herdr", None),
        (HOME / ".magnitude", "magnitude", ("config.json",)),
        (HOME / ".mastracode", "mastracode", None),
    )
    for base, label, subs in agent_trees:
        if not base.is_dir():
            continue
        if subs is None:
            sync_tree(base, dst_ai / label, expected, stats)
        else:
            for sub in subs:
                src = base / sub
                if src.is_dir():
                    sync_tree(src, dst_ai / label / sub, expected, stats)
                elif src.exists():
                    sync_single_file(src, dst_ai / label / sub, expected, stats)


def sync_system_configs(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Mirror all world-readable /etc, /usr/local, and /usr/share desktop configs."""
    etc_root = Path("/etc")
    if etc_root.is_dir():
        def etc_exclude(parts: tuple[str, ...], _d: bool) -> bool:
            joined = "/".join(parts)
            for pref in ETC_EXCLUDE_SUBTREES:
                if joined == pref or joined.startswith(pref + "/"):
                    return True
            return False

        sync_tree(
            etc_root,
            repo / "etc",
            expected,
            stats,
            rel_exclude_pred=etc_exclude,
            follow_root_symlink=False,
        )

    for src, rel in (
        (Path("/usr/local/bin"), "usr-local/bin"),
        (Path("/usr/local/etc"), "usr-local/etc"),
        (Path("/usr/local/share/multienv"), "usr-local/share/multienv"),
        (Path("/usr/share/wayland-sessions"), "usr-share/wayland-sessions"),
        (Path("/usr/share/sddm/themes/multienv-selector"), "usr-share/sddm/themes/multienv-selector"),
    ):
        if src.is_dir():
            sync_tree(src, repo / rel, expected, stats)


def sync_system_meta(repo: Path, expected: set[Path], stats: SyncStats) -> None:
    """Capture declarative package lists, enabled services, and dconf database."""
    meta_dir = repo / "system-meta"

    commands = (
        ("pacman-explicit.txt", ["pacman", "-Qqe"]),
        ("pacman-aur.txt", ["pacman", "-Qqm"]),
        ("systemd-system-enabled.txt", ["systemctl", "list-unit-files", "--state=enabled", "--no-pager", "--no-legend"]),
        ("systemd-user-enabled.txt", ["systemctl", "--user", "list-unit-files", "--state=enabled", "--no-pager", "--no-legend"]),
        ("dconf-dump.ini", ["dconf", "dump", "/"]),
    )
    for fname, cmd in commands:
        out = run_cmd(cmd, timeout=20)
        if out:
            if fname != "dconf-dump.ini":
                out = "\n".join(sorted(line.strip() for line in out.splitlines() if line.strip())) + "\n"
            write_text_if_changed(meta_dir / fname, out, expected, stats)


def git_run(repo: Path, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def ensure_repo_initialized(repo: Path) -> None:
    """Initialize the workstation config Git repo and defense-in-depth .gitignore."""
    repo.mkdir(parents=True, exist_ok=True)
    os.chmod(repo, 0o700)
    if not (repo / ".git").exists():
        subprocess.run(["git", "init", "-b", "master", str(repo)], check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(repo), "config", "core.autocrlf", "false"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "-C", str(repo), "config", "gc.auto", "256"],
            check=True,
            capture_output=True,
        )

    gitignore = (
        "# Defense-in-depth exclusions for workstation-config-git\n"
        "*.key\n*.pem\n*.p12\n*.pfx\n*.kdbx\n"
        ".env\n.env.*\n*.secret\n*oauth*\n*credential*\n*token*\n"
        "*.sqlite*\n*.db*\n*.log\n*.tmp\n*.swp\n*.swo\n*~\n"
        "__pycache__/\nnode_modules/\n"
    )
    gi_path = repo / ".gitignore"
    if not gi_path.exists() or gi_path.read_text(encoding="utf-8") != gitignore:
        gi_path.write_text(gitignore, encoding="utf-8")

    readme = (
        "# Workstation Config Git Tree\n\n"
        "Automated versioned Git tree of workstation configuration files.\n\n"
        "## Tree Layout\n"
        "- `home/` — Shell dotfiles and user root configs (`~/.bashrc`, `~/.zshrc`, `AGENTS.md`, etc.)\n"
        "- `config/` — User application & desktop configs (`~/.config/*`)\n"
        "- `themes/` — Omarchy theme config/palette definitions (`~/.config/omarchy/themes/*`)\n"
        "- `local-bin/` — Custom scripts and wrappers (`~/.local/bin/*`)\n"
        "- `local-share/` — Desktop entries, shell QML, presets, and plugins (`~/.local/share/*`)\n"
        "- `local-state/` — Persistent desktop/audio state preferences (`~/.local/state/*`)\n"
        "- `ai-agents/` — AI CLI/agent configs, instructions, skills, and hooks (local-only)\n"
        "- `etc/` — Readable system configuration files (`/etc/*`)\n"
        "- `usr-local/` — `/usr/local/{bin,etc,share/multienv}`\n"
        "- `usr-share/` — `/usr/share/wayland-sessions` & SDDM multienv theme\n"
        "- `system-meta/` — `dconf` dump, `pacman` package lists, enabled systemd units, binary manifest\n\n"
        "## Common Commands\n"
        "- `workstation-git status` — Inspect repo & watcher health\n"
        "- `workstation-git log [N]` — View snapshot history\n"
        "- `workstation-git diff [REF]` — Diff snapshots\n"
        "- `workstation-git sync [-m \"msg\"]` — Sync & commit immediately\n"
        "- `workstation-git restore <tree-path> [commit]` — Safely restore a config file\n"
    )
    rm_path = repo / "README.md"
    if not rm_path.exists() or rm_path.read_text(encoding="utf-8") != readme:
        rm_path.write_text(readme, encoding="utf-8")


def summarize_changes(repo: Path) -> tuple[str, list[str]]:
    """Build a concise, informative commit title + changed file summary from git status."""
    st = git_run(repo, ["status", "--porcelain=v1", "-z"], check=True)
    raw = st.stdout
    entries: list[tuple[str, str]] = []
    idx = 0
    while idx < len(raw):
        nxt = raw.find("\0", idx)
        if nxt == -1:
            break
        item = raw[idx:nxt]
        idx = nxt + 1
        if len(item) < 4:
            continue
        code = item[:2]
        path = item[3:]
        if code[0] in ("R", "C"):
            nxt2 = raw.find("\0", idx)
            if nxt2 != -1:
                idx = nxt2 + 1
        entries.append((code.strip(), path))

    if not entries:
        return "", []

    buckets: dict[str, int] = {}
    added = modified = deleted = 0
    for code, path in entries:
        if "?" in code or "A" in code:
            added += 1
        elif "D" in code:
            deleted += 1
        else:
            modified += 1
        parts = path.split("/")
        if parts[0] == "config" and len(parts) >= 2:
            scope = parts[1]
        elif parts[0] == "etc" and len(parts) >= 2:
            scope = f"etc/{parts[1]}"
        elif parts[0] == "ai-agents" and len(parts) >= 2:
            scope = parts[1]
        else:
            scope = parts[0]
        buckets[scope] = buckets.get(scope, 0) + 1

    top_scopes = [k for k, _ in sorted(buckets.items(), key=lambda kv: (-kv[1], kv[0]))[:3]]
    scope_str = ", ".join(top_scopes)
    title = f"snapshot({scope_str}): +{added} ~{modified} -{deleted} ({len(entries)} file{'s' if len(entries) != 1 else ''})"
    lines = [f"[{code}] {p}" for code, p in entries[:100]]
    if len(entries) > 100:
        lines.append(f"... and {len(entries) - 100} more")
    return title, lines


def acquire_lock():
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    fh = LOCK_FILE.open("w")
    fcntl.flock(fh, fcntl.LOCK_EX)
    return fh


def perform_sync(
    *,
    full: bool = True,
    message: str | None = None,
    quiet: bool = False,
) -> int:
    """Sync workstation configs into the Git tree and commit if anything changed."""
    lock_fh = acquire_lock()
    try:
        t0 = time.monotonic()
        ensure_repo_initialized(REPO_DIR)

        expected: set[Path] = set()
        stats = SyncStats()

        sync_home_dotfiles(REPO_DIR, expected, stats)
        sync_xdg_config(REPO_DIR, expected, stats)
        sync_local_bin(REPO_DIR, expected, stats)
        sync_local_share_and_state(REPO_DIR, expected, stats)
        sync_ai_agents(REPO_DIR, expected, stats)

        if full:
            sync_themes_configs(REPO_DIR, expected, stats)
            sync_system_configs(REPO_DIR, expected, stats)
            sync_system_meta(REPO_DIR, expected, stats)
            prune_unexpected(REPO_DIR, expected, stats)
        else:
            # In fast mode (from real-time watcher), preserve existing themes/, etc/,
            # usr-local/, usr-share/, system-meta/ and only prune user-space trees.
            for sub in ("home", "config", "local-bin", "local-share", "local-state", "ai-agents"):
                sub_dir = REPO_DIR / sub
                if sub_dir.is_dir():
                    prune_unexpected(sub_dir, expected, stats)

        git_run(REPO_DIR, ["add", "-A"])

        # Check if there is anything staged (or if repo has no commits yet)
        has_head = git_run(REPO_DIR, ["rev-parse", "--verify", "HEAD"], check=False).returncode == 0
        diff_cached = git_run(REPO_DIR, ["diff", "--cached", "--quiet"], check=False)

        elapsed = time.monotonic() - t0
        if diff_cached.returncode == 0 and has_head:
            if not quiet:
                print(
                    f"No config changes detected ({elapsed:.2f}s; "
                    f"skipped_secret={stats.skipped_secret}, skipped_heavy={stats.skipped_heavy})."
                )
            return 0

        if not has_head:
            commit_title = message or f"initial: workstation config snapshot ({dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')})"
            _, lines = summarize_changes(REPO_DIR)
            body = f"Tracked files: {len(lines) if lines else 'initial tree'}\n"
        else:
            auto_title, lines = summarize_changes(REPO_DIR)
            commit_title = message or auto_title or "snapshot: config update"
            body = "\n".join(lines)

        commit_msg = f"{commit_title}\n\n{body}".strip()
        git_run(REPO_DIR, ["commit", "-m", commit_msg])
        rev = git_run(REPO_DIR, ["rev-parse", "--short", "HEAD"]).stdout.strip()
        if not quiet:
            print(
                f"Committed [{rev}] {commit_title} "
                f"({elapsed:.2f}s; +{stats.copied} ~{stats.updated} symlinks={stats.symlinks} -{stats.removed})"
            )
        return 0
    finally:
        fcntl.flock(lock_fh, fcntl.LOCK_UN)
        lock_fh.close()


def strip_jsonc_comments(text: str) -> str:
    """Strip // and /* */ comments from JSONC outside string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    escaped = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def resolve_tree_rel(live_path: Path) -> str | None:
    """Map a live filesystem path to its relative path inside the Git tree."""
    try:
        resolved = live_path.expanduser().absolute()
    except OSError:
        return None
    if is_secret_name(resolved.name, resolved.parts) or is_noise_file(resolved.name):
        return None

    # Special home-root files
    if resolved.parent == HOME:
        return f"home/{resolved.name}"
    if resolved == HOME / "Work" / "AGENTS.md":
        return "home/Work/AGENTS.md"

    themes_dir = HOME / ".config" / "omarchy" / "themes"
    try:
        themes_real = themes_dir.resolve()
        if resolved.is_relative_to(themes_real):
            rel = resolved.relative_to(themes_real)
            if any(p in {"backgrounds", "wallpapers", "preview"} for p in rel.parts):
                return None
            return f"themes/{rel.as_posix()}"
    except OSError:
        pass

    prefixes: tuple[tuple[Path, str], ...] = (
        (HOME / ".config", "config"),
        (HOME / ".local" / "bin", "local-bin"),
        (HOME / ".local" / "share", "local-share"),
        (HOME / ".local" / "state", "local-state"),
        (HOME / ".agents", "ai-agents/agents-global"),
        (HOME / ".claude", "ai-agents/claude"),
        (HOME / ".codex", "ai-agents/codex"),
        (HOME / ".copilot", "ai-agents/copilot"),
        (HOME / ".gemini", "ai-agents/gemini"),
        (HOME / ".grok", "ai-agents/grok"),
        (HOME / ".hermes", "ai-agents/hermes"),
        (HOME / ".kimi", "ai-agents/kimi"),
        (HOME / ".omp" / "agent", "ai-agents/omp"),
        (HOME / ".pi" / "agent", "ai-agents/pi"),
        (HOME / ".qwen", "ai-agents/qwen"),
        (HOME / ".zcode", "ai-agents/zcode"),
        (HOME / ".herdr", "ai-agents/herdr"),
        (HOME / ".magnitude", "ai-agents/magnitude"),
        (HOME / ".mastracode", "ai-agents/mastracode"),
        (Path("/etc"), "etc"),
        (Path("/usr/local"), "usr-local"),
        (Path("/usr/share"), "usr-share"),
    )
    for base, prefix in prefixes:
        if resolved.is_relative_to(base):
            rel = resolved.relative_to(base)
            parts = rel.parts
            if not parts:
                return None
            if any(p in NOISE_DIR_NAMES or p.lower() in SECRET_DIR_NAMES for p in parts):
                return None
            if prefix == "config" and parts[0] in CONFIG_HEAVY_EXCLUDES:
                if not (len(parts) >= 2 and parts[1] == "NativeMessagingHosts"):
                    if not (parts[0] == "obsidian" and parts[1:] == ("obsidian.json",)):
                        if not (parts[0] == "Antigravity" and parts[1:2] == ("User",)):
                            return None
            if prefix == "local-share" and parts[0] not in {
                "applications",
                "easyeffects",
                "folio",
                "nautilus",
                "nautilus-python",
                "omarchy-screensaver",
                "tablet-mode",
                "xdg-desktop-portal",
                "fontconfig",
                "harness-mods",
                "caelestia",
                "omarchy",
            }:
                return None
            if prefix == "local-state":
                allowed_omarchy_state = {
                    "animation-intensity",
                    "animation-style",
                    "reduced-motion",
                    "theme-transition-mode",
                    "live-wallpaper.env",
                    "current",
                    "workspace-layouts",
                    "toggles",
                    "powerprofiles",
                }
                if parts[0] == "omarchy" and (len(parts) < 2 or parts[1] not in allowed_omarchy_state):
                    return None
                if parts[0] not in {"omarchy", "caelestia", "wireplumber", "desktop-refinement"}:
                    return None
            return f"{prefix}/{rel.as_posix()}"
    return None


def log_guard(msg: str) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with GUARD_LOG.open("a", encoding="utf-8") as fh:
            fh.write(f"[{ts}] {msg}\n")
    except OSError:
        pass


def notify_guard(title: str, body: str, urgency: str = "critical") -> None:
    if shutil.which("notify-send"):
        try:
            subprocess.run(
                ["notify-send", "-u", urgency, "-a", "Workstation Config Guard", title, body],
                capture_output=True,
                timeout=3,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass


def validate_live_file(live_path: Path) -> tuple[bool, str]:
    """Validate syntax and critical config invariants of a live config file."""
    if not live_path.exists() or live_path.is_symlink() or not live_path.is_file():
        return True, "ok"
    if is_elf_or_binary_file(live_path):
        return True, "binary-skip"

    name = live_path.name
    low = name.lower()
    ext = live_path.suffix.lower()

    try:
        text = live_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return True, "unreadable-or-nonutf8"

    # 1. JSON / JSONC
    if ext == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            return False, f"Invalid JSON ({exc.msg} at line {exc.lineno}, col {exc.colno})"
        if live_path == HOME / ".config" / "omarchy" / "cloud-sync.json":
            if not isinstance(data, dict) or not isinstance(data.get("folders"), list) or not isinstance(data.get("exclude_patterns"), list):
                return False, "cloud-sync.json missing required 'folders' or 'exclude_patterns' list"
        return True, "json ok"

    if ext == ".jsonc":
        try:
            json.loads(strip_jsonc_comments(text))
        except json.JSONDecodeError as exc:
            return False, f"Invalid JSONC ({exc.msg} at line {exc.lineno}, col {exc.colno})"
        return True, "jsonc ok"

    # 2. TOML
    if ext == ".toml":
        try:
            tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            return False, f"Invalid TOML ({exc})"
        return True, "toml ok"

    # 3. YAML
    if ext in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore
            yaml.safe_load(text)
        except ImportError:
            pass
        except Exception as exc:
            return False, f"Invalid YAML ({exc})"
        return True, "yaml ok"

    # 4. Lua (Hyprland *.lua & plugins)
    if ext == ".lua" and shutil.which("luac"):
        res = subprocess.run(["luac", "-p", str(live_path)], capture_output=True, text=True, check=False)
        if res.returncode != 0:
            err = (res.stderr or res.stdout).strip().splitlines()[0:1]
            return False, f"Lua syntax error: {' '.join(err)}"
        return True, "lua ok"

    # 5. Python
    if ext == ".py":
        try:
            ast.parse(text, filename=str(live_path))
        except SyntaxError as exc:
            return False, f"Python syntax error at line {exc.lineno}: {exc.msg}"
        return True, "py ok"

    # 6. Shell scripts & shell dotfiles
    first_line = text.splitlines()[0].strip() if text else ""
    is_bash = ext in {".sh", ".bash"} or low in {".bashrc", ".bash_profile", ".bash_logout", ".profile"} or (
        first_line.startswith("#!") and ("bash" in first_line or first_line.endswith("/sh") or " sh" in first_line)
    )
    if is_bash and shutil.which("bash"):
        res = subprocess.run(["bash", "-n", str(live_path)], capture_output=True, text=True, check=False)
        if res.returncode != 0:
            err = (res.stderr or res.stdout).strip().splitlines()[0:1]
            return False, f"Shell syntax error: {' '.join(err)}"
        return True, "bash ok"

    if (ext == ".fish" or (first_line.startswith("#!") and "fish" in first_line)) and shutil.which("fish"):
        res = subprocess.run(["fish", "-n", str(live_path)], capture_output=True, text=True, check=False)
        if res.returncode != 0:
            err = (res.stderr or res.stdout).strip().splitlines()[0:1]
            return False, f"Fish syntax error: {' '.join(err)}"
        return True, "fish ok"

    # 7. QML (fail only on hard syntax/parse errors)
    if ext == ".qml" and shutil.which("qmllint"):
        res = subprocess.run(["qmllint", str(live_path)], capture_output=True, text=True, timeout=10, check=False)
        combined = f"{res.stdout}\n{res.stderr}"
        if res.returncode != 0 and any(tok in combined for tok in ("Error:", "Expected", "Unexpected", "Syntax error")):
            err = [ln.strip() for ln in combined.splitlines() if "Error" in ln or "Expected" in ln or "Unexpected" in ln][:2]
            return False, f"QML syntax error: {' | '.join(err) or combined.strip()[:200]}"
        return True, "qml ok"

    # 8. Systemd user units
    if live_path.is_relative_to(HOME / ".config" / "systemd" / "user") and ext in {".service", ".timer", ".path", ".socket"}:
        if shutil.which("systemd-analyze"):
            res = subprocess.run(
                ["systemd-analyze", "verify", "--user", str(live_path)],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            combined = f"{res.stdout}\n{res.stderr}"
            if res.returncode != 0 and any(tok in combined for tok in ("Failed to parse", "Unknown section", "Invalid", "Bad ")):
                err = [ln.strip() for ln in combined.splitlines() if ln.strip()][:2]
                return False, f"Systemd unit error: {' | '.join(err)}"
        return True, "systemd ok"

    return True, "ok"


def check_hypr_errors() -> str:
    """Return Hyprland configerrors text if Hyprland is active and has errors."""
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or not shutil.which("hyprctl"):
        return ""
    try:
        res = subprocess.run(["hyprctl", "configerrors"], capture_output=True, text=True, timeout=4, check=False)
        if res.returncode != 0:
            return ""
        out = res.stdout.strip()
        if out and "no errors" not in out.lower():
            return out
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ""


def is_quickshell_alive() -> bool:
    """Return True if quickshell / omarchy-shell is running and responsive."""
    if shutil.which("omarchy-shell"):
        try:
            res = subprocess.run(["omarchy-shell", "shell", "ping"], capture_output=True, text=True, timeout=3, check=False)
            if res.returncode == 0 and "ok" in res.stdout.lower():
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        res = subprocess.run(["pgrep", "-x", "quickshell"], capture_output=True, check=False)
        return res.returncode == 0
    except OSError:
        return False


def get_preferred_rollback_ref(repo: Path) -> str:
    """Return refs/heads/known-good if available, otherwise HEAD."""
    if git_run(repo, ["rev-parse", "--verify", KNOWN_GOOD_REF], check=False).returncode == 0:
        return KNOWN_GOOD_REF
    return "HEAD"


def update_known_good(repo: Path) -> None:
    """Advance known-good branch/tag to current HEAD."""
    head = git_run(repo, ["rev-parse", "--verify", "HEAD"], check=False)
    if head.returncode != 0:
        return
    sha = head.stdout.strip()
    git_run(repo, ["update-ref", KNOWN_GOOD_REF, sha], check=False)
    git_run(repo, ["tag", "-f", "known-good", sha], check=False)


def quarantine_file(live_path: Path, reason: str) -> Path | None:
    """Copy a broken live file into quarantine before rolling back."""
    if not live_path.exists() or live_path.is_symlink():
        return None
    try:
        QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
        ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_name = live_path.name.replace("/", "_")
        qpath = QUARANTINE_DIR / f"{ts}_{safe_name}"
        shutil.copy2(live_path, qpath)
        meta = qpath.with_suffix(qpath.suffix + ".reason.txt")
        meta.write_text(f"live_path: {live_path}\nreason: {reason}\n", encoding="utf-8")
        return qpath
    except OSError:
        return None


def rollback_tree_path(tree_rel: str, target_ref: str, *, reason: str = "rollback", quiet: bool = False) -> tuple[bool, str]:
    """Restore a single file (or quarantine+remove a newly created broken file) from target_ref."""
    live_dst = resolve_live_target(tree_rel)
    if live_dst is None:
        return False, f"Cannot map '{tree_rel}' to a live path"

    if not os.access(live_dst.parent, os.W_OK):
        return False, f"Destination '{live_dst.parent}' is not writable without sudo"

    blob = subprocess.run(
        ["git", "-C", str(REPO_DIR), "show", f"{target_ref}:{tree_rel}"],
        capture_output=True,
        check=False,
    )
    qpath = quarantine_file(live_dst, reason)
    if blob.returncode != 0:
        # File did not exist in known-good snapshot: quarantine and remove broken new file
        if live_dst.exists() and not live_dst.is_symlink():
            live_dst.unlink()
            msg = f"Quarantined new broken file {live_dst} -> {qpath} and removed it (absent in {target_ref})"
            log_guard(msg)
            if not quiet:
                print(msg)
            return True, msg
        return False, f"'{tree_rel}' not present in {target_ref}"

    live_dst.parent.mkdir(parents=True, exist_ok=True)
    live_dst.write_bytes(blob.stdout)
    # Also restore executable bit if tracked as 100755 in git tree
    ls_tree = git_run(REPO_DIR, ["ls-tree", target_ref, "--", tree_rel], check=False).stdout.strip()
    if ls_tree.startswith("100755"):
        os.chmod(live_dst, 0o755)

    rev_short = git_run(REPO_DIR, ["rev-parse", "--short", target_ref], check=False).stdout.strip()
    msg = f"Rolled back {live_dst} to {target_ref} [{rev_short}] (broken copy: {qpath})"
    log_guard(msg)
    if not quiet:
        print(msg)
    return True, msg


def maybe_reload_subsystem(live_paths: Iterable[Path]) -> None:
    """Reload Hyprland or restart Omarchy shell if relevant paths were rolled back."""
    paths = list(live_paths)
    if any(p.is_relative_to(HOME / ".config" / "hypr") for p in paths):
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") and shutil.which("hyprctl"):
            subprocess.run(["hyprctl", "reload"], capture_output=True, timeout=5, check=False)
    if any(
        p.is_relative_to(HOME / ".config" / "quickshell")
        or p.is_relative_to(HOME / ".config" / "omarchy" / "plugins")
        or p.is_relative_to(HOME / ".local" / "share" / "omarchy" / "shell")
        for p in paths
    ):
        if not is_quickshell_alive() and shutil.which("omarchy-restart-shell"):
            subprocess.Popen(["omarchy-restart-shell"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cmd_checkpoint(live_path_str: str | None, message: str | None) -> int:
    """Fast pre-edit checkpoint: ensure live_path's current state is committed in Git."""
    ensure_repo_initialized(REPO_DIR)
    if not live_path_str:
        return perform_sync(full=False, message=message or "checkpoint: pre-edit snapshot", quiet=True)

    live_path = Path(live_path_str).expanduser()
    tree_rel = resolve_tree_rel(live_path)
    if not tree_rel:
        return 0
    if not live_path.exists() and not live_path.is_symlink():
        return 0

    lock_fh = acquire_lock()
    try:
        stats = SyncStats()
        expected: set[Path] = set()
        dst = REPO_DIR / tree_rel
        sync_single_file(live_path, dst, expected, stats)
        git_run(REPO_DIR, ["add", "--", tree_rel], check=False)
        diff = git_run(REPO_DIR, ["diff", "--cached", "--quiet", "--", tree_rel], check=False)
        if diff.returncode == 0:
            return 0
        msg = message or f"checkpoint: pre-edit snapshot of {tree_rel}"
        git_run(REPO_DIR, ["commit", "-m", msg, "--", tree_rel], check=False)
        return 0
    finally:
        fcntl.flock(lock_fh, fcntl.LOCK_UN)
        lock_fh.close()


def cmd_validate(paths: list[str]) -> int:
    """Validate one or more live config files."""
    if not paths:
        err = check_hypr_errors()
        if err:
            print(f"Hyprland configerrors:\n{err}", file=sys.stderr)
            return 1
        print("Desktop config health OK")
        return 0

    failed = False
    for p in paths:
        ok, detail = validate_live_file(Path(p).expanduser())
        if not ok:
            print(f"FAIL {p}: {detail}", file=sys.stderr)
            failed = True
        else:
            print(f"OK   {p}: {detail}")
    return 1 if failed else 0


def cmd_guard(live_path_str: str, agent: str | None, quiet: bool) -> int:
    """Validate a newly modified config; auto-rollback on error or commit + advance known-good."""
    ensure_repo_initialized(REPO_DIR)
    live_path = Path(live_path_str).expanduser()
    tree_rel = resolve_tree_rel(live_path)
    if not tree_rel:
        return 0

    ok, detail = validate_live_file(live_path)
    if ok and live_path.is_relative_to(HOME / ".config" / "hypr"):
        time.sleep(0.35)
        hypr_err = check_hypr_errors()
        if hypr_err:
            ok = False
            detail = f"Hyprland configerrors: {hypr_err.splitlines()[0]}"

    if not ok:
        ref = get_preferred_rollback_ref(REPO_DIR)
        reason = f"{agent or 'guard'} detected invalid config ({detail})"
        rolled, rmsg = rollback_tree_path(tree_rel, ref, reason=reason, quiet=quiet)
        if rolled:
            maybe_reload_subsystem([live_path])
            notify_guard(
                "Auto-reverted broken config",
                f"{live_path.name}: {detail}\nRestored from {ref}.",
            )
            if not quiet:
                print(f"REVERTED {live_path}: {detail}", file=sys.stderr)
            return 2
        if not quiet:
            print(f"INVALID {live_path}: {detail} ({rmsg})", file=sys.stderr)
        return 1

    # Valid edit: sync that file into Git tree immediately and advance known-good
    lock_fh = acquire_lock()
    try:
        stats = SyncStats()
        expected: set[Path] = set()
        dst = REPO_DIR / tree_rel
        if live_path.exists() or live_path.is_symlink():
            sync_single_file(live_path, dst, expected, stats)
        elif dst.exists() or dst.is_symlink():
            dst.unlink()
        git_run(REPO_DIR, ["add", "-A", "--", tree_rel], check=False)
        diff = git_run(REPO_DIR, ["diff", "--cached", "--quiet", "--", tree_rel], check=False)
        if diff.returncode != 0:
            actor = f" ({agent})" if agent else ""
            git_run(
                REPO_DIR,
                ["commit", "-m", f"guard{actor}: verified {tree_rel}", "--", tree_rel],
                check=False,
            )
        if not check_hypr_errors():
            update_known_good(REPO_DIR)
    finally:
        fcntl.flock(lock_fh, fcntl.LOCK_UN)
        lock_fh.close()
    return 0


def cmd_rollback(target: str, ref: str, dry_run: bool) -> int:
    """Rollback a file or subtree prefix (e.g. config/hypr) to ref (default known-good)."""
    ensure_repo_initialized(REPO_DIR)
    resolved_ref = get_preferred_rollback_ref(REPO_DIR) if ref == "known-good" else ref
    # Allow passing either a live path (/home/user/.config/hypr/...) or a tree_rel (config/hypr)
    cand_path = Path(target).expanduser()
    if cand_path.is_absolute() or target.startswith("~"):
        mapped = resolve_tree_rel(cand_path)
        if mapped:
            target = mapped

    files = git_run(REPO_DIR, ["ls-tree", "-r", "--name-only", resolved_ref, "--", target], check=False).stdout.splitlines()
    if not files:
        print(f"No files matched '{target}' in {resolved_ref}.", file=sys.stderr)
        return 1

    if dry_run:
        for f in files:
            print(f"[dry-run] Would rollback {resolved_ref}:{f} -> {resolve_live_target(f)}")
        return 0

    reloaded: list[Path] = []
    for f in files:
        ok, _ = rollback_tree_path(f, resolved_ref, reason=f"manual rollback to {resolved_ref}")
        if ok:
            live = resolve_live_target(f)
            if live:
                reloaded.append(live)
    maybe_reload_subsystem(reloaded)
    perform_sync(full=False, message=f"rollback: restored {target} from {resolved_ref}")
    return 0


def watch_configs(debounce_secs: float = 8.0) -> int:
    """Watch user config directories via inotifywait and commit snapshots on change."""
    if shutil.which("inotifywait") is None:
        print("inotifywait (inotify-tools) is required for watch mode.", file=sys.stderr)
        return 1

    # Ensure initial baseline exists before watching
    perform_sync(full=True, quiet=False)

    watch_roots = [
        p
        for p in (
            HOME / ".config",
            HOME / ".local" / "bin",
            HOME / ".local" / "share" / "applications",
            HOME / ".local" / "share" / "easyeffects",
            HOME / ".local" / "share" / "folio" / "plugins",
            HOME / ".local" / "share" / "omarchy" / "shell",
            HOME / ".local" / "share" / "omarchy" / "config",
            HOME / ".local" / "share" / "omarchy" / "bin",
            HOME / ".local" / "share" / "caelestia",
            HOME / ".local" / "state" / "omarchy",
            HOME / ".local" / "state" / "wireplumber",
            HOME / ".agents",
            HOME / ".claude",
            HOME / ".codex",
            HOME / ".copilot",
            HOME / ".gemini" / "config",
            HOME / ".grok",
            HOME / ".hermes",
            HOME / ".zcode",
            HOME / ".herdr",
        )
        if p.is_dir() and not p.is_symlink()
    ]

    ignore_markers = (
        "/.git/",
        "/Cache/",
        "/Code Cache/",
        "/GPUCache/",
        "/GPUPersistentCache/",
        "/Dawn",
        "/Crashpad/",
        "/CachedData/",
        "/CachedProfilesData/",
        "/CachedExtensionVSIXs/",
        "/blob_storage/",
        "/Service Worker/",
        "/WebStorage/",
        "/Local Storage/",
        "/Session Storage/",
        "/IndexedDB/",
        "/workspaceStorage/",
        "/globalStorage/",
        "/node_modules/",
        "/__pycache__/",
        "/BraveSoftware/",
        "/google-chrome",
        "/chromium/",
        "/Codex/",
        "/discord/",
        "/Crunchyroll/",
        "/heroic/",
        "/1Password/",
        "/basic-memory/",
        "/obsidian/",
        "/Antigravity/",
        "/omarchy/extracted_wallpapers/",
        "/omarchy/backgrounds/",
        "/omarchy/ocr/",
        "/omarchy/theme-sync/backups/",
        "/omarchy-timemachine/",
        "/workstation-config-git/",
        "/cloud-sync-stream/",
        "/cloud-sync-snapshots/",
        "/LIFEOS/PULSE/state/",
        "/LIFEOS/PULSE/logs/",
        "/LIFEOS/RELAY/",
        "/sessions/",
        "/archived_sessions/",
        "/logs/",
        "/rclone/",
    )

    exclude_regex = (
        r"/(\.config/(BraveSoftware|google-chrome[^/]*|chromium|microsoft-edge[^/]*|opera|"
        r"vivaldi[^/]*|mozilla|discord|Codex|Antigravity|Crunchyroll|heroic|1Password|"
        r"basic-memory|obsidian|rclone|pulse|miopen|go)|"
        r"\.git|node_modules|__pycache__|Cache|Code Cache|GPUCache|GPUPersistentCache|"
        r"Dawn[^/]*|Crashpad|CachedData|CachedProfilesData|CachedExtensionVSIXs|"
        r"blob_storage|Service Worker|WebStorage|Local Storage|Session Storage|"
        r"IndexedDB|workspaceStorage|globalStorage|sessions|archived_sessions|logs|tmp|"
        r"omarchy-timemachine|workstation-config-git|cloud-sync-stream|cloud-sync-snapshots|"
        r"omarchy/(extracted_wallpapers|backgrounds|ocr|theme-sync/backups|plugins/radimsem\.omafind/helper)|"
        r"LIFEOS/(PULSE/state|PULSE/logs|RELAY))(/|$)"
    )

    def is_relevant(path_str: str) -> bool:
        for marker in ignore_markers:
            if marker in path_str:
                return False
        name = os.path.basename(path_str)
        if not name:
            return False
        if is_secret_name(name) or is_noise_file(name):
            return False
        return True

    dirty_event = threading.Event()
    last_change_lock = threading.Lock()
    last_change_ts = 0.0
    last_path = ""
    changed_paths: set[str] = set()
    stop_requested = threading.Event()
    procs: list[subprocess.Popen[str]] = []

    def reader_thread(proc: subprocess.Popen[str], home_only: bool) -> None:
        nonlocal last_change_ts, last_path
        assert proc.stdout is not None
        for raw in proc.stdout:
            if stop_requested.is_set():
                break
            path_str = raw.rstrip("\r\n")
            if not path_str:
                continue
            if ".pre-restore." in path_str:
                continue
            if home_only:
                base = os.path.basename(path_str)
                if not base.startswith(".") and base != "AGENTS.md":
                    continue
                if os.path.isdir(path_str):
                    continue
            if not is_relevant(path_str):
                continue
            with last_change_lock:
                last_change_ts = time.monotonic()
                last_path = path_str
                changed_paths.add(path_str)
            dirty_event.set()

    def handle_sig(_signum, _frame):
        stop_requested.set()
        dirty_event.set()

    signal.signal(signal.SIGTERM, handle_sig)
    signal.signal(signal.SIGINT, handle_sig)

    if watch_roots:
        p_rec = subprocess.Popen(
            [
                "inotifywait",
                "-m",
                "-r",
                "-q",
                "-e",
                "close_write,moved_to,create,delete",
                "--format",
                "%w%f",
                "--exclude",
                exclude_regex,
                *[str(p) for p in watch_roots],
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        procs.append(p_rec)
        threading.Thread(target=reader_thread, args=(p_rec, False), daemon=True).start()

    p_home = subprocess.Popen(
        [
            "inotifywait",
            "-m",
            "-q",
            "-e",
            "close_write,moved_to,create,delete",
            "--format",
            "%w%f",
            str(HOME),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )
    procs.append(p_home)
    threading.Thread(target=reader_thread, args=(p_home, True), daemon=True).start()

    print(
        f"Watching {len(watch_roots)} config trees + {HOME} dotfiles via inotifywait (debounce={debounce_secs}s, guard=on)...",
        flush=True,
    )
    if git_run(REPO_DIR, ["rev-parse", "--verify", KNOWN_GOOD_REF], check=False).returncode != 0:
        if not check_hypr_errors():
            update_known_good(REPO_DIR)

    try:
        while not stop_requested.is_set():
            triggered = dirty_event.wait(timeout=30.0)
            if stop_requested.is_set():
                break
            if not triggered:
                continue
            while not stop_requested.is_set():
                with last_change_lock:
                    since = time.monotonic() - last_change_ts
                    changed_sample = last_path
                if since >= debounce_secs:
                    break
                time.sleep(min(1.0, debounce_secs - since + 0.1))

            if stop_requested.is_set():
                break
            dirty_event.clear()
            with last_change_lock:
                batch_paths = sorted(changed_paths)
                changed_paths.clear()

            try:
                qs_was_alive = is_quickshell_alive()
                ref = get_preferred_rollback_ref(REPO_DIR)
                reverted: list[Path] = []
                valid_batch: list[Path] = []

                for p_str in batch_paths:
                    lp = Path(p_str)
                    tree_rel = resolve_tree_rel(lp)
                    if not tree_rel:
                        continue
                    ok, detail = validate_live_file(lp)
                    if not ok:
                        rolled, _ = rollback_tree_path(
                            tree_rel,
                            ref,
                            reason=f"watcher syntax guard: {detail}",
                        )
                        if rolled:
                            reverted.append(lp)
                            notify_guard(
                                "Auto-reverted broken config",
                                f"{lp.name}: {detail}\nRestored from {ref}.",
                            )
                            continue
                    valid_batch.append(lp)

                if reverted:
                    maybe_reload_subsystem(reverted)

                perform_sync(full=False, quiet=False)

                # Live desktop health verification after Hyprland / Quickshell edits
                hypr_touched = [p for p in valid_batch if p.is_relative_to(HOME / ".config" / "hypr")]
                shell_touched = [
                    p
                    for p in valid_batch
                    if p.is_relative_to(HOME / ".config" / "quickshell")
                    or p.is_relative_to(HOME / ".config" / "omarchy" / "plugins")
                    or p.is_relative_to(HOME / ".local" / "share" / "omarchy" / "shell")
                ]

                post_reverted: list[Path] = []
                if hypr_touched:
                    hypr_err = check_hypr_errors()
                    if hypr_err:
                        for hp in hypr_touched:
                            trel = resolve_tree_rel(hp)
                            if trel and rollback_tree_path(trel, ref, reason=f"Hyprland configerrors: {hypr_err}")[0]:
                                post_reverted.append(hp)
                        if post_reverted:
                            maybe_reload_subsystem(post_reverted)
                            notify_guard(
                                "Auto-reverted Hyprland config",
                                f"Hyprland reported errors ({hypr_err.splitlines()[0]}); reverted to {ref}.",
                            )

                if shell_touched and qs_was_alive:
                    time.sleep(2.5)
                    if not is_quickshell_alive():
                        for sp in shell_touched:
                            trel = resolve_tree_rel(sp)
                            if trel and rollback_tree_path(trel, ref, reason="Quickshell died after edit")[0]:
                                post_reverted.append(sp)
                        if post_reverted:
                            maybe_reload_subsystem(post_reverted)
                            notify_guard(
                                "Auto-reverted Omarchy Shell config",
                                f"Quickshell stopped responding after edit; reverted to {ref} and restarted shell.",
                            )

                if post_reverted:
                    perform_sync(full=False, message=f"guard: auto-reverted {len(post_reverted)} broken config(s)", quiet=False)
                    with last_change_lock:
                        changed_paths.clear()
                    dirty_event.clear()
                elif not reverted and not check_hypr_errors():
                    update_known_good(REPO_DIR)
            except Exception as exc:
                print(f"Sync error after change ({changed_sample}): {exc}", file=sys.stderr, flush=True)
    finally:
        stop_requested.set()
        for proc in procs:
            try:
                proc.terminate()
            except OSError:
                pass
        for proc in procs:
            try:
                proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()
    return 0


def resolve_live_target(tree_rel: str) -> Path | None:
    """Map a relative path inside the Git tree back to its live filesystem location."""
    norm = tree_rel.strip("/")
    parts = norm.split("/")
    if not parts:
        return None
    top, rest = parts[0], parts[1:]
    if not rest:
        return None
    sub = Path(*rest)
    mapping = {
        "home": HOME / sub,
        "config": HOME / ".config" / sub,
        "themes": HOME / ".config" / "omarchy" / "themes" / sub,
        "local-bin": HOME / ".local" / "bin" / sub,
        "local-share": HOME / ".local" / "share" / sub,
        "local-state": HOME / ".local" / "state" / sub,
        "etc": Path("/etc") / sub,
        "usr-local": Path("/usr/local") / sub,
        "usr-share": Path("/usr/share") / sub,
    }
    if top in mapping:
        return mapping[top]
    if top == "ai-agents" and len(rest) >= 2:
        agent, agent_rest = rest[0], Path(*rest[1:])
        agent_map = {
            "agents-global": HOME / ".agents",
            "claude": HOME / ".claude",
            "codex": HOME / ".codex",
            "copilot": HOME / ".copilot",
            "gemini": HOME / ".gemini",
            "grok": HOME / ".grok",
            "hermes": HOME / ".hermes",
            "kimi": HOME / ".kimi",
            "omp": HOME / ".omp" / "agent",
            "pi": HOME / ".pi" / "agent",
            "qwen": HOME / ".qwen",
            "zcode": HOME / ".zcode",
            "herdr": HOME / ".herdr",
            "magnitude": HOME / ".magnitude",
            "mastracode": HOME / ".mastracode",
        }
        if agent in agent_map:
            return agent_map[agent] / agent_rest
    return None


def restore_path(tree_rel: str, commit: str, dry_run: bool) -> int:
    """Safely restore a file from a given Git commit back to its live path."""
    live_dst = resolve_live_target(tree_rel)
    if live_dst is None:
        print(f"Cannot map '{tree_rel}' to a live filesystem path.", file=sys.stderr)
        return 1

    blob = subprocess.run(
        ["git", "-C", str(REPO_DIR), "show", f"{commit}:{tree_rel}"],
        capture_output=True,
        check=False,
    )
    if blob.returncode != 0:
        print(f"Path '{tree_rel}' not found in commit '{commit}'.", file=sys.stderr)
        return 1

    if dry_run:
        print(f"[dry-run] Would restore {commit}:{tree_rel} -> {live_dst} ({len(blob.stdout)} bytes)")
        return 0

    if not os.access(live_dst.parent, os.W_OK):
        print(
            f"Destination parent '{live_dst.parent}' is not writable by current user.\n"
            f"Inspect/apply manually with sudo:\n"
            f"  git -C {REPO_DIR} show {commit}:{tree_rel} | sudo tee {live_dst} > /dev/null",
            file=sys.stderr,
        )
        return 1

    if live_dst.exists() and not live_dst.is_symlink():
        backup = live_dst.with_name(f"{live_dst.name}.pre-restore.{int(time.time())}")
        shutil.copy2(live_dst, backup)
        print(f"Backed up existing live file to {backup}")

    live_dst.parent.mkdir(parents=True, exist_ok=True)
    live_dst.write_bytes(blob.stdout)
    print(f"Restored {commit}:{tree_rel} -> {live_dst}")
    return 0


def cmd_status() -> int:
    ensure_repo_initialized(REPO_DIR)
    print(f"Repository: {REPO_DIR}")
    count = git_run(REPO_DIR, ["rev-list", "--count", "HEAD"], check=False).stdout.strip() or "0"
    tracked = len(git_run(REPO_DIR, ["ls-files"], check=False).stdout.splitlines())
    last = git_run(REPO_DIR, ["log", "-1", "--format=%h %ci %s"], check=False).stdout.strip()
    kg = git_run(REPO_DIR, ["log", "-1", "--format=%h %ci", KNOWN_GOOD_REF], check=False).stdout.strip()
    q_count = len(list(QUARANTINE_DIR.glob("*"))) if QUARANTINE_DIR.is_dir() else 0
    print(f"Commits:    {count}")
    print(f"Tracked:    {tracked} config files")
    print(f"Latest:     {last or '(none)'}")
    print(f"Known-Good: {kg or '(not set yet)'}")
    print(f"Quarantine: {q_count} item(s) in {QUARANTINE_DIR}")
    for unit in ("workstation-config-git-watch.service", "workstation-config-git-sync.timer"):
        st = run_cmd(["systemctl", "--user", "is-active", unit]).strip() or "inactive"
        print(f"{unit}: {st}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="workstation-git",
        description="Manage and snapshot all workstation configurations in a Git tree.",
    )
    sub = parser.add_subparsers(dest="command")

    p_sync = sub.add_parser("sync", help="Sync workstation configs and commit if changed")
    p_sync.add_argument("-m", "--message", help="Custom commit message")
    p_sync.add_argument("--fast", action="store_true", help="Skip /etc, themes, and system-meta")
    p_sync.add_argument("-q", "--quiet", action="store_true")

    p_ckpt = sub.add_parser("checkpoint", help="Take fast pre-edit Git snapshot before modifying a config")
    p_ckpt.add_argument("--path", dest="path", help="Live config file path to snapshot before editing")
    p_ckpt.add_argument("-m", "--message", help="Custom checkpoint message")

    p_val = sub.add_parser("validate", help="Validate syntax and live health of config files")
    p_val.add_argument("paths", nargs="*", help="Live config file path(s) to validate")

    p_guard = sub.add_parser("guard", help="Validate a config edit and auto-rollback if broken")
    p_guard.add_argument("--path", required=True, help="Live config file path to verify")
    p_guard.add_argument("--agent", help="Agent harness name")
    p_guard.add_argument("-q", "--quiet", action="store_true")

    p_rb = sub.add_parser("rollback", help="Rollback a config file or subtree to known-good (or commit)")
    p_rb.add_argument("target", help="Live path or tree prefix (e.g. config/hypr)")
    p_rb.add_argument("--to", dest="ref", default="known-good", help="Git ref/commit (default: known-good)")
    p_rb.add_argument("--dry-run", action="store_true")

    p_watch = sub.add_parser("watch", help="Watch config directories and auto-commit on changes")
    p_watch.add_argument("--debounce", type=float, default=8.0, help="Debounce seconds (default: 8.0)")

    sub.add_parser("status", help="Show Git tree and watcher status")

    p_log = sub.add_parser("log", help="Show snapshot commit log")
    p_log.add_argument("count", nargs="?", type=int, default=20)
    p_log.add_argument("rest", nargs=argparse.REMAINDER)

    p_diff = sub.add_parser("diff", help="Show diffs between snapshots")
    p_diff.add_argument("args", nargs=argparse.REMAINDER)

    p_show = sub.add_parser("show", help="Show a snapshot commit or file")
    p_show.add_argument("args", nargs=argparse.REMAINDER)

    p_restore = sub.add_parser("restore", help="Safely restore a config file from a commit")
    p_restore.add_argument("tree_path", help="Path inside the Git tree (e.g. config/hypr/hyprland.conf)")
    p_restore.add_argument("commit", nargs="?", default="HEAD")
    p_restore.add_argument("--dry-run", action="store_true")

    sub.add_parser("path", help="Print path to the Git repository")

    p_git = sub.add_parser("git", help="Run any raw git command against the config tree")
    p_git.add_argument("args", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    if args.command is None or args.command == "status":
        return cmd_status()
    if args.command == "sync":
        return perform_sync(full=not args.fast, message=args.message, quiet=args.quiet)
    if args.command == "checkpoint":
        return cmd_checkpoint(args.path, args.message)
    if args.command == "validate":
        return cmd_validate(args.paths)
    if args.command == "guard":
        return cmd_guard(args.path, args.agent, args.quiet)
    if args.command == "rollback":
        return cmd_rollback(args.target, args.ref, args.dry_run)
    if args.command == "watch":
        return watch_configs(debounce_secs=args.debounce)
    if args.command == "path":
        print(REPO_DIR)
        return 0
    if args.command == "log":
        cmd = ["git", "-C", str(REPO_DIR), "log", f"-n{args.count}", "--oneline", *args.rest]
        return subprocess.run(cmd, check=False).returncode
    if args.command == "diff":
        cmd = ["git", "-C", str(REPO_DIR), "diff", *args.args]
        return subprocess.run(cmd, check=False).returncode
    if args.command == "show":
        cmd = ["git", "-C", str(REPO_DIR), "show", *args.args]
        return subprocess.run(cmd, check=False).returncode
    if args.command == "restore":
        return restore_path(args.tree_path, args.commit, args.dry_run)
    if args.command == "git":
        cmd = ["git", "-C", str(REPO_DIR), *args.args]
        return subprocess.run(cmd, check=False).returncode
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
