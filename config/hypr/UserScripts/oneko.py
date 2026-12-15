#!/usr/bin/python3
"""Oneko para Hyprland: el gatito que persigue el raton.

El oneko original es de X11 y en Wayland no puede ver el puntero, asi que este
usa sus mismos dibujos en una ventanita por encima de todo que deja pasar los clics.
"""
import os, socket, math
os.environ["GDK_BACKEND"] = "wayland"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, GtkLayerShell as LS
import cairo

TAM, PASO, TICK = 32, 14, 125
DIBUJOS = os.path.expanduser("~/.local/share/mascota/neko")
SOCK = f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket.sock"
# Angulo (0 = derecha, en sentido horario) -> dibujo
RUMBOS = ["right", "dwright", "down", "dwleft", "left", "upleft", "up", "upright"]


def puntero():
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(0.5)
        s.connect(SOCK)
        s.sendall(b"cursorpos")
        x, y = s.recv(64).decode().split(",")
    return int(float(x)), int(float(y))


class Gato(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.img = {f[:-4]: GdkPixbuf.Pixbuf.new_from_file(f"{DIBUJOS}/{f}") for f in os.listdir(DIBUJOS)}
        self.set_app_paintable(True)
        self.set_visual(self.get_screen().get_rgba_visual())
        self.set_size_request(TAM, TAM)
        LS.init_for_window(self)
        LS.set_namespace(self, "mascota")
        LS.set_layer(self, LS.Layer.OVERLAY)
        LS.set_exclusive_zone(self, -1)
        for b in (LS.Edge.LEFT, LS.Edge.TOP):
            LS.set_anchor(self, b, True)
        self.connect("draw", self.dibujar)
        self.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))
        self.disp = Gdk.Display.get_default()
        self.x, self.y = puntero()
        self.monitor = None
        self.quieto = 0          # ticks sin moverse; None = corriendo
        self.t = 0
        self.dibujo = "mati2"
        self.colocar()
        self.show_all()
        GLib.timeout_add(TICK, self.tick)

    def colocar(self):
        m = self.disp.get_monitor_at_point(int(self.x), int(self.y))
        if m is None:
            return
        if m != self.monitor:
            self.monitor = m
            LS.set_monitor(self, m)
        g = m.get_geometry()
        rx = min(max(int(self.x) - g.x - TAM // 2, 0), g.width - TAM)
        ry = min(max(int(self.y) - g.y - TAM // 2, 0), g.height - TAM)
        LS.set_margin(self, LS.Edge.LEFT, rx)
        LS.set_margin(self, LS.Edge.TOP, ry)

    def tick(self):
        try:
            px, py = puntero()
        except OSError:
            Gtk.main_quit()      # Hyprland se cerro
            return False
        self.t += 1
        dx, dy = px - 30 - self.x, py + 14 - self.y    # se sienta al lado del puntero, sin taparlo
        dist = math.hypot(dx, dy)
        antes = self.dibujo
        if dist > (PASO if self.quieto is None else 40):
            if self.quieto is not None and self.quieto >= 0:
                self.quieto = -3 if self.quieto > 8 else None   # despertarse
            if self.quieto is not None:
                self.quieto = self.quieto + 1 or None
                self.dibujo = "awake"
            else:
                paso = min(PASO, dist)
                self.x += dx / dist * paso
                self.y += dy / dist * paso
                rumbo = RUMBOS[round(math.degrees(math.atan2(dy, dx)) / 45) % 8]
                self.dibujo = f"{rumbo}{self.t % 2 + 1}"
                self.colocar()
        else:
            self.quieto = 0 if self.quieto is None or self.quieto < 0 else self.quieto + 1
            self.dibujo = self.descanso(self.quieto)
        if self.dibujo != antes:
            self.queue_draw()
        return True

    def descanso(self, n):
        if n < 8:
            return "mati2"                          # sentado
        if n < 18:
            return "jare2" if n % 2 else "mati2"    # se lava
        if n < 26:
            return f"kaki{n % 2 + 1}"               # se rasca
        if n < 32:
            return "mati3"                          # bosteza
        return f"sleep{n // 8 % 2 + 1}"             # duerme

    def dibujar(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        Gdk.cairo_set_source_pixbuf(cr, self.img[self.dibujo], 0, 0)
        cr.paint()
        return True


Gato()
Gtk.main()
