"""Control para elegir una hora con flechas o con la rueda del raton, sin escribir. Lo usan Calendario.py y MenuGatico.py."""
import datetime as dt

from gi.repository import Gdk, GLib, Gtk

from Traduccion import tr

CSS = b"""
.reloj-sel { background: rgba(255,255,255,0.05); border: 1px solid rgba(187,154,247,0.30); border-radius: 12px; padding: 2px 8px; }
.reloj-sel label.cifra { font-size: 24px; font-weight: bold; color: #fff; }
.reloj-sel label.medio { font-size: 15px; color: #d3bdfb; }
.reloj-sel button { background: transparent; border: none; padding: 0 10px; min-height: 18px; border-radius: 8px; }
.reloj-sel button label { color: #9d7cf0; font-size: 12px; }
.reloj-sel button:hover, .reloj-sel button:focus { background: rgba(187,154,247,0.22); }
.reloj-sel button:hover label { color: #fff; }
"""
PASO = 5        # minutos por toque


def proxima():
    """La siguiente media hora en punto, en minutos desde la medianoche."""
    n = dt.datetime.now()
    return ((n.hour * 60 + n.minute) // 30 + 1) * 30 % 1440


class Hora(Gtk.Box):
    def __init__(self, cambio=lambda: None):
        super().__init__(spacing=4, halign=Gtk.Align.CENTER)
        estilo = Gtk.CssProvider()
        estilo.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), estilo, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
        self.get_style_context().add_class("reloj-sel")
        self.minutos, self.cambio, self.repite = proxima(), cambio, 0
        self.h = self.columna("cifra", 60, tr("Las horas"))
        puntos = Gtk.Label(label=":")
        puntos.get_style_context().add_class("cifra")
        self.pack_start(puntos, False, False, 0)
        self.m = self.columna("cifra", PASO, tr("Minutos"))
        self.ap = self.columna("medio", 720, tr("Mañana o tarde"))
        self.connect("destroy", lambda *_: self.soltar())
        self.pintar()

    def columna(self, clase, paso, ayuda):
        zona, v = Gtk.EventBox(tooltip_text=ayuda), Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        zona.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        resto = [0.0]

        def rueda(_w, ev):
            hay, _x, y = ev.get_scroll_deltas()
            if not hay:
                y = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(ev.direction, 0)
            resto[0] += y
            while abs(resto[0]) >= 1:
                s = 1 if resto[0] > 0 else -1
                resto[0] -= s
                self.mover(-s * paso)
            return True                         # que el calendario no cambie de mes
        zona.connect("scroll-event", rueda)
        cifra = Gtk.Label(width_chars=2)
        cifra.get_style_context().add_class(clase)
        for texto, signo in (("▲", 1), (None, 0), ("▼", -1)):
            if texto is None:
                v.pack_start(cifra, True, True, 0)
                continue
            b = Gtk.Button()
            b.add(Gtk.Label(label=texto))
            b.connect("button-press-event", self.apretar, signo * paso)
            b.connect("button-release-event", lambda *_: self.soltar())
            b.connect("leave-notify-event", lambda *_: self.soltar())
            b.connect("key-press-event", self.tecla, signo * paso)
            v.pack_start(b, False, False, 0)
        zona.add(v)
        self.pack_start(zona, False, False, 0)
        return cifra

    def tecla(self, _b, ev, n):
        if ev.keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.mover(n)
            return True
        return False

    def apretar(self, _b, ev, n):
        """Un toque mueve un paso; si se deja apretado, sigue."""
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button != 1:
            return False
        self.soltar()
        self.mover(n)

        def seguir():
            self.mover(n)
            return True

        def empezar():
            self.repite = GLib.timeout_add(90, seguir)
            return False
        if abs(n) < 720:
            self.repite = GLib.timeout_add(400, empezar)
        return False

    def soltar(self):
        if self.repite:
            GLib.source_remove(self.repite)
            self.repite = 0
        return False

    def mover(self, n):
        self.minutos = (self.minutos + n) % 1440
        self.pintar()
        self.cambio()

    def pintar(self):
        h, m = divmod(self.minutos, 60)
        self.h.set_text(str(h % 12 or 12))
        self.m.set_text(f"{m:02}")
        self.ap.set_text("PM" if h >= 12 else "AM")

    def hora(self):
        return dt.time(*divmod(self.minutos, 60))

    def texto(self):
        return f"{self.h.get_text()}:{self.m.get_text()} {self.ap.get_text()}"
