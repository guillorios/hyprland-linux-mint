#!/usr/bin/python3
"""Mayusculas y Bloq Num para waybar, segun el teclado principal de Hyprland."""
import json, os, select, socket, sys
import Barras
from Traduccion import con_iconos, tr
SOCK = f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket.sock"

def leer():
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(1)
        s.connect(SOCK)
        s.sendall(b"j/devices")
        datos = b""
        while parte := s.recv(8192):
            datos += parte
    k = json.loads(datos)["keyboards"]
    k = next((x for x in k if x["main"]), k[0])
    return k["capsLock"], k["numLock"]

espera = select.poll()
espera.register(sys.stdout, 0)      # avisa si waybar se cierra
antes = None
while not espera.poll(300):
    try:
        ahora = leer()
    except (OSError, ValueError, IndexError):
        continue
    if ahora != antes:
        antes = ahora
        pinta = lambda t, on: f"<span color='#b9f27c'>{t}</span>" if on else f"<span alpha='35%'>{t}</span>"
        si = lambda on: tr("activado") if on else tr("desactivado")
        print(json.dumps({"text": "<span size='112%'>" + pinta("󰯫", ahora[0]) + ("\n" if Barras.de_pie(1) else " ") + pinta("󰎦", ahora[1]) + "</span>",
                          "tooltip": con_iconos(tr("Mayúsculas: {}\nBloq Num: {}").format(si(ahora[0]), si(ahora[1])), "󰪛", "󰎠")}), flush=True)
