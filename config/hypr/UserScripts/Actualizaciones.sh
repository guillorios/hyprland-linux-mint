#!/usr/bin/env bash
# Actualizaciones pendientes de Linux Mint para waybar (solo consulta, no instala nada)
icono="<span size='14pt'>󰚰</span>"
if ! lista=$(timeout 60 mintupdate-cli list 2>/dev/null); then
    jq -nc --arg t "$icono ?" '{text:$t, class:"error", tooltip:"No se pudo consultar las actualizaciones\nClic: abrir el gestor de actualizaciones"}'
    exit 0
fi
lista=$(grep . <<<"$lista")
n=$(grep -c . <<<"$lista")
if [ "$n" -eq 0 ]; then
    jq -nc --arg t "$icono" '{text:$t, class:"al-dia", tooltip:"El sistema está al día\nClic: abrir el gestor de actualizaciones"}'
    exit 0
fi
nombres=$(awk '{print "• " $2}' <<<"$lista" | head -15)
[ "$n" -gt 15 ] && nombres+=$'\n'"… y $((n - 15)) más"
jq -nc --arg t "$icono <span rise='2pt'>$n</span>" --arg n "$n" --arg l "$nombres" \
    '{text:$t, class:"pendiente", tooltip:("Actualizaciones pendientes: "+$n+"\n"+$l+"\n\nClic: abrir el gestor de actualizaciones\nClic derecho: volver a comprobar")}'
