#!/usr/bin/python3
"""Texto junto al gatico de la barra: lo más importante del momento, con su voz.

Sin argumentos alimenta a Waybar. Órdenes: clic,
temporizador [minutos|pausa|quitar], agenda (uso interno).
El estado de Claude Code es opcional: lo anota EstadoClaude.py.
"""
import fcntl
import html
import json
import os
import re
import select
import socket
import subprocess
import sys
import time
from pathlib import Path

import Barras
from Traduccion import tr

VOZ = True                  # False: avisos con texto normal
LARGO = 14 if Barras.de_pie(1) else 30                  # letras como máximo
CALOR, FRESCO = 90, 84      # °C: avisa desde / deja de avisar por debajo
CALOR_SEGUNDOS = 60         # cuánto debe durar el calor
BATERIA = 15                # %
DISCO_GB = 10               # avisa si queda menos
CITA_MINUTOS = 15           # antelación de los pendientes
TRABAJO, DESCANSO = 25, 5   # minutos del temporizador

RUN = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
DIR = Path(os.environ.get("TEXTO_GATICO_DIR", RUN / "texto-gatico"))
AQUI = Path(__file__).resolve().parent
PASEO = Path.home() / ".local/share/mascota/activa"

GIRO = tuple("◐◑◒◓✳✶✻✽✢")     # con esto empieza el título de la terminal de Claude

# (patrón de clase, patrón de título, icono, color, nombre fijo o None para usar el título)
VENTANAS = [
    ("", r"^WhatsApp", "󰖣", "#25d366", "WhatsApp"),
    ("spotify", "", "󰓇", "#1ed760", None),
    ("discord|vesktop", "", "󰙯", "#8c9eff", "Discord"),
    ("", r" - YouTube$", "󰗃", "#ff5555", None),
    ("kitty|terminal|foot|alacritty", "", "󰆍", "#b9f27c", None),
    ("nemo|thunar|nautilus", "", "󰉋", "#bb9af7", None),
    ("obsidian", "", "󰎚", "#a78bfa", None),
    ("code|codium|jetbrains|idea", "", "󰨞", "#7dcfff", None),
    ("affinity|inkscape|gimp", "", "󰏘", "#f7a8d8", None),
    ("resolve", "", "󰕧", "#ff9e64", "DaVinci Resolve"),
    ("edge", "", "󰇩", "#7dcfff", None),
    ("firefox|chrom|brave", "", "󰖟", "#ff9e64", None),
]


def leer(ruta, defecto=None):
    try:
        return json.loads(Path(ruta).read_text())
    except (OSError, ValueError):
        return defecto


def guardar(ruta, datos):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = Path(f"{ruta}.{os.getpid()}")
    tmp.write_text(json.dumps(datos, ensure_ascii=False))
    tmp.replace(ruta)


def corto(t, n=LARGO):
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def hypr(peticion):
    """Pregunta a Hyprland por su socket, sin lanzar hyprctl."""
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(1)
            s.connect(str(RUN / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"] / ".socket.sock"))
            s.sendall(peticion.encode())
            partes = []
            while p := s.recv(65536):
                partes.append(p)
        return json.loads(b"".join(partes))
    except (OSError, ValueError, KeyError):
        return None


# ---------- Ventana activa ----------

def ventana(v, sesiones):
    clase, t = v.get("class", ""), v.get("title", "").replace("​", "")
    if t[:1] in GIRO or any(s.get("direccion") == v.get("address") for s in sesiones.values()):
        return "󰚩", "#d8b4fe", corto(re.sub(r"^[^\w¿¡(]+", "", t) or "Claude")
    t = re.sub(r"( - [^-]+)? - Microsoft Edge$| [-—] (Mozilla Firefox|Google Chrome|Chromium|Brave)$", "", t)
    t = re.sub(r" (and|y) \d+ (more pages?|páginas? más|más)$", "", t)
    t = re.sub(r"^\(\d+\+?\) ", "", t)
    for c, tit, icono, color, nombre in VENTANAS:
        if (c and not re.search(c, clase, re.I)) or (tit and not re.search(tit, t)):
            continue
        if nombre is None:
            nombre = re.sub(r" - YouTube$", "", t)
            m = re.match(r"[\w.-]+@[\w.-]+: ?(.*)", nombre)
            if m:
                carpeta = m[1].rstrip("/").rsplit("/", 1)[-1]
                nombre = "Terminal" + ("" if carpeta in ("", "~") else f" · {carpeta}")
        return icono, color, corto(nombre or clase)
    return "󰖯", "#c0caf5", corto(t or clase or tr("Ventana"))


# ---------- Estado del equipo ----------

def sensor_cpu():
    for h in Path("/sys/class/hwmon").glob("hwmon*"):
        try:
            if (h / "name").read_text().strip() in ("coretemp", "k10temp", "zenpower"):
                return h / "temp1_input"
        except OSError:
            pass


class Equipo:
    def __init__(self):
        self.sensor, self.desde, self.caliente, self.grados = sensor_cpu(), None, False, 0
        self.baterias = [b for b in Path("/sys/class/power_supply").glob("BAT*")]
        self.red, self.fallos, self.sin_red, self.t_red = None, 0, False, 0
        self.cpu, self.uso = None, 0.0

    def calor(self, ahora):
        try:
            self.grados = int(self.sensor.read_text()) // 1000
        except (OSError, ValueError, AttributeError):
            return False
        if self.grados >= CALOR:
            self.desde = self.desde or ahora
            if ahora - self.desde >= CALOR_SEGUNDOS:
                self.caliente = True
        else:
            self.desde = None
            if self.grados < FRESCO:
                self.caliente = False
        return self.caliente

    def bateria(self):
        for b in self.baterias:
            try:
                n, estado = int((b / "capacity").read_text()), (b / "status").read_text().strip()
            except (OSError, ValueError):
                continue
            if estado == "Discharging" and n <= BATERIA:
                return n

    def internet(self, ahora):
        """Sin bloquear la barra; hacen falta dos fallos seguidos para avisar."""
        if self.red is None:
            if ahora - self.t_red >= 10:
                self.t_red = ahora
                try:
                    self.red = subprocess.Popen(["nmcli", "-t", "networking", "connectivity"],
                                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                except OSError:
                    self.t_red = ahora + 1e9
        elif self.red.poll() is not None:
            r = self.red.stdout.read().strip()
            self.red.stdout.close()
            self.red = None
            self.fallos = self.fallos + 1 if r in ("none", "limited", "portal") else 0
            self.sin_red = self.fallos >= 2
        return self.sin_red

    def disco(self):
        d = os.statvfs(Path.home())
        libres = d.f_bavail * d.f_frsize / 1e9
        return libres if libres < DISCO_GB else None

    def carga(self):
        with open("/proc/stat") as f:
            n = list(map(int, f.readline().split()[1:9]))
        total, libre = sum(n), n[3] + n[4]
        if self.cpu and total > self.cpu[0]:
            self.uso = 0.7 * self.uso + 30 * (1 - (libre - self.cpu[1]) / (total - self.cpu[0]))
        self.cpu = total, libre
        return self.uso


# ---------- Claude ----------

def vivo(pid):
    return not pid or os.path.exists(f"/proc/{pid}")


class Claude:
    def __init__(self):
        self.titulos = {}

    def sesiones(self, activa, clientes, ahora):
        res = {}
        for f in DIR.glob("claude/*.json"):
            d = leer(f)
            if not d:
                continue
            if not vivo(d.get("pid")):
                f.unlink(missing_ok=True)
                continue
            dire = d.get("direccion")
            if d["estado"] in ("fin", "error") and activa and dire == activa:
                d["estado"] = "visto"
                guardar(f, d)
            if d["estado"] == "trabajando":
                # Si se interrumpe con Esc no hay aviso: el título deja de girar.
                t = next((c["title"] for c in clientes if c["address"] == dire), None)
                previo = self.titulos.get(f.name)
                if previo is None or previo[0] != t or previo[2] != d["hora"]:
                    self.titulos[f.name] = previo = (t, ahora, d["hora"])
                if t is not None and ahora - previo[1] > 20:
                    d["estado"] = "quieto"
            res[f.name] = d
        return res


# ---------- Pendientes (calendario del sistema, con Agenda.py) ----------

def agenda(sincronizar=True):
    """Guarda las citas con hora de las próximas 24 h. Cada 5 min pide lo nuevo a los servidores."""
    import datetime as dt
    from Agenda import Agenda as Fuente
    ahora, hoy, g = time.time(), dt.date.today(), Fuente()
    citas = [{"t": c["t"], "texto": c["texto"], "id": c["id"]} for c in g.citas(hoy, hoy + dt.timedelta(days=2))
             if c["t"] and ahora - 600 <= c["t"] <= ahora + 86400]
    guardar(DIR / "agenda.json", citas)
    guardar(DIR / "tareas.json", [{"texto": t["texto"], "vence": t["vence"].isoformat()} for t in g.tareas() if t["vence"] and t["vence"] <= hoy])
    marca = DIR / "sincronizado"
    if sincronizar and (not marca.exists() or ahora - marca.stat().st_mtime > 300):
        marca.touch()
        try:
            g.subir_tareas()
        except Exception as e:
            print(e, file=sys.stderr)
        g.sincronizar()
        time.sleep(12)                          # si se va antes, el servicio se apaga a medias
        agenda(sincronizar=False)


def crear_pendiente(texto, t):
    from Agenda import Agenda as Fuente
    Fuente().crear_cita(texto, t=t)
    agenda(sincronizar=False)


class Agenda:
    proceso = None

    def proxima(self, ahora, vistos):
        f = DIR / "agenda.json"
        try:
            vieja = ahora - f.stat().st_mtime > 120
        except OSError:
            vieja = True
        if self.proceso and self.proceso.poll() is not None:
            self.proceso = None
        if vieja and not self.proceso and ahora - getattr(self, "ultimo", 0) > 60:
            self.ultimo = ahora
            self.proceso = subprocess.Popen(["timeout", "30", "/usr/bin/python3", __file__, "agenda"],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for c in leer(f, []):
            if -300 <= c["t"] - ahora <= CITA_MINUTOS * 60 and f"cita{c['id']}{c['t']}".replace("/", "_") not in vistos:
                return c


# ---------- Temporizador ----------

RELOJ = DIR / "temporizador.json"


SONIDO = "/usr/share/sounds/freedesktop/stereo/complete.oga"       # al terminar el trabajo y el descanso


def notificar(titulo, texto, sonido=False):
    if sonido:                                  # con «No molestar» no suena
        subprocess.Popen(["sh", "-c", '[ "$(timeout 3 swaync-client -D -sw)" = true ] || exec paplay "$1"', "sh", SONIDO],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.Popen(["notify-send", "-a", "Gatico", "-i", "alarm-clock", "--", titulo, texto],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def reloj(ahora):
    """Devuelve (fase, segundos, en pausa) y cambia de fase al acabar."""
    d = leer(RELOJ)
    if not d:
        return None
    if d.get("pausa") is not None:
        return d["fase"], d["pausa"], True
    if d["fin"] > ahora:
        return d["fase"], d["fin"] - ahora, False
    with open(DIR / "cerrojo", "w") as c:      # hay una copia por barra: avisa solo una
        fcntl.flock(c, fcntl.LOCK_EX)
        d = leer(RELOJ)
        if d and d.get("pausa") is None and d["fin"] <= ahora:
            if d["fase"] == "trabajo" and ahora - d["fin"] < 60:
                guardar(RELOJ, {"fase": "descanso", "fin": ahora + DESCANSO * 60})
                notificar(tr("¡A estirarse!"), tr("Terminó el tiempo de trabajo. Descansa {} minutos.").format(DESCANSO), sonido=True)
            else:
                RELOJ.unlink(missing_ok=True)
                if d["fase"] == "descanso":
                    notificar(tr("Se acabó el descanso"), tr("Haz clic en el texto del gatico para empezar otra vez."), sonido=True)
    return None


def temporizador(orden):
    d, ahora = leer(RELOJ), time.time()
    if orden == "quitar":
        RELOJ.unlink(missing_ok=True)
    elif orden == "pausa":
        if d and d.get("pausa") is not None:
            guardar(RELOJ, {"fase": d["fase"], "fin": ahora + d["pausa"]})
        elif d:
            guardar(RELOJ, {**d, "pausa": max(1, d["fin"] - ahora)})
    else:
        guardar(RELOJ, {"fase": "trabajo", "fin": ahora + float(orden) * 60})


# ---------- Barra ----------

def avisos(eq, sesiones, activa, cita, sin_red, vistos, ahora):
    """Lista ordenada de (clave, icono, color, texto, voz, clic, extra)."""
    r = []
    if eq.calor(ahora):
        g = eq.grados
        r.append(("calor", "󰔏", "#ff6b6b", tr("CPU a {} °C hace rato").format(g), tr("¡Uf, qué calor! {} °C").format(g), tr("abrir el monitor"), None))
    n = eq.bateria()
    if n is None:
        (DIR / "visto-bateria").unlink(missing_ok=True)
    elif "bateria" not in vistos:
        r.append(("bateria", "󰂃", "#ff6b6b", tr("Batería al {} %").format(n), tr("¡Me apago! Queda {} %").format(n), tr("quitar el aviso"), None))
    if sin_red:
        r.append(("red", "󰤮", "#ff9e64", tr("Sin internet"), tr("¿Y el internet? No hay"), tr("abrir el panel de wifi"), None))
    libres = eq.disco()
    if libres is not None and "disco" not in vistos:
        r.append(("disco", "󰋊", "#ff9e64", tr("Disco: quedan {:.0f} GB").format(libres), tr("¡No quepo! Quedan {:.0f} GB").format(libres),
                  tr("ver qué ocupa espacio"), None))
    fuera = [s for s in sesiones.values() if s.get("direccion") != activa or not activa]
    for estado, icono, color, texto, voz in (
            ("espera", "󰚩", "#ffd166", tr("Claude: te espera"), tr("Claude pregunta, ¡ven!")),
            ("error", "󰚩", "#ff6b6b", tr("Claude: se detuvo"), tr("Claude se tropezó, ¡ven!")),
            ("fin", "󰄬", "#a6e3a1", tr("Claude: terminó"), tr("Claude ya terminó, ¡ven!")),
            ("trabajando", "󰚩", "#d8b4fe", tr("Claude: trabajando…"), tr("Claude anda trabajando…"))):
        if estado == "trabajando" and cita:
            m = round((cita["t"] - ahora) / 60)
            t = corto(cita["texto"], 16)
            cuando = tr("en {} min").format(m) if m > 0 else tr("ahora")
            r.append(("cita", "󰃰", "#7dcfff", f"{t} {cuando}", tr("{} {}, ¡corre!").format(t, cuando), tr("abrir el calendario"),
                      f"cita{cita['id']}{cita['t']}"))
        s = [x for x in fuera if x["estado"] == estado]
        if s:
            s = max(s, key=lambda x: x["hora"])
            r.append(("claude", icono, color, texto, voz, tr("ir a su terminal"), s.get("direccion")))
    return r


def gatico(uso):
    if PASEO.exists():
        return tr("me fui a pasear")
    return tr("zzz… todo tranquilo") if uso < 8 else tr("¡uf, cuánto trabajo!") if uso > 50 else tr("aquí, haciendo ejercicio")


def barra():
    padre = os.getppid()
    (DIR / "claude").mkdir(parents=True, exist_ok=True)
    eventos = None
    import AvisosAgenda
    from Ventanita import escribir_avisos
    apps = {}
    eq, cl, ag, ultimo, actual = Equipo(), Claude(), Agenda(), None, None
    while os.getppid() == padre:
        ahora = time.time()
        AvisosAgenda.revisar(ahora)
        v = hypr("j/activewindow") or {}
        activa = v.get("address")
        clientes = hypr("j/clients")
        if clientes is not None and escribir_avisos(DIR, clientes, apps):
            subprocess.run(["pkill", "-RTMIN+12", "-x", "waybar"])      # iconos de Ventanita.py
        clientes = clientes or []
        sesiones = cl.sesiones(activa, clientes, ahora)
        vistos = {f.name[6:] for f in DIR.glob("visto-*")}
        lista = avisos(eq, sesiones, activa, ag.proxima(ahora, vistos), eq.internet(ahora), vistos, ahora)
        uso, crono = eq.carga(), reloj(ahora)

        if lista:
            clave, icono, color, texto, voz, clic, extra = lista[0]
            texto, clase = voz if VOZ else texto, "aviso"
            if clave == "cita" or color == "#d8b4fe":
                clase = "suave"
        else:
            clave, clic, extra, clase = "menu", tr("temporizador y pendientes"), None, "ventana"
            if activa:
                icono, color, texto = ventana(v, sesiones)
            else:
                icono, color, texto = "󰄛", "#ff9e64", gatico(uso) if VOZ else tr("Escritorio")
        salida = ""
        if crono:
            fase, seg, pausa = crono
            seg = int(seg)
            c, i = ("#a6e3a1", "󰅶") if fase == "descanso" else ("#ffd166", "󰔛")
            salida = f'<span color="{c}">{"󰏤" if pausa else i} {seg // 60:02}:{seg % 60:02}</span>  '
        salida += f'<span color="{color}">{icono}</span> {html.escape(texto)}'
        pista = [html.escape(re.sub(r"^[◐◑◒◓✳·] ", "", v["title"]))] if activa and v.get("title") else []
        pista += [tr("También: ") + html.escape(a[3]) for a in lista[1:]]
        pista.append(tr("Clic: {}").format(clic) + ("" if clave == "menu" else tr("\nClic derecho: temporizador y pendientes")))
        linea = json.dumps({"text": salida, "class": clase, "tooltip": "\n".join(pista)}, ensure_ascii=False)
        if linea != ultimo:
            print(linea, flush=True)
            ultimo = linea
        if (clave, extra) != actual:
            actual = clave, extra
            guardar(DIR / "actual.json", {"clave": clave, "extra": extra})

        # Espera un segundo, o menos si cambia la ventana activa.
        if eventos is None:
            try:
                eventos = socket.socket(socket.AF_UNIX)
                eventos.connect(str(RUN / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"] / ".socket2.sock"))
            except (OSError, KeyError):
                eventos = None
        fin = time.monotonic() + 1
        while (resta := fin - time.monotonic()) > 0:
            if eventos is None:
                time.sleep(resta)
            elif select.select([eventos], [], [], resta)[0]:
                datos = eventos.recv(65536)
                if not datos:
                    eventos.close()
                    eventos = None
                elif b"activewindow>>" in datos:
                    break


def lanzar(*orden):
    subprocess.Popen(orden, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def descartar(clave):
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f"visto-{clave.replace('/', '_')}").touch()


def clic():
    a = leer(DIR / "actual.json", {"clave": "menu"})
    clave, extra = a["clave"], a.get("extra")
    if clave == "calor":
        lanzar("gnome-system-monitor")
    elif clave == "bateria":
        descartar("bateria")
    elif clave == "red":
        lanzar(str(AQUI / "WifiPanel.py"))
    elif clave == "disco":
        descartar("disco")
        lanzar("baobab")
    elif clave == "claude" and extra:
        subprocess.run(["hyprctl", "dispatch", f'hl.dsp.focus({{ window = "address:{extra}" }})'],
                       stdout=subprocess.DEVNULL)
    elif clave == "cita":
        descartar(extra)
        lanzar("gnome-calendar")
    else:
        os.execv(sys.executable, [sys.executable, str(AQUI / "MenuGatico.py")])


def main():
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    if orden == "clic":
        clic()
    elif orden == "agenda":
        agenda()
    elif orden == "temporizador":
        temporizador(sys.argv[2] if len(sys.argv) > 2 else str(TRABAJO))
    else:
        barra()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
