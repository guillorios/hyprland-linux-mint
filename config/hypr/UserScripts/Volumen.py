#!/usr/bin/python3
"""Panel de volumen para waybar: salida, programas y microfono en una sola vista.

Si ya esta abierto, lo cierra. Todo se hace con pactl; "Mas ajustes" abre pavucontrol.
"""
import json, os, re, subprocess, sys, time
os.environ["GDK_BACKEND"] = "wayland"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell as Layer, Pango
import Barras
import Sonido
from Traduccion import tr

ANCHO, TOPE = 400, 100      # mas de 100 % distorsiona
CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; font-size: 13px; text-shadow: none; box-shadow: none; }
window { background: transparent; }
.panel { background: rgba(26,27,38,0.96); color: #fff;
         border: 1px solid rgba(255,255,255,0.12); border-radius: 14px; padding: 12px; }
.panel label { color: #fff; }
.panel .seccion { color: #9aa0b8; font-size: 11px; font-weight: bold; }
.panel .dim { color: #9aa0b8; font-size: 11px; }
.panel .fuerte { color: #ffb86c; }
.panel .glifo { font-size: 20px; }
.panel button { background: transparent; border: none; border-radius: 10px; padding: 5px 9px; }
.panel button:hover { background: rgba(255,255,255,0.10); }
.panel button.elegido { background: rgba(125,166,255,0.18); }
.panel button.elegido label { color: #7da6ff; }
.panel button.mudo label { color: #ff7a93; }
.panel separator { background: rgba(255,255,255,0.10); min-height: 1px; }
.panel scrolledwindow, .panel viewport { background: transparent; border: none; }
.panel scale { padding: 8px 6px; }
.panel scale trough { background: rgba(255,255,255,0.18); border: none; border-radius: 6px; min-height: 6px; }
.panel scale highlight { background: #7da6ff; border: none; border-radius: 6px; min-height: 6px; }
.panel scale slider { background: #fff; border: none; border-radius: 10px; min-width: 16px; min-height: 16px; margin: -6px; }
.panel scale.mudo highlight { background: rgba(255,255,255,0.25); }
"""
NOMBRES = ((r"HDMI / DisplayPort (\d)", tr(r"Pantalla (HDMI \1)")), (r"^Speaker", tr("Parlantes del portátil")),
           (r"^Headphones Stereo Microphone", tr("Micrófono de los audífonos")), (r"^Headphones", tr("Audífonos")),
           (r"^Digital Microphone", tr("Micrófono del portátil")))


def pactl(*args):
    subprocess.run(["pactl", *map(str, args)], check=False)


def leer(que):
    return json.loads(subprocess.check_output(["pactl", "-f", "json", "list", que], timeout=3))


def nombre(d):
    """Nombre claro de un aparato."""
    puerto = next((p["description"] for p in d.get("ports", []) if p["name"] == d.get("active_port")), "")
    if not d["name"].startswith("bluez"):
        for patron, claro in NOMBRES:
            m = re.search(patron, puerto)
            if m:
                return m.expand(claro)
    return d["description"]


def conectado(d):
    puertos = d.get("ports", [])
    return not puertos or any(p.get("availability") != "not available" for p in puertos)


def canales(d):
    return [int(c["value_percent"].rstrip("%")) for c in d["volume"].values()] or [0]


def poner_volumen(tipo, quien, antes, valor):
    """Cambia el volumen conservando el balance izquierda/derecha."""
    mayor = max(antes)
    nuevos = [valor] if mayor == 0 or len(set(antes)) == 1 else [round(c * valor / mayor) for c in antes]
    pactl(f"set-{tipo}-volume", quien, *[f"{n}%" for n in nuevos])


def estado():
    """Lista de aparatos y programas, ya filtrada."""
    info = json.loads(subprocess.check_output(["pactl", "-f", "json", "info"], timeout=3))
    salidas, entradas = leer("sinks"), [s for s in leer("sources") if not s.get("monitor_source")]
    utiles = {s["index"] for s in entradas}
    return {
        # el ecualizador (Ecualizador.py) no es un aparato ni un programa: no se muestra
        "sink": [s for s in salidas if s["name"] != "ecualizador" and (conectado(s) or s["name"] == info["default_sink_name"])],
        "source": [s for s in entradas if conectado(s) or s["name"] == info["default_source_name"]],
        "def": {"sink": info["default_sink_name"], "source": info["default_source_name"]},
        "sink-input": [p for p in leer("sink-inputs") if p["properties"].get("media.role") != "event"
                       and p["properties"].get("node.name") != "ecualizador.salida"],
        # los que escuchan la salida (el dibujo de ondas de la barra) no usan el microfono
        "source-output": [p for p in leer("source-outputs") if p["source"] in utiles],
    }


class App(Gtk.Application):
    caja = None

    def do_activate(self):
        if self.caja:
            return self.quit()
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.filas = {}         # (tipo, quien) -> controles de esa fila
        self.abierto = None     # programa con la lista de salidas desplegada
        self.forma = None
        self.tocado = 0
        self.pendiente = 0
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.caja.get_style_context().add_class("panel")
        self.caja.set_size_request(ANCHO, -1)
        rollo = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                   max_content_height=620, propagate_natural_height=True)
        self.lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        rollo.add(self.lista)
        self.caja.pack_start(rollo, False, False, 0)
        self.caja.pack_start(Gtk.Separator(), False, False, 0)
        self.caja.pack_start(self.boton_fila("󰒓", tr("Más ajustes"), self.avanzado), False, False, 0)
        self.refrescar()
        self.ventanas()
        self.oir = Gio.Subprocess.new(["pactl", "subscribe"], Gio.SubprocessFlags.STDOUT_PIPE)
        self.leer_aviso(Gio.DataInputStream.new(self.oir.get_stdout_pipe()))

    def do_shutdown(self):
        if getattr(self, "oir", None):
            self.oir.force_exit()
        Gtk.Application.do_shutdown(self)

    # ---- cambios que llegan de fuera ----
    def leer_aviso(self, flujo):
        def listo(f, res):
            linea = f.read_line_finish_utf8(res)[0]
            if linea is None:
                return
            if "client" not in linea:
                self.avisar()
            self.leer_aviso(flujo)
        flujo.read_line_async(GLib.PRIORITY_DEFAULT, None, listo)

    def avisar(self, espera=120):
        if not self.pendiente:
            self.pendiente = GLib.timeout_add(espera, self.toca)

    def toca(self):
        self.pendiente = 0
        if time.time() - self.tocado < 0.5:     # estas moviendo un control: luego
            self.avisar(400)
        else:
            self.refrescar()
        return False

    def refrescar(self):
        try:
            e = estado()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            print(error)
            return
        forma = json.dumps([e["def"], self.abierto] + [
            [(d["name"], d.get("active_port")) for d in e[t]] for t in ("sink", "source")] + [
            [(p["index"], p.get("sink"), p.get("source"), self.titulo(p)) for p in e[t]]
            for t in ("sink-input", "source-output")])
        if forma != self.forma:
            self.forma = forma
            self.construir(e)
        for tipo in ("sink", "source", "sink-input", "source-output"):
            for d in e[tipo]:
                fila = self.filas.get((tipo, d.get("name") or d["index"]))
                if fila:
                    self.pintar(fila, d)

    # ---- dibujo ----
    def texto(self, t, clase=None):
        w = Gtk.Label(label=t, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        if clase:
            w.get_style_context().add_class(clase)
        return w

    def glifo(self, g):
        w = Gtk.Label(label=g, width_chars=2)
        w.get_style_context().add_class("glifo")
        return w

    def boton_fila(self, glifo, texto, accion, elegido=False):
        fila = Gtk.Box(spacing=8)
        fila.pack_start(self.glifo(glifo), False, False, 0)
        fila.pack_start(self.texto(texto), True, True, 0)
        b = Gtk.Button()
        if elegido:
            b.get_style_context().add_class("elegido")
            fila.pack_end(Gtk.Label(label="󰄬"), False, False, 4)
        b.add(fila)
        b.connect("clicked", lambda *_: accion())
        return b

    def titulo(self, p):
        x = p["properties"]
        app = x.get("application.name") or x.get("node.name") or tr("Programa")
        medio = x.get("media.name") or ""
        return app, ("" if medio.lower() in (app.lower(), "playback", "audiostream", "audio stream") else medio)

    def icono(self, p):
        tema, x = Gtk.IconTheme.get_default(), p["properties"]
        for n in (x.get("application.icon_name"), x.get("application.process.binary"), x.get("node.name"),
                  x.get("application.name")):
            for c in (n, n.lower().replace(" ", "-")) if n else ():
                if tema.has_icon(c):
                    i = Gtk.Image.new_from_icon_name(c, Gtk.IconSize.MENU)
                    i.set_pixel_size(20)
                    return i
        return self.glifo("󰎆")

    def control(self, tipo, quien, glifos):
        """Boton de silencio + barra + porcentaje."""
        fila = Gtk.Box(spacing=4)
        mudo = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text=tr("Silenciar o activar"))
        dibujo = self.glifo(glifos[0])
        mudo.add(dibujo)
        mudo.connect("clicked", lambda *_: pactl(f"set-{tipo}-mute", quien, "toggle"))
        barra = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, TOPE, 1)
        barra.set_draw_value(False)
        barra.set_increments(1, 5)
        cifra = Gtk.Label(width_chars=5, xalign=1)
        f = {"mudo": mudo, "dibujo": dibujo, "glifos": glifos, "barra": barra, "cifra": cifra, "canales": [100], "reloj": 0}

        def enviar():
            f["reloj"] = 0
            poner_volumen(tipo, quien, f["canales"], round(barra.get_value()))
            return False

        def movido(_b, _como, valor):
            valor = max(0, min(TOPE, valor))
            if valor >= 98:             # se queda facil en el 100 %
                valor = 100
            self.tocado = time.time()
            barra.set_value(valor)
            self.cifra(f, round(valor))
            if not f["reloj"]:
                f["reloj"] = GLib.timeout_add(50, enviar)
            return True
        barra.connect("change-value", movido)
        self.filas[(tipo, quien)] = f
        fila.pack_start(mudo, False, False, 0)
        fila.pack_start(barra, True, True, 0)
        fila.pack_start(cifra, False, False, 4)
        return fila

    def control_avisos(self):
        """Volumen de las campanitas de citas, tareas y temporizador. Al soltar suena una muestra."""
        fila = Gtk.Box(spacing=4)
        valor, mudo = Sonido.ajuste()
        e = {"valor": valor, "mudo": mudo, "reloj": 0, "muestra": None}
        boton = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text=tr("Silenciar o activar"))
        dibujo = self.glifo("")
        boton.add(dibujo)
        barra = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, TOPE, 1)
        barra.set_draw_value(False)
        barra.set_increments(1, 5)
        barra.set_value(valor)
        cifra = Gtk.Label(width_chars=5, xalign=1)

        def pintar():
            dibujo.set_text("󰂛" if e["mudo"] else "󰂚")
            cifra.set_text(f"{e['valor']}%")
            for w in (boton, barra):
                estilo = w.get_style_context()
                (estilo.add_class if e["mudo"] else estilo.remove_class)("mudo")

        def guardar():
            e["reloj"] = 0
            Sonido.guardar_ajuste(e["valor"], e["mudo"])
            if e["muestra"] and e["muestra"].poll() is None:
                e["muestra"].terminate()
            e["muestra"] = None if e["mudo"] else Sonido.sonar("prueba")
            return False

        def programar(espera):
            if e["reloj"]:
                GLib.source_remove(e["reloj"])
            e["reloj"] = GLib.timeout_add(espera, guardar)

        def movido(_b, _como, v):
            v = max(0, min(TOPE, v))
            self.tocado = time.time()
            e.update(valor=100 if v >= 98 else round(v), mudo=False)
            barra.set_value(e["valor"])
            pintar()
            programar(350)
            return True

        def silenciar(_b):
            e["mudo"] = not e["mudo"]
            pintar()
            programar(10)

        def cerrar(_f):                         # si se cierra o redibuja antes de guardar
            if e["reloj"]:
                GLib.source_remove(e["reloj"])
                e["reloj"] = 0
                Sonido.guardar_ajuste(e["valor"], e["mudo"])
        barra.connect("change-value", movido)
        boton.connect("clicked", silenciar)
        fila.connect("destroy", cerrar)
        fila.pack_start(boton, False, False, 0)
        fila.pack_start(barra, True, True, 0)
        fila.pack_start(cifra, False, False, 4)
        pintar()
        return fila

    def cifra(self, f, valor):
        f["cifra"].set_text(f"{valor}%")
        estilo = f["cifra"].get_style_context()
        (estilo.add_class if valor > 100 else estilo.remove_class)("fuerte")

    def pintar(self, f, d):
        f["canales"] = canales(d)
        valor = max(f["canales"])
        f["barra"].set_value(valor)
        self.cifra(f, valor)
        f["dibujo"].set_text(f["glifos"][1 if d["mute"] else 0])
        for w in (f["mudo"], f["barra"]):
            estilo = w.get_style_context()
            (estilo.add_class if d["mute"] else estilo.remove_class)("mudo")

    def construir(self, e):
        self.filas.clear()
        for h in self.lista.get_children():
            h.destroy()

        def poner(w):
            self.lista.pack_start(w, False, False, 0)

        def aparatos(tipo, titulo, glifos):
            poner(self.texto(titulo, "seccion"))
            if not any(d["name"] == e["def"][tipo] for d in e[tipo]):
                return poner(self.texto(tr("No hay ninguno conectado"), "dim"))
            poner(self.control(tipo, e["def"][tipo], glifos))
            for d in e[tipo]:
                poner(self.boton_fila(self.dibujo(tipo, d), nombre(d),
                                      lambda n=d["name"]: pactl(f"set-default-{tipo}", n), d["name"] == e["def"][tipo]))

        def programas(tipo, aparato, orden):
            for p in e[tipo]:
                app, medio = self.titulo(p)
                i = p["index"]
                cab = Gtk.Box(spacing=8, margin_start=9, margin_top=4)
                cab.pack_start(self.icono(p), False, False, 0)
                cab.pack_start(self.texto(app + (f" · {medio}" if medio else "")), True, True, 0)
                if len(e[aparato]) > 1:
                    b = Gtk.Button(label="󰓃" if aparato == "sink" else "󰍬",
                                   tooltip_text=tr("Elegir por dónde suena") if aparato == "sink" else tr("Elegir micrófono"))
                    b.connect("clicked", lambda *_, c=(tipo, i): self.desplegar(c))
                    cab.pack_end(b, False, False, 0)
                poner(cab)
                if self.abierto == [tipo, i]:
                    for d in e[aparato]:
                        poner(self.boton_fila(self.dibujo(aparato, d), nombre(d),
                                              lambda n=d["name"], i=i: self.mover(orden, i, n), d["index"] == p[aparato]))
                poner(self.control(tipo, i, ("󰕾", "󰝟") if aparato == "sink" else ("󰍬", "󰍭")))

        aparatos("sink", tr("SONIDO"), ("󰕾", "󰝟"))
        poner(Gtk.Separator(margin_top=4, margin_bottom=2))
        poner(self.texto(tr("NOTIFICACIONES"), "seccion"))
        poner(self.control_avisos())
        poner(Gtk.Separator(margin_top=4, margin_bottom=2))
        poner(self.texto(tr("PROGRAMAS"), "seccion"))
        if not e["sink-input"]:
            poner(self.texto(tr("Nada está sonando ahora"), "dim"))
        programas("sink-input", "sink", "move-sink-input")
        poner(Gtk.Separator(margin_top=4, margin_bottom=2))
        aparatos("source", tr("MICRÓFONO"), ("󰍬", "󰍭"))
        if e["source-output"]:
            poner(self.texto(tr("USANDO EL MICRÓFONO"), "seccion"))
            programas("source-output", "source", "move-source-output")
        self.lista.show_all()

    def dibujo(self, tipo, d):
        n = nombre(d)
        if d["name"].startswith("bluez") or re.search("udífonos|eadphones", n):
            return "󰋋"
        return "󰍬" if tipo == "source" else "󰍹" if "HDMI" in n else "󰓃"

    # ---- acciones ----
    def desplegar(self, cual):
        self.abierto = None if self.abierto == list(cual) else list(cual)
        self.refrescar()

    def mover(self, orden, i, destino):
        self.abierto = None
        pactl(orden, i, destino)
        self.refrescar()

    def avanzado(self):
        subprocess.Popen([os.path.abspath(__file__), "ajustes"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.quit()

    # ---- ventana ----
    def ventanas(self):
        """Una capa transparente por monitor: pulsar fuera del panel lo cierra."""
        def hypr(q):
            return json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=2))
        cur, mons = hypr("cursorpos"), hypr("monitors")
        mon = next((m for m in mons if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"]
                    and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]), mons[0])
        marco = Gtk.EventBox()
        marco.connect("button-press-event", lambda *_: True)
        marco.add(self.caja)
        Barras.colocar(marco, 1)
        pantalla = Gdk.Display.get_default()
        principal = pantalla.get_monitor_at_point(mon["x"] + 1, mon["y"] + 1)
        for m in (pantalla.get_monitor(i) for i in range(pantalla.get_n_monitors())):
            v = Gtk.ApplicationWindow(application=self, title=tr("Volumen"))
            v.set_app_paintable(True)
            visual = v.get_screen().get_rgba_visual()
            if visual:
                v.set_visual(visual)
            Layer.init_for_window(v)
            Layer.set_namespace(v, "volumen-panel")
            Layer.set_layer(v, Layer.Layer.OVERLAY)
            Layer.set_monitor(v, m)
            for lado in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                Layer.set_anchor(v, lado, True)
            v.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            v.connect("button-press-event", lambda *_: self.quit())
            v.connect("key-press-event", self.tecla)
            if m == principal:
                Layer.set_keyboard_mode(v, Layer.KeyboardMode.EXCLUSIVE)
                v.add(marco)
            v.show_all()

    def tecla(self, _v, e):
        if e.keyval == Gdk.KEY_Escape:
            self.quit()
            return True
        return False


def ajustes():
    """Abre pavucontrol con una barra de titulo propia: Hyprland no pone boton de cerrar."""
    alto = 38
    css = Gtk.CssProvider()
    css.load_from_data(CSS + b"""
    .titulo { background: rgba(26,27,38,0.98); border: 1px solid rgba(255,255,255,0.12);
              border-radius: 12px 12px 0 0; padding: 0 4px 0 14px; }
    .titulo label { color: #fff; font-weight: bold; }
    .titulo button { background: rgba(255,122,147,0.20); border: none; border-radius: 8px; padding: 2px 10px; margin: 4px; }
    .titulo button label { color: #ff7a93; }
    .titulo button:hover { background: #ff7a93; }
    .titulo button:hover label { color: #1a1b26; }
    """)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    programa = subprocess.Popen(["pavucontrol", "-t", "3"])
    v = Gtk.Window()
    v.set_app_paintable(True)
    visual = v.get_screen().get_rgba_visual()
    if visual:
        v.set_visual(visual)
    Layer.init_for_window(v)
    Layer.set_namespace(v, "volumen-titulo")
    Layer.set_layer(v, Layer.Layer.TOP)
    Layer.set_exclusive_zone(v, -1)
    Layer.set_anchor(v, Layer.Edge.TOP, True)
    Layer.set_anchor(v, Layer.Edge.LEFT, True)
    caja = Gtk.Box(spacing=8)
    caja.get_style_context().add_class("titulo")
    caja.pack_start(Gtk.Label(label=tr("󰒓  Más ajustes de sonido"), xalign=0), True, True, 0)
    cerrar = Gtk.Button(label=tr("󰅖  Cerrar"))
    cerrar.connect("clicked", lambda *_: programa.terminate())
    caja.pack_end(cerrar, False, False, 0)
    v.add(caja)
    antes = [None]

    def seguir():
        """Va pegada a la ventana; se esconde si esta en otro escritorio y acaba con ella."""
        if programa.poll() is not None:
            Gtk.main_quit()
            return False
        try:
            hypr = lambda q: json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=2))
            w = next((c for c in hypr("clients") if c["pid"] == programa.pid), None)
            mon = w and next((m for m in hypr("monitors") if m["id"] == w["monitor"]), None)
        except (OSError, ValueError, subprocess.SubprocessError):
            return True
        if not mon or mon["activeWorkspace"]["id"] != w["workspace"]["id"]:
            v.hide()
            antes[0] = None
            return True
        sitio = (w["at"][0] - mon["x"], w["at"][1] - mon["y"], w["size"][0], mon["x"], mon["y"])
        if sitio != antes[0]:
            antes[0] = sitio
            Layer.set_monitor(v, Gdk.Display.get_default().get_monitor_at_point(mon["x"] + 1, mon["y"] + 1))
            Layer.set_margin(v, Layer.Edge.LEFT, sitio[0])
            Layer.set_margin(v, Layer.Edge.TOP, max(0, sitio[1] - alto - 1))
            v.set_size_request(sitio[2], alto)
            v.show_all()
        return True
    GLib.timeout_add(250, seguir)
    Gtk.main()


if __name__ == "__main__":
    if sys.argv[1:] == ["ajustes"]:
        ajustes()
    # si "Mas ajustes" esta abierto, el clic en el icono lo cierra
    elif subprocess.run(["pkill", "-x", "pavucontrol"]).returncode != 0:
        App(application_id="local.VolumenPanel").run()
