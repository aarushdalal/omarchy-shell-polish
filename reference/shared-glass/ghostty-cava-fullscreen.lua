-- Drop Ghostty background opacity to 0 and hide the cursor while a Ghostty
-- window running cava is active and fullscreen (Super+F), so cava bars render
-- cleanly over the unblurred wallpaper with no background tint or cursor.
-- Restores Ghostty's normal opacity and cursor visibility otherwise.

local home = os.getenv("HOME") or "/home/user"
local override_path = home .. "/.local/state/omarchy/current/ghostty-fullscreen-opacity.conf"

local ZERO_BG_CONFIG = "background-opacity = 0\nbackground-blur = false\ncursor-opacity = 0\n"
local NORMAL_BG_CONFIG = ""

local INTERACTIVE_OVERLAY_NAMESPACES = {
  ["omarchy-menu"] = true,
  ["omarchy-image-selector"] = true,
  ["fuzzel"] = true,
  ["rofi"] = true,
  ["selection"] = true,
  ["caelestia-drawers"] = true,
}

local function is_ghostty_window(win)
  if not win then
    return false
  end
  local class = (win.class or ""):lower()
  return class:find("ghostty", 1, true) ~= nil
    or class == "org.omarchy.agent"
    or class == "org.omarchy.terminal"
end

local function is_cava_title(title)
  local padded = " " .. (title or ""):lower() .. " "
  return padded:match("[^%w]cava[^%w]") ~= nil
end

local function is_cava_fullscreen_window(win)
  return win ~= nil
    and (win.fullscreen or 0) == 2
    and not win.hidden
    and is_ghostty_window(win)
    and is_cava_title(win.title)
end

local function has_interactive_overlay()
  if not hl.get_layers then
    return false
  end
  local ok, layers = pcall(hl.get_layers)
  if not ok or type(layers) ~= "table" then
    return false
  end
  for _, layer in ipairs(layers) do
    local ns = (layer and layer.namespace or ""):lower()
    if INTERACTIVE_OVERLAY_NAMESPACES[ns]
      or ns:find("polkit", 1, true) ~= nil
      or ns:find("logout", 1, true) ~= nil
    then
      return true
    end
  end
  return false
end

local function should_drop_opacity()
  local active = hl.get_active_window()
  if active then
    if is_cava_fullscreen_window(active) then
      return true
    end

    -- Keep normal opacity if another non-fullscreen Ghostty window is focused
    -- on top (e.g. a floating terminal or scratchpad over fullscreen cava).
    if is_ghostty_window(active) and (active.fullscreen or 0) ~= 2 then
      return false
    end
  end

  local ws = hl.get_active_workspace()
  if not ws or not ws.id then
    return false
  end

  for _, win in ipairs(hl.get_workspace_windows(tostring(ws.id)) or {}) do
    if is_cava_fullscreen_window(win) then
      return true
    end
  end

  return false
end

local function should_hide_cursor()
  local active = hl.get_active_window()
  if not is_cava_fullscreen_window(active) then
    return false
  end
  return not has_interactive_overlay()
end

local function read_file(path)
  local f = io.open(path, "r")
  if not f then
    return nil
  end
  local content = f:read("*a")
  f:close()
  return content
end

local function write_file(path, content)
  local f = io.open(path, "w")
  if not f then
    return false
  end
  f:write(content)
  f:close()
  return true
end

local last_cursor_hidden = nil

local function apply_cursor(want_hidden)
  if last_cursor_hidden == want_hidden then
    return
  end
  last_cursor_hidden = want_hidden
  hl.config({ cursor = { invisible = want_hidden } })
end

local function apply_opacity(want_zero)
  local desired = want_zero and ZERO_BG_CONFIG or NORMAL_BG_CONFIG
  if read_file(override_path) == desired then
    return
  end
  if write_file(override_path, desired) then
    hl.exec_cmd("pkill -SIGUSR2 -x ghostty")
  end
end

local function apply_state(want_zero, want_hidden_cursor)
  apply_opacity(want_zero)
  apply_cursor(want_hidden_cursor)
end

local pending = false
local function schedule_sync()
  if pending then
    return
  end
  pending = true
  hl.timer(function()
    pending = false
    apply_state(should_drop_opacity(), should_hide_cursor())
  end, { type = "oneshot", timeout = 15 })
end

local events = {
  "hyprland.start",
  "window.fullscreen",
  "window.title",
  "window.active",
  "window.close",
  "window.destroy",
  "workspace.active",
  "workspace.special_active",
  "monitor.focused",
  "layer.opened",
  "layer.closed",
}

_G._ghostty_cava_subs = _G._ghostty_cava_subs or {}
for _, sub in ipairs(_G._ghostty_cava_subs) do
  pcall(function() sub:unsubscribe() end)
end
_G._ghostty_cava_subs = {}

for _, event in ipairs(events) do
  local ok, sub = pcall(hl.on, event, schedule_sync)
  if ok and sub then
    table.insert(_G._ghostty_cava_subs, sub)
  end
end

hl.on("hyprland.shutdown", function()
  apply_state(false, false)
end)

-- Reconcile immediately on config load/reload.
schedule_sync()
