#!/usr/bin/env bash
# Buscador de atajos (Super+Alt+K): la lista completa, en el idioma puesto.
# Sale de UserScripts/Atajos.py, que le pregunta a Hyprland cuáles están activos.

rofi_theme="$HOME/.config/rofi/config-keybinds.rasi"
u="$HOME/.config/hypr/UserScripts"

# --lista: imprime los atajos sin abrir el menú
if [[ "$1" == "--lista" ]]; then exec "$u/Atajos.py" lista; fi

pkill -x rofi

atajos=$("$u/Atajos.py" lista)
if [[ -z "$atajos" ]]; then
  notify-send -i preferences-desktop-keyboard-shortcuts "$("$u/Traduccion.py" tr "Buscar atajos")" "$("$u/Traduccion.py" tr "No pude leer los atajos de Hyprland.")"
  exit 1
fi
rofi -dmenu -i -config "$rofi_theme" -mesg "$("$u/Traduccion.py" tr "Escribe para buscar; Enter o un clic solo cierra la lista.")" <<< "$atajos" > /dev/null
