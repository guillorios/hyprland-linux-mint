#!/usr/bin/python3
"""Aplicaciones en ventanitas emergentes junto a la barra.   Ventanita.py spotify|whatsapp|discord|gmail [normal]

Un clic la abre, otro la esconde sin cerrarla. Solo se ve una a la vez.
normal: la abre como una ventana corriente del escritorio.
Al esconderse van al escritorio especial ESCONDITE (Escape: ver hyprland.lua).
TextoGatico.py llama a escribir_avisos() para los mensajes sin leer.
"""
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import Barras
from Traduccion import tr

ESCONDITE = "special:ventanitas"
WHATSAPP, GMAIL = "hnpfjngllnobngcgfapefoaidbinmjnm", "fmgjjmmmlfnkbppncabfkddbjimcfncm"     # si estan instaladas
NAVEGADORES = {        # solo estos abren paginas como aplicacion
    "edge": ("microsoft-edge", "microsoft-edge-stable", "com.microsoft.Edge"),
    "chrome": ("google-chrome", "google-chrome-stable", "com.google.Chrome"),
    "brave": ("brave-browser", "brave", "com.brave.Browser"),
    "chromium": ("chromium", "chromium-browser", "org.chromium.Chromium"),
    "vivaldi": ("vivaldi", "vivaldi-stable", "com.vivaldi.Vivaldi"),
}


def programa(*nombres):
    """Ruta del primero que este instalado, tambien por Flatpak."""
    rutas = os.environ.get("PATH", "") + ":/var/lib/flatpak/exports/bin:" \
        + os.path.expanduser("~/.local/share/flatpak/exports/bin")
    return next((r for r in (shutil.which(n, path=rutas) for n in nombres) if r), None)


def web(ident, url):
    """La aplicacion web instalada o, si no, una ventana sin pestañas del navegador."""
    for f in glob.glob(os.path.expanduser("~/.local/share/applications/*.desktop")):
        with open(f, errors="replace") as d:
            m = re.search(rf"^Exec=(.*--app-id={ident}.*)$", d.read(), re.M)
        if m:
            return [x for x in shlex.split(m[1]) if not x.startswith("%")]
    try:
        favorito = subprocess.check_output(["xdg-settings", "get", "default-web-browser"], text=True, timeout=3).lower()
    except (OSError, subprocess.SubprocessError):
        favorito = ""
    for n in sorted(NAVEGADORES, key=lambda n: n not in favorito):
        p = programa(*NAVEGADORES[n])
        if p:
            return [p, "--app=" + url]
    subprocess.run(["notify-send", "-a", tr("Ventanitas"), "-i", "web-browser", tr("Se abre en tu navegador"),
                    tr("Para verla como ventanita hace falta Edge, Chrome, Brave, Chromium o Vivaldi")])
    subprocess.Popen(["xdg-open", url], start_new_session=True)
    sys.exit()


def clase_web(ident, sitio):
    return rf"(msedge|chrome|brave|chromium|vivaldi)-(_?{ident}|{re.escape(sitio)}__).*"


# clase: patron de la ventana (igual en hyprland.lua); orden: como abrirla; sin_leer: donde dice el titulo cuantos hay
APPS = {
    "spotify": {"nombre": "Spotify", "clase": r"spotify", "tam": (1000, 660),
                "orden": lambda: [programa("spotify", "com.spotify.Client")]},
    "whatsapp": {"nombre": "WhatsApp", "clase": clase_web(WHATSAPP, "web.whatsapp.com"), "tam": (1000, 680),
                 "orden": lambda: web(WHATSAPP, "https://web.whatsapp.com/"), "icono": "󰖣", "sin_leer": r"\((\d+)\)"},
    "discord": {"nombre": "Discord", "clase": r"discord", "tam": (1060, 680),
                "orden": lambda: [programa("discord", "com.discordapp.Discord")],
                "icono": "\uf1ff", "sin_leer": r"^(?:\((\d+)\)|•)"},
    "gmail": {"nombre": "Gmail", "clase": clase_web(GMAIL, "mail.google.com"), "tam": (1100, 700),
              "orden": lambda: web(GMAIL, "https://mail.google.com/mail/u/0/"),
              "icono": "<span alpha='1'>󰊫</span>",      # hueco: el logo lo pone el estilo de waybar
              "sin_leer": r"(?:Recibidos|Inbox) \((\d[\d.,]*)\)"},
}


def hypr(q):
    return json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=2))


def despachar(orden):
    subprocess.run(["hyprctl", "dispatch", orden], stdout=subprocess.DEVNULL, timeout=2)


def es(app, v):
    return re.fullmatch(APPS[app]["clase"], v["class"], re.I) and "Updater" not in v["title"]


def buscar(app, ventanas):
    return next((v for v in ventanas if es(app, v)), None)


def esconder(v):
    despachar(f'hl.dsp.window.move({{ workspace = "{ESCONDITE}", follow = false, window = "address:{v["address"]}" }})')


def abrir(app):
    orden = APPS[app]["orden"]()
    if not orden[0]:
        raise FileNotFoundError(app)
    subprocess.Popen(orden, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def alternar(app, normal=False):
    a, ventanas = APPS[app], hypr("clients")
    v = buscar(app, ventanas)
    nueva = not v
    if nueva:
        try:
            abrir(app)
        except OSError:
            subprocess.run(["notify-send", "-a", tr("Ventanitas"), "-i", "dialog-error", tr("{} no está instalado").format(a['nombre'])])
            return
        for _ in range(130):
            time.sleep(0.15)
            v = buscar(app, hypr("clients"))
            if v:
                break
        else:
            return
    cual = f'window = "address:{v["address"]}"'
    cur, mons = hypr("cursorpos"), hypr("monitors")
    mon = next((m for m in mons if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"]
                and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]), mons[0])
    aqui = mon["activeWorkspace"]["name"]
    if normal:
        if v["floating"]:
            despachar(f'hl.dsp.window.float({{ action = "unset", {cual} }})')
        if v["workspace"]["name"].startswith("special"):
            despachar(f'hl.dsp.window.move({{ workspace = "{aqui}", follow = false, {cual} }})')
        despachar(f'hl.dsp.focus({{ {cual} }})')
        return
    if not nueva and v["floating"] and v["workspace"]["name"] == aqui:
        return esconder(v)
    for otra in APPS:                                   # una a la vez
        o = buscar(otra, ventanas) if otra != app else None
        if o and o["floating"] and not o["workspace"]["name"].startswith("special"):
            esconder(o)
    ancho, alto = mon["width"] / mon["scale"], mon["height"] / mon["scale"]
    w, h = min(a["tam"][0], int(ancho) - 20), min(a["tam"][1], int(alto) - 100)
    if not v["floating"]:
        despachar(f'hl.dsp.window.float({{ action = "set", {cual} }})')
    despachar(f'hl.dsp.window.resize({{ x = {w}, y = {h}, {cual} }})')
    despachar(f'hl.dsp.window.move({{ workspace = "{aqui}", follow = false, {cual} }})')
    # Spotify sale junto a la musica, en el centro de su barra; las demas, junto a la gotica, donde empieza la suya
    r, musica = mon["reserved"], app == "spotify"
    lado = Barras.lado(0 if musica else 1)
    x = {"left": r[0] + 7, "right": ancho - r[2] - w - 7}.get(lado, (ancho - w) / 2 if musica else r[0] + 10)
    y = {"top": r[1] + 7, "bottom": alto - r[3] - h - 7}.get(lado, (alto - h) / 2 if musica else r[1] + 10)
    x, y = mon["x"] + x, mon["y"] + y
    despachar(f'hl.dsp.window.move({{ x = {int(x)}, y = {int(y)}, {cual} }})')
    despachar(f'hl.dsp.focus({{ {cual} }})')
    despachar(f'hl.dsp.window.alter_zorder({{ mode = "top", {cual} }})')


def leer_numero(ruta):
    try:
        with open(ruta) as f:
            return json.load(f).get("n", "")
    except (OSError, ValueError):
        return ""


def escribir_avisos(carpeta, ventanas, guardados):
    """Deja en carpeta/app-* el icono de cada una con sus mensajes sin leer; dice si algo cambio."""
    cambio, salto = False, "\n" if Barras.de_pie(1) else ""
    for app, a in APPS.items():
        if "icono" not in a:
            continue
        v = buscar(app, ventanas)
        n = ""
        if v:
            # la extension "mensajes-sin-leer" lo deja al final del titulo, este donde este la pagina
            m = re.search(a["sin_leer"], v["title"]) or re.search(r" · (\d+) sin leer\b", v["title"])
            if m and m[1] == "0":
                n = ""
            elif m:
                n = m[1] or "•"          # Discord: numero si te nombran, punto si solo hay algo nuevo
            elif app == "gmail" and not re.search(r"Recibidos|Inbox", v["title"]):
                # Gmail solo lo dice en la bandeja: al leer un correo queda el ultimo numero
                n = guardados.get(app, {}).get("n") or leer_numero(f"{carpeta}/app-{app}")
        texto = a["icono"] + (f"<span color='#ff6b81' size='80%'>{salto or ('  ' if app == 'discord' else ' ')}{n}</span>" if n else "")
        dibujo = re.sub(r"<[^>]*>", "", a["icono"]).strip()      # sin etiquetas: el de Gmail va transparente en la barra
        ayuda = f"{dibujo}  {a['nombre']}" + (tr(": hay algo nuevo") if n == "•" else tr(": {} sin leer").format(n) if n else "" if v else tr(" (cerrado)"))
        datos = {"text": texto, "class": ["abierta"] if v else ["cerrada"], "tooltip": ayuda, "n": n}
        if guardados.get(app, {}).get("datos") != datos:
            guardados[app] = {"datos": datos, "n": n}
            ruta = f"{carpeta}/app-{app}"
            nuevo = json.dumps(datos, ensure_ascii=False)
            try:
                with open(ruta) as f:
                    igual = f.read() == nuevo
            except OSError:
                igual = False
            if not igual:
                with open(f"{ruta}.{os.getpid()}", "w") as f:
                    f.write(nuevo)
                os.replace(f"{ruta}.{os.getpid()}", ruta)
                cambio = True
    return cambio


if __name__ == "__main__":
    if sys.argv[1:] and sys.argv[1] in APPS:
        alternar(sys.argv[1], sys.argv[2:] == ["normal"])
    else:
        sys.exit(__doc__)
