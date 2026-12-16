#!/usr/bin/env bash
# Chuleta de atajos (Super+Alt+H y el bombillo de la barra). Si ya esta abierta, la cierra.
pkill -x rofi
exec "$HOME/.config/hypr/UserScripts/Atajos.py"
