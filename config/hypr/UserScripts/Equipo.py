#!/usr/bin/python3
"""Equipo: como esta el computador, en un panel que sale de los medidores de la barra.   Equipo.py   (otra vez lo cierra)

Calor, procesador, grafica NVIDIA, memoria y discos con su grafica del ultimo minuto, y los programas que mas gastan.
Lo que el equipo no tenga, no sale. El modo de energia va aparte, en Temperatura.py.
"""
import atexit
import fcntl
import math
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import Barras
from Traduccion import ES, tr

BARRA = 0               # la barra donde estan los medidores
ANCHO = 780
PUNTOS = 61             # uno por segundo
g = chr
VERDE, AMARILLO, NARANJA, ROJO = "#8bd5a0", "#ffd43b", "#ff9e64", "#ff7a90"
# ---------------- Lecturas ----------------
def leer(p):
    try:
        return Path(p).read_text().strip()
    except OSError:
        return ""


def grados(p):
    t = leer(p)
    return int(t) / 1000 if t.lstrip("-").isdigit() else None


def sensores():
    """(entrada del procesador, su limite, {disco: entrada})"""
    cpu, limite, discos = None, 100, {}
    for h in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        nombre = leer(h / "name")
        if nombre in ("coretemp", "k10temp", "zenpower"):
            cpu, limite = h / "temp1_input", grados(h / "temp1_crit") or 100
        elif nombre in ("nvme", "drivetemp"):
            discos[(h / "device").resolve().name] = h / "temp1_input"
    return cpu or Path("/sys/class/thermal/thermal_zone0/temp"), limite, discos


def nvidia_despierta():
    """Solo se le pregunta si ya esta encendida: preguntarle la despierta."""
    for d in Path("/sys/bus/pci/drivers/nvidia").glob("0000:*"):
        if leer(d / "class").startswith("0x03"):
            return leer(d / "power/runtime_status") == "active"
    return None


def ocupacion():
    """[(trabajado, total)] del procesador entero y de cada nucleo, en tics."""
    r = []
    for l in leer("/proc/stat").splitlines():
        if not l.startswith("cpu"):
            break
        v = [int(k) for k in l.split()[1:9]]
        r.append((sum(v) - v[3] - v[4], sum(v)))
    return r


def velocidad():
    """GHz del nucleo mas rapido en este momento."""
    v = [int(leer(p) or 0) for p in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq")]
    return max(v, default=0) / 1e6


def memoria():
    """GB: total, usada, la que guarda archivos y se suelta sola, y la de intercambio en uso."""
    m = {l.split(":")[0]: int(l.split()[1]) / 1048576 for l in leer("/proc/meminfo").splitlines()}
    usada = m["MemTotal"] - m["MemAvailable"]
    return m["MemTotal"], usada, max(0, m["MemAvailable"] - m["MemFree"]), m.get("SwapTotal", 0) - m.get("SwapFree", 0)


def unidades():
    """[(nombre, carpeta, disco)] de lo que esta montado, sin repetir ni contar el arranque."""
    r, vistos = [], set()
    for l in leer("/proc/self/mounts").splitlines():
        de, en = l.split()[:2]
        if not de.startswith("/dev/") or de.startswith("/dev/loop") or de in vistos or en.startswith(("/boot", "/snap", "/var/snap")):
            continue
        vistos.add(de)
        en = en.replace("\\040", " ")
        bloque = Path("/sys/class/block") / os.path.basename(os.path.realpath(de))
        real = bloque.resolve()
        disco = real.parent if (real / "partition").exists() else real
        r.append((tr("Sistema") if en == "/" else os.path.basename(en), en, disco.name))
    return sorted(r, key=lambda x: x[1] != "/")[:4]


def trafico(discos):
    """Bytes leidos y escritos hasta ahora."""
    a = b = 0
    for d in discos:
        v = leer(f"/sys/block/{d}/stat").split()
        if len(v) > 6:
            a, b = a + int(v[2]) * 512, b + int(v[6]) * 512
    return a, b


def modelo():
    for l in leer("/proc/cpuinfo").splitlines():
        if l.startswith("model name"):
            n = l.split(":")[1].replace("(R)", "").replace("(TM)", "").replace("Core ", "").split("@")[0]
            return " ".join(p for p in n.split() if p not in ("CPU", "Processor", "Gen") and not p.endswith("th"))
    return ""


def numero(v, d=1):
    """Con coma en español."""
    t = f"{v:.{d}f}"
    return t.replace(".", ",") if ES else t


def rapidez(b):
    return f"{numero(b / 1e6, 1 if b < 1e8 else 0)} MB/s" if b >= 1e5 else f"{b / 1e3:.0f} kB/s"


def nombre_de(pid, comm):
    """De un guion, el nombre del guion y no el del interprete."""
    if comm.startswith(("python", "bash", "sh", "node", "gjs")):
        try:
            for a in Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")[1:]:
                if a and not a.startswith("-"):
                    return os.path.basename(a) or comm
        except OSError:
            pass
    return comm


def trabajo():
    """{pid: (nombre corto, tics de procesador, GB de memoria propia)}"""
    r, pag = {}, os.sysconf("SC_PAGE_SIZE") / 1073741824
    for d in os.scandir("/proc"):
        if d.name.isdigit():
            t, m = leer(f"/proc/{d.name}/stat"), leer(f"/proc/{d.name}/statm").split()
            if t and m:
                a, b = t.index("("), t.rindex(")")
                c = t[b + 2:].split()
                r[d.name] = t[a + 1:b], int(c[11]) + int(c[12]), max(0, int(m[1]) - int(m[2])) * pag
    return r


def los_que_mas(antes, ahora, segundos, cuantos=4):
    """([(nombre, % de todo el procesador)], [(nombre, GB)]), sumando los procesos del mismo programa."""
    total = segundos * os.sysconf("SC_CLK_TCK") * (os.cpu_count() or 1)
    cpu, ram = {}, {}
    for pid, (comm, t, m) in ahora.items():
        gasto = t - antes[pid][1] if pid in antes else 0
        if int(pid) == os.getpid() or not (gasto or m > .02):
            continue
        n = nombre_de(pid, comm)
        cpu[n], ram[n] = cpu.get(n, 0) + gasto * 100 / total, ram.get(n, 0) + m
    return [sorted(((n, v) for n, v in d.items() if v > .005), key=lambda x: -x[1])[:cuantos] for d in (cpu, ram)]


def tono(t, limite=100):
    """Color y palabra segun lo cerca que este del limite."""
    r = t / limite
    return ((VERDE, tr("Fresco")) if r < .6 else (AMARILLO, tr("Normal")) if r < .78 else
            (NARANJA, tr("Caliente")) if r < .9 else (ROJO, tr("Muy caliente")))


AZUL, LIMA, LILA, ROSA = "#5cc8ff", "#9be15d", "#b4a5ff", "#ff9ecb"
CSS = b"""
window { background: transparent; }
.panel { background: rgb(34,36,54); border: 1px solid rgba(255,255,255,.14); border-radius: 16px; padding: 16px; }
.panel label { color: #e6e9f5; font-family: "JetBrainsMono Nerd Font"; font-size: 13px; }
.panel .gris { color: #a3aac6; font-size: 12px; }
.panel .grande { font-size: 32px; font-weight: bold; }
.panel .enorme { font-size: 40px; }
.panel .cifra { font-size: 24px; font-weight: bold; }
.panel .icono { font-size: 20px; }
.panel .fuerte { font-weight: bold; }
.tarjeta { background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.08); border-radius: 13px; padding: 12px 14px; }
.panel button { background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.10); border-radius: 11px; padding: 8px 4px;
                box-shadow: none; text-shadow: none; outline: none; }
.panel button:hover { background: rgba(255,255,255,.13); }
.panel button:focus { border-color: rgba(255,255,255,.45); }
.panel button.atajo { padding: 5px 12px; }
"""


def construir():
    """(la caja del panel, la funcion que la pone al dia cada segundo)"""
    import cairo
    from gi.repository import GLib, Gtk, Pango

    def lab(t="", clase=None, x=0.0):
        l = Gtk.Label(label=t, xalign=x)
        for k in (clase or "").split():
            l.get_style_context().add_class(k)
        return l

    def rgb(h):
        return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]

    def fila(*cosas, sep=10):
        """Las cosas en una fila; None empuja lo que sigue hacia la derecha."""
        b, fin = Gtk.Box(spacing=sep), False
        for c in cosas:
            if c is None:
                fin = True
                resto = Gtk.Box(spacing=sep)
                b.pack_end(resto, False, False, 0)
            else:
                (resto if fin else b).pack_start(c, False, False, 0)
        return b

    def columna(*cosas, sep=2, medio=False):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=sep, valign=Gtk.Align.CENTER if medio else Gtk.Align.FILL)
        for c in cosas:
            b.pack_start(c, False, False, 0)
        return b

    def tarjeta(*cosas):
        b = columna(*cosas, sep=8)
        b.get_style_context().add_class("tarjeta")
        return b

    def curva(c, puntos):
        c.move_to(*puntos[0])
        for (x, y), (x2, y2) in zip(puntos, puntos[1:]):
            m = (x + x2) / 2
            c.curve_to(m, y, m, y2, x2, y2)

    def grafica(alto, lineas, bajo=0, techo=100, raya=None):
        """lineas: [(historia, color o funcion que lo da)]. techo None: se acomoda a lo mas alto que haya."""
        a = Gtk.DrawingArea(hexpand=True)
        a.set_size_request(-1, alto)

        def pintar(a, c):
            w, h = a.get_allocated_width(), a.get_allocated_height()
            tope = techo or max(1e6, *(max(l, default=0) for l, _ in lineas)) * 1.15
            y = lambda v: h - 4 - (max(bajo, min(tope, v)) - bajo) / (tope - bajo) * (h - 10)
            c.set_line_width(1)
            c.set_source_rgba(1, 1, 1, .07)
            for k in range(4):
                c.move_to(0, round((h - 1) * k / 3) + .5)
                c.line_to(w, round((h - 1) * k / 3) + .5)
            c.stroke()
            if raya:
                c.set_dash([3, 4])
                c.set_source_rgba(*rgb(ROJO), .6)
                c.move_to(0, y(raya))
                c.line_to(w, y(raya))
                c.stroke()
                c.set_dash([])
            for n, (l, color) in enumerate(lineas):
                if not l:
                    continue
                col, ancho = rgb(color() if callable(color) else color), w - 6
                paso = ancho / (PUNTOS - 1)
                p = [(ancho - paso * (len(l) - 1 - k), y(v)) for k, v in enumerate(l)]
                if len(p) > 1:
                    if not n:
                        curva(c, p)
                        c.line_to(ancho, h)
                        c.line_to(p[0][0], h)
                        c.close_path()
                        d = cairo.LinearGradient(0, 0, 0, h)
                        d.add_color_stop_rgba(0, *col, .42)
                        d.add_color_stop_rgba(1, *col, .03)
                        c.set_source(d)
                        c.fill()
                    curva(c, p)
                    c.set_line_width(2 if not n else 1.6)
                    c.set_source_rgba(*col, 1 if not n else .85)
                    c.stroke()
                for r, f in ((5.5, .25), (2.6, 1)):
                    c.arc(*p[-1], r, 0, 2 * math.pi)
                    c.set_source_rgba(*col, f)
                    c.fill()
        a.connect("draw", pintar)
        return a

    def barrita(alto=8):
        """Barra de varios tramos: poner([(cuanto de 0 a 1, color, fuerza)])"""
        a = Gtk.DrawingArea(hexpand=True, valign=Gtk.Align.CENTER)
        a.set_size_request(60, alto)
        a.tramos = []

        def pintar(a, c):
            w, h = a.get_allocated_width(), a.get_allocated_height()
            r = h / 2
            c.arc(r, r, r, math.pi / 2, math.pi * 1.5)
            c.arc(w - r, r, r, -math.pi / 2, math.pi / 2)
            c.close_path()
            c.clip()
            c.set_source_rgba(1, 1, 1, .12)
            c.paint()
            x = 0
            for k, color, fuerza in a.tramos:
                c.rectangle(x, 0, w * k, h)
                c.set_source_rgba(*rgb(color), fuerza)
                c.fill()
                x += w * k
        a.connect("draw", pintar)

        def poner(tramos):
            a.tramos = tramos
            a.queue_draw()
        a.poner = poner
        return a

    def titulo(glifo, nombre, color, extra=""):
        i, cifra, e = lab(clase="icono"), lab(clase="cifra", x=1), lab(extra, "gris")
        i.set_markup(f"<span color='{color}'>{glifo}</span>")
        e.set_ellipsize(Pango.EllipsizeMode.END)
        e.set_max_width_chars(22)
        return fila(i, columna(lab(nombre, "fuerte"), e, sep=0, medio=True), None, cifra), cifra, e

    def color(l, c, t):
        l.set_markup(f"<span color='{c}'>{t}</span>")

    nueva = lambda: deque(maxlen=PUNTOS)
    s_cpu, limite, s_discos = sensores()
    montado = unidades()
    fisicos = sorted({d for *_, d in montado})
    h_calor, h_cpu, h_gpu, h_ram, h_lee, h_pone = (nueva() for _ in range(6))
    hay_nvidia = nvidia_despierta() is not None
    pico, areas = [0], []

    def con(a):
        areas.append(a)
        return a

    # ---- arriba: el calor
    termo, calor, estado, maxima = lab(clase="enorme"), lab(clase="grande"), lab(clase="fuerte"), lab(clase="gris")
    arriba = Gtk.Box(spacing=14)
    textos = columna(estado, maxima, medio=True)
    textos.set_size_request(200, -1)
    for x in (termo, calor, textos):
        arriba.pack_start(x, False, False, 0)
    arriba.pack_start(con(grafica(58, [(h_calor, lambda: tono(h_calor[-1], limite)[0])], 30, max(limite, 100), limite * .9)), True, True, 0)

    # ---- procesador
    t_cpu, c_cpu, _ = titulo(g(0xF0EE0), tr("Procesador"), AZUL, modelo())
    d_cpu = lab(clase="gris")
    cuantos = max(1, len(ocupacion()) - 1)
    nucleos = Gtk.DrawingArea(hexpand=True)
    nucleos.set_size_request(-1, 26)
    nucleos.v = [0.0] * cuantos
    nucleos.set_tooltip_text(tr("Cada barra es un núcleo"))

    def pintar_nucleos(a, c):
        w, h = a.get_allocated_width(), a.get_allocated_height()
        n, sep = len(a.v), 4 if len(a.v) <= 16 else 2
        an = (w - sep * (n - 1)) / n
        for k, v in enumerate(a.v):
            x = k * (an + sep)
            c.rectangle(x, 0, an, h)
            c.set_source_rgba(1, 1, 1, .07)
            c.fill()
            al = max(1.5, h * v / 100)
            c.rectangle(x, h - al, an, al)
            c.set_source_rgba(*rgb(AZUL if v < 75 else NARANJA if v < 92 else ROJO), .9)
            c.fill()
    nucleos.connect("draw", pintar_nucleos)
    p_cpu = tarjeta(t_cpu, con(grafica(74, [(h_cpu, AZUL)])), nucleos, d_cpu)

    # ---- grafica
    if hay_nvidia:
        t_gpu, c_gpu, n_gpu = titulo(g(0xF08AE), tr("Gráfica"), LIMA, "NVIDIA")
        b_gpu, d_gpu, v_gpu = barrita(), lab(clase="gris"), lab(clase="gris")
        p_gpu = tarjeta(t_gpu, con(grafica(74, [(h_gpu, LIMA)])), columna(fila(lab(tr("Memoria de video"), "gris"), None, v_gpu), b_gpu, sep=5), d_gpu)

    # ---- memoria
    t_ram, c_ram, n_ram = titulo(g(0xF035B), tr("Memoria"), LILA)
    b_ram, d_ram = barrita(), lab(clase="gris")
    d_ram.set_tooltip_text(tr("La memoria de archivos se suelta sola cuando un programa la pide"))
    p_ram = tarjeta(t_ram, con(grafica(74, [(h_ram, LILA)])), b_ram, d_ram)

    # ---- discos
    t_disco, c_disco, _ = titulo(g(0xF02CA), tr("Discos"), ROSA, tr("Lee y escribe"))
    rejilla, f_discos = Gtk.Grid(column_spacing=10, row_spacing=5), []
    for k, (nombre, carpeta, disco) in enumerate(montado):
        n, b, libre, gr = lab(nombre), barrita(), lab(clase="gris", x=1), lab(clase="gris", x=1)
        n.set_tooltip_text(carpeta)
        n.set_ellipsize(Pango.EllipsizeMode.END)
        n.set_width_chars(8)
        n.set_max_width_chars(10)
        for i, x in enumerate((n, b, libre, gr)):
            rejilla.attach(x, i, k, 1, 1)
        s = next((p for d, p in s_discos.items() if disco == d or disco.startswith(d + "n")), None)
        f_discos.append((carpeta, b, libre, gr, s))
    p_disco = tarjeta(t_disco, con(grafica(46 if len(montado) > 2 else 60, [(h_lee, ROSA), (h_pone, AMARILLO)], techo=None)), rejilla)

    atajos = Gtk.Box(spacing=8)
    terminal = next((k for k in ("kitty", "x-terminal-emulator") if shutil.which(k)), None)
    for nombre, orden in (("Monitor", ["gnome-system-monitor"]), ("btop", terminal and [terminal, "-e", "btop"]), ("nvtop", hay_nvidia and terminal and [terminal, "-e", "nvtop"]),
                          ("NVIDIA", hay_nvidia and ["nvidia-settings"])):
        if orden and shutil.which(orden[-1]):
            b = Gtk.Button(label=nombre)
            b.get_style_context().add_class("atajo")
            b.connect("clicked", lambda _b, o: (subprocess.Popen(o, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), Gtk.main_quit()), orden)
            atajos.pack_start(b, True, True, 0)

    # ---- los que mas gastan
    def lista(col):
        r, filas = Gtk.Grid(column_spacing=10, row_spacing=6), []
        for n in range(4):
            a, b = lab("…" if not n else " "), lab(clase="fuerte", x=1)
            a.set_hexpand(True)
            a.set_ellipsize(Pango.EllipsizeMode.END)
            a.set_width_chars(9)
            r.attach(a, 0, n, 1, 1)
            r.attach(b, 1, n, 1, 1)
            filas.append((a, b))

        def poner(datos, como):
            for k, (a, b) in enumerate(filas):
                a.set_text(datos[k][0] if k < len(datos) else " ")
                color(b, col, como(datos[k][1]) if k < len(datos) else " ")
        return r, poner
    l_cpu, pon_cpu = lista(AZUL)
    l_ram, pon_ram = lista(LILA)
    quien = Gtk.Box(spacing=22, homogeneous=True)
    quien.pack_start(columna(lab(tr("Más procesador"), "gris"), l_cpu, sep=8), True, True, 0)
    quien.pack_start(columna(lab(tr("Más memoria"), "gris"), l_ram, sep=8), True, True, 0)

    # ---- lecturas
    antes = {"cpu": ocupacion(), "disco": trafico(fisicos), "t": time.monotonic(), "quien": trabajo(), "tq": time.monotonic(), "vuelta": 0}
    smi = [None]

    def oir_gpu(p):
        """nvidia-smi se queda dando un dato cada segundo: abrirlo cada vez gasta mas."""
        for l in p.stdout:
            GLib.idle_add(poner_gpu, l)
        smi[0] = None

    def poner_gpu(l):
        v = [k.strip() for k in l.split(",")]
        num = lambda t: float(t) if t.replace(".", "", 1).isdigit() else None
        if len(v) != 6:
            return False
        uso, usada, total, temp, watts = (num(k) for k in v[1:])
        n_gpu.set_text(v[0].replace("NVIDIA ", "").replace("GeForce ", ""))
        h_gpu.append(uso or 0)
        color(c_gpu, LIMA, f"{uso or 0:.0f} %")
        if usada is not None and total:
            v_gpu.set_text(tr("{} de {} GB").format(numero(usada / 1024), numero(total / 1024, 0)))
            b_gpu.poner([(usada / total, LIMA, 1)])
        partes = []
        if temp is not None:
            partes.append(f"<span color='{tono(temp)[0]}'>{temp:.0f} °C</span>")
        if watts is not None:
            partes.append(f"{numero(watts)} W")
        d_gpu.set_markup(" · ".join(partes))
        return False

    def poner():
        ya = time.monotonic()
        dt = ya - antes["t"]
        antes["vuelta"] += 1
        t = grados(s_cpu)
        if t is not None:
            h_calor.append(t)
            pico[0] = max(pico[0], t)
            col, palabra = tono(t, limite)
            color(termo, col, g(0xF050F))
            color(calor, col, f"{t:.0f}°")
            estado.set_text(palabra)
            maxima.set_text(tr("Máxima {:.0f}° · límite {:.0f}°").format(pico[0], limite))
        if dt > .2:
            o = ocupacion()
            uso = [100 * (b[0] - a[0]) / max(1, b[1] - a[1]) for a, b in zip(antes["cpu"], o)]
            h_cpu.append(uso[0])
            color(c_cpu, AZUL, f"{uso[0]:.0f} %")
            nucleos.v = uso[1:]
            nucleos.queue_draw()
            tr_ = trafico(fisicos)
            lee, pone = ((b - a) / dt for a, b in zip(antes["disco"], tr_))
            h_lee.append(lee)
            h_pone.append(pone)
            c_disco.set_markup(f"<span size='58%'><span color='{ROSA}'>{g(0xF0045)} {rapidez(lee)}</span>\n<span color='{AMARILLO}'>{g(0xF005D)} {rapidez(pone)}</span></span>")
            antes.update(cpu=o, disco=tr_, t=ya)
        d_cpu.set_text(tr("{} GHz · {} núcleos lógicos").format(numero(velocidad()), cuantos))
        total, usada, archivos, cambio = memoria()
        h_ram.append(100 * usada / total)
        color(c_ram, LILA, f"{100 * usada / total:.0f} %")
        n_ram.set_text(tr("{} de {} GB").format(numero(usada), numero(total, 0)))
        b_ram.poner([(usada / total, LILA, 1), (archivos / total, LILA, .35)])
        d_ram.set_text(tr("{} GB en archivos").format(numero(archivos)) + (tr(" · {} GB de intercambio").format(numero(cambio)) if cambio > .05 else ""))
        if antes["vuelta"] % 5 == 1:
            for carpeta, b, libre, gr, s in f_discos:
                try:
                    e = os.statvfs(carpeta)
                except OSError:
                    continue
                k = 1 - e.f_bavail / max(1, e.f_blocks - e.f_bfree + e.f_bavail)
                b.poner([(k, ROSA if k < .85 else NARANJA if k < .94 else ROJO, 1)])
                libre.set_text(tr("{:.0f} GB libres").format(e.f_bavail * e.f_frsize / 1e9))
                t = s and grados(s)
                if t:
                    gr.set_markup(f"<span color='{tono(t)[0]}'>{t:.0f}°</span>")
        if hay_nvidia and not smi[0]:
            if nvidia_despierta() and shutil.which("nvidia-smi"):
                smi[0] = subprocess.Popen(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                                           "--format=csv,noheader,nounits", "-l", "1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
                threading.Thread(target=oir_gpu, args=(smi[0],), daemon=True).start()
            elif not nvidia_despierta():
                c_gpu.set_markup(f"<span color='{LIMA}' size='70%'>{tr('Dormida')}</span>")
        if ya - antes["tq"] > (2.8 if antes["vuelta"] > 3 else .8):
            q = trabajo()
            mas_cpu, mas_ram = los_que_mas(antes["quien"], q, ya - antes["tq"])
            pon_cpu(mas_cpu, lambda v: f"{numero(v)} %")
            pon_ram(mas_ram, lambda v: f"{numero(v)} GB" if v >= 1 else f"{v * 1024:.0f} MB")
            antes.update(quien=q, tq=ya)
        for a in areas:
            a.queue_draw()
        return True
    atexit.register(lambda: smi[0] and smi[0].terminate())
    poner()

    # ---- todo junto
    cuadros = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
    tarjetas = [p_cpu] + ([p_gpu] if hay_nvidia else []) + [p_ram, p_disco]
    for k, x in enumerate(tarjetas):
        cuadros.attach(x, k % 2, k // 2, 2 if k == len(tarjetas) - 1 and not k % 2 else 1, 1)
    caja = columna(arriba, cuadros, tarjeta(quien), atajos, sep=12)
    caja.get_style_context().add_class("panel")
    return caja, poner


def vestir(v):
    from gi.repository import Gtk
    v.set_app_paintable(True)
    v.set_visual(v.get_screen().get_rgba_visual())
    est = Gtk.CssProvider()
    est.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(v.get_screen(), est, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def panel():
    os.environ["GDK_BACKEND"] = "wayland"
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, GLib, Gtk, GtkLayerShell as LS

    caja, poner = construir()
    GLib.timeout_add(1000, poner)
    v = Gtk.Window()
    vestir(v)
    LS.init_for_window(v)
    LS.set_namespace(v, "equipo")
    LS.set_layer(v, LS.Layer.TOP)
    LS.set_keyboard_mode(v, LS.KeyboardMode.ON_DEMAND)
    v.add(caja)
    mon = Barras.anclar(v, caja, LS, BARRA, ANCHO)      # junto a donde se hizo clic
    try:
        LS.set_monitor(v, Gdk.Display.get_default().get_monitor_at_point(mon["x"] + 5, mon["y"] + 5))
    except KeyError:
        pass
    v.set_size_request(ANCHO, -1)
    # Se cierra con Esc, otro clic en la barra, o al sacar el raton del panel
    reloj = []

    def entrar(*_):
        while reloj:
            GLib.source_remove(reloj.pop())

    def salir(_w, e):
        if e.detail != Gdk.NotifyType.INFERIOR and not reloj:
            reloj.append(GLib.timeout_add(700, Gtk.main_quit))
    v.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
    v.connect("enter-notify-event", entrar)
    v.connect("leave-notify-event", salir)
    v.connect("key-press-event", lambda _v, e: e.keyval == Gdk.KEY_Escape and Gtk.main_quit())
    v.show_all()
    Gtk.main()


if __name__ == "__main__":
    # Uno solo: si ya esta abierto, este clic lo cierra
    cerrojo = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "equipo-panel"), "a+")
    try:
        fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        cerrojo.seek(0)
        pid = cerrojo.read().strip()
        if pid.isdigit():
            os.kill(int(pid), signal.SIGTERM)
        sys.exit()
    cerrojo.truncate(0)
    cerrojo.write(str(os.getpid()))
    cerrojo.flush()
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    panel()
