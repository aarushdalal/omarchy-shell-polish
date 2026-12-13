-- Minimal Hyprland compositor config for SDDM Wayland HiDPI greeter.
hl.config({
  misc = {
    disable_hyprland_logo = true,
    disable_splash_rendering = true,
    background_color = "rgb(000000)",
    force_default_wallpaper = 0,
  },

  animations = {
    enabled = false,
  },

  ecosystem = {
    no_update_news = true,
    no_donation_nag = true,
  },
})
