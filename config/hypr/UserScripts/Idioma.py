#!/usr/bin/python3
"""Idioma del teclado para waybar.  Idioma.py = mostrar | Idioma.py alternar = cambiar"""
import json, os, select, socket, subprocess, sys, time
import Barras
from Traduccion import con_iconos, tr
RUN = os.environ["XDG_RUNTIME_DIR"]
DIR = f"{RUN}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}"

def principal():
    k = json.loads(subprocess.check_output(["hyprctl", "devices", "-j"]))["keyboards"]
    return next((x for x in k if x["main"]), k[0])

def alternar():
    # Alt+Shift puede disparar dos atajos a la vez: solo cuenta el primero
    marca = f"{RUN}/idioma-teclado"
    import fcntl
    with open(marca, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        if time.time() - float(f.read() or 0) < 0.3:
            return
        k = principal()
        n = (k["active_layout_index"] + 1) % len(k["layout"].split(","))
        subprocess.run(["hyprctl", "switchxkblayout", "all", str(n)], stdout=subprocess.DEVNULL)
        f.truncate(0)
        f.write(str(time.time()))

def mostrar():
    k = principal()
    ingles = k["active_keymap"].startswith("English")
    print(json.dumps({
        "text": "󰌌" + ("\n" if Barras.de_pie(1) else " ") + ("EN" if ingles else "ES"),
        "class": "en" if ingles else "es",
        "tooltip": con_iconos(tr("Teclado: ") + (tr("inglés (internacional)") if ingles else tr("español (latinoamericano)"))
                   + tr("\nClic o Alt+Shift: cambiar idioma"), "󰌌", "󰗊")}), flush=True)

if sys.argv[1:] == ["alternar"]:
    alternar()
else:
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(f"{DIR}/.socket2.sock")
        mostrar()
        p = select.poll()
        p.register(s, select.POLLIN)
        p.register(sys.stdout, 0)           # avisa si waybar se cierra
        while True:
            listos = dict(p.poll())
            if sys.stdout.fileno() in listos:
                break
            datos = s.recv(8192)
            if not datos:
                break
            if b"activelayout>>" in datos or b"configreloaded>>" in datos:
                mostrar()
