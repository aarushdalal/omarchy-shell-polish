// Portable PreToolUse / PostToolUse hook helpers for AI agent harnesses
// (Claude Code, Codex CLI, GitHub Copilot CLI, Antigravity).
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { homedir } from "node:os";

const HOME_DIR = homedir();
const WORKSTATION_GIT_BIN = `${HOME_DIR}/.local/bin/workstation-git`;

export function isWorkstationConfigPath(filePath: string | undefined): boolean {
  if (!filePath) return false;
  const resolved = filePath.startsWith("~/") ? `${HOME_DIR}/${filePath.slice(2)}` : filePath;
  const prefixes = [
    `${HOME_DIR}/.config/`,
    `${HOME_DIR}/.local/bin/`,
    `${HOME_DIR}/.local/share/omarchy/`,
    `${HOME_DIR}/.local/share/caelestia/`,
    `${HOME_DIR}/.local/share/applications/`,
    `${HOME_DIR}/.local/share/easyeffects/`,
    `${HOME_DIR}/.local/share/folio/`,
    `${HOME_DIR}/.local/state/omarchy/`,
    `${HOME_DIR}/.local/state/wireplumber/`,
    `${HOME_DIR}/.agents/`,
    `${HOME_DIR}/.claude/`,
    `${HOME_DIR}/.codex/`,
    `${HOME_DIR}/.copilot/`,
    `${HOME_DIR}/.gemini/`,
    `${HOME_DIR}/.zcode/`,
    "/etc/",
    "/usr/local/",
    "/usr/share/wayland-sessions/",
    "/usr/share/sddm/",
  ];
  if (prefixes.some((p) => resolved.startsWith(p))) return true;
  if (resolved.startsWith(`${HOME_DIR}/.`)) {
    const rest = resolved.slice(HOME_DIR.length + 1);
    if (!rest.includes("/")) return true;
  }
  return false;
}

export function runPreEditCheckpoint(harness: string, filePath?: string): void {
  if (!existsSync(WORKSTATION_GIT_BIN)) return;
  try {
    const args = filePath
      ? ["checkpoint", "--path", filePath, "-m", `pre-agent(${harness}): before edit`]
      : ["checkpoint", "-m", `pre-agent(${harness}): before config command`];
    execFileSync(WORKSTATION_GIT_BIN, args, { timeout: 8000, stdio: "ignore" });
  } catch {
    // Non-fatal: background watcher still snapshots edits.
  }
}

export function runPostEditGuard(harness: string, filePath: string): string | null {
  if (!existsSync(WORKSTATION_GIT_BIN)) return null;
  try {
    const res = spawnSync(WORKSTATION_GIT_BIN, ["guard", "--path", filePath, "--agent", harness], {
      timeout: 10000,
      encoding: "utf8",
    });
    if (res.status === 2) {
      const detail = (res.stderr || res.stdout || "").trim();
      return `[workstation-git] Config validation failed for ${filePath}; automatically reverted to last known-good snapshot (broken draft quarantined). ${detail}`.trim();
    }
  } catch {
    // Non-fatal
  }
  return null;
}
