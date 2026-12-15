#!/usr/bin/env bash
# Datos para los iconos de waybar:  BarraInfo.sh nvidia | impresoras
case "$1" in
nvidia)
    [ -e /proc/driver/nvidia/version ] || { echo '{"text":""}'; exit 0; }   # sin NVIDIA: no se muestra
    IFS=, read -r nombre temp uso mem total < <(nvidia-smi \
        --query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits)
    [ -n "$temp" ] || { echo '{"text":"󰢮","tooltip":"NVIDIA: sin respuesta"}'; exit 0; }
    jq -nc --arg t "${temp// /}°C <span size='11pt'>󰢮</span>" --arg i "$nombre
Uso:${uso}%   Memoria:${mem} /${total} MiB
Clic: panel de NVIDIA   Clic derecho: nvtop" '{text:$t,tooltip:$i}' ;;
impresoras)
    n=$(LC_ALL=C lpstat -o 2>/dev/null | wc -l)
    lista=$(LC_ALL=C lpstat -e 2>/dev/null | sed 's/^/• /')
    jq -nc --arg n "$n" --arg l "$lista" '{text:(if $n=="0" then "󰐪" else "󰐪 "+$n end),
        tooltip:("Impresoras\n"+$l+"\nTrabajos en cola: "+$n), class:(if $n=="0" then "libre" else "ocupada" end)}' ;;
esac
