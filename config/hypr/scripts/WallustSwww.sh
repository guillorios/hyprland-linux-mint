#!/usr/bin/env bash
# /* ---- 💫 https://github.com/JaKooLit 💫 ---- */  ##
# Wallust: derive colors from the current wallpaper and update templates
# Usage: WallustSwww.sh [absolute_path_to_wallpaper]

set -euo pipefail

# Inputs and paths
passed_path="${1:-}"
cache_dir="$HOME/.cache/swww/"
rofi_link="$HOME/.config/rofi/.current_wallpaper"
wallpaper_current="$HOME/.config/hypr/wallpaper_effects/.wallpaper_current"

# Helper: get focused monitor name (prefer JSON)
get_focused_monitor() {
  if command -v jq >/dev/null 2>&1; then
    hyprctl monitors -j | jq -r '.[] | select(.focused) | .name'
  else
    hyprctl monitors | awk '/^Monitor/{name=$2} /focused: yes/{print name}'
  fi
}

# Determine wallpaper_path
wallpaper_path=""
if [[ -n "$passed_path" && -f "$passed_path" ]]; then
  wallpaper_path="$passed_path"
else
  # Esta version de swww no guarda cache: se le pregunta directamente
  current_monitor="$(get_focused_monitor)"
  wallpaper_path=$(swww query | sed -nE "s/^:? ?${current_monitor}: .*displaying: image: (.+)\$/\1/p")
fi

if [[ -z "${wallpaper_path:-}" || ! -f "$wallpaper_path" ]]; then
  # Nothing to do; avoid failing loudly so callers can continue
  exit 0
fi

# Recordar el fondo de cada pantalla para el proximo inicio
"$HOME/.config/hypr/UserScripts/Fondo.sh" guardar || true

# Update helpers that depend on the path
ln -sf "$wallpaper_path" "$rofi_link" || true
mkdir -p "$(dirname "$wallpaper_current")"
cp -f "$wallpaper_path" "$wallpaper_current" || true

# Run wallust (silent) to regenerate templates defined in ~/.config/wallust/wallust.toml
# -s is used in this repo to keep things quiet and avoid extra prompts
# El panel de configuracion (Ajustes.py) puede dejar un tema fijo o colores mas vivos
tema=auto; saturacion=0
elegido="$HOME/.config/hypr/wallpaper_effects/.tema"
if [[ -f "$elegido" ]]; then { read -r tema; read -r saturacion; } < "$elegido" || true; fi
if [[ "${tema:-auto}" == auto ]]; then
  mas=(); [[ "${saturacion:-0}" =~ ^[1-9][0-9]?$ ]] && mas=(--saturation "$saturacion")
  wallust run -s "${mas[@]}" "$wallpaper_path" || true
else
  wallust theme -s "$tema" || true
fi

# La config Lua no vigila los .conf: recargar para aplicar los colores nuevos
hyprctl reload >/dev/null 2>&1 || true
