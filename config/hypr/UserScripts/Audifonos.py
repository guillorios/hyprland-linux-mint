#!/usr/bin/python3
"""La carga y el modo de los audifonos Bluetooth.

Audifonos.py            para la barra. Sin audifonos conectados no escribe nada y el icono se esconde
Audifonos.py panel      ventanita con la carga y los dos modos; si ya esta abierta, la cierra
Audifonos.py musica     suena mejor, sin microfono      (tambien: llamada, con microfono pero suena como un telefono)

Audifonos.py cancelar   cancelacion de ruido de los Sony  (tambien: ambiente, para oir alrededor, y normal)

Escucha a BlueZ y a PulseAudio, asi que cambia al momento. Sirve con cualquier marca.
"""
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from gi.repository import Gio, GLib
import Barras
from Traduccion import IDIOMA, con_iconos, tr

BLUEZ, APARATO, PILA = "org.bluez", "org.bluez.Device1", "org.bluez.Battery1"
POCA, MUY_POCA = 30, 15
MICRO = Path(os.environ["XDG_RUNTIME_DIR"]) / "audifonos-microfono"          # el que se usaba antes de la llamada
ICONOS = {"musica": "󰋋", "llamada": "󰋎"}
bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
antes, pendiente = [None], [0]


def tarjeta(mac):
    """(tarjeta de sonido, modo, calidad, {modo: perfil}) de unos audifonos; modo es musica, llamada o ninguno."""
    try:
        todas = json.loads(subprocess.run(["pactl", "-f", "json", "list", "cards"], capture_output=True, text=True, timeout=3).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return "", "", "", {}
    c = next((x for x in todas if x["name"] == "bluez_card." + mac.replace(":", "_")), None)
    if not c:
        return "", "", "", {}
    hay, modos = {k: p for k, p in c["profiles"].items() if p.get("sinks") and p.get("available", True)}, {}
    for k, p in sorted(hay.items(), key=lambda x: x[1]["priority"]):            # gana el de mejor calidad
        modos["llamada" if p.get("sources") else "musica"] = k
    puesto = hay.get(c["active_profile"])
    calidad = re.search(r"codec ([\w-]+)", puesto["description"]) if puesto else None
    return c["name"], ("llamada" if puesto.get("sources") else "musica") if puesto else "", calidad[1] if calidad else "", modos


def pactl(*orden):
    return subprocess.run(["pactl", *orden], capture_output=True, text=True, timeout=5).stdout


def reconectar(mac):
    """Desconecta y vuelve a conectar unos audifonos. Dice si volvieron con sonido."""
    def bt(orden, plazo):
        try:
            subprocess.run(["bluetoothctl", orden, mac], capture_output=True, timeout=plazo)
        except (OSError, subprocess.SubprocessError):
            pass
    bt("disconnect", 10)
    time.sleep(2.5)
    for _ in range(3):
        bt("connect", 20)
        for _ in range(20):
            s = salida_de(mac)
            if s and s[0] == pactl("get-default-sink").strip():
                time.sleep(1)
                return True
            time.sleep(.3)
    return False


def volver_a_musica(mac, nombre, perfil):
    """De llamada a musica. Solo cambiando el perfil, los WH-1000XM5 a veces se quedan mudos aunque todo figure bien: hay que reconectarlos.
    Lo que sonaba se pausa mientras tanto, para que no salte a los parlantes."""
    sonaban = []
    try:
        for x in subprocess.run(["playerctl", "-a", "status", "-f", "{{playerInstance}}\t{{status}}"], capture_output=True, text=True, timeout=4).stdout.splitlines():
            quien, _, estado = x.partition("\t")
            if estado == "Playing":
                subprocess.run(["playerctl", "-p", quien, "pause"], timeout=4)
                sonaban.append(quien)
    except (OSError, subprocess.SubprocessError):
        pass
    pactl("set-card-profile", nombre, perfil)
    time.sleep(.5)
    if reconectar(mac):
        for quien in sonaban:
            subprocess.run(["playerctl", "-p", quien, "play"], timeout=4)
    else:
        subprocess.run(["notify-send", "-a", tr("Audífonos"), "-i", "audio-headphones", tr("Los audífonos no volvieron a conectarse"), tr("Apágalos y préndelos.")], timeout=4)


def poner(modo):
    """Cambia de modo los audifonos conectados que lo tengan. En llamada usa su microfono, y al volver a musica, el de antes."""
    for _, _, mac in audifonos():
        nombre, ahora, _, modos = tarjeta(mac)
        if modo not in modos or modo == ahora:
            continue
        micro = pactl("get-default-source").strip()
        if modo == "musica" and ahora == "llamada" and es_sony(mac):          # en otras marcas no se ha visto ese fallo
            volver_a_musica(mac, nombre, modos[modo])
        else:
            pactl("set-card-profile", nombre, modos[modo])
        if modo == "llamada":
            if micro and "bluez" not in micro:
                MICRO.write_text(micro)
            for _ in range(20):                     # tarda un momento en aparecer
                suyo = next((x.split("\t")[1] for x in pactl("list", "sources", "short").splitlines()
                             if "bluez_input" in x and mac.replace(":", "_") in x.replace(":", "_")), None)
                if suyo:
                    pactl("set-default-source", suyo)
                    break
                time.sleep(.15)
        elif MICRO.exists():
            pactl("set-default-source", MICRO.read_text())
            MICRO.unlink()


def audifonos():
    """[(nombre, carga o None, direccion)] de los conectados."""
    try:
        todo = bus.call_sync(BLUEZ, "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, None,
                             Gio.DBusCallFlags.NO_AUTO_START, 2000, None).unpack()[0]
    except GLib.Error:
        return []
    r = []
    for x in todo.values():
        a = x.get(APARATO, {})
        if a.get("Connected") and a.get("Icon", "") in ("audio-headset", "audio-headphones"):
            r.append((a.get("Alias") or a.get("Name") or "Bluetooth", x.get(PILA, {}).get("Percentage"), a.get("Address", "")))
    return r


def salida(lista, de_pie=False, modo=""):
    if not lista:
        return {"text": "", "class": "", "tooltip": ""}
    cargas = [x[1] for x in lista if x[1] is not None]
    dibujo = ICONOS.get(modo, ICONOS["musica"])
    menos = min(cargas) if cargas else None
    texto = dibujo if menos is None else f"{dibujo}\n{menos}" if de_pie else f"{dibujo} {menos}%"
    ayuda = "\n".join(f"󰋋  {n}: {c} %" if c is not None else f"󰋋  {n}: " + tr("no dice su carga") for n, c, *_ in lista)
    if modo:
        ayuda += "\n" + con_iconos(*((tr("Modo música"), "󰝚") if modo == "musica" else (tr("Modo llamada: con micrófono"), "󰍬")))
    clase = modo if menos is None or menos > POCA else "poca" if menos > MUY_POCA else "muypoca"
    return {"text": texto, "class": clase, "tooltip": GLib.markup_escape_text(ayuda)}


def pintar():
    pendiente[0] = 0
    lista = audifonos()
    nuevo = json.dumps(salida(lista, Barras.de_pie(0), tarjeta(lista[0][2])[1] if lista else ""))
    if nuevo != antes[0]:
        antes[0] = nuevo
        print(nuevo, flush=True)
    return False


def cambio(*_):
    if not pendiente[0]:                # al conectar llegan muchos avisos seguidos
        pendiente[0] = GLib.timeout_add(300, pintar)


def salida_de(mac):
    """(salida de sonido, volumen, callado) de unos audifonos, o None si ahora no tienen."""
    try:
        todas = json.loads(pactl("-f", "json", "list", "sinks"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    s = next((x for x in todas if x["name"].startswith("bluez_output." + mac.replace(":", "_"))), None)
    return (s["name"], max(int(v["value_percent"].strip(" %")) for v in s["volume"].values()), s["mute"]) if s else None


def decir(modo, mac):
    """Dice el modo de ruido por los audifonos: ellos solo lo anuncian con su propio boton. Si el sonido sale por otro lado, calla."""
    s = salida_de(mac)
    if s and s[0] == pactl("get-default-sink").strip():
        voces = {"cancelar": tr("Cancelación de ruido"), "ambiente": tr("Sonido ambiente"), "normal": tr("Modo normal")}
        try:
            subprocess.run(["spd-say", "-C"], timeout=5)                # si aun decia el anterior
            subprocess.run(["spd-say", "-l", IDIOMA, voces[modo]], timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass


def oir_tarjetas(aviso, volumen=lambda: None):
    """Llama a aviso() cuando un aparato cambia de modo, y a volumen() cuando cambia el de alguna salida. Devuelve el proceso."""
    p = Gio.Subprocess.new(["setpriv", "--pdeathsig", "TERM", "pactl", "subscribe"], Gio.SubprocessFlags.STDOUT_PIPE)
    flujo = Gio.DataInputStream.new(p.get_stdout_pipe())

    def linea(f, res):
        try:
            t = f.read_line_finish_utf8(res)[0]
        except GLib.Error:
            return
        if t is None:
            return
        if " on card" in t:
            aviso()
        elif " on sink #" in t:
            volumen()
        f.read_line_async(GLib.PRIORITY_DEFAULT, None, linea)
    flujo.read_line_async(GLib.PRIORITY_DEFAULT, None, linea)
    return p


# ---------------- Sony: cancelacion de ruido ----------------
# Mensajes como los describe Gadgetbridge (codeberg.org/Freeyourgadget/Gadgetbridge), probados con los WH-1000XM5
SONY = "956c7b26-d49a-4ba8-b03f-b17d393cb6e2"
CANALES = Path.home() / ".cache/audifonos-sony.json"
AJUSTES = {0x00: tr("Apagado"), 0x10: tr("Brillante"), 0x11: tr("Animado"), 0x12: tr("Suave"), 0x13: tr("Relajado"), 0x14: tr("Vocal"),
           0x15: tr("Más agudos"), 0x16: tr("Más graves"), 0x17: tr("Voz"), 0xa0: "Manual", 0xa1: tr("Personal 1"), 0xa2: tr("Personal 2")}
MANUAL = 0xa0
BANDAS = (tr("Graves"), "400", "1k", "2.5k", "6.3k", "16k")         # cada una de -10 a 10
RUIDO = {"cancelar": (1, 0), "ambiente": (1, 1), "normal": (0, 0)}


def es_sony(mac):
    try:
        r = bus.call_sync(BLUEZ, "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None).unpack()[0]
    except GLib.Error:
        return False
    return any(x.get(APARATO, {}).get("Address") == mac and SONY in x[APARATO].get("UUIDs", []) for x in r.values())


class Sony:
    """Una conversacion con los audifonos. avisar(modo) llega desde otro hilo, tambien si se usa su boton."""

    def __init__(self, mac, avisar=lambda modo: None, avisar_ecua=lambda ajuste, bandas: None):
        self.avisar_ecua, self.ecua, self.uno = avisar_ecua, None, threading.Lock()         # ecua: (ajuste, bandas)
        self.mac, self.avisar, self.modo, self.resto = mac, avisar, None, [1, 20]      # resto: enfocar la voz y nivel del ambiente
        self.turno, self.buf, self.visto = 0, b"", threading.Event()
        self.recibido = threading.Event()
        self.s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        self.s.settimeout(6)
        self.s.connect((mac, self.canal()))
        self.s.settimeout(None)
        threading.Thread(target=self.oir, daemon=True).start()
        self.pedir(b"\x00\x00")
        self.pedir(b"\x66\x17")
        self.visto.wait(2)
        self.pedir(b"\x56\x00")

    def canal(self):
        try:
            guardados = json.loads(CANALES.read_text())
        except (OSError, ValueError):
            guardados = {}
        if self.mac not in guardados:
            t = subprocess.run(["sdptool", "browse", self.mac], capture_output=True, text=True, timeout=20).stdout
            m = re.search(SONY + r".*?Channel: (\d+)", t, re.S)
            if not m:
                raise OSError("sin canal de control")
            guardados[self.mac] = int(m[1])
            CANALES.write_text(json.dumps(guardados))
        return guardados[self.mac]

    def mandar(self, tipo, turno, datos=b""):
        m = bytes([tipo, turno]) + len(datos).to_bytes(4, "big") + datos
        m += bytes([sum(m) & 255])
        self.s.sendall(b"\x3e" + b"".join(bytes([0x3d, b & 0xef]) if b in (0x3c, 0x3d, 0x3e) else bytes([b]) for b in m) + b"\x3c")

    def pedir(self, datos):
        with self.uno:
            self.recibido.clear()
            self.mandar(0x0c, self.turno, datos)
            return self.recibido.wait(2)

    def oir(self):
        try:
            while True:
                d = self.s.recv(1024)
                if not d:
                    break
                self.buf += d
                while b"\x3c" in self.buf:
                    f, self.buf = self.buf.split(b"\x3c", 1)
                    self.entender(f[f.find(b"\x3e") + 1:])
        except OSError:
            pass
        self.avisar(None)

    def entender(self, f):
        m, i = bytearray(), 0
        while i < len(f):
            if f[i] == 0x3d and i + 1 < len(f):
                i += 1
                m.append(f[i] | 0x10)
            else:
                m.append(f[i])
            i += 1
        if len(m) < 7 or sum(m[:-1]) & 255 != m[-1]:
            return
        tipo, turno, datos = m[0], m[1], bytes(m[6:-1])
        if tipo == 1:                       # recibido
            self.turno = turno
            return self.recibido.set()
        self.mandar(1, 1 - turno)
        if len(datos) == 7 and datos[0] in (0x67, 0x69) and datos[1] == 0x17:
            self.resto = [datos[5], datos[6]]
            self.modo = "normal" if not datos[3] else "ambiente" if datos[4] else "cancelar"
            self.visto.set()
            self.avisar(self.modo)
        elif len(datos) == 10 and datos[0] in (0x57, 0x59) and datos[1] == 0 and datos[3] == 6:
            self.ecua = datos[2], [b - 10 for b in datos[4:]]
            self.avisar_ecua(*self.ecua)

    def ajustar(self, ajuste, bandas=None):
        """Ecualizador: uno de AJUSTES, o bandas propias, que se guardan en Manual sin tocar los personales."""
        if not self.ecua:
            return False
        if bandas:
            return self.pedir(bytes([0x58, 0, MANUAL, 6, *(max(-10, min(10, b)) + 10 for b in bandas)])) and self.pedir(b"\x56\x00")     # si ya estaba en Manual no avisan
        return self.pedir(bytes([0x58, 0, ajuste, 0]))

    def poner(self, modo):
        """Solo si antes contesto con un mensaje que conocemos."""
        if self.modo and self.pedir(bytes([0x68, 0x17, 1, *RUIDO[modo], *self.resto])):
            self.modo = modo
            self.avisar(modo)
            return True
        return False

    def cerrar(self):
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.s.close()


# ---------------- panel ----------------
def panel(suelto=False):
    """suelto: en una ventana corriente, para la vista previa."""
    os.environ["GDK_BACKEND"] = "wayland"
    import gi
    for lib, ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GtkLayerShell", "0.1")):
        gi.require_version(lib, ver)
    from gi.repository import Gdk, Gtk, GtkLayerShell as Layer, Pango
    CSS = b"""
    * { font-family: "JetBrainsMono Nerd Font"; font-size: 13px; text-shadow: none; box-shadow: none; }
    window { background: transparent; }
    .panel { background: linear-gradient(135deg, rgba(91,44,160,0.97), rgba(45,22,92,0.97)); border: 1px solid rgba(201,160,255,0.55);
             border-radius: 14px; padding: 14px; }
    .panel label { color: #fff; }
    .panel .titulo { font-size: 14px; font-weight: bold; }
    .panel .dim { color: #d9c8f7; font-size: 11px; }
    .panel .carga { font-size: 20px; font-weight: bold; }
    .panel button { background: rgba(255,255,255,0.07); border: 1px solid rgba(201,160,255,0.30); border-radius: 12px; padding: 10px 8px; }
    .panel button:hover { background: rgba(255,255,255,0.16); }
    .panel button.si { background: #c9a0ff; border-color: #c9a0ff; }
    .panel button.si label { color: #2d165c; }
    .panel button:disabled label { color: rgba(255,255,255,0.35); }
    .panel button.si:disabled label { color: #2d165c; }
    .panel .glifo { font-size: 26px; }
    .panel button.abajo { padding: 6px; }
    .panel button.ficha { padding: 5px 2px; border-radius: 9px; }
    .panel button.ficha label { font-size: 12px; }
    .panel scale.vertical { padding: 8px 6px; }
    .panel scale.vertical trough, .panel scale.vertical highlight { min-width: 6px; min-height: 0; }
    .panel button.mudo { padding: 2px 8px; background: transparent; border-color: transparent; }
    .panel button.mudo:hover { background: rgba(255,255,255,0.16); }
    .panel button.mudo label { font-size: 18px; }
    .panel scale { padding: 6px 4px; }
    .panel scale trough { background: rgba(255,255,255,0.18); border: none; border-radius: 6px; min-height: 6px; }
    .panel scale highlight { background: #c9a0ff; border: none; border-radius: 6px; min-height: 6px; }
    .panel scale slider { background: #fff; border: none; border-radius: 10px; min-width: 14px; min-height: 14px; margin: -5px; }
    .panel .callado scale highlight { background: rgba(255,255,255,0.35); }
    """

    def texto(t, *clases, x=0):
        w = Gtk.Label(label=t, xalign=x, ellipsize=Pango.EllipsizeMode.END)
        for c in clases:
            w.get_style_context().add_class(c)
        return w

    class Volumen(Gtk.Box):
        """El volumen de los audifonos, aunque el sonido salga por otro lado: arrastrar o rueda; el altavoz los calla."""

        def __init__(self, mac):
            super().__init__(spacing=6)
            self.mac, self.movido, self.manda, self.espera, self.leyendo = mac, 0, 0, 0, False
            self.mudo = Gtk.Button(label="󰕾", tooltip_text=tr("Silenciar"))
            self.mudo.get_style_context().add_class("mudo")
            self.mudo.connect("clicked", lambda *_: self.salida and pactl("set-sink-mute", self.salida, "toggle"))
            self.regla = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
            self.regla.set_draw_value(False)
            self.regla.set_round_digits(0)
            self.cifra = texto("", "dim", x=1)
            self.cifra.set_width_chars(5)
            self.leer()
            self.regla.connect("value-changed", self.mover)
            self.pack_start(self.mudo, False, False, 0)
            self.pack_start(self.regla, True, True, 0)
            self.pack_start(self.cifra, False, False, 0)

        def ocupado(self):
            return time.monotonic() - self.movido < .5

        def ver(self, n, callado):
            self.mudo.set_label("󰝟" if callado or not n else "󰕿󰖀󰕾"[min(n // 34, 2)])
            self.cifra.set_text(f"{n} %")
            (self.get_style_context().add_class if callado else self.get_style_context().remove_class)("callado")

        def luego(self):
            if not self.espera:
                self.espera = GLib.timeout_add(80, self.leer)

        def leer(self):
            if self.ocupado():                      # lo esta moviendo el raton: se mira cuando pare
                return bool(self.espera)
            self.espera = 0
            s = salida_de(self.mac)
            self.salida = s and s[0]
            self.set_sensitive(bool(s))
            if s:
                self.leyendo = True
                self.regla.set_value(min(s[1], 100))
                self.leyendo = False
                self.ver(*s[1:])
            return False

        def mover(self, regla):
            if self.leyendo or not self.salida:
                return
            self.movido = time.monotonic()
            self.ver(round(regla.get_value()), False)

            def ya():
                self.manda = 0
                pactl("set-sink-mute", self.salida, "0")
                pactl("set-sink-volume", self.salida, f"{round(regla.get_value())}%")
                return False
            if not self.manda:
                self.manda = GLib.timeout_add(50, ya)

    class Ecualizador(Gtk.Box):
        """El de los propios audifonos: sus ajustes y seis bandas. Mover una banda pasa a Manual."""

        def __init__(self, app):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.app, self.movido, self.manda, self.leyendo, self.ajuste = app, 0, 0, False, None
            self.cabeza = Gtk.Button()
            self.cabeza.get_style_context().add_class("abajo")
            f = Gtk.Box(spacing=8)
            self.nombre, self.flecha = texto("", "dim", x=1), texto("\U000f0140")
            f.pack_start(texto("\U000f066a  " + tr("Ecualizador")), False, False, 4)
            f.pack_end(self.flecha, False, False, 4)
            f.pack_end(self.nombre, True, True, 0)
            self.cabeza.add(f)
            self.cabeza.connect("clicked", lambda *_: self.abrir(not self.cuerpo.get_visible()))
            self.add(self.cabeza)
            self.cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            rejilla, self.fichas = Gtk.Grid(column_spacing=6, row_spacing=6, column_homogeneous=True), {}
            for i, (codigo, nombre) in enumerate(AJUSTES.items()):
                b = self.fichas[codigo] = Gtk.Button()
                b.add(texto(nombre, x=.5))
                b.get_style_context().add_class("ficha")
                b.connect("clicked", lambda _b, c=codigo: self.enviar(c))
                rejilla.attach(b, i % 3, i // 3, 1, 1)
            self.cuerpo.add(rejilla)
            reglas, self.reglas, self.cifras = Gtk.Box(homogeneous=True), [], []
            for nombre in BANDAS:
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                r = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL, -10, 10, 1)
                r.set_draw_value(False)
                r.set_round_digits(0)
                r.set_inverted(True)
                r.set_size_request(-1, 110)
                r.connect("value-changed", self.mover)
                c = texto("0", x=.5)
                for w in (c, r, texto(nombre, "dim", x=.5)):
                    col.add(w)
                self.reglas.append(r)
                self.cifras.append(c)
                reglas.add(col)
            self.cuerpo.add(reglas)
            self.add(self.cuerpo)
            self.show_all()
            self.abrir(False)

        def abrir(self, si):
            self.cuerpo.set_visible(si)
            self.flecha.set_text("\U000f0143" if si else "\U000f0140")

        def ocupado(self):
            return time.monotonic() - self.movido < .8

        def marcar(self, ajuste):
            self.ajuste = ajuste
            self.nombre.set_text(AJUSTES.get(ajuste, ""))
            for c, b in self.fichas.items():
                (b.get_style_context().add_class if c == ajuste else b.get_style_context().remove_class)("si")

        def poner(self, ajuste, bandas):
            """Lo que dicen los audifonos, tambien si se cambia desde el telefono."""
            if not self.ocupado():
                self.marcar(ajuste)
                self.leyendo = True
                for r, n in zip(self.reglas, bandas):
                    r.set_value(n)
                self.leyendo = False
                self.cifrar()
            return False

        def cifrar(self):
            for r, c in zip(self.reglas, self.cifras):
                n = round(r.get_value())
                c.set_text(f"{n:+d}" if n else "0")

        def enviar(self, ajuste, bandas=None):
            s = self.app.sony
            if s:
                threading.Thread(target=self.mandar, args=(s, ajuste, bandas), daemon=True).start()

        def mandar(self, s, *que):
            try:
                s.ajustar(*que)
            except OSError:
                pass

        def mover(self, _r):
            if self.leyendo:
                return
            self.movido = time.monotonic()
            self.marcar(MANUAL)
            self.cifrar()

            def ya():
                self.manda = 0
                self.enviar(MANUAL, [round(r.get_value()) for r in self.reglas])
                return False
            if not self.manda:
                self.manda = GLib.timeout_add(150, ya)

    class App(Gtk.Application):
        caja = oir = sony = pintado = None
        con_ecua = False
        volviendo = False                       # se estan reconectando para volver a musica
        volumenes = {}
        espera, ruido = 0, ""                   # ruido: el modo, "" mientras contestan o None si no contestan

        def do_activate(self):
            if self.caja:
                return self.quit()
            css = Gtk.CssProvider()
            css.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
            self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.caja.get_style_context().add_class("panel")
            self.caja.set_size_request(350, -1)
            self.de_sony = None
            self.ecua = Ecualizador(self)
            self.pintar()
            self.oir = oir_tarjetas(self.luego, lambda: [v.luego() for v in self.volumenes.values()])
            bus.signal_subscribe(BLUEZ, "org.freedesktop.DBus.Properties", "PropertiesChanged", None, None, Gio.DBusSignalFlags.NONE,
                                 lambda _b, _q, _r, _i, _s, d: d.unpack()[0] in (APARATO, PILA) and self.luego())
            self.ventanas()
            mac = next((x[2] for x in audifonos() if es_sony(x[2])), None)
            self.de_sony = mac
            self.pintar()
            if mac:
                threading.Thread(target=self.hablar, args=(mac,), daemon=True).start()

        def hablar(self, mac):
            def avisar(modo):
                GLib.idle_add(self.oi_ruido, modo)
            try:
                self.sony = Sony(mac, avisar, lambda *e: GLib.idle_add(self.oi_ecua, *e))
                if not self.sony.modo:
                    avisar(None)
            except (OSError, subprocess.SubprocessError):
                avisar(None)

        def cambiar(self, modo, antes):
            if modo == antes or self.volviendo:
                return
            p = subprocess.Popen([os.path.abspath(__file__), modo], start_new_session=True)       # sigue aunque se cierre el panel
            if modo == "musica" and self.de_sony:
                self.volviendo = True
                if self.sony:
                    self.sony.cerrar()
                self.pintar()
                threading.Thread(target=lambda: (p.wait(), GLib.idle_add(self.volvieron)), daemon=True).start()

        def volvieron(self):
            self.volviendo, self.sony, self.ruido = False, None, ""
            self.pintar()
            if self.de_sony:
                threading.Thread(target=self.hablar, args=(self.de_sony,), daemon=True).start()
            return False

        def ponlo(self, modo):
            if self.sony.poner(modo):
                decir(modo, self.sony.mac)

        def oi_ecua(self, *e):
            self.ecua.poner(*e)
            if not self.con_ecua:
                self.con_ecua = True
                self.pintar()
            return False

        def oi_ruido(self, modo):
            if modo != self.ruido and not self.volviendo:
                self.ruido = modo
                self.pintar()
            return False

        def opcion(self, glifo, titulo, detalle, puesta, activa, accion):
            b = Gtk.Button(sensitive=activa)
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            for t, k in ((glifo, "glifo"), (titulo, "titulo"), (detalle, "dim")):
                c.add(texto(t, k, x=.5))
            b.add(c)
            if puesta:
                b.get_style_context().add_class("si")
            b.connect("clicked", lambda *_: accion())
            return b

        def luego(self):
            if not self.espera:
                self.espera = GLib.timeout_add(200, self.pintar)

        def pintar(self):
            if any(v.ocupado() for v in (self.ecua, *self.volumenes.values())):        # no quitarle la regla de la mano
                self.espera = self.espera or GLib.timeout_add(200, self.pintar)
                return True
            self.espera = 0
            lista = audifonos()
            tarjetas = {x[2]: tarjeta(x[2]) for x in lista}
            estado = repr(self.volviendo or (lista, tarjetas, self.ruido, self.de_sony, self.con_ecua))
            if estado == self.pintado:
                return False
            self.pintado = estado
            if self.ecua.get_parent():              # se conserva, abierto o cerrado
                self.caja.remove(self.ecua)
            for h in self.caja.get_children():
                h.destroy()
            self.volumenes = {}
            if self.volviendo:
                self.caja.add(texto("󰋋  " + tr("Volviendo a Música…"), "titulo"))
                self.caja.add(texto(tr("Se reconectan solos en unos segundos"), "dim"))
                self.caja.show_all()
                return False
            if not lista:
                self.caja.add(texto(tr("No hay audífonos conectados"), "dim"))
            for nombre, carga, mac in lista:
                _, modo, calidad, modos = tarjetas[mac]
                f = Gtk.Box(spacing=12)
                f.pack_start(texto(ICONOS.get(modo, ICONOS["musica"]), "glifo"), False, False, 0)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
                col.add(texto(nombre, "titulo"))
                col.add(texto(tr("Calidad: {}").format(calidad) if calidad else tr("Sin sonido por ahora"), "dim"))
                f.pack_start(col, True, True, 0)
                if carga is not None:
                    f.pack_end(texto(f"{carga} %", "carga"), False, False, 0)
                self.caja.add(f)
                self.volumenes[mac] = Volumen(mac)
                self.caja.add(self.volumenes[mac])
                dos = Gtk.Box(spacing=10, homogeneous=True)
                for clave, titulo, detalle in (("musica", tr("Música"), tr("Suena mejor")), ("llamada", tr("Llamada"), tr("Con micrófono"))):
                    dos.pack_start(self.opcion(ICONOS[clave], titulo, detalle, clave == modo, clave in modos,
                                               lambda k=clave, m=modo: self.cambiar(k, m)), True, True, 0)
                self.caja.add(dos)
                if mac == self.de_sony:
                    self.caja.add(texto(tr("Ruido de alrededor") if self.ruido else tr("Preguntando a los audífonos…") if self.ruido == "" else
                                        tr("No contestan: cierra la app de Sony"), "dim"))
                    tres = Gtk.Box(spacing=10, homogeneous=True)
                    for clave, glifo, titulo, detalle in (("cancelar", "\U000f0a45", tr("Cancelar"), tr("Silencio")), ("ambiente", "\U000f07c5", tr("Ambiente"), tr("Oyes todo")),
                                                          ("normal", "\U000f10d3", tr("Normal"), tr("Apagado"))):
                        tres.pack_start(self.opcion(glifo, titulo, detalle, clave == self.ruido, bool(self.ruido),
                                                    lambda k=clave: threading.Thread(target=self.ponlo, args=(k,), daemon=True).start()), True, True, 0)
                    self.caja.add(tres)
                    if self.con_ecua and self.ruido:
                        self.caja.add(self.ecua)
            abierto = self.ecua.cuerpo.get_visible()
            b = Gtk.Button(label="󰂯  Bluetooth")
            b.get_style_context().add_class("abajo")
            b.connect("clicked", lambda *_: (subprocess.Popen([os.path.expanduser("~/.local/share/bluetooth-panel/panel.py")], start_new_session=True), self.quit()))
            self.caja.add(b)
            self.caja.show_all()
            self.ecua.abrir(abierto)
            return False

        def ventanas(self):
            """Una capa transparente por pantalla: pulsar fuera lo cierra."""
            if suelto:
                return suelto(self, Gtk, Gdk)
            mon = Barras.raton()[0]
            marco = Gtk.EventBox()
            marco.connect("button-press-event", lambda *_: True)
            marco.add(self.caja)
            Barras.colocar(marco, 0)
            pantalla = Gdk.Display.get_default()
            principal = pantalla.get_monitor_at_point(mon["x"] + 1, mon["y"] + 1)
            for m in (pantalla.get_monitor(i) for i in range(pantalla.get_n_monitors())):
                v = Gtk.ApplicationWindow(application=self, title=tr("Audífonos"))
                v.set_app_paintable(True)
                v.set_visual(v.get_screen().get_rgba_visual() or v.get_visual())
                Layer.init_for_window(v)
                Layer.set_namespace(v, "audifonos-panel")
                Layer.set_layer(v, Layer.Layer.OVERLAY)
                Layer.set_monitor(v, m)
                for lado in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                    Layer.set_anchor(v, lado, True)
                v.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
                v.connect("button-press-event", lambda *_: self.quit())
                v.connect("key-press-event", lambda _v, e: e.keyval == Gdk.KEY_Escape and (self.quit() or True))
                if m == principal:
                    Layer.set_keyboard_mode(v, Layer.KeyboardMode.EXCLUSIVE)
                    v.add(marco)
                v.show_all()

        def do_shutdown(self):
            if self.oir:
                self.oir.force_exit()
            if self.sony:
                self.sony.cerrar()
            Gtk.Application.do_shutdown(self)

    App(application_id="local.AudifonosVista" if suelto else "local.AudifonosPanel").run()


if __name__ == "__main__" and sys.argv[1:]:
    if sys.argv[1] == "panel":
        panel()
    elif sys.argv[1] in ICONOS:
        poner(sys.argv[1])
    elif sys.argv[1] in RUIDO:
        for _, _, mac in audifonos():
            if es_sony(mac):
                s = Sony(mac)
                print("listo" if s.poner(sys.argv[1]) else "no contestan")
                s.cerrar()
    else:
        sys.exit(__doc__)
elif __name__ == "__main__":
    bucle = GLib.MainLoop()
    oyente = oir_tarjetas(cambio)
    bus.signal_subscribe(BLUEZ, "org.freedesktop.DBus.Properties", "PropertiesChanged", None, None, Gio.DBusSignalFlags.NONE,
                         lambda _b, _q, _r, _i, _s, d: d.unpack()[0] in (APARATO, PILA) and cambio())
    for s in ("InterfacesAdded", "InterfacesRemoved"):
        bus.signal_subscribe(BLUEZ, "org.freedesktop.DBus.ObjectManager", s, None, None, Gio.DBusSignalFlags.NONE, cambio)
    pintar()
    GLib.io_add_watch(sys.stdout.fileno(), GLib.IOCondition.ERR | GLib.IOCondition.HUP, lambda *_: bucle.quit())      # waybar se cerro
    bucle.run()
