#!/usr/bin/python3
"""Carrusel para elegir el fondo de pantalla. Otra vez lo cierra.

Flechas o rueda: pasar   Intro o clic: poner   Escribir: buscar por nombre   Esc: cerrar
Arriba se eligen todos, los estaticos o los que tienen movimiento (los GIF y los de FondosVivos.json).
Cambia el fondo con swww y los colores del escritorio con wallust, en la pantalla donde se abre o en todas.
"""
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ["GDK_BACKEND"] = "wayland"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
import cairo
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell as Layer, Pango, PangoCairo
from PIL import Image, ImageOps
from Traduccion import tr

CARPETAS = [Path(os.environ.get("WALLPAPERS") or Path.home() / "Wallpapers")]   # la primera que exista
TIPOS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff"}
MINIATURAS = Path.home() / ".cache/fondos-miniaturas"
GUIONES = Path.home() / ".config/hypr/scripts"
COLORES = Path.home() / ".config/waybar/wallust/colors-waybar.css"
ANCHO, ALTO = 1240, 430              # del panel
CW, CH = 416, 234                    # de la imagen del centro
LADOS = 4                            # imagenes a cada lado
TRANSICION = "--transition-fps 60 --transition-type any --transition-duration 2 --transition-bezier .43,1.19,1,.4".split()


def con_vida():
    """Nombres de los fondos a los que FondoVivo.py les da movimiento."""
    try:
        return set(json.loads((Path(__file__).resolve().parent / "FondosVivos.json").read_text()))
    except (OSError, ValueError):
        return set()


def color(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def mezcla(a, b, k):
    return tuple(x * (1 - k) + y * k for x, y in zip(a, b))


def paleta():
    c = {"foreground": "#dcebf3", "background": "#191a1f", "color13": "#e067b6", "color14": "#7dcae0"}
    try:
        c.update(re.findall(r"@define-color (\w+) (#\w{6})", COLORES.read_text()))
    except OSError:
        pass
    vivo = color(c["color13"])
    return {"texto": mezcla(color(c["foreground"]), (1, 1, 1), .35), "vivo": vivo, "otro": color(c["color14"]),
            "base": mezcla(mezcla(color(c["background"]), (0, 0, 0), .35), vivo, .12)}


def hypr(q):
    return json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=3))


def actuales():
    """{pantalla: imagen} de lo que se ve ahora."""
    try:
        t = subprocess.check_output(["swww", "query"], text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return {}
    return dict(re.findall(r"^:? ?([^:\s]+): .*displaying: image: (.+)$", t, re.M))


def miniatura(ruta):
    """Copia pequeña en la cache; solo se hace la primera vez."""
    clave = hashlib.md5(f"{ruta}{ruta.stat().st_mtime_ns}".encode()).hexdigest()
    m = MINIATURAS / f"{clave}.jpg"
    if not m.exists():
        with Image.open(ruta) as i:
            i.draft("RGB", (CW * 2, CH * 2))
            i = ImageOps.fit(i.convert("RGB"), (CW * 3 // 2, CH * 3 // 2), Image.BILINEAR)
        tmp = m.with_suffix(f".{threading.get_ident()}")
        i.save(tmp, "JPEG", quality=88)
        tmp.replace(m)
    return str(m)


def poner(ruta, pantallas):
    """Sigue solo aunque se cierre el carrusel."""
    guion = 'pkill mpvpaper; pkill swaybg; pkill hyprpaper; pgrep -x swww-daemon >/dev/null || (swww-daemon --format xrgb & sleep 1)\n' \
            'img="$1"; guiones="$2"; salidas="$3"; shift 3; swww img -o "$salidas" "$img" "$@"\n' \
            '"$guiones/WallustSwww.sh" "$img"; sleep 2; "$guiones/Refresh.sh"'
    subprocess.Popen(["bash", "-c", guion, "fondos", str(ruta), str(GUIONES), ",".join(pantallas), *TRANSICION],
                     start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def redondo(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def poligono(c, puntos, r):
    """Cuadrilatero con las esquinas redondeadas."""
    n = len(puntos)
    c.new_sub_path()
    for i, p in enumerate(puntos):
        for q, usar in ((puntos[i - 1], c.line_to), (puntos[(i + 1) % n], None)):
            d = math.dist(p, q) or 1
            k = min(r / d, .5)
            z = (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)
            usar(*z) if usar else c.curve_to(*c.get_current_point(), *p, *z)
    c.close_path()


class Carrusel(Gtk.Application):
    ventana = None

    def do_activate(self):
        if self.ventana:
            return self.quit()
        carpeta = next((c for c in CARPETAS if c.is_dir()), CARPETAS[-1])
        self.todas = sorted((f for f in carpeta.rglob("*") if f.suffix.lower() in TIPOS and f.is_file()),
                            key=lambda f: f.name.lower())
        if not self.todas:
            subprocess.run(["notify-send", "-a", tr("Fondos"), "-i", "preferences-desktop-wallpaper", tr("No hay imágenes"), tr("Guarda tus fondos en {}").format(carpeta)])
            return self.quit()
        MINIATURAS.mkdir(parents=True, exist_ok=True)
        self.col, self.ahora = paleta(), actuales()
        mons = hypr("monitors")
        self.mon = next((m for m in mons if m["focused"]), mons[0])
        self.pantallas, self.en_todas = [m["name"] for m in mons], False
        self.lista, self.busca, self.clase = self.todas, "", "todos"
        vivos = con_vida()
        self.vivos = {f for f in self.todas if f.name in vivos or f.suffix.lower() == ".gif"}
        self.activa = Path(self.ahora.get(self.mon["name"], ""))
        if self.activa in self.vivos:                    # si el puesto se mueve, se abre en su grupo
            self.clase, self.lista = "vivos", [f for f in self.todas if f in self.vivos]
        self.sel = next((i for i, f in enumerate(self.lista) if f == self.activa), 0)
        self.pos, self.antes, self.abre = self.sel - 2.5, None, 0.0      # entra deslizandose
        self.sup, self.pedidas, self.zonas, self.encima = {}, set(), [], None
        self.cola = threading.Condition()
        self.quiero = []
        for _ in range(4):
            threading.Thread(target=self.cargar, daemon=True).start()

        v = self.ventana = Gtk.ApplicationWindow(application=self, title=tr("Fondos"))
        v.set_app_paintable(True)
        v.set_visual(v.get_screen().get_rgba_visual() or v.get_visual())
        Layer.init_for_window(v)
        Layer.set_namespace(v, "fondos")
        Layer.set_layer(v, Layer.Layer.OVERLAY)
        Layer.set_exclusive_zone(v, -1)
        Layer.set_monitor(v, Gdk.Display.get_default().get_monitor_at_point(self.mon["x"] + 5, self.mon["y"] + 5))
        for lado in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(v, lado, True)
        Layer.set_keyboard_mode(v, Layer.KeyboardMode.EXCLUSIVE)
        a = self.area = Gtk.DrawingArea()
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK
                     | Gdk.EventMask.POINTER_MOTION_MASK)
        a.connect("draw", self.dibujar)
        a.connect("button-press-event", self.clic)
        a.connect("scroll-event", self.rueda)
        a.connect("motion-notify-event", self.mover)
        v.connect("key-press-event", self.tecla)
        v.add(a)
        self.giro = 0
        self.animando = False
        self.pedir()
        v.show_all()
        self.animar()

    # ---------- miniaturas ----------
    def pedir(self):
        """Carga las cercanas, de la mas proxima a la mas lejana, y suelta las demas."""
        cerca = sorted(range(max(0, self.sel - LADOS - 5), min(len(self.lista), self.sel + LADOS + 6)),
                       key=lambda i: abs(i - self.sel))
        rutas = [self.lista[i] for i in cerca]
        self.sup = {r: s for r, s in self.sup.items() if r in rutas}
        with self.cola:
            self.quiero = [r for r in rutas if r not in self.sup and r not in self.pedidas]
            self.cola.notify_all()

    def cargar(self):
        while True:
            with self.cola:
                while not self.quiero:
                    self.cola.wait()
                r = self.quiero.pop(0)
                self.pedidas.add(r)
            try:
                p = GdkPixbuf.Pixbuf.new_from_file(miniatura(r))
            except Exception as e:
                print(r, e, file=sys.stderr)
                p = None
            GLib.idle_add(self.lista_una, r, p)

    def lista_una(self, r, p):
        if p:
            self.pedidas.discard(r)          # si falla queda marcada, para no insistir
            self.sup[r] = Gdk.cairo_surface_create_from_pixbuf(p, 1, None)
        self.area.queue_draw()

    # ---------- movimiento ----------
    def animar(self):
        if not self.animando:
            self.animando, self.antes = True, None
            self.area.add_tick_callback(self.paso)

    def paso(self, _a, reloj):
        t = reloj.get_frame_time() / 1e6
        dt, self.antes = min(.05, t - (self.antes or t - .016)), t
        self.pos += (self.sel - self.pos) * (1 - math.exp(-dt * 11))
        repintar = self.repintar if self.abre >= 1 else self.area.queue_draw
        self.abre = min(1, self.abre + dt * 6)
        repintar()
        if abs(self.sel - self.pos) < .002 and self.abre >= 1:
            self.pos, self.animando = self.sel, False
            return False
        return True

    def repintar(self):
        """Solo el panel: el resto de la pantalla no cambia."""
        W, H = self.area.get_allocated_width(), self.area.get_allocated_height()
        an = min(ANCHO, W - 40)
        self.area.queue_draw_area((W - an) // 2 - 2, (H - ALTO) // 2 - 2, an + 4, ALTO + 4)

    def ir(self, i):
        if not self.lista:
            return
        self.sel = max(0, min(len(self.lista) - 1, i))
        if abs(self.pos - self.sel) > 9:                 # saltos largos: solo el ultimo tramo
            self.pos = self.sel + math.copysign(5, self.pos - self.sel)
        self.pedir()
        self.animar()

    def clasificar(self, clase):
        self.clase = clase
        self.filtrar(self.busca)

    def filtrar(self, texto):
        self.busca = texto
        elegida = self.lista[self.sel] if self.lista else None
        partes = texto.lower().split()
        self.lista = [f for f in self.todas if all(p in f.stem.lower() for p in partes)
                      and (self.clase == "todos" or (f in self.vivos) == (self.clase == "vivos"))]
        if partes and not self.lista and self.clase != "todos":     # no esta en este grupo: se busca en todos
            self.clase = "todos"
            return self.filtrar(texto)
        self.sel = self.lista.index(elegida) if elegida in self.lista else self.lista.index(self.activa) if self.activa in self.lista else 0
        self.pos = self.sel
        self.pedir()
        self.area.queue_draw()

    def aplicar(self):
        if self.lista:
            poner(self.lista[self.sel], self.pantallas if self.en_todas else [self.mon["name"]])
            self.quit()

    def azar(self):
        self.ir(random.randrange(len(self.lista) or 1))

    def cambiar_pantallas(self, todas):
        self.en_todas = todas
        self.area.queue_draw()

    # ---------- entradas ----------
    def tecla(self, _v, e):
        k, ctrl = e.keyval, e.state & Gdk.ModifierType.CONTROL_MASK
        letra = chr(Gdk.keyval_to_unicode(k)) if Gdk.keyval_to_unicode(k) else ""
        if k == Gdk.KEY_Escape:
            self.filtrar("") if self.busca else self.quit()
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.aplicar()
        elif k in (Gdk.KEY_Left, Gdk.KEY_Up):
            self.ir(self.sel - 1)
        elif k in (Gdk.KEY_Right, Gdk.KEY_Down):
            self.ir(self.sel + 1)
        elif k in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            self.ir(self.sel + (10 if k == Gdk.KEY_Page_Down else -10))
        elif k in (Gdk.KEY_Home, Gdk.KEY_End):
            self.ir(0 if k == Gdk.KEY_Home else len(self.lista) - 1)
        elif k == Gdk.KEY_Tab:
            self.azar()
        elif k == Gdk.KEY_BackSpace:
            self.filtrar("" if ctrl else self.busca[:-1])
        elif letra.isprintable() and letra and not ctrl:
            self.filtrar(self.busca + letra)
        return True

    def rueda(self, _a, e):
        hay, dx, dy = e.get_scroll_deltas()
        if not hay:
            dy, dx = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction, 0), 0
        self.giro += dy + dx
        if abs(self.giro) >= .9:
            self.ir(self.sel + int(math.copysign(1, self.giro)))
            self.giro = 0

    def zona(self, x, y):
        return next((z for z in reversed(self.zonas) if z[0] <= x <= z[0] + z[2] and z[1] <= y <= z[1] + z[3]), None)

    def mover(self, _a, e):
        z = self.zona(e.x, e.y)
        nombre = z[4] if z else None
        if nombre != self.encima:
            self.encima = nombre
            puntero = "pointer" if z and z[5] else "default"
            self.ventana.get_window().set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), puntero))
            self.area.queue_draw()

    def clic(self, _a, e):
        z = self.zona(e.x, e.y)
        if not z:
            self.quit()
        elif z[5]:
            z[5]()

    # ---------- dibujo ----------
    def letra(self, c, t, x, y, tam=10.5, peso=500, a=1.0, ancho=None, centro=False, col=None):
        l = PangoCairo.create_layout(c)
        f = Pango.FontDescription("Noto Sans, JetBrainsMono Nerd Font")
        f.set_size(int(tam * Pango.SCALE))
        f.set_weight(peso)
        l.set_font_description(f)
        l.set_text(t, -1)
        if ancho:
            l.set_width(int(ancho * Pango.SCALE))
            l.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        w, h = l.get_pixel_size()
        c.set_source_rgba(*(col or self.col["texto"]), a)
        c.move_to(x - w / 2 if centro else x, y - h / 2)
        PangoCairo.show_layout(c, l)
        return w

    def pastilla(self, c, t, x, y, nombre, accion, activo=False, derecha=False):
        l = PangoCairo.create_layout(c)
        l.set_font_description(Pango.FontDescription("Noto Sans, JetBrainsMono Nerd Font Medium 10.5"))
        l.set_text(t, -1)
        tw, th = l.get_pixel_size()
        w, h = tw + 26, 32
        x = x - w if derecha else x
        redondo(c, x, y - h / 2, w, h, 16)
        if activo:
            c.set_source_rgba(*self.col["vivo"], .85)
        else:
            c.set_source_rgba(1, 1, 1, .2 if self.encima == nombre else .08)
        c.fill()
        c.set_source_rgba(*((1, 1, 1) if activo else self.col["texto"]), 1)
        c.move_to(x + 13, y - th / 2)
        PangoCairo.show_layout(c, l)
        self.zonas.append((x, y - h / 2, w, h, nombre, accion))
        return w

    def carta(self, c, i, cx, cy):
        d = i - self.pos
        m, lado = abs(d), math.copysign(1, d)
        giro = min(m, 1)                                   # 0 de frente, 1 de lado
        x = cx + lado * (262 * giro + 104 * max(0, m - 1))
        esc = 1 - .13 * giro - .085 * max(0, m - 1)
        w, h = CW * esc * (1 - .42 * giro), CH * esc
        fuga = .13 * giro                                  # el borde de afuera se aleja
        hi, hd = (h * (1 - fuga), h) if lado < 0 else (h, h * (1 - fuga))
        x0, x1 = x - w / 2, x + w / 2
        velo = max(0, min(1, LADOS + .6 - m))              # se desvanecen en los extremos
        if velo <= 0:
            return
        forma = [(x0, cy - hi / 2), (x1, cy - hd / 2), (x1, cy + hd / 2), (x0, cy + hi / 2)]
        r = 18 * esc
        for k in (5, 3, 1):                          # sombra
            poligono(c, [(p[0], p[1] + 4) for p in forma], r)
            c.set_source_rgba(0, 0, 0, .09 * velo)
            c.set_line_width(k * 5)
            c.stroke()
        c.save()
        poligono(c, forma, r)
        c.clip()
        c.set_source_rgba(*mezcla(self.col["base"], (1, 1, 1), .08), velo)
        c.paint()
        s = self.sup.get(self.lista[i])
        if s:
            iw, ih = s.get_width(), s.get_height()
            uw = iw * (1 - .30 * giro)                     # de lado se ve el centro de la imagen
            u0 = (iw - uw) / 2
            n = 1 if giro < .01 else max(6, int(w / 14))    # tiras verticales: dan la perspectiva
            for k in range(n):
                a, b = k / n, (k + 1) / n
                alto = (hi + (hd - hi) * (a + b) / 2) * 1.012
                c.save()
                c.rectangle(x0 + w * a - (.5 if k else 0), cy - h, w / n + 1, 2 * h)
                c.clip()
                c.translate(x0 - u0 * w / uw, cy - alto / 2)
                c.scale(w / uw, alto / ih)
                c.set_source_surface(s, 0, 0)
                c.get_source().set_filter(cairo.FILTER_BILINEAR)
                c.paint_with_alpha(velo)
                c.restore()
        c.set_source_rgba(*mezcla(self.col["base"], (0, 0, 0), .4), min(.72, .34 * giro + .13 * max(0, m - 1)) * velo)
        c.paint()
        c.restore()
        if m < .5:
            brillo = 1 - m * 2
            for g, al in ((11, .10), (7, .16), (2.5, 1)):
                poligono(c, forma, r)
                c.set_source_rgba(*self.col["vivo"], al * brillo)
                c.set_line_width(g)
                c.stroke()
        else:
            poligono(c, forma, r)
            c.set_source_rgba(1, 1, 1, .13 * velo)
            c.set_line_width(1)
            c.stroke()
        if self.lista[i] in self.vivos and m < 2.5:
            a = min(1, 2.5 - m)
            redondo(c, x0 + 12 * esc, cy - h / 2 + 12, 24, 22, 11)
            c.set_source_rgba(*self.col["base"], .80 * a)
            c.fill()
            self.letra(c, "󰐊", x0 + 12 * esc + 12, cy - h / 2 + 23, 10, 700, a, centro=True, col=self.col["vivo"])
        if self.lista[i] == self.activa and m < 1.5:
            redondo(c, x1 - 72 * esc, cy - h / 2 + 12, 60, 22, 11)
            c.set_source_rgba(*self.col["vivo"], .95 * (1 - m / 1.5))
            c.fill()
            self.letra(c, tr("Puesto"), x1 - 72 * esc + 30, cy - h / 2 + 23, 8.5, 700, 1 - m / 1.5, centro=True, col=(1, 1, 1))
        self.zonas.append((x0, cy - h / 2, w, h, f"i{i}", self.aplicar if i == self.sel else lambda: self.ir(i)))

    def dibujar(self, a, c):
        W, H = a.get_allocated_width(), a.get_allocated_height()
        c.set_operator(cairo.OPERATOR_SOURCE)
        sube = 1 - (1 - self.abre) ** 3
        c.set_source_rgba(0, 0, 0, .32 * sube)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        an = min(ANCHO, W - 40)
        x, y = (W - an) / 2, (H - ALTO) / 2 + 18 * (1 - sube)
        self.zonas = [(x, y, an, ALTO, "panel", None)]
        c.push_group()
        redondo(c, x, y, an, ALTO, 26)
        c.set_source_rgba(*self.col["base"], .80)
        c.fill_preserve()
        g = cairo.LinearGradient(x, y, x + an, y + ALTO)
        g.add_color_stop_rgba(0, *self.col["vivo"], .20)
        g.add_color_stop_rgba(.5, *self.col["vivo"], 0)
        g.add_color_stop_rgba(1, *self.col["otro"], .10)
        c.set_source(g)
        c.fill_preserve()
        c.set_source_rgba(*self.col["vivo"], .45)
        c.set_line_width(1)
        c.stroke()
        # arriba
        ty = y + 38
        px = x + 26 + self.letra(c, tr("󰸉  Fondos"), x + 26, ty, 14.5, 700) + 22
        if len(self.pantallas) > 1:
            px += self.pastilla(c, tr("Esta pantalla"), px, ty, "esta", lambda: self.cambiar_pantallas(False), not self.en_todas) + 6
            px += self.pastilla(c, tr("Todas"), px, ty, "todas", lambda: self.cambiar_pantallas(True), self.en_todas) + 6
            px += 22
        for clase, nombre in (("todos", tr("Todos")), ("quietos", tr("󰋩  Estáticos")), ("vivos", tr("󰐊  Con movimiento"))):
            px += self.pastilla(c, nombre, px, ty, clase, lambda k=clase: self.clasificar(k), self.clase == clase) + 6
        cerrar = self.pastilla(c, "✕", x + an - 24, ty, "cerrar", self.quit, derecha=True)
        self.pastilla(c, tr("󰒝  Al azar"), x + an - 32 - cerrar, ty, "azar", self.azar, derecha=True)
        # imagenes
        cx, cy = W / 2, y + ALTO / 2 + 4
        c.save()
        c.rectangle(x + 1, y, an - 2, ALTO)
        c.clip()
        cerca = range(max(0, int(self.pos) - LADOS - 1), min(len(self.lista), int(self.pos) + LADOS + 3))
        for i in sorted(cerca, key=lambda i: -abs(i - self.pos)):
            self.carta(c, i, cx, cy)
        c.restore()
        if not self.lista:
            self.letra(c, tr("Ningún fondo se llama así") if self.busca else tr("Aún no hay fondos de este tipo"), cx, cy, 13, 500, .8, centro=True)
        # abajo
        by = y + ALTO - 30
        if self.lista:
            self.letra(c, self.lista[self.sel].stem.replace("_", " ").replace("-", " "), cx, by - 14, 11.5, 600, ancho=None, centro=True)
            self.letra(c, tr("{} de {}").format(self.sel + 1, len(self.lista)), cx, by + 7, 9, 500, .6, centro=True)
        self.letra(c, f"󰍉  {self.busca}▏" if self.busca else tr("󰍉  Escribe para buscar"), x + 26, by, 10, 500, 1 if self.busca else .6, ancho=300)
        ayuda = tr("← →  pasar     Intro  poner     Esc  cerrar")
        l = PangoCairo.create_layout(c)
        l.set_font_description(Pango.FontDescription("Noto Sans Medium 9.5"))
        l.set_text(ayuda, -1)
        self.letra(c, ayuda, x + an - 26 - l.get_pixel_size()[0], by, 9.5, 500, .6)
        c.pop_group_to_source()
        c.paint_with_alpha(sube)


if __name__ == "__main__":
    Carrusel(application_id="local.Fondos").run()
