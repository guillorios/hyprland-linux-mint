#!/usr/bin/python3
"""Clima (Open-Meteo) para waybar.
   Clima.py barra     icono y grados           Clima.py detalle   lo que se despliega al lado
   Clima.py panel     ventanita con el pronostico
   Clima.py ciudad "Nombre, País"   elige el lugar (se guarda en ~/.config/escritorio/clima.json)
"""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime

import Barras
from Traduccion import tr

CONF = os.path.expanduser("~/.config/escritorio/clima.json")
try:
    with open(CONF) as f:
        _c = json.load(f)
    LUGAR, LAT, LON = _c["lugar"], float(_c["lat"]), float(_c["lon"])
except (OSError, ValueError, KeyError, TypeError):
    LUGAR = LAT = LON = None
CACHE = os.path.expanduser("~/.cache/clima.json")
DIAS = [tr("Lun"), tr("Mar"), tr("Mié"), tr("Jue"), tr("Vie"), tr("Sáb"), tr("Dom")]
RUMBOS = ["N", "NE", "E", "SE", "S", tr("SO"), tr("O"), tr("NO")]
g = chr
SOL, LUNA, SOL_NUBE, LUNA_NUBE, NUBE = g(0xF0599), g(0xF0594), g(0xF0595), g(0xF0F31), g(0xF0590)
NIEBLA, LLUVIA, AGUACERO, NIEVE, TORMENTA = g(0xF0591), g(0xF0597), g(0xF0596), g(0xF0598), g(0xF067E)
GOTA, PARAGUAS = g(0xF058E), g(0xF054B)


def estado(c, dia=True):
    """Codigo WMO -> (icono, texto)"""
    if c == 0: return (SOL if dia else LUNA), tr("Despejado")
    if c == 1: return (SOL_NUBE if dia else LUNA_NUBE), tr("Casi despejado")
    if c == 2: return (SOL_NUBE if dia else LUNA_NUBE), tr("Parcial nublado")
    if c == 3: return NUBE, tr("Nublado")
    if c in (45, 48): return NIEBLA, tr("Niebla")
    if c <= 57: return LLUVIA, tr("Llovizna")
    if c in (65, 67, 82): return AGUACERO, tr("Lluvia fuerte")
    if c in (71, 73, 75, 77, 85, 86): return NIEVE, tr("Nieve")
    if c <= 81: return LLUVIA, tr("Lluvia")
    return TORMENTA, tr("Tormenta")


def datos():
    """Pronostico; se renueva cada 10 min y sin internet usa el ultimo guardado."""
    if LUGAR is None:
        return None
    viejo = None
    try:
        with open(CACHE) as f:
            viejo = json.load(f)
        if time.time() - os.path.getmtime(CACHE) < 600:
            return viejo
    except (OSError, ValueError):
        pass
    q = urllib.parse.urlencode({
        "latitude": LAT, "longitude": LON, "timezone": "auto", "forecast_days": 5,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,"
                   "wind_direction_10m,weather_code,pressure_msl,is_day",
        "hourly": "temperature_2m,weather_code,precipitation_probability,is_day",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                 "sunrise,sunset,uv_index_max"}, safe=",")
    try:
        with urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?" + q, timeout=10) as r:
            d = json.load(r)
        d["current"], d["hourly"], d["daily"]
    except (OSError, ValueError, KeyError):
        return viejo
    with open(CACHE + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(CACHE + ".tmp", CACHE)
    return d


def ciudad(texto):
    """Busca la ciudad en Open-Meteo y la guarda."""
    nombre, _, pais = (p.strip() for p in texto.partition(","))
    q = urllib.parse.urlencode({"name": nombre, "count": 10, "language": "es"})
    with urllib.request.urlopen("https://geocoding-api.open-meteo.com/v1/search?" + q, timeout=10) as r:
        hay = json.load(r).get("results", [])
    if pais:
        hay = [x for x in hay if pais.lower() in (x.get("country", "").lower(), x.get("country_code", "").lower())]
    if not hay:
        sys.exit(tr("No encontré «{}». Prueba con \"Ciudad, País\".").format(texto))
    x = hay[0]
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, "w") as f:
        json.dump({"lugar": x["name"], "lat": x["latitude"], "lon": x["longitude"]}, f, ensure_ascii=False)
    if os.path.exists(CACHE):
        os.remove(CACHE)
    print(tr("Clima de {}, {} ({})").format(x['name'], x.get('admin1', ''), x.get('country', '')))


def horas(d, n):
    """Indices de las proximas n horas."""
    ya = datetime.now().strftime("%Y-%m-%dT%H:00")
    return [i for i, t in enumerate(d["hourly"]["time"]) if t > ya][:n]


def r(x):
    return "–" if x is None else round(x)


# Colores de la barra y del panel
COLOR = {SOL: "#ffd43b", LUNA: "#c4b5fd", SOL_NUBE: "#ffc95c", LUNA_NUBE: "#b4b8f0", NUBE: "#b8c4e0", NIEBLA: "#a9b4c8",
         LLUVIA: "#5cb8ff", AGUACERO: "#3d9bff", NIEVE: "#e3f4ff", TORMENTA: "#c792ff"}


def color(c, t):
    return f"<span color='{c}'>{t}</span>"


# Dibujo a todo color que acompaña al texto del detalle
DIBUJO = {SOL: "☀️", LUNA: "🌙", SOL_NUBE: "🌤️", LUNA_NUBE: "☁️", NUBE: "☁️", NIEBLA: color(COLOR[NIEBLA], NIEBLA),
          LLUVIA: "🌧️", AGUACERO: "🌧️", NIEVE: "❄️", TORMENTA: "⛈️"}


def color_grados(t):
    """De azul (frio) a rojo (mucho calor)."""
    for tope, c in ((10, "#7da6ff"), (16, "#5fd7e8"), (22, "#a6e3a1"), (27, "#ffd166"), (32, "#ff9e64")):
        if t is None or t < tope:
            return c
    return "#ff6b6b"


def barra(detalle=False):
    d = datos()
    if not d:
        print(json.dumps({"text": (tr("Sin conexión") if LUGAR else tr("Falta elegir la ciudad")) if detalle else NUBE + " –"}))
        return
    c, dia = d["current"], d["daily"]
    ic, txt = estado(c["weather_code"], c["is_day"])
    if not detalle:
        print(json.dumps({"text": color(COLOR[ic], ic) + ("\n" if Barras.de_pie(0) else " ") + color(color_grados(c["temperature_2m"]),
                                                                              f"{r(c['temperature_2m'])}°C")}))
        return
    print(json.dumps({"text": "  ".join((
        f"<span font_family='Noto Color Emoji' size='90%'>{DIBUJO[ic]}</span> " + color("#f1e9ff", txt),
        color("#ff9e64", f"↑{r(dia['temperature_2m_max'][0])}°") + " " + color("#7da6ff", f"↓{r(dia['temperature_2m_min'][0])}°"),
        color("#22d3ee", f"{GOTA} {r(c['relative_humidity_2m'])}%")))}))


CSS = b"""
window { background: transparent; }
.panel { background: transparent; border: 1px solid rgba(255,255,255,.14); border-radius: 14px; padding: 18px; }
.panel label { color: #e6e9f5; font-family: "JetBrainsMono Nerd Font"; font-size: 13px; }
.panel .gris { color: #a3aac6; }
.panel .max { color: #ff9e64; } .panel .min { color: #7da6ff; } .panel .agua { color: #0db9d7; }
.panel .cielo label { text-shadow: 0 1px 2px rgba(0,0,0,.55); } .panel .cielo .gris { color: #cdd4ea; }
.panel .grande { font-size: 34px; font-weight: bold; }
.panel .enorme { font-size: 54px; color: #b9f27c; }
.panel .ico { font-size: 26px; color: #b9f27c; }
.panel separator { background: rgba(255,255,255,.14); margin: 4px 0; }
"""


def panel():
    os.environ["GDK_BACKEND"] = "wayland"
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gtk, Gdk, GLib, GtkLayerShell as LS
    from Cielo import Cielo
    d = datos()
    if not d:
        os.execlp("notify-send", "notify-send", "-i", "network-offline", tr("Clima"), tr("Sin conexión y sin datos guardados") if LUGAR else
                  tr("Elige tu ciudad: ~/.config/hypr/UserScripts/Clima.py ciudad \"Bogotá, Colombia\""))

    def lab(t, clase=None, x=0.5):
        l = Gtk.Label(label=str(t), xalign=x)
        if clase:
            l.get_style_context().add_class(clase)
        return l

    def icono(i, clase):
        l = lab("", clase)
        l.set_markup(color(COLOR[i], i))
        return l

    def grados(t, texto, clase=None, x=0.5):
        l = lab("", clase, x)
        l.set_markup(color(color_grados(t), texto))
        return l

    def columna(*etiquetas):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for e in etiquetas:
            b.pack_start(e, False, False, 0)
        return b

    c, h, dia = d["current"], d["hourly"], d["daily"]
    ic, txt = estado(c["weather_code"], c["is_day"])
    hora = lambda t: t[11:16]
    arriba = Gtk.Box(spacing=18)
    arriba.get_style_context().add_class("cielo")
    arriba.pack_start(icono(ic, "enorme"), False, False, 0)
    arriba.pack_start(columna(grados(c["temperature_2m"], f"{r(c['temperature_2m'])}°C", "grande", 0), lab(txt, None, 0),
                              lab(LUGAR, "gris", 0)), False, False, 0)
    det = Gtk.Grid(column_spacing=12, row_spacing=3, halign=Gtk.Align.END)
    for i, (k, v) in enumerate([
            (tr("Se siente"), f"{r(c['apparent_temperature'])}°C"),
            (tr("Humedad"), f"{r(c['relative_humidity_2m'])}%"),
            (tr("Viento"), f"{r(c['wind_speed_10m'])} km/h {RUMBOS[round(c['wind_direction_10m'] / 45) % 8]}"),
            (tr("Presión"), f"{r(c['pressure_msl'])} hPa"),
            (tr("UV máximo"), r(dia["uv_index_max"][0])),
            (tr("Sol"), f"{hora(dia['sunrise'][0])} – {hora(dia['sunset'][0])}")]):
        det.attach(lab(k, "gris", 0), 0, i, 1, 1)
        det.attach(lab(v, None, 1), 1, i, 1, 1)
    arriba.pack_end(det, False, False, 0)

    fh = Gtk.Box(homogeneous=True, spacing=6)
    for i in horas(d, 8):
        fh.add(columna(lab(hora(h["time"][i]), "gris"), icono(estado(h["weather_code"][i], h["is_day"][i])[0], "ico"),
                       grados(h["temperature_2m"][i], f"{r(h['temperature_2m'][i])}°"), lab(f"{r(h['precipitation_probability'][i])}%", "agua")))
    fd = Gtk.Box(homogeneous=True, spacing=6)
    for i, t in enumerate(dia["time"]):
        ic, txt = estado(dia["weather_code"][i])
        nombre = tr("Hoy") if i == 0 else DIAS[datetime.fromisoformat(t).weekday()]
        tt = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        tt.add(lab(f"{r(dia['temperature_2m_max'][i])}°", "max"))
        tt.add(lab(f"{r(dia['temperature_2m_min'][i])}°", "min"))
        col = columna(lab(nombre, "gris"), icono(ic, "ico"), tt,
                      lab(f"{PARAGUAS} {r(dia['precipitation_probability_max'][i])}%", "agua"))
        col.set_tooltip_text(txt)
        fd.add(col)

    caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    caja.get_style_context().add_class("panel")
    raya = Gtk.Separator()
    for x in (arriba, raya, lab(tr("Próximas horas"), "gris", 0), fh,
              Gtk.Separator(), lab(tr("Próximos días"), "gris", 0), fd):
        caja.pack_start(x, False, False, 0)

    # El cielo de ahora, detras de la parte de arriba
    minutos = lambda x: int(x[11:13]) * 60 + int(x[14:16])
    ya = datetime.now().hour * 60 + datetime.now().minute
    alba = max(0, 1 - min(abs(ya - minutos(dia[k][0])) for k in ("sunrise", "sunset")) / 45)
    cielo, inicio = Cielo(c["weather_code"], bool(c["is_day"]), alba), time.monotonic()

    def fondo(w, cr):
        cielo.dibujar(cr, w.get_allocated_width(), w.get_allocated_height(), raya.get_allocation().y - w.get_allocation().y + 2, 40 + time.monotonic() - inicio)
    caja.connect("draw", fondo)
    GLib.timeout_add(33, lambda: caja.queue_draw() or True)

    v = Gtk.Window()
    v.set_app_paintable(True)
    v.set_visual(v.get_screen().get_rgba_visual())
    est = Gtk.CssProvider()
    est.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(v.get_screen(), est, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    LS.init_for_window(v)
    LS.set_namespace(v, "clima")
    LS.set_layer(v, LS.Layer.TOP)
    LS.set_keyboard_mode(v, LS.KeyboardMode.ON_DEMAND)
    Barras.anclar(v, caja, LS, 0, 560)
    v.set_size_request(560, -1)
    v.add(caja)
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


if sys.argv[1:2] == ["ciudad"] and len(sys.argv) > 2:
    ciudad(" ".join(sys.argv[2:]))
elif sys.argv[1:] == ["panel"]:
    panel()
else:
    barra(sys.argv[1:] == ["detalle"])
