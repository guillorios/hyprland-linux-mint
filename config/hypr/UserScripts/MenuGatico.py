#!/usr/bin/python3
"""Menú del texto del gatico: temporizador y pendientes. Si ya está abierto, lo cierra."""
import datetime as dt
import json
import os
import re
import subprocess
import time

os.environ["GDK_BACKEND"] = "wayland"
import gi
for lib, ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GtkLayerShell", "0.1")):
    gi.require_version(lib, ver)
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as Layer, Pango
import TextoGatico as tg
from Traduccion import tr

ANCHO = 340
CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; font-size: 14px; text-shadow: none; box-shadow: none; }
window { background: transparent; }
.panel { background: rgba(26,27,38,0.96); border: 1px solid rgba(255,255,255,0.12);
         border-radius: 14px; padding: 14px; }
.panel label { color: #fff; }
.panel .titulo { font-weight: bold; }
.panel .reloj { font-size: 30px; font-weight: bold; color: #ffd166; }
.panel .descanso { color: #a6e3a1; }
.panel .dim { color: #9aa0b8; font-size: 12px; }
.panel .mal { color: #ff7a93; font-size: 12px; }
.panel .hora { color: #7dcfff; }
.panel button { background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.12);
                border-radius: 10px; padding: 6px 10px; }
.panel button:hover, .panel button:focus { background: rgba(255,255,255,0.16); }
.panel button.fuerte { background: #6d46b8; border-color: #a78bfa; }
.panel button.fuerte:hover, .panel button.fuerte:focus { background: #8058d0; }
.panel entry { background: rgba(255,255,255,0.07); color: #fff; caret-color: #fff; border-radius: 10px;
               border: 1px solid rgba(255,255,255,0.18); padding: 6px 10px; }
.panel entry:focus { border-color: #a78bfa; }
.panel separator { background: rgba(255,255,255,0.10); min-height: 1px; }
"""


def etiqueta(texto, *clases):
    e = Gtk.Label(label=texto, xalign=0)
    e.set_ellipsize(Pango.EllipsizeMode.END)
    for c in clases:
        e.get_style_context().add_class(c)
    return e


def boton(texto, accion, fuerte=False):
    b = Gtk.Button()
    b.add(Gtk.Label(label=texto))
    if fuerte:
        b.get_style_context().add_class("fuerte")
    b.connect("clicked", lambda *_: accion())
    return b


def fila(*cosas):
    f = Gtk.Box(spacing=8, homogeneous=True)
    for c in cosas:
        f.pack_start(c, True, True, 0)
    return f


def leer_hora(s):
    """14:30, 2:30 pm, 3pm o 90 (minutos). Devuelve la hora Unix o None."""
    s = s.strip().lower().replace(".", "")
    if re.fullmatch(r"\d{1,3}( ?min)?", s):
        n = int(re.match(r"\d+", s)[0])
        return time.time() + n * 60 if n else None
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))? ?([ap]m?)?", s)
    if not m:
        return None
    h, mi = int(m[1]), int(m[2] or 0)
    if m[3]:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if m[3][0] == "p" else 0)
    if h > 23 or mi > 59:
        return None
    ahora = dt.datetime.now()
    t = ahora.replace(hour=h, minute=mi, second=0, microsecond=0)
    return (t if t > ahora else t + dt.timedelta(days=1)).timestamp()


class Menu:
    def __init__(self, app):
        self.app, self.fase = app, 0
        pantalla = Gdk.Screen.get_default()
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(pantalla, css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        mon, x = {"x": 0, "y": 0, "width": 1920, "scale": 1}, None
        try:
            cur = json.loads(subprocess.check_output(["hyprctl", "cursorpos", "-j"], timeout=2))
            for m in json.loads(subprocess.check_output(["hyprctl", "monitors", "-j"], timeout=2)):
                if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"] and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]:
                    mon, x = m, cur["x"] - m["x"]
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        ancho = int(mon["width"] / mon["scale"])
        izq = max(8, min(int((ancho if x is None else x) - ANCHO / 2), ancho - ANCHO - 8))
        display = Gdk.Display.get_default()
        propio = display.get_monitor_at_point(mon["x"] + 1, mon["y"] + 1)
        for i in range(display.get_n_monitors()):
            m = display.get_monitor(i)
            w = Gtk.ApplicationWindow(application=app)
            w.set_app_paintable(True)
            w.set_visual(pantalla.get_rgba_visual())
            Layer.init_for_window(w)
            Layer.set_namespace(w, "menu-gatico")
            Layer.set_layer(w, Layer.Layer.OVERLAY)
            Layer.set_monitor(w, m)
            for borde in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                Layer.set_anchor(w, borde, True)
            w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            w.connect("button-press-event", lambda *_: app.quit())
            if m == propio:
                Layer.set_keyboard_mode(w, Layer.KeyboardMode.EXCLUSIVE)
                w.connect("key-press-event", self.tecla)
                w.add(self.contenido(izq))
            w.show_all()
        self.error.hide()
        self.pintar()
        self.texto.grab_focus()
        GLib.timeout_add(500, self.pintar)

    def contenido(self, izq):
        marco = Gtk.EventBox(halign=Gtk.Align.START, valign=Gtk.Align.END, margin_start=izq, margin_bottom=6)
        marco.connect("button-press-event", lambda *_: True)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        caja.get_style_context().add_class("panel")
        caja.set_size_request(ANCHO, -1)
        marco.add(caja)

        caja.add(etiqueta(tr("󰔛  Temporizador"), "titulo"))
        self.hora = etiqueta("", "reloj")
        self.hora.set_xalign(0.5)
        caja.add(self.hora)
        self.parado = fila(boton(f"{tg.TRABAJO} min", lambda: self.reloj(str(tg.TRABAJO)), True),
                           boton("50 min", lambda: self.reloj("50")))
        self.b_pausa = boton(tr("Pausar"), lambda: self.reloj("pausa"), True)
        self.andando = fila(self.b_pausa, boton(tr("Quitar"), lambda: self.reloj("quitar")))
        caja.add(self.parado)
        caja.add(self.andando)
        caja.add(etiqueta(tr("Al terminar, {} minutos de descanso").format(tg.DESCANSO), "dim"))
        caja.add(Gtk.Separator())

        caja.add(etiqueta(tr("󰃰  Anotar un pendiente"), "titulo"))
        self.texto = Gtk.Entry(placeholder_text=tr("¿Qué hay que hacer?"))
        self.texto.connect("activate", lambda *_: self.cuando.grab_focus())
        caja.add(self.texto)
        caja.add(fila(*(boton(n, lambda m=m: self.anotar(time.time() + m * 60))
                        for n, m in (("30 min", 30), ("1 h", 60), ("2 h", 120)))))
        self.cuando = Gtk.Entry(placeholder_text=tr("o una hora: 3:30 pm"), width_chars=10)
        self.cuando.connect("activate", lambda *_: self.a_la_hora())
        f = Gtk.Box(spacing=8)
        f.pack_start(self.cuando, True, True, 0)
        f.pack_start(boton(tr("Guardar"), self.a_la_hora, True), False, False, 0)
        caja.add(f)
        self.error = etiqueta("", "mal")
        caja.add(self.error)

        citas = [c for c in tg.leer(tg.DIR / "agenda.json", []) if c["t"] > time.time()][:3]
        if citas:
            caja.add(Gtk.Separator())
            for c in citas:
                f = Gtk.Box(spacing=10)
                f.pack_start(etiqueta(time.strftime("%I:%M %p", time.localtime(c["t"])).lstrip("0"), "hora"), False, False, 0)
                f.pack_start(etiqueta(c["texto"]), True, True, 0)
                caja.add(f)
        caja.add(boton(tr("Abrir el calendario"), self.calendario))
        return marco

    def reloj(self, orden):
        tg.temporizador(orden)
        if orden in ("quitar", "pausa"):
            self.pintar()
        else:
            self.app.quit()

    def pintar(self):
        d = tg.leer(tg.RELOJ)
        self.parado.set_visible(not d)
        self.andando.set_visible(bool(d))
        self.hora.set_visible(bool(d))
        if d:
            pausa = d.get("pausa")
            s = int(max(0, pausa if pausa is not None else d["fin"] - time.time()))
            self.hora.set_text(f"{s // 60:02}:{s % 60:02}")
            c = self.hora.get_style_context()
            (c.add_class if d["fase"] == "descanso" else c.remove_class)("descanso")
            self.b_pausa.get_child().set_text(tr("Pausar") if pausa is None else tr("Seguir"))
        return True

    def fallo(self, texto, campo):
        self.error.set_text(texto)
        self.error.show()
        campo.grab_focus()

    def a_la_hora(self):
        t = leer_hora(self.cuando.get_text())
        if t is None:
            self.fallo(tr("Escribe la hora así: 3:30 pm o 15:30"), self.cuando)
        else:
            self.anotar(t)

    def anotar(self, t):
        texto = self.texto.get_text().strip()
        if not texto:
            return self.fallo(tr("Escribe primero qué hay que hacer"), self.texto)
        try:
            tg.crear_pendiente(texto, t)
        except Exception as e:
            print(e)
            return self.fallo(tr("No se pudo guardar en el calendario"), self.texto)
        tg.notificar(tr("Anotado"), f"{texto} · {time.strftime('%I:%M %p', time.localtime(t)).lstrip('0')}")
        self.app.quit()

    def calendario(self):
        tg.lanzar("gnome-calendar")
        self.app.quit()

    def tecla(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.app.quit()
            return True
        return False


def activar(app):
    if getattr(app, "menu", None):
        app.quit()
    else:
        app.menu = Menu(app)


if __name__ == "__main__":
    app = Gtk.Application(application_id="local.waybar.menugatico")
    app.connect("activate", activar)
    app.run()
