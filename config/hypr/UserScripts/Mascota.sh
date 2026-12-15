#!/usr/bin/env bash
# Oneko en la barra:  Mascota.sh iniciar | alternar | estado
gato="$HOME/.config/hypr/UserScripts/oneko.py"
activa="$HOME/.local/share/mascota/activa"     # si existe, arranca con la sesion
viva() { pgrep -f "^/usr/bin/python3 $gato" >/dev/null; }
abrir() { viva || setsid -f "$gato" >/dev/null 2>&1; }

case "$1" in
iniciar)  [ -e "$activa" ] && abrir ;;
alternar)
    if viva; then pkill -f "^/usr/bin/python3 $gato"; rm -f "$activa"
    else touch "$activa"; abrir; fi
    sleep 0.3; pkill -RTMIN+9 -x waybar ;;
estado)
    if viva; then echo '{"text":"󰄛","class":"activa","tooltip":"Oneko está despierto\nClic: guardarlo"}'
    else echo '{"text":"󰄛","class":"guardada","tooltip":"Oneko está guardado\nClic: sacarlo a pasear"}'; fi ;;
esac
exit 0
