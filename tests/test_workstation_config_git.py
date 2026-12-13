#!/usr/bin/env python3
"""Unit and integration tests for the Workstation Config Git Tree & Auto-Rollback module."""

import os
import py_compile
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_DIR = ROOT / "reference" / "workstation-config-git"


class TestWorkstationConfigGitModule(unittest.TestCase):
    def test_required_files_and_syntax(self):
        required = [
            "workstation_git.py",
            "workstation-git",
            "git-ignore",
            "install.sh",
            "README.md",
            "systemd/workstation-config-git-watch.service",
            "systemd/workstation-config-git-sync.service",
            "systemd/workstation-config-git-sync.timer",
            "agent-hooks/workstation-config-git-guard.md",
            "agent-hooks/hook-guard-snippet.ts",
        ]
        for rel in required:
            fpath = MODULE_DIR / rel
            self.assertTrue(fpath.is_file(), f"Missing required file: {rel}")
            self.assertGreater(fpath.stat().st_size, 0, f"Empty file: {rel}")

        py_compile.compile(str(MODULE_DIR / "workstation_git.py"), doraise=True)
        for sh_rel in ("install.sh", "workstation-git"):
            res = subprocess.run(["bash", "-n", str(MODULE_DIR / sh_rel)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"bash -n failed for {sh_rel}: {res.stderr}")

        watch_unit = (MODULE_DIR / "systemd/workstation-config-git-watch.service").read_text(encoding="utf-8")
        self.assertIn("%h/.local/bin/workstation-git", watch_unit)
        self.assertNotIn("home" + "/daemon", watch_unit)

    def test_snapshot_exclusions_checkpoint_and_auto_rollback(self):
        tmp = Path(tempfile.mkdtemp(prefix="wgit-mod-test-"))
        try:
            env = os.environ.copy()
            env["HOME"] = str(tmp)
            env["WORKSTATION_GIT_LIB"] = str(MODULE_DIR / "workstation_git.py")
            env["WORKSTATION_GIT_REPO"] = str(tmp / ".local/share/workstation-config-git")
            env["WORKSTATION_GIT_LOCK"] = str(tmp / ".local/state/wgit.lock")
            env.pop("HYPRLAND_INSTANCE_SIGNATURE", None)

            # Seed sample configs, nested plugin .git, secrets, caches, and ELF binary
            (tmp / ".bashrc").write_text("export EDITOR=nvim\n", encoding="utf-8")
            (tmp / ".env").write_text("API_KEY=secret123\n", encoding="utf-8")

            cfg_json = tmp / ".config" / "sample.json"
            cfg_json.parent.mkdir(parents=True, exist_ok=True)
            cfg_json.write_text('{"theme": "jade"}\n', encoding="utf-8")

            hypr_lua = tmp / ".config" / "hypr" / "bindings.lua"
            hypr_lua.parent.mkdir(parents=True, exist_ok=True)
            hypr_lua.write_text("return { bind = true }\n", encoding="utf-8")

            plugin_dir = tmp / ".config" / "omarchy" / "plugins" / "sample.plugin"
            (plugin_dir / ".git").mkdir(parents=True, exist_ok=True)
            (plugin_dir / ".git" / "HEAD").write_text("ref: refs/heads/master\n", encoding="utf-8")
            (plugin_dir / "manifest.json").write_text('{"id": "sample.plugin"}\n', encoding="utf-8")

            (tmp / ".config" / "rclone").mkdir(parents=True, exist_ok=True)
            (tmp / ".config" / "rclone" / "rclone.conf").write_text("token = secret\n", encoding="utf-8")
            (tmp / ".config" / "gh").mkdir(parents=True, exist_ok=True)
            (tmp / ".config" / "gh" / "hosts.yml").write_text("oauth_token: secret\n", encoding="utf-8")
            (tmp / ".config" / "Cache").mkdir(parents=True, exist_ok=True)
            (tmp / ".config" / "Cache" / "blob.json").write_text('{"cached": true}\n', encoding="utf-8")

            local_bin = tmp / ".local" / "bin"
            local_bin.mkdir(parents=True, exist_ok=True)
            (local_bin / "helper.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            (local_bin / "compiled_bin").write_bytes(b"\x7fELF\x02\x01\x01\x00")

            launcher = str(MODULE_DIR / "workstation-git")
            sync_res = subprocess.run([launcher, "sync", "--fast"], env=env, capture_output=True, text=True)
            self.assertEqual(sync_res.returncode, 0, sync_res.stderr)

            repo = Path(env["WORKSTATION_GIT_REPO"])
            tracked = set(
                subprocess.run(
                    ["git", "-C", str(repo), "ls-files"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.splitlines()
            )

            # Tracked configs (including nested plugin contents without .git)
            self.assertIn("home/.bashrc", tracked)
            self.assertIn("config/sample.json", tracked)
            self.assertIn("config/hypr/bindings.lua", tracked)
            self.assertIn("config/omarchy/plugins/sample.plugin/manifest.json", tracked)
            self.assertIn("local-bin/helper.sh", tracked)

            # Excluded secrets, caches, nested .git, and ELF binaries
            self.assertNotIn("home/.env", tracked)
            self.assertNotIn("config/rclone/rclone.conf", tracked)
            self.assertNotIn("config/gh/hosts.yml", tracked)
            self.assertNotIn("config/Cache/blob.json", tracked)
            self.assertNotIn("local-bin/compiled_bin", tracked)
            self.assertFalse(any("/.git/" in p or p.endswith("/.git") for p in tracked))

            # Advance known-good on valid state
            g_ok = subprocess.run([launcher, "guard", "--path", str(cfg_json)], env=env, capture_output=True, text=True)
            self.assertEqual(g_ok.returncode, 0, g_ok.stderr)

            # Checkpoint valid edit -> corrupt JSON -> guard auto-rolls back & quarantines
            cfg_json.write_text('{"theme": "nord"}\n', encoding="utf-8")
            ckpt = subprocess.run([launcher, "checkpoint", "--path", str(cfg_json)], env=env, capture_output=True, text=True)
            self.assertEqual(ckpt.returncode, 0, ckpt.stderr)
            subprocess.run([launcher, "guard", "--path", str(cfg_json)], env=env, check=True)

            cfg_json.write_text('{"theme": BROKEN', encoding="utf-8")
            g_bad = subprocess.run([launcher, "guard", "--path", str(cfg_json), "--agent", "pytest"], env=env, capture_output=True, text=True)
            self.assertEqual(g_bad.returncode, 2, g_bad.stderr)
            self.assertEqual(cfg_json.read_text(encoding="utf-8"), '{"theme": "nord"}\n')

            # Corrupt Lua & Bash -> guard auto-rolls back both
            hypr_lua.write_text("return { bind = ", encoding="utf-8")
            g_lua = subprocess.run([launcher, "guard", "--path", str(hypr_lua)], env=env, capture_output=True, text=True)
            self.assertEqual(g_lua.returncode, 2, g_lua.stderr)
            self.assertEqual(hypr_lua.read_text(encoding="utf-8"), "return { bind = true }\n")

            (tmp / ".bashrc").write_text('if [ -z "$FOO" ; then\n', encoding="utf-8")
            g_sh = subprocess.run([launcher, "guard", "--path", str(tmp / ".bashrc")], env=env, capture_output=True, text=True)
            self.assertEqual(g_sh.returncode, 2, g_sh.stderr)
            self.assertEqual((tmp / ".bashrc").read_text(encoding="utf-8"), "export EDITOR=nvim\n")

            qfiles = list((tmp / ".local/state/workstation-config-git/quarantine").glob("*"))
            self.assertGreaterEqual(len(qfiles), 6)

            # Dry-run restore succeeds
            rest = subprocess.run([launcher, "restore", "config/sample.json", "HEAD", "--dry-run"], env=env, capture_output=True, text=True)
            self.assertEqual(rest.returncode, 0, rest.stderr)
            self.assertIn("[dry-run] Would restore", rest.stdout)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
