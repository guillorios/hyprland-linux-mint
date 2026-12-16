#!/usr/bin/python3
"""Escritorio para Hyprland: iconos sobre el fondo y barra lateral deslizante.

- Iconos: computador, carpeta personal, papelera, Google Drive, discos y todo
  lo que haya en la carpeta del escritorio. Doble clic abre.
  Sistema arriba a la izquierda, discos abajo a la izquierda y la carpeta
  del escritorio abajo a la derecha. Se pueden arrastrar (el sitio se guarda en
  ~/.config/escritorio/posiciones.json), soltar archivos encima, y con clic
  derecho en el fondo crear carpetas o pegar.
- Barra: se asoma al llevar el raton al borde izquierdo. Las aplicaciones se
  guardan en ~/.config/escritorio/barra.json ("+" agrega, clic derecho ordena o quita).

Ambos van en la pantalla de mas a la izquierda.
"""
import json, math, os, subprocess, sys, urllib.parse
os.environ["GDK_BACKEND"] = "wayland"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, Gio, GLib, Pango, GtkLayerShell as LS
import Aplicaciones
import Barras
from Traduccion import tr

ARCHIVOS = "nemo"
CONFIG = os.path.expanduser("~/.config/escritorio/barra.json")
POSICIONES = os.path.expanduser("~/.config/escritorio/posiciones.json")
ESCRITORIO = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
CELDA_W, CELDA_H, MARGEN = 88, 78, 14
ICONO = 36
ICONO_BARRA = 24
LUPA, ALCANCE = 29, 2.0          # tamaño del icono bajo el raton, y a cuantos iconos llega el efecto

CSS = b"""
window, layout { background: transparent; }
.barra { background: rgba(34,36,54,.90); border-radius: 0 14px 14px 0;
         border: 1px solid rgba(255,255,255,.12); border-left: none; padding: 6px 3px; }
.barra button { background: transparent; border: none; box-shadow: none; padding: 0; min-width: 34px; min-height: 34px; border-radius: 8px; }
.barra button:hover { background: rgba(255,255,255,.16); }
.barra separator { background: rgba(255,255,255,.18); margin: 5px 6px; }
.tirador { background: rgba(125,166,255,.55); border-radius: 0 3px 3px 0; }
.icono { border-radius: 8px; padding: 5px 2px; border: 1px solid transparent; }
.icono:hover { background: rgba(255,255,255,.10); }
.icono.sel { background: rgba(125,166,255,.35); border-color: rgba(125,166,255,.7); }
.icono label { color: white; font-family: Ubuntu; font-size: 9pt;
               text-shadow: 0 1px 2px black, 0 0 4px black; }
.desmontado { opacity: .55; }
"""


def correr(*cmd):
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def avisar(titulo, texto=""):
    correr("notify-send", "-a", tr("Escritorio"), "-i", "user-desktop", titulo, texto)


def abrir_carpeta(uri):
    correr(ARCHIVOS, uri)


def icono(nombre, tam):
    """nombre: Gio.Icon o nombre de icono del tema."""
    img = Gtk.Image()
    if isinstance(nombre, str):
        nombre = Gio.ThemedIcon.new(nombre)
    img.set_from_gicon(nombre or Gio.ThemedIcon.new("application-x-executable"), Gtk.IconSize.DIALOG)
    img.set_pixel_size(tam)
    return img


def menu(evento, opciones, al_cerrar=None):
    m = Gtk.Menu()
    for op in opciones:
        if op is None:
            it = Gtk.SeparatorMenuItem()
        else:
            it = Gtk.MenuItem(label=op[0])
            it.connect("activate", lambda _i, f=op[1]: f())
        m.append(it)
    if al_cerrar:
        m.connect("deactivate", lambda _m: al_cerrar())
    m.show_all()
    menu.actual = m             # evita que se libere mientras esta abierto
    m.popup_at_pointer(evento)


def confirmar(texto, detalle, boton):
    d = Gtk.MessageDialog(message_type=Gtk.MessageType.WARNING, text=texto, secondary_text=detalle)
    d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
    d.add_button(boton, Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.CANCEL)
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.OK


def pedir_nombre(titulo, inicial, boton):
    """Ventanita para escribir un nombre; None si se cancela o no sirve."""
    d = Gtk.Dialog(title=titulo, resizable=False)
    d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
    d.add_button(boton, Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    e = Gtk.Entry(text=inicial, activates_default=True, width_chars=34, margin=12)
    d.get_content_area().add(e)
    d.show_all()
    e.grab_focus()
    r, n = d.run(), e.get_text().strip()
    d.destroy()
    if r != Gtk.ResponseType.OK or not n:
        return None
    if "/" in n or n.startswith(".") or n.endswith("~"):
        avisar(tr("Ese nombre no se puede usar"), tr("No puede llevar / ni empezar por punto ni terminar en ~"))
        return None
    return n


# ---------------- Archivos ----------------
def nombre_libre(nombre):
    """Ruta en el escritorio que no exista: 'a.txt' -> 'a (2).txt'"""
    base, ext = os.path.splitext(nombre)
    ruta, i = os.path.join(ESCRITORIO, nombre), 2
    while os.path.lexists(ruta):
        ruta, i = os.path.join(ESCRITORIO, f"{base} ({i}){ext}"), i + 1
    return ruta


def traer(uris, modo, colocar=None):
    """Trae archivos al escritorio sin sobrescribir nunca.
    modo: 'copiar', 'mover' o 'auto' (mueve en el mismo disco, copia desde otro)."""
    for uri in uris:
        f = Gio.File.new_for_uri(uri)
        origen = f.get_path()
        if not origen or not os.path.lexists(origen):
            avisar(tr("No se pudo traer ese archivo"), urllib.parse.unquote(uri))
            continue
        origen = os.path.normpath(origen)
        if (ESCRITORIO + "/").startswith(origen.rstrip("/") + "/"):
            avisar(tr("Esa carpeta contiene el escritorio"), tr("No se puede poner dentro de sí misma."))
            continue
        en_casa = os.path.dirname(origen) == os.path.normpath(ESCRITORIO)
        if en_casa and modo != "copiar":
            if colocar:
                colocar("esc:" + os.path.basename(origen))
            continue
        try:        # en Google Drive el nombre real no es el de la ruta
            nombre = f.query_info("standard::display-name", 0, None).get_display_name().replace("/", "-")
        except GLib.Error:
            nombre = os.path.basename(origen)
        destino = nombre_libre(nombre)
        mover = modo == "mover" or (modo == "auto" and os.lstat(origen).st_dev == os.stat(ESCRITORIO).st_dev)
        cmd = ["mv", "-nT"] if mover else ["cp", "-rT", "--preserve=mode,timestamps"]
        if colocar:
            colocar("esc:" + os.path.basename(destino))

        def fin(p, res, n=nombre, m=mover):
            try:
                p.wait_check_finish(res)
                avisar((tr("{}: movido al escritorio") if m else tr("{}: copiado al escritorio")).format(n))
            except GLib.Error as e:
                avisar((tr("No se pudo mover {} completo") if m else tr("No se pudo copiar {} completo")).format(n), e.message)
        Gio.Subprocess.new(cmd + ["--", origen, destino], 0).wait_check_async(None, fin)


def pegar():
    """Pega lo copiado o cortado en el gestor de archivos."""
    def leer(tipo):
        try:
            r = subprocess.run(["wl-paste", "-n", "-t", tipo], capture_output=True, text=True, timeout=3)
            return r.stdout.splitlines() if r.returncode == 0 else []
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return []
    datos = leer("x-special/gnome-copied-files")
    cortar = datos[:1] == ["cut"]
    uris = [u for u in datos or leer("text/uri-list") if "://" in u]
    if not uris:
        avisar(tr("No hay archivos para pegar"), tr("Primero cópialos en el gestor de archivos."))
        return
    traer(uris, "mover" if cortar else "copiar")
    if cortar:
        correr("wl-copy", "--clear")


# ---------------- Lugares ----------------
class Lugar:
    clave = uri = None      # clave: para recordar su sitio; uri: si es un archivo

    def __init__(self, nombre, icono, abrir, opciones=(), atenuado=False):
        self.nombre, self.icono, self.abrir = nombre, icono, abrir
        self.opciones, self.atenuado = list(opciones), atenuado


volumenes = Gio.VolumeMonitor.get()
papelera = Gio.File.new_for_uri("trash:///")


def papelera_llena():
    try:
        info = papelera.query_info("trash::item-count", 0, None)
        return info.get_attribute_uint32("trash::item-count") > 0
    except GLib.Error:
        return False


def vaciar_papelera():
    if confirmar(tr("¿Vaciar la papelera?"), tr("Los archivos se borrarán para siempre."), tr("Vaciar")):
        correr("gio", "trash", "--empty")


def montar_y_abrir(vol):
    def listo(v, res):
        try:
            v.mount_finish(res)
        except GLib.Error as e:
            if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.ALREADY_MOUNTED):
                avisar(tr("No se pudo montar {}").format(v.get_name()), e.message)
                return
        raiz = v.get_mount().get_root() if v.get_mount() else v.get_activation_root()
        if raiz:
            abrir_carpeta(raiz.get_uri())
    if vol.get_mount():
        abrir_carpeta(vol.get_mount().get_root().get_uri())
    else:
        vol.mount(0, Gio.MountOperation(), None, listo)


def desmontar(m):
    nombre = m.get_name()

    def listo(x, res, fin):
        try:
            fin(x, res)
            avisar(tr("{}: ya se puede retirar").format(nombre))
        except GLib.Error as e:
            avisar(tr("No se pudo desmontar {}").format(nombre), e.message)
    if m.can_eject():
        m.eject_with_operation(0, Gio.MountOperation(), None,
                               lambda x, r: listo(x, r, Gio.Mount.eject_with_operation_finish))
    else:
        m.unmount_with_operation(0, Gio.MountOperation(), None,
                                 lambda x, r: listo(x, r, Gio.Mount.unmount_with_operation_finish))


def con_clave(prefijo, lista):
    for l in lista:
        l.clave = prefijo + l.nombre
    return lista


def es_drive(v):
    raiz = v.get_activation_root()
    return raiz is not None and raiz.get_uri_scheme() == "google-drive"


def lugares_fijos():
    r = [
        Lugar(tr("Computador"), "computer", lambda: abrir_carpeta("computer:///")),
        Lugar(tr("Carpeta personal"), "user-home", lambda: abrir_carpeta(GLib.get_home_dir())),
        Lugar(tr("Papelera"), "user-trash-full" if papelera_llena() else "user-trash",
              lambda: abrir_carpeta("trash:///"), [(tr("Vaciar papelera…"), vaciar_papelera)]),
    ]
    for v in volumenes.get_volumes():
        if es_drive(v):
            r.append(Lugar("Google Drive", "google-drive", lambda v=v: montar_y_abrir(v)))
    return con_clave("sis:", r)


def discos():
    r, vistos = [], set()
    for m in volumenes.get_mounts():
        raiz = m.get_root()
        if m.is_shadowed() or raiz.get_uri_scheme() == "google-drive" or raiz.get_uri() in vistos:
            continue
        vistos.add(raiz.get_uri())
        ops = [(tr("Desmontar"), lambda m=m: desmontar(m))] if m.can_unmount() or m.can_eject() else []
        r.append(Lugar(m.get_name(), m.get_icon(), lambda u=raiz.get_uri(): abrir_carpeta(u), ops))
    for v in volumenes.get_volumes():
        if v.get_mount() is None and not es_drive(v):
            r.append(Lugar(v.get_name(), v.get_icon(), lambda v=v: montar_y_abrir(v), atenuado=True))
    return con_clave("disco:", r)


def contenido_escritorio(al_renombrar):
    dirs, otros = [], []
    for n in sorted(os.listdir(ESCRITORIO), key=str.lower):
        ruta = os.path.join(ESCRITORIO, n)
        if n.startswith(".") or n.endswith("~"):
            continue
        f = Gio.File.new_for_path(ruta)
        tirar = (tr("Mover a la papelera"), lambda f=f: correr("gio", "trash", f.get_path()))
        nombrar = (tr("Cambiar nombre…"), lambda n=n: renombrar(n, al_renombrar))

        def nuevo(lista, *a, n=n, f=f):
            l = Lugar(*a)
            l.clave, l.uri = "esc:" + n, f.get_uri()
            lista.append(l)
        if os.path.isdir(ruta):
            term = (tr("Abrir terminal aquí"), lambda p=ruta: correr("kitty", "--directory", p))
            nuevo(dirs, n, "folder", lambda p=ruta: abrir_carpeta(p), [term, nombrar, None, tirar])
            continue
        app = None
        if n.endswith(".desktop"):
            try:
                app = Gio.DesktopAppInfo.new_from_filename(ruta)
            except TypeError:
                pass
        if app:
            nuevo(otros, n[:-len(".desktop")], app.get_icon(), lambda a=app: a.launch([], None), [tirar])
        else:
            try:
                ic = f.query_info("standard::icon", 0, None).get_icon()
            except GLib.Error:
                continue
            nuevo(otros, n, ic, lambda p=ruta: correr("xdg-open", p), [nombrar, None, tirar])
    return dirs + otros


def renombrar(nombre, al_cambiar):
    n = pedir_nombre(tr("Cambiar nombre"), nombre, tr("Cambiar"))
    if not n or n == nombre:
        return
    destino = os.path.join(ESCRITORIO, n)
    if os.path.lexists(destino):
        avisar(tr("Ya existe algo con ese nombre"), n)
        return
    try:
        os.rename(os.path.join(ESCRITORIO, nombre), destino)
        al_cambiar("esc:" + nombre, "esc:" + n)
    except OSError as e:
        avisar(tr("No se pudo cambiar el nombre"), e.strerror)


def leer_posiciones():
    try:
        with open(POSICIONES) as f:
            return {k: (int(c), int(r)) for k, (c, r) in json.load(f).items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def repartir(grupos, guardadas, cols, filas):
    """[(Lugar, (col, fila))]: primero los que tienen sitio guardado; el resto, en la
    esquina de su grupo. Si la celda esta ocupada, la libre mas cercana."""
    libres = {(c, f) for c in range(cols) for f in range(filas)}
    puestos, resto = [], []

    def poner(l, c, f):
        celda = min(libres, key=lambda p: ((p[0] - c) ** 2 + (p[1] - f) ** 2, p), default=(cols - 1, filas - 1))
        libres.discard(celda)
        puestos.append((l, celda))
    for esquina, lista in grupos:
        n = len(lista)
        ancho = max(3 if esquina == "der" else 1, -(-n // max(1, filas // 2)))
        alto = -(-n // ancho)
        for i, l in enumerate(lista):
            c, f = i % ancho, i // ancho
            if esquina != "sis":
                f += filas - alto
            if esquina == "der":
                c += cols - ancho
            if l.clave in guardadas:
                poner(l, *guardadas[l.clave])
            else:
                resto.append((l, c, f))
    for x in resto:
        poner(*x)
    return puestos


# ---------------- Iconos del escritorio ----------------
INTERNO, URIS = 1, 2
DESTINO_INTERNO = Gtk.TargetEntry.new("application/x-escritorio-icono", Gtk.TargetFlags.SAME_APP, INTERNO)
DESTINO_APP = Gtk.TargetEntry.new("application/x-escritorio-app", Gtk.TargetFlags.SAME_APP, 2)     # ordenar la barra lateral
DESTINO_URIS = Gtk.TargetEntry.new("text/uri-list", 0, URIS)
ACCIONES = Gdk.DragAction.MOVE | Gdk.DragAction.COPY


class Iconos(Gtk.Window):
    """Ocupa toda la pantalla, entre el fondo y las ventanas."""
    def __init__(self, monitor):
        super().__init__()
        preparar(self, monitor, "escritorio", LS.Layer.BOTTOM)
        for borde in (LS.Edge.LEFT, LS.Edge.TOP, LS.Edge.RIGHT, LS.Edge.BOTTOM):
            LS.set_anchor(self, borde, True)
            LS.set_margin(self, borde, MARGEN)
        self.sel = self.arrastrado = None
        self.pendiente = 0
        self.medida = None
        self.guardadas = leer_posiciones()
        self.puestos = []
        self.lienzo = Gtk.Layout()
        self.lienzo.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.lienzo.connect("button-press-event", self.clic_fondo)
        self.lienzo.connect("size-allocate", self.medir)
        self.lienzo.drag_dest_set(Gtk.DestDefaults.MOTION, [DESTINO_INTERNO, DESTINO_URIS], ACCIONES)
        self.lienzo.connect("drag-drop", self.soltar)
        self.lienzo.connect("drag-data-received", self.recibir)
        self.add(self.lienzo)
        self.vigias = []
        for f in (Gio.File.new_for_path(ESCRITORIO), papelera):
            try:
                v = f.monitor_directory(0, None)
                v.connect("changed", lambda *_: self.pronto())
                self.vigias.append(v)
            except GLib.Error:
                pass
        for s in ("mount-added", "mount-removed", "mount-changed", "volume-added", "volume-removed"):
            volumenes.connect(s, lambda *_: self.pronto())

    def medir(self, _w, a):
        if self.medida != (a.width, a.height):
            self.medida = (a.width, a.height)
            self.pronto(50)

    def pronto(self, ms=400):
        if not self.pendiente:
            self.pendiente = GLib.timeout_add(ms, self.llenar)

    def llenar(self):
        if self.arrastrado:
            return True         # no redibujar a mitad de un arrastre; se reintenta
        self.pendiente = 0
        self.sel = None
        if not self.medida:
            return False
        for h in self.lienzo.get_children():
            h.destroy()
        w, h = self.medida
        self.cols, self.filas = max(1, w // CELDA_W), max(1, h // CELDA_H)
        self.paso = ((w - CELDA_W) / max(1, self.cols - 1), (h - CELDA_H) / max(1, self.filas - 1))
        self.puestos = repartir([("sis", lugares_fijos()), ("izq", discos()),
                                 ("der", contenido_escritorio(self.renombrado))],
                                self.guardadas, self.cols, self.filas)
        for l, (c, f) in self.puestos:
            self.lienzo.put(self.celda(l), round(c * self.paso[0]), round(f * self.paso[1]))
        self.lienzo.show_all()
        return False

    def celda(self, lugar):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        caja.get_style_context().add_class("icono")
        if lugar.atenuado:
            caja.get_style_context().add_class("desmontado")
        caja.pack_start(icono(lugar.icono, ICONO), False, False, 0)
        t = Gtk.Label(label=lugar.nombre, justify=Gtk.Justification.CENTER, wrap=True, lines=2,
                      wrap_mode=Pango.WrapMode.WORD_CHAR, ellipsize=Pango.EllipsizeMode.END,
                      max_width_chars=12)
        caja.pack_start(t, False, False, 0)
        ev = Gtk.EventBox(tooltip_text=lugar.nombre)
        ev.set_size_request(CELDA_W, CELDA_H)
        ev.add(caja)
        # El arrastre va antes que clic(), que corta el evento
        ev.drag_source_set(Gdk.ModifierType.BUTTON1_MASK,
                           [DESTINO_INTERNO] + ([DESTINO_URIS] if lugar.uri else []), ACCIONES)
        ev.connect("drag-begin", self.empezar, lugar)
        ev.connect("drag-data-get", self.entregar, lugar)
        ev.connect("drag-end", self.terminar)
        ev.connect("button-press-event", self.clic, lugar, caja)
        return ev

    # --- posiciones ---
    def guardar(self):
        os.makedirs(os.path.dirname(POSICIONES), exist_ok=True)
        with open(POSICIONES + ".tmp", "w") as f:
            json.dump(self.guardadas, f, indent=1, ensure_ascii=False)
        os.replace(POSICIONES + ".tmp", POSICIONES)

    def colocar(self, clave, x, y):
        """Pone un icono en la celda de ese punto; los demas quedan fijos donde estan."""
        self.guardadas.update({l.clave: p for l, p in self.puestos})
        c = min(self.cols - 1, max(0, round((x - CELDA_W / 2) / (self.paso[0] or 1))))
        f = min(self.filas - 1, max(0, round((y - CELDA_H / 2) / (self.paso[1] or 1))))
        ocupadas = {p for l, p in self.puestos if l.clave != clave}
        libres = [(i, j) for i in range(self.cols) for j in range(self.filas) if (i, j) not in ocupadas]
        if libres:
            celda = min(libres, key=lambda p: ((p[0] - c) ** 2 + (p[1] - f) ** 2, p))
            self.guardadas[clave] = celda
            self.puestos = [(l, celda if l.clave == clave else p) for l, p in self.puestos]
        self.guardar()
        self.pronto(50)

    def renombrado(self, vieja, nueva):
        if vieja in self.guardadas:
            self.guardadas[nueva] = self.guardadas.pop(vieja)
            self.guardar()
        self.pronto()

    def ordenar(self):
        self.guardadas = {}
        self.guardar()
        self.pronto(50)

    # --- arrastrar y soltar ---
    def empezar(self, _w, ctx, lugar):
        self.arrastrado = lugar.clave
        ic = Gio.ThemedIcon.new(lugar.icono) if isinstance(lugar.icono, str) else lugar.icono
        if ic:
            Gtk.drag_set_icon_gicon(ctx, ic, 16, 16)

    def entregar(self, _w, _ctx, datos, info, _t, lugar):
        if info == URIS and lugar.uri:
            datos.set_uris([lugar.uri])
        else:
            datos.set(datos.get_target(), 8, lugar.clave.encode())

    def terminar(self, *_):
        self.arrastrado = None

    def soltar(self, w, ctx, _x, _y, t):
        tipo = w.drag_dest_find_target(ctx, None)
        if not tipo or tipo.name() == "NONE":
            return False
        w.drag_get_data(ctx, tipo, t)
        return True

    def recibir(self, _w, ctx, x, y, datos, info, t):
        if info == INTERNO:
            crudo = datos.get_data()
            if crudo:
                self.colocar(bytes(crudo).decode(), x, y)
        else:
            traer(datos.get_uris(), "auto", lambda clave: self.colocar_nuevo(clave, x, y))
        ctx.finish(True, False, t)

    def colocar_nuevo(self, clave, x, y):
        self.colocar(clave, x, y)
        # Reserva la celda para que el siguiente archivo no caiga en la misma
        if clave in self.guardadas and all(l.clave != clave for l, _ in self.puestos):
            l = Lugar("", None, None)
            l.clave = clave
            self.puestos.append((l, self.guardadas[clave]))

    # --- clics ---
    def nueva_carpeta(self, x, y):
        n = pedir_nombre(tr("Nueva carpeta"), tr("Nueva carpeta"), tr("Crear"))
        if not n:
            return
        ruta = nombre_libre(n)
        try:
            os.mkdir(ruta)
        except OSError as e:
            avisar(tr("No se pudo crear la carpeta"), e.strerror)
            return
        self.colocar_nuevo("esc:" + os.path.basename(ruta), x, y)

    def marcar(self, caja):
        if self.sel:
            self.sel.get_style_context().remove_class("sel")
        self.sel = caja
        if caja:
            caja.get_style_context().add_class("sel")

    def clic_fondo(self, _w, e):
        self.marcar(None)
        if e.type == Gdk.EventType.BUTTON_PRESS and e.button == 3:
            x, y = e.x, e.y
            menu(e, [(tr("Nueva carpeta…"), lambda: self.nueva_carpeta(x, y)),
                     (tr("Pegar"), pegar),
                     None,
                     (tr("Abrir carpeta del escritorio"), lambda: abrir_carpeta(ESCRITORIO)),
                     (tr("Abrir terminal aquí"), lambda: correr("kitty", "--directory", ESCRITORIO)),
                     None,
                     (tr("Volver a ordenar los iconos"), self.ordenar)])
        return True

    def clic(self, _w, e, lugar, caja):
        self.marcar(caja)
        if e.type == Gdk.EventType.DOUBLE_BUTTON_PRESS and e.button == 1:
            lugar.abrir()
        elif e.type == Gdk.EventType.BUTTON_PRESS and e.button == 3:
            menu(e, [(tr("Abrir"), lugar.abrir)] + lugar.opciones)
        return True


# ---------------- Barra lateral ----------------
def leer_apps():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except (OSError, ValueError):
        return ["kitty.desktop", "nemo.desktop"]


def guardar_apps(apps):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG + ".tmp", "w") as f:
        json.dump(apps, f, indent=2, ensure_ascii=False)
    os.replace(CONFIG + ".tmp", CONFIG)


class Barra(Gtk.Window):
    def __init__(self, monitor):
        super().__init__()
        self.max_alto = monitor.get_geometry().height - 140
        preparar(self, monitor, "barra-lateral", LS.Layer.TOP)
        self.apps = leer_apps()
        self.fija = False           # con un menu abierto no se esconde
        self.lupa, self.lupa_y, self.lupa_anda = [], None, False      # [boton, imagen, tamaño]; altura del raton
        self.llevada = None         # el boton que se esta arrastrando para cambiarlo de sitio
        self.reloj = 0
        fila = Gtk.Box()
        self.rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_RIGHT, transition_duration=180)
        tirador = Gtk.EventBox(valign=Gtk.Align.CENTER)
        tirador.set_size_request(5, 220)
        tirador.get_style_context().add_class("tirador")
        fila.pack_start(self.rev, False, False, 0)
        fila.pack_start(tirador, False, False, 0)
        self.add(fila)
        self.fila, self.tirador = fila, tirador
        self.acomodar()
        # waybar/config es un enlace: se vigila el archivo de verdad
        self.vigia = Gio.File.new_for_path(os.path.realpath(Barras.CONFIG)).monitor_file(0, None)
        self.vigia.connect("changed", lambda *_: GLib.timeout_add(300, self.acomodar))
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("enter-notify-event", lambda *_: self.mostrar())
        self.connect("leave-notify-event", self.salir)
        # Al arrastrar un archivo .desktop encima, se agrega
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.connect("drag-motion", lambda *_: self.mostrar())
        self.connect("drag-leave", lambda *_: self.esconder_luego())
        self.connect("drag-data-received", self.soltar)
        self.llenar()

    def acomodar(self):
        """En el borde izquierdo; si hay una barra de waybar ahi, en el derecho, y si estan las dos, junto a la izquierda."""
        ocupados = Barras.leer()
        derecha = "left" in ocupados and "right" not in ocupados
        LS.set_anchor(self, LS.Edge.LEFT, not derecha)      # centrada en vertical
        LS.set_anchor(self, LS.Edge.RIGHT, derecha)
        LS.set_exclusive_zone(self, 0 if {"left", "right"} <= set(ocupados) else -1)
        self.fila.reorder_child(self.tirador, 0 if derecha else 1)
        self.rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_LEFT if derecha else Gtk.RevealerTransitionType.SLIDE_RIGHT)
        return False

    def mostrar(self):
        if self.reloj:
            GLib.source_remove(self.reloj)
            self.reloj = 0
        self.rev.set_reveal_child(True)
        return False

    # Lupa: el icono bajo el raton crece dentro de su boton y los vecinos un poco; la barra no se mueve
    def mirar(self, b, e):
        sitio = b.translate_coordinates(self.fila, 0, int(e.y))
        self.enfocar(sitio[1] if sitio and not self.llevada else None)
        return False

    def enfocar(self, y):
        self.lupa_y = y
        if not self.lupa_anda:
            self.lupa_anda = True
            self.fila.add_tick_callback(self.crecer)

    def crecer(self, *_):
        quieto = True
        for x in self.lupa:
            b, img, ahora = x
            meta = ICONO_BARRA
            alto = b.get_allocated_height()
            sitio = b.translate_coordinates(self.fila, 0, alto // 2) if self.lupa_y is not None else None
            if sitio:
                lejos = abs(sitio[1] - self.lupa_y) / max(1, alto) / ALCANCE
                if lejos < 1:
                    meta += (LUPA - ICONO_BARRA) * math.cos(lejos * math.pi / 2) ** 2
            x[2] = meta if abs(meta - ahora) < .3 else ahora + (meta - ahora) * .28
            quieto = quieto and x[2] == meta
            if img.get_pixel_size() != round(x[2]):
                img.set_pixel_size(round(x[2]))
        self.lupa_anda = not quieto
        return not quieto

    def salir(self, _w, e):
        if e.detail != Gdk.NotifyType.INFERIOR:
            self.enfocar(None)
            self.esconder_luego()

    def esconder_luego(self):
        if not self.reloj:
            self.reloj = GLib.timeout_add(600, self.esconder)

    def esconder(self):
        self.reloj = 0
        if not self.fija:
            self.rev.set_reveal_child(False)
        return False

    def liberar(self):
        self.fija = False
        self.esconder_luego()

    def boton(self, ic, nombre, accion, opciones=None):
        b = Gtk.Button(tooltip_text=nombre, can_focus=False)
        img = icono(ic, ICONO_BARRA)
        b.add(img)
        self.lupa.append([b, img, ICONO_BARRA])
        b.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        b.connect("motion-notify-event", self.mirar)
        b.connect("enter-notify-event", self.mirar)
        b.connect("clicked", lambda _b: (accion(), self.esconder_luego()))

        def clic(_b, e):
            if e.button != 3 or not opciones:
                return False
            self.fija = True
            menu(e, opciones, self.liberar)
            return True
        b.connect("button-press-event", clic)
        return b

    def llenar(self):
        if self.rev.get_child():
            self.rev.get_child().destroy()
        self.lupa = []
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caja.get_style_context().add_class("barra")
        lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for id_ in self.apps:
            try:
                app = Gio.DesktopAppInfo.new(id_)
            except TypeError:
                continue        # desinstalada; se conserva en la lista por si vuelve
            b = self.boton(app.get_icon(), app.get_name(), lambda a=app: self.lanzar(a), [
                (tr("Subir"), lambda i=id_: self.mover(i, -1)),
                (tr("Bajar"), lambda i=id_: self.mover(i, 1)),
                None,
                (tr("Quitar de la barra"), lambda i=id_: self.quitar(i)),
            ])
            b.id_ = id_
            b.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [DESTINO_APP], Gdk.DragAction.MOVE)
            b.connect("drag-begin", self.levantar, app.get_icon())
            b.connect("drag-failed", self.cancelar)
            b.connect("drag-end", self.asentar)
            lista.pack_start(b, False, False, 0)
        lista.drag_dest_set(0, [DESTINO_APP], Gdk.DragAction.MOVE)
        lista.connect("drag-motion", self.llevar)
        lista.connect("drag-drop", lambda _w, ctx, _x, _y, h: bool(self.llevada) and (Gtk.drag_finish(ctx, True, False, h) or True))
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.EXTERNAL)
        sc.set_propagate_natural_width(True)
        sc.add(lista)
        lista.show_all()
        # Alto explicito: la ventana solo respeta el minimo; si no caben, se desplazan
        sc.set_min_content_height(min(lista.get_preferred_height()[1], self.max_alto - 260))
        caja.pack_start(sc, True, True, 0)
        caja.pack_start(self.boton("list-add-symbolic", tr("Agregar aplicación"), self.elegir), False, False, 0)
        caja.pack_start(Gtk.Separator(), False, False, 0)
        for l in lugares_fijos():
            caja.pack_start(self.boton(l.icono, l.nombre, l.abrir, l.opciones), False, False, 0)
        self.rev.add(caja)
        caja.show_all()

    def lanzar(self, app):
        app.launch([], None)
        try:
            Aplicaciones.anotar(app.get_id())       # para «Más usadas», en Super+D
        except OSError:
            pass

    def cambiar(self, apps):
        self.apps = apps
        guardar_apps(apps)
        GLib.idle_add(self.llenar)

    def mover(self, id_, paso):
        a = list(self.apps)
        i = a.index(id_)
        j = min(max(i + paso, 0), len(a) - 1)
        a.insert(j, a.pop(i))
        self.cambiar(a)

    # Arrastrar una aplicacion: las demas se van corriendo, y al soltarla se guarda el orden
    def levantar(self, b, ctx, ic):
        self.llevada, self.fija, self.anulado = b, True, False
        self.enfocar(None)
        Gtk.drag_set_icon_gicon(ctx, ic, ICONO_BARRA // 2, ICONO_BARRA // 2)
        b.set_opacity(0.35)

    def llevar(self, lista, ctx, _x, y, h):
        if not self.llevada:
            return False                # un archivo .desktop: lo atiende la ventana
        botones = lista.get_children()
        n = max(0, min(int(y // max(1, self.llevada.get_allocated_height())), len(botones) - 1))
        if botones.index(self.llevada) != n:
            lista.reorder_child(self.llevada, n)
        Gdk.drag_status(ctx, Gdk.DragAction.MOVE, h)
        return True

    def cancelar(self, _b, _ctx, motivo):
        self.anulado = motivo == Gtk.DragResult.USER_CANCELLED          # Esc: como estaba
        return True

    def asentar(self, b, _ctx):
        b.set_opacity(1)
        orden = iter([x.id_ for x in b.get_parent().get_children()])
        visibles = {x.id_ for x in b.get_parent().get_children()}
        nuevo = [next(orden) if i in visibles else i for i in self.apps]     # las desinstaladas no se mueven
        self.llevada = None
        if self.anulado:
            GLib.idle_add(self.llenar)
        elif nuevo != self.apps:
            self.apps = nuevo
            guardar_apps(nuevo)
        self.liberar()

    def quitar(self, id_):
        self.cambiar([a for a in self.apps if a != id_])

    def agregar(self, id_):
        if id_ not in self.apps:
            self.cambiar(self.apps + [id_])

    def soltar(self, _w, ctx, _x, _y, datos, _info, t):
        for uri in datos.get_uris():
            n = os.path.basename(Gio.File.new_for_uri(uri).get_path() or "")
            try:
                Gio.DesktopAppInfo.new(n)
            except TypeError:
                avisar(tr("Solo se pueden agregar aplicaciones instaladas"), tr("Usa el botón + para buscarla."))
                continue
            self.agregar(n)
        ctx.finish(True, False, t)

    def elegir(self):
        self.fija = True
        v = Gtk.Window(title=tr("Agregar a la barra"), default_width=420, default_height=560)
        v.set_wmclass("escritorio-agregar", "escritorio-agregar")
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        buscar = Gtk.SearchEntry(placeholder_text=tr("Buscar aplicación…"))
        lista = Gtk.ListBox()
        apps = [a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id() not in self.apps]
        for a in sorted(apps, key=lambda a: a.get_name().lower()):
            f = Gtk.ListBoxRow()
            f.app = a
            h = Gtk.Box(spacing=10, margin=5)
            h.pack_start(icono(a.get_icon(), 28), False, False, 0)
            h.pack_start(Gtk.Label(label=a.get_name(), ellipsize=Pango.EllipsizeMode.END), False, False, 0)
            f.add(h)
            lista.add(f)
        lista.set_filter_func(lambda f: buscar.get_text().lower() in f.app.get_name().lower())
        buscar.connect("search-changed", lambda _b: lista.invalidate_filter())
        lista.connect("row-activated", lambda _l, f: (self.agregar(f.app.get_id()), v.destroy()))
        v.connect("key-press-event", lambda _v, e: e.keyval == Gdk.KEY_Escape and v.destroy())
        v.connect("destroy", lambda _v: self.liberar())
        sc = Gtk.ScrolledWindow()
        sc.add(lista)
        caja.pack_start(buscar, False, False, 0)
        caja.pack_start(sc, True, True, 0)
        v.add(caja)
        v.get_style_context().add_class("background")
        v.show_all()


def preparar(v, monitor, nombre, capa):
    v.set_app_paintable(True)
    v.set_visual(v.get_screen().get_rgba_visual())
    LS.init_for_window(v)
    LS.set_namespace(v, nombre)
    LS.set_monitor(v, monitor)
    LS.set_layer(v, capa)


def main():
    GLib.set_prgname("escritorio-hypr")
    est = Gtk.CssProvider()
    est.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), est, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    disp = Gdk.Display.get_default()

    # Al conectar o quitar pantallas, empezar de nuevo
    pend = []

    def reiniciar(*_):
        if not pend:
            pend.append(GLib.timeout_add(1500, lambda: os.execv(sys.executable, [sys.executable] + sys.argv)))
    disp.connect("monitor-added", reiniciar)
    disp.connect("monitor-removed", reiniciar)

    pantallas = [disp.get_monitor(i) for i in range(disp.get_n_monitors())]
    if pantallas:
        m = min(pantallas, key=lambda p: p.get_geometry().x)
        ventanas = [Iconos(m), Barra(m)]
        for w in ventanas:
            w.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
