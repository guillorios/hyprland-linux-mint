#!/usr/bin/python3
"""Categorías del buscador de aplicaciones (Super+D).

  Aplicaciones.py generar              lee el menú de Cinnamon y guarda las listas
  Aplicaciones.py abrir <id> <ruta>    abre una aplicación elegida en una categoría
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from Traduccion import tr

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "rofi-categorias"
HISTORIAL = CACHE.parent / "rofi3.druncache"
USOS = Path.home() / ".config/escritorio/usos.json"        # {aplicacion: [veces, ultima vez]}; el de rofi solo guarda 25

# Orden de la columna: (nombre visible, categorías de Cinnamon que incluye)
CATEGORIAS = [
    ("󰖟  Internet", ["applications-internet"]),
    (tr("󰀻  Apps web"), ["chrome-apps", "microsoft-edge", "google-chrome"]),
    (tr("󰈙  Oficina"), ["applications-office"]),
    (tr("󰦬  Herramientas"), ["applications-accessories"]),
    (tr("󰏘  Gráficos"), ["applications-graphics"]),
    (tr("󰎁  Sonido y vídeo"), ["applications-multimedia", "davinci"]),
    (tr("󰅩  Programación"), ["applications-development"]),
    (tr("󰊴  Juegos"), ["applications-games"]),
    (tr("󰂓  Ciencia"), ["applications-science", "applications-electronics", "applications-education"]),
    (tr("󰒓  Preferencias"), ["preferences-desktop"]),
    (tr("󰍛  Sistema"), ["preferences-system", "applications-system"]),
]
OTRAS = tr("󰇘  Otras")
OCULTAS = {"rofi.desktop", "rofi-theme-selector.desktop"}


def usos():
    datos = {}
    try:
        for linea in HISTORIAL.read_text().splitlines():
            n, _, ident = linea.partition(" ")
            if n.isdigit():
                datos[ident] = int(n)
    except OSError:
        pass
    return datos


def propios():
    try:
        return {k: (int(v[0]), float(v[1])) for k, v in json.loads(USOS.read_text()).items()}
    except (OSError, ValueError, TypeError, IndexError, AttributeError):
        return {}


def anotar(ident):
    datos = propios()
    datos[ident] = (max(datos.get(ident, (0, 0))[0], usos().get(ident, 0)) + 1, time.time())
    USOS.parent.mkdir(parents=True, exist_ok=True)
    tmp = USOS.with_suffix(f".{os.getpid()}")
    tmp.write_text(json.dumps(datos))
    tmp.replace(USOS)


def frecuentes(abiertas=()):
    """Las que mas se abren. Suben las de hoy y esta semana, y las que esten abiertas."""
    nota, ahora = {k: float(n) for k, n in usos().items()}, time.time()
    for k, (n, t) in propios().items():
        dias = (ahora - t) / 86400
        nota[k] = max(n, nota.get(k, 0)) + (6 - dias if dias < 1 else 2 if dias < 7 else 0)
    for k in abiertas:
        nota[k] = nota.get(k, 0) + 3
    return sorted(nota, key=lambda k: -nota[k])


def generar():
    import gi
    gi.require_version("GMenu", "3.0")
    from gi.repository import GMenu

    destino = {icono: nombre for nombre, iconos in CATEGORIAS for icono in iconos}
    listas = {nombre: {} for nombre, _ in CATEGORIAS}
    listas[OTRAS] = {}

    def recorrer(carpeta, lista):
        it = carpeta.iter()
        while (tipo := it.next()) != GMenu.TreeItemType.INVALID:
            if tipo == GMenu.TreeItemType.DIRECTORY:
                sub = it.get_directory()
                dentro = lista
                if dentro is None:
                    icono = sub.get_icon().to_string() if sub.get_icon() else ""
                    if "DaVinci" in sub.get_name():
                        icono = "davinci"
                    dentro = listas[destino.get(icono, OTRAS)]
                recorrer(sub, dentro)
            elif tipo == GMenu.TreeItemType.ENTRY:
                entrada = it.get_entry()
                if entrada.get_desktop_file_id() not in OCULTAS:
                    dentro = listas[OTRAS] if lista is None else lista
                    dentro[entrada.get_desktop_file_id()] = entrada

    arbol = GMenu.Tree.new("cinnamon-applications.menu", GMenu.TreeFlags.SORT_DISPLAY_NAME)
    arbol.load_sync()
    recorrer(arbol.get_root_directory(), None)

    nuevo = CACHE.with_name(f"{CACHE.name}.{os.getpid()}")
    nuevo.mkdir(parents=True)
    modos = []
    for i, (nombre, apps) in enumerate((n, a) for n, a in listas.items() if a):
        with open(nuevo / f"{i}.lista", "w") as f:
            for ident, entrada in apps.items():
                app = entrada.get_app_info()
                icono = app.get_icon().to_string() if app.get_icon() else "application-x-executable"
                claves = " ".join([app.get_generic_name() or "", *app.get_keywords(), ident])
                texto = app.get_display_name().replace("\n", " ")
                f.write(f"{texto}\0icon\x1f{icono}\x1fmeta\x1f{claves}"
                        f"\x1finfo\x1f{ident}\t{entrada.get_desktop_file_path()}\n")
        modos.append(nombre)
    (nuevo / "modos").write_text("\n".join(modos) + "\n")
    shutil.rmtree(CACHE, ignore_errors=True)
    nuevo.rename(CACHE)


def abrir(ident, ruta):
    from gi.repository import GLib
    datos = GLib.KeyFile()
    datos.load_from_file(ruta, GLib.KeyFileFlags.NONE)
    try:
        en_terminal = datos.get_boolean("Desktop Entry", "Terminal")
    except GLib.Error:
        en_terminal = False
    orden = ["gio", "launch", ruta]
    if en_terminal and shutil.which("kitty"):
        linea = datos.get_string("Desktop Entry", "Exec")
        _, args = GLib.shell_parse_argv(linea)
        orden = ["kitty", *[a for a in args if not (len(a) == 2 and a[0] == "%")]]
    # Sin salida propia: si la heredase, rofi se quedaría esperando a la aplicación.
    subprocess.Popen(orden, cwd=Path.home(), start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    anotar(ident)
    # Cuenta el uso igual que rofi, para que suba también en «Todas».
    datos = usos()
    datos[ident] = datos.get(ident, 0) + 1
    HISTORIAL.write_text("".join(f"{n} {i}\n" for i, n in
                                 sorted(datos.items(), key=lambda x: -x[1])[:25]))


if __name__ == "__main__":
    if sys.argv[1:2] == ["generar"]:
        generar()
    elif sys.argv[1:2] == ["abrir"] and len(sys.argv) == 4:
        abrir(*sys.argv[2:])
    else:
        sys.exit(__doc__)
