#!/usr/bin/python3
"""Temperatura: ventanita de la barra con el calor del equipo y el modo de energia.   Temperatura.py   (otra vez la cierra)

El modo se cambia con power-profiles-daemon (sin clave); si no esta, esa parte no sale.
"""
import fcntl
import os
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import Barras
from Traduccion import ES, tr

BARRA = 0               # la barra donde esta la temperatura
ANCHO = 400
CADA = 1.5              # segundos entre lecturas
PUNTOS = 60
g = chr
VERDE, AMARILLO, NARANJA, ROJO = "#8bd5a0", "#ffd43b", "#ff9e64", "#ff7a90"
MODOS = (("power-saver", g(0xF032A), tr("Ahorro"), tr("El más fresco y silencioso, pero más lento")),
         ("balanced", g(0xF24E), tr("Equilibrado"), tr("Para el día a día: rápido cuando hace falta")),
         ("performance", g(0xF04C5), tr("Rendimiento"), tr("Para juegos y video: veloz, pero más caliente")))
PP = ("org.freedesktop.UPower.PowerProfiles", "/org/freedesktop/UPower/PowerProfiles"), ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles")


# ---------------- Lecturas ----------------
def leer(p):
    try:
        return Path(p).read_text().strip()
    except OSError:
        return ""


def grados(p):
    t = leer(p)
    return int(t) / 1000 if t.lstrip("-").isdigit() else None


def sensores():
    """(entrada del procesador, su limite, [entradas de los discos])"""
    cpu, limite, discos = None, 100, []
    for h in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        nombre = leer(h / "name")
        if nombre in ("coretemp", "k10temp", "zenpower"):
            cpu, limite = h / "temp1_input", grados(h / "temp1_crit") or 100
        elif nombre == "nvme":
            discos.append(h / "temp1_input")
    return cpu or Path("/sys/class/thermal/thermal_zone0/temp"), limite, discos


def nvidia_despierta():
    """Solo se le pregunta si ya esta encendida: preguntarle la despierta."""
    for d in Path("/sys/bus/pci/drivers/nvidia").glob("0000:*"):
        if leer(d / "class").startswith("0x03"):
            return leer(d / "power/runtime_status") == "active"
    return None


def nvidia():
    try:
        return float(subprocess.check_output(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"],
                                             text=True, timeout=4, stderr=subprocess.DEVNULL).split()[0])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def tope():
    """Hasta cuantos GHz se le deja llegar al procesador (lo cambia LimiteCPU.sh con el modo); None si no se sabe."""
    n = [int(v) for v in (leer(p) for p in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/cpuinfo_max_freq")) if v.isdigit()]
    pct = leer("/sys/devices/system/cpu/intel_pstate/max_perf_pct")
    return max(n) * int(pct) / 1e8 if n and pct.isdigit() else None


def nombre_de(pid, comm):
    """De un guion, el nombre del guion y no el del interprete."""
    if comm.startswith(("python", "bash", "sh", "node", "gjs")):
        try:
            for a in Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")[1:]:
                if a and not a.startswith("-"):
                    return os.path.basename(a) or comm
        except OSError:
            pass
    return comm


def trabajo():
    """Tiempo de procesador gastado por cada programa hasta ahora: {pid: (nombre corto, tics)}"""
    r = {}
    for d in os.scandir("/proc"):
        if d.name.isdigit():
            t = leer(f"/proc/{d.name}/stat")
            if t:
                a, b = t.index("("), t.rindex(")")
                c = t[b + 2:].split()
                r[d.name] = t[a + 1:b], int(c[11]) + int(c[12])
    return r


def los_que_mas(antes, ahora, segundos, cuantos=3):
    """[(nombre, % de todo el procesador)], sumando los procesos del mismo programa."""
    total = segundos * os.sysconf("SC_CLK_TCK") * (os.cpu_count() or 1)
    suma = {}
    for pid, (comm, t) in ahora.items():
        if pid in antes and t > antes[pid][1] and int(pid) != os.getpid():
            n = nombre_de(pid, comm)
            suma[n] = suma.get(n, 0) + (t - antes[pid][1]) * 100 / total
    return sorted(suma.items(), key=lambda x: -x[1])[:cuantos]


def tono(t, limite=100):
    """Color y palabra segun lo cerca que este del limite."""
    r = t / limite
    return ((VERDE, tr("Fresco")) if r < .6 else (AMARILLO, tr("Normal")) if r < .78 else
            (NARANJA, tr("Caliente")) if r < .9 else (ROJO, tr("Muy caliente")))


CSS = b"""
window { background: transparent; }
.panel { background: rgb(34,36,54); border: 1px solid rgba(255,255,255,.14); border-radius: 14px; padding: 18px; }
.panel label { color: #e6e9f5; font-family: "JetBrainsMono Nerd Font"; font-size: 13px; }
.panel .gris { color: #a3aac6; font-size: 12px; }
.panel .grande { font-size: 34px; font-weight: bold; }
.panel .enorme { font-size: 44px; }
.panel .fuerte { font-weight: bold; }
.panel .icono { font-size: 18px; }
.panel separator { background: rgba(255,255,255,.14); margin: 4px 0; }
.panel button { background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.10); border-radius: 12px; padding: 10px 4px;
                box-shadow: none; text-shadow: none; outline: none; }
.panel button:hover { background: rgba(255,255,255,.13); }
.panel button:focus { border-color: rgba(255,255,255,.45); }
.panel button .glifo { font-size: 22px; }
.panel button.puesto { background: #b4a5ff; border-color: #b4a5ff; }
.panel button.puesto label { color: #222436; font-weight: bold; }
"""


def construir():
    """(la caja del panel, la funcion que la pone al dia)"""
    import math
    from gi.repository import Gio, GLib, Gtk, Pango

    def lab(t="", clase=None, x=0.0):
        l = Gtk.Label(label=t, xalign=x)
        for k in (clase or "").split():
            l.get_style_context().add_class(k)
        return l

    def rgb(h):
        return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]

    cpu, limite, discos = sensores()
    historia = deque(maxlen=PUNTOS)
    pico = [0]

    # Arriba, el procesador
    icono, numero, estado, detalle = lab(g(0xF050F), "enorme"), lab(clase="grande"), lab(clase="fuerte"), lab(clase="gris")
    arriba = Gtk.Box(spacing=16)
    textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    for x in (lab(tr("Procesador"), "gris"), estado, detalle):
        textos.pack_start(x, False, False, 0)
    for x in (icono, numero, textos):
        arriba.pack_start(x, False, False, 0)

    def grafica(a, c):
        w, h = a.get_allocated_width(), a.get_allocated_height()
        bajo, alto = 30, max(limite, 100)
        y = lambda t: h - 3 - (max(bajo, min(alto, t)) - bajo) / (alto - bajo) * (h - 6)
        c.set_line_width(1)
        c.set_dash([3, 4])
        c.set_source_rgba(*rgb(ROJO), .55)
        c.move_to(0, y(limite * .9))
        c.line_to(w, y(limite * .9))
        c.stroke()
        c.set_dash([])
        if len(historia) < 2:
            return
        paso = w / (PUNTOS - 1)
        x0 = w - paso * (len(historia) - 1)
        color = rgb(tono(historia[-1], limite)[0])
        for k, t in enumerate(historia):
            c.line_to(x0 + k * paso, y(t))
        c.set_line_width(2)
        c.set_source_rgb(*color)
        c.stroke_preserve()
        c.line_to(w, h)
        c.line_to(x0, h)
        c.close_path()
        c.set_source_rgba(*color, .16)
        c.fill()
    linea = Gtk.DrawingArea()
    linea.set_size_request(-1, 70)
    linea.connect("draw", grafica)

    # Los demas: nombre, barrita y grados
    rejilla = Gtk.Grid(column_spacing=12, row_spacing=8)

    def fila(n, glifo, nombre):
        area, valor = Gtk.DrawingArea(hexpand=True, valign=Gtk.Align.CENTER), lab(clase="fuerte", x=1)
        area.set_size_request(-1, 8)
        area.t = None

        def barra(a, c):
            w, h = a.get_allocated_width(), a.get_allocated_height()
            c.set_line_cap(1)
            c.set_line_width(h - 2)
            for hasta, col in ((1, (1, 1, 1, .12)), (a.t and max(.02, min(1, a.t / 100)), a.t and (*rgb(tono(a.t)[0]), 1))):
                if hasta:
                    c.set_source_rgba(*col)
                    c.move_to(h / 2, h / 2)
                    c.line_to(h / 2 + (w - h) * hasta, h / 2)
                    c.stroke()
        area.connect("draw", barra)
        for k, x in enumerate((lab(glifo, "icono"), lab(nombre), area, valor)):
            rejilla.attach(x, k, n, 1, 1)

        def poner(t, nada="—"):
            area.t = t
            valor.set_text(f"{t:.0f} °C" if t is not None else nada)
            area.queue_draw()
        return poner
    hay_nvidia = nvidia_despierta() is not None
    f_gpu = fila(0, g(0xF08AE), tr("Gráfica")) if hay_nvidia else None
    f_discos = [(p, fila(n, g(0xF02CA), tr("Disco") + (f" {n}" if len(discos) > 1 else ""))) for n, p in enumerate(discos, 1)]

    # Modo de energia
    servicio, botones = None, {}
    for nombre, ruta in PP:
        try:
            p = Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SYSTEM, 0, None, nombre, ruta, nombre, None)
            if p.get_cached_property("ActiveProfile"):
                servicio = p
                break
        except GLib.Error:
            pass
    explica = lab(clase="gris")
    explica.set_line_wrap(True)
    explica.set_max_width_chars(44)
    veloz = lab(clase="fuerte")
    modos = Gtk.Box(spacing=8, homogeneous=True)

    def mostrar_modo(*_):
        v = servicio.get_cached_property("ActiveProfile")
        for m, _g, _n, que in MODOS:
            if m in botones:
                (botones[m].get_style_context().add_class if v and v.unpack() == m else botones[m].get_style_context().remove_class)("puesto")
                if v and v.unpack() == m:
                    explica.set_text(que)

    def elegir(_b, m):
        def listo(p, r):
            try:
                p.call_finish(r)
            except GLib.Error:
                explica.set_text(tr("No se pudo cambiar el modo"))
        servicio.call("org.freedesktop.DBus.Properties.Set", GLib.Variant("(ssv)", (servicio.get_interface_name(), "ActiveProfile", GLib.Variant("s", m))),
                      0, 3000, None, listo)
    if servicio:
        hay = [p["Profile"] for p in servicio.get_cached_property("Profiles").unpack()]
        for m, glifo, nombre, que in MODOS:
            if m in hay:
                b, dentro = Gtk.Button(), Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                dentro.pack_start(lab(glifo, "glifo", .5), False, False, 0)
                dentro.pack_start(lab(nombre, x=.5), False, False, 0)
                b.add(dentro)
                b.set_tooltip_text(que)
                b.connect("clicked", elegir, m)
                modos.pack_start(b, True, True, 0)
                botones[m] = b
        servicio.connect("g-properties-changed", mostrar_modo)
        mostrar_modo()

    # Quien esta trabajando
    tareas = Gtk.Grid(column_spacing=12, row_spacing=6)
    f_tareas = []
    for n in range(3):
        a, b = lab("…" if not n else ""), lab(clase="fuerte", x=1)
        a.set_hexpand(True)
        a.set_ellipsize(Pango.EllipsizeMode.END)
        tareas.attach(a, 0, n, 1, 1)
        tareas.attach(b, 1, n, 1, 1)
        f_tareas.append((a, b))

    antes = [time.monotonic(), trabajo()]
    preguntando = []

    def preguntar_gpu():
        t = nvidia()
        GLib.idle_add(lambda: (f_gpu(t), preguntando.clear()) and False)

    def poner():
        t = grados(cpu)
        if t is not None:
            historia.append(t)
            pico[0] = max(pico[0], t)
            color, palabra = tono(t, limite)
            icono.set_markup(f"<span color='{color}'>{g(0xF050F)}</span>")
            numero.set_markup(f"<span color='{color}'>{t:.0f}°</span>")
            estado.set_text(palabra)
            detalle.set_text(tr("Máxima aquí: {:.0f}° · límite: {:.0f}°").format(pico[0], limite))
            linea.queue_draw()
        ghz = tope()
        if ghz:
            veloz.set_text(tr("Velocidad máxima: {} GHz").format(f"{ghz:.1f}".replace(".", "," if ES else ".")))
        for p, f in f_discos:
            f(grados(p))
        if f_gpu and not preguntando:
            if nvidia_despierta():
                preguntando.append(1)
                threading.Thread(target=preguntar_gpu, daemon=True).start()
            else:
                f_gpu(None, tr("Dormida"))
        ya, ahora = time.monotonic(), trabajo()
        if ya - antes[0] > .5:
            lista = los_que_mas(antes[1], ahora, ya - antes[0])
            for k, (a, b) in enumerate(f_tareas):
                a.set_text(lista[k][0] if k < len(lista) else "")
                b.set_text(f"{lista[k][1]:.1f} %" if k < len(lista) else "")
            antes[:] = ya, ahora
        return True
    poner()

    caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    caja.get_style_context().add_class("panel")
    partes = [arriba, linea]
    if hay_nvidia or discos:
        partes.append(rejilla)
    if servicio:
        partes += [Gtk.Separator(), lab(tr("Modo de energía"), "gris"), modos, explica] + ([veloz] if tope() else [])
    for x in partes + [Gtk.Separator(), lab(tr("Lo que más trabaja ahora"), "gris"), tareas]:
        caja.pack_start(x, False, False, 0)
    return caja, poner


def vestir(v):
    from gi.repository import Gtk
    v.set_app_paintable(True)
    v.set_visual(v.get_screen().get_rgba_visual())
    est = Gtk.CssProvider()
    est.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(v.get_screen(), est, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def panel():
    os.environ["GDK_BACKEND"] = "wayland"
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as LS

    caja, poner = construir()
    GLib.timeout_add(int(CADA * 1000), poner)
    v = Gtk.Window()
    vestir(v)
    LS.init_for_window(v)
    LS.set_namespace(v, "temperatura")
    LS.set_layer(v, LS.Layer.TOP)
    LS.set_keyboard_mode(v, LS.KeyboardMode.ON_DEMAND)
    v.add(caja)
    mon = Barras.anclar(v, caja, LS, BARRA, ANCHO)      # junto a donde se hizo clic
    try:
        LS.set_monitor(v, Gdk.Display.get_default().get_monitor_at_point(mon["x"] + 5, mon["y"] + 5))
    except KeyError:
        pass
    v.set_size_request(ANCHO, -1)
    # Se cierra con Esc, otro clic en la barra, o al sacar el raton del panel
    reloj = []

    def entrar(*_):
        while reloj:
            GLib.source_remove(reloj.pop())

    def salir(_w, e):
        if e.detail != Gdk.NotifyType.INFERIOR and not reloj:
            reloj.append(GLib.timeout_add(700, Gtk.main_quit))
    v.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
    v.connect("enter-notify-event", entrar)
    v.connect("leave-notify-event", salir)
    v.connect("key-press-event", lambda _v, e: e.keyval == Gdk.KEY_Escape and Gtk.main_quit())
    v.show_all()
    Gtk.main()


if __name__ == "__main__":
    # Uno solo: si ya esta abierto, este clic lo cierra
    cerrojo = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "temperatura-panel"), "a+")
    try:
        fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        cerrojo.seek(0)
        pid = cerrojo.read().strip()
        if pid.isdigit():
            os.kill(int(pid), signal.SIGTERM)
        sys.exit()
    cerrojo.truncate(0)
    cerrojo.write(str(os.getpid()))
    cerrojo.flush()
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    panel()
