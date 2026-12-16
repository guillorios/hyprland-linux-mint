#!/bin/bash
# Buscador de aplicaciones con categorías (Super+D).
# Sin argumentos abre el buscador; con «lista N» lo llama rofi para cada categoría.
dir=$(dirname "$(readlink -f "$0")")
cache="${XDG_CACHE_HOME:-$HOME/.cache}/rofi-categorias"

if [[ $1 == lista ]]; then
    if [[ -n $ROFI_INFO ]]; then
        "$dir/Aplicaciones.py" abrir "${ROFI_INFO%%$'\t'*}" "${ROFI_INFO#*$'\t'}" >/dev/null 2>&1
    elif [[ ${ROFI_RETV:-0} == 0 ]]; then
        cat "$cache/$2.lista"
    fi
    exit
fi

pkill -x rofi

# Las listas solo se rehacen si se ha instalado, quitado o cambiado alguna aplicación.
origenes=()
for o in /usr/share/applications /usr/local/share/applications ~/.local/share/applications \
    /var/lib/flatpak/exports/share/applications ~/.local/share/flatpak/exports/share/applications \
    /var/lib/snapd/desktop/applications ~/.config/menus /etc/xdg/menus "$dir/Aplicaciones.py"; do
    [[ -e $o ]] && origenes+=("$o")
done
if [[ ! -s $cache/modos || -n $(find -L "${origenes[@]}" -newer "$cache/modos" -print -quit 2>/dev/null) ]]; then
    "$dir/Aplicaciones.py" generar
fi

modos="drun"
n=0
while IFS= read -r nombre; do
    modos+=",$nombre:$dir/Aplicaciones.sh lista $n"
    n=$((n + 1))
done < <(cat "$cache/modos" 2>/dev/null)

aviso=$("$dir/Traduccion.py" tr "Buscar aplicaciones…   (Tab: cambiar de categoría)")
exec rofi -show drun -theme-str "entry { placeholder: \"$aviso\"; }" -modi "$modos,window,filebrowser,run" -config ~/.config/rofi/config-aplicaciones.rasi "$@"
