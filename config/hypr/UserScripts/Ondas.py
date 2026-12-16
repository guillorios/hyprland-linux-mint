"""Ondas psicodelicas al ritmo de lo que suena, como las de Winamp, para el control de Musica.py.

El truco: cada cuadro se pinta sobre el anterior, un poco agrandado, girado y desvanecido, y encima va la onda del sonido.
Un clic cambia de efecto (la rueda tambien) y queda guardado. Oye la salida de sonido con parec; no graba nada.
"""
import array
import cmath
import colorsys
import math
import os
import random
import subprocess
from pathlib import Path

import cairo
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk
from Traduccion import tr

ELEGIDO = Path.home() / ".config/escritorio/ondas"
RITMO, MUESTRAS, PUNTOS, BANDAS = 22050, 512, 96, 28
GIROS = {}
n = 2
while n <= MUESTRAS:
    GIROS[n] = [cmath.exp(-2j * math.pi * k / n) for k in range(n // 2)]
    n *= 2
VENTANA = [.5 - .5 * math.cos(2 * math.pi * i / MUESTRAS) for i in range(MUESTRAS)]
CORTES = [round(1.5 * (MUESTRAS * .36 / 1.5) ** (i / BANDAS)) for i in range(BANDAS + 1)]        # de graves a agudos


def fft(x):
    n = len(x)
    if n == 1:
        return x
    a, b = fft(x[::2]), [g * v for g, v in zip(GIROS[n], fft(x[1::2]))]
    return [p + q for p, q in zip(a, b)] + [p - q for p, q in zip(a, b)]


def color(h, v=1.0, s=.85):
    return colorsys.hsv_to_rgb(h % 1, s, v)


class Sonido:
    """Lo que suena ahora: onda (-1 a 1), bandas (0 a 1) y golpe (0 a 1, salta con los graves)."""

    def __init__(self):
        self.cola = array.array("h", bytes(MUESTRAS * 4))
        self.onda, self.bandas = [0.0] * PUNTOS, [0.0] * BANDAS
        self.tope, self.techo, self.media, self.golpe, self.resto = .05, .05, 0.0, 0.0, b""
        self.oye, self.callado = None, 0.0

    def abrir(self):
        try:
            self.oye = subprocess.Popen(["setpriv", "--pdeathsig", "TERM", "parec", "-d", "@DEFAULT_MONITOR@", "--format=s16le", f"--rate={RITMO}",
                                         "--channels=1", "--latency-msec=25", "--client-name=ondas"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            os.set_blocking(self.oye.stdout.fileno(), False)
        except OSError:
            self.oye = None

    def cerrar(self):
        if self.oye:
            self.oye.kill()
            self.oye.wait()
            self.oye = None

    def leer(self):
        try:
            datos = self.resto + (os.read(self.oye.stdout.fileno(), 1 << 17) if self.oye else b"")
        except BlockingIOError:
            datos = self.resto
        pares = len(datos) // 2 * 2
        self.resto = datos[pares:]
        if pares:
            self.callado = 0.0
            self.cola.frombytes(datos[:pares])
            del self.cola[:-MUESTRAS * 2]

    def medir(self, dt):
        self.callado += dt
        if self.callado > .25:                  # en pausa no llega nada: se va quedando en silencio
            self.cola = array.array("h", [int(v * .8) for v in self.cola])
        x = [v / 32768 for v in self.cola]
        # Empieza donde la onda sube por el centro, para que no tiemble
        i = next((i for i in range(1, MUESTRAS) if x[i - 1] < 0 <= x[i]), 0)
        self.tope = max(max(map(abs, x)), self.tope * math.exp(-dt * .5), .02)
        salto = MUESTRAS / PUNTOS
        nueva = [x[i + int(k * salto)] / self.tope for k in range(PUNTOS)]
        nueva = [(a + 2 * b + d) / 4 for a, b, d in zip(nueva[:1] + nueva, nueva, nueva[1:] + nueva[-1:])]
        self.onda = [a * .35 + b * .65 for a, b in zip(self.onda, nueva)]
        f = fft([a * b for a, b in zip(x[-MUESTRAS:], VENTANA)])
        alto = [max(abs(z) for z in f[a:max(b, a + 1)]) * (1 + 2.2 * k / BANDAS) for k, (a, b) in enumerate(zip(CORTES, CORTES[1:]))]
        self.techo = max(max(alto), self.techo * math.exp(-dt * .4), .5)
        baja = math.exp(-dt * 5)
        self.bandas = [max((v / self.techo) ** .7, a * baja) for a, v in zip(self.bandas, alto)]
        bajo = sum(alto[:5]) / 5 / self.techo
        if bajo > self.media * 1.35 + .04:
            self.golpe = 1.0
        self.media += (bajo - self.media) * min(1, dt * 3)
        self.golpe *= math.exp(-dt * 4.5)


# ---------------- efectos: (c, ancho, alto, sonido, hora, propio) ----------------
def trazo(c, tono, v=1.0, grueso=2.0):
    """Pinta el camino con resplandor."""
    camino = c.copy_path()
    for g, a in ((grueso * 4, .10), (grueso * 2, .25), (grueso, .85)):
        c.new_path()
        c.append_path(camino)
        c.set_source_rgba(*color(tono, v, 1 if g > grueso else .78), a)
        c.set_line_width(g)
        c.stroke()


def ondas(c, w, h, s, t, _p):
    for k in range(3):
        fase = t * (.5 + .2 * k) + k * 2.1
        for i, v in enumerate(s.onda):
            q = i / (PUNTOS - 1)
            orilla = math.sin(math.pi * q)
            c.line_to(w * q, h / 2 + orilla * (v * h * (.40 - .09 * k) + math.sin(q * 7 + fase) * h * .13))
        trazo(c, t * .11 + k * .17, 1 - .10 * k, 2.2 - .4 * k)


def tunel(c, w, h, s, t, _p):
    r = h * (.17 + .09 * s.golpe)
    for k in (1, -1):
        for i in range(PUNTOS + 1):
            j = i % PUNTOS
            mezcla = min(1, j / 10, (PUNTOS - j) / 10)           # para que la vuelta cierre
            a = 2 * math.pi * i / PUNTOS * k + t * .6
            rr = r + s.onda[j] * h * .17 * mezcla
            c.line_to(w / 2 + math.cos(a) * rr * 1.5, h / 2 + math.sin(a) * rr)
        trazo(c, t * .33 + (.12 if k < 0 else 0), .9, 1.6)


def flor(c, w, h, s, t, _p):
    petalos = 6
    for k in range(2):
        for i in range(181):
            a = 2 * math.pi * i / 180
            espejo = abs((i * petalos * 2 / 180) % 2 - 1)         # ida y vuelta en cada petalo
            v = s.onda[int(espejo * (PUNTOS // 2 - 1))]
            rr = h * (.15 + .16 * espejo + .14 * abs(v) + .08 * s.golpe) * (1 + .5 * k)
            g = a + t * (.35 if k else -.5)
            c.line_to(w / 2 + math.cos(g) * rr * 1.25, h / 2 + math.sin(g) * rr)
        trazo(c, t * .27 + k * .14, .9, 1.5)


def fuego(c, w, h, s, t, _p):
    lista = s.bandas[::-1] + s.bandas                           # los graves en el centro
    paso = w / len(lista)
    for i, v in enumerate(lista):
        alto = v * h * .42
        c.rectangle(i * paso + 1, h * .86 - alto, paso - 2, alto + 1)
        c.set_source_rgba(*color(t * .06 + abs(i - len(lista) / 2) / len(lista) * .8, 1), .50)
        c.fill()


def estrellas(c, w, h, s, t, p):
    fuerza = sum(s.bandas) / BANDAS
    for _ in range(int(fuerza * 5 + s.golpe * 5)):
        if len(p) < 140:
            a, v = random.random() * 2 * math.pi, .25 + random.random() * .6
            p.append([0.0, 0.0, math.cos(a) * v, math.sin(a) * v, random.random() * .25])
    for e in p:
        e[0] += e[2] * (.010 + .030 * fuerza + .02 * s.golpe)
        e[1] += e[3] * (.010 + .030 * fuerza + .02 * s.golpe)
        e[2], e[3] = e[2] * 1.015 - e[3] * .02, e[3] * 1.015 + e[2] * .02
        lejos = math.hypot(e[0], e[1])
        c.arc(w / 2 + e[0] * w, h / 2 + e[1] * w, .7 + lejos * 5, 0, 2 * math.pi)
        c.set_source_rgba(*color(t * .06 + e[4] + lejos, 1, .6), .9)
        c.fill()
    p[:] = [e for e in p if abs(e[0]) < .52 and abs(e[1]) < .3]
    for i, v in enumerate(s.onda):
        a = 2 * math.pi * i / PUNTOS
        c.line_to(w / 2 + math.cos(a) * h * (.07 + .05 * abs(v)), h / 2 + math.sin(a) * h * (.07 + .05 * abs(v)))
    c.close_path()
    trazo(c, t * .06, 1, 1.4)


# nombre, dibujo, y por segundo: cuanto crece, cuanto gira, cuanto sube y cuanto queda de lo anterior
EFECTOS = ((tr("Ondas"), ondas, 1.9, .25, 0, .06), (tr("Túnel"), tunel, 5.0, .8, 0, .16), (tr("Flor"), flor, 3.2, -.6, 0, .10),
           (tr("Fuego"), fuego, 1.25, 0, 62, .05), (tr("Estrellas"), estrellas, 2.4, .5, 0, .04))


class Ondas(Gtk.DrawingArea):
    def __init__(self, ancho, alto):
        super().__init__()
        self.set_size_request(ancho, alto)
        self.set_tooltip_text(tr("Clic: otro efecto"))
        self.sonido, self.hora, self.antes, self.letrero = Sonido(), random.random() * 20, 0, 0.0
        self.hojas, self.propio = None, []
        try:
            self.cual = int(ELEGIDO.read_text()) % len(EFECTOS)
        except (OSError, ValueError):
            self.cual = 0
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self.dibujar)
        self.connect("button-press-event", lambda _w, e: self.cambiar(-1 if e.button == 3 else 1) if e.type == Gdk.EventType.BUTTON_PRESS else True)
        self.connect("scroll-event", lambda _w, e: self.cambiar({Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction, 0)))
        self.connect("map", lambda *_: self.sonido.oye or self.sonido.abrir())
        self.connect("unmap", lambda *_: self.sonido.cerrar())
        self.connect("destroy", lambda *_: self.sonido.cerrar())
        self.add_tick_callback(self.latido)

    def cambiar(self, n):
        if n:
            self.cual, self.letrero, self.propio = (self.cual + n) % len(EFECTOS), 1.8, []
            try:
                ELEGIDO.parent.mkdir(parents=True, exist_ok=True)
                ELEGIDO.write_text(str(self.cual))
            except OSError:
                pass
        return True

    def latido(self, _w, reloj):
        ahora = reloj.get_frame_time() / 1e6
        dt = ahora - self.antes
        if dt > .021:                           # unos 30 a 45 cuadros por segundo bastan
            self.antes = ahora
            self.sonido.leer()
            self.paso(min(dt, .06))
            self.queue_draw()
        return True

    def paso(self, dt):
        w, h = max(1, self.get_allocated_width()), max(1, self.get_allocated_height())
        if not self.hojas or self.hojas[0].get_width() != w or self.hojas[0].get_height() != h:
            self.hojas = [cairo.ImageSurface(cairo.FORMAT_RGB24, w, h) for _ in range(2)]
        self.hora += dt
        self.letrero = max(0, self.letrero - dt)
        s = self.sonido
        s.medir(dt)
        _, dibujo, crece, gira, sube, queda = EFECTOS[self.cual]
        vieja, nueva = self.hojas
        c = cairo.Context(nueva)
        c.set_source_rgb(0, 0, 0)
        c.paint()
        c.save()
        c.translate(w / 2, h / 2 - sube * dt)
        k = crece ** dt * (1 + .012 * s.golpe)
        c.scale(k, k)
        c.rotate(gira * dt * math.sin(self.hora * .23))
        c.set_source_surface(vieja, -w / 2, -h / 2)
        c.paint_with_alpha(queda ** dt)
        c.restore()
        c.set_operator(cairo.OPERATOR_SCREEN)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        dibujo(c, w, h, s, self.hora, self.propio)
        self.hojas = [nueva, vieja]

    def dibujar(self, _w, c):
        w, h, r = self.get_allocated_width(), self.get_allocated_height(), 12
        c.new_sub_path()
        for x, y, a in ((w - r, r, -90), (w - r, h - r, 0), (r, h - r, 90), (r, r, 180)):
            c.arc(x, y, r, math.radians(a), math.radians(a + 90))
        c.close_path()
        c.clip_preserve()
        if self.hojas:
            c.set_source_surface(self.hojas[0], 0, 0)
            c.paint()
        c.set_source_rgba(.79, .63, 1, .45)
        c.set_line_width(2)
        c.stroke()
        a = min(1, self.letrero * 2)
        if a:
            c.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            c.set_font_size(12)
            e = c.text_extents(EFECTOS[self.cual][0])
            c.rectangle(0, h - 30, w, 30)
            c.set_source_rgba(0, 0, 0, .45 * a)
            c.fill()
            c.move_to((w - e.width) / 2, h - 10)
            c.set_source_rgba(1, 1, 1, a)
            c.show_text(EFECTOS[self.cual][0])
        return True
