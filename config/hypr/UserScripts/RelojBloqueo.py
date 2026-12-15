#!/usr/bin/python3
"""Reloj analogico para la pantalla de bloqueo (hyprlock no trae uno).

Dibuja la hora actual en un PNG y escribe su ruta. hyprlock lo llama cada segundo y
recarga la imagen al ver que el archivo cambio (siempre el mismo: con dos se liaba).
"""
import math, os, time
import cairo

LADO = 760                      # se dibuja al doble y hyprlock lo reduce: queda nitido
ROSA, VIOLETA, AZUL = (1, .37, .64), (.73, .60, .97), (.49, .65, 1)


def color(ctx, c, a=1):
    ctx.set_source_rgba(*c, a)


def aguja(ctx, angulo, largo, ancho, c, cola=0.0):
    ctx.save()
    ctx.rotate(angulo)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for dx, grosor, cc, alfa in ((3, ancho, (0, 0, 0), .35), (0, ancho, c, 1)):   # sombra y trazo
        ctx.set_line_width(grosor)
        color(ctx, cc, alfa)
        ctx.move_to(dx, largo * cola + dx)
        ctx.line_to(dx, -largo + dx)
        ctx.stroke()
    ctx.restore()


def dibujar(ruta):
    t = time.localtime()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, LADO, LADO)
    ctx = cairo.Context(sup)
    r = LADO / 2
    ctx.translate(r, r)

    # esfera de cristal oscuro con borde degradado
    ctx.arc(0, 0, r - 8, 0, 2 * math.pi)
    fondo = cairo.RadialGradient(0, -r * .3, r * .1, 0, 0, r)
    fondo.add_color_stop_rgba(0, .16, .13, .27, .80)
    fondo.add_color_stop_rgba(1, .06, .05, .12, .85)
    ctx.set_source(fondo)
    ctx.fill_preserve()
    borde = cairo.LinearGradient(-r, -r, r, r)
    for p, c in ((0, ROSA), (.5, VIOLETA), (1, AZUL)):
        borde.add_color_stop_rgba(p, *c, 1)
    ctx.set_source(borde)
    ctx.set_line_width(10)
    ctx.stroke()

    # marcas: gruesas en las horas, finas en los minutos
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(60):
        hora = i % 5 == 0
        ctx.save()
        ctx.rotate(i * math.pi / 30)
        ctx.set_line_width(9 if hora else 3)
        color(ctx, (1, 1, 1), .95 if hora else .35)
        ctx.move_to(0, -(r - 34))
        ctx.line_to(0, -(r - (78 if hora else 52)))
        ctx.stroke()
        ctx.restore()

    # numeros 12, 3, 6, 9
    ctx.select_font_face("JetBrainsMono Nerd Font", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(64)
    color(ctx, (1, 1, 1), .9)
    for n in (12, 3, 6, 9):
        a = n * math.pi / 6
        x, y = math.sin(a) * (r - 128), -math.cos(a) * (r - 128)
        ext = ctx.text_extents(str(n))
        ctx.move_to(x - ext.width / 2 - ext.x_bearing, y - ext.height / 2 - ext.y_bearing)
        ctx.show_text(str(n))

    h, m, s = t.tm_hour % 12, t.tm_min, t.tm_sec
    aguja(ctx, (h + m / 60) * math.pi / 6, r * .48, 20, VIOLETA, .10)
    aguja(ctx, (m + s / 60) * math.pi / 30, r * .70, 13, AZUL, .10)
    aguja(ctx, s * math.pi / 30, r * .80, 6, ROSA, .20)
    color(ctx, ROSA)
    ctx.arc(0, 0, 16, 0, 2 * math.pi)
    ctx.fill()
    color(ctx, (1, 1, 1))
    ctx.arc(0, 0, 6, 0, 2 * math.pi)
    ctx.fill()

    temporal = ruta + ".tmp"
    sup.write_to_png(temporal)
    os.replace(temporal, ruta)


carpeta = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
ruta = f"{carpeta}/reloj-bloqueo.png"
dibujar(ruta)
print(ruta)
