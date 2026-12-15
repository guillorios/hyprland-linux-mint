#!/usr/bin/python3
"""Calendario desplegable para Waybar. Si ya esta abierto, lo cierra.

Rueda o flechas izq/der: mes. Arriba/abajo: anio. Inicio: hoy. Esc: cerrar.
"""
import datetime as dt
import functools
import json
import os
import subprocess

os.environ["GDK_BACKEND"] = "wayland"
import gi
for lib, ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GtkLayerShell", "0.1")):
    gi.require_version(lib, ver)
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as Layer

WIDTH = 340
MESES = ("Enero Febrero Marzo Abril Mayo Junio Julio Agosto "
         "Septiembre Octubre Noviembre Diciembre").split()
DIAS = "lunes martes miércoles jueves viernes sábado domingo".split()
CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; font-size: 14px; text-shadow: none; box-shadow: none; }
window { background: transparent; }
.panel { background: rgba(26,27,38,0.96); border: 1px solid rgba(255,255,255,0.12);
         border-radius: 14px; padding: 12px; }
.panel label { color: #fff; }
.panel .title { font-size: 16px; font-weight: bold; }
.panel .dim { color: #9aa0b8; font-size: 12px; }
.panel .weekend { color: #ff9e64; }
.panel .holiday { color: #ff7a93; font-weight: bold; }
.panel .other { color: #565c78; }
.panel .day { min-width: 40px; min-height: 34px; border-radius: 10px; }
.panel .today { background: #7da6ff; color: #1a1b26; font-weight: bold; }
.panel button { background: transparent; border: none; border-radius: 10px; padding: 6px 10px; }
.panel button:hover, .panel button:focus { background: rgba(255,255,255,0.10); }
.panel separator { background: rgba(255,255,255,0.10); min-height: 1px; }
"""


# Festivos de Colombia (Ley 51 de 1983, en vigor desde 1984)
FIJOS = {(1, 1): "Año Nuevo", (5, 1): "Día del Trabajo", (7, 20): "Independencia",
         (8, 7): "Batalla de Boyacá", (12, 8): "Inmaculada Concepción", (12, 25): "Navidad"}
# Estos pasan al lunes siguiente si no caen en lunes
AL_LUNES = {(1, 6): "Reyes Magos", (3, 19): "San José", (6, 29): "San Pedro y San Pablo",
            (8, 15): "Asunción de la Virgen", (10, 12): "Día de la Raza",
            (11, 1): "Todos los Santos", (11, 11): "Independencia de Cartagena"}
# Dias desde el Domingo de Pascua
PASCUA = {-3: "Jueves Santo", -2: "Viernes Santo", 43: "Ascensión del Señor",
          64: "Corpus Christi", 71: "Sagrado Corazón"}


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    n = h + k - 7 * m + 114
    return dt.date(year, n // 31, n % 31 + 1)


@functools.lru_cache(maxsize=None)
def holidays(year):
    """{fecha: nombre}; dos festivos pueden caer el mismo lunes."""
    if year < 1984:
        return {}
    days = [(dt.date(year, *d), n) for d, n in FIJOS.items()]
    for d, n in AL_LUNES.items():
        day = dt.date(year, *d)
        days.append((day + dt.timedelta(days=-day.weekday() % 7), n))
    days += [(easter(year) + dt.timedelta(days=d), n) for d, n in PASCUA.items()]
    found = {}
    for day, n in sorted(days):
        found[day] = f"{found[day]} / {n}" if day in found else n
    return found


def label(text, *classes, **props):
    w = Gtk.Label(label=text, **props)
    for c in classes:
        w.get_style_context().add_class(c)
    return w


def button(text, tip, callback):
    b = Gtk.Button()
    b.add(label(text))
    b.set_tooltip_text(tip)
    b.connect("clicked", lambda *_: callback())
    return b


class Panel:
    def __init__(self, app):
        self.app = app
        self.today = dt.date.today()
        self.year, self.month = self.today.year, self.today.month
        self.scrolled = 0.0
        self.build()
        self.refresh()
        GLib.timeout_add_seconds(30, self.tick)

    def build(self):
        screen = Gdk.Screen.get_default()
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

        mon, x = {"x": 0, "y": 0, "width": 1920, "scale": 1}, None
        try:
            cur = json.loads(subprocess.check_output(["hyprctl", "cursorpos", "-j"], timeout=2))
            for m in json.loads(subprocess.check_output(["hyprctl", "monitors", "-j"], timeout=2)):
                if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"] and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]:
                    mon, x = m, cur["x"] - m["x"]
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        width = int(mon["width"] / mon["scale"])
        x = width / 2 if x is None else x
        left = max(8, min(int(x - WIDTH / 2), width - WIDTH - 8))

        # Una capa por pantalla, para cerrar al pulsar fuera en cualquiera
        display = Gdk.Display.get_default()
        main = display.get_monitor_at_point(mon["x"] + 1, mon["y"] + 1)
        for i in range(display.get_n_monitors()):
            m = display.get_monitor(i)
            win = Gtk.ApplicationWindow(application=self.app)
            win.set_app_paintable(True)
            win.set_visual(screen.get_rgba_visual())
            Layer.init_for_window(win)
            Layer.set_namespace(win, "calendar-panel")
            Layer.set_layer(win, Layer.Layer.OVERLAY)
            Layer.set_monitor(win, m)
            for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                Layer.set_anchor(win, edge, True)
            win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            win.connect("button-press-event", lambda *_: self.app.quit())
            if m == main:
                Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)
                win.connect("key-press-event", self.on_key)
                win.add(self.content(left))
            win.show_all()

    def content(self, left):
        holder = Gtk.EventBox(halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=left, margin_top=6)
        holder.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        holder.connect("button-press-event", lambda *_: True)   # no cerrar al pulsar dentro
        holder.connect("scroll-event", self.on_scroll)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("panel")
        box.set_size_request(WIDTH, -1)
        holder.add(box)

        head = Gtk.Box()
        self.title = label("", "title")
        head.pack_start(button("«", "Año anterior", lambda: self.move(-12)), False, False, 0)
        head.pack_start(button("‹", "Mes anterior", lambda: self.move(-1)), False, False, 0)
        head.pack_start(self.title, True, True, 0)
        head.pack_start(button("›", "Mes siguiente", lambda: self.move(1)), False, False, 0)
        head.pack_start(button("»", "Año siguiente", lambda: self.move(12)), False, False, 0)
        box.pack_start(head, False, False, 0)
        box.pack_start(Gtk.Separator(), False, False, 0)
        self.grid = Gtk.Grid(column_homogeneous=True, row_spacing=2, column_spacing=2)
        box.pack_start(self.grid, False, False, 0)
        self.names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.pack_start(self.names, False, False, 0)
        box.pack_start(Gtk.Separator(), False, False, 0)
        self.foot = button("", "Volver a hoy", self.go_today)
        box.pack_start(self.foot, False, False, 0)
        return holder

    def refresh(self):
        t = self.today
        self.title.set_text(f"{MESES[self.month - 1]} {self.year}")
        self.foot.get_child().set_text(f"Hoy: {DIAS[t.weekday()]}, {t.day} de {MESES[t.month - 1].lower()}")
        for child in self.grid.get_children():
            child.destroy()
        for col, name in enumerate("Lu Ma Mi Ju Vi Sá Do".split()):
            self.grid.attach(label(name, "dim"), col, 0, 1, 1)
        # Siempre 6 semanas, para que el panel no cambie de alto
        first = dt.date(self.year, self.month, 1)
        start = first.toordinal() - first.weekday()
        for i in range(42):
            day = dt.date.fromordinal(start + i)
            classes = ["day"]
            if day == t:
                classes.append("today")
            elif day.month != self.month:
                classes.append("other")
            elif day in holidays(day.year):
                classes.append("holiday")
            elif day.weekday() >= 5:
                classes.append("weekend")
            self.grid.attach(label(str(day.day), *classes), i % 7, 1 + i // 7, 1, 1)
        self.grid.show_all()
        for child in self.names.get_children():
            child.destroy()
        for day, name in holidays(self.year).items():
            if day.month == self.month:
                row = Gtk.Box(spacing=10, margin_start=8)
                row.pack_start(label(f"{day.day:>2}", "holiday"), False, False, 0)
                row.pack_start(label(name, "dim", xalign=0, ellipsize=3), True, True, 0)
                self.names.pack_start(row, False, False, 0)
        self.names.show_all()

    def move(self, months):
        n = self.year * 12 + self.month - 1 + months
        if 1900 * 12 <= n < 2200 * 12:
            self.year, self.month = n // 12, n % 12 + 1
            self.refresh()

    def go_today(self):
        self.year, self.month = self.today.year, self.today.month
        self.refresh()

    def tick(self):
        if dt.date.today() != self.today:
            self.today = dt.date.today()
            self.refresh()
        return True

    def on_scroll(self, _w, event):
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            self.scrolled += event.delta_y      # el touchpad manda pasos pequenos
            if abs(self.scrolled) >= 1:
                self.move(1 if self.scrolled > 0 else -1)
                self.scrolled = 0.0
        elif event.direction == Gdk.ScrollDirection.UP:
            self.move(-1)
        elif event.direction == Gdk.ScrollDirection.DOWN:
            self.move(1)
        return True

    def on_key(self, _w, event):
        step = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Page_Up: -1, Gdk.KEY_Page_Down: 1,
                Gdk.KEY_Up: -12, Gdk.KEY_Down: 12}.get(event.keyval)
        if step:
            self.move(step)
        elif event.keyval == Gdk.KEY_Home:
            self.go_today()
        elif event.keyval == Gdk.KEY_Escape:
            self.app.quit()
        else:
            return False
        return True


def activate(app):
    if getattr(app, "panel", None):
        app.quit()
    else:
        app.panel = Panel(app)


app = Gtk.Application(application_id="local.waybar.calendario")
app.connect("activate", activate)
app.run()
