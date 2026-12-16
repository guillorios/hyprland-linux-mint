#!/usr/bin/python3
"""Panel wifi desplegable para Waybar. Si ya esta abierto, lo cierra."""
import json
import os
import subprocess

os.environ["GDK_BACKEND"] = "wayland"
import gi
for lib, ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GtkLayerShell", "0.1"), ("NM", "1.0")):
    gi.require_version(lib, ver)
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell as Layer, NM
from Traduccion import tr

WIDTH = 340
ICONS = "󰤯󰤟󰤢󰤥󰤨"
AC = NM.ActiveConnectionState
CSS = b"""
* { font-family: "JetBrainsMono Nerd Font"; font-size: 13px; text-shadow: none; box-shadow: none; }
window { background: transparent; }
.panel { background: rgba(26,27,38,0.96); color: #fff; border: 1px solid rgba(255,255,255,0.12);
         border-radius: 14px; padding: 12px; }
.panel label { color: #fff; }
.panel .title { font-size: 16px; font-weight: bold; }
.panel .dim { color: #9aa0b8; font-size: 11px; }
.panel .glyph { font-size: 18px; }
.panel .error { color: #ff7a93; }
.panel button { background: transparent; border: none; border-radius: 10px; padding: 8px 10px; }
.panel button:hover, .panel button:focus { background: rgba(255,255,255,0.10); }
.panel .active { background: rgba(125,166,255,0.18); }
.panel .active label { color: #7da6ff; }
.panel .primary { background: #7da6ff; }
.panel .primary label { color: #1a1b26; font-weight: bold; }
.panel .primary:hover, .panel .primary:focus { background: #a3c0ff; }
.panel entry { background: rgba(0,0,0,0.35); color: #fff; caret-color: #fff;
               border: 1px solid rgba(255,255,255,0.18); border-radius: 8px; padding: 6px 8px; }
.panel entry:focus { border-color: #7da6ff; }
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


def ssid_of(ap):
    raw = ap.get_ssid()
    return NM.utils_ssid_to_utf8(raw.get_data()) if raw else ""


def security_of(ap):
    """open, owe, wep, wpa-psk, sae o enterprise."""
    F = getattr(NM, "80211ApSecurityFlags")
    flags = int(ap.get_wpa_flags()) | int(ap.get_rsn_flags())
    if flags & int(F.KEY_MGMT_802_1X):
        return "enterprise"
    if flags & int(F.KEY_MGMT_PSK):
        return "wpa-psk"
    if flags & int(F.KEY_MGMT_SAE):
        return "sae"
    if flags & int(F.KEY_MGMT_OWE):
        return "owe"
    if int(ap.get_flags()) & int(getattr(NM, "80211ApFlags").PRIVACY):
        return "wep"
    return "open"


class Panel:
    def __init__(self, app):
        self.app = app
        self.client = NM.Client.new(None)
        self.device = next((d for d in self.client.get_devices() if isinstance(d, NM.DeviceWifi)), None)
        self.asking = None      # SSID con el campo de clave abierto
        self.busy = None        # SSID que se esta conectando
        self.error = None       # (ssid, texto)
        self.pending = 0
        self.build()
        self.client.connect("notify::wireless-enabled", self.queue)
        if self.device:
            for sig in ("access-point-added", "access-point-removed", "state-changed", "notify::active-access-point"):
                self.device.connect(sig, self.queue)
        self.refresh()
        self.scan()

    # ---- ventana ----
    def build(self):
        screen = Gdk.Screen.get_default()
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

        mon = {"x": 0, "y": 0, "width": 1920, "scale": 1}
        x = None
        try:
            cur = json.loads(subprocess.check_output(["hyprctl", "cursorpos", "-j"], timeout=2))
            for m in json.loads(subprocess.check_output(["hyprctl", "monitors", "-j"], timeout=2)):
                if 0 <= cur["x"] - m["x"] < m["width"] / m["scale"] and 0 <= cur["y"] - m["y"] < m["height"] / m["scale"]:
                    mon, x = m, cur["x"] - m["x"]
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        width = int(mon["width"] / mon["scale"])
        x = width if x is None else x
        left = max(8, min(int(x - WIDTH / 2), width - WIDTH - 8))

        display = Gdk.Display.get_default()
        main = display.get_monitor_at_point(mon["x"] + 1, mon["y"] + 1)
        for i in range(display.get_n_monitors()):
            m = display.get_monitor(i)
            win = Gtk.ApplicationWindow(application=self.app)
            win.set_app_paintable(True)
            win.set_visual(screen.get_rgba_visual())
            Layer.init_for_window(win)
            Layer.set_namespace(win, "wifi-panel")
            Layer.set_layer(win, Layer.Layer.OVERLAY)
            Layer.set_monitor(win, m)
            for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
                Layer.set_anchor(win, edge, True)
            win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            win.connect("button-press-event", lambda *_: self.app.quit())
            if m == main:
                Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)
                win.connect("key-press-event", self.on_key)
                win.add(self.content(left))
            win.show_all()

    def content(self, left):
        holder = Gtk.EventBox(halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=left, margin_top=6)
        holder.connect("button-press-event", lambda *_: True)   # no cerrar al pulsar dentro
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("panel")
        box.set_size_request(WIDTH, -1)
        holder.add(box)

        head = Gtk.Box(spacing=8)
        head.pack_start(label("Wi-Fi", "title"), True, True, 4)
        refresh = button(label("󰑐", "glyph"), self.scan)
        refresh.set_tooltip_text(tr("Buscar redes"))
        head.pack_start(refresh, False, False, 0)
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER, active=self.client.wireless_get_enabled())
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
        row = Gtk.Box(spacing=10)
        row.pack_start(label("󰒓", "glyph"), False, False, 0)
        row.pack_start(label(tr("Configuración de red")), False, False, 0)
        box.pack_start(button(row, self.open_editor), False, False, 0)
        return holder

    def on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.asking:
                self.asking = None
                self.refresh()
            else:
                self.app.quit()
            return True
        return False

    def on_switch(self, sw, _p):
        if sw.get_active() != self.client.wireless_get_enabled():
            self.client.wireless_set_enabled(sw.get_active())

    def open_editor(self):
        subprocess.Popen(["nm-connection-editor"], start_new_session=True)
        self.app.quit()

    def scan(self):
        def done(dev, res):
            try:
                dev.request_scan_finish(res)
            except GLib.Error:
                pass    # NM rechaza busquedas demasiado seguidas
        if self.device and self.client.wireless_get_enabled():
            self.device.request_scan_async(None, done)

    # ---- lista ----
    def queue(self, *_):
        if not self.pending:
            self.pending = GLib.timeout_add(200, self.on_queue)

    def on_queue(self):
        self.pending = 0
        if not self.asking:     # no borrar la clave a medio escribir
            self.refresh()
        return False

    def profile(self, ap):
        # No usar ap.filter_connections(): provoca un segfault desde Python.
        name, secured, found = ssid_of(ap), security_of(ap) != "open", []
        for c in self.client.get_connections():
            w = c.get_setting_wireless()
            if (w and w.get_ssid() and w.get_mode() in (None, "infrastructure")
                    and NM.utils_ssid_to_utf8(w.get_ssid().get_data()) == name
                    and bool(c.get_setting_wireless_security()) == secured):
                found.append(c)
        return max(found, key=lambda c: c.get_setting_connection().get_timestamp(), default=None)

    def refresh(self):
        for child in self.list.get_children():
            child.destroy()
        enabled = self.client.wireless_get_enabled()
        self.switch.set_active(enabled)
        active = self.device.get_active_access_point() if self.device else None
        active_ssid = ssid_of(active) if active else None
        best = {}
        for ap in (self.device.get_access_points() if self.device and enabled else []):
            name = ssid_of(ap)
            if name and (name not in best or ap.get_strength() > best[name].get_strength()):
                best[name] = ap
        if not best:
            text = (tr("No se encontró adaptador wifi") if not self.device else
                    tr("Buscando redes…") if enabled else tr("El wifi está apagado"))
            self.list.pack_start(label(text, "dim", margin=12), False, False, 0)
        for name, ap in sorted(best.items(), key=lambda i: (i[0] != active_ssid, -i[1].get_strength())):
            self.add_row(name, ap, name == active_ssid)
        self.list.show_all()
        if self.asking in best:
            self.entry.grab_focus()

    def add_row(self, name, ap, is_active):
        saved = self.profile(ap)
        connected = is_active and self.device.get_state() == NM.DeviceState.ACTIVATED
        status = (tr("Conectando…") if self.busy == name or (is_active and not connected) else
                  tr("Conectada · pulsa para desconectar") if connected else tr("Guardada") if saved else "")
        row = Gtk.Box(spacing=12)
        row.pack_start(label(ICONS[min(4, ap.get_strength() // 20)], "glyph"), False, False, 0)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        text.pack_start(label(name, ellipsize=3), False, False, 0)
        if self.error and self.error[0] == name:
            text.pack_start(label(self.error[1], "dim", "error", ellipsize=3), False, False, 0)
        elif status:
            text.pack_start(label(status, "dim"), False, False, 0)
        row.pack_start(text, True, True, 0)
        if security_of(ap) not in ("open", "owe"):
            row.pack_end(label("󰌾", "dim"), False, False, 0)
        action = self.disconnect if connected else lambda: self.choose(name, ap)
        self.list.pack_start(button(row, action, *(["active"] if is_active else [])), False, False, 0)
        if self.asking == name:
            line = Gtk.Box(spacing=6, margin_start=10, margin_end=10, margin_bottom=6)
            self.entry = Gtk.Entry(visibility=False, placeholder_text=tr("Contraseña"), width_chars=10)
            self.entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic")
            self.entry.connect("icon-press", lambda e, *_: e.set_visibility(not e.get_visibility()))
            self.entry.connect("activate", lambda *_: self.submit(name, ap))
            line.pack_start(self.entry, True, True, 0)
            line.pack_start(button(label(tr("Conectar")), lambda: self.submit(name, ap), "primary"), False, False, 0)
            self.list.pack_start(line, False, False, 0)

    # ---- acciones ----
    def disconnect(self):
        def done(client, res):
            try:
                client.deactivate_connection_finish(res)
            except GLib.Error as e:
                print(e.message)
            self.queue()
        ac = self.device.get_active_connection()
        if ac:
            self.client.deactivate_connection_async(ac, None, done)

    def choose(self, name, ap):
        self.error = None
        sec, saved = security_of(ap), self.profile(ap)
        if saved:
            self.start(name)
            self.activate(name, ap, saved)
        elif sec == "enterprise":
            self.open_editor()
        elif sec in ("open", "owe"):
            self.start(name)
            self.create(name, ap, sec, None)
        else:
            self.asking = None if self.asking == name else name
            self.refresh()

    def submit(self, name, ap):
        key, sec, saved = self.entry.get_text(), security_of(ap), self.profile(ap)
        if not key or (sec == "wpa-psk" and not 8 <= len(key) <= 64):
            self.entry.set_text("")
            self.entry.set_placeholder_text(tr("Mínimo 8 caracteres"))
            return
        self.start(name)
        if not saved:
            self.create(name, ap, sec, key)
            return

        def committed(conn, res):
            try:
                conn.commit_changes_finish(res)
                self.activate(name, ap, conn)
            except GLib.Error as e:
                self.fail(name, e.message)
        saved.get_setting_wireless_security().set_property("wep-key0" if sec == "wep" else "psk", key)
        saved.commit_changes_async(True, None, committed)

    def start(self, name):
        self.asking, self.error, self.busy = None, None, name
        self.refresh()

    def fail(self, name, text, ask=False):
        self.busy, self.error = None, (name, text)
        self.asking = name if ask else None
        self.refresh()

    def activate(self, name, ap, conn):
        def done(client, res):
            try:
                self.watch(name, client.activate_connection_finish(res), None)
            except GLib.Error as e:
                self.fail(name, e.message)
        self.client.activate_connection_async(conn, self.device, ap.get_path(), None, done)

    def create(self, name, ap, sec, key):
        conn = NM.SimpleConnection.new()
        conn.add_setting(NM.SettingConnection(id=name, type="802-11-wireless"))
        if sec != "open":
            s = NM.SettingWirelessSecurity(key_mgmt="none" if sec == "wep" else sec)
            if key:
                s.set_property("wep-key0" if sec == "wep" else "psk", key)
            conn.add_setting(s)

        def done(client, res):
            try:
                ac = client.add_and_activate_connection_finish(res)
                self.watch(name, ac, ac.get_connection())
            except GLib.Error as e:
                self.fail(name, e.message)
        self.client.add_and_activate_connection_async(conn, self.device, ap.get_path(), None, done)

    def watch(self, name, ac, created):
        """Sigue la conexion; si falla una recien creada, borra su perfil."""
        finished = []

        def changed(_ac, state, reason):
            if finished:
                return
            if state == AC.ACTIVATED:
                finished.append(1)
                self.busy = None
                self.queue()
            elif state == AC.DEACTIVATED:
                finished.append(1)
                if created:
                    created.delete_async(None, None)
                if self.busy != name:
                    return      # se eligio otra red mientras tanto
                secrets = reason in (int(NM.ActiveConnectionStateReason.NO_SECRETS),
                                     int(NM.ActiveConnectionStateReason.LOGIN_FAILED))
                self.fail(name, tr("Contraseña incorrecta") if secrets else tr("No se pudo conectar"), secrets)
        self.watched = ac
        ac.connect("state-changed", changed)
        changed(ac, ac.get_state(), int(ac.get_state_reason()))


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.hypr.WifiPanel", flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.panel = None

    def do_activate(self):
        if self.panel:
            self.quit()
        else:
            self.panel = Panel(self)


App().run()
