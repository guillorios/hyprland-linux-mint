#!/usr/bin/python3
"""Horas del mundo: ventanita bajo el reloj de la barra.   Horas.py   (otra vez la cierra)

Para cambiar las ciudades, edita CIUDADES: bandera, ciudad, pais, huso, latitud y longitud.
La franja de cada una va de medianoche a medianoche, con su amanecer y su atardecer de hoy.
"""
import fcntl
import json
import math
import os
import signal
import subprocess
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CIUDADES = [
    ("🇨🇱", "Rancagua", "Chile", "America/Santiago", -34.17, -70.74),
    ("🇨🇱", "Santiago", "Chile", "America/Santiago", -33.45, -70.67),
    ("🇪🇸", "Madrid", "España", "Europe/Madrid", 40.42, -3.70),
    ("🇺🇸", "Los Ángeles", "Estados Unidos", "America/Los_Angeles", 34.05, -118.24),
    ("🇺🇸", "Nueva York", "Estados Unidos", "America/New_York", 40.71, -74.01),
    ("🇫🇷", "París", "Francia", "Europe/Paris", 48.86, 2.35),
    ("🇯🇵", "Tokio", "Japón", "Asia/Tokyo", 35.68, 139.69),
]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
ANCHO = 560
g = chr
# momento del dia: icono y color (los mismos tonos del panel del clima)
NOCHE, ALBA, DIA, OCASO = ((g(0xF0594), "#b4a5ff"), (g(0xF059C), "#ff9ecb"), (g(0xF0599), "#ffd43b"), (g(0xF059B), "#ff9e64"))


def sol(lat, lon, t):
    """Horas locales (decimales) en que sale y se pone el sol ese dia; aproximado a unos minutos."""
    n = t.timetuple().tm_yday
    b = 2 * math.pi * (n - 81) / 364
    ecuacion = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    decl = math.radians(-23.44) * math.cos(2 * math.pi * (n + 10) / 365)
    x = (math.sin(math.radians(-.833)) - math.sin(math.radians(lat)) * math.sin(decl)) / (math.cos(math.radians(lat)) * math.cos(decl))
    medio = math.degrees(math.acos(max(-1, min(1, x)))) / 15
    centro = 12 + t.utcoffset().total_seconds() / 3600 - lon / 15 - ecuacion / 60
    return centro - medio, centro + medio


def momento(h, sale, pone):
    if abs(h - sale) < .75: return ALBA
    if abs(h - pone) < .75: return OCASO
    return DIA if sale < h < pone else NOCHE


def hora12(t):
    return f"{t.hour % 12 or 12}:{t:%M}", "a. m." if t.hour < 12 else "p. m."


def diferencia(t, aqui):
    """'+5 h 30' respecto de este equipo, y si alla es otro dia."""
    m = int((t.utcoffset() - aqui.utcoffset()).total_seconds() // 60)
    signo, h, resto = "+" if m > 0 else "−", abs(m) // 60, abs(m) % 60
    cuanto = "misma hora" if not m else f"{signo}{h} h" + (f" {resto}" if resto else "")
    d = (t.date() - aqui.date()).days
    return cuanto, "mañana" if d > 0 else "ayer" if d < 0 else "hoy"


CSS = b"""
window { background: transparent; }
.panel { background: rgb(34,36,54); border: 1px solid rgba(255,255,255,.14); border-radius: 14px; padding: 18px; }
.panel label { color: #e6e9f5; font-family: "JetBrainsMono Nerd Font"; font-size: 13px; }
.panel .gris { color: #a3aac6; font-size: 12px; }
.panel .grande { font-size: 34px; font-weight: bold; }
.panel .enorme { font-size: 48px; }
.panel .bandera { font-family: "Noto Color Emoji"; font-size: 24px; }
.panel .ciudad { font-size: 14px; font-weight: bold; }
.panel .hora { font-size: 19px; font-weight: bold; }
.panel .otro { color: #ffc95c; }
.panel separator { background: rgba(255,255,255,.14); margin: 4px 0; }
"""


def panel():
    os.environ["GDK_BACKEND"] = "wayland"
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    import cairo
    from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as LS

    def lab(t="", clase=None, x=0.0):
        l = Gtk.Label(label=t, xalign=x)
        for k in (clase or "").split():
            l.get_style_context().add_class(k)
        return l

    def pintar(l, c, t):
        l.set_markup(f"<span color='{c}'>{t}</span>")

    def columna(*cosas, sep=2):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=sep, valign=Gtk.Align.CENTER)
        for c in cosas:
            b.pack_start(c, False, False, 0)
        return b

    def rgb(h):
        return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]

    def franja(area, c, estado):
        """El dia entero: noche, amanecer, dia, atardecer; la bolita es la hora de alla."""
        if not estado:
            return
        h, sale, pone, tono = estado
        w, al, gr = area.get_allocated_width(), area.get_allocated_height(), 8
        y, x0, x1 = al / 2, 8, w - 8
        largo = x1 - x0
        grad = cairo.LinearGradient(x0, 0, x1, 0)
        for hh, col in ((0, "#2c2f5c"), (sale - 1.6, "#3b3a78"), (sale - .1, "#ff9ecb"), (sale + 1.6, "#5cc8ff"), ((sale + pone) / 2, "#ffe08a"),
                        (pone - 1.6, "#ffb86b"), (pone + .1, "#ff7a90"), (pone + 1.6, "#3b3a78"), (24, "#2c2f5c")):
            grad.add_color_stop_rgb(max(0, min(1, hh / 24)), *rgb(col))
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_width(gr)
        c.set_source(grad)
        c.move_to(x0, y)
        c.line_to(x1, y)
        c.stroke()
        x = x0 + largo * h / 24
        c.arc(x, y, 8, 0, 2 * math.pi)
        c.set_source_rgba(*rgb(tono), .35)
        c.fill()
        c.arc(x, y, 5.5, 0, 2 * math.pi)
        c.set_source_rgb(1, 1, 1)
        c.fill_preserve()
        c.set_source_rgb(*rgb("#222436"))
        c.set_line_width(1.5)
        c.stroke()

    # Arriba, la hora de aqui
    i_aqui, h_aqui, f_aqui = lab(clase="enorme"), lab(clase="grande"), lab()
    donde = lab("Aquí, en Colombia" if datetime.now().astimezone().utcoffset().total_seconds() == -18000 and
                os.path.realpath("/etc/localtime").endswith("Bogota") else "Aquí", "gris")
    arriba = Gtk.Box(spacing=18)
    arriba.pack_start(i_aqui, False, False, 0)
    arriba.pack_start(columna(h_aqui, f_aqui, donde), False, False, 0)

    rejilla = Gtk.Grid(column_spacing=14, row_spacing=14)
    filas = []
    for n, (bandera, ciudad, pais, huso, lat, lon) in enumerate(CIUDADES):
        icono, hora, cuanto, area = lab(x=.5), lab(clase="hora", x=1), lab(clase="gris", x=1), Gtk.DrawingArea(hexpand=True)
        area.set_size_request(170, 22)
        area.estado = None
        area.connect("draw", lambda a, c: franja(a, c, a.estado))
        icono.get_style_context().add_class("hora")
        for k, cosa in enumerate((lab(bandera, "bandera"), columna(lab(ciudad, "ciudad"), lab(pais, "gris")), area, icono, columna(hora, cuanto))):
            rejilla.attach(cosa, k, n, 1, 1)
        filas.append((ZoneInfo(huso), lat, lon, icono, hora, cuanto, area))

    visto = []

    def poner():
        ya = datetime.now(timezone.utc)
        if visto == [ya.minute]:
            return True
        visto[:] = [ya.minute]
        aqui = ya.astimezone()
        ic, col = DIA if 6 <= aqui.hour < 18 else NOCHE
        pintar(i_aqui, col, ic)
        h, ap = hora12(aqui)
        h_aqui.set_markup(f"<span color='{col}'>{h}</span> <span size='50%'>{ap}</span>")
        f_aqui.set_text(f"{DIAS[aqui.weekday()].capitalize()}, {aqui.day} de {MESES[aqui.month - 1]} de {aqui.year}")
        for huso, lat, lon, icono, hora, cuanto, area in filas:
            t = ya.astimezone(huso)
            sale, pone = sol(lat, lon, t)
            dec = t.hour + t.minute / 60
            ic, col = momento(dec, sale, pone)
            pintar(icono, col, ic)
            h, ap = hora12(t)
            hora.set_markup(f"<span color='{col}'>{h}</span> <span size='60%'>{ap}</span>")
            dif, dia = diferencia(t, aqui)
            cuanto.set_markup(dif if dif == "misma hora" else f"{dif} · " + (dia if dia == "hoy" else f"<span color='#ffc95c'>{dia}</span>"))
            area.estado = dec, sale, pone, col
            area.set_tooltip_text("Sale el sol a las {}:{:02} y se pone a las {}:{:02}".format(
                *[v for x in (sale, pone) for v in divmod(round(x * 60) % 1440, 60)]))
            area.queue_draw()
        return True
    poner()
    GLib.timeout_add_seconds(1, poner)

    caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    caja.get_style_context().add_class("panel")
    for x in (arriba, Gtk.Separator(), lab("En el mundo", "gris"), rejilla):
        caja.pack_start(x, False, False, 0)

    v = Gtk.Window()
    v.set_app_paintable(True)
    v.set_visual(v.get_screen().get_rgba_visual())
    est = Gtk.CssProvider()
    est.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(v.get_screen(), est, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    LS.init_for_window(v)
    LS.set_namespace(v, "horas")
    LS.set_layer(v, LS.Layer.TOP)
    LS.set_keyboard_mode(v, LS.KeyboardMode.ON_DEMAND)
    izq = 10                                            # debajo de donde se hizo clic
    try:
        hypr = lambda q: json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=2))
        cur = hypr("cursorpos")
        pantalla = Gdk.Display.get_default().get_monitor_at_point(cur["x"], cur["y"])
        geo = pantalla.get_geometry()
        LS.set_monitor(v, pantalla)
        izq = max(10, min(geo.width - ANCHO - 10, cur["x"] - geo.x - ANCHO // 2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    for borde, m in ((LS.Edge.TOP, 6), (LS.Edge.LEFT, izq)):
        LS.set_anchor(v, borde, True)
        LS.set_margin(v, borde, m)
    v.set_size_request(ANCHO, -1)
    v.add(caja)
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
    cerrojo = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "horas-mundo"), "a+")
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
