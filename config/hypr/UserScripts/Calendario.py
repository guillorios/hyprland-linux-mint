#!/usr/bin/python3
"""Calendario desplegable para Waybar, con citas y tareas. Si ya esta abierto, lo cierra.

Rueda o flechas izq/der: mes. Arriba/abajo: anio. Inicio: hoy. Esc: cerrar.
Las citas y tareas salen de las cuentas conectadas al sistema (Agenda.py).
"""
import datetime as dt
import functools
import json
import os
import pickle
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

os.environ["GDK_BACKEND"] = "wayland"
import gi
for lib, ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GtkLayerShell", "0.1")):
    gi.require_version(lib, ver)
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as Layer, Pango
import Agenda
import Barras
import SelectorHora
from Traduccion import DIAS, ES, MESES, dia_mes, dia_mes_corto, tr

WIDTH, LADO = 340, 350          # calendario / citas y tareas
CACHE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "calendario-agenda.pickle")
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
.panel .day { min-width: 40px; min-height: 36px; border-radius: 10px; padding: 0; border: 1px solid transparent; }
.panel .day label { font-size: 14px; }
.panel .elegido { border-color: #bb9af7; }
.panel .holiday label { color: #ff7a93; } .panel .weekend label { color: #ff9e64; }
.panel .other label { color: #565c78; } .panel .today label { color: #1a1b26; }
.panel .today:hover { background: #9dbdff; }
.panel .sub { font-size: 14px; font-weight: bold; }
.panel .hora { color: #7dcfff; }
.panel .vence { color: #ff9e64; font-size: 12px; } .panel .tarde { color: #ff7a93; font-size: 12px; }
.panel .tarea { padding: 4px 6px; } .panel .marca { color: #bb9af7; font-size: 17px; }
.panel .hecha label { color: #7d829b; } .panel .hecha .marca { color: #a6e3a1; }
.panel entry { background: rgba(255,255,255,0.07); color: #fff; caret-color: #fff; border-radius: 10px;
               border: 1px solid rgba(255,255,255,0.18); padding: 5px 10px; }
.panel entry:focus { border-color: #a78bfa; }
.panel .fuerte { background: #6d46b8; } .panel .fuerte:hover, .panel .fuerte:focus { background: #8058d0; }
.panel .mal { color: #ff7a93; font-size: 12px; }
.panel .today { background: #7da6ff; color: #1a1b26; font-weight: bold; }
.panel button { background: transparent; border: none; border-radius: 10px; padding: 6px 10px; }
.panel button:hover, .panel button:focus { background: rgba(255,255,255,0.10); }
.panel button.abrir { padding: 2px 9px; background: rgba(187,154,247,0.16); } .panel button.abrir label { color: #d3bdfb; font-size: 12px; }
.panel button.abrir:hover, .panel button.abrir:focus { background: rgba(187,154,247,0.34); }
.panel separator { background: rgba(255,255,255,0.10); min-height: 1px; }
"""


# Festivos de Colombia (Ley 51 de 1983, en vigor desde 1984)
FIJOS = {(1, 1): tr("Año Nuevo"), (5, 1): tr("Día del Trabajo"), (7, 20): tr("Independencia"),
         (8, 7): tr("Batalla de Boyacá"), (12, 8): tr("Inmaculada Concepción"), (12, 25): tr("Navidad")}
# Estos pasan al lunes siguiente si no caen en lunes
AL_LUNES = {(1, 6): tr("Reyes Magos"), (3, 19): tr("San José"), (6, 29): tr("San Pedro y San Pablo"),
            (8, 15): tr("Asunción de la Virgen"), (10, 12): tr("Día de la Raza"),
            (11, 1): tr("Todos los Santos"), (11, 11): tr("Independencia de Cartagena")}
# Dias desde el Domingo de Pascua
PASCUA = {-3: tr("Jueves Santo"), -2: tr("Viernes Santo"), 43: tr("Ascensión del Señor"),
          64: "Corpus Christi", 71: tr("Sagrado Corazón")}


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
        self.day, self.picked = self.today, False       # dia elegido / lo eligio el usuario
        self.citas, self.tareas, self.hechas = {}, None, []
        self.hilo, self.agenda, self.mal = ThreadPoolExecutor(1), None, False
        try:
            with open(CACHE, "rb") as f:                # lo de la ultima vez, mientras carga
                self.citas = pickle.load(f)
        except Exception:
            pass
        self.build()
        self.refresh()
        self.cargar(sincronizar=True)
        GLib.timeout_add_seconds(30, self.tick)

    def build(self):
        screen = Gdk.Screen.get_default()
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

        mon = {"x": 0, "y": 0, "width": 1920, "scale": 1}
        try:
            cur = json.loads(subprocess.check_output(["hyprctl", "cursorpos", "-j"], timeout=2))
            for m in json.loads(subprocess.check_output(["hyprctl", "monitors", "-j"], timeout=2)):
                if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"] and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]:
                    mon = m
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass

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
                win.add(self.content())
            win.show_all()

    def content(self):
        holder = Gtk.EventBox()
        holder.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        holder.connect("button-press-event", lambda *_: True)   # no cerrar al pulsar dentro
        holder.connect("scroll-event", self.on_scroll)
        todo = Gtk.Box(spacing=14)
        todo.get_style_context().add_class("panel")
        holder.add(todo)
        Barras.colocar(holder, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_size_request(WIDTH, -1)
        todo.pack_start(box, False, False, 0)
        todo.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)
        todo.pack_start(self.lado(), True, True, 0)

        head = Gtk.Box()
        self.title = label("", "title")
        head.pack_start(button("«", tr("Año anterior"), lambda: self.move(-12)), False, False, 0)
        head.pack_start(button("‹", tr("Mes anterior"), lambda: self.move(-1)), False, False, 0)
        head.pack_start(self.title, True, True, 0)
        head.pack_start(button("›", tr("Mes siguiente"), lambda: self.move(1)), False, False, 0)
        head.pack_start(button("»", tr("Año siguiente"), lambda: self.move(12)), False, False, 0)
        box.pack_start(head, False, False, 0)
        box.pack_start(Gtk.Separator(), False, False, 0)
        self.grid = Gtk.Grid(column_homogeneous=True, row_spacing=2, column_spacing=2)
        box.pack_start(self.grid, False, False, 0)
        self.names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.pack_start(self.names, False, False, 0)
        box.pack_start(Gtk.Separator(), False, False, 0)
        self.foot = button("", tr("Volver a hoy"), self.go_today)
        box.pack_start(self.foot, False, False, 0)
        return holder

    # ---------- citas y tareas ----------
    def lado(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        v.set_size_request(LADO, -1)
        self.dia = label("", "sub", xalign=0, margin_top=6)
        self.lista_citas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.lista_tareas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.b_nuevo = button("󰑐", tr("Actualizar ahora"), self.actualizar)
        v.pack_start(self.cabeza(self.dia, "calendario", tr("Abrir el calendario en este día"), self.b_nuevo), False, False, 0)
        v.pack_start(self.rodante(self.lista_citas, 130), False, False, 0)
        v.pack_start(Gtk.Separator(), False, False, 0)
        v.pack_start(self.cabeza(label(tr("󰄲  Tareas"), "sub", xalign=0), "tareas", tr("Abrir la aplicación de tareas")), False, False, 0)
        self.r_tareas = self.rodante(self.lista_tareas, 170)
        v.pack_start(self.r_tareas, True, True, 0)
        v.pack_start(Gtk.Separator(), False, False, 0)
        self.nuevo = Gtk.Entry(placeholder_text=tr("Nueva tarea o cita…"))
        self.nuevo.connect("activate", lambda *_: self.agregar(cita=self.con_hora))
        self.con_hora = False
        self.hora = SelectorHora.Hora(lambda: self.poner_hora(True))
        self.hora.set_no_show_all(True)
        for w in self.hora.get_children():
            w.show_all()
        self.b_hora = button("", tr("Elegir la hora, o quitarla"), lambda: self.poner_hora(not self.con_hora))
        self.b_hora.get_style_context().add_class("abrir")
        v.pack_start(self.nuevo, False, False, 0)
        f = Gtk.Box(spacing=8)
        f.pack_start(self.b_hora, True, True, 0)
        for texto, ayuda, cita in ((tr("Tarea"), tr("Guardar como tarea (Enter)"), False), (tr("Cita"), tr("Guardar como cita; sin hora, dura todo el día"), True)):
            b = button(texto, ayuda, lambda cita=cita: self.agregar(cita))
            b.get_style_context().add_class("fuerte")
            f.pack_start(b, False, False, 0)
        v.pack_start(f, False, False, 0)
        v.pack_start(self.hora, False, False, 0)
        self.poner_hora(False)
        self.nota = label("", "dim", xalign=0, ellipsize=Pango.EllipsizeMode.END)
        v.pack_start(self.nota, False, False, 0)
        return v

    def cabeza(self, titulo, que, ayuda, *mas):
        """Titulo con el boton que abre su aplicacion."""
        f = Gtk.Box(spacing=6)
        f.pack_start(titulo, True, True, 0)
        for b in (*mas, button(tr("Abrir  󰏌"), ayuda, lambda: self.abrir(que))):
            b.get_style_context().add_class("abrir")
            b.set_valign(Gtk.Align.CENTER)
            f.pack_start(b, False, False, 0)
        return f

    def abrir(self, que):
        if Agenda.abrir(que, self.day):
            self.app.quit()
        else:
            self.avisar(tr("Esa aplicación no está instalada"), True)

    def actualizar(self):
        self.avisar(tr("Actualizando…"))
        self.cargar(sincronizar=True)

    def poner_hora(self, si):
        """Muestra el reloj en el sitio de algunas tareas, para que el panel no crezca."""
        self.con_hora = si
        self.hora.set_visible(si)
        alto = 87 if si else 170
        self.r_tareas.set_min_content_height(min(alto, self.r_tareas.get_min_content_height()))
        self.r_tareas.set_max_content_height(alto)
        self.r_tareas.set_min_content_height(alto)
        self.b_hora.get_child().set_text(f"󰥔  {self.hora.texto()}  󰅖" if si else tr("󰥔  Poner hora"))

    def rodante(self, hijo, alto):
        s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=alto, max_content_height=alto)
        s.add(hijo)
        s.connect_after("scroll-event", lambda *_: True)    # que no cambie de mes
        return s

    def en_hilo(self, trabajo, listo, fallo=tr("No se pudo conectar con el calendario")):
        """Trabajo lento fuera de la ventana; listo(resultado) vuelve a ella."""
        def correr():
            try:
                if self.agenda is None:
                    self.agenda = Agenda.Agenda()
                r = trabajo(self.agenda)
                GLib.idle_add(lambda: (listo(r), False)[1])
            except Exception as e:
                print(e, file=sys.stderr)
                GLib.idle_add(lambda: (self.avisar(fallo, True), False)[1])
        self.hilo.submit(correr)

    def rango(self):
        a = dt.date(self.year, self.month, 1)
        a -= dt.timedelta(days=a.weekday())
        return a, a + dt.timedelta(days=42)

    def cargar(self, sincronizar=False):
        a, b = self.rango()

        def citas(lista):
            for n in range(42):
                self.citas.pop(a + dt.timedelta(days=n), None)
            for c in lista:
                self.citas.setdefault(c["dia"], []).append(c)
            self.refresh()
            try:
                with open(os.open(CACHE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                    pickle.dump(self.citas, f)
            except OSError:
                pass

        def tareas(lista):
            self.tareas = lista
            self.pintar_tareas()
        self.en_hilo(lambda g: g.citas(a, b), citas)
        self.en_hilo(lambda g: g.tareas(), tareas)
        if sincronizar:
            def luego(_):
                for s in (3, 8):
                    GLib.timeout_add_seconds(s, lambda: (self.cargar(), False)[1])
                self.en_hilo(lambda g: g.atascada(), al_dia)

            def al_dia(mal):
                self.mal = mal
                GLib.timeout_add_seconds(3, lambda: (self.avisar(), False)[1])
            self.en_hilo(lambda g: g.sincronizar(), luego)

    def avisar(self, texto="", mal=False):
        if not texto and self.mal and not self.picked:
            texto, mal = tr("Google no acepta un cambio: puede faltar lo nuevo"), True
        e = self.nota.get_style_context()
        (e.add_class if mal else e.remove_class)("mal")
        if not texto:
            d = self.day
            texto = tr("Para el {} {}").format(DIAS[d.weekday()], dia_mes(d)) if self.picked \
                else tr("Elige un día para ponerle fecha")
        self.nota.set_text(texto)

    def elegir(self, dia):
        self.day, self.picked = dia, True
        if (dia.year, dia.month) != (self.year, self.month):
            self.year, self.month = dia.year, dia.month
            self.cargar()
        self.refresh()

    def agregar(self, cita):
        texto = self.nuevo.get_text().strip()
        if not texto:
            self.nuevo.grab_focus()
            return self.avisar(tr("Escribe primero qué hay que hacer"), True)
        if self.con_hora and not cita:
            return self.avisar(tr("Las tareas no llevan hora: usa Cita"), True)
        hora = self.hora.hora() if self.con_hora else None
        dia = self.day
        if cita:
            t = dt.datetime.combine(dia, hora).timestamp() if hora else None
            trabajo = lambda g: g.crear_cita(texto, dia, t)
        else:
            trabajo = lambda g, d=dia if self.picked else None: g.crear_tarea(texto, d)

        def listo(_):
            self.avisar(tr("Guardado"))
            self.cargar()
        self.nuevo.set_text("")
        self.poner_hora(False)
        self.avisar(tr("Guardando…"))
        self.en_hilo(trabajo, listo, tr("No se pudo guardar «{}»").format(texto))

    def marcar(self, t):
        t["hecha"] = not t.get("hecha")
        if t["hecha"]:
            self.hechas.append(t)
        else:
            self.hechas.remove(t)
        self.pintar_tareas()
        self.en_hilo(lambda g, h=t["hecha"]: g.marcar(t, h), lambda _: None, tr("No se pudo guardar el cambio"))

    def pintar_citas(self):
        d = self.day
        cerca = {0: tr("Hoy, "), 1: tr("Mañana, "), -1: tr("Ayer, ")}.get((d - self.today).days, "")
        self.dia.set_text(f"{cerca}{DIAS[d.weekday()]} {d.day}" if cerca else
                          f"{DIAS[d.weekday()].capitalize()}{'' if ES else ','} {dia_mes(d)}")
        for w in self.lista_citas.get_children():
            w.destroy()
        for c in self.citas.get(d, []):
            f = Gtk.Box(spacing=10)
            barra = label("", margin_top=1)
            barra.set_markup(f"<span color='{c['color'][:7]}'>┃</span>")
            f.pack_start(barra, False, False, 0)
            h = time.strftime("%I:%M %p", time.localtime(c["t"])).lstrip("0") if c["t"] else tr("Todo el día")
            f.pack_start(label(h, "hora", xalign=0, width_chars=11), False, False, 0)
            f.pack_start(label(c["texto"], xalign=0, ellipsize=Pango.EllipsizeMode.END, tooltip_text=c["texto"]), True, True, 0)
            self.lista_citas.pack_start(f, False, False, 0)
        if not self.citas.get(d):
            self.lista_citas.pack_start(label(tr("Sin citas este día"), "dim", xalign=0), False, False, 0)
        self.lista_citas.show_all()

    def pintar_tareas(self):
        for w in self.lista_tareas.get_children():
            w.destroy()
        ids = {id(t) for t in self.hechas}
        uids = {t["comp"].get_uid() for t in self.hechas}
        visibles = [t for t in self.tareas or [] if id(t) not in ids and t["comp"].get_uid() not in uids] + self.hechas
        for t in visibles:
            f = Gtk.Box(spacing=8)
            f.pack_start(label("󰄲" if t.get("hecha") else "󰄱", "marca"), False, False, 0)
            e = label("", xalign=0, ellipsize=Pango.EllipsizeMode.END, tooltip_text=t["texto"])
            x = GLib.markup_escape_text(t["texto"])
            e.set_markup(f"<s>{x}</s>" if t.get("hecha") else x)
            f.pack_start(e, True, True, 0)
            if t["vence"] and not t.get("hecha"):
                n = (t["vence"] - self.today).days
                cuando = {0: tr("hoy"), 1: tr("mañana"), -1: tr("ayer")}.get(n) or \
                    (f"{DIAS[t['vence'].weekday()][:3]} {t['vence'].day}" if 0 < n < 7 else
                     dia_mes_corto(t["vence"]))
                f.pack_start(label(cuando, "tarde" if n < 0 else "vence"), False, False, 0)
            b = Gtk.Button(tooltip_text=tr("Marcar como pendiente") if t.get("hecha") else tr("Marcar como hecha"))
            b.add(f)
            b.get_style_context().add_class("tarea")
            if t.get("hecha"):
                b.get_style_context().add_class("hecha")
            b.connect("clicked", lambda _b, t=t: self.marcar(t))
            self.lista_tareas.pack_start(b, False, False, 0)
        if not visibles:
            self.lista_tareas.pack_start(label(tr("Cargando…") if self.tareas is None else tr("Nada pendiente"), "dim", xalign=0), False, False, 0)
        self.lista_tareas.show_all()

    def refresh(self):
        self.pintar_citas()
        self.pintar_tareas()
        self.avisar()
        t = self.today
        self.title.set_text(f"{MESES[self.month - 1].capitalize()} {self.year}")
        self.foot.get_child().set_text(tr("Hoy: {}, {}").format(DIAS[t.weekday()], dia_mes(t)))
        for child in self.grid.get_children():
            child.destroy()
        for col, name in enumerate(tr("Lu Ma Mi Ju Vi Sá Do").split()):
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
            if day == self.day:
                classes.append("elegido")
            colores = list(dict.fromkeys(x["color"][:7] for x in self.citas.get(day, [])))[:3]
            puntos = " ".join(f"<span color='{'#1a1b26' if day == t else k}'>●</span>" for k in colores) or " "
            e = label("", justify=Gtk.Justification.CENTER)
            e.set_markup(f"{day.day}\n<span size='5000'>{puntos}</span>")
            b = Gtk.Button()
            b.add(e)
            for k in classes:
                b.get_style_context().add_class(k)
            b.connect("clicked", lambda _b, day=day: self.elegir(day))
            self.grid.attach(b, i % 7, 1 + i // 7, 1, 1)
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
            self.cargar()

    def go_today(self):
        self.year, self.month = self.today.year, self.today.month
        self.day, self.picked = self.today, False
        self.refresh()
        self.cargar()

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

    def on_key(self, w, event):
        if isinstance(w.get_focus(), Gtk.Entry) and event.keyval != Gdk.KEY_Escape:
            return False                    # se esta escribiendo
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


if __name__ == "__main__":
    app = Gtk.Application(application_id="local.waybar.calendario")
    app.connect("activate", activate)
    app.run()
    sys.stdout.flush()
    threading.Thread(target=lambda: (time.sleep(20), os._exit(0)), daemon=True).start()   # por si la red no responde
    if getattr(app, "panel", None):
        app.panel.hilo.shutdown(wait=True)      # termina de guardar lo pendiente
