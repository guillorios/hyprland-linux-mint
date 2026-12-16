#!/usr/bin/python3
"""Donde va cada barra de waybar: arriba, abajo, a la izquierda o a la derecha.

Barras.py                 dice donde estan
Barras.py 0 left          mueve la barra 0 (hora y musica) o la 1 (ventanas y gatico); si el sitio esta ocupado, se cambian
Las paradas leen ademas waybar/Vertical (formatos cortos, de primero en los include, y por eso gana).
Los paneles que salen de la barra llaman a colocar() o anclar() para salir del lado donde este la suya.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

CONFIG = Path.home() / ".config/waybar/config"
VERTICAL = '"$HOME/.config/waybar/Vertical",'
LADOS = ("top", "bottom", "left", "right")
DE_FABRICA = ["top", "bottom"]
SITIO = re.compile(r'^([ \t]*"position"[ \t]*:[ \t]*")(\w+)(")', re.M)
INCLUIR = re.compile(r'^[ \t]*"include"[ \t]*:[ \t]*\[[ \t]*\n', re.M)
AIRE = 6                # entre la barra y su panel
guardado = [None, None]


def leer(t=None):
    """El lado de cada barra, en el orden del archivo."""
    if t is not None:
        return [m[2] for m in SITIO.finditer(t)]
    try:
        marca = CONFIG.stat().st_mtime_ns
        if guardado[0] != marca:
            guardado[:] = marca, leer(CONFIG.read_text())
        return guardado[1]
    except OSError:
        return []


def lado(barra):
    lados = leer()
    return lados[barra] if barra < len(lados) and lados[barra] in LADOS else DE_FABRICA[barra]


def de_pie(barra):
    return lado(barra) in ("left", "right")


def escribir(t, lados):
    """El mismo archivo con las barras en esos lados."""
    lados = list(lados)
    if len(SITIO.findall(t)) != len(lados) or len(INCLUIR.findall(t)) != len(lados):
        raise ValueError("no reconozco las barras de " + str(CONFIG))
    n = iter(lados)
    t = SITIO.sub(lambda m: m[1] + next(n) + m[3], t)
    t = re.sub(rf"^[ \t]*{re.escape(VERTICAL)}[ \t]*\n", "", t, flags=re.M)
    n = iter(lados)
    return INCLUIR.sub(lambda m: m[0] + (f"  {VERTICAL}\n" if next(n) in ("left", "right") else ""), t)


def mover(barra, a):
    """Deja la barra en ese lado y dice como quedaron todas."""
    t = CONFIG.read_text()
    lados = leer(t)
    if a not in LADOS or not 0 <= barra < len(lados):
        raise ValueError(f"{barra} {a}")
    if a in lados:
        lados[lados.index(a)] = lados[barra]
    lados[barra] = a
    CONFIG.write_text(escribir(t, lados))
    return lados


# ---------------- Paneles ----------------
def raton():
    """(monitor del raton, x, y) contados desde la esquina util, sin las barras."""
    hypr = lambda q: json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=2))
    cur, mons = hypr("cursorpos"), hypr("monitors")
    mon = next((m for m in mons if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"]
                and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]), mons[0])
    return mon, cur["x"] - mon["x"] - mon["reserved"][0], cur["y"] - mon["y"] - mon["reserved"][1]


def margenes(donde, mon, x, y, ancho, alto):
    """(izquierda, arriba) para un panel de ancho x alto pegado a ese lado y centrado en el raton, sin salirse."""
    r = mon["reserved"]
    w, h = int(mon["width"] / mon["scale"] - r[0] - r[2]), int(mon["height"] / mon["scale"] - r[1] - r[3])
    izq = {"left": AIRE, "right": w - ancho - AIRE}.get(donde, max(8, min(int(x - ancho / 2), w - ancho - 8)))
    arr = {"top": AIRE, "bottom": h - alto - AIRE}.get(donde, max(8, min(int(y - alto / 2), h - alto - 8)))
    return max(0, izq), max(0, arr)


def colocar(marco, barra, centrado=False):
    """Para los paneles que van dentro de una capa que ocupa toda la pantalla. Sigue al panel si cambia de tamaño.
    centrado: en la mitad de su barra, y no donde este el raton."""
    from gi.repository import GLib, Gtk
    try:
        mon, x, y = raton()
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        mon, x, y = {"width": 1920, "height": 1080, "scale": 1, "reserved": [0, 0, 0, 0]}, 960, 540
    if centrado:
        r = mon["reserved"]
        x, y = (mon["width"] / mon["scale"] - r[0] - r[2]) / 2, (mon["height"] / mon["scale"] - r[1] - r[3]) / 2
    donde, antes = lado(barra), [None]
    marco.set_halign(Gtk.Align.END if donde == "right" else Gtk.Align.START)
    marco.set_valign(Gtk.Align.END if donde == "bottom" else Gtk.Align.START)

    def poner(*_):
        n = marco.get_child().get_preferred_size()[1]
        if antes[0] != (n.width, n.height):
            antes[0] = n.width, n.height
            izq, arr = margenes(donde, mon, x, y, *antes[0])
            (marco.set_margin_end if donde == "right" else marco.set_margin_start)(AIRE if donde == "right" else izq)
            (marco.set_margin_bottom if donde == "bottom" else marco.set_margin_top)(AIRE if donde == "bottom" else arr)
        return False
    marco.connect("realize", poner)
    marco.connect("size-allocate", lambda *_: GLib.idle_add(poner) and None)


def anclar(v, caja, LS, barra, ancho):
    """Para los paneles que son una capa de su propio tamaño."""
    donde = lado(barra)
    caja.show_all()
    n = caja.get_preferred_size()[1]
    try:
        mon, x, y = raton()
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        mon, x, y = {"width": 1920, "height": 1080, "scale": 1, "reserved": [0, 0, 0, 0]}, 960, 540
    izq, arr = margenes(donde, mon, x, y, max(ancho, n.width), n.height)
    for borde, m in ((LS.Edge.RIGHT, AIRE) if donde == "right" else (LS.Edge.LEFT, izq),
                     (LS.Edge.BOTTOM, AIRE) if donde == "bottom" else (LS.Edge.TOP, arr)):
        LS.set_anchor(v, borde, True)
        LS.set_margin(v, borde, m)
    return mon


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(*leer())
    elif len(sys.argv) == 3 and sys.argv[1] in ("0", "1") and sys.argv[2] in LADOS:
        print(*mover(int(sys.argv[1]), sys.argv[2]))
        subprocess.run(["pkill", "-USR2", "-x", "waybar"])
    else:
        sys.exit(__doc__)
