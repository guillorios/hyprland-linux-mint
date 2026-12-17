#!/usr/bin/python3
"""Da movimiento a algunas partes de un fondo: lluvia detras de las ventanas, luces, parlantes y pantallas.

Dibuja solo esos pedazos, en una capa transparente justo encima de swww. Se detiene si una ventana los tapa o sin cargador.
Las escenas estan en FondosVivos.json, por nombre de archivo, con medidas de una pantalla de 1920x1080.
"""
import fcntl
import json
import math
import os
import random
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import cairo

AQUI = Path(__file__).resolve().parent
FPS, LADO = 25, (1920, 1080)
APAGADO = Path.home() / ".config/escritorio/fondos-quietos"      # si existe, no hay movimiento (Super+C > Escritorio)


def camino(c, puntos):
    c.new_path()
    for p in puntos:
        c.line_to(*p)
    c.close_path()


class Ventana:
    """Un vidrio con lluvia. base: el fondo ya a la medida de la pantalla."""

    def __init__(self, d, base, escala, semilla):
        self.e, az = escala, random.Random(semilla)
        xs, ys = [p[0] for p in d["vidrio"]], [p[1] for p in d["vidrio"]]
        self.x, self.y = math.floor(min(xs)), math.floor(min(ys))
        self.w, self.h = math.ceil(max(xs)) - self.x, math.ceil(max(ys)) - self.y
        W, H = math.ceil(self.w * escala), math.ceil(self.h * escala)
        # mascara: el vidrio menos lo que hay delante
        self.mascara = cairo.ImageSurface(cairo.FORMAT_A8, W, H)
        c = cairo.Context(self.mascara)
        c.scale(escala, escala)
        c.translate(-self.x, -self.y)
        camino(c, d["vidrio"])
        c.fill()
        c.set_operator(cairo.OPERATOR_CLEAR)
        for p in d.get("delante", []):
            camino(c, p)
            c.fill()
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        for linea in d.get("cables", []):
            c.set_line_width(linea["grueso"])
            c.new_path()
            for p in linea["puntos"]:
                c.line_to(*p)
            c.stroke()
        self.mascara.flush()
        self.base = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c = cairo.Context(self.base)
        c.set_source_surface(base, -self.x * escala, -self.y * escala)
        c.paint()
        if d.get("solo_azul"):                      # de esa altura para abajo hay cosas delante: cuenta solo el azul del vidrio
            import numpy as np
            from PIL import Image, ImageFilter
            self.base.flush()
            p = np.ndarray((H, self.base.get_stride() // 4, 4), np.uint8, self.base.get_data())[:, :W].astype(np.int16)
            m = Image.fromarray(((p[..., 0] > p[..., 2] * 1.75) & (p[..., 0] > 62)).astype(np.uint8) * 255)
            m = m.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.7))
            m = np.array(m)
            m[:max(0, round((d["solo_azul"] - self.y) * escala))] = 255
            capa = np.ndarray((H, self.mascara.get_stride()), np.uint8, self.mascara.get_data())[:, :W]
            capa[:] = (capa.astype(np.uint16) * m // 255).astype(np.uint8)
            self.mascara.mark_dirty()
        self.parche = None
        if d.get("borrar_lluvia"):
            self.parche = sin_lluvia(self.base)
            c.set_source_surface(self.parche)
            c.paint()
            self.parche.set_device_scale(escala, escala)
        self.luces = Luces({"zona": [self.x, self.y, self.w, self.h], "luces": d["luces"]}, base, escala, semilla + 50) if d.get("luces") else None
        self.sesgo, self.bruma = d.get("sesgo", .10), d.get("bruma", .20)
        area = self.w * self.h / 150000 * d.get("densidad", 1)
        # lluvia de afuera, en tres distancias: (cuantas, largo, velocidad, grueso, fuerza)
        self.lluvia = [([(az.random(), az.random(), az.uniform(.85, 1.2)) for _ in range(int(n * area))], l, v, g, a)
                       for n, l, v, g, a in ((90, 11, 230, .8, .20), (42, 19, 370, 1.1, .28), (13, 31, 540, 1.4, .32))]
        self.quietas = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)      # las que no se mueven, dibujadas una vez
        self.quietas.set_device_scale(escala, escala)
        c = cairo.Context(self.quietas)
        for _ in range(int(85 * area)):
            self.lente(c, az.random() * self.w, az.random() * self.h, az.uniform(.9, 2.4), .85)
        self.az, self.corren, self.rastro = az, [], []
        for _ in range(max(3, int(7 * area))):
            self.corren.append(self.gota(az.uniform(0, self.h)))
        self.letreros = [{"p": [(x - self.x, y - self.y) for x, y in p], "f": az.random() * 9, "fin": 0, "sig": az.uniform(2, 9)} for p in d.get("letreros", [])]

    def gota(self, y):
        az = self.az
        return {"x": az.uniform(4, self.w - 4), "y": y, "r": az.uniform(2.4, 4.2), "v": 0, "para": az.uniform(0, 4), "dx": 0}

    def avanzar(self, t, dt):
        az = self.az
        if self.luces:
            self.luces.avanzar(t, dt)
        for i, g in enumerate(self.corren):
            if g["para"] > 0:                       # espera pegada al vidrio
                g["para"] -= dt
                g["v"] *= .8
                if g["para"] <= 0:
                    g["meta"], g["dx"] = az.uniform(28, 100), az.uniform(-5, 5)
            else:
                g["v"] += (g.get("meta", 80) - g["v"]) * min(1, dt * 3)
                if az.random() < dt * .7:
                    g["para"] = az.uniform(.3, 2.8)
                if az.random() < dt * 14:           # deja goticas por donde pasa
                    self.rastro.append([g["x"] + az.uniform(-.6, .6), g["y"] - g["r"], az.uniform(.6, 1.4), t])
            g["y"] += g["v"] * dt
            g["x"] += g["dx"] * dt * min(1, g["v"] / 60)
            if g["y"] > self.h + 10:
                self.corren[i] = self.gota(-6)
        self.rastro = [r for r in self.rastro if t - r[3] < 7]

    def lente(self, c, x, y, r, a=1.0, alto=1.25):
        """Una gota: muestra lo de atras al reves, con un brillo."""
        c.save()
        c.translate(x, y)
        c.scale(1, alto)
        c.arc(0, 0, r, 0, 2 * math.pi)
        c.restore()
        if r > 1.6:
            c.save()
            c.clip_preserve()
            c.translate(x, y)
            c.scale(.16 / self.e, -.16 / self.e)
            c.set_source_surface(self.base, -x * self.e, -y * self.e)
            c.get_source().set_extend(cairo.EXTEND_PAD)
            c.get_source().set_filter(cairo.FILTER_FAST)
            c.paint_with_alpha(a)
            c.restore()
            c.set_line_width(.5)
            c.set_source_rgba(0, .05, .12, .45 * a)
            c.stroke()
        else:
            c.set_source_rgba(.80, .95, 1, .34 * a)
            c.fill()
        c.arc(x - r * .3, y - r * .5, max(.4, r * .26), 0, 2 * math.pi)
        c.set_source_rgba(1, 1, 1, .8 * a)
        c.fill()

    def dibujar(self, destino, t):
        c = destino
        c.push_group()
        if self.parche:
            c.set_source_surface(self.parche)
            c.paint()
        if self.luces:
            self.luces.dibujar(c, t)
        c.set_source_rgba(.02, .10, .18, self.bruma)       # el aire mojado apaga un poco la ciudad
        c.paint()
        for s in self.letreros:
            if t > s["sig"]:
                s["fin"], s["sig"] = t + self.az.uniform(.25, .9), t + self.az.uniform(5, 16)
            camino(c, s["p"])
            if t < s["fin"] and math.sin(t * 55 + s["f"]) > -.2:
                c.set_source_rgba(.02, .12, .22, .62)
            else:
                c.set_source_rgba(1, .45, .85, .10 + .09 * math.sin(t * 1.7 + s["f"]))
            c.fill()
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        for gotas, largo, v, grueso, a in self.lluvia:
            alto, sesgo = self.h + largo * 2, self.sesgo
            for x, y, k in gotas:
                yy = (y * alto + t * v * k) % alto - largo
                xx = (x * (self.w + 60) - yy * sesgo) % (self.w + 60) - 10
                c.move_to(xx, yy)
                c.line_to(xx - largo * k * sesgo, yy + largo * k)
            c.set_line_width(grueso)
            c.set_source_rgba(.78, .94, 1, a)
            c.stroke()
        c.set_source_surface(self.quietas)
        c.paint()
        for x, y, r, n in self.rastro:
            self.lente(c, x, y, r, max(0, 1 - (t - n) / 7))
        for g in self.corren:
            self.lente(c, g["x"], g["y"], g["r"], 1, 1.25 + min(.5, g["v"] / 260))
        c.pop_group_to_source()
        m = cairo.SurfacePattern(self.mascara)
        m.set_matrix(cairo.Matrix(xx=self.e, yy=self.e))
        c.mask(m)


class Luces:
    """Las luces de un aparato: se encienden, se apagan o laten. Se sacan de los pixeles brillantes del propio fondo."""
    HALO = 10

    def __init__(self, d, base, escala, semilla):
        from PIL import Image
        self.e, self.az = escala, random.Random(semilla)
        self.x, self.y, self.w, self.h = d["zona"]
        datos = Image.frombuffer("RGB", (base.get_width(), base.get_height()), bytes(base.get_data()), "raw", "BGRX", base.get_stride())
        self.grupos = []
        for g in d["luces"]:
            partes = [p for p in (self.recortar(datos, caja, g) for caja in g.get("cajas", []) + rejilla(g.get("rejilla"))) if p]
            if not partes:
                continue
            self.grupos.append({"modo": g["modo"], "partes": partes, "f": self.az.random() * 9, "nivel": [0.0] * len(partes), "meta": [0.0] * len(partes), "sig": 0, "fin": 0})

    def recortar(self, datos, caja, g0):
        """g0 dice que pixeles son luz: los brillantes (umbral), los calidos, los de unos tonos o los trazos mas claros que su alrededor."""
        from PIL import Image, ImageChops, ImageFilter
        e, p = self.e, self.HALO
        x, y, x2, y2 = caja
        im = datos.crop([round(k * e) for k in (x - p, y - p, x2 + p, y2 + p)])
        r, g, b = im.split()
        luz = ImageChops.lighter(ImageChops.lighter(r, g), b)
        brillo, umbral = luz, g0.get("umbral", 75)
        luz = luz.point([max(0, min(255, int((v - umbral) * 2.2))) for v in range(256)])
        apagada = Image.new("RGB", im.size, tuple(g0.get("apagado", (3, 4, 16))))
        if g0.get("tonos"):
            luz = Image.new("L", im.size)
            for tono in g0["tonos"]:
                lejos = ImageChops.difference(im, Image.new("RGB", im.size, tuple(tono))).split()
                lejos = ImageChops.lighter(ImageChops.lighter(*lejos[:2]), lejos[2])
                luz = ImageChops.lighter(luz, lejos.point([max(0, min(255, int((g0.get("margen", 60) - v) * 9))) for v in range(256)]))
        elif g0.get("trazo"):
            luz = ImageChops.subtract(brillo, brillo.filter(ImageFilter.GaussianBlur(9 * e))).point([max(0, min(255, int((v - 10) * 7))) for v in range(256)])
            apagada = im.filter(ImageFilter.GaussianBlur(8 * e)).point([int(v * .72) for v in range(256)] * 3)
        elif g0.get("calido"):                                  # solo lo rojo y naranja, no el cielo
            luz = ImageChops.subtract(r, b).point([max(0, min(255, int((v - 45) * 2.6))) for v in range(256)])
        marco = Image.new("L", im.size)             # solo lo de esta caja, no lo de las vecinas
        marco.paste(255, [round(k * e) for k in (p, p, p + x2 - x, p + y2 - y)])
        luz = ImageChops.multiply(luz, marco)
        if not luz.getbbox():
            return None
        if g0.get("difuso"):                        # sin corte entre una casilla y la otra
            luz = ImageChops.multiply(luz, marco.filter(ImageFilter.GaussianBlur(5 * e)))
        mas, base = (1.14, 10) if g0.get("suave") else (1.35, 38)
        vivo = im.point([min(255, int(v * mas + base)) if v > 60 else v for v in range(256)] * 3)
        negro = Image.new("RGB", im.size)
        halo = Image.composite(vivo, negro, luz).filter(ImageFilter.GaussianBlur(4.5 * e))
        suave = ImageChops.lighter(ImageChops.lighter(*halo.split()[:2]), halo.split()[2]).point([min(70 if g0.get("suave") else 150, int(v * 2.4)) for v in range(256)])
        return (x - p - self.x, y - p - self.y, self.lamina(vivo, luz), self.lamina(halo.point([min(255, int(v * 3)) for v in range(256)] * 3), suave),
                self.lamina(apagada, luz))

    def lamina(self, color, alfa):
        from PIL import Image, ImageChops
        r, g, b = (ImageChops.multiply(k, alfa) for k in color.split())     # cairo quiere el color ya multiplicado
        d = bytearray(Image.merge("RGBA", (b, g, r, alfa)).tobytes())
        s = cairo.ImageSurface.create_for_data(d, cairo.FORMAT_ARGB32, *color.size, color.width * 4)
        s.set_device_scale(self.e, self.e)
        return s

    def avanzar(self, t, dt):
        """Nivel de cada luz: -1 apagada, 0 como en el fondo, 1 encendida."""
        az = self.az
        for g in self.grupos:
            n, modo = len(g["partes"]), g["modo"]
            if modo == "late":
                g["nivel"] = [.45 + .5 * math.sin(t * 2.1 + g["f"])] * n
                continue
            if modo == "respira":
                g["nivel"] = [.42 + .38 * math.sin(t * .9 + g["f"] + i * .5) for i in range(n)]
                continue
            if modo == "neon":                      # firme, y de vez en cuando falla un instante
                if t > g["sig"]:
                    i = az.randrange(n)
                    g["falla"], g["fin"], g["sig"] = i, t + az.uniform(.2, .8), t + az.uniform(3, 11)
                g["nivel"] = [.36 + .24 * math.sin(t * 1.3 + g["f"] + i) for i in range(n)]
                if t < g["fin"] and math.sin(t * 47) > -.3:
                    g["nivel"][g["falla"]] = -.8
                continue
            if modo == "segundos":                  # como los dos puntos de un reloj
                g["nivel"] = [.75 if t % 2 < 1.2 else -.8] * n
                continue
            if modo == "ojos":                      # brillan y parpadean
                if t > g["fin"] + .16:
                    g["fin"] = t + az.uniform(2.5, 7)
                g["nivel"] = [-1 if t > g["fin"] else .6 + .2 * math.sin(t)] * n
                continue
            if modo == "corre":                     # una detras de otra, ida y vuelta
                k = (t * 5 + g["f"]) % max(1, 2 * n - 2)
                k = k if k < n else 2 * n - 2 - k
                g["nivel"] = [max(-.75, 1 - abs(i - k) * .95) for i in range(n)]
                continue
            if t > g["sig"]:
                if modo == "ciudad":                # ventanas que alguien prende o apaga, sin afan
                    g["sig"] = t + az.uniform(.5, 2.2)
                    g["meta"][az.randrange(n)] = az.choice((-.75, 0, .5, .8))
                elif modo == "vumetro":               # sube y baja como con la musica
                    g["sig"], alto = t + az.uniform(.10, .26), az.triangular(0, n, n * .65)
                    g["meta"] = [1 if i < alto else -.85 for i in range(n)]
                else:                               # suelta: cada una cuando quiere
                    g["sig"] = t + az.uniform(.25, 1.1)
                    g["meta"][az.randrange(n)] = az.choice((-.8, .2, 1, 1))
            paso = min(1, dt * (3 if modo == "ciudad" else 14))
            g["nivel"] = [a + (b - a) * paso for a, b in zip(g["nivel"], g["meta"])]

    def dibujar(self, c, _t):
        for g in self.grupos:
            for (x, y, vivo, halo, sombra), k in zip(g["partes"], g["nivel"]):
                if k < 0:
                    c.set_source_surface(sombra, x, y)
                    c.paint_with_alpha(min(1, -k))
                elif k > 0:
                    c.set_source_surface(halo, x, y)
                    c.paint_with_alpha(min(1, k))
                    c.set_source_surface(vivo, x, y)
                    c.paint_with_alpha(min(1, k))


class Parlante:
    """El cono late como si sonara musica."""

    def __init__(self, d, base, escala, _semilla):
        self.e, (cx, cy, self.rx, self.ry), self.k = escala, d["cono"], 0.0
        self.x, self.y = math.floor(cx - self.rx * 1.15), math.floor(cy - self.ry * 1.15)
        self.w, self.h = math.ceil(self.rx * 2.3), math.ceil(self.ry * 2.3)
        self.cx, self.cy = cx - self.x, cy - self.y
        self.delante, self.fuerza, self.brillo = d.get("delante", []), d.get("fuerza", .075), d.get("brillo", .16)
        self.base = cairo.ImageSurface(cairo.FORMAT_RGB24, math.ceil(self.w * escala), math.ceil(self.h * escala))
        c = cairo.Context(self.base)
        c.set_source_surface(base, -self.x * escala, -self.y * escala)
        c.paint()
        self.base.set_device_scale(escala, escala)

    def avanzar(self, t, _dt):
        p = t * 1.45 % 1                            # 87 golpes por minuto, muy lofi
        self.k = math.exp(-p * 6) + .45 * math.exp(-((p - .5) % 1) * 9)

    def dibujar(self, c, _t):
        k = 1 + self.fuerza * self.k
        if self.delante:                            # lo que tapa el parlante no se mueve con el
            c.push_group()
        c.save()
        c.translate(self.cx, self.cy)
        c.scale(k, k)
        c.save()
        c.scale(self.rx, self.ry)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.clip()
        c.set_source_surface(self.base, -self.cx, -self.cy)
        c.paint()
        c.set_source_rgba(1, .85, .45, self.brillo * self.k)
        c.paint()
        c.restore()
        if self.delante:
            c.set_operator(cairo.OPERATOR_DEST_OUT)
            for p in self.delante:
                camino(c, [(x - self.x, y - self.y) for x, y in p])
                c.fill()
            c.pop_group_to_source()
            c.paint()


class Leds:
    """Una hilera de lucecitas que sube y baja con la musica, en una ventanita de cuatro esquinas."""

    def __init__(self, d, _base, escala, semilla):
        self.e, self.cuadro, self.n, self.az, self.nivel = escala, d["cuadro"], d.get("cuantas", 9), random.Random(semilla), .3
        x, y, w, h = caja_de(self.cuadro)
        self.x, self.y, self.w, self.h = x - 2, y - 2, w + 4, h + 4
        (a, b), (p, q), _, (f, g) = self.cuadro
        self.matriz = cairo.Matrix(p - a, q - b, f - a, g - b, a - self.x, b - self.y)

    def avanzar(self, t, dt):
        p = t * 1.45 % 1
        meta = .25 + .6 * math.exp(-p * 4) + .3 * math.exp(-((p - .5) % 1) * 6) + .08 * math.sin(t * 7)
        self.nivel += (meta - self.nivel) * min(1, dt * (18 if meta > self.nivel else 6))

    def dibujar(self, c, _t):
        c.transform(self.matriz)
        c.rectangle(0, 0, 1, 1)
        c.set_source_rgb(.035, .03, .045)
        c.fill()
        ancho = .94 / self.n
        for i in range(self.n):
            color = (.35, 1, .5) if i < self.n * .6 else (1, .75, .25) if i < self.n * .85 else (1, .3, .25)
            luz = .16 + .74 * max(0, min(1, self.nivel * self.n - i))
            c.rectangle(.03 + i * ancho + ancho * .14, .24, ancho * .72, .52)
            c.set_source_rgb(*(k * luz for k in color))
            c.fill()


class Tele:
    """Un televisor viejo: titila, con lineas y una franja que baja."""

    def __init__(self, d, _base, escala, semilla):
        self.contorno = d.get("contorno")
        self.e, (self.x, self.y, self.w, self.h), self.r = escala, d["zona"] if "zona" in d else caja_de(self.contorno), d.get("radio", 8)
        self.tinte = d.get("tinte", (.35, .08, 0))
        self.az, self.luz, self.meta, self.salto = random.Random(semilla), 0.0, 0.0, 0.0

    def avanzar(self, t, dt):
        if self.az.random() < dt * 9:
            self.meta = self.az.uniform(-.16, .12)
        if self.az.random() < dt * .12:             # de vez en cuando pierde la señal un instante
            self.salto = t + .22
        self.luz += (self.meta - self.luz) * min(1, dt * 16)

    def dibujar(self, c, t):
        r = self.r
        if self.contorno:
            camino(c, [(x - self.x, y - self.y) for x, y in self.contorno])
        else:
            c.new_sub_path()
            for x, y, a in ((self.w - r, r, -90), (self.w - r, self.h - r, 0), (r, self.h - r, 90), (r, r, 180)):
                c.arc(x, y, r, math.radians(a), math.radians(a + 90))
            c.close_path()
        c.clip()
        c.set_source_rgba(*((*(k * .7 for k in self.tinte), -self.luz) if self.luz < 0 else (1, .95, .7, self.luz)))
        c.paint()
        y = (t * 16) % (self.h + 40) - 30
        g = cairo.LinearGradient(0, y, 0, y + 30)
        for p, a in ((0, 0), (.7, .30), (1, 0)):
            g.add_color_stop_rgba(p, 1, .97, .75, a)
        c.set_source(g)
        c.paint()
        c.set_source_rgba(*self.tinte, .20)
        for k in range(0, self.h, 3):
            c.rectangle(0, k, self.w, 1)
        c.fill()
        if t < self.salto:
            for _ in range(26):
                c.rectangle(self.az.uniform(-5, self.w), self.az.uniform(0, self.h), self.az.uniform(6, 34), 1.2)
            c.set_source_rgba(1, 1, .9, .55)
            c.fill()


def caja_de(puntos):
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    x, y = math.floor(min(xs)), math.floor(min(ys))
    return x, y, math.ceil(max(xs)) - x, math.ceil(max(ys)) - y


def rejilla(d):
    """[x, y, x2, y2, columnas, filas] -> sus casillas, para muchas luces pequeñas."""
    if not d:
        return []
    x, y, x2, y2, n, m = d
    a, b = (x2 - x) / n, (y2 - y) / m
    return [(x + a * i, y + b * j, x + a * (i + 1), y + b * (j + 1)) for j in range(m) for i in range(n)]


class Codigo:
    """Una pantalla donde se va escribiendo codigo."""

    def __init__(self, d, _base, escala, semilla):
        self.e, (self.x, self.y, self.w, self.h), self.az = escala, d["zona"], random.Random(semilla)
        self.colores = d.get("colores", ((.30, .95, .50), (.30, .95, .50), (.75, .95, .45), (.95, .65, .40), (.75, .90, .85)))
        self.fondo, self.prisa = d.get("fondo"), d.get("prisa", 1)
        self.paso, self.lineas, self.espera = d.get("renglon", 4.4), [self.nueva()], 0.0
        for _ in range(int(self.h / self.paso * d.get("llena", 0))):    # ya con algo escrito
            self.lineas[-1]["va"] = self.lineas[-1]["fin"]
            self.lineas.append(self.nueva())

    def nueva(self):
        az, x, s = self.az, self.az.choice((0, 0, 4, 8)), []
        while x < self.w * az.uniform(.35, .95):
            a = az.uniform(3, 11)
            s.append((x, a, az.choice(self.colores)))
            x += a + 2.2
        return {"s": s, "va": 0.0, "fin": s[-1][0] + s[-1][1]}

    def avanzar(self, _t, dt):
        u = self.lineas[-1]
        if self.espera > 0:
            self.espera -= dt
        elif u["va"] < u["fin"]:
            u["va"] += dt * self.az.uniform(10, 46) * self.prisa
        else:
            self.espera = self.az.choice((.1, .2, .3, 1.4))
            self.lineas = self.lineas[-(int(self.h / self.paso) - 1):] + [self.nueva()]

    def dibujar(self, c, t):
        if self.fondo:
            c.set_source_rgba(*self.fondo)
            c.paint()
        for i, n in enumerate(self.lineas):
            y = (i + .5) * self.paso
            for x, a, color in n["s"]:
                a = min(a, n["va"] - x)
                if a > 0:
                    c.rectangle(x, y, a, 1.5)
                    c.set_source_rgba(*color, .85)
                    c.fill()
        if t % 1 < .55:
            c.rectangle(min(self.lineas[-1]["va"], self.w - 3) + 1, (len(self.lineas) - .5) * self.paso - 1, 2, 3.4)
            c.set_source_rgba(*self.colores[-1], .95)
            c.fill()


class Pantalla:
    """Una pantalla de lado: con estatica o con letras que se van escribiendo. cuadro: sus esquinas, desde arriba a la izquierda."""

    def __init__(self, d, base, escala, semilla):
        self.e, self.az, self.cuadro, self.cada, self.k = escala, random.Random(semilla), d["cuadro"], 0.0, 0
        self.x, self.y, self.w, self.h = caja_de(self.cuadro)
        self.delante = d.get("delante", [])
        a, b, _, f = self.cuadro
        largo, alto = math.dist(a, b), math.dist(a, f)
        self.letras, self.nieve = None, []
        if d["modo"] == "nieve":
            for _ in range(5):
                s = cairo.ImageSurface(cairo.FORMAT_RGB24, math.ceil(self.w / 1.4) + 20, math.ceil(self.h / 1.4) + 20)
                datos = s.get_data()
                for i in range(0, len(datos), 4):
                    v = int(self.az.triangular(45, 250, 150))
                    datos[i:i + 4] = bytes((min(255, v + 14), v, v, 255))
                s.mark_dirty()
                self.nieve.append(s)
        else:
            z = self.z = d.get("letra", 2)
            self.letras = Codigo({"zona": [0, 0, largo / z - 4, alto / z - 4], "colores": d["colores"], "llena": self.az.random(), "prisa": d.get("prisa", 2)}, base, escala, semilla)
            self.matriz = cairo.Matrix((b[0] - a[0]) / largo, (b[1] - a[1]) / largo, (f[0] - a[0]) / alto, (f[1] - a[1]) / alto, a[0] - self.x, a[1] - self.y)

    def avanzar(self, t, dt):
        if self.letras:
            self.letras.avanzar(t, dt)
        elif t > self.cada:
            self.cada, self.k = t + .06, (self.k + self.az.randrange(1, 5)) % 5
            self.corre = self.az.uniform(0, 18), self.az.uniform(0, 18)

    def dibujar(self, c, t):
        c.translate(-self.x, -self.y)
        camino(c, self.cuadro)
        for p in self.delante:
            c.new_sub_path()
            for q in p:
                c.line_to(*q)
            c.close_path()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.clip()
        c.translate(self.x, self.y)
        if self.letras:
            c.transform(self.matriz)
            c.scale(self.z, self.z)
            c.translate(2, 2)
            self.letras.dibujar(c, t)
            return
        c.save()
        c.scale(1.4, 1.4)
        c.set_source_surface(self.nieve[self.k], *(-v for v in getattr(self, "corre", (0, 0))))
        c.get_source().set_filter(cairo.FILTER_NEAREST)
        c.paint()
        c.restore()
        y = (t * 22) % (self.h + 50) - 40
        g = cairo.LinearGradient(0, y, 0, y + 34)
        for p, a in ((0, 0), (.7, .35), (1, 0)):
            g.add_color_stop_rgba(p, .9, .95, 1, a)
        c.set_source(g)
        c.paint()


class Disco:
    """Un disco acostado que gira."""

    def __init__(self, d, base, escala, _semilla):
        self.e, (cx, cy, self.rx, self.ry), self.vueltas = escala, d["disco"], d.get("vueltas", .4)
        self.x, self.y = math.floor(cx - self.rx), math.floor(cy - self.ry)
        self.w, self.h = math.ceil(self.rx * 2) + 1, math.ceil(self.ry * 2) + 1
        self.cx, self.cy, self.angulo = cx - self.x, cy - self.y, 0.0
        self.delante = d.get("delante", [])
        self.base = cairo.ImageSurface(cairo.FORMAT_RGB24, math.ceil(self.w * escala), math.ceil(self.h * escala))
        c = cairo.Context(self.base)
        c.set_source_surface(base, -self.x * escala, -self.y * escala)
        c.paint()
        self.base.set_device_scale(escala, escala)

    def avanzar(self, _t, dt):
        self.angulo += dt * self.vueltas * 2 * math.pi

    def dibujar(self, c, _t):
        c.push_group()
        c.save()
        c.translate(self.cx, self.cy)
        c.scale(self.rx, self.ry)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.clip()
        c.rotate(self.angulo)
        c.scale(1 / self.rx, 1 / self.ry)
        c.set_source_surface(self.base, -self.cx, -self.cy)
        c.get_source().set_extend(cairo.EXTEND_PAD)
        c.paint()
        c.restore()
        c.set_operator(cairo.OPERATOR_CLEAR)
        for p in self.delante:
            camino(c, [(x - self.x, y - self.y) for x, y in p])
            c.fill()
        c.pop_group_to_source()
        c.paint()


class Bombillos:
    """Filas de bombillitos de un servidor; cada uno prende cuando trabaja."""

    def __init__(self, d, _base, escala, semilla):
        self.e, self.az, self.todos = escala, random.Random(semilla), []
        for x, y, x2, y2, n, color in d["filas"]:
            for i in range(n):
                k = i / max(1, n - 1)
                self.todos.append({"x": x + (x2 - x) * k, "y": y + (y2 - y) * k, "c": color, "v": 0.0, "si": self.az.random() < .4, "sig": self.az.uniform(0, 3),
                                   "afan": self.az.choice((.12, .3, 1.5, 4))})
        self.r, m = d.get("radio", 4), 14
        self.x, self.y, w, h = caja_de([(b["x"], b["y"]) for b in self.todos])
        self.x, self.y, self.w, self.h = self.x - m, self.y - m, w + 2 * m, h + 2 * m

    def avanzar(self, t, dt):
        for b in self.todos:
            if t > b["sig"]:
                b["si"], b["sig"] = not b["si"], t + self.az.expovariate(1 / b["afan"]) + .05
            b["v"] += (b["si"] - b["v"]) * min(1, dt * 18)

    def dibujar(self, c, _t):
        for b in self.todos:
            x, y, v, (r, g, z) = b["x"] - self.x, b["y"] - self.y, b["v"], b["c"]
            if v > .05:
                h = cairo.RadialGradient(x, y, 1, x, y, 13)
                h.add_color_stop_rgba(0, r, g, z, .45 * v)
                h.add_color_stop_rgba(1, r, g, z, 0)
                c.set_source(h)
                c.arc(x, y, 13, 0, 2 * math.pi)
                c.fill()
            c.arc(x, y, self.r, 0, 2 * math.pi)
            c.set_source_rgb(.02 + r * v * .95, .04 + g * v * .9, .04 + z * v * .9)
            c.fill()


class Lava:
    """Una lampara de lava: bolas que suben, se estiran y bajan, y su luz en la pared."""

    def __init__(self, d, _base, escala, semilla):
        self.e, self.vidrio, self.color, m, az = escala, d["vidrio"], d["color"], 55, random.Random(semilla)
        x, y, w, h = caja_de(self.vidrio)
        self.x, self.y, self.w, self.h = x - m, y - m, w + 2 * m, h + 2 * m
        self.caja = m, m, w, h
        self.bolas = [(az.uniform(.07, .16), az.random() * 7, az.uniform(.16, .27), az.uniform(-.22, .22)) for _ in range(6)]

    def avanzar(self, _t, _dt):
        pass

    def dibujar(self, c, t):
        (x, y, w, h), (r, g, b) = self.caja, self.color
        luz = cairo.RadialGradient(x + w / 2, y + h / 2, 5, x + w / 2, y + h / 2, 55 + h / 2)
        luz.add_color_stop_rgba(0, r, g, b, .20 + .09 * math.sin(t * .8))
        luz.add_color_stop_rgba(1, r, g, b, 0)
        c.set_source(luz)
        c.paint()
        camino(c, [(px - self.x, py - self.y) for px, py in self.vidrio])
        c.clip()
        fondo = cairo.LinearGradient(0, y, 0, y + h)
        fondo.add_color_stop_rgb(0, r * .85, g * .5, b * .75)
        fondo.add_color_stop_rgb(1, r, g * 1.2, b * .95)
        c.set_source(fondo)
        c.paint()
        c.set_source_rgb(1, .62, .86)
        for v, f, radio, dx in self.bolas:
            s = math.sin(t * v * 2.4 + f)
            estira = 1 + .4 * abs(math.cos(t * v * 2.4 + f))
            c.save()
            c.translate(x + w * (.5 + dx + .06 * math.sin(t * .7 + f)), y + h * (.5 + .5 * s))
            c.scale(1, estira)
            c.arc(0, 0, w * radio, 0, 2 * math.pi)
            c.restore()
            c.fill()


class Vapor:
    """El vaho de una bebida caliente. boca: x, y y ancho del pocillo."""

    def __init__(self, d, _base, escala, semilla):
        self.e, (x, y, a), self.alto, self.color = escala, d["boca"], d.get("alto", 110), d.get("color", (1, .93, .85))
        self.x, self.y, self.w, self.h, self.a = round(x - a), round(y - self.alto), round(a * 2), self.alto, a
        az = random.Random(semilla)
        self.hilos = [(az.uniform(-.28, .28), az.random() * 6, az.uniform(.8, 1.2)) for _ in range(3)]

    def avanzar(self, _t, _dt):
        pass

    def dibujar(self, c, t):
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        for dx, f, v in self.hilos:
            for i in range(26):
                k = i / 26                          # 0 en el pocillo, 1 arriba
                x = self.w / 2 + dx * self.a + math.sin(k * 5 - t * 1.1 * v + f) * self.a * .22 * k
                fuerza = math.sin(math.pi * k) * (.6 + .4 * math.sin(t * .5 * v + f + k * 3))
                r = 4 + self.a * .16 * k
                y = self.h * (1 - k) - r
                g = cairo.RadialGradient(x, y, 0, x, y, r)
                g.add_color_stop_rgba(0, *self.color, .10 * fuerza)
                g.add_color_stop_rgba(1, *self.color, 0)
                c.set_source(g)
                c.arc(x, y, r, 0, 2 * math.pi)
                c.fill()


class Lluvia:
    """Lluvia al aire libre: cae, salpica en el piso, rebota en lo que cubre y gotea por los bordes."""

    def __init__(self, d, _base, escala, semilla):
        self.e, (self.x, self.y, self.w, self.h), self.az = escala, d["zona"], random.Random(semilla)
        az, n = self.az, d.get("densidad", 1) * self.w * self.h / 150000
        self.sesgo, self.color = d.get("sesgo", -.1), d.get("color", (.82, .88, 1))
        self.lluvia = [([(az.random(), az.random(), az.uniform(.85, 1.2)) for _ in range(int(k * n))], l, v, g, a)
                       for k, l, v, g, a in ((26, 16, 420, .9, .16), (13, 30, 640, 1.2, .24), (4, 52, 900, 1.6, .28))]
        self.cubierto = d.get("cubierto", [])       # ahi no llueve; que no se monten unos en otros
        self.piso, self.rebota, self.gotea = d.get("piso", []), d.get("rebota", []), d.get("gotea", [])
        self.area = sum((c - a) * (f - b) for a, b, c, f in self.piso) / 100000 * d.get("densidad", 1)
        self.ondas, self.chispas, self.caen = [], [], []

    def seco(self, x, y):
        for p in self.cubierto:
            dentro = False
            for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]):
                if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    dentro = not dentro
            if dentro:
                return True
        return False

    def salpicar(self, x, y, n, fuerza):
        for _ in range(n):
            self.chispas.append([x, y, self.az.uniform(-34, 34), -self.az.uniform(.5, 1) * fuerza, 0.0])

    def avanzar(self, t, dt):
        az = self.az
        if self.piso:
            for _ in range(int(self.area * 34 * dt + az.random())):
                a, b, c, f = az.choice(self.piso)
                x, y = az.uniform(a, c), az.uniform(b, f)
                if not self.seco(x, y):
                    self.ondas.append([x, y, t, .5 + .8 * (y - b) / max(1, f - b)])
        for linea in self.rebota:
            if az.random() < dt * 26:
                i, k = az.randrange(len(linea) - 1), az.random()
                (a, b), (c, f) = linea[i], linea[i + 1]
                self.salpicar(a + (c - a) * k, b + (f - b) * k, az.choice((2, 3)), 75)
        for a, b, c, f, cada, suelo in self.gotea:
            if az.random() < dt * cada:
                k = az.random()
                self.caen.append([a + (c - a) * k, b + (f - b) * k, -.35, suelo])
        for g in self.caen:                         # cuelga un momento y se suelta
            g[2] += dt
            if g[2] > 0:
                g[1] += (40 + 900 * g[2]) * dt
        for g in [g for g in self.caen if g[1] >= g[3]]:
            self.ondas.append([g[0], g[3], t, 1])
            self.salpicar(g[0], g[3], 2, 60)
        self.caen = [g for g in self.caen if g[1] < g[3]]
        for s in self.chispas:
            s[0], s[1], s[3], s[4] = s[0] + s[2] * dt, s[1] + s[3] * dt, s[3] + 330 * dt, s[4] + dt
        self.chispas = [s for s in self.chispas if s[4] < .42]
        self.ondas = [o for o in self.ondas if t - o[2] < .8]

    def dibujar(self, c, t):
        c.translate(-self.x, -self.y)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.save()
        c.rectangle(self.x, self.y, self.w, self.h)
        for p in self.cubierto:
            c.new_sub_path()
            for q in p:
                c.line_to(*q)
            c.close_path()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.clip()
        for gotas, largo, v, grueso, a in self.lluvia:
            alto, ancho, s = self.h + largo * 2, self.w + 60, self.sesgo
            for x, y, k in gotas:
                yy = (y * alto + t * v * k) % alto - largo
                xx = self.x + (x * ancho - yy * s) % ancho - 30
                c.move_to(xx, self.y + yy)
                c.line_to(xx - largo * k * s, self.y + yy + largo * k)
            c.set_line_width(grueso)
            c.set_source_rgba(*self.color, a)
            c.stroke()
        c.restore()
        for x, y, n, k in self.ondas:
            p = (t - n) / .8
            c.save()
            c.translate(x, y)
            c.scale(1, .28)
            c.arc(0, 0, (2 + 15 * p) * k, 0, 2 * math.pi)
            c.restore()
            c.set_line_width(1)
            c.set_source_rgba(*self.color, .42 * (1 - p))
            c.stroke()
        for x, y, _, _, n in self.chispas:
            c.arc(x, y, 1.15, 0, 2 * math.pi)
            c.set_source_rgba(*self.color, .85 * (1 - n / .42))
            c.fill()
        for x, y, n, _ in self.caen:
            c.move_to(x, y)
            c.line_to(x, y + (.1 if n < 0 else min(13, 2 + 40 * n)))
            c.set_line_width(2.4 if n < 0 else 1.7)
            c.set_source_rgba(*self.color, .8)
            c.stroke()


def silueta(puntos, zona, e, borde):
    """Mascara suave de una figura, para dejar quieto lo que hay ahi."""
    from PIL import Image, ImageDraw, ImageFilter
    x, y, w, h = zona
    im = Image.new("L", (math.ceil(w * e), math.ceil(h * e)))
    ImageDraw.Draw(im).polygon([((a - x) * e, (b - y) * e) for a, b in puntos], fill=255)
    return im.filter(ImageFilter.GaussianBlur(borde * e))


def a_cairo(im):
    """Mascara de PIL -> superficie A8."""
    s = cairo.ImageSurface(cairo.FORMAT_A8, *im.size)
    datos, paso, crudo = s.get_data(), s.get_stride(), im.tobytes()
    for j in range(im.height):
        datos[j * paso:j * paso + im.width] = crudo[j * im.width:(j + 1) * im.width]
    s.mark_dirty()
    return s


RECORTES = {}


def cuerpo(base, figura, cara, e):
    clave = (id(base), str(figura))
    if clave not in RECORTES:
        RECORTES.clear()
        RECORTES[clave] = recortar_cuerpo(base, figura, cara, e)
    return RECORTES[clave]


def recortar_cuerpo(base, figura, cara, e):
    """La parte maciza de una figura en tinta (ropa, pelo tupido y cara), sin los mechones sueltos, que van aparte."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    W, H = base.get_width(), base.get_height()
    im = Image.frombuffer("RGB", (W, H), bytes(base.get_data()), "raw", "BGRX", base.get_stride()).convert("L")
    a, b, w, h = caja_de(figura)
    caja = [round(max(0, k) * e) for k in (a - 15, b - 15, min(W / e, a + w + 15), min(H / e, b + h + 15))]

    def impar(k):
        return max(3, round(k * e) // 2 * 2 + 1)
    negro = im.crop(caja).point([255 if v < 40 else 0 for v in range(256)])
    negro = negro.filter(ImageFilter.MaxFilter(impar(5))).filter(ImageFilter.MinFilter(impar(5)))
    macizo = negro.filter(ImageFilter.MinFilter(impar(13))).filter(ImageFilter.MaxFilter(impar(13)))
    entero = Image.new("L", (W, H))
    entero.paste(macizo, caja[:2])
    macizo = entero
    ImageDraw.Draw(macizo).polygon([(x * e, y * e) for x, y in cara], fill=255)
    fuera = silueta(figura, (0, 0, W / e, H / e), e, 1).point([255 if v > 127 else 0 for v in range(256)])
    return im, Image.fromarray(np.minimum(np.asarray(macizo), np.asarray(fuera))).filter(ImageFilter.GaussianBlur(1.1 * e))


class Mece:
    """El viento en el pelo, las hojas o una tela: dobla ese pedazo del fondo, mas en las puntas que en la raiz."""
    fps = 15

    def __init__(self, d, base, escala, semilla):
        import numpy as np
        self.np, self.e, (self.x, self.y, self.w, self.h), self.debajo = np, escala, d["zona"], None
        e, W, H = escala, math.ceil(self.w * escala), math.ceil(self.h * escala)
        self.W, self.H, az = W, H, random.Random(semilla)
        todo = np.ndarray((base.get_height(), base.get_stride() // 4, 4), np.uint8, bytes(base.get_data()))
        X0, Y0 = round(self.x * e), round(self.y * e)
        self.im = np.zeros((H, W, 4), np.uint8)
        trozo = todo[Y0:Y0 + H, X0:min(X0 + W, base.get_width())]
        self.im[:trozo.shape[0], :trozo.shape[1]] = trozo
        self.im[..., 3] = 255
        if d.get("cara"):                           # solo la tinta: entre los mechones se ve lo de atras
            from PIL import ImageFilter
            gris, macizo = cuerpo(base, d["silueta"], d["cara"], e)
            k = round(15 * e) // 2 * 2 + 1
            trozo, claro = (X0, Y0, X0 + W, Y0 + H), gris.copy()
            claro.paste(gris.crop(trozo).filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k)), (X0, Y0))
            claro = np.asarray(claro, np.float32)
            tinta = np.clip((1 - np.asarray(gris, np.float32) / np.maximum(claro, 1)) * 1.5 - .22, 0, 1)
            tinta *= np.asarray(silueta(d["silueta"], (0, 0, base.get_width() / e, base.get_height() / e), e, 3), np.float32) / 255
            m = np.asarray(macizo, np.float32) / 255
            alfa = np.maximum(m, tinta)[Y0:Y0 + H, X0:X0 + W, None]
            m = m[Y0:Y0 + H, X0:X0 + W, None]
            self.im = (np.dstack([self.im[..., :3] * m + 6 * (1 - m) * alfa, 255 * alfa])).clip(0, 255).astype(np.uint8)
            if d.get("ropa"):                       # dos capas: la ropa quieta debajo y el pelo que le cae encima
                ropa, pelo = (silueta(d[k], d["zona"], e, b) for k, b in (("ropa", 1), ("pelo", 3)))
                ancha = np.asarray(ropa.filter(ImageFilter.MaxFilter(5)), np.float32)[:H, :W, None] / 255
                ropa, pelo = (np.asarray(k, np.float32)[:H, :W, None] / 255 for k in (ropa, pelo))
                im = self.im.astype(np.float32)
                tela = im[..., :3] * (1 - pelo) + 3 * pelo
                self.ropa = (np.dstack([tela, im[..., 3:]]) * ancha).clip(0, 255).astype(np.uint8)
                brillo = np.clip((im[..., :3].mean(2, keepdims=True) - 28) / 150, 0, 1) * pelo * 245      # sobre lo negro solo se ven los brillos
                self.im = (im * (1 - ropa) + np.repeat(brillo, 4, 2) * ropa).clip(0, 255).astype(np.uint8)
                self.debajo = cairo.ImageSurface.create_for_data(memoryview(self.ropa.copy()).cast("B"), cairo.FORMAT_ARGB32, W, H, W * 4)
                self.debajo.set_device_scale(e, e)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        px, py = xx / e + self.x, yy / e + self.y
        self.ritmo = d.get("ritmo", 1.5)
        self.fps = d.get("fps", self.fps)
        campos = np.zeros((4, H, W), np.float32)    # seno y coseno de cada lado
        for (a, b), (c, f), ancho, mueve in d.get("mechones", []):
            largo = math.dist((a, b), (c, f))
            ux, uy = (c - a) / largo, (f - b) / largo
            s, n = ((px - a) * ux + (py - b) * uy) / largo, (px - a) * -uy + (py - b) * ux
            peso = np.clip(s, 0, 1) ** 1.6 * np.exp(-(n / ancho) ** 2) * np.exp(-(np.clip(s - 1, 0, 9) * largo / ancho) ** 2) * mueve
            fase = 2.4 * s + (0 if d.get("juntos") else az.uniform(0, 1.2))
            for i, v in enumerate((-uy * np.cos(fase), -uy * np.sin(fase), ux * np.cos(fase), ux * np.sin(fase))):
                campos[i] += peso * v
        for x1, y1, x2, y2, mueve in d.get("follaje", []):
            u, v = np.clip((px - (x1 + x2) / 2) / (x2 - x1) * 2, -1, 1), np.clip((py - (y1 + y2) / 2) / (y2 - y1) * 2, -1, 1)
            peso = (1 - u ** 4) * (1 - v ** 4) * mueve
            fase = px * .045 + py * .03 + 1.3 * np.sin(py * .05)
            for i, k in enumerate((np.cos(fase), np.sin(fase), .45 * np.sin(fase), -.45 * np.cos(fase))):
                campos[i] += peso * k
        if d.get("tono"):                           # solo se mueve lo de ese color
            from PIL import Image, ImageFilter
            b, g, r = (self.im[..., i].astype(np.int16) for i in range(3))
            m = {"verde": (g > r + 12) & (g > b - 22) & (g > 28), "claro": (r + g + b) > 330}[d["tono"]]
            m = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(5 * e))
            campos *= np.asarray(m, np.float32) / 255
        for p in d.get("fijo", []):                 # esto no lo mueve el viento: la ropa, la cara
            m = np.asarray(silueta(p, d["zona"], e, 5), np.float32)[:H, :W] / 255
            campos *= np.clip(1 - 2 * m, 0, 1)      # en el borde ya esta quieto del todo
        borde = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy)) / (8 * e)
        campos *= np.clip(borde, 0, 1) * e
        self.ij = np.nonzero(np.abs(campos).sum(0) > .12)
        self.campos = [k[self.ij] for k in campos]
        self.px, self.py = xx[self.ij], yy[self.ij]
        self.quieto = (self.im & np.uint8(255)).reshape(-1, 4)
        self.lugar = self.ij[0] * W + self.ij[1]
        self.sale = self.im.reshape(-1, 4).copy() if d.get("cara") else np.zeros((H * W, 4), np.uint8)
        self.sup = cairo.ImageSurface.create_for_data(memoryview(self.sale).cast("B"), cairo.FORMAT_ARGB32, W, H, W * 4)
        self.sup.set_device_scale(e, e)
        self.mascara = None
        if d.get("silueta") and not d.get("cara"):
            self.mascara = a_cairo(silueta(d["silueta"], d["zona"], e, d.get("borde", 12)))
            self.mascara.set_device_scale(e, e)
        self.avanzar(0, 0)

    def avanzar(self, t, _dt):
        np = self.np
        racha = .62 + .25 * math.sin(t * .37) + .13 * math.sin(t * .91 + 2)      # el viento sopla por rachas
        a = t * self.ritmo
        s, c = racha * (math.sin(a) + .35 * math.sin(a * 2.3)), racha * (math.cos(a) + .35 * math.cos(a * 2.3))
        A, B, C, D = self.campos
        x = np.clip(self.px + A * s - B * c, 0, self.W - 1.01)
        y = np.clip(self.py + C * s - D * c, 0, self.H - 1.01)
        i, j = x.astype(np.int32), y.astype(np.int32)
        u, v = ((x - i) * 256).astype(np.int32)[:, None], ((y - j) * 256).astype(np.int32)[:, None]
        k, q = j * self.W + i, self.quieto
        arriba = q[k] * (256 - u) + q[k + 1] * u
        abajo = q[k + self.W] * (256 - u) + q[k + self.W + 1] * u
        self.sale[self.lugar] = (arriba * (256 - v) + abajo * v) >> 16
        self.sup.mark_dirty()

    def dibujar(self, c, _t):
        if self.debajo:
            c.set_source_surface(self.debajo)
            c.paint()
        c.set_source_surface(self.sup)
        if self.mascara:
            c.mask_surface(self.mascara)
        else:
            c.paint()


def sin_aves(base, cajas, e, figura=None, copia=(-390, 340)):
    """El fondo sin las aves pintadas: rellena cada una con el cielo de alrededor."""
    import numpy as np
    from PIL import Image, ImageFilter
    W, H = base.get_width(), base.get_height()
    im = np.ndarray((H, base.get_stride() // 4, 4), np.uint8, bytes(base.get_data()))[:, :W, :3].astype(np.float32)
    az = np.random.default_rng(1)
    for caja in cajas:
        contorno = None if len(caja) == 4 and not isinstance(caja[0], list) else caja
        if contorno:                                # dibujada a mano, cuando lo de atras es enredado
            a, b, w, h = caja_de(contorno)
            caja = a - 12, b - 12, a + w + 12, b + h + 12
        x, y, x2, y2 = (round(k * e) for k in caja)
        z = im[y:y2, x:x2]
        gris = z.mean(2)
        suave = np.asarray(Image.fromarray(gris.astype(np.uint8)).filter(ImageFilter.MedianFilter(5)), np.float32)
        oscuro = (suave < np.median(gris) * .62) | (np.abs(gris - np.median(gris)) > 70) * (gris < np.median(gris))
        m = np.asarray(Image.fromarray((oscuro * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15))) > 0
        m = m | (np.asarray(Image.fromarray(((np.abs(gris - suave) > 22) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0)
        if contorno:
            m = np.asarray(silueta(contorno, (caja[0], caja[1], (x2 - x) / e, (y2 - y) / e), e, 4))[:y2 - y, :x2 - x] > 12
        m = m.copy()
        m[:2], m[-2:], m[:, :2], m[:, -2:] = False, False, False, False
        z[m] = z[~m].mean(0)
        for _ in range(500):                        # el color entra desde los bordes
            p = (np.roll(z, 1, 0) + np.roll(z, -1, 0) + np.roll(z, 1, 1) + np.roll(z, -1, 1)) / 4
            z[m] = p[m]
        z[m] += az.normal(0, 3, (m.sum(), 1))
    if figura:
        # donde estaba la figura van nubes de los lados, con el tono ajustado para que no se note la union
        m = np.asarray(silueta(figura, (0, 0, W / e, H / e), e, 5)) > 6
        xs = np.nonzero(m)[1]
        x0, x1 = max(0, xs.min() - 8), min(W, xs.max() + 9)
        cx, fila = (x0 + x1) / 2, np.arange(x0, x1)
        lado = np.clip((fila - cx) / (120 * e) + .5, 0, 1)[None, :, None]
        a, b = (im[:, np.clip(fila + round(k * e), 0, W - 1)] for k in copia)
        nuevo, viejo, m = a * (1 - lado) + b * lado, im[:, x0:x1], m[:, x0:x1]
        dif = np.where(m[..., None], 0, viejo - nuevo)[::4, ::4]
        n = m[::4, ::4]
        dif[n] = dif[~n].mean(0)
        for _ in range(1500):
            q = np.pad(dif, ((1, 1), (1, 1), (0, 0)), "edge")
            dif[n] = ((q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 4)[n]
        capas = [np.asarray(Image.fromarray(dif[..., i]).resize((x1 - x0, H), Image.BILINEAR)) for i in range(3)]
        viejo[m] = (nuevo + np.dstack(capas))[m]
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    sale = np.ndarray((H, s.get_stride() // 4, 4), np.uint8, s.get_data())
    sale[:, :W, :3] = np.clip(im, 0, 255)
    s.mark_dirty()
    return s


class Nubes:
    """El cielo camina detras de una figura quieta: lo de arriba despacio y lo de abajo mas rapido, como cuando hay viento."""
    fps = 12

    def __init__(self, d, base, escala, _semilla):
        self.e, (self.x, self.y, self.w, self.h), self.rapidez = escala, d["zona"], d.get("rapidez", [3, 6, 10])
        cielo = sin_aves(base, d.get("aves", []), escala, d["silueta"])
        W, H = cielo.get_width(), cielo.get_height()
        junta = round(W * .25)                      # el cielo y una copia mas grande de si mismo, unidos poco a poco
        paso = W - junta
        self.ancho = 2 * paso / escala
        self.cielo = cairo.ImageSurface(cairo.FORMAT_RGB24, 2 * paso, H)
        c = cairo.Context(self.cielo)
        c.set_source_surface(cielo)
        c.paint()
        for x0, z, corrido in ((paso, 1.22, .13), (2 * paso, 1, 0)):
            m = cairo.LinearGradient(x0, 0, x0 + junta, 0)
            m.add_color_stop_rgba(0, 0, 0, 0, 0)
            m.add_color_stop_rgba(1, 0, 0, 0, 1)
            for vuelta in (0, -2 * paso):
                c.save()
                c.translate(vuelta, 0)
                c.rectangle(x0, 0, W if x0 == paso else junta, H)
                c.clip()
                q = cairo.SurfacePattern(cielo)
                q.set_matrix(cairo.Matrix(1 / z, 0, 0, 1 / z, W * corrido - x0 / z, H - H / z))
                q.set_extend(cairo.EXTEND_PAD)
                c.set_source(q)
                c.mask(m)
                c.restore()
        self.cielo.set_device_scale(escala, escala)
        macizo = cuerpo(base, d["silueta"], d["cara"], escala)[1].copy()
        for p in d.get("suelto", []):               # detras del pelo que se mueve tambien hay cielo
            macizo.paste(0, (0, 0), silueta(p, (0, 0, W / escala, H / escala), escala, 2).crop((0, 0, W, H)))
        self.quieto = a_cairo(macizo)
        self.quieto.set_device_scale(escala, escala)
        self.firma = d.get("firma", [])
        self.franjas = d.get("franjas", [[250, 420], [640, 800]])       # donde una altura del cielo se mezcla con la otra

    def avanzar(self, _t, _dt):
        pass

    def capa(self, t, i):
        p = cairo.SurfacePattern(self.cielo)
        p.set_extend(cairo.EXTEND_REPEAT)
        p.set_filter(cairo.FILTER_BILINEAR)
        z = 1.012 + .011 * math.sin(t * .11 + i * 1.7)      # las nubes se hinchan un poco
        m = cairo.Matrix()
        m.translate(self.w / 2 - t * self.rapidez[i] % self.ancho, self.h)
        m.scale(1 / z, 1 / z)
        m.translate(-self.w / 2, -self.h)
        p.set_matrix(m)
        return p

    def dibujar(self, c, t):
        c.push_group()
        c.set_source(self.capa(t, 1))
        c.paint()
        (a, b), (f, g) = self.franjas
        for i, y, h, y1, y2 in ((0, 0, b, b, a), (2, f, self.h - f, f, g)):
            m = cairo.LinearGradient(0, y1, 0, y2)
            m.add_color_stop_rgba(0, 0, 0, 0, 0)
            m.add_color_stop_rgba(1, 0, 0, 0, 1)
            c.save()
            c.rectangle(0, y, self.w, h)
            c.clip()
            c.set_source(self.capa(t, i))
            c.mask(m)
            c.restore()
        c.set_operator(cairo.OPERATOR_DEST_OUT)
        c.set_source_surface(self.quieto)
        c.paint()
        for x, y, w, h in self.firma:               # el nombre del autor se queda
            c.rectangle(x - self.x, y - self.y, w, h)
            c.fill()
        c.pop_group_to_source()
        c.paint()


class Hebras:
    """Pelos sueltos en tinta que ondean con el viento. cada uno: x, y, hacia donde (grados), largo y grueso."""

    def __init__(self, d, _base, escala, semilla):
        self.e, (self.x, self.y, self.w, self.h), self.pelos, az = escala, d["zona"], d["pelos"], random.Random(semilla)
        self.f = [(az.uniform(0, 1.6), az.uniform(-70, 40)) for _ in self.pelos]

    def avanzar(self, _t, _dt):
        pass

    def dibujar(self, c, t):
        c.translate(-self.x, -self.y)
        racha = .62 + .25 * math.sin(t * .37) + .13 * math.sin(t * .91 + 2)
        for (x, y, hacia, largo, grueso), (f, riza) in zip(self.pelos, self.f):
            n, izq, der = 16, [], []
            for i in range(n + 1):
                s = i / n
                a = math.radians(hacia + riza * s ** 1.5 + 44 * racha * s * math.sin(t * 1.7 - s * 4 + f))
                g = grueso * (1 - s) ** .8 / 2 + .15
                izq.append((x + math.sin(a) * g, y - math.cos(a) * g))
                der.append((x - math.sin(a) * g, y + math.cos(a) * g))
                x, y = x + math.cos(a) * largo / n, y + math.sin(a) * largo / n
            camino(c, izq + der[::-1])
            c.set_source_rgba(.02, .02, .02, .95)
            c.fill()


class Pasito:
    """Mueve un pedazo de un dibujo de pixeles un pixel entero, como en los juegos viejos: al golpe de la musica o al teclear."""

    def __init__(self, d, base, escala, semilla):
        self.e, self.az, self.figura, (self.dx, self.dy) = escala, random.Random(semilla), d["figura"], d["paso"]
        x, y, w, h = caja_de(self.figura)
        self.x, self.y, self.w, self.h = x - 6, y - 6, w + 12, h + 12
        self.cuando, self.si, self.sig, self.faltan = d["cuando"], False, 0.0, 0
        self.base = cairo.ImageSurface(cairo.FORMAT_RGB24, math.ceil(self.w * escala), math.ceil(self.h * escala))
        c = cairo.Context(self.base)
        c.set_source_surface(base, -self.x * escala, -self.y * escala)
        c.paint()
        self.base.set_device_scale(escala, escala)
        datos, paso = bytes(base.get_data()), base.get_stride()
        self.fondo = []                             # lo que se destapa toma el color de un punto cercano
        for a, b, c2, f, px, py in d["fondo"]:
            i = round(py * escala) * paso + round(px * escala) * 4
            self.fondo.append((a - self.x, b - self.y, c2 - a, f - b, [v / 255 for v in datos[i:i + 3][::-1]]))
        self.lleva = [Codigo(v, base, escala, semilla) for v in d.get("codigos", [])]

    def avanzar(self, t, dt):
        for v in self.lleva:
            v.avanzar(t, dt)
        if self.cuando == "golpe":
            self.si = t * 1.45 % 1 < .42
        elif t > self.sig:                          # teclea a rafagas y se detiene a pensar
            self.si = not self.si
            if self.si:
                self.sig = t + self.az.uniform(.06, .12)
            else:
                self.faltan = self.faltan - 1 if self.faltan > 0 else self.az.randrange(6, 26)
                self.sig = t + (self.az.uniform(.05, .22) if self.faltan else self.az.uniform(.8, 2.2))

    def dibujar(self, c, t):
        if self.si:
            c.save()
            camino(c, [(x - self.x, y - self.y) for x, y in self.figura])
            c.clip()
            for x, y, w, h, color in self.fondo:
                c.rectangle(x, y, w, h)
                c.set_source_rgb(*color)
                c.fill()
            c.restore()
            c.translate(self.dx, self.dy)
            c.save()
            camino(c, [(x - self.x, y - self.y) for x, y in self.figura])
            c.clip()
            c.set_source_surface(self.base)
            c.get_source().set_filter(cairo.FILTER_NEAREST)
            c.paint()
            c.restore()
        for v in self.lleva:
            c.save()
            c.translate(v.x - self.x, v.y - self.y)
            c.rectangle(0, 0, v.w, v.h)
            c.clip()
            v.dibujar(c, t)
            c.restore()


class Aves:
    """Aves que aletean y planean, por detras de la figura. cada una: x, y, tamaño, velocidad (negativa: hacia la izquierda)."""

    def __init__(self, d, _base, escala, semilla):
        self.e, (self.x, self.y, self.w, self.h), self.delante, az = escala, d["zona"], d.get("delante"), random.Random(semilla)
        self.aves = [{"x": x, "y": y, "y0": y, "s": s, "v": v, "f": az.random() * 6, "ala": 0.0, "fase": az.random() * 6, "planea": 0.0, "sig": az.uniform(1, 4), "r": az.uniform(7, 9)}
                     for x, y, s, v in d["aves"]]
        self.az, self.antes = az, []

    def avanzar(self, t, dt):
        for a in self.aves:
            if t > a["sig"]:
                a["planea"] = 0 if a["planea"] else 1
                a["sig"] = t + (self.az.uniform(.8, 2.4) if a["planea"] else self.az.uniform(1.5, 4))
            meta = .52 + .06 * math.sin(t * 1.3 + a["f"])
            a["fase"] += dt * a["r"]
            bate = .15 + .85 * math.sin(a["fase"])
            a["ala"] += ((meta if a["planea"] else bate) - a["ala"]) * min(1, dt * (5 if a["planea"] else 22))
            a["x"] += a["v"] * dt
            a["y"] = a["y0"] + math.sin(t * .35 + a["f"]) * a["s"] * .35 - (0 if a["planea"] else math.cos(a["fase"]) * a["s"] * .025)
            m = a["s"] * 2
            if a["x"] < self.x - m or a["x"] > self.x + self.w + m:
                a["x"] = self.x + self.w + m if a["v"] < 0 else self.x - m
                a["y0"] += self.az.uniform(-25, 25)
                a["y0"] = min(max(a["y0"], self.y + m), self.y + self.h - m)

    def sucio(self):
        """Solo se repinta donde hay aves, no todo el cielo."""
        ahora = [(a["x"] - self.x - a["s"] * 1.3, a["y"] - self.y - a["s"] * 1.4, a["s"] * 2.6, a["s"] * 2.8) for a in self.aves]
        todo, self.antes = ahora + self.antes, ahora
        return todo

    def dibujar(self, c, _t):
        c.translate(-self.x, -self.y)
        if self.delante:
            c.rectangle(self.x, self.y, self.w, self.h)
            c.new_sub_path()
            for q in self.delante:
                c.line_to(*q)
            c.close_path()
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            c.clip()
        for a in self.aves:
            c.save()
            c.translate(a["x"], a["y"])
            c.scale(a["s"] * (1 if a["v"] > 0 else -1), a["s"])
            c.rotate(-.06)
            k = a["ala"]
            c.set_source_rgb(.035, .035, .035)
            self.alar(c, .10, .86, k * .92 + .06, .62)
            self.alar(c, 0, 1, k, -.10)
            c.move_to(.66, -.02)                    # pico, lomo, cola y pecho
            c.curve_to(.50, -.10, .40, -.12, .28, -.09)
            c.curve_to(.05, -.09, -.20, -.05, -.42, .01)
            c.line_to(-.80, .02)
            c.line_to(-.84, .07)
            c.line_to(-.76, .11)
            c.curve_to(-.45, .09, -.20, .15, .05, .14)
            c.curve_to(.30, .12, .45, .06, .50, .02)
            c.close_path()
            c.fill()
            c.restore()

    def alar(self, c, dx, z, k, abre):
        """Un ala: k = 1 arriba, -1 abajo; la punta llega un poco despues que el codo."""
        cx, cy = .20 + dx, -.48 * k * z - .05 * (1 - abs(k))
        cx += abre * .35 * abs(k)
        tx, ty = -.22 + dx - .12 * abs(k) + abre * abs(k), -1.02 * k * z - .10 * (1 - abs(k))
        c.move_to(.26 + dx, -.04)
        c.curve_to(.30 + dx, cy * .5, cx + .10, cy * .9, cx + .02, cy)
        c.curve_to(cx - .08, cy + (ty - cy) * .5, tx + .16, ty + (cy - ty) * .1, tx, ty)
        c.line_to(tx - .02, ty + (cy - ty) * .22)           # plumas de la punta
        c.line_to(tx - .09, ty + (cy - ty) * .30)
        c.line_to(tx - .04, ty + (cy - ty) * .46)
        c.line_to(tx - .10, ty + (cy - ty) * .60)
        c.curve_to(tx - .02, cy * .8, -.24 + dx, cy * .45, -.26 + dx, .03)
        c.close_path()
        c.fill()


class Destellos:
    """Pulsos de luz que corren por una linea, como por los rieles de un tranvia."""

    def __init__(self, d, _base, escala, semilla):
        self.e, self.az, self.lineas = escala, random.Random(semilla), []
        for n in d["lineas"]:
            p = n["puntos"]
            largos = [math.dist(a, b) for a, b in zip(p, p[1:])]
            self.lineas.append({"p": p, "l": largos, "total": sum(largos), "c": n["color"], "v": n.get("rapidez", 300), "g": n.get("grueso", 2.5), "va": -1.0, "sig": self.az.uniform(0, 4)})
        x, y, w, h = caja_de([q for n in self.lineas for q in n["p"]])
        self.x, self.y, self.w, self.h = x - 14, y - 14, w + 28, h + 28

    def en(self, n, s):
        for (a, b), l in zip(zip(n["p"], n["p"][1:]), n["l"]):
            if s <= l:
                return a[0] + (b[0] - a[0]) * s / l, a[1] + (b[1] - a[1]) * s / l
            s -= l
        return n["p"][-1]

    def avanzar(self, t, dt):
        for n in self.lineas:
            if n["va"] < 0:
                if t > n["sig"]:
                    n["va"] = 0.0
            else:
                n["va"] += n["v"] * dt * (.35 + 1.3 * n["va"] / n["total"])      # mas rapido cerca de uno
                if n["va"] > n["total"] + 190:
                    n["va"], n["sig"] = -1.0, t + self.az.uniform(.6, 4.5)

    def dibujar(self, c, _t):
        c.translate(-self.x, -self.y)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        for n in self.lineas:
            if n["va"] < 0:
                continue
            for i in range(24):
                s = n["va"] - i * 8
                if not 0 < s < n["total"]:
                    continue
                k, cerca = (1 - i / 24) ** 1.6, .35 + .65 * s / n["total"]
                a, b = self.en(n, s), self.en(n, max(0, s - 8))
                for g, f in ((n["g"] * 4.2, .10), (n["g"] * 1.1, .60)):
                    c.move_to(*a)
                    c.line_to(*b)
                    c.set_line_width(g * cerca)
                    c.set_source_rgba(*n["c"], f * k)
                    c.stroke()


class Consola:
    """Una terminal donde alguien trabaja: escribe cada linea, espera y sigue con la proxima."""

    def __init__(self, d, _base, escala, semilla):
        self.e, self.cuadro, self.az = escala, d["cuadro"], random.Random(semilla)
        self.x, self.y, self.w, self.h = caja_de(self.cuadro)
        a, b, _, f = self.cuadro
        self.largo, self.alto = math.dist(a, b), math.dist(a, f)
        self.matriz = cairo.Matrix((b[0] - a[0]) / self.largo, (b[1] - a[1]) / self.largo, (f[0] - a[0]) / self.alto, (f[1] - a[1]) / self.alto, a[0] - self.x, a[1] - self.y)
        self.guion, self.letra, self.fondo, self.tinta = d["lineas"], d.get("letra", 10), d.get("fondo"), d["tinta"]
        self.claro = d.get("claro", (1, 1, 1))
        self.prisa, self.titulo = d.get("prisa", 1), d.get("titulo")
        self.i, self.va, self.espera, self.hechas = 0, 0.0, 0.0, []
        self.caben = int((self.alto - (self.letra * 2.6 if self.titulo else 2)) / self.letra / 1.2) - 1
        if d.get("llena"):
            self.i = self.az.randrange(len(self.guion))
            self.hechas = [self.guion[(self.i - k) % len(self.guion)] for k in range(self.caben, 0, -1)]

    def avanzar(self, _t, dt):
        linea, dt = self.guion[self.i], dt * self.prisa
        if self.va < len(linea):                    # lo que responde la maquina sale de una; lo demas se teclea
            self.va += dt * (self.az.uniform(4, 17) if linea[:1] in "$>" else 90)
            if self.va >= len(linea):
                self.espera = self.az.uniform(.5, 1.6)
            return
        self.espera -= dt
        if self.espera <= 0:
            self.hechas = (self.hechas + [linea])[-self.caben:]
            self.i, self.va = (self.i + 1) % len(self.guion), 0.0

    def dibujar(self, c, t):
        camino(c, [(x - self.x, y - self.y) for x, y in self.cuadro])
        c.clip()
        if self.fondo:
            c.set_source_rgb(*self.fondo)
            c.paint()
        c.transform(self.matriz)
        c.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(self.letra)
        y = self.letra + 2
        if self.titulo:                             # la barra de arriba, con las letras caladas
            c.set_source_rgba(*self.tinta, .88)
            c.rectangle(0, 0, self.largo, self.letra * 1.35)
            c.fill()
            c.set_source_rgba(*self.claro, 1)
            c.move_to(4, self.letra)
            c.show_text(self.titulo)
            y += self.letra * 1.45
        for n in self.hechas + [self.guion[self.i][:int(self.va)]]:
            c.set_source_rgba(*self.tinta, 1 if n[:1] in "$>" else .5 if n.lstrip()[:1] == "#" else .86)
            c.move_to(4, y)
            c.show_text(n)
            y += self.letra * 1.2
        if t % 1 < .55:
            c.rectangle(5 + c.text_extents(n).x_advance, y - self.letra * 2, self.letra * .55, self.letra)
            c.fill()
        if not self.fondo:
            return
        c.set_source_rgba(*self.fondo, .30)
        for k in range(0, int(self.alto), 3):
            c.rectangle(0, k, self.largo, 1)
        c.fill()


class Grafica(Consola):
    """El monitor del sistema: una curva que avanza y unas barras."""

    def __init__(self, d, base, escala, semilla):
        super().__init__({**d, "lineas": ["-"]}, base, escala, semilla)
        self.curva, self.meta, self.barras, self.metas, self.sig = [.4] * 60, .4, [.5] * 8, [.5] * 8, 0.0

    def avanzar(self, t, dt):
        for i, m in enumerate(self.metas):
            self.barras[i] += (m - self.barras[i]) * min(1, dt * 5)
        if t > self.sig:
            self.sig = t + .12
            if self.az.random() < .18:
                self.meta = self.az.uniform(.12, .95)
            self.curva = self.curva[1:] + [self.curva[-1] + (self.meta - self.curva[-1]) * .3 + self.az.uniform(-.05, .05)]
            self.metas[self.az.randrange(8)] = self.az.uniform(.1, 1)

    def dibujar(self, c, _t):
        camino(c, [(x - self.x, y - self.y) for x, y in self.cuadro])
        c.clip()
        c.transform(self.matriz)
        w, h, f = self.largo, self.alto, self.letra
        c.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(f)
        c.set_source_rgba(*self.tinta, .88)
        c.rectangle(0, 0, w, f * 1.35)
        c.fill()
        c.set_source_rgba(*self.claro, 1)
        c.move_to(4, f)
        c.show_text(f"{self.titulo} {max(1, min(99, int(self.curva[-1] * 100)))}%")
        arriba, piso, der = f * 1.9, h - 5, w * .68
        c.set_line_width(.6)
        c.set_source_rgba(*self.tinta, .28)
        for i in range(5):
            y = arriba + (piso - arriba) * i / 4
            c.move_to(5, y)
            c.line_to(der, y)
        c.stroke()
        c.move_to(5, piso)
        for i, v in enumerate(self.curva):
            c.line_to(5 + (der - 5) * i / 59, piso - (piso - arriba) * max(0, min(1, v)))
        c.line_to(der, piso)
        c.close_path()
        c.set_source_rgba(*self.tinta, .35)
        c.fill_preserve()
        c.set_source_rgba(*self.tinta, .95)
        c.set_line_width(1.3)
        c.stroke()
        ancho = (w - der - 12) / 8
        for i, v in enumerate(self.barras):
            c.rectangle(der + 6 + i * ancho, piso - (piso - arriba) * v, ancho * .68, (piso - arriba) * v)
        c.fill()


NOTAS = (("..##", "..#.", "..#.", "###.", "##.."), (".####", ".#..#", ".#..#", "##.##", "##.##"))


class Notas:
    """Notas musicales de pixeles que salen de un parlante."""

    def __init__(self, d, _base, escala, semilla):
        self.e, (x, y), self.alto, self.az = escala, d["desde"], d.get("alto", 190), random.Random(semilla)
        self.x, self.y, self.w, self.h = x - 60, y - self.alto, 150, self.alto + 10
        self.colores, self.p, self.vivas, self.sig = d["colores"], d.get("pixel", 4), [], .5

    def avanzar(self, t, dt):
        if t > self.sig:
            self.sig = t + self.az.choice((.69, 1.38, 1.38, 2.07))      # al golpe de la musica
            self.vivas.append([self.az.uniform(45, 75), t, self.az.choice(NOTAS), self.az.choice(self.colores), self.az.random() * 6])
        self.vivas = [n for n in self.vivas if t - n[1] < 4]

    def dibujar(self, c, t):
        p = self.p
        for x, n, dibujo, color, f in self.vivas:
            k = (t - n) / 4
            x = round((x + 22 * math.sin(k * 7 + f) * k + 18 * k) / p) * p      # a saltos, como un juego viejo
            y = round((self.h - 30 - k * (self.h - 35)) / p) * p
            for j, fila in enumerate(dibujo):
                for i, v in enumerate(fila):
                    if v == "#":
                        c.rectangle(x + i * p, y + j * p, p, p)
            c.set_source_rgba(*color, min(1, (1 - k) * 2))
            c.fill()


class Naves:
    """Carros voladores de pixeles que pasan por una ventana, y de vez en cuando una estrella fugaz."""

    def __init__(self, d, _base, escala, semilla):
        self.e, self.vidrio, self.az = escala, d["vidrio"], random.Random(semilla)
        self.x, self.y, self.w, self.h = caja_de(self.vidrio)
        self.p, self.colores, self.carriles = d.get("pixel", 4), d["colores"], d["carriles"]
        self.naves, self.sig, self.estrella, self.sale = [], 1.0, None, 5.0

    def avanzar(self, t, dt):
        az = self.az
        if t > self.sig:
            self.sig = t + az.uniform(1.6, 5)
            y, lado = az.choice(self.carriles)
            self.naves.append({"x": -40 if lado > 0 else self.w + 40, "y": y - self.y + az.uniform(-10, 10), "v": lado * az.uniform(55, 120), "c": az.choice(self.colores), "f": az.random() * 6})
        for n in self.naves:
            n["x"] += n["v"] * dt
        self.naves = [n for n in self.naves if -60 < n["x"] < self.w + 60]
        if t > self.sale:
            self.estrella, self.sale = (az.uniform(.45, .85) * self.w, az.uniform(0, .10) * self.h, t), t + az.uniform(7, 18)

    def dibujar(self, c, t):
        camino(c, [(x - self.x, y - self.y) for x, y in self.vidrio])
        c.clip()
        p = self.p
        if self.estrella and t - self.estrella[2] < .9:
            x, y, n = self.estrella
            k = (t - n) / .9
            for i in range(9):
                c.rectangle(round((x - 220 * k + i * 9) / p) * p, round((y + 110 * k - i * 4.5) / p) * p, p, p)
                c.set_source_rgba(1, .95, .75, (1 - i / 9) * (1 - k))
                c.fill()
        for n in self.naves:
            s = 1 if n["v"] > 0 else -1
            x, y = round(n["x"] / p) * p, round((n["y"] + 5 * math.sin(t + n["f"])) / p) * p
            for i in range(7):                      # estela
                c.rectangle(x - s * (5 + i) * p, y + p, p, p)
                c.set_source_rgba(*n["c"], .7 * (1 - i / 7))
                c.fill()
            c.set_source_rgb(.11, .07, .30)
            c.rectangle(x - 4 * p, y, 8 * p, 2 * p)
            c.rectangle(x - 2 * p, y - p, 4 * p, p)
            c.fill()
            c.set_source_rgb(.35, .92, .63)
            c.rectangle(x - p + (s > 0) * p, y - p, p, p)
            c.fill()
            c.set_source_rgb(1, .95, .75)
            c.rectangle(x + (3 * p if s > 0 else -4 * p), y, p, p)
            c.fill()


def sin_lluvia(s):
    """Quita las rayas de lluvia pintadas en el fondo, que se verian quietas detras de las que caen."""
    from PIL import Image, ImageChops, ImageFilter
    w, h = s.get_width(), s.get_height()
    im = Image.frombuffer("RGB", (w, h), bytes(s.get_data()), "raw", "BGRX", s.get_stride())
    liso = im.resize((w // 2, h // 2), Image.BILINEAR).filter(ImageFilter.MedianFilter(17)).resize((w, h), Image.BICUBIC)
    (r, g, b), (r2, g2, b2) = im.split(), liso.split()
    raya = ImageChops.lighter(ImageChops.subtract(g, g2), ImageChops.subtract(b, b2)).point([255 if v > 9 else 0 for v in range(256)])
    frio = ImageChops.subtract(b, r).point([255 if v > 25 else 0 for v in range(256)])
    m = ImageChops.multiply(raya, frio).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1))
    r, g, b = Image.composite(liso, im, m).split()
    n = cairo.ImageSurface.create_for_data(bytearray(Image.merge("RGBA", (b, g, r, Image.new("L", (w, h), 255))).tobytes()), cairo.FORMAT_RGB24, w, h, w * 4)
    return n


class Gatito:
    """Un gato sentado: parpadea, sacude una oreja y de vez en cuando ladea la cabeza.
    ojos: x, y, ancho, alto e inclinacion de cada uno; orejas: base y punta; cuello: sobre que punto gira la cabeza;
    cabeza: su contorno; pelo: centro de un pedazo liso, para hacer de ahi los parpados."""
    fps = 20
    PASOS = 6

    def __init__(self, d, base, escala, semilla):
        import numpy as np
        from PIL import ImageFilter
        self.np, self.e, (self.x, self.y, self.w, self.h), self.az = np, escala, d["zona"], random.Random(semilla)
        e, W, H = escala, math.ceil(self.w * escala), math.ceil(self.h * escala)
        self.W, self.H, self.caras = W, H, []
        for k in range(self.PASOS):                 # de ojos abiertos a cerrados
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
            c = cairo.Context(s)
            c.scale(e, e)
            c.translate(-self.x, -self.y)
            c.save()
            c.scale(1 / e, 1 / e)
            c.set_source_surface(base)
            c.paint()
            c.restore()
            for ojo in d["ojos"] if k else ():
                self.parpado(c, base, ojo, k / (self.PASOS - 1), d["pelo"])
            s.flush()
            self.caras.append(np.ndarray((H, W, 4), np.uint8, bytes(s.get_data())).astype(np.int32).reshape(-1, 4))
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        px, py = xx / e + self.x, yy / e + self.y
        a, b = d["cuello"]
        peso = np.clip((b - 4 - py) / 60, 0, 1)     # en el cuello se funde con el cuerpo
        peso = peso * peso * (3 - 2 * peso) * e
        self.giro = -(py - b) * peso, (px - a) * peso
        self.orejas = []
        for (a, b), (c, f), ancho in d["orejas"]:
            largo = math.dist((a, b), (c, f))
            ux, uy = (c - a) / largo, (f - b) / largo
            s, n = ((px - a) * ux + (py - b) * uy) / largo, (px - a) * -uy + (py - b) * ux
            peso = np.clip(s, 0, 1) ** 1.3 * np.exp(-(n / ancho) ** 4) * np.exp(-(np.clip(s - 1, 0, 9) * largo / 8) ** 2) * e
            self.orejas.append((-uy * peso, ux * peso))
        campos = [k for par in (self.giro, *self.orejas) for k in par]
        corte = silueta(d["cabeza"], d["zona"], e, .7)
        m = np.asarray(corte, np.float32)[..., None] / 255
        # lo que hay detras: se rellena desde el borde hacia adentro, para lo poco que se destapa al moverse
        detras, falta = self.caras[0].reshape(H, W, 4)[..., :3].astype(np.float32), np.asarray(corte) > 4
        for _ in range(round(13 * e)):
            hay = ~falta
            suma, n = np.zeros_like(detras), np.zeros((H, W), np.float32)
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                vale = np.roll(hay, (dy, dx), (0, 1))
                suma += np.roll(detras, (dy, dx), (0, 1)) * vale[..., None]
                n += vale
            toca = falta & (n > 0)
            detras[toca] = suma[toca] / n[toca][:, None]
            falta = falta & ~toca
        from PIL import Image
        liso = Image.fromarray(detras.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5 * e))
        detras = np.where(np.asarray(corte)[..., None] > 4, np.asarray(liso, np.float32), detras)
        self.caras = [np.dstack([k.reshape(H, W, 4)[..., :3] * m, 255 * m]).astype(np.int32).reshape(-1, 4) for k in self.caras]
        usa = np.asarray(corte.point([255 if v > 4 else 0 for v in range(256)]).filter(ImageFilter.MaxFilter(round(11 * e) // 2 * 2 + 1))) > 0
        usa &= (xx > 1) & (yy > 1) & (xx < W - 2) & (yy < H - 2) & (py < d["cuello"][1] + 4)
        self.ij = np.nonzero(usa)
        self.detras = np.dstack([detras, np.full((H, W), 255)]).astype(np.int32)[self.ij]
        campos = [k[self.ij] for k in campos]
        self.campos = list(zip(campos[::2], campos[1::2]))
        self.px, self.py, self.lugar = xx[self.ij], yy[self.ij], self.ij[0] * W + self.ij[1]
        self.sale = np.zeros((H * W, 4), np.uint8)
        self.sup = cairo.ImageSurface.create_for_data(memoryview(self.sale).cast("B"), cairo.FORMAT_ARGB32, W, H, W * 4)
        self.sup.set_device_scale(e, e)
        self.angulo, self.desde, self.hacia, self.cambia, self.gira = 0.0, 0.0, 0.0, -9.0, 4.0
        self.cierra, self.lento, self.tic, self.cual, self.pose, self.nuevo = 2.0, False, 3.0, 0, None, True
        self.avanzar(0, 0)

    def parpado(self, c, base, ojo, k, pelo):
        """El parpado baja, con pelo de ahi mismo, y al cerrar queda una rayita curva."""
        x, y, rx, ry, inclina = ojo
        hasta = -ry + 1.5 * ry * k

        def linea(sube=0):
            c.curve_to(-rx * .5, hasta + ry * .42 - sube, rx * .5, hasta + ry * .42 - sube, rx, hasta - ry * .3 - sube)
        c.save()
        c.translate(x, y)
        c.rotate(math.radians(inclina))
        c.push_group()
        c.move_to(-rx * 1.3, -ry * 1.4)
        c.line_to(-rx, hasta - ry * .3)
        linea()
        c.line_to(rx * 1.3, -ry * 1.4)
        c.close_path()
        if k == 1:                                  # cerrado del todo: tampoco se ve nada por debajo
            c.new_path()
            c.rectangle(-rx * 1.3, -ry * 1.4, rx * 2.6, ry * 2.8)
        c.clip()
        c.rotate(-math.radians(inclina))
        c.scale(1 / self.e, 1 / self.e)
        c.set_source_surface(base, -pelo[0] * self.e, -pelo[1] * self.e)
        c.paint()
        c.pop_group_to_source()
        suave = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
        for p, a in ((0, 1), (.86, 1), (1, 0)):
            suave.add_color_stop_rgba(p, 0, 0, 0, a)
        suave.set_matrix(cairo.Matrix(1 / (rx * 1.08), 0, 0, 1 / (ry * 1.08)))
        c.mask(suave)
        c.move_to(-rx * .92, hasta - ry * .24)
        linea()
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgba(.02, .025, .04, .55 + .45 * k)
        c.set_line_width(1.6 + 1.2 * k)
        c.stroke()
        c.restore()

    def avanzar(self, t, _dt):
        az, np = self.az, self.np
        dura = 1.5 if self.lento else .26
        if t > self.cierra + dura:
            self.cierra, self.lento = t + az.choice((.12, *(az.uniform(2.5, 7) for _ in range(5)))), az.random() < .22    # a veces doble, a veces lento y carinoso
        k = (t - self.cierra) / dura
        ojo = round(min(1, math.sin(math.pi * k) * 1.5) * (self.PASOS - 1)) if 0 < k < 1 else 0
        if t > self.gira:
            self.desde, self.hacia, self.cambia = self.hacia, az.choice([a for a in (-2.6, -1.2, 0, 1.6, 2.6) if a != self.hacia]), t
            self.gira = t + az.uniform(5, 12)
        k = min(1, (t - self.cambia) / 1.1)
        angulo = math.radians(self.desde + (self.hacia - self.desde) * k * k * (3 - 2 * k))
        if t > self.tic + .5:
            self.tic, self.cual = t + az.uniform(2.5, 8), az.randrange(len(self.orejas))
        k = (t - self.tic) / .5
        oreja = round(6.5 * math.sin(k * math.pi * 4) * (1 - k), 2) if 0 < k < 1 else 0
        pose = ojo, round(angulo, 4), self.cual if oreja else 0, oreja
        if pose == self.pose:
            return
        self.pose, self.nuevo = pose, True
        mueve = [angulo] + [oreja if i == self.cual else 0 for i in range(len(self.orejas))]
        x = np.clip(self.px - sum(c[0] * m for c, m in zip(self.campos, mueve)), 0, self.W - 1.01)
        y = np.clip(self.py - sum(c[1] * m for c, m in zip(self.campos, mueve)), 0, self.H - 1.01)
        i, j = x.astype(np.int32), y.astype(np.int32)
        u, v = ((x - i) * 256).astype(np.int32)[:, None], ((y - j) * 256).astype(np.int32)[:, None]
        k, q = j * self.W + i, self.caras[ojo]
        arriba = q[k] * (256 - u) + q[k + 1] * u
        abajo = q[k + self.W] * (256 - u) + q[k + self.W + 1] * u
        sale = (arriba * (256 - v) + abajo * v) >> 16
        self.sale[self.lugar] = np.minimum(255, sale + self.detras * (255 - sale[:, 3:]) // 255)
        self.sup.mark_dirty()

    def sucio(self):
        """Quieto no gasta: solo se vuelve a pintar cuando cambia de pose."""
        hay, self.nuevo = self.nuevo, False
        return [(0, 0, self.w, self.h)] if hay else []

    def dibujar(self, c, _t):
        c.set_source_surface(self.sup)
        c.paint()


class Vinilo:
    """Un disco visto casi de lado: la luz se queda quieta y giran la etiqueta y las rayitas de los surcos."""
    fps = 20

    def __init__(self, d, _base, escala, semilla):
        self.e, (self.cx, self.cy, self.rx, self.ry), self.vueltas = escala, d["disco"], d.get("vueltas", .4)
        self.etiqueta, self.delante, self.tinta, self.a = d["etiqueta"], d.get("delante", []), d.get("tinta", (.42, .13, .13)), 0.0
        self.x, self.y = max(0, math.floor(self.cx - self.rx)), math.floor(self.cy - self.ry)
        self.w, self.h = math.ceil(self.cx + self.rx) - self.x, math.ceil(self.ry * 2)
        az = random.Random(semilla)
        self.rayas = [(az.uniform(.40, .93), az.random() * 6.28, az.uniform(.10, .55), az.uniform(.05, .17)) for _ in range(34)]

    def avanzar(self, _t, dt):
        self.a = (self.a + dt * self.vueltas * 2 * math.pi) % (2 * math.pi)

    def dibujar(self, c, _t):
        c.translate(-self.x, -self.y)
        c.rectangle(self.x, self.y, self.w, self.h)
        for p in self.delante:
            c.new_sub_path()
            for q in p:
                c.line_to(*q)
            c.close_path()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.clip()
        c.set_fill_rule(cairo.FILL_RULE_WINDING)
        for r, f, largo, fuerza in self.rayas:
            c.save()
            c.translate(self.cx, self.cy)
            c.scale(self.rx * r, self.ry * r)
            c.new_path()
            c.arc(0, 0, 1, f + self.a, f + self.a + largo)
            c.restore()
            c.set_line_width(1.2)
            c.set_source_rgba(.75, .92, .95, fuerza * 1.5)
            c.stroke()
        x, y, rx, ry = self.etiqueta
        c.translate(x, y)
        c.scale(rx, ry)
        c.rotate(self.a)
        c.set_source_rgba(*self.tinta, .62)
        for k in range(3):                          # renglones del sello
            c.rectangle(-.34 + .05 * k, .42 + .14 * k, .68 - .10 * k, .06)
        c.fill()
        c.arc(0, 0, .88, .3, 2.5)
        c.set_line_width(.05)
        c.stroke()
        c.arc(0, 0, .88, 3.4, 5.6)
        c.stroke()
        for dx, dy, r in ((0, -.42, .17), (-.24, -.60, .085), (-.09, -.73, .085), (.09, -.73, .085), (.24, -.60, .085)):      # una huellita
            c.arc(dx, dy, r, 0, 2 * math.pi)
            c.fill()


class Dedos:
    """Dedos de la propia imagen que teclean: se recorta cada uno y gira desde su nudillo.
    contorno: el dedo, con un poco de palma; nudillo: sobre que punto gira; punta: el otro extremo; sube: cuanto se levanta la punta."""
    fps = 25
    POSES = 9

    def __init__(self, d, base, escala, semilla):
        import numpy as np
        self.e, (self.x, self.y, self.w, self.h), self.az = escala, d["zona"], random.Random(semilla)
        e, W, H = escala, math.ceil(self.w * escala), math.ceil(self.h * escala)
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c = cairo.Context(s)
        c.set_source_surface(base, -self.x * e, -self.y * e)
        c.paint()
        s.flush()
        foto = np.ndarray((H, W, 4), np.uint8, bytes(s.get_data()))[..., :3].astype(np.float32)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.dedos = []
        for dedo in d["dedos"]:
            m = np.asarray(silueta(dedo["contorno"], d["zona"], e, .5), np.float32) / 255
            detras, falta = foto.copy(), m > .02         # lo que hay detras: se rellena desde los lados, como van las teclas
            while falta.any():
                suma, n = np.zeros_like(foto), np.zeros((H, W), np.float32)
                for dy, dx in ((0, 1), (0, -1)):
                    vale = np.roll(~falta, (dy, dx), (0, 1))
                    suma += np.roll(detras, (dy, dx), (0, 1)) * vale[..., None]
                    n += vale
                toca = falta & (n > 0)
                detras[toca] = suma[toca] / n[toca][:, None]
                falta &= ~toca
            (a, b), (p, q) = dedo["nudillo"], dedo["punta"]
            largo = math.dist((a, b), (p, q))
            rx, ry = xx / e + self.x - a, yy / e + self.y - b
            peso = np.clip((rx * (p - a) + ry * (q - b)) / largo / (largo * .45), 0, 1)        # en el nudillo no se mueve nada
            peso = peso * peso * (3 - 2 * peso) * dedo.get("sube", 6) / largo
            poses = []
            for k in range(self.POSES):
                g = -peso * k / (self.POSES - 1) * dedo.get("lado", 1)                          # de donde viene cada punto
                u = np.clip((rx * np.cos(g) - ry * np.sin(g) + a - self.x) * e, 0, W - 1.01)
                v = np.clip((rx * np.sin(g) + ry * np.cos(g) + b - self.y) * e, 0, H - 1.01)
                i, j = u.astype(int), v.astype(int)
                fu, fv = (u - i)[..., None], (v - j)[..., None]
                capa = np.dstack([foto * m[..., None], m])
                capa = (capa[j, i] * (1 - fu) + capa[j, i + 1] * fu) * (1 - fv) + (capa[j + 1, i] * (1 - fu) + capa[j + 1, i + 1] * fu) * fv
                alfa = capa[..., 3:]
                pinta = np.maximum(m, alfa[..., 0])[..., None]                                  # solo donde esta o estaba el dedo
                color = (capa[..., :3] + detras * (1 - alfa)) * pinta
                datos = np.dstack([color, 255 * pinta]).clip(0, 255).astype(np.uint8).copy()
                t = cairo.ImageSurface.create_for_data(memoryview(datos).cast("B"), cairo.FORMAT_ARGB32, W, H, W * 4)
                t.set_device_scale(e, e)
                poses.append(t)
            self.dedos.append(poses)
        n = len(self.dedos)
        self.pose, self.golpe, self.sig, self.hasta, self.nuevo = [0] * n, [-9.0] * n, 1.0, 5.0, True

    def avanzar(self, t, _dt):
        az = self.az
        if t > self.hasta:                          # escribe un rato y se queda pensando
            self.sig, self.hasta = t + az.uniform(2, 5), t + az.uniform(7, 13)
        if t > self.sig:
            libres = [i for i, g in enumerate(self.golpe) if t - g > .34]
            if libres:
                self.golpe[az.choice(libres)] = t
            self.sig = t + az.choice((.36, .42, .42, .55, .7, 1.1))
        pose = []
        for g in self.golpe:                        # sube con calma y cae rapido
            u = (t - g) / .34
            k = math.sin(math.pi / 2 * u / .6) if u < .6 else math.cos(math.pi / 2 * (u - .6) / .4) if u < 1 else 0
            pose.append(round(k * (self.POSES - 1)))
        if pose != self.pose:
            self.pose, self.nuevo = pose, True

    def sucio(self):
        hay, self.nuevo = self.nuevo, False
        return [(0, 0, self.w, self.h)] if hay else []

    def dibujar(self, c, _t):
        for poses, k in zip(self.dedos, self.pose):
            if k:                                   # abajo es la imagen tal cual
                c.set_source_surface(poses[k], 0, 0)
                c.paint()


TIPOS = {"dedos": Dedos, "gatitos": Gatito, "vinilos": Vinilo, "nubes": Nubes, "aves": Aves, "mece": Mece, "hebras": Hebras, "pasitos": Pasito, "ventanas": Ventana, "aparatos": Luces, "parlantes": Parlante, "teles": Tele, "codigos": Codigo,
         "pantallas": Pantalla, "discos": Disco, "bombillos": Bombillos, "lavas": Lava, "vapores": Vapor,
         "destellos": Destellos, "lluvias": Lluvia, "consolas": Consola, "graficas": Grafica, "leds": Leds, "notas": Notas, "naves": Naves}


def escena(imagen):
    return json.loads((AQUI / "FondosVivos.json").read_text()).get(Path(imagen).name)


def cargar_base(imagen, w, h):
    """La imagen como la pone swww: llena la pantalla y recorta lo que sobra."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GdkPixbuf
    p = GdkPixbuf.Pixbuf.new_from_file(str(imagen))
    k = max(w / p.get_width(), h / p.get_height())
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    c = cairo.Context(s)
    q = p.scale_simple(round(p.get_width() * k), round(p.get_height() * k), GdkPixbuf.InterpType.BILINEAR)
    Gdk.cairo_set_source_pixbuf(c, q, (w - q.get_width()) / 2, (h - q.get_height()) / 2)
    c.paint()
    return s


def ventanas_de(imagen, w=1920, h=1080):
    d = escena(imagen)
    if not d:
        return []
    base = cargar_base(imagen, w, h)
    return [k(v, base, w / LADO[0], i + 3) for nombre, k in TIPOS.items() for i, v in enumerate(d.get(nombre, []))]


# ---------- las capas sobre el escritorio ----------

def hypr(que):
    """Como hyprctl -j, pero hablandole directo a Hyprland: se pregunta cada segundo."""
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(2)
        s.connect(f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket.sock")
        s.sendall(b"j/" + que.encode())
        return json.loads(b"".join(iter(lambda: s.recv(65536), b"")))


def enchufado():
    for f in Path("/sys/class/power_supply").glob("*/type"):
        if f.read_text().strip() == "Mains":
            return (f.parent / "online").read_text().strip() == "1"
    return True


class Vivo:
    def __init__(self, solo=None):
        global Gdk, GLib, Gtk, Layer
        import gi
        for lib, ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GtkLayerShell", "0.1")):
            gi.require_version(lib, ver)
        from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as Layer
        self.visto, self.fondos = -9.0, {}
        self.solo, self.puestas = solo, {}          # pantalla -> {"clave", "desde", "capas"}
        self.turno()

    def turno(self):
        self.revisar()
        hay = any(p["capas"] is None or p["capas"] for p in self.puestas.values())
        GLib.timeout_add(1000 if hay else 2500, self.turno)     # sin nada que mover, mira menos seguido
        return False

    def revisar(self):
        if APAGADO.exists():
            for n in list(self.puestas):
                self.quitar(n)
            return
        try:
            pantallas = {m["name"]: m for m in hypr("monitors")}
            if time.monotonic() - self.visto > 2:
                self.visto, self.fondos = time.monotonic(), dict(re.findall(
                    r"^:? ?([^:\n]+): .*displaying: image: (.+)$", subprocess.check_output(["swww", "query"], text=True, timeout=2), re.M))
            fondos = self.fondos
            clientes = hypr("clients")
        except (OSError, ValueError, subprocess.SubprocessError):
            return
        corriente = enchufado()
        for n in set(self.puestas) - set(pantallas):
            self.quitar(n)
        for n, m in pantallas.items():
            if self.solo and n != self.solo:
                continue
            w, h = round(m["width"] / m["scale"]), round(m["height"] / m["scale"])
            clave = (fondos.get(n), w, h, m["x"], m["y"])
            if self.puestas.get(n, {}).get("clave") != clave:
                self.quitar(n)
                self.puestas[n] = {"clave": clave, "desde": time.monotonic(), "capas": None}
            puesta = self.puestas[n]
            if puesta["capas"] is None:
                if time.monotonic() - puesta["desde"] < 2.1:    # deja terminar el cambio de fondo de swww
                    continue
                puesta["capas"] = self.poner(m, *clave[:3])
            tapan = [(*c["at"], *c["size"]) for c in clientes
                     if c["mapped"] and not c["hidden"] and c["workspace"].get("name") in (m["activeWorkspace"]["name"], m["specialWorkspace"].get("name") or None)]
            for capa in self.puestas[n]["capas"]:
                v = capa["v"]
                puntos = [(m["x"] + v.x + v.w * (i + .5) / 6, m["y"] + v.y + v.h * (j + .5) / 6) for i in range(6) for j in range(6)]
                vistos = sum(not any(x <= px < x + a and y <= py < y + b for x, y, a, b in tapan) for px, py in puntos)
                self.mover(capa, corriente and m.get("dpmsStatus", True) and vistos >= 3)

    def poner(self, m, imagen, w, h):
        if not imagen or abs(w / h - LADO[0] / LADO[1]) > .01:
            return []
        try:
            ventanas = ventanas_de(imagen, w, h)
        except Exception as e:
            print(e, file=sys.stderr)
            return []
        capas = []
        for v in ventanas:
            k = v.e                                 # de aqui en adelante, medidas de la pantalla
            g = Gtk.Window()
            g.set_app_paintable(True)
            g.set_visual(g.get_screen().get_rgba_visual())
            Layer.init_for_window(g)
            Layer.set_namespace(g, "fondo-vivo")
            Layer.set_layer(g, Layer.Layer.BACKGROUND)
            Layer.set_exclusive_zone(g, -1)
            Layer.set_monitor(g, Gdk.Display.get_default().get_monitor_at_point(m["x"] + 1, m["y"] + 1))
            for lado, margen in ((Layer.Edge.LEFT, v.x * k), (Layer.Edge.TOP, v.y * k)):
                Layer.set_anchor(g, lado, True)
                Layer.set_margin(g, lado, round(margen))
            g.set_size_request(math.ceil(v.w * k), math.ceil(v.h * k))
            capa = {"v": v, "g": g, "reloj": 0, "t": 0.0, "antes": 0}
            g.connect("draw", self.dibujar, capa)
            g.connect("realize", lambda g: g.get_window().input_shape_combine_region(cairo.Region(), 0, 0))
            g.show_all()
            capas.append(capa)
        return capas

    def dibujar(self, _g, c, capa):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        c.scale(capa["v"].e, capa["v"].e)
        capa["v"].dibujar(c, capa["t"])
        return True

    def mover(self, capa, si):
        if si and not capa["reloj"]:
            capa["antes"] = time.monotonic()
            capa["reloj"] = GLib.timeout_add(1000 // getattr(capa["v"], "fps", FPS), self.cuadro, capa)
        elif not si and capa["reloj"]:
            GLib.source_remove(capa["reloj"])
            capa["reloj"] = 0

    def cuadro(self, capa):
        ahora = time.monotonic()
        dt = min(.2, ahora - capa["antes"])
        capa["antes"] = ahora
        capa["t"] += dt
        capa["v"].avanzar(capa["t"], dt)
        if hasattr(capa["v"], "sucio"):
            for zona in capa["v"].sucio():
                x, y, w, h = (k * capa["v"].e for k in zona)
                capa["g"].queue_draw_area(math.floor(x), math.floor(y), math.ceil(w) + 2, math.ceil(h) + 2)
        else:
            capa["g"].queue_draw()
        return True

    def quitar(self, n):
        for capa in self.puestas.pop(n, {}).get("capas") or []:
            self.mover(capa, False)
            capa["g"].destroy()


if __name__ == "__main__":
    os.environ["GDK_BACKEND"] = "wayland"
    cerrojo = open(Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "fondo-vivo.lock", "w")
    try:
        fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)     # uno solo
    except OSError:
        sys.exit()
    Vivo(sys.argv[1] if len(sys.argv) > 1 else None)
    Gtk.main()
