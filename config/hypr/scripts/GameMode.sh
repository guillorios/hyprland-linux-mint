#!/usr/bin/env bash
# Basado en el GameMode.sh de JaKooLit (https://github.com/JaKooLit)
# Modo juego: quita animaciones, desenfoque, espacios y fondo. Otra vez lo devuelve todo.
# GameMode.sh [estado]    (estado: dice si o no)
notif="$HOME/.config/swaync/images/ja.png"
marca="${XDG_RUNTIME_DIR:-/tmp}/modo-juego"
if [ "$1" = estado ]; then [ -e "$marca" ] && echo si || echo no; exit; fi

if [ ! -e "$marca" ]; then
    touch "$marca"
    setsid -f "$HOME/.config/hypr/UserScripts/LucesJuego.py" juego >/dev/null 2>&1
    hyprctl eval 'hl.config({
        animations = { enabled = false },
        decoration = { shadow = { enabled = false }, blur = { enabled = false }, rounding = 0 },
        general = { gaps_in = 0, gaps_out = 0, border_size = 1 },
    })'
    hyprctl eval 'hl.window_rule({ match = { class = ".*" }, opacity = "1 override 1 override 1 override" })'
    swww kill
    notify-send -e -u low -i "$notif" " Gamemode:" " enabled"
else
    rm -f "$marca"
    setsid -f "$HOME/.config/hypr/UserScripts/LucesJuego.py" normal >/dev/null 2>&1
    hyprctl reload
    setsid -f swww-daemon --format xrgb >/dev/null 2>&1
    "$HOME/.config/hypr/UserScripts/Fondo.sh" restaurar      # cada pantalla con el suyo
    notify-send -e -u low -i "$notif" " Gamemode:" " disabled"
fi
