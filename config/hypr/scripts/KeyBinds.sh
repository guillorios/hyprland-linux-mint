#!/usr/bin/env bash
# Buscador de atajos (Super+Alt+K). Pregunta a Hyprland qué atajos están activos,
# así que siempre coincide con hyprland.lua.

rofi_theme="$HOME/.config/rofi/config-keybinds.rasi"
msg='Currently active keybinds. Type to search; Enter or click only closes the list.'

lista() {
  hyprctl binds -j | jq -r '
    def mods: . as $m | [[64,"SUPER"],[4,"CTRL"],[8,"ALT"],[1,"SHIFT"]]
      | map(select((($m / .[0]) | floor) % 2 == 1) | .[1]);
    def tecla:
      if .key == "" then
        (if .keycode >= 10 and .keycode <= 19 then ((.keycode - 9) % 10 | tostring)
         else "code:\(.keycode)" end)
      else ({"mouse:272":"left click","mouse:273":"right click",
             "mouse_down":"wheel down","mouse_up":"wheel up",
             "bracketleft":"[","bracketright":"]","period":".","comma":","}[.key] // .key) end;
    .[]
    | (if .submap == "ventana" then "[Window mode] "
       elif .submap != "" then "[\(.submap)] " else "" end)
      + ((.modmask | mods) + [tecla] | join("+"))
      + "  —  " + (if .description != "" then (.description | sub("^window mode: "; "")) else .dispatcher end)'
}

# --lista: imprime los atajos sin abrir el menú
if [[ "$1" == "--lista" ]]; then lista; exit; fi

pkill -x yad
pkill -x rofi

atajos=$(lista)
if [[ -z "$atajos" ]]; then
  notify-send "Keybind search" "Could not read the keybinds from Hyprland."
  exit 1
fi
rofi -dmenu -i -config "$rofi_theme" -mesg "$msg" <<< "$atajos" > /dev/null
