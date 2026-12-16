#!/usr/bin/python3
"""Musica y videos en la barra.

Musica.py barra | nota | abrir | panel | spotify | pausa | anterior | siguiente

barra: nombre de la cancion para waybar; sale al sonar algo y se esconde 2 min despues
       de pausar. Deja en DATOS la caratula y los botones, que waybar relee con la señal.
       Cuando se esconde deja una nota musical en su lugar.
nota:  clic en la nota: vuelve el control; si no hay nada abierto, abre Spotify.
abrir: clic en el icono del final: la ventanita de Spotify, o la ventana de lo que suena.
panel: ventanita con caratula y botones (si ya esta abierta, la cierra).
spotify: Spotify de verdad, pequeno y flotante bajo la barra; otra vez lo esconde.
"""
import json, os, subprocess, sys
from gi.repository import Gio, GLib
from Traduccion import tr

BASE, RUTA = "org.mpris.MediaPlayer2.", "/org/mpris/MediaPlayer2"
JUGADOR = "org.mpris.MediaPlayer2.Player"
ESPERA = 120            # segundos visible tras pausar
# Icono del final: (texto que se busca en el reproductor, icono, clase para el color)
APPS = (("spotify", "󰓇", "spotify"), ("youtube", "󰗃", "youtube"), ("vlc", "󰕼", "vlc"), ("mpv", "󰐌", "mpv"),
        ("edge", "󰇩", "edge"), ("firefox", "󰈹", "firefox"), ("chrom", "󰊯", "chrome"), ("brave", "󰖟", "firefox"))
LARGO = 28              # letras del titulo que caben en la barra
DATOS = os.environ["XDG_RUNTIME_DIR"] + "/musica-barra"
SENAL = "-RTMIN+11"     # la misma ("signal": 11) en UserModules
bus = Gio.bus_get_sync(Gio.BusType.SESSION)


def llamar(nombre, ruta, iface, metodo, args=None):
    return bus.call_sync(nombre, ruta, iface, metodo, args, None, Gio.DBusCallFlags.NO_AUTO_START, 500, None).unpack()


def reproductores():
    """Los que suenan o estan en pausa; primero los que suenan y luego el ultimo que sono."""
    try:
        with open(DATOS + "/ultimo") as f:
            ultimo = f.read()
    except OSError:
        ultimo = ""
    lista = []
    for n in llamar("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames")[0]:
        if not n.startswith(BASE) or n == BASE + "playerctld":
            continue
        try:
            p = llamar(n, RUTA, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (JUGADOR,)))[0]
        except GLib.Error:
            continue
        if p.get("PlaybackStatus") not in ("Playing", "Paused"):
            continue
        m = p.get("Metadata", {})
        artista = m.get("xesam:artist") or ""
        lista.append({"bus": n, "app": n[len(BASE):].split(".")[0].capitalize(),
                      "suena": p["PlaybackStatus"] == "Playing",
                      "titulo": m.get("xesam:title") or tr("Sin título"),
                      "artista": ", ".join(artista) if isinstance(artista, list) else str(artista),
                      "arte": m.get("mpris:artUrl") or "", "url": m.get("xesam:url") or "",
                      "ant": p.get("CanGoPrevious", False), "sig": p.get("CanGoNext", False)})
    return sorted(lista, key=lambda x: (not x["suena"], x["bus"] != ultimo))


def mandar(nombre, metodo):
    bus.call(nombre, RUTA, JUGADOR, metodo, None, None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None, None)


def vigilar(aviso):
    """Llama a aviso() cuando cambia algo en cualquier reproductor."""
    pendiente = [0]

    def ya():
        pendiente[0] = 0
        aviso()
        return False

    def cambio(*_):
        if not pendiente[0]:
            pendiente[0] = GLib.timeout_add(150, ya)
    bus.signal_subscribe(None, "org.freedesktop.DBus.Properties", "PropertiesChanged", RUTA, None,
                         Gio.DBusSignalFlags.NONE, cambio)
    bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None,
                         BASE[:-1], Gio.DBusSignalFlags.MATCH_ARG0_NAMESPACE, cambio)


# ---------------- barra ----------------
def miniatura(datos):
    """Caratula cuadrada con esquinas redondas, en PNG."""
    import io
    from PIL import Image, ImageDraw
    i = Image.open(io.BytesIO(datos)).convert("RGBA")
    k = min(i.size)
    x, y = (i.width - k) // 2, (i.height - k) // 2
    i = i.crop((x, y, x + k, y + k)).resize((64, 64), Image.LANCZOS)
    mascara = Image.new("L", (64, 64), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, 63, 63), 14, fill=255)
    i.putalpha(mascara)
    s = io.BytesIO()
    i.save(s, "PNG")
    return s.getvalue()


def guardar(nombre, datos):
    """Escribe (o borra, con None) un archivo de DATOS; dice si cambio."""
    ruta = f"{DATOS}/{nombre}"
    try:
        with open(ruta, "rb") as f:
            antes = f.read()
    except OSError:
        antes = None
    if antes == datos:
        return False
    if datos is None:
        try:
            os.remove(ruta)
        except FileNotFoundError:
            pass
    else:
        with open(f"{ruta}.{os.getpid()}", "wb") as f:
            f.write(datos)
        os.replace(f"{ruta}.{os.getpid()}", ruta)
    return True


def barra():
    os.makedirs(DATOS, exist_ok=True)
    bucle = GLib.MainLoop()
    estado = {"visible": False, "reloj": 0, "antes": None, "url": None, "arte": None}

    def escribir(p):
        """p = reproductor que se muestra, o None para esconder todo."""
        def boton(glifo, clase, ayuda):
            return json.dumps({"text": glifo if p else "", "class": clase, "tooltip": ayuda}).encode()
        suena = bool(p and p["suena"])
        icono, clase_app, nombre = icono_app(p) if p else ("", "", "")
        cambios = [
            guardar("caratula.png", estado["arte"] if p else None),
            guardar("anterior", boton("󰒮", "" if p and p["ant"] else "apagado", tr("Anterior"))),
            guardar("pausa", boton("󰏤" if suena else "󰐊", "", tr("Pausar") if suena else tr("Seguir"))),
            guardar("siguiente", boton("󰒭", "" if p and p["sig"] else "apagado", tr("Siguiente"))),
            guardar("app", boton(icono, clase_app, tr("Abrir {}").format(nombre) + (tr("\nClic derecho: ventana normal") if clase_app == "spotify" else ""))),
            guardar("nota", json.dumps({"text": "" if p else "󰝚", "class": "oculta" if p else "",
                                        "tooltip": tr("Música\n\nClic: abrir el control   Clic derecho: Spotify")}).encode()),
            guardar("visible", b"" if p else None)]
        if any(cambios) or estado["antes"] is None:
            subprocess.run(["pkill", SENAL, "-x", "waybar"])
        texto = ayuda = ""
        if p:
            t = " ".join(p["titulo"].split())
            t = t if len(t) <= LARGO else t[:LARGO - 1].rstrip() + "…"
            texto = GLib.markup_escape_text(t if estado["arte"] else "󰝚 " + t)
            ayuda = GLib.markup_escape_text(p["titulo"] + (f"\n{p['artista']}" if p["artista"] else "")) \
                + tr("\n\nClic: abrir   Clic derecho: pausar o seguir")
        clase = [] if not p else ["suena" if suena else "pausa"] + ([] if estado["arte"] else ["sinarte"])
        salida = json.dumps({"text": texto, "class": clase, "tooltip": ayuda})
        if salida != estado["antes"]:
            estado["antes"] = salida
            print(salida, flush=True)

    def caratula(url):
        if url == estado["url"]:
            return
        estado["url"], estado["arte"] = url, None

        def listo(f, res):
            if estado["url"] != url:
                return
            try:
                estado["arte"] = miniatura(f.load_contents_finish(res)[1])
            except (GLib.Error, OSError, ValueError):
                return
            pintar()
        if url:
            Gio.File.new_for_uri(url).load_contents_async(None, listo)

    def esconder():
        estado["reloj"], estado["visible"] = 0, False
        escribir(None)
        return False

    def pintar():
        r = reproductores()
        if r and r[0]["suena"]:
            estado["visible"] = True
            guardar("ultimo", r[0]["bus"].encode())
        if estado["reloj"] and (not r or r[0]["suena"]):
            GLib.source_remove(estado["reloj"])
            estado["reloj"] = 0
        if not r or not estado["visible"]:
            return esconder()
        p = r[0]
        if not p["suena"] and not estado["reloj"]:
            estado["reloj"] = GLib.timeout_add_seconds(ESPERA, esconder)
        caratula(p["arte"])
        escribir(p)

    def pedido(*_):
        """Musica.py nota: enseña el control aunque este en pausa."""
        if estado["reloj"]:
            GLib.source_remove(estado["reloj"])
            estado["reloj"] = 0
        estado["visible"] = True
        pintar()

    vigilar(pintar)
    pintar()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 10, lambda: (pedido(), True)[1])      # SIGUSR1
    # avisa si waybar se cierra
    GLib.io_add_watch(sys.stdout.fileno(), GLib.IOCondition.ERR | GLib.IOCondition.HUP, lambda *_: bucle.quit())
    bucle.run()


# ---------------- Spotify ----------------
def hypr(q):
    return json.loads(subprocess.check_output(["hyprctl", q, "-j"], timeout=2))


def despachar(orden):
    subprocess.run(["hyprctl", "dispatch", orden], stdout=subprocess.DEVNULL, timeout=2)


def ventana_de(p):
    """La ventana donde suena p: la que lleva su titulo o, si no, la de la aplicacion."""
    try:
        vs = hypr("clients")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    app = p["app"].lower()
    suyas = [v for v in vs if app in v["class"].lower()]
    return next((v for v in suyas if p["titulo"] in v["title"]), suyas[0] if suyas else None)


def icono_app(p):
    """(icono, clase, nombre) de lo que suena; reconoce YouTube dentro del navegador."""
    nombre = p["app"]
    if "spotify" not in nombre.lower():
        v = ventana_de(p)
        if "youtube.com" in p["url"] or "ytimg" in p["arte"] or v and p["titulo"] in v["title"] and "YouTube" in v["title"]:
            nombre = "YouTube"
    for clave, icono, clase in APPS:
        if clave in nombre.lower():
            return icono, clase, nombre
    return "󰝚", "otra", nombre


def abrir(*modo):
    r = reproductores()
    if not r or r[0]["app"] == "Spotify":
        return spotify(*modo)
    v = ventana_de(r[0])
    if v:
        despachar(f'hl.dsp.focus({{ window = "address:{v["address"]}" }})')
    else:
        try:
            bus.call_sync(r[0]["bus"], RUTA, "org.mpris.MediaPlayer2", "Raise", None, None,
                          Gio.DBusCallFlags.NO_AUTO_START, 1000, None)
        except GLib.Error:
            pass


def spotify(*modo):
    """Baja o esconde la ventanita de Spotify; con "normal", la abre como ventana corriente."""
    subprocess.run([os.path.join(os.path.dirname(os.path.abspath(__file__)), "Ventanita.py"), "spotify", *modo])


def nota():
    r = reproductores()
    if r:
        subprocess.run(["pkill", "-USR1", "-f", r"^/usr/bin/python3 .*/Musica\.py barra$"])
    else:
        spotify()


# ---------------- panel ----------------
def panel():
    os.environ["GDK_BACKEND"] = "wayland"
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, GdkPixbuf, Gtk, GtkLayerShell as Layer, Pango
    ANCHO, ARTE = 360, 72
    CSS = b"""
    * { font-family: "JetBrainsMono Nerd Font"; font-size: 13px; text-shadow: none; box-shadow: none; }
    window { background: transparent; }
    .panel { background: linear-gradient(135deg, rgba(91,44,160,0.97), rgba(45,22,92,0.97)); color: #fff;
             border: 1px solid rgba(201,160,255,0.55);
             border-radius: 14px; padding: 12px; }
    .panel label { color: #fff; }
    .panel .titulo { font-size: 14px; font-weight: bold; }
    .panel .dim { color: #d9c8f7; font-size: 11px; }
    .panel .arte { font-size: 40px; color: #e2ccff; }
    .panel button { background: transparent; border: none; border-radius: 10px; padding: 4px 16px; }
    .panel button label { font-size: 22px; }
    .panel button.biblioteca { border: 1px solid rgba(201,160,255,0.45); padding: 6px; }
    .panel button.biblioteca label { font-size: 13px; }
    .panel button:hover { background: rgba(255,255,255,0.16); }
    .panel button:disabled label { color: rgba(255,255,255,0.25); }
    .panel button.centro { background: #c9a0ff; }
    .panel button.centro:hover { background: #dcc2ff; }
    .panel button.centro label { color: #2d165c; }
    """
    caratulas = {}

    def texto(t, clase):
        w = Gtk.Label(label=t, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        w.get_style_context().add_class(clase)
        return w

    def boton(glifo, activo, accion, ayuda, clase=None):
        b = Gtk.Button(label=glifo, sensitive=activo, tooltip_text=ayuda)
        b.connect("clicked", lambda *_: accion())
        if clase:
            b.get_style_context().add_class(clase)
        return b

    def caratula(url, pintar):
        if caratulas.get(url):
            return Gtk.Image.new_from_pixbuf(caratulas[url])
        if url and url not in caratulas:
            caratulas[url] = None

            def listo(f, res):
                try:
                    datos = f.load_contents_finish(res)[1]
                    c = GdkPixbuf.PixbufLoader()
                    c.write(datos)
                    c.close()
                    i = c.get_pixbuf()
                    k = ARTE / max(i.get_width(), i.get_height())
                    caratulas[url] = i.scale_simple(max(1, int(i.get_width() * k)), max(1, int(i.get_height() * k)),
                                                    GdkPixbuf.InterpType.BILINEAR)
                except GLib.Error:
                    return
                pintar()
            Gio.File.new_for_uri(url).load_contents_async(None, listo)
        w = Gtk.Label(label="󰝚")
        w.get_style_context().add_class("arte")
        return w

    class App(Gtk.Application):
        caja = None

        def do_activate(self):
            if self.caja:
                return self.quit()
            css = Gtk.CssProvider()
            css.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                     Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
            self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            self.caja.get_style_context().add_class("panel")
            self.caja.set_size_request(ANCHO, -1)
            self.pintar()
            vigilar(self.pintar)
            self.ventanas()

        def pintar(self):
            for h in self.caja.get_children():
                h.destroy()
            r = reproductores()
            if not r:
                self.caja.pack_start(texto(tr("No hay nada sonando"), "dim"), False, False, 6)
            for p in r:
                fila = Gtk.Box(spacing=12)
                marco = Gtk.Box(valign=Gtk.Align.CENTER)
                marco.pack_start(caratula(p["arte"], self.pintar), True, False, 0)
                marco.set_size_request(ARTE, -1)
                fila.pack_start(marco, False, False, 0)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
                col.pack_start(texto(p["titulo"], "titulo"), False, False, 0)
                col.pack_start(texto(" · ".join(x for x in (p["artista"], p["app"]) if x), "dim"), False, False, 0)
                bot = Gtk.Box(spacing=6, margin_top=4)

                def orden(metodo, n=p["bus"]):
                    return lambda: mandar(n, metodo)
                bot.pack_start(boton("󰒮", p["ant"], orden("Previous"), tr("Anterior")), False, False, 0)
                bot.pack_start(boton("󰏤" if p["suena"] else "󰐊", True, orden("PlayPause"),
                                     tr("Pausar") if p["suena"] else tr("Seguir"), "centro"), False, False, 0)
                bot.pack_start(boton("󰒭", p["sig"], orden("Next"), tr("Siguiente")), False, False, 0)
                col.pack_start(bot, False, False, 0)
                fila.pack_start(col, True, True, 0)
                self.caja.pack_start(fila, False, False, 0)
            b = Gtk.Button(label=tr("󰝚  Abrir Spotify"))
            b.get_style_context().add_class("biblioteca")
            b.connect("clicked", lambda *_: (subprocess.Popen([os.path.abspath(__file__), "spotify"],
                                                              start_new_session=True), self.quit()))
            self.caja.pack_start(b, False, False, 0)
            self.caja.show_all()

        def ventanas(self):
            """Una capa transparente por monitor: pulsar fuera del panel lo cierra."""
            cur, mons = hypr("cursorpos"), hypr("monitors")
            mon = next((m for m in mons if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"]
                        and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]), mons[0])
            ancho = int(mon["width"] / mon["scale"])
            izq = max(8, min(int(cur["x"] - mon["x"] - ANCHO / 2), ancho - ANCHO - 34))
            marco = Gtk.EventBox(halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=izq, margin_top=6)
            marco.connect("button-press-event", lambda *_: True)
            marco.add(self.caja)
            pantalla = Gdk.Display.get_default()
            principal = pantalla.get_monitor_at_point(mon["x"] + 1, mon["y"] + 1)
            for m in (pantalla.get_monitor(i) for i in range(pantalla.get_n_monitors())):
                v = Gtk.ApplicationWindow(application=self, title=tr("Música"))
                v.set_app_paintable(True)
                visual = v.get_screen().get_rgba_visual()
                if visual:
                    v.set_visual(visual)
                Layer.init_for_window(v)
                Layer.set_namespace(v, "musica-panel")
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

    App(application_id="local.MusicaPanel").run()


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else "barra"
    if orden == "panel":
        panel()
    elif orden == "nota":
        nota()
    elif orden == "spotify":
        spotify()
    elif orden == "abrir":
        abrir(*sys.argv[2:3])
    elif orden in ("pausa", "anterior", "siguiente"):
        for p in reproductores()[:1]:
            mandar(p["bus"], {"pausa": "PlayPause", "anterior": "Previous", "siguiente": "Next"}[orden])
            bus.flush_sync(None)
    else:
        barra()
