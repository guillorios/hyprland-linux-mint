#!/usr/bin/python3
"""Cuantos escritorios tiene cada pantalla. Se numeran seguidos: primero los de la primera pantalla y luego los de la otra.

Escritorios.py            dice el reparto
Escritorios.py 3 7        lo cambia: 3 en la primera pantalla y 7 en la segunda (un numero por pantalla)
Escritorios.py color 1 ff8ad8     el color de los fantasmas de la primera pantalla
Escritorios.py juego gatico       los dibujos: pacman, gatico, espacio, marcianos o numeros
Escritorios.py iniciar    reparte los 10 si hay una pantalla que no conoce (al entrar y al conectar una)

Se guarda en ~/.config/hypr/escritorios («DP-1 5 ff8ad8», una pantalla por linea, y «juego pacman»), que leen hyprland.lua y la vista general.
Al cambiarlo, cada ventana sigue en su pantalla y en el mismo puesto; si ese escritorio ya no existe, pasa al ultimo de su pantalla.
"""
import fcntl
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from Traduccion import tr

ARCHIVO = Path.home() / ".config/hypr/escritorios"
TEXTO_BARRA = Path.home() / ".config/waybar/Escritorios"
ESTILO_BARRA = Path.home() / ".config/waybar/Escritorios.css"          # lo importa el estilo de la barra
MAXIMO = 10             # en total: uno por cada tecla de numero
COLORES = ["ff8ad8", "4da6ff", "ffb347", "ff5c5c", "7ee787", "b48cff", "5eead4", "c6f135"]        # los de cada pantalla, si no elige otro

# Dibujos: nombre, donde estas, con ventanas, vacio y su tamaño, y lo que separa las pantallas con su color.
# Pac-Man lleva la cereza, que es una imagen del estilo; los numeros no llevan dibujos.
JUEGOS = {
    "pacman": ("Pac-Man", "\U000f0baf", "\U000f02a0", "\uf111", 67, "", ""),
    "gatico": ("Gatico", "\U000f011b", "\U000f03e9", "\uf111", 44, "\U000f023a", "9fd8ff"),
    "espacio": ("Espacio", "\U000f0463", "\U000f10c4", "\U000f0ae2", 62, "\U000f0f65", "fff3c4"),
    "marcianos": ("Marcianos", "\U000f089a", "\U000f0bc9", "\uf111", 34, "\U000f10c4", "ff5c5c"),
    "numeros": ("Números", "", "", "", 100, "|", "8a86a0"),
}


def hypr(q):
    return json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=3))


def despachar(orden):
    subprocess.run(["hyprctl", "dispatch", orden], capture_output=True, timeout=3)


def numero(ws):
    """El de un escritorio normal; 0 si es de los escondidos."""
    return int(ws["name"]) if ws["name"].isdigit() else 0


def leer():
    """[(pantalla, cuantos)]"""
    try:
        lineas = [x.split() for x in ARCHIVO.read_text().splitlines() if not x.startswith("#")]
    except OSError:
        return []
    return [(x[0], max(1, min(int(x[1]), MAXIMO))) for x in lineas if len(x) > 1 and x[1].isdigit()]


def pantallas():
    """Las conectadas, de izquierda a derecha, sin las que repiten a otra ni las virtuales."""
    mons = [m for m in hypr("monitors") if m.get("mirrorOf", "none") == "none" and not m["name"].startswith(("HEADLESS", "FALLBACK"))]
    return sorted(mons, key=lambda m: (m["x"], m["y"]))


def nombres(mons):
    """{pantalla: como llamarla}: la marca, o «portátil». Si dos se llaman igual, tambien la conexion."""
    r = {}
    for m in mons:
        marca = (m.get("make") or "").split()
        r[m["name"]] = tr("Portátil") if m["name"].startswith(("eDP", "LVDS", "DSI")) else marca[0] if marca and marca[0] != "Unknown" else m["name"]
    return {m: f"{n} ({m})" if n != m and list(r.values()).count(n) > 1 else n for m, n in r.items()}


def al_dia(guardado, mons):
    """Lo guardado, con cada pantalla nueva en el puesto de una que ya no este."""
    hay, saben = [m["name"] for m in mons], dict(guardado)
    nuevas = [m for m in hay if m not in saben]
    return [(nuevas.pop(0) if m not in hay and nuevas else m, n) for m, n in guardado]


def completo(mons):
    """El reparto de ahora. Sin nada guardado, los 10 por partes iguales; una pantalla de mas se lleva la mitad de la que mas tenga."""
    r = [list(x) for x in al_dia(leer(), mons)]
    faltan = [m["name"] for m in mons if m["name"] not in dict(r)]
    if not r:
        faltan = faltan[:MAXIMO]
        return [(m, MAXIMO // len(faltan) + (i < MAXIMO % len(faltan))) for i, m in enumerate(faltan)]
    for m in faltan:
        libres = MAXIMO - sum(n for _, n in r)
        rica = max(r, key=lambda x: x[1])
        if not libres and rica[1] > 1:
            libres = rica[1] // 2
            rica[1] -= libres
        if libres:
            r.append([m, libres])
    return [tuple(x) for x in r]


def rangos(reparto):
    """{pantalla: (primero, ultimo)}"""
    r, n = {}, 1
    for m, cuantos in reparto:
        r[m] = n, n + cuantos - 1
        n += cuantos
    return r


def nuevo_sitio(ws, pantalla, antes, despues):
    """El numero que le toca ahora a ese escritorio."""
    for m, (a, b) in antes.items():
        if a <= ws <= b and m in despues:
            c, d = despues[m]
            return min(c + ws - a, d)
    return despues[pantalla][1 if antes else 0] if pantalla in despues else ws       # uno suelto, fuera del reparto


def colores(cuantas):
    """El color de los fantasmas de cada pantalla, en su orden."""
    try:
        lineas = [x.split() for x in ARCHIVO.read_text().splitlines() if not x.startswith("#")]
    except OSError:
        lineas = []
    suyos = [x[2] if len(x) > 2 and re.fullmatch("[0-9a-f]{6}", x[2]) else None for x in lineas if len(x) > 1 and x[1].isdigit()]
    return [(suyos[i] if i < len(suyos) else None) or COLORES[i % len(COLORES)] for i in range(cuantas)]


def juego():
    try:
        cual = re.search(r"^juego (\w+)$", ARCHIVO.read_text(), re.M)
    except OSError:
        cual = None
    return cual[1] if cual and cual[1] in JUEGOS else "pacman"


def guardar(reparto, tintas, cual):
    ARCHIVO.write_text("# Pantalla, cuantos escritorios y color de sus fantasmas. Se cambia en Super+C > Pantalla\n"
                       + "".join(f"{m} {n} {c}\n" for (m, n), c in zip(reparto, tintas)) + f"juego {cual}\n")


def dibujos(cual, tinta):
    """Lo que enseña cada boton de la barra."""
    _, aqui, llena, vacia, tam, _, _ = JUEGOS[cual]
    if not aqui:
        return {"format": "{name}"}                 # los colores van en ESTILO_BARRA
    return {"format": "{icon}", "format-icons": {"active": aqui, "empty": f"<span size='{tam}%'>{vacia}</span>", "default": f"<span color='#{tinta}'>{llena}</span>"}}


def texto_estilo(tintas, cual):
    """Los numeros: de color los que tienen ventanas, apagados los vacios y con fondo el de ahora."""
    r = "/* Lo escribe UserScripts/Escritorios.py (Super+C > Pantalla) */\n"
    if JUEGOS[cual][1]:
        return r
    r += """window#waybar #escritorios #workspaces button label { font-family: "Noto Sans"; font-size: 13px; font-weight: 600; min-width: 14px; }
window#waybar #escritorios #workspaces button:hover label { font-size: 16px; margin-top: -2px; margin-bottom: -3px; }
window#waybar #escritorios #workspaces button.empty:not(.active) label { opacity: 0.45; min-width: 14px; }
window#waybar #escritorios #workspaces button.empty:not(.active):hover label { opacity: 1; }
"""
    for i, c in enumerate(tintas, 1):
        r += f"""window#waybar #escritorios #workspaces.p{i} button, window#waybar #escritorios #workspaces.p{i} button:hover {{ color: #{c}; }}
window#waybar #escritorios #workspaces.p{i} button.active, window#waybar #escritorios #workspaces.p{i} button.active:hover {{ color: #17132a; background: #{c}; }}
"""
    return r


def texto_barra(reparto, tintas, cual="pacman"):
    """El grupo de los escritorios: una fila de dibujos por pantalla, y algo que las separe."""
    entre, color = JUEGOS[cual][5:]
    r, lados, modulos = {}, list(rangos(reparto).values()), []
    for i, (a, b) in enumerate(lados):
        ultimo = i == len(lados) - 1                # muestra tambien los escritorios sueltos
        antes = "|".join(str(n) for n in range(1, a))
        mios = list(range(a, b + 1))
        nombre = f"hyprland/workspaces#p{i + 1}"
        if i:
            modulos.append(f"custom/{'entre' if entre else 'cereza'}#c{i}")
            r[modulos[-1]] = {"format": f"<span color='#{color}'>{entre}</span>" if entre else " ", "tooltip": False}
        modulos.append(nombre)
        r[nombre] = {
            "active-only": False, "all-outputs": True, "show-special": False, "on-click": "activate",
            "on-scroll-up": """hyprctl dispatch 'hl.dsp.focus({ workspace = "e+1" })'""",
            "on-scroll-down": """hyprctl dispatch 'hl.dsp.focus({ workspace = "e-1" })'""",
            "persistent-workspaces": {"*": mios},
            "ignore-workspaces": ([f"({antes})"] if antes else []) if ultimo else [f"(?!({'|'.join(map(str, mios))})$).*"],
            **dibujos(cual, tintas[i])}
    r["group/escritorios"] = {"orientation": "inherit", "modules": modulos}
    return "// Lo escribe UserScripts/Escritorios.py (Super+C > Pantalla)\n" + json.dumps(r, indent=2, ensure_ascii=False) + "\n"


def escribir_barra(reparto):
    """Dice si cambio algo."""
    tintas, cual, cambio = colores(len(reparto)), juego(), False
    for archivo, nuevo in ((ESTILO_BARRA, texto_estilo(tintas, cual)), (TEXTO_BARRA, texto_barra(reparto, tintas, cual))):
        if not archivo.exists() or archivo.read_text() != nuevo:
            archivo.write_text(nuevo)
            cambio = True
    return cambio


def iniciar():
    """Al entrar y al conectar una pantalla: si el reparto ya sirve, no toca nada."""
    mons = pantallas()
    reparto = completo(mons)
    if mons and reparto != leer():
        poner(reparto)
    elif mons and escribir_barra(reparto):
        subprocess.run(["pkill", "-USR2", "-x", "waybar"])


def poner(reparto):
    """Guarda el reparto y lo aplica sin perder de vista ninguna ventana."""
    reparto = [(m, max(1, n)) for m, n in reparto]
    if not reparto or sum(n for _, n in reparto) > MAXIMO:
        raise ValueError(f"maximo {MAXIMO} escritorios")
    mons = pantallas()
    conectadas, antes, despues = {m["name"] for m in mons}, rangos(al_dia(leer(), mons)), rangos(reparto)
    ids = {m["id"]: m["name"] for m in mons}
    mudanzas = []
    for v in hypr("clients"):
        ws, m = numero(v["workspace"]), ids.get(v["monitor"], "")
        if ws > 0 and nuevo_sitio(ws, m, antes, despues) != ws:
            mudanzas.append((v["address"], nuevo_sitio(ws, m, antes, despues)))
    vistos = sorted((m["focused"], nuevo_sitio(numero(m["activeWorkspace"]), m["name"], antes, despues)) for m in mons if numero(m["activeWorkspace"]))

    guardar(reparto, colores(len(reparto)), juego())
    escribir_barra(reparto)
    subprocess.run(["hyprctl", "reload"], capture_output=True, timeout=5)
    time.sleep(.3)
    for w in hypr("workspaces"):                # los que ya existen no se cambian solos de pantalla
        n = numero(w)
        dueno = next((m for m, (a, b) in despues.items() if a <= n <= b), None)
        if dueno in conectadas and w["monitor"] != dueno:
            despachar(f'hl.dsp.workspace.move({{ workspace = "{n}", monitor = "{dueno}" }})')
    for direccion, n in mudanzas:
        despachar(f'hl.dsp.window.move({{ workspace = "{n}", follow = false, window = "address:{direccion}" }})')
    for enuso, n in vistos:                     # la pantalla en uso va de ultima
        ahora = {numero(m["activeWorkspace"]): m["focused"] for m in hypr("monitors")}
        if n not in ahora or enuso and not ahora[n]:
            despachar(f'hl.dsp.focus({{ workspace = "{n}" }})')
            time.sleep(.35)                     # hyprland.lua lleva el raton a la pantalla enfocada a los 200 ms
    subprocess.run(["pkill", "-USR2", "-x", "waybar"])
    subprocess.Popen(["sh", "-c", "command -v ags >/dev/null && { ags -q; sleep 1; exec ags; }"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)       # la vista general lo lee al empezar


if __name__ == "__main__":
    orden = sys.argv[1:]
    turno = open(ARCHIVO.with_name(".escritorios.turno"), "w")
    fcntl.flock(turno, fcntl.LOCK_EX)               # dos pantallas a la vez, de una en una
    if not orden:
        for m, (a, b) in rangos(completo(pantallas())).items():
            print(f"{m}: {a}-{b}")
    elif len(orden) == 3 and orden[0] == "color" and re.fullmatch("[0-9a-f]{6}", orden[2]):
        ahora = completo(pantallas())
        tintas, cual = colores(len(ahora)), int(orden[1]) - 1
        if not 0 <= cual < len(ahora):
            sys.exit(f"hay {len(ahora)} pantallas")
        tintas[cual] = orden[2]
        guardar(ahora, tintas, juego())
        if escribir_barra(ahora):
            subprocess.run(["pkill", "-USR2", "-x", "waybar"])
    elif len(orden) == 2 and orden[0] == "juego" and orden[1] in JUEGOS:
        ahora = completo(pantallas())
        guardar(ahora, colores(len(ahora)), orden[1])
        if escribir_barra(ahora):
            subprocess.run(["pkill", "-USR2", "-x", "waybar"])
    elif orden == ["iniciar"]:
        iniciar()
    elif all(x.isdigit() and int(x) for x in orden) and sum(map(int, orden)) <= MAXIMO:
        ahora = completo(pantallas())
        if len(orden) != len(ahora):
            sys.exit(f"hay {len(ahora)} pantallas: " + ", ".join(m for m, _ in ahora))
        poner([(m, int(x)) for (m, _), x in zip(ahora, orden)])
    else:
        sys.exit(__doc__)
