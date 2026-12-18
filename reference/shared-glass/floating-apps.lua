-- Shared floating window rules for both Omarchy and DaemonOS profiles.
-- Copy to ~/.config/hypr/shared/floating-apps.lua and require("hypr.shared.floating-apps")
-- after default.hypr.omarchy / default.hypr.windows so updated upstream Omarchy rules
-- (Folio preview/chooser, Omaview, Papers, portals, calculators, auth/system dialogs,
-- and app-specific modals) apply uniformly in both sessions.

-- Ensure the floating-window tag always has float, center, and default modal size.
o.window({ tag = "floating-window" }, { float = true })
o.window({ tag = "floating-window" }, { center = true })
o.window({ tag = "floating-window" }, { size = { 875, 600 } })

-- Spacebar file previews & quick media/document viewers.
o.window("^(folio-preview)$", {
  float = true,
  center = true,
  tag = "-default-opacity",
  opacity = "1.0 override 1.0 override 1.0 override",
})
o.window("^(omaview)$", {
  float = true,
  center = true,
  no_anim = true,
  tag = "-default-opacity",
  opacity = "1.0 override 1.0 override 1.0 override",
})
o.window("^(org\\.gnome\\.Papers|org\\.gnome\\.Papers-previewer|org\\.gnome\\.NautilusPreviewer)$", {
  tag = "+floating-window",
})

-- XDG Desktop Portal file choosers (Save As / Open / Pick Location) & share pickers.
o.window("^(folio-chooser)$", {
  tag = "+floating-window",
  opacity = "0.80 override 0.70 override 0.80 override",
})
o.window("^(xdg-desktop-portal-gtk|xdg-desktop-portal-hyprland|xdg-desktop-portal.*)$", {
  tag = "+floating-window",
})
o.window("^(ch\\.wysbd\\.hyprland-preview-share-picker|hyprland-preview-share-picker)$", {
  float = true,
  center = true,
})

-- Native / in-app Open, Save, and Location Picker dialogs for apps that open
-- their own chooser instead of routing through xdg-desktop-portal.
o.window({
  class = "^org\\.inkscape\\.Inkscape$",
  title = "^Select file to (import|open|save to|save a copy to)$",
}, { tag = "+floating-window" })

o.window({
  class = "^(sublime_text|DesktopEditors|org\\.gnome\\.Nautilus|Thunar|thunar|folio|brave-browser|chromium|google-chrome|[fF]irefox|zen|Antigravity|antigravity|antigravity-ide|code|Code|com\\.microsoft\\.VSCode|obsidian|Obsidian|md\\.obsidian\\.Obsidian|omawrite|omacut|omasnap|omaview)$",
  title = "^(Open [Ff]iles?|Open [Ff]older.*|Save [Ff]iles?|Save [Aa]s|Save|All Files|.*wants to (open|save).*|[Cc]hoose [Ff]iles?|[Cc]hoose [Ff]older|[Cc]hoose a [Ff]older|Select [Ff]iles?|Select [Ff]older.*|Select [Dd]irectory.*|Select [Ll]ocation.*|Pick a [Ff]ile.*)$",
}, { tag = "+floating-window" })

-- Any window that explicitly declares itself as a modal dialog should float.
o.window({ modal = true }, { float = true, center = true })

-- Calculators (keep native compact dimensions rather than 875x600).
o.window("^(omacalc|org\\.gnome\\.Calculator|gnome-calculator|qalculate-gtk|io\\.github\\.Qalculate|org\\.kde\\.kcalc|kcalc|galculator)$", {
  float = true,
  center = true,
})

-- System dialogs, authentication prompts, and desktop utilities.
o.window("^(org\\.gnome\\.Zenity|zenity|gcr-prompter|org\\.gnome\\.gcr\\.Prompter|gcr-viewer|org\\.gnupg\\.pinentry-qt|pinentry.*|polkit-gnome-authentication-agent-1|org\\.kde\\.polkit-kde-authentication-agent-1|hyprpolkitagent|swappy)$", {
  float = true,
  center = true,
})
o.window("^(org\\.pulseaudio\\.pavucontrol|pavucontrol|\\.?blueman-manager(-wrapped)?|nm-connection-editor|system-config-printer)$", {
  tag = "+floating-window",
})

-- Omarchy tools & TUI floating helpers.
o.window("^(org\\.omarchy\\.btop|org\\.omarchy\\.terminal|org\\.omarchy\\.bash|Omarchy|About|TUI\\.float)$", {
  tag = "+floating-window",
})
o.window("^org\\.omarchy\\.about$", {
  float = true,
  center = true,
  size = { 920, 480 },
})
o.window("^dev\\.tensaku\\.Tensaku$", {
  float = true,
  center = true,
})

-- Password managers, LocalSend, captive portal, Steam dialogs/games, Hermes HUD, Magnitude.
o.window("^(1[pP]assword|com\\.onepassword\\.OnePassword)$", {
  no_screen_share = true,
  tag = "+floating-window",
})
o.window("^([bB]itwarden)$", {
  no_screen_share = true,
  tag = "+floating-window",
})
o.window(".*nngceckbapebfimnlniiiahkandclblb.*", {
  no_screen_share = true,
  float = true,
  center = true,
})
o.window("^Share$", { float = true, center = true })
o.window("^(org\\.localsend\\.)?localsend(_app)?$", {
  float = true,
  center = true,
  size = { 1100, 700 },
})
o.window("^chrome-ping\\.omacom\\.io__.*$", {
  tag = "-chromium-based-browser",
  float = true,
  center = true,
  size = { 900, 760 },
})
o.window("^steam$", { float = true, idle_inhibit = "fullscreen" })
o.window({ class = "^steam$", title = "^Steam$" }, { tile = true })
o.window({ class = "^steam$", title = "^Friends List$" }, { size = { 460, 800 } })
o.window("^steam_app_\\d+$", { float = true })
o.window({ class = "^Hermes$", title = "^Hermes HUD$" }, {
  float = true,
  border_size = 0,
})
o.window("^magnitude-desktop$", {
  float = true,
  center = true,
  size = { 1120, 800 },
  opacity = "0.80 override 0.70 override 0.80 override",
})
