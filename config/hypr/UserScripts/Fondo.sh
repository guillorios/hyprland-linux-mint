#!/usr/bin/env bash
# Recuerda el fondo de cada pantalla (esta version de swww no guarda cache).
#   Fondo.sh guardar     anota lo que se ve ahora
#   Fondo.sh restaurar   lo vuelve a poner (al iniciar sesion)
estado="$HOME/.config/hypr/wallpaper_effects/.fondos"   # pantalla<TAB>imagen

case "$1" in
guardar)
    touch "$estado"
    actual=$(swww query | sed -nE 's/^:? ?([^:]+): .*displaying: image: (.+)$/\1\t\2/p')
    [ -n "$actual" ] || exit 0
    # Lo actual manda; las pantallas desconectadas conservan su ultimo fondo
    { echo "$actual"; cat "$estado"; } | awk -F'\t' 'NF==2 && !v[$1]++' > "$estado.tmp" &&
        mv "$estado.tmp" "$estado"
    ;;
restaurar)
    for _ in {1..50}; do swww query >/dev/null 2>&1 && break; sleep 0.2; done
    if [ ! -s "$estado" ]; then      # primera vez: el fondo de Linux Mint
        for img in "$HOME"/Wallpapers/*.{jpg,png} /usr/share/backgrounds/linuxmint/*.{jpg,png}; do
            [ -f "$img" ] || continue
            swww img "$img" && "$HOME/.config/hypr/scripts/WallustSwww.sh" "$img"
            exit 0
        done
    fi
    while IFS=$'\t' read -r pantalla img; do
        [ -f "$img" ] && swww img -o "$pantalla" "$img" --transition-type fade --transition-duration 1
    done < "$estado"
    ;;
*) echo "uso: $0 guardar|restaurar" >&2; exit 2 ;;
esac
