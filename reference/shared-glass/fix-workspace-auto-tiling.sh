#!/usr/bin/env bash
set -euo pipefail

# Fix the Omarchy workspace-modes.lua auto-tiling bug when a user-local
# ~/.local/share/omarchy/default/hypr tree mixes an older helpers.lua (lacking
# o.floating_apps / o.has_tag) with a workspace-modes.lua whose tile_for_mode()
# calls floating_on_its_own() and forces every non-modal floating window back to
# tiled on window.open.

MODE="check"
OMARCHY_DIR="${OMARCHY_PATH:-$HOME/.local/share/omarchy}"

usage() {
  cat <<'EOF'
Usage: fix-workspace-auto-tiling.sh [--check | --apply] [--omarchy-dir DIR]

Checks or patches default/hypr/workspace-modes.lua and default/hypr/helpers.lua
so tile_for_mode() only re-tiles windows claimed with omarchy-mode-floated and
o.window() tracks o.floating_apps + o.has_tag().
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) MODE="check"; shift ;;
    --apply) MODE="apply"; shift ;;
    --omarchy-dir)
      [[ $# -ge 2 ]] || { echo "Missing argument for --omarchy-dir" >&2; exit 2; }
      OMARCHY_DIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

python3 - "$MODE" "$OMARCHY_DIR" <<'PY'
import re
import shutil
import subprocess
import sys
from pathlib import Path

mode = sys.argv[1]
omarchy_dir = Path(sys.argv[2]).expanduser()
ws_file = omarchy_dir / "default/hypr/workspace-modes.lua"
helpers_file = omarchy_dir / "default/hypr/helpers.lua"

BUGGY_TILE_RE = re.compile(
    r"(?:--[^\n]*\n)*local function floating_on_its_own\(window\).*?"
    r"local function tile_for_mode\(window, mine\)\n"
    r"  set_on_floating_workspace\(window, false\)\n\n"
    r"  if floating_on_its_own\(window\) then\n"
    r"    return\n"
    r"  end\n\n"
    r"  set_claimed\(window, false\)\n"
    r"  set_floating\(window, false\)\n"
    r"end",
    re.S,
)

FIXED_TILE_BLOCK = """-- A pinned window is one the user asked to keep above everything, and tiling it
-- would unpin it as well, so the mode leaves it be.
local function tile_for_mode(window, mine)
  set_on_floating_workspace(window, false)

  if not mine[window.address] or window.pinned then
    return
  end

  set_claimed(window, false)
  set_floating(window, false)
end"""

OLD_O_WINDOW_RE = re.compile(
    r"function o\.window\(match, rules\)\n"
    r"  rules\.match = rules\.match or \{\}\n\n"
    r"  if type\(match\) == \"string\" then\n"
    r"    rules\.match\.class = match\n"
    r"  else\n"
    r"    for key, value in pairs\(match\) do\n"
    r"      rules\.match\[key\] = value\n"
    r"    end\n"
    r"  end\n\n"
    r"  hl\.window_rule\(rules\)\n"
    r"end"
)

NEW_O_WINDOW_BLOCK = """-- What makes apps float on their own account, so a floating workspace can
-- leave their floating to them: the class and title patterns of rules that
-- float them, the tags rules float, and the patterns of rules that tag them.
o.floating_apps = { class = {}, title = {}, tags = {}, tagged = {} }
-- Helpers reload before workspace modes, so discard the previous config's hook.
o.floating_apps_changed = nil

function o.window(match, rules)
  local floating_changed = false
  rules.match = rules.match or {}

  if type(match) == "string" then
    rules.match.class = match
  else
    for key, value in pairs(match) do
      rules.match[key] = value
    end
  end

  if rules.float == true then
    if type(rules.match.tag) == "string" and rules.match.class == nil and rules.match.title == nil then
      o.floating_apps.tags[rules.match.tag] = true
      floating_changed = true
    end
    for _, key in ipairs({ "class", "title" }) do
      if type(rules.match[key]) == "string" then
        table.insert(o.floating_apps[key], rules.match[key])
        floating_changed = true
      end
    end
  end

  if type(rules.tag) == "string" and rules.tag:sub(1, 1) == "+" then
    local tag = rules.tag:sub(2)
    o.floating_apps.tagged[tag] = o.floating_apps.tagged[tag] or {}
    for _, key in ipairs({ "class", "title" }) do
      if type(rules.match[key]) == "string" then
        table.insert(o.floating_apps.tagged[tag], { key = key, pattern = rules.match[key] })
        floating_changed = true
      end
    end
  end

  hl.window_rule(rules)
  if floating_changed and o.floating_apps_changed then
    o.floating_apps_changed()
  end
end

-- Dynamic tags carry their name; rule-applied tags carry a trailing "*".
function o.has_tag(window, name)
  for _, tag in ipairs(window.tags or {}) do
    if tag == name or tag == name .. "*" then
      return true
    end
  end
  return false
end"""

needs_fix = []

if ws_file.is_file():
    ws_text = ws_file.read_text()
    if BUGGY_TILE_RE.search(ws_text):
        needs_fix.append("workspace-modes.lua")
        if mode == "apply":
            backup = ws_file.with_suffix(".lua.bak")
            if not backup.exists():
                shutil.copy2(ws_file, backup)
            ws_file.write_text(BUGGY_TILE_RE.sub(FIXED_TILE_BLOCK, ws_text, count=1))
else:
    print(f"Skipping missing {ws_file}")

if helpers_file.is_file():
    helpers_text = helpers_file.read_text()
    if "o.floating_apps" not in helpers_text and OLD_O_WINDOW_RE.search(helpers_text):
        needs_fix.append("helpers.lua")
        if mode == "apply":
            backup = helpers_file.with_suffix(".lua.bak")
            if not backup.exists():
                shutil.copy2(helpers_file, backup)
            helpers_file.write_text(OLD_O_WINDOW_RE.sub(NEW_O_WINDOW_BLOCK, helpers_text, count=1))
else:
    print(f"Skipping missing {helpers_file}")

if mode == "apply" and shutil.which("lua"):
    for target in (ws_file, helpers_file):
        if target.is_file():
            subprocess.run(["lua", "-e", f"assert(loadfile({str(target)!r}))"], check=True)

if mode == "check":
    if needs_fix:
        print("Needs auto-tiling fix:", ", ".join(needs_fix))
        sys.exit(1)
    print("OK: workspace-modes.lua and helpers.lua do not have the auto-tiling bug.")
else:
    if needs_fix:
        print("Applied auto-tiling fix to:", ", ".join(needs_fix))
    else:
        print("Already clean; no changes needed.")
PY
