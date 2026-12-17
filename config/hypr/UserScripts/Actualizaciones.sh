#!/usr/bin/env bash
# Actualizaciones pendientes de Linux Mint para waybar (solo consulta, no instala nada)
tr() { "$HOME/.config/hypr/UserScripts/Traduccion.py" tr "$1"; }
gestor="󰚰  "$(tr "Clic: abrir el gestor de actualizaciones")
icono="<span size='14pt'>󰚰</span>"
if ! lista=$(timeout 60 mintupdate-cli list 2>/dev/null); then
    jq -nc --arg t "$icono ?" --arg a "󰀦  $(tr "No se pudo consultar las actualizaciones")"$'\n'"$gestor" '{text:$t, class:"error", tooltip:$a}'
    exit 0
fi
lista=$(grep . <<<"$lista")
n=$(grep -c . <<<"$lista")
if [ "$n" -eq 0 ]; then
    jq -nc --arg t "$icono" --arg a "󰗠  $(tr "El sistema está al día")"$'\n'"$gestor" '{text:$t, class:"al-dia", tooltip:$a}'
    exit 0
fi
nombres=$(awk '{print "• " $2}' <<<"$lista" | head -15)
[ "$n" -gt 15 ] && nombres+=$'\n'"$(tr "… y {} más" | sed "s/{}/$((n - 15))/")"
jq -nc --arg t "$icono <span rise='2pt'>$n</span>" --arg n "$n" --arg l "$nombres" \
    --arg a "󰏗  $(tr "Actualizaciones pendientes:")" --arg b "$gestor"$'\n'"󰑐  $(tr "Clic derecho: volver a comprobar")" \
    '{text:$t, class:"pendiente", tooltip:($a+" "+$n+"\n"+$l+"\n\n"+$b)}'
