#!/usr/bin/env bash
# Brillo del portatil desde la barra:  Brillo.sh [ciclo|mas|menos]
# ciclo (clic): 30 -> 60 -> 100 -> 30.   mas/menos (rueda): de 10 en 10, minimo 5
# Pantalla integrada: Intel o AMD antes que NVIDIA, que a veces cambia el número pero no la luz
disp=$(basename -a /sys/class/backlight/* 2>/dev/null | grep -m1 -E '^(intel_backlight|amdgpu_bl)' ||
    basename -a /sys/class/backlight/* 2>/dev/null | grep -v '[*]' | head -1)
b=$(brightnessctl -m -d "$disp" 2>/dev/null | head -1 | cut -d, -f4 | tr -d '%')
if [ -z "$b" ]; then
    notify-send -u low -i display-brightness -h string:x-canonical-private-synchronous:brillo \
        "$("$HOME/.config/hypr/UserScripts/Traduccion.py" tr "Brillo no disponible")" \
        "$("$HOME/.config/hypr/UserScripts/Traduccion.py" tr "Linux no encuentra el control de brillo del portátil.")"
    exit 1
fi
case "${1:-ciclo}" in
mas)   n=$((b + 10)) ;;
menos) n=$((b - 10)) ;;
*)  if   (( b < 29 )); then n=30
    elif (( b < 59 )); then n=60
    elif (( b < 99 )); then n=100
    else n=30; fi ;;
esac
(( n > 100 )) && n=100
(( n < 5 )) && n=5
brightnessctl -q -d "$disp" set "$n%"
