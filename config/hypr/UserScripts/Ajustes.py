#!/usr/bin/python3
"""Panel de configuracion del escritorio. Otra vez lo cierra; Esc tambien.

Inicio     usuario, equipo, musica, hora y botones rapidos (wifi, bluetooth...)
Colores    automaticos (segun el fondo) o un tema fijo, con wallust   -> hypr/wallpaper_effects/.tema
Ventanas   desenfoque, transparencia, esquinas, espacios              -> hypr/ajustes.lua (lo lee hyprland.lua)
Animacion  estilos de hypr/animations                                 -> hypr/UserConfigs/UserAnimations.conf
Barra      lado de cada barra (Barras.py) y modulos visibles       -> waybar/config
Escritorio reloj y medidores (ags-widgets/ocultos) y el gatico        -> Mascota.sh
Pantalla   brillo y luz nocturna                                      -> Hyprsunset.sh
Sonido     aparatos y volumen de cada programa, con las funciones de Volumen.py
Ecualizador 10 bandas para todo lo que suena                          -> Ecualizador.py
"""
import colorsys
import getpass
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import threading
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import Barras
import cairo
import Ecualizador
import Escritorios
import Fondos
import LucesJuego
import Musica
import Traduccion
import Volumen
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell as Layer, Pango
from Traduccion import ES, tr

HYPR = Path.home() / ".config/hypr"
TEMA = HYPR / "wallpaper_effects/.tema"          # dos lineas: tema y saturacion
AJUSTES_LUA, AJUSTES = HYPR / "ajustes.lua", HYPR / "ajustes.json"
ANIMACIONES, ANIMACION = HYPR / "animations", HYPR / "UserConfigs/UserAnimations.conf"
BARRA = Barras.CONFIG
LADOS = [("top", tr("󰁝  Arriba")), ("bottom", tr("󰁅  Abajo")), ("left", tr("󰁍  Izquierda")), ("right", tr("󰁔  Derecha"))]
WIDGETS = Path.home() / ".config/ags-widgets/ocultos"
APARIENCIA = HYPR / "apariencia.dconf"           # iconos, letra y tema; hyprland.lua lo carga al entrar
ICONOS = [("Mint-Y-Aqua", "Aqua"), ("Mint-Y-Blue", tr("Azul")), ("Mint-Y-Purple", tr("Morado")), ("Mint-Y-Pink", tr("Rosa")),
          ("Mint-Y-Orange", tr("Naranja")), ("Mint-Y-Grey", tr("Gris")), ("Papirus-Dark", "Papirus"), ("Flat-Remix-Blue-Dark", "Flat Remix")]
LETRAS = ["Ubuntu", "Noto Sans", "Inter", "Cantarell", "Roboto", "DejaVu Sans"]        # salen las instaladas
TEMPERATURA = Path.home() / ".cache/.hyprsunset_temp"
EFECTOS_DIR = HYPR / "wallpaper_effects/efectos"
EFECTOS = [("original", "󰋩  Original"), ("gris", tr("󰌁  Blanco y negro")), ("vivo", tr("󰃠  Más vivo")), ("oscuro", tr("󰖔  Oscuro")),
           ("suave", tr("󰂵  Desenfocado")), ("sepia", "󰄀  Sepia"), ("vineta", tr("󰝥  Viñeta")), ("neon", tr("󱐋  Noche neón"))]
MODULOS = [(tr("Barra de la hora y la música"), [
    ("group/medidores", "󰓅", tr("Medidores")), ("group/hora", "󰥔", tr("Hora")), ("custom/calendario", "󰃰", "Agenda"), ("custom/hint", "󰌵", tr("Bombillo")), ("custom/ajustes", "󰒓", tr("Configuración")),
    ("custom/onda_izq custom/nota group/musica custom/onda_der", "󰝚", tr("Música")), ("group/clima", "󰖕", tr("Clima")), ("battery", "󰁹", tr("Batería")),
    ("backlight", "󰃠", tr("Brillo")), ("bluetooth", "󰂯", "Bluetooth"), ("custom/audifonos", "󰋋", tr("Audífonos")), ("network", "󰖩", "Wifi"), ("custom/impresoras", "󰐪", tr("Impresoras")),
    ("custom/cycle_wall", "󰸉", tr("Fondos")), ("custom/lock", "󰌾", tr("Bloquear")), ("custom/captura", "󰹑", tr("Capturas")), ("idle_inhibitor", "󰈈", tr("No dormir"))]),
  (tr("Barra de las ventanas y el gatico"), [
    ("group/apps", "󰖲", tr("Ventanitas")), ("wlr/taskbar", "󱂬", tr("Ventanas")), ("custom/texto", "󰅺", tr("Texto del gatico")), ("custom/oneko", "󰄛", tr("Gatico")),
    ("tray", "󱊔", tr("Bandeja")), ("custom/updater", "󰚰", tr("Actualizaciones")), ("group/notify", "󰂚", tr("Notificaciones")), ("custom/bloqueos", "󰘲", tr("Mayúsculas")),
    ("custom/idioma", "󰌌", tr("Idioma")), ("pulseaudio", "󰕾", tr("Volumen")), ("pulseaudio#microphone", "󰍬", tr("Micrófono")), ("custom/nightlight", "󰖔", tr("Luz nocturna"))])]
FONDOS_QUIETOS = Path.home() / ".config/escritorio/fondos-quietos"      # lo mira FondoVivo.py


def fondos_vivos(si):
    if si:
        FONDOS_QUIETOS.unlink(missing_ok=True)
    else:
        FONDOS_QUIETOS.parent.mkdir(parents=True, exist_ok=True)
        FONDOS_QUIETOS.touch()


TEMAS = [   # nombre en wallust, como se muestra, fondo y tres colores
    ("Catppuccin-Mocha", "Catppuccin", "#1E1E2E #F5C2E7 #89B4FA #94E2D5"),
    ("Tokyo-Night", "Tokyo Night", "#1A1B26 #BB9AF7 #7AA2F7 #7DCFFF"),
    ("Dracula", "Dracula", "#282A36 #FF79C6 #BD93F9 #8BE9FD"),
    ("Synthwave", "Synthwave", "#262335 #FF7EDB #FEDE5D #03EDF9"),
    ("Rosé-Pine", "Rosé Pine", "#191724 #C4A7E7 #EB6F92 #F6C177"),
    ("Nord", "Nord", "#2E3440 #B48EAD #81A1C1 #8FBCBB"),
    ("Gruvbox-Dark", "Gruvbox", "#282828 #D3869B #D79921 #8EC07C"),
    ("Everforest-Dark-Medium", "Everforest", "#2D353B #A7C080 #DBBC7F #7FBBB3"),
    ("Kanagawa-Wave", "Kanagawa", "#1F1F28 #938AA9 #7E9CD8 #C0A36E"),
    ("One-Dark", "One Dark", "#1E2127 #C678DD #61AFEF #98C379"),
]
ICONOS_ANIM = [("Mis", "󰋑"), ("Normal", "󰗠"), ("vertical", "󰓢"), ("minimal", "󰍴"), ("optimized", "󰓅"), ("fast", "󰉁"), ("high", "󰅃"), ("dynamic", "󰹺"), ("moving", "󰆾"), ("classic", "󰅐"), ("standard", "󰗠"), ("default", "󰗠"), ("Mahaveer", "󰓎")]
ICONOS_EQ = {"Plano": "󰍴", "Graves": "󰓃", "Agudos": "󰂞", "Voz": "󰍬", "Pop": "󰓎", "Rock": "󰋄", "Electrónica": "󱐋", "Noche": "󰖔"}
PALETAS = [("0", "󰖌  Normal"), ("30", tr("󰃠  Vivos")), ("65", tr("󱐋  Neón"))]      # saturacion que se le suma
# clave: opcion de Hyprland, texto, minimo, maximo, unidad
VENTANAS = [
    ("decoration:blur:size", tr("Fuerza del desenfoque"), 1, 12, ""),
    ("decoration:inactive_opacity", tr("Ventanas sin usar: opacidad"), 50, 100, " %"),
    ("decoration:rounding", tr("Esquinas redondas"), 0, 24, " px"),
    ("general:gaps_in", tr("Espacio entre ventanas"), 0, 20, " px"),
    ("general:gaps_out", tr("Espacio con los bordes"), 0, 40, " px"),
    ("general:border_size", tr("Grosor del borde"), 0, 5, " px"),
]
INTERRUPTORES = [
    ("decoration:blur:enabled", "󰂵", tr("Desenfoque")),
    ("decoration:dim_inactive", "󰃞", tr("Oscurecer las de atrás")),
    ("animations:enabled", "󰑮", tr("Animaciones")),
]


def rgba(c, a=1.0):
    return "rgba(%d,%d,%d,%.2f)" % (*(round(x * 255) for x in c), a)


def estilo():
    p, m = Fondos.paleta(), Fondos.mezcla
    t, v, o, b = p["texto"], p["vivo"], p["otro"], p["base"]
    fuerte = m(v, b, .45)
    return f"""
    * {{ font-family: "Noto Sans", "JetBrainsMono Nerd Font"; font-size: 13px; text-shadow: none; box-shadow: none;
         -gtk-icon-shadow: none; outline: none; color: {rgba(t)}; }}
    window, viewport, scrolledwindow, stack {{ background: transparent; border: none; }}
    .velo {{ background: rgba(0,0,0,0.30); }}
    .panel {{ background-color: {rgba(b, .82)}; border: 1px solid {rgba(v, .45)}; border-radius: 26px; padding: 18px;
              background-image: linear-gradient(135deg, {rgba(v, .20)}, {rgba(v, 0)} 50%, {rgba(o, .10)}); }}
    .lado {{ background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.09); border-radius: 18px; padding: 14px 10px; }}
    .grande {{ font-size: 18px; font-weight: bold; }}
    .insignia {{ font-size: 20px; min-width: 38px; min-height: 38px; border-radius: 12px; color: #fff;
                 background-image: linear-gradient(135deg, {rgba(v, .85)}, {rgba(o, .70)}); }}
    .marca {{ font-size: 15px; font-weight: bold; }}
    .tenue {{ color: {rgba(t, .62)}; font-size: 12px; }}
    .seccion {{ color: {rgba(t, .75)}; font-weight: 600; }}
    .glifo {{ font-size: 17px; }}
    button {{ background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: 13px;
              padding: 9px 14px; transition: background 150ms; }}
    button:hover {{ background: rgba(255,255,255,0.13); }}
    button:disabled {{ opacity: .35; }}
    button:focus {{ border-color: {rgba(v, .6)}; }}
    button.si {{ background: {rgba(fuerte, .85)}; border-color: {rgba(v, .9)}; }}
    button.si label {{ font-weight: 600; color: #fff; }}
    .lado button {{ background: transparent; border-color: transparent; padding: 6px 12px; }}
    .grupo {{ color: {rgba(m(v, t, .35))}; font-size: 10.5px; font-weight: bold; letter-spacing: 2px; }}
    .raya {{ background: {rgba(t, .18)}; min-height: 1px; }}
    .lado button:hover {{ background: rgba(255,255,255,0.08); }}
    .lado button.si {{ background: {rgba(fuerte, .85)}; border-color: {rgba(v, .8)}; }}
    button.junto {{ padding: 9px 4px; }}
    button.redondo {{ border-radius: 20px; min-width: 34px; min-height: 34px; padding: 0; }}
    .tarjeta {{ background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.08); border-radius: 16px; padding: 12px 16px; }}
    scale {{ padding: 8px 4px; }}
    scale trough {{ background: rgba(255,255,255,0.16); border: none; border-radius: 6px; min-height: 6px; }}
    scale highlight {{ background-image: linear-gradient(90deg, {rgba(v)}, {rgba(o)}); border: none; border-radius: 6px; min-height: 6px; }}
    scale slider {{ background: #fff; border: none; border-radius: 10px; min-width: 16px; min-height: 16px; margin: -6px; }}
    scale.mudo highlight {{ background-image: none; background: rgba(255,255,255,0.25); }}
    .nombre {{ font-size: 23px; font-weight: bold; color: #fff; }}
    .sobre {{ color: rgba(255,255,255,0.80); font-size: 12px; }}
    .hora {{ font-size: 34px; font-weight: bold; color: {rgba(m(v, t, .25))}; }}
    .azulejo {{ padding: 8px 6px; border-radius: 16px; }}
    .azulejo .glifo {{ font-size: 22px; }}
    .azulejo.si .tenue {{ color: rgba(255,255,255,0.80); font-weight: normal; }}
    progressbar trough {{ background: rgba(255,255,255,0.14); border: none; border-radius: 5px; min-height: 7px; min-width: 40px; }}
    progressbar progress {{ background-image: linear-gradient(90deg, {rgba(v)}, {rgba(o)}); border: none; border-radius: 5px; min-height: 7px; min-width: 7px; }}
    undershoot, overshoot {{ background: none; border: none; }}
    scrollbar {{ background: transparent; border: none; }}
    scrollbar slider {{ background: rgba(255,255,255,0.22); border: none; border-radius: 6px; min-width: 5px; }}
    """.encode()


def clase(w, *nombres):
    for n in nombres:
        w.get_style_context().add_class(n)
    return w


def marcar(w, si):
    (w.get_style_context().add_class if si else w.get_style_context().remove_class)("si")


def texto(t, *clases, x=0.0):
    return clase(Gtk.Label(label=t, xalign=x, ellipsize=Pango.EllipsizeMode.END), *clases)


def fila(*cosas, sep=10, **k):
    c = Gtk.Box(spacing=sep, **k)
    for w in cosas:
        c.pack_start(w, False, False, 0)
    return c


def columna(*cosas, sep=10, **k):
    c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=sep, **k)
    for w in cosas:
        c.pack_start(w, False, False, 0)
    return c


def con_icono(t):
    """'glifo  nombre' -> icono grande y texto, centrados y con el mismo aire en todo el panel."""
    glifo, sep, nombre = t.partition("  ")
    return fila(texto(glifo, "glifo"), texto(nombre), sep=9, halign=Gtk.Align.CENTER) if sep else texto(t, x=0.5)


def boton(hijo, accion, *clases):
    b = clase(Gtk.Button(), *clases)
    b.add(hijo if isinstance(hijo, Gtk.Widget) else con_icono(hijo))
    b.connect("clicked", lambda *_: accion())
    return b


def deslizador(valor, minimo, maximo, cambio):
    s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimo, maximo, 1)
    s.set_draw_value(False)
    s.set_value(valor)
    s.connect("value-changed", lambda s: cambio(round(s.get_value())))
    # la rueda es para bajar por la pagina, no para cambiar valores sin querer
    s.connect("scroll-event", lambda s, _e: s.stop_emission_by_name("scroll-event"))
    return s


# ---------------- Hyprland ----------------
def opcion(clave):
    d = json.loads(subprocess.check_output(["hyprctl", "getoption", clave, "-j"], timeout=3))
    for k in ("int", "float", "bool"):
        if k in d:
            return d[k]
    if "str" in d:
        return d["str"]
    return int(str(next(d[k] for k in ("custom", "css") if k in d)).split()[0])


def lua(valores):
    """{'a:b:c': 1} -> hl.config({ a = { b = { c = 1 } } })"""
    arbol = {}
    for clave, v in valores.items():
        *camino, hoja = clave.split(":")
        nodo = arbol
        for c in camino:
            nodo = nodo.setdefault(c, {})
        nodo[hoja] = v

    def escribir(n):
        if isinstance(n, dict):
            return "{ " + ", ".join(f"{k} = {escribir(v)}" for k, v in n.items()) + " }"
        return str(n).lower() if isinstance(n, bool) else json.dumps(n) if isinstance(n, str) else f"{n:g}"
    return f"hl.config({escribir(arbol)})"


def lanzar(*orden):
    subprocess.Popen([str(x) for x in orden], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def salida(*orden):
    try:
        return subprocess.run([str(x) for x in orden], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------------- Equipo ----------------
PERFILES = {"performance": ("󰓅", tr("Rendimiento")), "balanced": ("", tr("Equilibrado")), "power-saver": ("󰌪", tr("Ahorro"))}


# hypridle sigue vivo, porque tambien es quien bloquea cuando se pide; solo se le avisa de que no cuente el tiempo
DESPIERTO = "^systemd-inhibit --what=idle --who=no-dormir"


def leer(ruta, si_no=""):
    try:
        return Path(ruta).read_text().strip()
    except OSError:
        return si_no


def sistema():
    d = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', leer("/etc/os-release"), re.M))
    return d.get("PRETTY_NAME", platform.system())


def procesador():
    m = re.search(r"^model name\s*: (.+)$", leer("/proc/cpuinfo"), re.M)
    return re.sub(r"\((R|TM)\)|\d+th Gen |CPU|Processor|@.*", "", m[1]).strip() if m else platform.machine()


def encendido():
    s = int(float(leer("/proc/uptime", "0").split()[0]))
    d, h, m = s // 86400, s // 3600 % 24, s // 60 % 60
    return " ".join(x for x in (f"{d} d" if d else "", f"{h} h" if h else "", f"{m} min") if x)


def medidas(antes):
    """Uso en % y detalle de cada cosa; antes guarda la lectura anterior de la CPU."""
    n = [int(x) for x in leer("/proc/stat").split("\n")[0].split()[1:9]]
    total, libre = sum(n), n[3] + n[4]
    dt, dl = total - antes.get("t", 0), libre - antes.get("l", 0)
    cpu = 100 * (1 - dl / dt) if dt else 0
    antes.update(t=total, l=libre)
    mem = {k: int(v) / 1048576 for k, v in re.findall(r"^(\w+):\s+(\d+)", leer("/proc/meminfo"), re.M)}
    usada = mem["MemTotal"] - mem["MemAvailable"]
    disco = shutil.disk_usage("/")
    r = {"cpu": (cpu, f"{cpu:.0f} %"), "ram": (100 * usada / mem["MemTotal"], tr("{:.1f} de {:.0f} GB").format(usada, mem['MemTotal']).replace(".", "," if ES else ".")),
         "disco": (100 * disco.used / disco.total, tr("{:.0f} GB libres").format(disco.free / 1e9))}
    bat = next(iter(sorted(Path("/sys/class/power_supply").glob("BAT*"))), None)
    if bat:
        p = int(leer(bat / "capacity", "0") or 0)
        r["bateria"] = (p, f"{p} %" + (" 󰉁" if leer(bat / "status") == "Charging" else ""))
    return r


def estado_rapido():
    """Como esta cada boton de Inicio: {clave: (encendido, detalle)}; falta el que el equipo no tenga."""
    r = {}
    wifi = salida("nmcli", "radio", "wifi")
    if wifi and "wifi" in salida("nmcli", "-t", "-f", "TYPE", "device").split("\n"):
        redes = [l.rsplit(":", 1)[0] for l in salida("nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active").split("\n")
                 if l.endswith(":802-11-wireless")]
        r["wifi"] = (wifi == "enabled", tr("Apagado") if wifi != "enabled" else redes[0].replace("\\:", ":") if redes else tr("Sin conectar"))
    if list(Path("/sys/class/bluetooth").glob("hci*")):
        si = "Powered: yes" in salida("bluetoothctl", "show")
        n = len(re.findall(r"^Device ", salida("bluetoothctl", "devices", "Connected"), re.M)) if si else 0
        r["bluetooth"] = (si, tr("Apagado") if not si else tr("Encendido") if not n else tr("1 conectado") if n == 1 else tr("{} conectados").format(n))
    callado = salida("swaync-client", "-D", "-sw") == "true"
    r["molestar"] = (callado, tr("Sin avisos") if callado else tr("Con avisos"))
    noche = bool(salida("pgrep", "-x", "hyprsunset"))
    r["noche"] = (noche, tr("Encendida") if noche else tr("Apagada"))
    if shutil.which("hypridle"):
        quieto = bool(salida("pgrep", "-x", "hypridle")) and not salida("pgrep", "-f", DESPIERTO)
        r["despierto"] = (not quieto, tr("Se bloquea solo") if quieto else tr("No se bloquea"))
    if LucesJuego.hay():
        juego = LucesJuego.MARCA.exists()
        r["juego"] = (juego, tr("Teclas de juego") if juego else tr("Normales"))
    perfil = salida("powerprofilesctl", "get")
    if perfil in PERFILES:
        r["energia"] = (perfil == "performance", PERFILES[perfil][1])
        r["perfil"] = perfil
    return r


# ---------------- Efectos del fondo ----------------
def con_efecto(origen, efecto):
    """Guarda una copia del fondo con el efecto; el original no se toca."""
    from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps
    destino = EFECTOS_DIR / f"{origen.stem}.{efecto}.jpg"
    with Image.open(origen) as i:
        i = i.convert("RGB")
    i.thumbnail((3840, 3840))
    if efecto == "gris":
        i = ImageOps.grayscale(i).convert("RGB")
    elif efecto == "vivo":
        i = ImageEnhance.Contrast(ImageEnhance.Color(i).enhance(1.6)).enhance(1.08)
    elif efecto == "oscuro":
        i = ImageEnhance.Brightness(i).enhance(.55)
    elif efecto == "suave":
        i = i.filter(ImageFilter.GaussianBlur(max(i.size) / 160))
    elif efecto == "sepia":
        i = ImageOps.colorize(ImageOps.grayscale(i), "#1c1008", "#f6e3c0", mid="#9a7148")
    elif efecto == "vineta":
        luz = ImageOps.invert(Image.radial_gradient("L")).point(lambda v: min(255, int(v * 1.9))).resize(i.size)
        i = ImageChops.multiply(i, Image.merge("RGB", (luz,) * 3))
    elif efecto == "neon":
        i = ImageOps.colorize(ImageOps.grayscale(i), "#0a0520", "#8ff3ff", mid="#c0309a", midpoint=120)
    EFECTOS_DIR.mkdir(parents=True, exist_ok=True)
    i.save(destino, quality=93)
    return destino


def origen_de(ruta):
    """(original, efecto) de un fondo, sea ya una copia con efecto o no."""
    try:
        o, e = json.loads((EFECTOS_DIR / "origen.json").read_text())[str(ruta)]
        return Path(o), e
    except (OSError, ValueError, KeyError):
        return Path(ruta), "original"


def anotar_origen(copia, origen, efecto):
    f = EFECTOS_DIR / "origen.json"
    try:
        d = json.loads(f.read_text())
    except (OSError, ValueError):
        d = {}
    d[str(copia)] = [str(origen), efecto]
    f.write_text(json.dumps(d, indent=1))


# ---------------- Barra ----------------
def linea_modulo(nombre):
    """Visible:  "clock",      Oculto:  /*"clock"*/"",
    No basta con comentar la linea: si el comentario queda de ultimo, Waybar no entiende el archivo y se cierra."""
    n = '"' + re.escape(nombre) + '"'
    return re.compile(rf'^([ \t]*)(?:({n})|/\*({n})\*/"")(?=[ \t]*,)', re.M)


def modulo_visible(t, nombres):
    return any((m := linea_modulo(n).search(t)) and m[2] for n in nombres.split())


def cambiar_modulo(nombres, si):
    t = BARRA.read_text()
    for n in nombres.split():
        t = linea_modulo(n).sub(lambda m: m[1] + (m[2] or m[3] if si else f'/*{m[2] or m[3]}*/""'), t)
    BARRA.write_text(t)


def guardar_apariencia(**cambios):
    """Cambia iconos, letra o tema de los programas y lo deja escrito para los proximos inicios."""
    ajustes = Gio.Settings.new("org.gnome.desktop.interface")
    for clave, valor in cambios.items():
        ajustes.set_string(clave.replace("_", "-"), valor)
    Gio.Settings.sync()
    claves = ("color-scheme", "cursor-size", "cursor-theme", "document-font-name", "font-name", "gtk-theme", "icon-theme",
              "monospace-font-name", "scaling-factor", "text-scaling-factor", "toolbar-style")
    nuevo = APARIENCIA.with_suffix(".nuevo")
    nuevo.write_text("[/]\n" + "".join(f"{c}={ajustes.get_value(c).print_(True)}\n" for c in claves))
    nuevo.replace(APARIENCIA)


def leer_tema():
    try:
        t = TEMA.read_text().split("\n")
        return t[0] or "auto", t[1] or "0"
    except (OSError, IndexError):
        return "auto", "0"


class App(Gtk.Application):
    panel = None

    def do_activate(self):
        if self.panel:
            return self.quit()
        self.css = Gtk.CssProvider()
        self.css.load_from_data(estilo())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        # al cambiar los colores del escritorio, el panel tambien se repinta
        self.vigia = Gio.File.new_for_path(str(Fondos.COLORES)).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.vigia.connect("changed", lambda *_: GLib.timeout_add(150, self.recolorear))
        try:
            self.valores = json.loads(AJUSTES.read_text())
        except (OSError, ValueError):
            self.valores = {}
        self.espera, self.oir, self.tocado, self.pendiente = 0, None, 0, 0

        self.hojas = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=160)
        self.titulo, self.glifo = texto("", "grande"), texto("", "insignia", x=0.5)
        self.menu = {}
        lado = clase(columna(fila(texto("󰒓", "glifo"), texto(tr("Configuración"), "marca"), margin_start=10, margin_bottom=6), sep=2), "lado")
        lado.set_size_request(210, -1)
        grupos = (("", (("inicio", "󰋜", tr("Inicio"), self.hoja_inicio),)),
                  (tr("Apariencia"), (("colores", "󰏘", tr("Colores"), self.hoja_colores),
                                      ("ventanas", "󰂵", tr("Vidrio y ventanas"), self.hoja_ventanas),
                                      ("animaciones", "󰑮", tr("Animaciones"), self.hoja_animaciones))),
                  (tr("Tu espacio"), (("barra", "󰍜", tr("Barra"), self.hoja_barra),
                                      ("escritorio", "󰇄", tr("Escritorio"), self.hoja_escritorio),
                                      ("pantalla", "󰍹", tr("Pantalla"), self.hoja_pantalla))),
                  (tr("Audio"), (("sonido", "󰕾", tr("Sonido"), self.hoja_sonido),
                                 ("ecualizador", "󰺢", tr("Ecualizador"), self.hoja_ecualizador))),
                  (tr("Equipo"), (("herramientas", "󰦬", tr("Herramientas"), self.hoja_herramientas),
                                  ("sistema", "󰌽", tr("Sistema"), self.hoja_sistema))))
        for grupo, clave, glifo, nombre, hacer in ((g if n == 0 else "", *s) for g, secciones in grupos for n, s in enumerate(secciones)):
            if grupo:
                titulo = fila(clase(Gtk.Label(label=grupo.upper()), "grupo"), margin_start=12, margin_end=8, margin_top=8, margin_bottom=2)
                titulo.pack_start(clase(Gtk.Box(valign=Gtk.Align.CENTER), "raya"), True, True, 0)
                lado.pack_start(titulo, False, False, 0)
            rollo = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            rollo.add(hacer())
            self.hojas.add_named(rollo, clave)
            b = boton(fila(texto(glifo, "glifo"), texto(nombre)), lambda c=clave: self.abrir(c))
            self.menu[clave] = (b, f"{glifo}  {nombre}")
            lado.pack_start(b, False, False, 0)
        lado.pack_end(texto(tr("󰄛  hecho en casa"), "tenue", x=0.5), False, False, 0)

        cerrar = boton("✕", self.quit, "redondo")
        arriba = Gtk.Box()
        arriba.set_spacing(14)
        arriba.pack_start(self.glifo, False, False, 0)
        arriba.pack_start(self.titulo, True, True, 0)
        arriba.pack_end(cerrar, False, False, 0)
        apagar = boton(texto("󰐥", "glifo", x=0.5), lambda: self.abrir_y_cerrar(HYPR / "scripts/Wlogout.sh"), "redondo")
        apagar.set_tooltip_text(tr("Apagar, reiniciar o salir"))
        arriba.pack_end(apagar, False, False, 0)
        bloquear = boton(texto("󰌾", "glifo", x=0.5), lambda: self.abrir_y_cerrar(HYPR / "scripts/LockScreen.sh"), "redondo")
        bloquear.set_tooltip_text(tr("Bloquear la pantalla"))
        arriba.pack_end(bloquear, False, False, 0)
        derecha = columna(arriba, sep=14)
        derecha.pack_start(self.hojas, True, True, 0)
        self.panel = clase(Gtk.Box(spacing=20), "panel")
        self.panel.set_size_request(920, 700)
        self.panel.pack_start(lado, False, False, 0)
        self.panel.pack_start(derecha, True, True, 0)
        self.ventana()
        self.abrir(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in self.menu else "inicio")

    def do_shutdown(self):
        if getattr(self, "oir", None):
            self.oir.force_exit()
        if getattr(self, "espera", 0):
            self.guardar_ventanas()
        if getattr(self, "espera_barra", 0):
            self.recargar_barra()
        if getattr(self, "espera_reparto", 0):
            self.aplicar_reparto()
        for i in list(getattr(self, "espera_tinta", {})):
            self.aplicar_tinta(i)
        if getattr(self, "eq_espera", 0):
            Ecualizador.guardar(self.eq_vivo, self.bandas)
            if self.eq_vivo:
                Ecualizador.aplicar(self.bandas)
        Gtk.Application.do_shutdown(self)

    def ventana(self):
        mons = Fondos.hypr("monitors")
        mon = next((m for m in mons if m["focused"]), mons[0])
        v = Gtk.ApplicationWindow(application=self, title=tr("Configuración"))
        v.set_app_paintable(True)
        v.set_visual(v.get_screen().get_rgba_visual() or v.get_visual())
        Layer.init_for_window(v)
        Layer.set_namespace(v, "ajustes")
        Layer.set_layer(v, Layer.Layer.TOP)
        Layer.set_exclusive_zone(v, -1)
        Layer.set_monitor(v, Gdk.Display.get_default().get_monitor_at_point(mon["x"] + 5, mon["y"] + 5))
        for lado in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(v, lado, True)
        Layer.set_keyboard_mode(v, Layer.KeyboardMode.EXCLUSIVE)
        marco = Gtk.EventBox(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        marco.connect("button-press-event", lambda *_: True)
        marco.add(self.panel)
        velo = clase(Gtk.EventBox(), "velo")
        velo.connect("button-press-event", lambda *_: self.quit())
        velo.add(marco)
        v.add(velo)
        v.connect("key-press-event", lambda _v, e: e.keyval == Gdk.KEY_Escape and (self.quit() or True))
        v.show_all()

    def abrir(self, clave):
        self.hojas.set_visible_child_name(clave)
        glifo, nombre = self.menu[clave][1].split("  ", 1)
        self.glifo.set_text(glifo)
        self.titulo.set_text(nombre)
        for c, (b, _) in self.menu.items():
            marcar(b, c == clave)
        if clave == "sonido":
            self.pintar_sonido()
        if clave == "inicio":
            self.latido()

    def recolorear(self):
        self.css.load_from_data(estilo())
        self.cargar_portada()
        return False

    # ---------------- Inicio ----------------
    def hoja_inicio(self):
        self.late, self.cpu_antes, self.manual, self.foto_fondo, self.caratula_de = 0, {}, {}, None, None
        self.rapido, self.leyendo = {}, False
        hoja = columna(sep=12, margin_end=8)

        # quien eres y en que equipo, sobre el fondo de pantalla
        nombre = (re.search(rf"^{re.escape(getpass.getuser())}:(?:[^:]*:){{3}}([^:,]+)", leer("/etc/passwd"), re.M) or [0, getpass.getuser()])[1]
        self.l_encendido = texto("", "sobre")
        version = re.search(r"Hyprland (\S+)", salida("hyprctl", "version"))
        datos = columna(texto(nombre, "nombre"), texto(f"{getpass.getuser()}@{platform.node()}", "sobre"), self.l_encendido,
                        texto(f"󰣭  {sistema()}" if "Mint" in sistema() else f"󰌽  {sistema()}", "sobre"),
                        texto(f"󰖲  Hyprland {version[1] if version else ''}", "sobre"),
                        texto(f"󰻠  {procesador()}", "sobre"), sep=3, valign=Gtk.Align.CENTER, margin_start=172)
        try:
            self.cara = GdkPixbuf.Pixbuf.new_from_file(str(Path.home() / ".face"))
        except GLib.Error:
            self.cara = None
        self.inicial = nombre[:1].upper()
        self.portada = Gtk.DrawingArea(height_request=178)
        self.portada.connect("draw", self.dibujar_portada)
        encima = Gtk.Overlay()
        encima.add(self.portada)
        encima.add_overlay(datos)
        hoja.pack_start(encima, False, False, 0)
        self.cargar_portada()

        # a la izquierda musica, hora y equipo; a la derecha los botones rapidos
        self.caratula, self.l_cancion, self.l_artista = Gtk.Image(), texto(""), texto("", "tenue")
        self.b_musica = {}
        for metodo, glifo in (("Previous", "󰒮"), ("PlayPause", "󰐊"), ("Next", "󰒭")):
            self.b_musica[metodo] = boton(texto(glifo, "glifo", x=0.5), lambda m=metodo: self.mandar_musica(m), "redondo")
        musica = clase(Gtk.Box(spacing=12), "tarjeta")
        musica.pack_start(self.caratula, False, False, 0)
        musica.pack_start(columna(self.l_cancion, self.l_artista, sep=2, valign=Gtk.Align.CENTER), True, True, 0)
        self.mandos = fila(*self.b_musica.values(), sep=6, valign=Gtk.Align.CENTER)
        musica.pack_end(self.mandos, False, False, 0)
        musica.set_size_request(-1, 90)

        self.l_hora, self.l_dia, self.l_clima = texto("", "hora"), texto(""), texto("", "tenue")
        hora = boton(fila(self.l_hora, columna(self.l_dia, self.l_clima, sep=2, valign=Gtk.Align.CENTER), sep=16),
                     lambda: self.abrir_y_cerrar(HYPR / "UserScripts/Horas.py"), "tarjeta")
        hora.set_tooltip_text(tr("Ver las horas del mundo"))

        self.medidor = {}
        equipo = clase(Gtk.Grid(row_spacing=4, column_spacing=12, row_homogeneous=True), "tarjeta")
        for i, (clave, glifo, n) in enumerate((("cpu", "󰻠", tr("Procesador")), ("ram", "󰍛", tr("Memoria")), ("disco", "󰋊", tr("Disco")), ("bateria", "󰁹", tr("Batería")))):
            if clave == "bateria" and clave not in medidas({}):
                continue
            barra, cifra = Gtk.ProgressBar(valign=Gtk.Align.CENTER, hexpand=True), texto("", "tenue", x=1.0)
            cifra.set_size_request(96, -1)
            for x, w in enumerate((texto(glifo, "glifo"), texto(n), barra, cifra)):
                w.set_vexpand(True)
                equipo.attach(w, x, i, 1, 1)
            self.medidor[clave] = (barra, cifra)

        izquierda = columna(musica, hora, sep=12)
        izquierda.pack_start(equipo, True, True, 0)
        izquierda.set_size_request(396, -1)
        izquierda.set_hexpand(False)         # si no, las barras la descentran

        self.azulejo = {}
        malla = Gtk.Grid(row_spacing=12, column_spacing=12, column_homogeneous=True, row_homogeneous=True)
        hay = estado_rapido()
        botones = [x for x in (("wifi", "󰖩", "Wifi"), ("bluetooth", "󰂯", "Bluetooth"), ("despierto", "󰅶", tr("No dormir")), ("noche", "󰖔", tr("Luz nocturna")),
                               ("molestar", "󰂛", tr("No molestar")), ("energia", "󰓅", tr("Energía")), ("juego", "󰊴", tr("Luces de juego"))) if x[0] in hay]
        for i, (clave, glifo, n) in enumerate(botones):
            g, detalle = texto(glifo, "glifo", x=0.5), texto("", "tenue", x=0.5)
            detalle.set_max_width_chars(13)
            b = boton(columna(g, texto(n, x=0.5), detalle, sep=1, valign=Gtk.Align.CENTER), lambda c=clave: self.tocar_azulejo(c), "azulejo")
            self.azulejo[clave] = (b, g, detalle)
            malla.attach(b, i % 2, i // 2, 2 if i == len(botones) - 1 and i % 2 == 0 else 1, 1)     # el ultimo impar, a lo ancho
        abajo = Gtk.Box(spacing=12)
        abajo.pack_start(izquierda, False, False, 0)
        abajo.pack_start(malla, True, True, 0)
        hoja.pack_start(abajo, True, True, 0)

        self.pintar_rapido(hay)
        self.pintar_musica()
        Musica.vigilar(self.pintar_musica)
        threading.Thread(target=self.leer_clima, daemon=True).start()
        return hoja

    def cargar_portada(self):
        def cargar():
            try:
                mons = Fondos.hypr("monitors")
                mon = next((m["name"] for m in mons if m["focused"]), "")
                Fondos.MINIATURAS.mkdir(parents=True, exist_ok=True)
                ruta = Fondos.miniatura(Path(Fondos.actuales()[mon]))
            except Exception:                # un video u otro programa de fondos: queda el degradado
                return
            GLib.idle_add(listo, ruta)

        def listo(ruta):
            self.foto_fondo = GdkPixbuf.Pixbuf.new_from_file(ruta)
            self.portada.queue_draw()
            return False
        threading.Thread(target=cargar, daemon=True).start()

    def dibujar_portada(self, a, c):
        w, h, p = a.get_allocated_width(), a.get_allocated_height(), Fondos.paleta()
        Fondos.redondo(c, .5, .5, w - 1, h - 1, 18)
        c.save()
        c.clip_preserve()
        g = cairo.LinearGradient(0, 0, w, h)
        g.add_color_stop_rgb(0, *Fondos.mezcla(p["vivo"], p["base"], .6))
        g.add_color_stop_rgb(1, *Fondos.mezcla(p["otro"], p["base"], .6))
        c.set_source(g)
        c.fill()
        f = self.foto_fondo
        if f:
            k = max(w / f.get_width(), h / f.get_height())
            c.save()
            c.translate((w - f.get_width() * k) / 2, (h - f.get_height() * k) / 2)
            c.scale(k, k)
            Gdk.cairo_set_source_pixbuf(c, f, 0, 0)
            c.paint()
            c.restore()
        g = cairo.LinearGradient(0, 0, w, 0)         # oscuro detras de las letras
        for x, k in ((0, .78), (.55, .58), (1, .08)):
            g.add_color_stop_rgba(x, *Fondos.mezcla(p["base"], (0, 0, 0), .4), k)
        c.set_source(g)
        c.paint()
        c.restore()
        Fondos.redondo(c, .5, .5, w - 1, h - 1, 18)
        c.set_source_rgba(1, 1, 1, .14)
        c.set_line_width(1)
        c.stroke()
        r, x, y = 58, 90, h / 2
        c.arc(x, y, r, 0, 6.2832)
        c.set_source_rgba(*Fondos.mezcla(p["vivo"], p["base"], .7), .75)      # por si la foto es transparente
        c.fill_preserve()
        if self.cara:
            k = 2 * r / min(self.cara.get_width(), self.cara.get_height())
            c.save()
            c.clip()
            c.translate(x - self.cara.get_width() * k / 2, y - self.cara.get_height() * k / 2)
            c.scale(k, k)
            Gdk.cairo_set_source_pixbuf(c, self.cara, 0, 0)
            c.paint()
            c.restore()
        else:
            c.set_source_rgb(*Fondos.mezcla(p["vivo"], p["base"], .45))
            c.fill()
            c.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            c.set_font_size(52)
            e = c.text_extents(self.inicial)
            c.move_to(x - e.width / 2 - e.x_bearing, y - e.height / 2 - e.y_bearing)
            c.set_source_rgb(1, 1, 1)
            c.show_text(self.inicial)
        g = cairo.LinearGradient(x - r, y - r, x + r, y + r)
        g.add_color_stop_rgb(0, *p["vivo"])
        g.add_color_stop_rgb(1, *p["otro"])
        c.new_sub_path()
        c.arc(x, y, r + 1, 0, 6.2832)
        c.set_source(g)
        c.set_line_width(3)
        c.stroke()

    def latido(self):
        """Cada 2 segundos, solo mientras se ve Inicio."""
        if self.late:
            GLib.source_remove(self.late)
            self.late = 0
        if self.hojas.get_visible_child_name() != "inicio":
            return False
        self.l_encendido.set_text(tr("󰅐  Encendido hace {}").format(encendido()))
        ahora = GLib.DateTime.new_now_local()
        self.l_hora.set_text(ahora.format("%l:%M").strip())
        self.l_dia.set_text(Traduccion.fecha(datetime.now()))
        for clave, (n, detalle) in medidas(self.cpu_antes).items():
            barra, cifra = self.medidor[clave]
            barra.set_fraction(min(1, max(0, n / 100)))
            cifra.set_text(detalle)
        if not self.leyendo:
            self.leyendo = True
            threading.Thread(target=lambda: GLib.idle_add(self.pintar_rapido, estado_rapido()), daemon=True).start()
        self.late = GLib.timeout_add(2000, self.latido)
        return False

    def pintar_rapido(self, estado):
        self.leyendo = False
        for clave, (b, glifo, detalle) in self.azulejo.items():
            # recien pulsado: esperar a que el equipo termine de cambiar
            if clave not in estado or time.monotonic() < self.manual.get(clave, 0):
                continue
            si, t = estado[clave]
            self.rapido[clave] = si
            marcar(b, si)
            detalle.set_text(t)
            b.set_tooltip_text(t)
            if clave == "energia":
                self.perfil = estado["perfil"]
                glifo.set_text(PERFILES[self.perfil][0])
            if clave == "noche" and hasattr(self, "b_noche"):
                marcar(self.b_noche, si)
        return False

    def tocar_azulejo(self, clave):
        si = not self.rapido[clave]
        b, glifo, detalle = self.azulejo[clave]
        self.manual[clave] = time.monotonic() + (4 if clave in ("wifi", "bluetooth") else 1.5)
        if clave == "energia":
            orden = list(PERFILES)
            self.perfil = orden[(orden.index(self.perfil) + 1) % len(orden)]
            si = self.perfil == "performance"
            glifo.set_text(PERFILES[self.perfil][0])
            detalle.set_text(PERFILES[self.perfil][1])
            lanzar("powerprofilesctl", "set", self.perfil)
        else:
            detalle.set_text(tr("Encendiendo…") if si and clave in ("wifi", "bluetooth") else tr("Activado") if si else tr("Apagado"))
        self.rapido[clave] = si
        marcar(b, si)
        if clave == "wifi":
            lanzar("nmcli", "radio", "wifi", "on" if si else "off")
        elif clave == "bluetooth":
            lanzar("sh", "-c", "rfkill unblock bluetooth; bluetoothctl power on" if si else "bluetoothctl power off")
        elif clave == "molestar":
            lanzar("swaync-client", "-dn" if si else "-df", "-sw")
        elif clave == "noche":
            marcar(self.b_noche, si)
            lanzar(HYPR / "scripts/Hyprsunset.sh", "toggle")
        elif clave == "juego":
            lanzar(LucesJuego.__file__, "juego" if si else "normal")
        elif clave == "despierto":
            if si:
                lanzar(*DESPIERTO[1:].split(), "--why=Panel de configuracion", "sleep", "infinity")
            else:
                lanzar("pkill", "-f", DESPIERTO)
            if not salida("pgrep", "-x", "hypridle"):
                lanzar("hypridle")

    def leer_clima(self):
        try:
            t = json.loads(subprocess.run([HYPR / "UserScripts/Clima.py", "barra"], capture_output=True, text=True, timeout=15).stdout)["text"]
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            return
        t = re.sub(r"</span> <span", "</span>  <span", t.replace("<span ", "<span size='large' ", 1))
        GLib.idle_add(lambda: self.l_clima.set_markup(t) and False)

    def mandar_musica(self, metodo):
        if self.suena:
            Musica.mandar(self.suena["bus"], metodo)

    def pintar_musica(self):
        p = self.suena = next(iter(Musica.reproductores()), None)
        self.l_cancion.set_text(p["titulo"] if p else tr("Nada está sonando"))
        self.l_artista.set_text((p["artista"] or p["app"]) if p else tr("Pon algo, que la música es vida"))
        self.mandos.set_no_show_all(not p)
        self.mandos.set_visible(bool(p))
        if p:
            self.b_musica["PlayPause"].get_child().set_text("󰏤" if p["suena"] else "󰐊")
            self.b_musica["Previous"].set_sensitive(p["ant"])
            self.b_musica["Next"].set_sensitive(p["sig"])
        url = p["arte"] if p else ""
        if url == self.caratula_de:
            return
        self.caratula_de = url
        self.caratula.set_from_icon_name("audio-x-generic-symbolic", Gtk.IconSize.DND)
        self.caratula.set_pixel_size(34)
        self.caratula.set_size_request(64, 64)

        def listo(f, res):
            try:
                datos = Musica.miniatura(f.load_contents_finish(res)[1])
                carga = GdkPixbuf.PixbufLoader()
                carga.write(datos)
                carga.close()
            except (GLib.Error, OSError, ValueError):
                return
            if url == self.caratula_de:
                self.caratula.set_from_pixbuf(carga.get_pixbuf())
        if url:
            Gio.File.new_for_uri(url).load_contents_async(None, listo)

    # ---------------- Colores ----------------
    def hoja_colores(self):
        self.tema, self.paleta = leer_tema()
        self.b_tema, self.b_paleta = {}, {}
        hoja = columna(sep=12, margin_end=8)
        auto = fila(texto("󰸉", "glifo"), columna(texto(tr("Automáticos")), texto(tr("Salen del fondo de pantalla"), "tenue"), sep=0), sep=14)
        self.b_tema["auto"] = boton(auto, lambda: self.poner_tema("auto"))
        fondo = boton(tr("󰋩  Cambiar fondo"), self.abrir_fondos)
        linea = Gtk.Box(spacing=10)
        linea.pack_start(self.b_tema["auto"], True, True, 0)
        linea.pack_start(fondo, False, False, 0)
        hoja.pack_start(linea, False, False, 0)
        hoja.pack_start(texto(tr("Intensidad de los automáticos"), "seccion"), False, False, 0)
        tres = Gtk.Box(spacing=10, homogeneous=True)
        for clave, nombre in PALETAS:
            self.b_paleta[clave] = boton(nombre, lambda c=clave: self.poner_tema("auto", c))
            tres.pack_start(self.b_paleta[clave], True, True, 0)
        hoja.pack_start(tres, False, False, 0)
        hoja.pack_start(texto(tr("Temas fijos: no cambian aunque cambies el fondo"), "seccion"), False, False, 0)
        malla = Gtk.Grid(row_spacing=10, column_spacing=10, column_homogeneous=True)
        for i, (clave, nombre, colores) in enumerate(TEMAS):
            b = boton(fila(self.bolitas(colores.split()), texto(nombre), sep=12), lambda c=clave: self.poner_tema(c))
            self.b_tema[clave] = b
            malla.attach(b, i % 2, i // 2, 1, 1)
        hoja.pack_start(malla, False, False, 0)
        hoja.pack_start(texto(tr("Efecto del fondo en esta pantalla"), "seccion"), False, False, 0)
        mon = next((m["name"] for m in Fondos.hypr("monitors") if m["focused"]), "")
        self.pantalla, puesto = mon, Fondos.actuales().get(mon)
        self.b_efecto = {}
        hoja.pack_start(self.malla([(nombre, lambda e=clave: self.poner_efecto(e), self.b_efecto, clave)
                                    for clave, nombre in EFECTOS], 4), False, False, 0)
        self.fondo, efecto = origen_de(puesto) if puesto else (None, "")
        self.marcar_uno(self.b_efecto, efecto)
        self.marcar_tema()
        return hoja

    def malla(self, cosas, columnas):
        """[(texto, accion, donde, clave)] -> botones en cuadricula, apuntados en donde[clave]"""
        g = Gtk.Grid(row_spacing=10, column_spacing=10, column_homogeneous=True)
        for i, (nombre, accion, donde, clave) in enumerate(cosas):
            donde[clave] = boton(nombre, accion)
            g.attach(donde[clave], i % columnas, i // columnas, 1, 1)
        return g

    def marcar_uno(self, botones, elegido):
        for c, b in botones.items():
            marcar(b, c == elegido)

    def poner_efecto(self, efecto):
        if not self.fondo or not self.fondo.is_file():
            return
        self.marcar_uno(self.b_efecto, efecto)

        def hacer():
            if efecto == "original":
                return self.fondo
            copia = con_efecto(self.fondo, efecto)
            anotar_origen(copia, self.fondo, efecto)
            return copia
        # en otro hilo, para que el panel no se congele
        threading.Thread(target=lambda: Fondos.poner(hacer(), [self.pantalla])).start()

    def bolitas(self, colores):
        a = Gtk.DrawingArea(width_request=18 * len(colores), height_request=26)

        def pintar(_a, c):
            for i, h in enumerate(colores):
                c.arc(9 + 18 * i, 13, 6.5, 0, 6.2832)
                c.set_source_rgb(*Fondos.color(h))
                c.fill_preserve()
                c.set_source_rgba(1, 1, 1, .35)
                c.set_line_width(1)
                c.stroke()
        a.connect("draw", pintar)
        return a

    def marcar_tema(self):
        for c, b in self.b_tema.items():
            marcar(b, c == self.tema)
        for c, b in self.b_paleta.items():
            marcar(b, self.tema == "auto" and c == self.paleta)

    def poner_tema(self, tema, paleta=None):
        if (tema, paleta or self.paleta) == (self.tema, self.paleta):
            return
        self.tema, self.paleta = tema, paleta or self.paleta
        TEMA.parent.mkdir(parents=True, exist_ok=True)
        TEMA.write_text(f"{self.tema}\n{self.paleta}\n")
        self.marcar_tema()
        # si se prueban varios seguidos, solo se aplica el ultimo
        if getattr(self, "espera_tema", 0):
            GLib.source_remove(self.espera_tema)
        self.espera_tema = GLib.timeout_add(350, self.aplicar_tema)

    def aplicar_tema(self):
        self.espera_tema = 0
        subprocess.Popen(["bash", "-c", '"$0/WallustSwww.sh"; sleep 1; "$0/Refresh.sh"', str(Fondos.GUIONES)],
                         start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return False

    def abrir_fondos(self):
        subprocess.Popen([str(Path(Fondos.__file__))], start_new_session=True)
        self.quit()

    # ---------------- Vidrio y ventanas ----------------
    def hoja_ventanas(self):
        self.hoja_v = columna(sep=12, margin_end=8)
        self.pintar_ventanas()
        return self.hoja_v

    def pintar_ventanas(self):
        for h in self.hoja_v.get_children():
            h.destroy()
        tres = Gtk.Box(spacing=10, homogeneous=True)
        for clave, glifo, nombre in INTERRUPTORES:
            b = boton(f"{glifo}  {nombre}", lambda: None)
            marcar(b, bool(opcion(clave)))

            def alternar(b, clave=clave):
                si = not b.get_style_context().has_class("si")
                marcar(b, si)
                self.cambiar(clave, si)
            b.connect("clicked", alternar)
            tres.pack_start(b, True, True, 0)
        self.hoja_v.pack_start(tres, False, False, 0)
        acomodo = {}

        def acomodar(cual):
            self.marcar_uno(acomodo, cual)
            self.cambiar("general:layout", cual)
        self.hoja_v.pack_start(texto(tr("Cómo se acomodan"), "seccion"), False, False, 0)
        self.hoja_v.pack_start(self.malla([(tr("󰕰  Repartidas"), lambda: acomodar("dwindle"), acomodo, "dwindle"),
                                           (tr("󰕴  Una principal y las demás al lado"), lambda: acomodar("master"), acomodo, "master")], 2), False, False, 0)
        self.marcar_uno(acomodo, opcion("general:layout"))
        tarjeta = clase(columna(sep=2), "tarjeta")
        for clave, nombre, minimo, maximo, unidad in VENTANAS:
            v = opcion(clave)
            v = round(v * 100) if "opacity" in clave else round(v)
            cifra = texto(f"{v}{unidad}", "tenue", x=1.0)

            def mover(n, clave=clave, cifra=cifra, unidad=unidad):
                cifra.set_text(f"{n}{unidad}")
                self.cambiar(clave, n / 100 if "opacity" in clave else n)
            cab = Gtk.Box()
            cab.pack_start(texto(nombre), True, True, 0)
            cab.pack_end(cifra, False, False, 0)
            tarjeta.pack_start(cab, False, False, 0)
            tarjeta.pack_start(deslizador(v, minimo, maximo, mover), False, False, 0)
        self.hoja_v.pack_start(tarjeta, False, False, 0)
        self.hoja_v.pack_start(fila(boton(tr("󰦛  Dejar como estaba al principio"), self.restaurar)), False, False, 0)
        self.hoja_v.show_all()

    def cambiar(self, clave, valor):
        self.valores[clave] = valor
        if not self.espera:
            self.espera = GLib.timeout_add(90, self.guardar_ventanas)

    def guardar_ventanas(self):
        self.espera = 0
        orden = lua(self.valores)
        AJUSTES.write_text(json.dumps(self.valores, indent=1))
        AJUSTES_LUA.write_text("-- Lo escribe UserScripts/Ajustes.py (panel de configuracion)\n" + orden + "\n")
        subprocess.Popen(["hyprctl", "eval", orden], stdout=subprocess.DEVNULL)
        return False

    def restaurar(self):
        if self.espera:
            GLib.source_remove(self.espera)
            self.espera = 0
        self.valores = {}
        AJUSTES.unlink(missing_ok=True)
        AJUSTES_LUA.unlink(missing_ok=True)
        subprocess.run(["hyprctl", "reload"], stdout=subprocess.DEVNULL)
        GLib.timeout_add(400, lambda: self.pintar_ventanas() or False)

    # ---------------- Animaciones ----------------
    def hoja_animaciones(self):
        hoja = columna(texto(tr("Cómo entran, salen y se mueven las ventanas. Elige uno y abre algo para verlo."), "tenue"), sep=12, margin_end=8)
        estilos = {f.stem: f for f in sorted(ANIMACIONES.glob("*.conf")) if "Disable" not in f.name}
        ahora = ANIMACION.read_bytes() if ANIMACION.exists() else b""
        actual = next((n for n, f in estilos.items() if f.read_bytes() == ahora), "")
        if ahora and not actual:             # unas hechas a mano: se guardan para poder volver
            actual = "Mis animaciones"
            estilos[actual] = ANIMACIONES / "Mis animaciones.conf"
            estilos[actual].write_bytes(ahora)
        self.b_anim = {}

        def poner(nombre):
            shutil.copyfile(estilos[nombre], ANIMACION)
            self.marcar_uno(self.b_anim, nombre)
            if self.valores.get("animations:enabled") is False:
                self.valores.pop("animations:enabled")
                self.guardar_ventanas()
            subprocess.run(["hyprctl", "reload"], stdout=subprocess.DEVNULL)
            self.pintar_ventanas()

        def bonito(n):
            n = re.sub(r"^\d+-\s*", "", n).replace(" - ", " · ").replace("me-", "")
            n = {"default": "Normal", "default · v2": "Normal 2", "END-4": "End 4"}.get(n, n)
            n = n.replace("HYDE", "HyDE").replace("Vertical", "vertical").replace("-", " ")
            icono = next((i for k, i in ICONOS_ANIM if k in n), "󰜎")
            return f"{icono}  {tr(n)}"
        hoja.pack_start(self.malla([(bonito(n), lambda n=n: poner(n), self.b_anim, n) for n in estilos], 3), False, False, 0)
        self.marcar_uno(self.b_anim, actual)
        return hoja

    # ---------------- Barra ----------------
    def hoja_barra(self):
        hoja = columna(sep=12, margin_end=8)
        self.b_barra, self.espera_barra = {}, 0
        t = BARRA.read_text()
        self.lados, self.b_lado = Barras.leer(t), [{}, {}]
        try:
            movibles = len(self.lados) == 2 and bool(Barras.escribir(t, self.lados))
        except ValueError:                  # otra forma de barra, elegida en su menu
            movibles = False
        if movibles:
            self.plano = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
            self.plano.set_size_request(150, 88)
            self.plano.connect("draw", self.dibujar_plano)
            filas = columna(sep=8)
            for i, (titulo, _) in enumerate(MODULOS):
                filas.pack_start(texto(titulo, "seccion"), False, False, 0)
                filas.pack_start(self.malla([(nombre, lambda i=i, l=l: self.mover_barra(i, l), self.b_lado[i], l) for l, nombre in LADOS], 4), False, False, 0)
                self.marcar_uno(self.b_lado[i], self.lados[i])
                for b in self.b_lado[i].values():
                    clase(b, "junto")
            filas.pack_start(texto(tr("Si el sitio está ocupado, las dos barras se cambian."), "tenue"), False, False, 0)
            sitio = clase(Gtk.Box(spacing=18), "tarjeta")
            sitio.pack_start(self.plano, False, False, 0)
            sitio.pack_start(filas, True, True, 0)
            hoja.pack_start(sitio, False, False, 0)
        hoja.pack_start(texto(tr("Pulsa para mostrar u ocultar. Lo iluminado se ve."), "tenue"), False, False, 0)
        for titulo, modulos in MODULOS:
            hay = [(n, f"{glifo}  {nombre}") for n, glifo, nombre in modulos if linea_modulo(n.split()[0]).search(t)]
            hoja.pack_start(texto(titulo, "seccion"), False, False, 0)
            hoja.pack_start(self.malla([(nombre, lambda n=n: self.alternar_modulo(n), self.b_barra, n) for n, nombre in hay], 4), False, False, 0)
            for n, _ in hay:
                marcar(self.b_barra[n], modulo_visible(t, n))
        hoja.pack_start(fila(boton(tr("󰦛  Mostrar todo"), self.mostrar_todo)), False, False, 0)
        return hoja

    def mover_barra(self, cual, a):
        if self.lados[cual] == a:
            return
        self.lados = Barras.mover(cual, a)
        for botones, l in zip(self.b_lado, self.lados):
            self.marcar_uno(botones, l)
        self.plano.queue_draw()
        self.recargar_luego()

    def dibujar_plano(self, w, c):
        """La pantalla en pequeño, con cada barra de su color."""
        p = Fondos.paleta()
        an, al = w.get_allocated_width(), w.get_allocated_height()

        def caja(x, y, ancho, alto, r, color, a):
            c.new_sub_path()
            for cx, cy, g in ((x + ancho - r, y + r, -1), (x + ancho - r, y + alto - r, 0), (x + r, y + alto - r, 1), (x + r, y + r, 2)):
                c.arc(cx, cy, r, g * math.pi / 2, (g + 1) * math.pi / 2)
            c.close_path()
            c.set_source_rgba(*color, a)
            c.fill_preserve()
        caja(1, 1, an - 2, al - 2, 10, p["base"], .9)
        c.set_source_rgba(*p["vivo"], .5)
        c.set_line_width(1.5)
        c.stroke()
        acostadas = [l for l in self.lados if l in ("top", "bottom")]
        for l, color in zip(self.lados, (p["vivo"], p["otro"])):
            g, m = 9, 7
            if l in ("top", "bottom"):
                x, y, ancho, alto = m, m if l == "top" else al - m - g, an - 2 * m, g
            else:
                arr, aba = m + (g + 4) * ("top" in acostadas), m + (g + 4) * ("bottom" in acostadas)
                x, y, ancho, alto = m if l == "left" else an - m - g, arr, g, al - arr - aba
            caja(x, y, ancho, alto, 4, color, .95)
            c.new_path()

    def alternar_modulo(self, nombres, si=None):
        si = not modulo_visible(BARRA.read_text(), nombres) if si is None else si
        cambiar_modulo(nombres, si)
        marcar(self.b_barra[nombres], si)
        self.recargar_luego()

    def recargar_luego(self):
        if self.espera_barra:                # varios seguidos: la barra se rehace una sola vez
            GLib.source_remove(self.espera_barra)
        self.espera_barra = GLib.timeout_add(900, self.recargar_barra)

    def recargar_barra(self):
        self.espera_barra = 0
        lanzar("pkill", "-USR2", "-x", "waybar")
        return False

    def mostrar_todo(self):
        for n in self.b_barra:
            self.alternar_modulo(n, True)

    # ---------------- Escritorio ----------------
    def interruptor(self, glifo, nombre, detalle, encendido, accion):
        """Fila ancha con su interruptor; accion(si) al cambiar."""
        b = boton(fila(texto(glifo, "glifo"), columna(texto(nombre), texto(detalle, "tenue"), sep=0), sep=14), lambda: None)
        marcar(b, encendido)

        def alternar(*_):
            si = not b.get_style_context().has_class("si")
            marcar(b, si)
            accion(si)
        b.connect("clicked", alternar)
        return b

    def hoja_escritorio(self):
        try:
            ocultos = set(WIDGETS.read_text().split())
        except OSError:
            ocultos = set()

        def widget(nombre):
            def cambiar(si):
                (ocultos.discard if si else ocultos.add)(nombre)
                WIDGETS.write_text("\n".join(sorted(ocultos)) + "\n")
            return cambiar
        mascota = HYPR / "UserScripts/Mascota.sh"
        hoja = columna(
            self.interruptor("󰥔", tr("Reloj"), tr("La hora grande en el centro"), "reloj" not in ocultos, widget("reloj")),
            self.interruptor("󰓅", tr("Medidores"), tr("CPU, RAM, disco y batería"), "anillos" not in ocultos, widget("anillos")),
            self.interruptor("󰐊", tr("Fondos con movimiento"), tr("Lluvia y luces en los fondos marcados con ▶"), not FONDOS_QUIETOS.exists(), fondos_vivos),
            self.interruptor("󰄛", tr("Gatico suelto"), tr("Sale de la barra a perseguir el ratón"),
                             "activa" in salida(mascota, "estado"), lambda _si: lanzar(mascota, "alternar")),
            sep=12, margin_end=8)
        self.hoja_programas(hoja)
        return hoja

    def hoja_programas(self, hoja):
        """Iconos, letra y modo oscuro de los programas."""
        ajustes = Gio.Settings.new("org.gnome.desktop.interface")
        hoja.pack_start(texto(tr("Iconos"), "seccion"), False, False, 0)
        self.b_iconos, self.b_letra = {}, {}
        g, n = Gtk.Grid(row_spacing=10, column_spacing=10, column_homogeneous=True), 0
        for tema, nombre in ICONOS:
            dibujos = Gtk.IconTheme()
            dibujos.set_custom_theme(tema)
            carpeta = dibujos.lookup_icon("folder", 32, 0)
            if not carpeta or not dibujos.has_icon("google-drive"):        # sin instalar, o dejaria iconos rotos
                continue
            b = boton(fila(Gtk.Image.new_from_pixbuf(carpeta.load_icon().scale_simple(28, 28, GdkPixbuf.InterpType.BILINEAR)), texto(nombre), sep=10),
                      lambda t=tema: self.poner_iconos(t))
            self.b_iconos[tema] = b
            g.attach(b, n % 4, n // 4, 1, 1)
            n += 1
        hoja.pack_start(g, False, False, 0)
        self.marcar_uno(self.b_iconos, ajustes.get_string("icon-theme"))

        hoja.pack_start(texto(tr("Letra de los programas"), "seccion"), False, False, 0)
        hay = {f.get_name() for f in self.hojas.get_pango_context().list_families()}
        letra = Pango.FontDescription(ajustes.get_string("font-name"))
        self.letra, self.cuerpo = letra.get_family() or "Ubuntu", round(letra.get_size() / Pango.SCALE) or 10
        familias = [x for x in LETRAS if x in hay]
        if self.letra not in familias:
            familias.insert(0, self.letra)
        hoja.pack_start(self.malla([(x, lambda x=x: self.poner_letra(familia=x), self.b_letra, x) for x in familias[:4]], 4), False, False, 0)
        for x, b in self.b_letra.items():           # cada una escrita con su propia letra
            b.get_child().set_markup(f'<span font_family="{GLib.markup_escape_text(x)}">{GLib.markup_escape_text(x)}</span>')
        self.marcar_uno(self.b_letra, self.letra)
        hoja.pack_start(self.barra_valor("󰛖", self.cuerpo, 8, 16, " pt", lambda n: self.poner_letra(cuerpo=n)), False, False, 0)
        hoja.pack_start(self.interruptor("󰔎", tr("Modo oscuro"), tr("En los programas que lo siguen"),
                                         ajustes.get_string("color-scheme") == "prefer-dark", self.poner_oscuro), False, False, 0)

    def poner_iconos(self, tema):
        self.marcar_uno(self.b_iconos, tema)
        guardar_apariencia(icon_theme=tema)

    def poner_letra(self, familia=None, cuerpo=None):
        self.letra, self.cuerpo = familia or self.letra, cuerpo or self.cuerpo
        self.marcar_uno(self.b_letra, self.letra)
        guardar_apariencia(font_name=f"{self.letra} {self.cuerpo}")

    def poner_oscuro(self, si):
        tema = Gio.Settings.new("org.gnome.desktop.interface").get_string("gtk-theme")
        claro = tema.replace("-Dark", "")
        otro = re.sub(r"^(Mint-[LXY])", r"\1-Dark", claro) if si else claro          # Mint-Y-Aqua <-> Mint-Y-Dark-Aqua
        if not any((d / otro).is_dir() for d in (Path("/usr/share/themes"), Path.home() / ".themes")):
            otro = tema
        guardar_apariencia(color_scheme="prefer-dark" if si else "prefer-light", gtk_theme=otro)

    # ---------------- Pantalla ----------------
    # ---------------- Pantalla ----------------
    def hoja_escritorios(self, hoja):
        """Los dibujos de los escritorios, cuantos tiene cada pantalla y de que color."""
        mons = Escritorios.pantallas()
        marcas = Escritorios.nombres(mons)
        self.reparto, self.espera_reparto, self.f_reparto = [list(x) for x in Escritorios.completo(mons)], 0, []
        self.reparto_puesto = [list(x) for x in self.reparto]
        self.juego, self.b_juego = Escritorios.juego(), {}
        self.tintas, self.espera_tinta = Escritorios.colores(len(self.reparto)), {}
        self.l_total = texto("", "tenue", x=1.0)
        titulo = fila(texto(tr("Escritorios"), "seccion"))
        titulo.pack_end(self.l_total, False, False, 0)
        hoja.pack_start(titulo, False, False, 0)
        hoja.pack_start(self.malla([(f"{j[1] or chr(0xf03a0)}  {tr(j[0])}", lambda c=c: self.cambiar_juego(c), self.b_juego, c) for c, j in Escritorios.JUEGOS.items()], 5), False, False, 0)
        for b in self.b_juego.values():
            clase(b, "junto")
        self.marcar_uno(self.b_juego, self.juego)
        for i, (m, _) in enumerate(self.reparto):
            detalle, fantasmas, cifra = texto("", "tenue"), texto(""), texto("", "grande", x=.5)
            cifra.set_size_request(30, -1)
            menos, mas = (boton(g, lambda i=i, d=d: self.cambiar_reparto(i, d), "redondo") for g, d in (("−", -1), ("+", 1)))
            izq = columna(texto(marcas.get(m, m), "seccion"), detalle, sep=0, valign=Gtk.Align.CENTER)
            izq.set_size_request(118, -1)
            pintas = fila(*(self.pinta(c, lambda c=c, i=i: self.cambiar_tinta(i, c)) for c in Escritorios.COLORES), self.arcoiris(i), sep=7)
            f = clase(Gtk.Box(spacing=12), "tarjeta")
            f.pack_start(izq, False, False, 0)
            f.pack_start(columna(fantasmas, pintas, sep=7, valign=Gtk.Align.CENTER), True, True, 0)
            for w in (mas, cifra, menos):
                w.set_valign(Gtk.Align.CENTER)
                f.pack_end(w, False, False, 0)
            self.f_reparto.append((detalle, fantasmas, cifra, menos, mas, m in marcas))
            hoja.pack_start(f, False, False, 0)
        hoja.pack_start(texto(tr("Hasta 10 en total, uno por cada tecla: Super + número.") if len(self.reparto) == 1 else
                              tr("Hasta 10 en total. Si ya están todos, al sumar en una pantalla se le quita a otra."), "tenue"), False, False, 0)
        self.pintar_reparto()

    def pinta(self, color, accion):
        """Un circulo de color que se puede pulsar."""
        r, g, b = (int(color[k:k + 2], 16) / 255 for k in (0, 2, 4))

        def dibujar(_w, c):
            c.arc(9, 9, 8, 0, 2 * math.pi)
            c.set_source_rgb(r, g, b)
            c.fill()
        d = Gtk.DrawingArea()
        d.set_size_request(18, 18)
        d.connect("draw", dibujar)
        e = Gtk.EventBox(visible_window=False, valign=Gtk.Align.CENTER)
        e.add(d)
        e.connect("button-press-event", lambda *_: accion() or True)
        return e

    def arcoiris(self, i):
        """Todos los tonos en una barrita: se pulsa o se arrastra."""
        d = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
        d.set_size_request(120, 14)
        d.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)

        def dibujar(w, c):
            an, al = w.get_allocated_width(), w.get_allocated_height()
            g = cairo.LinearGradient(0, 0, an, 0)
            for k in range(13):
                g.add_color_stop_rgb(k / 12, *colorsys.hsv_to_rgb(k / 12, .62, 1))
            c.arc(al / 2, al / 2, al / 2, math.pi / 2, 3 * math.pi / 2)
            c.arc(an - al / 2, al / 2, al / 2, -math.pi / 2, math.pi / 2)
            c.set_source(g)
            c.fill()

        def elegir(w, e):
            tono = max(0, min(e.x / max(1, w.get_allocated_width()), 1))
            self.cambiar_tinta(i, "".join(f"{round(x * 255):02x}" for x in colorsys.hsv_to_rgb(tono, .62, 1)))
            return True
        d.connect("draw", dibujar)
        d.connect("button-press-event", elegir)
        d.connect("motion-notify-event", elegir)
        return d

    def cambiar_juego(self, cual):
        self.juego = cual
        self.marcar_uno(self.b_juego, cual)
        self.pintar_reparto()
        lanzar(Escritorios.__file__, "juego", cual)

    def cambiar_tinta(self, i, color):
        self.tintas[i] = color
        self.pintar_reparto()
        if i in self.espera_tinta:
            GLib.source_remove(self.espera_tinta[i])
        self.espera_tinta[i] = GLib.timeout_add(700, self.aplicar_tinta, i)

    def aplicar_tinta(self, i):
        self.espera_tinta.pop(i, None)
        lanzar(Escritorios.__file__, "color", i + 1, self.tintas[i])
        return False

    def pintar_reparto(self):
        total = sum(n for _, n in self.reparto)
        self.l_total.set_text(tr("{} en total").format(total))
        for i, ((detalle, fantasmas, cifra, menos, mas, conectada), (a, b)) in enumerate(zip(self.f_reparto, Escritorios.rangos(self.reparto).values())):
            detalle.set_text((tr("Del {} al {}").format(a, b) if b > a else tr("Solo el {}").format(a)) + ("" if conectada else " · " + tr("desconectada")))
            dibujo = Escritorios.JUEGOS[self.juego][2]
            fantasmas.set_markup(f'<span size="{"15pt" if dibujo else "12pt"}" letter_spacing="{11000 if dibujo else 0}" color="#{self.tintas[i]}">'
                                 f'{dibujo * (b - a + 1) if dibujo else "   ".join(map(str, range(a, b + 1)))}</span>')
            cifra.set_text(str(b - a + 1))
            menos.set_sensitive(b > a)
            mas.set_sensitive(total < Escritorios.MAXIMO or any(n > 1 for j, (_, n) in enumerate(self.reparto) if j != i))

    def cambiar_reparto(self, i, d):
        if d > 0 and sum(n for _, n in self.reparto) >= Escritorios.MAXIMO:
            max((x for j, x in enumerate(self.reparto) if j != i), key=lambda x: x[1])[1] -= 1
        self.reparto[i][1] += d
        self.pintar_reparto()
        if self.espera_reparto:             # varios clics seguidos: se aplica una sola vez
            GLib.source_remove(self.espera_reparto)
        self.espera_reparto = GLib.timeout_add(1200, self.aplicar_reparto)

    def aplicar_reparto(self):
        self.espera_reparto = 0
        if self.reparto != self.reparto_puesto:
            self.reparto_puesto = [list(x) for x in self.reparto]
            lanzar(Escritorios.__file__, *(n for _, n in self.reparto))
        return False

    def hoja_pantalla(self):
        hoja = columna(sep=12, margin_end=8)
        self.hoja_escritorios(hoja)
        luces = [l.split(",") for l in salida("brightnessctl", "-m", "-l", "-c", "backlight").split("\n") if l.count(",") >= 4]
        luz = next((l for l in luces if "nvidia" not in l[0]), None)
        if luz:
            hoja.pack_start(texto(tr("Brillo del portátil"), "seccion"), False, False, 0)
            hoja.pack_start(self.barra_valor("󰃠", int(luz[3].rstrip("%")), 5, 100, " %",
                                             lambda n: lanzar("brightnessctl", "-q", "-d", luz[0], "set", f"{n}%")), False, False, 0)
        guion = HYPR / "scripts/Hyprsunset.sh"
        encendida = bool(salida("pgrep", "-x", "hyprsunset"))
        hoja.pack_start(texto(tr("Luz nocturna"), "seccion"), False, False, 0)
        self.b_noche = self.interruptor("󰖔", tr("Luz nocturna"), tr("Colores cálidos para descansar la vista"), encendida,
                                        lambda _si: lanzar(guion, "toggle"))
        hoja.pack_start(self.b_noche, False, False, 0)
        try:
            grados = int(TEMPERATURA.read_text())
        except (OSError, ValueError):
            grados = 4500

        def temperatura(n):
            TEMPERATURA.write_text(f"{n * 100}\n")
            if salida("pgrep", "-x", "hyprsunset"):
                lanzar("hyprctl", "hyprsunset", "temperature", n * 100)
        hoja.pack_start(self.barra_valor("󰔏", grados // 100, 25, 60, "00 K", temperatura), False, False, 0)
        hoja.pack_start(texto(tr("Hacia la izquierda, más cálida. Se guarda para la próxima vez."), "tenue"), False, False, 0)
        monitores = shutil.which("nwg-displays") or shutil.which("nwg-displays", path=Path.home() / ".local/bin")
        if monitores:                       # es opcional: no viene en los repositorios de Mint
            hoja.pack_start(texto(tr("Monitores"), "seccion"), False, False, 0)
            hoja.pack_start(fila(boton(tr("󰍺  Posición y resolución"), lambda: self.abrir_y_cerrar(monitores))), False, False, 0)
        if LucesJuego.usb_conectado():
            hoja.pack_start(texto(tr("Teclado USB"), "seccion"), False, False, 0)
            self.l_grabado = texto(tr("Pon un efecto con las teclas del teclado y grábalo: será el del modo normal."), "tenue")
            hoja.pack_start(fila(boton(tr("󰆓  Grabar efecto actual"), self.grabar_luces)), False, False, 0)
            hoja.pack_start(self.l_grabado, False, False, 0)
        return hoja

    def grabar_luces(self):
        if LucesJuego.MARCA.exists():
            return self.l_grabado.set_text(tr("Apaga primero las luces de juego, en Inicio."))
        try:
            bien = not subprocess.run([LucesJuego.__file__, "grabar"], capture_output=True, timeout=4).returncode
        except (OSError, subprocess.SubprocessError):
            bien = False
        self.l_grabado.set_text(tr("󰄬  Grabado. Es el que vuelve al salir del modo juego.") if bien else tr("No se pudo leer el teclado. Desconéctalo, conéctalo y prueba otra vez."))

    def barra_valor(self, glifo, valor, minimo, maximo, unidad, accion):
        cifra = texto(f"{valor}{unidad}", "tenue", x=1.0)
        cifra.set_size_request(56, -1)
        espera = [0]

        def mover(n):
            cifra.set_text(f"{n}{unidad}")
            if espera[0]:
                GLib.source_remove(espera[0])

            def ya():
                espera[0] = 0
                accion(n)
                return False
            espera[0] = GLib.timeout_add(60, ya)
        f = clase(Gtk.Box(spacing=12), "tarjeta")
        f.pack_start(texto(glifo, "glifo"), False, False, 0)
        f.pack_start(deslizador(valor, minimo, maximo, mover), True, True, 0)
        f.pack_start(cifra, False, False, 0)
        return f

    # ---------------- Herramientas ----------------
    def abrir_y_cerrar(self, *orden):
        lanzar(*orden)
        self.quit()

    def hoja_herramientas(self):
        g, u = HYPR / "scripts", HYPR / "UserScripts"
        hoja = columna(self.interruptor("󰊴", tr("Modo juego"), tr("Sin efectos ni fondo, para que todo vaya más rápido"),
                                        salida(g / "GameMode.sh", "estado") == "si", lambda _si: lanzar(g / "GameMode.sh")), sep=12, margin_end=8)
        cosas = [("󰌌", tr("Buscar atajos"), "Super + Alt + K", g / "KeyBinds.sh"), ("󰋖", tr("Hoja de ayuda"), "Super + Alt + H", g / "KeyHints.sh"),
                 ("󰅍", tr("Portapapeles"), "Super + Alt + V", g / "ClipManager.sh"), ("󰃬", tr("Calculadora"), "Super + Alt + C", u / "RofiCalc.sh"),
                 ("󰞅", "Emojis", "Super + Alt + E", g / "RofiEmoji.sh"), ("󰑐", tr("Recargar la barra"), "Super + Alt + R", g / "Refresh.sh"),
                 ("󰌾", tr("Bloquear"), "Ctrl + Alt + L", g / "LockScreen.sh"), ("󰐥", tr("Apagar o salir"), "Ctrl + Alt + P", g / "Wlogout.sh")]
        malla = Gtk.Grid(row_spacing=10, column_spacing=10, column_homogeneous=True)
        for i, (glifo, nombre, atajo, guion) in enumerate(c for c in cosas if c[3].exists()):
            malla.attach(boton(fila(texto(glifo, "glifo"), columna(texto(nombre), texto(atajo, "tenue"), sep=0), sep=14),
                               lambda r=guion: self.abrir_y_cerrar(r)), i % 2, i // 2, 1, 1)
        hoja.pack_start(malla, False, False, 0)
        return hoja

    # ---------------- Sistema ----------------
    def poner_idioma(self, idioma):
        """Cambia el idioma de todo lo nuestro y vuelve a abrir el panel aqui mismo, ya traducido."""
        if idioma != Traduccion.IDIOMA:
            Traduccion.cambiar(idioma)
            self.abrir_y_cerrar("sh", "-c", 'sleep 0.4; exec "$0" sistema', Path(__file__).resolve())

    def cuadricula(self, cosas):
        """[(glifo, nombre, detalle, orden)] -> tarjetas de a dos; las que no esten instaladas no salen."""
        g = Gtk.Grid(row_spacing=10, column_spacing=10, column_homogeneous=True)
        for i, (glifo, nombre, detalle, orden) in enumerate(c for c in cosas if shutil.which(str(c[3][0]))):
            g.attach(boton(fila(texto(glifo, "glifo"), columna(texto(nombre), texto(detalle, "tenue"), sep=0), sep=14),
                           lambda o=orden: self.abrir_y_cerrar(*o)), i % 2, i // 2, 1, 1)
        return g

    def hoja_sistema(self):
        hoja = columna(texto(tr("Idioma de este escritorio"), "seccion"), sep=12, margin_end=8)
        self.b_idioma = {}
        hoja.pack_start(self.malla([("󰗊  Español", lambda: self.poner_idioma("es"), self.b_idioma, "es"),
                                    ("󰗊  English", lambda: self.poner_idioma("en"), self.b_idioma, "en")], 2), False, False, 0)
        self.marcar_uno(self.b_idioma, Traduccion.IDIOMA)
        hoja.pack_start(texto(tr("Nuestras ventanas, la barra y el gatico"), "tenue"), False, False, 0)
        hoja.pack_start(texto(tr("Del sistema"), "seccion"), False, False, 0)
        hoja.pack_start(self.cuadricula([
            ("󰇧", tr("Idioma del sistema"), tr("Menús y programas; al volver a entrar"), ["mintlocale"]),
            ("󰐪", tr("Impresoras"), tr("Agregar, quitar, cola"), ["system-config-printer"]),
            ("󰀄", tr("Usuarios"), tr("Cuentas y contraseñas"), ["cinnamon-settings-users"]),
            ("󰃰", tr("Fecha y hora"), tr("Zona horaria"), ["cinnamon-settings", "calendar"]),
            ("󰀻", tr("Predeterminados"), tr("Con qué se abre cada cosa"), ["cinnamon-settings", "default"]),
            ("󰛳", tr("Redes"), tr("Wifi, cable y VPN guardadas"), ["nm-connection-editor"]),
            ("󰍛", tr("Controladores"), tr("Nvidia, wifi y demás"), ["driver-manager"]),
            ("󰚰", tr("Actualizaciones"), tr("De Linux Mint"), ["mintupdate"]),
            ("󰋊", tr("Discos"), tr("Formatear, montar, ver salud"), ["gnome-disks"]),
            ("󰒃", tr("Cortafuegos"), tr("Quién puede entrar"), ["gufw"]),
        ]), False, False, 0)
        hoja.pack_start(texto(tr("Son las ventanas de Linux Mint que también sirven aquí."), "tenue"), False, False, 0)
        return hoja

    # ---------------- Ecualizador ----------------
    def hoja_ecualizador(self):
        E = Ecualizador
        _, self.bandas = E.leer()
        self.eq_vivo, self.eq_toma, self.eq_espera = bool(E.vivo()), None, 0
        hoja = columna(sep=12, margin_end=8)

        def prender(si):
            self.eq_vivo = si
            E.guardar(si, self.bandas)
            E.encender() if si else E.apagar()
            self.lienzo.queue_draw()
        self.b_eq = self.interruptor("󰺢", tr("Ecualizador"), tr("Para todo lo que suena, en cualquier salida"), self.eq_vivo, prender)
        hoja.pack_start(self.b_eq, False, False, 0)
        a = self.lienzo = Gtk.DrawingArea(height_request=300)
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                     | Gdk.EventMask.SCROLL_MASK)
        a.connect("draw", self.dibujar_eq)
        a.connect("button-press-event", self.tocar_eq)
        a.connect("button-release-event", lambda *_: setattr(self, "eq_toma", None))
        a.connect("motion-notify-event", lambda _a, e: self.eq_toma is not None and self.mover_banda(self.eq_toma, e.y))
        a.connect("scroll-event", self.rueda_eq)
        marco = clase(Gtk.Box(), "tarjeta")
        marco.pack_start(a, True, True, 0)
        hoja.pack_start(marco, False, False, 0)
        self.b_estilo = {}
        hoja.pack_start(self.malla([(f"{ICONOS_EQ[n]}  {tr(n)}", lambda n=n: self.poner_bandas(E.ESTILOS[n]), self.b_estilo, n) for n in E.ESTILOS], 4), False, False, 0)
        hoja.pack_start(texto(tr("Arrastra o usa la rueda. Doble clic deja una banda en 0."), "tenue"), False, False, 0)
        self.marcar_estilo()
        return hoja

    ARRIBA, ABAJO = 26, 24                       # sitio para las cifras y las frecuencias

    def x_banda(self, i):
        w = self.lienzo.get_allocated_width()
        return 46 + (w - 72) * i / 9

    def y_banda(self, g):
        h = self.lienzo.get_allocated_height() - self.ARRIBA - self.ABAJO
        return self.ARRIBA + h * (.5 - g / (2 * Ecualizador.TOPE) * .94)

    def banda_en(self, x):
        return min(range(10), key=lambda i: abs(self.x_banda(i) - x))

    def tocar_eq(self, _a, e):
        i = self.banda_en(e.x)
        if e.type == Gdk.EventType._2BUTTON_PRESS:
            self.eq_toma = None
            self.poner_bandas([0 if k == i else g for k, g in enumerate(self.bandas)])
        elif e.type == Gdk.EventType.BUTTON_PRESS:
            self.eq_toma = i
            self.mover_banda(i, e.y)
        return True

    def mover_banda(self, i, y):
        h = self.lienzo.get_allocated_height() - self.ARRIBA - self.ABAJO
        g = (.5 - (y - self.ARRIBA) / h) * 2 * Ecualizador.TOPE / .94
        self.cambiar_banda(i, 0 if abs(g) < .4 else g)

    def rueda_eq(self, _a, e):
        paso = {Gdk.ScrollDirection.UP: .5, Gdk.ScrollDirection.DOWN: -.5}.get(e.direction, 0)
        if paso:
            i = self.banda_en(e.x)
            self.cambiar_banda(i, self.bandas[i] + paso)
        return True

    def cambiar_banda(self, i, g):
        g = max(-Ecualizador.TOPE, min(Ecualizador.TOPE, round(g * 2) / 2))
        if g != self.bandas[i]:
            self.poner_bandas([g if k == i else v for k, v in enumerate(self.bandas)])

    def poner_bandas(self, bandas):
        self.bandas = [float(g) for g in bandas]
        self.marcar_estilo()
        self.lienzo.queue_draw()
        if not self.eq_espera:
            self.eq_espera = GLib.timeout_add(70, self.mandar_bandas)

    def mandar_bandas(self):
        self.eq_espera = 0
        Ecualizador.guardar(self.eq_vivo, self.bandas)
        if self.eq_vivo:
            threading.Thread(target=self.oir_bandas, daemon=True).start()
        return False

    TURNO = threading.Lock()

    def oir_bandas(self):
        with self.TURNO:                         # en orden, y siempre lo ultimo que se eligio
            Ecualizador.aplicar(self.bandas)

    def marcar_estilo(self):
        self.marcar_uno(self.b_estilo, next((n for n, g in Ecualizador.ESTILOS.items() if g == self.bandas), ""))

    def dibujar_eq(self, a, c):
        p = Fondos.paleta()
        w, h = a.get_allocated_width(), a.get_allocated_height()
        fuerza = 1 if self.eq_vivo else .38      # apagado se ve tenue
        blanco = p["texto"]

        def letra(t, x, y, al, peso=cairo.FONT_WEIGHT_NORMAL):
            c.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, peso)
            c.set_font_size(11)
            e = c.text_extents(t)
            c.set_source_rgba(*blanco, al)
            c.move_to(x - e.width / 2 - e.x_bearing, y)
            c.show_text(t)
            c.new_path()
        c.set_line_width(1)
        for g in (12, 6, 0, -6, -12):
            y = round(self.y_banda(g)) + .5
            c.set_source_rgba(*blanco, .22 if g == 0 else .07)
            c.move_to(32, y)
            c.line_to(w - 8, y)
            c.stroke()
            if g in (12, 0, -12):
                letra(f"{g:+d}" if g else "0", 14, y + 4, .5)
        for i in range(10):                      # carriles
            x = self.x_banda(i)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.set_source_rgba(*blanco, .10)
            c.set_line_width(5)
            c.move_to(x, self.y_banda(12))
            c.line_to(x, self.y_banda(-12))
            c.stroke()
        puntos = []
        for k in range(181):                     # curva real del sonido, no una union de puntos
            t = k / 20
            i = min(8, int(t))
            f = Ecualizador.BANDAS[i] * (Ecualizador.BANDAS[i + 1] / Ecualizador.BANDAS[i]) ** (t - i)
            puntos.append((self.x_banda(t), self.y_banda(max(-13, min(13, Ecualizador.respuesta(self.bandas, f))))))
        luz = cairo.LinearGradient(self.x_banda(0), 0, self.x_banda(9), 0)
        luz.add_color_stop_rgba(0, *p["vivo"], fuerza)
        luz.add_color_stop_rgba(1, *p["otro"], fuerza)
        relleno = cairo.LinearGradient(self.x_banda(0), 0, self.x_banda(9), 0)
        relleno.add_color_stop_rgba(0, *p["vivo"], .22 * fuerza)
        relleno.add_color_stop_rgba(1, *p["otro"], .22 * fuerza)
        cero = self.y_banda(0)
        c.move_to(puntos[0][0], cero)
        for q in puntos:
            c.line_to(*q)
        c.line_to(puntos[-1][0], cero)
        c.close_path()
        c.set_source(relleno)
        c.fill()
        for grosor, al in ((9, .18), (2.5, 1)):
            c.move_to(*puntos[0])
            for q in puntos[1:]:
                c.line_to(*q)
            c.set_source(luz)
            c.set_line_width(grosor)
            if al < 1:
                c.push_group()
                c.set_source(luz)
                c.stroke()
                c.pop_group_to_source()
                c.paint_with_alpha(al)
            else:
                c.stroke()
        for i, g in enumerate(self.bandas):
            x, y = self.x_banda(i), self.y_banda(g)
            c.arc(x, y, 8.5, 0, 6.2832)
            c.set_source_rgba(1, 1, 1, 1 if self.eq_vivo else .6)
            c.fill_preserve()
            c.set_source_rgba(*Fondos.mezcla(p["vivo"], p["otro"], i / 9), fuerza)
            c.set_line_width(3)
            c.stroke()
            f = Ecualizador.BANDAS[i]
            letra(f"{g:+g}" if g else "0", x, 13, .9 if g else .5, cairo.FONT_WEIGHT_BOLD)
            letra(f"{f // 1000}k" if f >= 1000 else str(f), x, h - 4, .65)

    # ---------------- Sonido ----------------
    def hoja_sonido(self):
        self.hoja_s = columna(sep=12, margin_end=8)
        return self.hoja_s

    def pintar_sonido(self):
        self.pendiente = 0
        if not self.oir:
            try:
                self.oir = Gio.Subprocess.new(["pactl", "subscribe"], Gio.SubprocessFlags.STDOUT_PIPE)
                self.escuchar(Gio.DataInputStream.new(self.oir.get_stdout_pipe()))
            except GLib.Error:
                pass
        for h in self.hoja_s.get_children():
            h.destroy()
        try:
            e = Volumen.estado()
        except Exception as error:
            print(error, file=sys.stderr)
            self.hoja_s.pack_start(texto(tr("No pude leer el sonido"), "tenue"), False, False, 0)
            return self.hoja_s.show_all()
        for tipo, titulo, glifo, mudo in (("sink", tr("Salida"), "󰕾", "󰝟"), ("source", tr("Micrófono"), "󰍬", "󰍭")):
            self.hoja_s.pack_start(texto(titulo, "seccion"), False, False, 0)
            tarjeta = clase(columna(sep=8), "tarjeta")
            usado = next((d for d in e[tipo] if d["name"] == e["def"][tipo]), None)
            if usado:
                tarjeta.pack_start(self.volumen(tipo, usado["name"], usado, None, glifo, mudo), False, False, 0)
            if len(e[tipo]) > 1:
                opciones = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=8, row_spacing=8, max_children_per_line=3)
                for d in e[tipo]:
                    n = Volumen.nombre(d)
                    glifo = "󰍬" if tipo == "source" else "󰋋" if re.search("udífono|eadset|eadphone", n) else "󰍹" if re.search("antalla|creen", n) else "󰓃"
                    b = boton(f"{glifo}  {n}", lambda n=d["name"], t=tipo: Volumen.pactl(f"set-default-{t}", n))
                    marcar(b, d is usado)
                    opciones.add(b)
                tarjeta.pack_start(opciones, False, False, 0)
            elif usado:
                tarjeta.pack_start(texto(Volumen.nombre(usado), "tenue"), False, False, 0)
            self.hoja_s.pack_start(tarjeta, False, False, 0)
        self.hoja_s.pack_start(texto(tr("Programas"), "seccion"), False, False, 0)
        tarjeta = clase(columna(sep=4), "tarjeta")
        for p in e["sink-input"]:
            q = p["properties"]
            tarjeta.pack_start(self.volumen("sink-input", p["index"], p, q.get("application.name") or q.get("media.name") or tr("Programa"),
                                            "󰕾", "󰝟"), False, False, 0)
        if not e["sink-input"]:
            tarjeta.pack_start(texto(tr("Nada está sonando"), "tenue"), False, False, 0)
        self.hoja_s.pack_start(tarjeta, False, False, 0)
        self.hoja_s.show_all()

    def volumen(self, tipo, quien, d, nombre, glifo, mudo):
        antes = Volumen.canales(d)
        cifra = texto(f"{max(antes)} %", "tenue", x=1.0)
        cifra.set_size_request(48, -1)

        def mover(n):
            cifra.set_text(f"{n} %")
            self.tocado = time.monotonic()
            Volumen.poner_volumen(tipo, quien, antes, n)
        s = deslizador(max(antes), 0, max(100, *antes), mover)
        if d["mute"]:
            clase(s, "mudo")
        b = boton(texto(mudo if d["mute"] else glifo, "glifo", x=0.5), lambda: Volumen.pactl(f"set-{tipo}-mute", quien, "toggle"), "redondo")
        f = Gtk.Box(spacing=12)
        f.pack_start(b, False, False, 0)
        if nombre:
            t = texto(nombre)
            t.set_size_request(130, -1)
            t.set_max_width_chars(16)
            f.pack_start(t, False, False, 0)
        f.pack_start(s, True, True, 0)
        f.pack_start(cifra, False, False, 0)
        return f

    def escuchar(self, flujo):
        def listo(f, res):
            linea = f.read_line_finish_utf8(res)[0]
            if linea is None:
                return
            if "client" not in linea and not self.pendiente:
                self.pendiente = GLib.timeout_add(200, self.al_cambiar)
            self.escuchar(flujo)
        flujo.read_line_async(GLib.PRIORITY_DEFAULT, None, listo)

    def al_cambiar(self):
        if self.hojas.get_visible_child_name() != "sonido":
            self.pendiente = 0
            return False
        if time.monotonic() - self.tocado < .8:      # se esta moviendo una barra: esperar a que la suelten
            return True
        self.pintar_sonido()
        return False


if __name__ == "__main__":
    App(application_id="local.Ajustes").run([])
