#!/usr/bin/python3
"""Todas las aplicaciones en una rejilla con paginas, buscador, categorias y los escritorios en miniatura. Otra vez la cierra.

Escribir: buscar   Tab: otra categoria   Flechas: moverse   Rueda o Re Pag / Av Pag: pasar de pagina   Intro o clic: abrir   Esc: volver o cerrar
Las de ajustes y de sistema van en carpetas, al principio. Clic derecho: esconder, desinstalar
o mover a una carpeta. Arrastrar una sobre otra hace una carpeta.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import Aplicaciones
import Fondos                       # deja listo GTK
import cairo
import gi
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell as Layer, Pango, PangoCairo
from PIL import Image, ImageFilter
from Fondos import actuales, hypr, mezcla, paleta, redondo
from Traduccion import IDIOMA, tr

ICONO = 72
ESCONDIDAS = Path.home() / ".config/escritorio/escondidas.json"
# {"propias": [{"id", "nombre", "apps"}], "en": {aplicacion: carpeta fija, o "" si se saco de ella}}
GUARDADAS = Path.home() / ".config/escritorio/carpetas.json"
MAX_COLS, MAX_FILAS = 8, 4
# (nombre, categorias que entran, categorias que no)
CARPETAS = [(tr("Ajustes"), {"Settings", "DesktopSettings", "HardwareSettings", "Screensaver"}, set()),
            (tr("Sistema"), {"System", "Monitor", "PackageManager", "Security"}, {"TerminalEmulator", "FileManager", "Game"})]


def llano(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))


def leer(ruta, nada):
    try:
        r = json.loads(ruta.read_text())
        return r if isinstance(r, type(nada)) else nada
    except (OSError, ValueError):
        return nada


def guardar(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(f".{os.getpid()}")
    tmp.write_text(json.dumps(datos, indent=1, ensure_ascii=False))
    tmp.replace(ruta)


def esconder(ident, si):
    guardar(ESCONDIDAS, [x for x in leer(ESCONDIDAS, []) if x != ident] + ([ident] if si else []))


def guardadas():
    d = leer(GUARDADAS, {})
    propias = [p for p in d.get("propias", []) if isinstance(p, dict) and {"id", "nombre", "apps"} <= p.keys()]
    return {"propias": propias, "en": dict(d.get("en", {}))}


def meter(ident, carpeta):
    """Pasa una aplicacion a una carpeta; con "" queda suelta."""
    d = guardadas()
    for p in d["propias"]:
        p["apps"] = [x for x in p["apps"] if x != ident]
        if p["id"] == carpeta:
            p["apps"].append(ident)
    d["en"][ident] = "" if any(p["id"] == carpeta for p in d["propias"]) else carpeta
    d["propias"] = [p for p in d["propias"] if p["apps"]]
    guardar(GUARDADAS, d)


def nueva(nombre, idents):
    d, ident = guardadas(), f"propia-{time.time_ns()}"
    for p in d["propias"]:
        p["apps"] = [x for x in p["apps"] if x not in idents]
    d["propias"] = [p for p in d["propias"] if p["apps"]] + [{"id": ident, "nombre": nombre, "apps": list(idents)}]
    guardar(GUARDADAS, d)
    return ident


def ejecutable(ruta):
    """El programa que abre un archivo .desktop."""
    try:
        x = Gio.DesktopAppInfo.new_from_filename(ruta).get_executable()
        return os.path.realpath(shutil.which(x) or x)
    except TypeError:
        return None


def origen(app):
    """Como se quita: (sistema, archivo), (snap, nombre), (steam, numero), (web, "") o (suelta, "")."""
    if app.web:
        return "web", ""
    if app.snap:
        return "snap", app.snap
    if app.steam:
        return "steam", app.steam
    if "/flatpak/" in app.ruta:
        return "sistema", app.ruta
    # La de casa puede ser una copia de la del sistema, o una distinta que se llama igual
    f = f"/usr/share/applications/{app.id}"
    if os.path.exists(f) and (app.ruta == f or ejecutable(f) == ejecutable(app.ruta)):
        if subprocess.run(["dpkg", "-S", f], capture_output=True).returncode == 0:
            return "sistema", f
    return "suelta", ""


class App:
    def __init__(self, info):
        self.nombre = info.get_display_name().replace("\n", " ")
        self.icono, self.id, self.ruta = info.get_icon(), info.get_id(), info.get_filename()
        self.tipos = set((info.get_categories() or "").split(";"))
        self.claves = llano(" ".join([info.get_generic_name() or "", *info.get_keywords(), info.get_executable() or ""]))
        self.llano = llano(self.nombre)
        self.clase, self.detalle = (info.get_startup_wm_class() or "").lower(), ""
        orden = info.get_commandline() or ""
        self.web, self.snap = "--app-id=" in orden or "webapp-" in self.id, info.get_string("X-SnapInstanceName") or ""
        juego = re.search(r"steam://rungameid/(\d+)", orden)
        self.steam = juego[1] if juego else ""
        sitio = re.search(r"--app(?:-url)?=https?://([^/\s\"]+)", orden)
        self.programa = sitio[1] if sitio else self.id[:-8].rsplit(".", 1)[-1]


class Carpeta:
    def __init__(self, nombre, apps, ident="", propia=False):
        self.nombre, self.apps, self.id, self.propia = nombre, apps, ident, propia


def aplicaciones():
    """(todas, lo que sale al abrir: las carpetas y luego las sueltas por orden alfabetico, las escondidas)"""
    antes = os.environ.get("LANGUAGE")
    os.environ["LANGUAGE"] = IDIOMA             # los nombres, en el idioma del escritorio y no en el del sistema
    todas, vistas = [], set()
    for a in Gio.AppInfo.get_all():
        if a.should_show() and a.get_filename() and a.get_id() not in Aplicaciones.OCULTAS:
            que = (a.get_display_name(), a.get_commandline())
            if que not in vistas:               # la misma, instalada dos veces
                vistas.add(que)
                todas.append(App(a))
    if antes is None:                           # las que se abran desde aqui siguen en su idioma
        del os.environ["LANGUAGE"]
    else:
        os.environ["LANGUAGE"] = antes
    todas.sort(key=lambda a: a.llano)
    for a, b in zip(todas, todas[1:]):          # con el mismo nombre: debajo, cual es cual
        if a.llano == b.llano:
            a.detalle, b.detalle = a.programa, b.programa
    fuera = set(leer(ESCONDIDAS, []))
    ocultas, todas = [a for a in todas if a.id in fuera], [a for a in todas if a.id not in fuera]
    sueltas, carpetas = list(todas), []
    suyas = guardadas()
    for p in sorted(suyas["propias"], key=lambda p: llano(p["nombre"])):
        dentro = [a for a in sueltas if a.id in p["apps"]]
        if dentro:
            carpetas.append(Carpeta(p["nombre"], dentro, p["id"], True))
            sueltas = [a for a in sueltas if a not in dentro]
    for n, (nombre, si, no) in enumerate(CARPETAS):
        ident = f"fija-{n}"
        dentro = [a for a in sueltas if suyas["en"].get(a.id, ident if a.tipos & si and not a.tipos & no else "") == ident]
        if len(dentro) > 1:
            carpetas.append(Carpeta(nombre, dentro, ident))
            sueltas = [a for a in sueltas if a not in dentro]
    return todas, carpetas + sueltas, ocultas


def categorias(todas):
    """[(icono, nombre, [apps])], las mismas del buscador con categorias."""
    if not (Aplicaciones.CACHE / "modos").exists():
        try:
            Aplicaciones.generar()
        except Exception as e:                  # sin el menu de Cinnamon se queda sin categorias
            print(e, file=sys.stderr)
            return []
    r, por_id = [], {a.id: a for a in todas}
    for i, nombre in enumerate((Aplicaciones.CACHE / "modos").read_text().splitlines()):
        try:
            ids = re.findall(r"\x1finfo\x1f([^\t]+)\t", (Aplicaciones.CACHE / f"{i}.lista").read_text())
        except OSError:
            continue
        dentro = sorted({por_id[x] for x in ids if x in por_id}, key=lambda a: a.llano)
        if dentro:
            glifo, _, nombre = nombre.partition("  ")
            r.append((glifo, nombre, dentro))
    return r


def a_superficie(p):
    return Gdk.cairo_surface_create_from_pixbuf(p, 1, None)


def fondo(ruta):
    """El fondo de pantalla, (borroso, pequeño) o (None, None)."""
    try:
        with Image.open(ruta) as i:
            i.draft("RGB", (640, 360))
            i = i.convert("RGB")
            i.thumbnail((640, 640))
        r = []
        for x in (i.filter(ImageFilter.GaussianBlur(14)), i):
            r.append(a_superficie(GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(x.tobytes()), GdkPixbuf.Colorspace.RGB, False, 8, *x.size, x.width * 3)))
        return r
    except (OSError, ValueError):
        return None, None


def numero(mon):
    n = mon["activeWorkspace"]["name"]
    return int(n) if n.isdigit() else 1


def escritorios(mon):
    """[(numero, [ventanas])] de los que tienen algo en esta pantalla, y el actual."""
    ventanas = [v for v in hypr("clients") if v["mapped"] and v["monitor"] == mon["id"] and v["workspace"]["name"].isdigit()]
    numeros = {int(v["workspace"]["name"]) for v in ventanas} | {numero(mon)}
    return [(n, sorted((v for v in ventanas if int(v["workspace"]["name"]) == n), key=lambda v: (v["floating"], -v["focusHistoryID"])))
            for n in sorted(numeros)]


class Rejilla(Gtk.Application):
    ventana = None

    def do_activate(self):
        if self.ventana:
            return self.quit()
        self.cat, self.menu, self.aviso, self.nombrando = 0, None, None, None
        self.toma, self.lleva, self.raton, self.borde = None, None, (0, 0), 0
        self.im = Gtk.IMContextSimple()                 # para las tildes
        self.im.connect("commit", lambda _i, s: self.escribir(s))
        self.armar()
        subprocess.Popen([sys.executable, Aplicaciones.__file__, "generar"], start_new_session=True,       # al dia para la proxima
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.col = paleta()
        mons = hypr("monitors")
        self.mon = next((m for m in mons if m["focused"]), mons[0])
        self.escritorios = escritorios(self.mon)
        self.borroso, self.papel = fondo(actuales().get(self.mon["name"], ""))
        self.tema = Gtk.IconTheme.get_default()
        self.iconos, self.zonas, self.encima = {}, [], None
        self.lista, self.busca, self.carpeta = self.inicio, "", None
        self.pag, self.pos, self.sel, self.teclado = 0, 0.0, 0, False
        self.abre, self.sale, self.antes, self.animando, self.giro = 0.0, 1.0, None, False, 0
        self.area = a = Gtk.DrawingArea()
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK
                     | Gdk.EventMask.POINTER_MOTION_MASK)
        a.connect("draw", self.dibujar)
        a.connect("button-press-event", self.clic)
        a.connect("button-release-event", self.soltar)
        a.connect("scroll-event", self.rueda)
        a.connect("motion-notify-event", self.mover)
        self.abrir_ventana()
        self.animar()
        self.raya = True                                # el cursor del buscador
        GLib.timeout_add(550, self.parpadear)

    def parpadear(self):
        self.raya = not self.raya
        if not self.nombrando and not self.lleva:
            self.area.queue_draw_area(0, 0, self.area.get_allocated_width(), 90)
        return True

    def armar(self):
        self.todas, self.inicio, self.ocultas = aplicaciones()
        self.categorias = [("󰕰", tr("Todas"), self.inicio), *categorias(self.todas)]
        por_id = {a.id: a for a in self.todas}
        abiertas = {a.id for a in map(self.duena, {v["class"] for v in hypr("clients") if v["class"]}) if a}
        mas = [por_id[i] for i in Aplicaciones.frecuentes(abiertas) if i in por_id][:24]
        if mas:
            self.categorias.insert(1, ("󰓎", tr("Más usadas"), mas))
        if self.ocultas:
            self.categorias.append(("\U000f0209", tr("Escondidas"), self.ocultas))

    def rearmar(self):
        """Tras esconder o mostrar: las listas cambian, pero sigue donde estaba."""
        cat, carpeta, pag = self.categorias[self.cat][1], self.carpeta and self.carpeta.id, self.pag
        self.armar()
        self.cat = next((i for i, c in enumerate(self.categorias) if c[1] == cat), 0)
        self.carpeta = next((c for c in self.inicio if isinstance(c, Carpeta) and c.id == carpeta), None)
        self.filtrar(self.busca)
        self.medir()
        self.pag = min(pag, self.paginas - 1)
        self.pos = self.pag

    # ---------- clic derecho ----------
    def abrir_menu(self, i, x, y):
        a = self.lista[i]
        if isinstance(a, Carpeta):
            propias = [("󰏫", tr("Cambiar nombre"), lambda: (self.abrir(i), self.nombrar()), False),
                       ("󰉗", tr("Deshacer la carpeta"), lambda: self.disolver(a), False)] if a.propia else []
            return self.poner_menu(x, y, a.nombre, "", [("󰏌", tr("Abrir"), lambda: self.abrir(i), False), *propias])
        oculta = a in self.ocultas
        self.poner_menu(x, y, a.nombre, "", [
            ("󰏌", tr("Abrir"), lambda: (self.lanzar(a), self.quit()), False),
            *([] if oculta else [("󰉋", tr("Mover a una carpeta…"), lambda: self.menu_carpetas(a, x, y), False)]),
            ("󰈈", tr("Volver a mostrar"), lambda: self.ocultar(a, False), False) if oculta else
            ("󰈉", tr("Esconder"), lambda: self.ocultar(a, True), False),
            ("󰩺", tr("Desinstalar…"), lambda: self.desinstalar(a, x, y), True)])

    def menu_carpetas(self, a, x, y):
        carpetas = [f for f in self.inicio if isinstance(f, Carpeta)]
        en = next((f for f in carpetas if a in f.apps), None)
        self.poner_menu(x, y, a.nombre, "", [
            *([("󰉗", tr("Sacar de la carpeta"), lambda: self.mudar(a, ""), False)] if en else []),
            *[("󰉋", f.nombre, lambda f=f: self.mudar(a, f.id, f.nombre), False) for f in carpetas if f is not en][:12],
            ("󰉗", tr("Carpeta nueva"), lambda: self.crear([a]), False)])

    # ---------- carpetas ----------
    def con_aviso(self, texto, deshacer):
        self.rearmar()
        self.aviso = (texto, deshacer)
        GLib.timeout_add(6000, self.quitar_aviso, self.aviso)
        self.area.queue_draw()

    def mudar(self, a, ident, nombre=""):
        antes = guardadas()
        meter(a.id, ident)
        self.con_aviso(tr("{} pasó a {}").format(a.nombre, nombre) if ident else tr("{} salió de la carpeta").format(a.nombre),
                       lambda: guardar(GUARDADAS, antes))
        if self.carpeta and not self.lista:
            self.volver()

    def disolver(self, f):
        antes = guardadas()
        guardar(GUARDADAS, {**antes, "propias": [p for p in antes["propias"] if p["id"] != f.id]})
        self.con_aviso(tr("{}: sus aplicaciones quedaron sueltas").format(f.nombre), lambda: guardar(GUARDADAS, antes))

    def crear(self, apps):
        """Carpeta nueva con el nombre de la categoria que compartan; queda abierta para cambiarselo."""
        comunes = [(len(l), n) for g, n, l in self.categorias[1:] if n != tr("Más usadas") and all(a in l for a in apps)]
        nombre = min(comunes)[1] if comunes and len(apps) > 1 else tr("Carpeta nueva")
        ident = nueva(nombre, [a.id for a in apps])
        self.cat, self.carpeta, self.busca = 0, None, ""
        self.rearmar()
        self.abrir(next(i for i, f in enumerate(self.inicio) if isinstance(f, Carpeta) and f.id == ident))
        self.nombrar()

    def nombrar(self):
        self.nombrando = [self.carpeta.nombre, True]    # texto, si esta todo seleccionado
        self.area.queue_draw()

    def dejar_nombre(self, si=True):
        (texto, _), self.nombrando = self.nombrando, None
        texto = " ".join(texto.split())[:40]
        if si and texto and texto != self.carpeta.nombre:
            d = guardadas()
            for p in d["propias"]:
                if p["id"] == self.carpeta.id:
                    p["nombre"] = texto
            guardar(GUARDADAS, d)
            self.rearmar()
        self.area.queue_draw()

    def poner_menu(self, x, y, titulo, texto, opciones):
        self.menu = {"x": x, "y": y, "titulo": titulo, "texto": texto, "op": opciones, "sel": -1}
        self.encima = None
        self.area.queue_draw()

    def cerrar_menu(self):
        self.menu = None
        self.area.queue_draw()

    def elegir(self, i):
        accion = self.menu["op"][i][2]
        self.cerrar_menu()
        accion()

    def ocultar(self, a, si):
        esconder(a.id, si)
        self.con_aviso((tr("{} ya no sale aquí") if si else tr("{} vuelve a salir")).format(a.nombre), lambda: esconder(a.id, not si))
        if self.carpeta and not self.lista:
            self.volver()

    def quitar_aviso(self, cual):
        if self.aviso is cual:
            self.aviso = None
            self.area.queue_draw()
        return False

    def desinstalar(self, a, x, y):
        como, que = origen(a)
        nada = ("󰅖", tr("Cancelar"), lambda: None, False)
        guardar = [] if a in self.ocultas else [("󰈉", tr("Esconder"), lambda: self.ocultar(a, True), False)]
        if como == "sistema" and "/flatpak/" not in que:        # la herramienta de Mint dice que se quita y pide confirmacion
            self.correr(["mint-remove-application", que])
        elif como in ("sistema", "snap"):       # estas las quita sin preguntar
            orden = ["pkexec", "snap", "remove", que] if como == "snap" else ["mint-remove-application", que]
            self.poner_menu(x, y, tr("¿Desinstalar {}?").format(a.nombre), tr("Puede pedirte la contraseña."), [
                ("󰩺", tr("Sí, desinstalar"), lambda: self.correr(orden), True), nada])
        elif como == "steam":                   # Steam pregunta antes de quitarlo
            self.correr(["steam", f"steam://uninstall/{que}"])
        elif como == "web":
            self.poner_menu(x, y, a.nombre, tr("Es una página de tu navegador. Ábrela, entra a su menú ⋯ y elige Desinstalar."), [
                ("󰏌", tr("Abrir"), lambda: (self.lanzar(a), self.quit()), False), *guardar, nada])
        else:
            self.poner_menu(x, y, a.nombre, tr("Esta no la instaló el sistema, así que desde aquí solo puedes esconderla."), [*guardar, nada])

    def correr(self, orden):
        subprocess.Popen(orden, start_new_session=True, env={**os.environ, "LANGUAGE": IDIOMA}, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.quit()

    def abrir_ventana(self):
        v = self.ventana = Gtk.ApplicationWindow(application=self, title=tr("Aplicaciones"))
        v.set_app_paintable(True)
        v.set_visual(v.get_screen().get_rgba_visual() or v.get_visual())
        Layer.init_for_window(v)
        Layer.set_namespace(v, "rejilla")
        Layer.set_layer(v, Layer.Layer.OVERLAY)
        Layer.set_exclusive_zone(v, 0)                  # deja ver las barras
        Layer.set_monitor(v, Gdk.Display.get_default().get_monitor_at_point(self.mon["x"] + 5, self.mon["y"] + 5))
        for lado in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(v, lado, True)
        Layer.set_keyboard_mode(v, Layer.KeyboardMode.EXCLUSIVE)
        v.connect("key-press-event", self.tecla)
        v.add(self.area)
        v.show_all()

    # ---------- medidas ----------
    def medir(self):
        W, H = self.area.get_allocated_width(), self.area.get_allocated_height()
        self.arriba = 100 + (56 if len(self.categorias) > 1 else 0) + (0 if self.busca or self.carpeta else 152)
        self.cols = max(3, min(MAX_COLS, (W - 260) // 168))
        self.filas = max(2, min(MAX_FILAS, int((H - self.arriba - 62) // 160)))
        self.cw = min(200, (W - 200) / self.cols)
        self.ch = min(178, (H - self.arriba - 62) / self.filas)
        self.por_pag = self.cols * self.filas
        self.paginas = max(1, math.ceil(len(self.lista) / self.por_pag))
        self.pag = min(self.pag, self.paginas - 1)
        return W, H

    def icono(self, gicon, tam=ICONO):
        clave = (gicon.to_string() if gicon else "", tam)
        if clave not in self.iconos:
            p = None
            for g in (gicon, Gio.ThemedIcon.new("application-x-executable")):
                try:
                    i = g and self.tema.lookup_by_gicon(g, tam, Gtk.IconLookupFlags.FORCE_SIZE)
                    p = i and i.load_icon()
                except GLib.Error:
                    p = None
                if p:
                    break
            self.iconos[clave] = p and a_superficie(p)
        return self.iconos[clave]

    # ---------- movimiento ----------
    def animar(self):
        if not self.animando:
            self.animando, self.antes = True, None
            self.area.add_tick_callback(self.paso)

    def paso(self, _a, reloj):
        t = reloj.get_frame_time() / 1e6
        dt, self.antes = min(.05, t - (self.antes or t - .016)), t
        self.pos += (self.pag - self.pos) * (1 - math.exp(-dt * 12))
        self.abre = min(1, self.abre + dt * 6)
        self.area.queue_draw()
        if abs(self.pag - self.pos) < .002 and self.abre >= 1:
            self.pos, self.animando = self.pag, False
            return False
        return True

    def ir_pagina(self, p, elegir=True):
        self.medir()
        p = max(0, min(self.paginas - 1, p))
        if p != self.pag:
            self.pag = p
            if elegir:
                self.sel = p * self.por_pag
            self.animar()

    def ir(self, i):
        if self.lista:
            self.medir()
            self.sel, self.teclado = max(0, min(len(self.lista) - 1, i)), True
            self.ir_pagina(self.sel // self.por_pag, False)
            self.area.queue_draw()

    def cambiar(self, lista):
        self.lista, self.pag, self.pos, self.sel, self.teclado = lista, 0, 0.0, 0, bool(self.busca)
        self.encima = None
        self.area.queue_draw()

    def filtrar(self, texto):
        self.busca, self.raya = texto, True
        partes = llano(texto).split()
        if not partes:
            return self.cambiar(self.carpeta.apps if self.carpeta else self.categorias[self.cat][2])
        usos, r = Aplicaciones.usos(), []
        hay = lambda a: all(p in a.llano or p in a.claves for p in partes)
        if self.cat and self.categorias[self.cat][2] is not self.ocultas and not any(hay(a) for a in self.categorias[self.cat][2]):
            self.cat = 0                        # en esta categoria no esta: se busca en todas
        for a in self.categorias[self.cat][2] if self.cat else self.todas:
            if hay(a):
                p = partes[0]
                nota = 0 if a.llano.startswith(p) else 1 if re.search(r"\b" + re.escape(p), a.llano) else 2 if p in a.llano else 3
                r.append((nota, -usos.get(a.id, 0), a.llano, a))
        self.cambiar([x[-1] for x in sorted(r, key=lambda x: x[:3])])

    def volver(self):
        self.busca, self.carpeta = "", None
        self.cambiar(self.categorias[self.cat][2])

    def categoria(self, i):
        self.cat, self.carpeta = i % len(self.categorias), None
        self.filtrar(self.busca)

    def abrir(self, i):
        if not 0 <= i < len(self.lista):
            return
        x = self.lista[i]
        if isinstance(x, Carpeta):
            self.carpeta = x
            return self.cambiar(x.apps)
        self.lanzar(x)
        self.quit()

    def lanzar(self, app):
        Aplicaciones.abrir(app.id, app.ruta)

    def ir_escritorio(self, n):
        subprocess.Popen(["hyprctl", "dispatch", f"hl.dsp.focus({{ workspace = {n} }})"], stdout=subprocess.DEVNULL)
        self.quit()

    # ---------- entradas ----------
    def escribir(self, s):
        if self.nombrando:
            self.nombrando = [("" if self.nombrando[1] else self.nombrando[0]) + s, False]
            self.area.queue_draw()
        else:
            self.filtrar(self.busca + s)

    def tecla(self, _v, e):
        if self.lleva:
            if e.keyval == Gdk.KEY_Escape:
                self.toma = self.lleva = None
                self.area.queue_draw()
            return True
        if not self.menu and self.im.filter_keypress(e):
            return True
        if self.nombrando:
            if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Escape):
                self.dejar_nombre(e.keyval != Gdk.KEY_Escape)
            elif e.keyval == Gdk.KEY_BackSpace:
                self.nombrando = ["" if self.nombrando[1] else self.nombrando[0][:-1], False]
                self.area.queue_draw()
            return True
        k, ctrl = e.keyval, e.state & Gdk.ModifierType.CONTROL_MASK
        letra = chr(Gdk.keyval_to_unicode(k)) if Gdk.keyval_to_unicode(k) else ""
        pasos = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -self.cols, Gdk.KEY_Down: self.cols}
        if self.menu:
            n = len(self.menu["op"])
            if k == Gdk.KEY_Escape:
                self.cerrar_menu()
            elif k in (Gdk.KEY_Up, Gdk.KEY_Down):
                s = self.menu["sel"]
                self.menu["sel"] = (max(s, 0) + (1 if k == Gdk.KEY_Down else -1)) % n if s >= 0 else 0 if k == Gdk.KEY_Down else n - 1
                self.area.queue_draw()
            elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.menu["sel"] >= 0:
                self.elegir(self.menu["sel"])
        elif k == Gdk.KEY_Menu and self.teclado and self.lista:
            z = next((z for z in self.zonas if z[4] == f"a{self.sel}"), None)
            z and self.abrir_menu(self.sel, z[0] + z[2] / 2, z[1] + z[3] / 2)
        elif k == Gdk.KEY_Escape:
            self.filtrar("") if self.busca else self.volver() if self.carpeta else self.categoria(0) if self.cat else self.quit()
        elif k in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            self.categoria(self.cat + (1 if k == Gdk.KEY_Tab else -1))
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.abrir(self.sel)
        elif k in pasos:
            self.ir(self.sel + pasos[k] if self.teclado else self.pag * self.por_pag)
        elif k in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            self.ir_pagina(self.pag + (1 if k == Gdk.KEY_Page_Down else -1))
        elif k in (Gdk.KEY_Home, Gdk.KEY_End):
            self.ir(0 if k == Gdk.KEY_Home else len(self.lista) - 1)
        elif k == Gdk.KEY_BackSpace:
            self.volver() if self.carpeta and not self.busca else self.filtrar("" if ctrl else self.busca[:-1])
        elif letra.isprintable() and letra and not ctrl:
            self.escribir(letra)
        return True

    def rueda(self, _a, e):
        hay, dx, dy = e.get_scroll_deltas()
        if not hay:
            D = Gdk.ScrollDirection
            dx, dy = 0, {D.UP: -1, D.LEFT: -1, D.DOWN: 1, D.RIGHT: 1}.get(e.direction, 0)
        if self.menu:
            return
        self.giro += dy + dx
        if abs(self.giro) >= .9 and abs(self.pag - self.pos) < .35:
            self.ir_pagina(self.pag + int(math.copysign(1, self.giro)))
            self.giro = 0
        self.giro = max(-1, min(1, self.giro))

    def zona(self, x, y):
        return next((z for z in reversed(self.zonas) if z[0] <= x <= z[0] + z[2] and z[1] <= y <= z[1] + z[3]), None)

    # ---------- arrastrar ----------
    def destino(self):
        """Lo que hay debajo de la que se lleva: una casilla, "sacar" o None."""
        z = self.zona(*self.raton)
        if z and z[4] == "sacar":
            return "sacar"
        if z and not self.carpeta and z[4][0] == "a" and z[4][1:].isdigit():
            x = self.lista[int(z[4][1:])]
            return x if x is not self.lleva else None
        return None

    def en_borde(self):
        """Con una en la mano, quedarse en la orilla pasa de pagina."""
        x, W = self.raton[0], self.area.get_allocated_width()
        lado = -1 if x < 70 else 1 if x > W - 70 else 0
        if not self.lleva:
            return False
        if lado and lado == self.borde:
            self.ir_pagina(self.pag + lado, False)
            lado = 0                            # espera otra vuelta antes de la siguiente
        self.borde = lado
        return True

    def soltar(self, _a, e):
        if e.button != 1 or not self.toma:
            return
        i, lleva, self.raton = self.toma[0], self.lleva, (e.x, e.y)
        a = self.destino() if lleva else None
        self.toma = self.lleva = None
        if not lleva:
            z = self.zona(e.x, e.y)
            if z and z[4] == f"a{i}":
                self.abrir(i)
        elif a == "sacar":
            self.mudar(lleva, "")
        elif isinstance(a, Carpeta):
            self.mudar(lleva, a.id, a.nombre)
        elif a:
            self.crear([a, lleva])
        self.area.queue_draw()

    def mover(self, _a, e):
        self.raton = (e.x, e.y)
        if self.toma and not self.lleva:
            i, x, y = self.toma
            a = self.lista[i]
            if math.hypot(e.x - x, e.y - y) > 12 and not isinstance(a, Carpeta) and not self.busca and not self.cat:
                self.lleva, self.borde = a, 0
                GLib.timeout_add(450, self.en_borde)
        if self.lleva:
            return self.area.queue_draw()
        z = self.zona(e.x, e.y)
        nombre = z[4] if z else None
        if nombre != self.encima:
            self.encima = nombre
            if z and nombre[0] == "a" and nombre[1:].isdigit():
                self.sel, self.teclado = int(nombre[1:]), False
            elif z and self.menu and nombre[0] == "m" and nombre[1:].isdigit():
                self.menu["sel"] = int(nombre[1:])
            v = self.area.get_window()
            v and v.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), "text" if nombre == "buscar" else "pointer" if z and z[5] else "default"))
            self.area.queue_draw()

    def clic(self, _a, e):
        if e.type != Gdk.EventType.BUTTON_PRESS:
            return
        z = self.zona(e.x, e.y)
        if self.nombrando:
            return self.dejar_nombre()
        if e.button == 1 and z and z[4][0] == "a" and z[4][1:].isdigit():
            self.toma = (int(z[4][1:]), e.x, e.y)       # se abre al soltar, por si la va a arrastrar
        elif e.button == 3 and z and z[4][0] == "a" and z[4][1:].isdigit():
            self.abrir_menu(int(z[4][1:]), e.x, e.y)
        elif e.button != 1:
            self.menu and self.cerrar_menu()
        elif z:
            z[5] and z[5]()
        elif self.carpeta or self.busca:
            self.volver()
        else:
            self.quit()

    # ---------- dibujo ----------
    def letra(self, c, t, x, y, tam=11, peso=500, a=1.0, ancho=None, centro=False, sombra=False):
        l = PangoCairo.create_layout(c)
        f = Pango.FontDescription("Noto Sans, JetBrainsMono Nerd Font")
        f.set_size(int(tam * Pango.SCALE))
        f.set_weight(peso)
        l.set_font_description(f)
        l.set_text(t, -1)
        if l.get_pixel_size()[0] > (ancho or 1e9):
            l.set_width(int(ancho * Pango.SCALE))
            l.set_ellipsize(Pango.EllipsizeMode.END)
        w, h = l.get_pixel_size()
        x = x - w / 2 if centro else x
        if sombra:
            c.set_source_rgba(0, 0, 0, .55 * a)
            c.move_to(x, y - h / 2 + 1)
            PangoCairo.show_layout(c, l)
        c.set_source_rgba(*self.col["texto"], a)
        c.move_to(x, y - h / 2)
        PangoCairo.show_layout(c, l)
        return w

    def imagen(self, c, s, x, y, w, h, a=1.0):
        """Llena el hueco sin deformarla."""
        k = max(w / s.get_width(), h / s.get_height())
        c.save()
        c.translate(x + (w - s.get_width() * k) / 2, y + (h - s.get_height() * k) / 2)
        c.scale(k, k)
        c.set_source_surface(s, 0, 0)
        c.get_source().set_filter(cairo.FILTER_BILINEAR)
        c.paint_with_alpha(a)
        c.restore()

    def buscador(self, c, W):
        w, h = min(460, W - 80), 46
        x, y = (W - w) / 2, 30
        redondo(c, x, y, w, h, h / 2)
        c.set_source_rgba(1, 1, 1, .13)
        c.fill_preserve()
        activo = not self.nombrando and not self.menu   # lo que se escriba cae aqui
        c.set_source_rgba(*(self.col["vivo"] if activo else (1, 1, 1)), .8 if activo else .12)
        c.set_line_width(1.4)
        c.stroke()
        self.letra(c, "󰍉", x + 18, y + h / 2, 13, a=.8)
        ancho = self.letra(c, self.busca, x + 46, y + h / 2, 11.5, ancho=w - 80) if self.busca else 0
        if not self.busca:
            self.letra(c, tr("Escribe para buscar"), x + 51, y + h / 2, 11.5, a=.6, ancho=w - 80)
        if activo and self.raya:
            redondo(c, x + 46 + min(ancho, w - 80) + (1 if ancho else 0), y + 12, 2, h - 24, 1)
            c.set_source_rgba(*self.col["texto"], 1)
            c.fill()
        self.zonas.append((x, y, w, h, "buscar", None))

    def miniaturas(self, c, W):
        mw = self.mon["width"] / self.mon["scale"]
        mh = self.mon["height"] / self.mon["scale"]
        if self.mon["transform"] % 2:
            mw, mh = mh, mw
        h = 118
        w = min(h * mw / mh, (W - 160) / len(self.escritorios) - 22)
        h = w * mh / mw
        x, y = (W - (w + 22) * len(self.escritorios) + 22) / 2, 102
        for n, ventanas in self.escritorios:
            nombre, actual = f"e{n}", n == numero(self.mon)
            c.save()
            redondo(c, x, y, w, h, 10)
            c.clip()
            c.set_source_rgba(*self.col["base"], 1)
            c.paint()
            self.papel and self.imagen(c, self.papel, x, y, w, h)
            k = w / mw
            for v in ventanas:
                vx, vy = x + (v["at"][0] - self.mon["x"]) * k, y + (v["at"][1] - self.mon["y"]) * k
                vw, vh = v["size"][0] * k, v["size"][1] * k
                redondo(c, vx, vy, vw, vh, 5)
                c.set_source_rgba(*self.col["base"], .86)
                c.fill_preserve()
                c.set_source_rgba(1, 1, 1, .22)
                c.set_line_width(1)
                c.stroke()
                s = self.icono(self.de_ventana(v["class"]), 32)
                if s and min(vw, vh) > 20:
                    q = min(1, min(vw, vh) * .7 / 32)
                    c.save()
                    c.translate(vx + vw / 2 - 16 * q, vy + vh / 2 - 16 * q)
                    c.scale(q, q)
                    c.set_source_surface(s, 0, 0)
                    c.paint()
                    c.restore()
            c.restore()
            redondo(c, x, y, w, h, 10)
            c.set_source_rgba(*(self.col["vivo"] if actual else (1, 1, 1)), 1 if actual else .5 if self.encima == nombre else .18)
            c.set_line_width(2.4 if actual else 1.4)
            c.stroke()
            self.letra(c, str(n), x + w / 2, y + h + 13, 9.5, 600, 1 if actual else .7, centro=True, sombra=True)
            self.zonas.append((x, y, w, h, nombre, lambda n=n: self.ir_escritorio(n)))
            x += w + 22

    def pastillas(self, c, W, y):
        """Las categorias. Si no caben, solo la puesta lleva nombre."""
        textos = [f"{g}  {n}" for g, n, _ in self.categorias]
        l = PangoCairo.create_layout(c)
        l.set_font_description(Pango.FontDescription("Noto Sans, JetBrainsMono Nerd Font Medium 10.5"))

        def anchos():
            r = []
            for t in textos:
                l.set_text(t, -1)
                r.append(l.get_pixel_size()[0] + 26)
            return r
        w = anchos()
        if sum(w) + 8 * len(w) > W - 60:
            textos = [t if i == self.cat else self.categorias[i][0] for i, t in enumerate(textos)]
            w = anchos()
        x = (W - sum(w) - 8 * (len(w) - 1)) / 2
        for i, t in enumerate(textos):
            nombre = f"c{i}"
            redondo(c, x, y, w[i], 34, 17)
            if i == self.cat:
                c.set_source_rgba(*self.col["vivo"], .85)
            else:
                c.set_source_rgba(1, 1, 1, .22 if self.encima == nombre else .09)
            c.fill()
            l.set_text(t, -1)
            c.set_source_rgba(*((1, 1, 1) if i == self.cat else self.col["texto"]), 1)
            c.move_to(x + 13, y + 17 - l.get_pixel_size()[1] / 2)
            PangoCairo.show_layout(c, l)
            self.zonas.append((x, y, w[i], 34, nombre, lambda i=i: self.categoria(i)))
            x += w[i] + 8

    def de_ventana(self, clase):
        """El icono de la aplicacion dueña de una ventana."""
        a = self.duena(clase)
        b = clase.lower()
        return a.icono if a else Gio.ThemedIcon.new(b) if self.tema.has_icon(b) else None

    def duena(self, clase):
        b = clase.lower()
        for a in self.todas:
            i = a.id[:-8].lower()
            if b in (a.clase, i, i.rsplit(".", 1)[-1]) or b.startswith("msedge-_") and b[8:40] in i:
                return a
        return None

    def casilla(self, c, i, x, y):
        x0, y0, w, h = x + 8, y + 4, self.cw - 16, self.ch - 10
        app, nombre = self.lista[i], f"a{i}"
        elegida = not self.lleva and (self.encima == nombre or (self.teclado and self.sel == i))
        es_carpeta = isinstance(app, Carpeta)
        cx, iy = x + self.cw / 2, y0 + (h - ICONO - 34) / 2
        if elegida:
            redondo(c, x0, y0, w, h, 20)
            c.set_source_rgba(1, 1, 1, .13)
            c.fill()
        if app is self.lleva:                   # va en la mano; aqui queda el hueco
            self.zonas.append((x0, y0, w, h, nombre, None))
            return
        if self.lleva and not self.carpeta and x0 <= self.raton[0] <= x0 + w and y0 <= self.raton[1] <= y0 + h:
            redondo(c, cx - ICONO / 2 - 12, iy - 12, ICONO + 24, ICONO + 24, 22)
            c.set_source_rgba(*self.col["vivo"], .45)
            c.fill_preserve()
            c.set_source_rgba(*self.col["vivo"], 1)
            c.set_line_width(2)
            c.stroke()
        if es_carpeta:
            redondo(c, cx - ICONO / 2 - 6, iy - 6, ICONO + 12, ICONO + 12, 18)
            c.set_source_rgba(1, 1, 1, .15)
            c.fill()
            for n, a in enumerate(app.apps[:4]):
                s = self.icono(a.icono, 32)
                if s:
                    c.set_source_surface(s, cx - 35 + 38 * (n % 2), iy + 1 + 38 * (n // 2))
                    c.paint()
        else:
            s = self.icono(app.icono)
            if s:
                q = 1.06 if elegida else 1
                c.save()
                c.translate(cx, iy + ICONO / 2)
                c.scale(q * ICONO / s.get_width(), q * ICONO / s.get_height())
                c.set_source_surface(s, -s.get_width() / 2, -s.get_height() / 2)
                c.paint()
                c.restore()
        self.letra(c, app.nombre, cx, iy + ICONO + 22, 10.5, 500, ancho=w - 14, centro=True, sombra=True)
        if not es_carpeta and app.detalle:
            self.letra(c, app.detalle, cx, iy + ICONO + 39, 8.5, 500, .6, ancho=w - 14, centro=True, sombra=True)
        self.zonas.append((x0, y0, w, h, nombre, lambda: self.abrir(i)))

    def dibujar_menu(self, c, W, H):
        m, an = self.menu, 250
        if m["texto"]:
            an = 330
        l = PangoCairo.create_layout(c)
        l.set_font_description(Pango.FontDescription("Noto Sans 10"))
        l.set_width((an - 36) * Pango.SCALE)
        l.set_wrap(Pango.WrapMode.WORD_CHAR)
        l.set_text(m["texto"], -1)
        th = l.get_pixel_size()[1] + 10 if m["texto"] else 0
        al = 46 + th + 40 * len(m["op"]) + 8
        x, y = max(12, min(W - an - 12, m["x"])), max(12, min(H - al - 12, m["y"]))
        self.zonas.append((0, 0, W, H, "menu-fondo", self.cerrar_menu))
        self.zonas.append((x, y, an, al, "menu", None))
        for k in (9, 6, 3):
            redondo(c, x, y + 4, an, al, 16)
            c.set_source_rgba(0, 0, 0, .10)
            c.set_line_width(k * 2)
            c.stroke()
        redondo(c, x, y, an, al, 16)
        c.set_source_rgba(*mezcla(self.col["base"], (1, 1, 1), .07), .98)
        c.fill_preserve()
        c.set_source_rgba(*self.col["vivo"], .5)
        c.set_line_width(1)
        c.stroke()
        self.letra(c, m["titulo"], x + 18, y + 25, 11, 700, ancho=an - 36)
        if m["texto"]:
            c.set_source_rgba(*self.col["texto"], .8)
            c.move_to(x + 18, y + 44)
            PangoCairo.show_layout(c, l)
        for i, (glifo, t, _, rojo) in enumerate(m["op"]):
            oy = y + 46 + th + 40 * i
            if m["sel"] == i:
                redondo(c, x + 8, oy, an - 16, 36, 10)
                c.set_source_rgba(*((.9, .25, .3) if rojo else (1, 1, 1)), .75 if rojo else .14)
                c.fill()
            self.letra(c, glifo, x + 20, oy + 18, 12.5, a=.9)
            self.letra(c, t, x + 48, oy + 18, 10.5, ancho=an - 66)
            self.zonas.append((x + 8, oy, an - 16, 38, f"m{i}", lambda i=i: self.elegir(i)))

    def titulo(self, c, W):
        """El nombre de la carpeta abierta. Las propias se renombran con un clic."""
        f, editando = self.carpeta, self.nombrando
        texto = editando[0] if editando else f.nombre
        ancho = self.letra(c, texto or " ", W / 2, 108, 15, 700, a=0, centro=True)
        if editando:
            w = max(260, ancho + 60)
            redondo(c, W / 2 - w / 2, 89, w, 38, 19)
            c.set_source_rgba(1, 1, 1, .13)
            c.fill_preserve()
            c.set_source_rgba(*self.col["vivo"], .9)
            c.set_line_width(1.4)
            c.stroke()
            if editando[1]:
                redondo(c, W / 2 - ancho / 2 - 4, 94, ancho + 8, 28, 5)
                c.set_source_rgba(*self.col["vivo"], .55)
                c.fill()
            ancho = w
        self.letra(c, texto + ("" if not editando or editando[1] else "▏"), W / 2, 108, 15, 700, centro=True, sombra=True)
        if f.propia and not editando:
            self.letra(c, "󰏫", W / 2 + ancho / 2 + 12, 108, 11, a=1 if self.encima == "titulo" else .5)
            self.zonas.append((W / 2 - ancho / 2 - 6, 90, ancho + 44, 36, "titulo", self.nombrar))
        x = W / 2 - ancho / 2 - 46
        redondo(c, x, 92, 32, 32, 16)
        c.set_source_rgba(1, 1, 1, .25 if self.encima == "volver" else .12)
        c.fill()
        self.letra(c, "󰁍", x + 16, 108, 12, centro=True)
        self.zonas.append((x, 92, 32, 32, "volver", self.volver))

    def dibujar_lleva(self, c, W, H):
        x, y = self.raton
        if self.carpeta:
            w, oy = 420, H - 112
            encima = self.destino() == "sacar"
            redondo(c, (W - w) / 2, oy, w, 56, 28)
            c.set_source_rgba(*(self.col["vivo"] if encima else mezcla(self.col["base"], (1, 1, 1), .12)), .95)
            c.fill()
            self.letra(c, "󰉗  " + tr("Suéltala aquí para sacarla"), W / 2, oy + 28, 11, 600, centro=True)
        s = self.icono(self.lleva.icono)
        if s:
            c.save()
            c.translate(x, y)
            c.scale(.9 * ICONO / s.get_width(), .9 * ICONO / s.get_height())
            c.set_source_surface(s, -s.get_width() / 2, -s.get_height() / 2)
            c.paint_with_alpha(.92)
            c.restore()

    def dibujar_aviso(self, c, W, H):
        texto, deshacer = self.aviso
        an = 540
        x, y = (W - an) / 2, H - 104
        redondo(c, x, y, an, 44, 22)
        c.set_source_rgba(*mezcla(self.col["base"], (1, 1, 1), .10), .97)
        c.fill()
        self.letra(c, texto, x + 22, y + 22, 10.5, ancho=an - 150)
        self.letra(c, tr("Deshacer"), x + an - 62, y + 22, 10.5, 700, 1 if self.encima == "deshacer" else .8, centro=True)
        self.zonas.append((x, y, an, 44, "aviso", None))
        self.zonas.append((x + an - 112, y, 112, 44, "deshacer", lambda: (deshacer(), self.rearmar(), self.quitar_aviso(self.aviso))))

    def dibujar(self, _a, c):
        W, H = self.medir()
        sube = 1 - (1 - self.abre) ** 3
        self.zonas = []
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        c.push_group()
        c.set_source_rgb(*self.col["base"])
        c.paint()
        self.borroso and self.imagen(c, self.borroso, 0, 0, W, H)
        c.set_source_rgba(*mezcla(self.col["base"], (0, 0, 0), .35), .70)
        c.paint()
        self.buscador(c, W)
        if self.carpeta and not self.busca:
            self.titulo(c, W)
        elif len(self.categorias) > 1:
            self.pastillas(c, W, self.arriba - 50)
        if not self.busca and not self.carpeta:
            self.miniaturas(c, W)
        x0, y0 = (W - self.cw * self.cols) / 2, self.arriba + 18 * (1 - sube)
        for p in range(max(0, math.floor(self.pos)), min(self.paginas, math.ceil(self.pos) + 1)):
            velo = 1 - min(1, abs(p - self.pos))
            c.push_group()
            for n, i in enumerate(range(p * self.por_pag, min(len(self.lista), (p + 1) * self.por_pag))):
                self.casilla(c, i, x0 + (p - self.pos) * W * .55 + n % self.cols * self.cw, y0 + n // self.cols * self.ch)
            c.pop_group_to_source()
            c.paint_with_alpha(velo)
        if not self.lista:
            self.letra(c, tr("Ninguna aplicación se llama así"), W / 2, H / 2, 14, a=.8, centro=True)
        if self.paginas > 1:
            x = W / 2 - (self.paginas - 1) * 12
            for p in range(self.paginas):
                c.arc(x + p * 24, H - 30, 5.5 if p == self.pag else 4, 0, 2 * math.pi)
                c.set_source_rgba(1, 1, 1, 1 if p == self.pag else .7 if self.encima == f"p{p}" else .4)
                c.fill()
                self.zonas.append((x + p * 24 - 12, H - 42, 24, 24, f"p{p}", lambda p=p: self.ir_pagina(p)))
            for lado, t, p in ((34, "󰅁", self.pag - 1), (W - 34, "󰅂", self.pag + 1)):
                if 0 <= p < self.paginas:
                    nombre, y = f"f{t}", (self.arriba + H - 62) / 2
                    c.arc(lado, y, 22, 0, 2 * math.pi)
                    c.set_source_rgba(1, 1, 1, .22 if self.encima == nombre else .07)
                    c.fill()
                    self.letra(c, t, lado, y, 18, centro=True)
                    self.zonas.append((lado - 24, y - 24, 48, 48, nombre, lambda p=p: self.ir_pagina(p)))
        if self.lleva and self.carpeta:
            self.zonas.append(((W - 420) / 2, H - 112, 420, 56, "sacar", None))
        self.lleva and self.dibujar_lleva(c, W, H)
        self.aviso and not self.lleva and self.dibujar_aviso(c, W, H)
        self.menu and self.dibujar_menu(c, W, H)
        c.pop_group_to_source()
        c.paint_with_alpha(sube)


if __name__ == "__main__":
    Rejilla(application_id="local.Rejilla").run()
