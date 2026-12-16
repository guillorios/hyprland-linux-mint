#!/usr/bin/python3
"""Panel Bluetooth desplegable para Waybar (Hyprland) y Cinnamon.

Si ya esta abierto, lo cierra. El codigo de emparejamiento, cuando hace falta,
lo pide blueman-applet, que es el agente registrado en BlueZ.
"""
import json
import os
import subprocess
import time
import sys

HYPR = bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")) and not os.environ.get("BT_PANEL_X11")
os.environ["GDK_BACKEND"] = "wayland" if HYPR else "x11"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
if HYPR:
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell as Layer
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

sys.path.insert(0, os.path.expanduser("~/.config/hypr/UserScripts"))
from Traduccion import tr

WIDTH = 340
STAMP = os.path.join(GLib.get_user_runtime_dir(), "bluetooth-panel.closed")
DEVICE, ADAPTER, BATTERY = "org.bluez.Device1", "org.bluez.Adapter1", "org.bluez.Battery1"
G = {"refresh": "\U000f0450", "gear": "\U000f0493", "bt": "\U000f00af", "search": "\U000f0349"}
KINDS = (("audio-head", "\U000f02cb"), ("audio", "\U000f04c3"), ("input-keyboard", "\U000f030c"),
         ("input-mouse", "\U000f037d"), ("input-gaming", "\U000f02b4"), ("phone", "\U000f011c"),
         ("computer", "\U000f0322"))
CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; font-size: 13px; text-shadow: none; box-shadow: none; }
window { background: transparent; }
.panel { background: rgba(26,27,38,0.96); color: #fff; border: 1px solid rgba(255,255,255,0.12);
         border-radius: 14px; padding: 12px; }
.panel label { color: #fff; }
.panel .title { font-size: 16px; font-weight: bold; }
.panel .dim { color: #9aa0b8; font-size: 11px; }
.panel .section { color: #9aa0b8; font-size: 11px; font-weight: bold; }
.panel .glyph { font-size: 20px; }
.panel .error { color: #ff7a93; }
.panel button { background: transparent; border: none; border-radius: 10px; padding: 8px 10px; }
.panel button:hover, .panel button:focus { background: rgba(255,255,255,0.10); }
.panel .active { background: rgba(125,166,255,0.18); }
.panel .active label { color: #7da6ff; }
.panel switch { background: #414560; border: none; border-radius: 12px; }
.panel switch:checked { background: #7da6ff; }
.panel switch slider { background: #fff; border: none; border-radius: 12px; min-width: 20px; min-height: 20px; }
.panel separator { background: rgba(255,255,255,0.10); min-height: 1px; }
.panel scrolledwindow, .panel viewport { background: transparent; border: none; }
"""


def label(text, *classes, **props):
    w = Gtk.Label(label=text, xalign=0, **props)
    for c in classes:
        w.get_style_context().add_class(c)
    return w


def button(child, callback, *classes):
    b = Gtk.Button()
    b.add(child)
    b.connect("clicked", lambda *_: callback())
    for c in classes:
        b.get_style_context().add_class(c)
    return b


def prop(proxy, name, default=None):
    value = proxy.get_cached_property(name) if proxy else None
    return default if value is None else value.unpack()


def explain(err):
    text = err.message.lower()
    if "auth" in text or "rejected" in text:
        return tr("Emparejamiento rechazado")
    if "profile" in text and "unavailable" in text:
        return tr("Sin perfil de audio disponible")
    if any(k in text for k in ("timeout", "timed out", "host is down", "abort", "refused", "no reply", "doesn't exist")):
        return tr("No responde. ¿Está encendido y cerca?")
    return tr("No se pudo conectar")


class Panel:
    def __init__(self, app):
        self.app = app
        self.busy = {}      # ruta -> texto de estado
        self.errors = {}    # ruta -> texto
        self.pending = self.scan_timer = 0
        self.bluez = Gio.DBusObjectManagerClient.new_for_bus_sync(
            Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.DO_NOT_AUTO_START, "org.bluez", "/", None, None, None)
        self.build()
        for sig in ("object-added", "object-removed", "interface-added", "interface-removed", "notify::name-owner"):
            self.bluez.connect(sig, self.queue)
        self.bluez.connect("interface-proxy-properties-changed", self.on_props)
        self.refresh()

    def proxies(self, iface):
        return [p for p in (o.get_interface(iface) for o in self.bluez.get_objects()) if p]

    def adapter(self):
        return next(iter(self.proxies(ADAPTER)), None)

    # ---- ventana ----
    def build(self):
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        (self.build_hyprland if HYPR else self.build_x11)(self.content())

    def new_window(self):
        win = Gtk.ApplicationWindow(application=self.app, title="Bluetooth")
        win.set_app_paintable(True)
        visual = win.get_screen().get_rgba_visual()
        if visual:
            win.set_visual(visual)
        win.connect("key-press-event", self.on_key)
        return win

    def build_hyprland(self, box):
        """Una capa transparente por monitor: pulsar fuera del panel lo cierra."""
        mon, x = {"x": 0, "y": 0, "width": 1920, "scale": 1}, None
        try:
            cur = json.loads(subprocess.check_output(["hyprctl", "cursorpos", "-j"], timeout=2))
            for m in json.loads(subprocess.check_output(["hyprctl", "monitors", "-j"], timeout=2)):
                if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"] and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]:
                    mon, x = m, cur["x"] - m["x"]
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        width = int(mon["width"] / mon["scale"])
        left = max(8, min(int((width if x is None else x) - WIDTH / 2), width - WIDTH - 8))
        holder = Gtk.EventBox(halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=left, margin_top=6)
        holder.connect("button-press-event", lambda *_: True)
        holder.add(box)
        display = Gdk.Display.get_default()
        main = display.get_monitor_at_point(mon["x"] + 1, mon["y"] + 1)
        for m in (display.get_monitor(i) for i in range(display.get_n_monitors())):
            win = self.new_window()
            Layer.init_for_window(win)
            Layer.set_namespace(win, "bluetooth-panel")
            Layer.set_layer(win, Layer.Layer.OVERLAY)
            Layer.set_monitor(win, m)
            for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                Layer.set_anchor(win, edge, True)
            win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            win.connect("button-press-event", lambda *_: self.app.quit())
            if m == main:
                Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)
                win.add(holder)
            win.show_all()

    def build_x11(self, box):
        """Ventana sin bordes pegada al panel, bajo el puntero; se cierra al perder el foco."""
        display = Gdk.Display.get_default()
        _, px, py = display.get_default_seat().get_pointer().get_position()
        area = display.get_monitor_at_point(px, py).get_workarea()
        win = self.new_window()
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        win.set_keep_above(True)
        win.set_type_hint(Gdk.WindowTypeHint.DIALOG)

        def place(_w, size):
            x = max(area.x + 8, min(px - size.width // 2, area.x + area.width - size.width - 8))
            low = py > area.y + area.height / 2
            win.move(x, area.y + area.height - size.height - 6 if low else area.y + 6)

        def blur(*_):
            with open(STAMP, "w") as f:
                f.write(str(time.time()))
            self.app.quit()

        def press(w, event):
            x, y = w.get_position()
            width, height = w.get_size()
            if not (x <= event.x_root < x + width and y <= event.y_root < y + height):
                self.app.quit()
                return True
            return False

        def grab(tries=[10]):
            """Captura el puntero, como un menu, para enterarse de los clics fuera."""
            tries[0] -= 1
            got = display.get_default_seat().grab(
                win.get_window(), Gdk.SeatCapabilities.ALL_POINTING, True, None, None, None)
            return got != Gdk.GrabStatus.SUCCESS and tries[0] > 0
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        win.connect("button-press-event", press)
        win.connect("map-event", lambda *_: GLib.timeout_add(100, grab) and False)
        win.connect("size-allocate", place)
        win.connect("focus-out-event", blur)
        win.add(box)
        win.show_all()
        win.present_with_time(Gdk.CURRENT_TIME)

    def content(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("panel")
        box.set_size_request(WIDTH, -1)
        head = Gtk.Box(spacing=8)
        head.pack_start(label("Bluetooth", "title"), True, True, 4)
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("notify::active", self.on_switch)
        head.pack_start(self.switch, False, False, 4)
        box.pack_start(head, False, False, 0)
        box.pack_start(Gtk.Separator(), False, False, 0)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                    max_content_height=420, propagate_natural_height=True)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        scroll.add(self.list)
        box.pack_start(scroll, False, False, 0)
        box.pack_start(Gtk.Separator(), False, False, 0)
        self.scan_text = label("")
        self.scan_row = self.foot(G["search"], self.scan_text, self.toggle_scan)
        box.pack_start(self.scan_row, False, False, 0)
        box.pack_start(self.foot(G["gear"], label(tr("Administrar dispositivos")), self.open_manager), False, False, 0)
        return box

    def foot(self, glyph, text, callback):
        row = Gtk.Box(spacing=12)
        row.pack_start(label(glyph, "glyph"), False, False, 0)
        row.pack_start(text, False, False, 0)
        return button(row, callback)

    def on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self.app.quit()
            return True
        return False

    def open_manager(self):
        subprocess.Popen(["blueman-manager"], start_new_session=True)
        self.app.quit()

    # ---- lista ----
    def on_props(self, _m, _o, _p, changed, _inv):
        if set(changed.keys()) - {"RSSI", "TxPower", "ManufacturerData", "ServiceData", "AdvertisingFlags"}:
            self.queue()

    def queue(self, *_):
        if not self.pending:
            self.pending = GLib.timeout_add(200, self.on_queue)

    def on_queue(self):
        self.pending = 0
        self.refresh()
        return False

    def refresh(self):
        for child in self.list.get_children():
            child.destroy()
        adapter = self.adapter()
        powered = prop(adapter, "Powered", False)
        scanning = bool(self.scan_timer)
        self.switch.set_sensitive(adapter is not None)
        self.switch.set_active(powered)
        self.scan_row.set_sensitive(powered)
        self.scan_text.set_text(tr("Buscando… (pulsa para parar)") if scanning else tr("Buscar dispositivos nuevos"))
        mine, others = [], []
        for dev in self.proxies(DEVICE) if powered else []:
            if prop(dev, "Paired") or prop(dev, "Trusted") or prop(dev, "Connected"):
                mine.append(dev)
            elif prop(dev, "Name") and (prop(dev, "RSSI") is not None or dev.get_object_path() in self.busy):
                others.append(dev)
        mine.sort(key=lambda d: (not prop(d, "Connected"), prop(d, "Alias", "").lower()))
        others.sort(key=lambda d: prop(d, "Alias", "").lower())
        if not powered:
            self.note(tr("El Bluetooth está apagado") if adapter else tr("No se encontró adaptador Bluetooth"))
        elif not mine and not scanning:
            self.note(tr("No hay dispositivos guardados"))
        for title, devs in ((tr("MIS DISPOSITIVOS"), mine), (tr("DISPONIBLES"), others)):
            if devs:
                self.list.pack_start(label(title, "section", margin_start=8, margin_top=4), False, False, 2)
            for dev in devs:
                self.add_row(dev)
        if scanning and not others:
            self.note(tr("Pon el dispositivo en modo emparejamiento…"))
        self.list.show_all()

    def note(self, text):
        self.list.pack_start(label(text, "dim", margin=10), False, False, 0)

    def add_row(self, dev):
        path, connected = dev.get_object_path(), prop(dev, "Connected", False)
        status, error = self.busy.get(path), self.errors.get(path)
        if not status:
            status = (tr("Conectado · pulsa para desconectar") if connected else
                      tr("Guardado") if prop(dev, "Paired") else tr("Sin emparejar"))
        kind = prop(dev, "Icon", "")
        glyph = next((g for k, g in KINDS if kind.startswith(k)), G["bt"])
        row = Gtk.Box(spacing=12)
        row.pack_start(label(glyph, "glyph"), False, False, 0)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        text.pack_start(label(prop(dev, "Alias", "?"), ellipsize=Pango.EllipsizeMode.END), False, False, 0)
        text.pack_start(label(error or status, "dim", *(["error"] if error else []),
                              ellipsize=Pango.EllipsizeMode.END), False, False, 0)
        row.pack_start(text, True, True, 0)
        obj = self.bluez.get_object(path)
        level = prop(obj.get_interface(BATTERY) if obj else None, "Percentage")
        if connected and level is not None:
            icon = "\U000f0079" if level >= 95 else chr(0xf007a + max(0, min(8, level // 10 - 1)))
            row.pack_end(label(f"{icon} {level}%"), False, False, 0)
        self.list.pack_start(button(row, lambda: self.toggle(dev), *(["active"] if connected else [])), False, False, 0)

    # ---- acciones ----
    def call(self, proxy, method, args, done, failed):
        def finish(p, res):
            try:
                p.call_finish(res)
            except GLib.Error as e:
                failed(e)
            else:
                done()
        proxy.call(method, args, Gio.DBusCallFlags.NONE, 60000, None, finish)

    def set_prop(self, proxy, name, value, done, failed):
        self.call(proxy, "org.freedesktop.DBus.Properties.Set",
                  GLib.Variant("(ssv)", (proxy.get_interface_name(), name, GLib.Variant("b", value))), done, failed)

    def on_switch(self, sw, _p):
        adapter, want = self.adapter(), sw.get_active()
        if not adapter or want == prop(adapter, "Powered", False):
            return
        if want:    # por si esta bloqueado con rfkill
            subprocess.run(["rfkill", "unblock", "bluetooth"], check=False, stderr=subprocess.DEVNULL)
        else:
            self.stop_scan()
        self.set_prop(adapter, "Powered", want, self.queue, lambda e: (print(e.message), self.queue()))

    def toggle_scan(self):
        if self.scan_timer:
            self.stop_scan()
        else:
            self.scan_timer = GLib.timeout_add_seconds(30, self.stop_scan)
            self.call(self.adapter(), "StartDiscovery", None, self.queue, lambda e: (print(e.message), self.stop_scan()))
        self.queue()

    def stop_scan(self):
        if self.scan_timer:
            GLib.source_remove(self.scan_timer)
            self.scan_timer = 0
            if self.adapter():
                self.call(self.adapter(), "StopDiscovery", None, self.queue, lambda e: self.queue())
        return False

    def toggle(self, dev):
        path = dev.get_object_path()
        if path in self.busy:
            return
        self.errors.pop(path, None)

        def end(error=None):
            self.busy.pop(path, None)
            if error:
                print(error.message)
                self.errors[path] = explain(error)
            self.queue()

        def connect():
            self.busy[path] = tr("Conectando…")
            self.queue()
            self.call(dev, "Connect", None, end, end)

        def trust():
            self.set_prop(dev, "Trusted", True, connect, lambda e: connect())

        if prop(dev, "Connected"):
            self.busy[path] = tr("Desconectando…")
            self.call(dev, "Disconnect", None, end, end)
        else:
            self.stop_scan()    # buscar y conectar a la vez suele fallar
            if prop(dev, "Paired"):
                connect()
            else:
                self.busy[path] = tr("Emparejando…")
                self.call(dev, "Pair", None, trust, end)
        self.queue()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.BluetoothPanel", flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.panel = None

    def do_activate(self):
        if self.panel:
            self.quit()
            return
        try:    # el clic en el icono acaba de cerrarlo por perdida de foco: no reabrir
            if not HYPR and time.time() - os.path.getmtime(STAMP) < 0.6:
                return
        except OSError:
            pass
        self.panel = Panel(self)


App().run()
