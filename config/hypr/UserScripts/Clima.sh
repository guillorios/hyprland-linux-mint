#!/usr/bin/env bash
# Abre el panel del clima; si ya esta abierto, lo cierra
panel="$HOME/.config/hypr/UserScripts/Clima.py"
pkill -f "^/usr/bin/python3 $panel panel" || setsid -f "$panel" panel >/dev/null 2>&1
