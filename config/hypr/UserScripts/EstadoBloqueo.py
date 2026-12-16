#!/usr/bin/python3
"""Linea de avisos para la pantalla de bloqueo: idioma del teclado, Mayusculas y Bloq Num.

Sirve para no fallar la clave por tener el teclado en ingles o las mayusculas puestas.
"""
import json, os, socket
from Traduccion import tr

SOCK = f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket.sock"
try:
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(1)
        s.connect(SOCK)
        s.sendall(b"j/devices")
        datos = b""
        while parte := s.recv(8192):
            datos += parte
    k = json.loads(datos)["keyboards"]
    k = next((x for x in k if x["main"]), k[0])
except (OSError, ValueError, IndexError, KeyError):
    print("")
    raise SystemExit

partes = []
if k["active_keymap"].startswith("English"):
    partes.append("<span foreground='#ffb86c'>󰌌  " + tr("Teclado en INGLÉS  (Alt+Shift para cambiar)") + "</span>")
else:
    partes.append("<span foreground='#bb9af7'>󰌌</span>  <span foreground='#c8d3f5'>" + tr("Teclado en español") + "</span>")
if k["capsLock"]:
    partes.append("<span foreground='#ff7a93'>󰪛  " + tr("MAYÚSCULAS ACTIVADAS") + "</span>")
if not k["numLock"]:
    partes.append("<span foreground='#ffb86c'>󰎦  " + tr("Bloq Num apagado") + "</span>")
print("     ".join(partes))
