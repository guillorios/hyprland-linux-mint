#!/usr/bin/env bash
# Datos para los iconos de waybar:  BarraInfo.sh nvidia | impresoras
tr() { "$HOME/.config/hypr/UserScripts/Traduccion.py" tr "$1"; }
case "$1" in
nvidia)
    [ -e /proc/driver/nvidia/version ] || { echo '{"text":""}'; exit 0; }   # sin NVIDIA: no se muestra
    IFS=, read -r nombre temp uso mem total < <(nvidia-smi \
        --query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits)
    [ -n "$temp" ] || { jq -nc --arg i "NVIDIA: $(tr "sin respuesta")" '{text:"󰢮",tooltip:$i}'; exit 0; }
    jq -nc --arg t "${temp// /}°C <span size='11pt'>󰢮</span>" --arg i "$nombre
$(tr Uso:)${uso}%   $(tr Memoria:)${mem} /${total} MiB
$(tr "Clic: panel de NVIDIA   Clic derecho: nvtop")" '{text:$t,tooltip:$i}' ;;
impresoras)
    n=$(LC_ALL=C lpstat -o 2>/dev/null | wc -l)
    lista=$(LC_ALL=C lpstat -e 2>/dev/null | sed 's/^/• /')
    jq -nc --arg n "$n" --arg l "$lista" --arg a "$(tr Impresoras)" --arg b "$(tr "Trabajos en cola:")" '{text:(if $n=="0" then "󰐪" else "󰐪 "+$n end),
        tooltip:("󰐪  "+$a+"\n"+$l+"\n󰉹  "+$b+" "+$n), class:(if $n=="0" then "libre" else "ocupada" end)}' ;;
esac
