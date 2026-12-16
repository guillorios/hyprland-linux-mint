"""El cielo que se mueve detras del panel del clima: sol, luna y estrellas, nubes, lluvia, nieve, niebla o tormenta, segun lo que haga afuera."""
import math
import random

import cairo

# Arriba, en medio y abajo. Oscuros a proposito: encima va el texto
DIA, GRIS, LLUVIA, NOCHE = ("1f4fa8", "2f6cbd", "3d78b4"), ("3c5172", "4d6584", "566c86"), ("24344f", "31455f", "3b5069"), ("0a1030", "141c48", "232a5c")
NOCHE_GRIS, TORMENTA, ALBA = ("10162c", "1b2340", "272f4c"), ("171a33", "252747", "34325a"), ("2c3a7d", "8a4b86", "c0694f")


def rgb(x):
    return tuple(int(x[i:i + 2], 16) / 255 for i in (0, 2, 4))


def mezcla(a, b, k):
    return tuple(p + (q - p) * k for p, q in zip(a, b))


def nube(ancho, semilla, tono, fuerza):
    """Una nube hecha de manchas suaves."""
    az, alto = random.Random(semilla), int(ancho * .5)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, ancho, alto)
    c = cairo.Context(s)
    for i in range(16):
        q = (i + .5) / 16
        r = ancho * (.07 + .11 * math.sin(math.pi * q)) * az.uniform(.8, 1.15)
        x, y = ancho * (.16 + .68 * q), alto * .62 - az.uniform(0, 1) * ancho * .12 * math.sin(math.pi * q)
        g = cairo.RadialGradient(x, y - r * .2, 0, x, y, r)
        for p, a in ((0, 1), (.5, .62), (1, 0)):
            g.add_color_stop_rgba(p, *tono, fuerza * a)
        c.set_source(g)
        c.arc(x, y, r, 0, 2 * math.pi)
        c.fill()
    return s


class Cielo:
    def __init__(self, codigo, dia=True, alba=0.0):
        """codigo: el de WMO que da Open-Meteo. alba: 1 justo al salir o ponerse el sol, 0 lejos de eso."""
        c, az = codigo, random.Random(7)
        self.dia, self.tormenta = dia, c >= 95
        self.nieve = c in (71, 73, 75, 77, 85, 86)
        self.niebla = c in (45, 48)
        self.agua = 0 if c < 51 or self.nieve else 45 if c <= 57 else 200 if c in (65, 67, 82) or c >= 95 else 110
        cuantas = {0: 0, 1: 2, 2: 4}.get(c, 8)
        cubierto = c >= 3
        self.astro = 0 if cubierto else (1 if c < 2 else .85)
        colores = TORMENTA if self.tormenta else ((LLUVIA if self.agua or self.nieve else GRIS) if dia else NOCHE_GRIS) if cubierto else DIA if dia else NOCHE
        self.colores = [mezcla(rgb(a), rgb(b), alba * (.25 if cubierto else .8)) for a, b in zip(colores, ALBA)]
        tono = (.62, .68, .80) if cubierto and dia else (1, 1, 1) if dia else (.45, .50, .72)
        tono = mezcla(tono, (1, .72, .62), alba * .6)
        self.nubes = [(nube(az.randint(190, 330), i, tono, .20 if cubierto else .19), az.random(), az.uniform(-.10, .34 if cubierto else .22), az.uniform(3, 8))
                      for i in range(cuantas)]
        self.gotas = [(az.random(), az.random(), az.uniform(.7, 1.3)) for _ in range(90 if self.nieve else self.agua)]
        self.estrellas = [] if dia or cubierto else [(az.random(), az.random() ** 1.4, az.uniform(.4, 1.3), az.random() * 6.3) for _ in range(90)]
        self.rayo = 4.0

    def dibujar(self, c, w, total, h, t, radio=14):
        """Un panel de w x total: el cielo en los primeros h pixeles, que se funde con el fondo oscuro de abajo."""
        c.save()
        c.new_sub_path()
        for x, y, a in ((w - radio, radio, -90), (w - radio, total - radio, 0), (radio, total - radio, 90), (radio, radio, 180)):
            c.arc(x, y, radio, math.radians(a), math.radians(a + 90))
        c.close_path()
        c.clip()
        c.set_source_rgb(34 / 255, 36 / 255, 54 / 255)
        c.paint()
        c.rectangle(0, 0, w, h)
        c.clip()
        c.push_group()
        g = cairo.LinearGradient(0, 0, w * .15, h)
        for p, k in zip((0, .5, 1), self.colores):
            g.add_color_stop_rgb(p, *k)
        c.set_source(g)
        c.paint()
        for x, y, r, f in self.estrellas:
            c.arc(x * w, y * h * .8, r, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, (.45 + .35 * math.sin(t * 1.3 + f)) * (1 - y * .7))
            c.fill()
        if self.astro:
            (self.sol if self.dia else self.luna)(c, w * .50, 66, t)
        for s, x, y, v in self.nubes:
            largo = w + s.get_width()
            c.set_source_surface(s, (x * largo + t * v) % largo - s.get_width(), y * h)
            c.paint()
        if self.niebla:
            for k in range(5):
                y = h * (.10 + .19 * k) + math.sin(t * .25 + k) * 8
                g = cairo.LinearGradient(0, y - 34, 0, y + 34)
                for p, a in ((0, 0), (.5, .16), (1, 0)):
                    g.add_color_stop_rgba(p, .85, .89, .95, a)
                c.set_source(g)
                c.rectangle(0, y - 34, w, 68)
                c.fill()
        if self.nieve:
            for x, y, v in self.gotas:
                yy = (y + t * .07 * v) % 1
                c.arc((x + .02 * math.sin(t * v + y * 9)) % 1 * w, yy * h, 1.1 * v + .5, 0, 2 * math.pi)
                c.set_source_rgba(1, 1, 1, .55)
                c.fill()
        elif self.gotas:
            for x, y, v in self.gotas:
                yy = (y + t * .95 * v) % 1 * (h + 30) - 15
                xx = (x - yy / h * .10) % 1 * w
                c.move_to(xx, yy)
                c.line_to(xx - 2.4 * v, yy + 12 * v)
            c.set_source_rgba(.75, .87, 1, .30)
            c.set_line_width(1.1)
            c.stroke()
        if self.tormenta:                       # un resplandor suave de vez en cuando, sin parpadeos
            q = t % 9 - self.rayo
            if 0 < q < 1.6:
                a = min(q / .25, 1) * math.exp(-max(0, q - .25) * 3) * .38
                g = cairo.RadialGradient(w * .55, 0, 0, w * .55, 0, w * .6)
                g.add_color_stop_rgba(0, .85, .82, 1, a)
                g.add_color_stop_rgba(1, .85, .82, 1, 0)
                c.set_source(g)
                c.paint()
        g = cairo.LinearGradient(0, 0, 0, h)    # sombra para que se lean los numeros
        for p, a in ((0, .06), (1, .20)):
            g.add_color_stop_rgba(p, .03, .05, .12, a)
        c.set_source(g)
        c.paint()
        c.pop_group_to_source()
        g = cairo.LinearGradient(0, h - 46, 0, h)
        g.add_color_stop_rgba(0, 0, 0, 0, 1)
        g.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.mask(g)
        c.restore()

    def sol(self, c, x, y, t):
        g = cairo.RadialGradient(x, y, 4, x, y, 150)
        for p, a in ((0, .55), (.22, .24), (1, 0)):
            g.add_color_stop_rgba(p, 1, .93, .70, a * self.astro)
        c.set_source(g)
        c.arc(x, y, 150, 0, 2 * math.pi)
        c.fill()
        for k in range(16):
            largo = (112 if k % 2 else 74) * (1 + .10 * math.sin(t * .8 + k * 1.7))
            c.save()
            c.translate(x, y)
            c.rotate(k * math.pi / 8 + t * .035)
            g = cairo.LinearGradient(16, 0, largo, 0)
            g.add_color_stop_rgba(0, 1, .95, .78, .50 * self.astro)
            g.add_color_stop_rgba(1, 1, .95, .78, 0)
            c.set_source(g)
            c.move_to(16, -2.6)
            c.line_to(largo, 0)
            c.line_to(16, 2.6)
            c.close_path()
            c.fill()
            c.restore()
        g = cairo.RadialGradient(x - 5, y - 5, 2, x, y, 18)
        g.add_color_stop_rgb(0, 1, .97, .80)
        g.add_color_stop_rgb(1, 1, .82, .38)
        c.set_source(g)
        c.arc(x, y, 18, 0, 2 * math.pi)
        c.fill()

    def luna(self, c, x, y, _t):
        g = cairo.RadialGradient(x, y, 8, x, y, 105)
        g.add_color_stop_rgba(0, .80, .84, 1, .34 * self.astro)
        g.add_color_stop_rgba(.4, .80, .84, 1, .10 * self.astro)
        g.add_color_stop_rgba(1, .80, .84, 1, 0)
        c.set_source(g)
        c.arc(x, y, 105, 0, 2 * math.pi)
        c.fill()
        c.push_group()
        c.arc(x, y, 18, 0, 2 * math.pi)
        c.set_source_rgb(.95, .95, 1)
        c.fill()
        c.set_operator(cairo.OPERATOR_DEST_OUT)
        c.arc(x + 9, y - 6, 16, 0, 2 * math.pi)
        c.fill()
        c.pop_group_to_source()
        c.paint()
