#!/usr/bin/python3
"""Ecualizador de 10 bandas para todo lo que suena, con el filter-chain de PipeWire.

Ecualizador.py encender | apagar | iniciar | estado
  iniciar   al entrar en la sesion: solo si quedo encendido

La salida elegida (parlantes, audifonos...) no cambia: los programas se llevan al ecualizador y este suena por
la salida de siempre. Por eso el volumen y las teclas siguen igual, y si el ecualizador se cierra, el sonido
vuelve directo. Los programas con una salida elegida a mano no se tocan.
"""
import cmath
import fcntl
import json
import math
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

BANDAS = [32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
TOPE = 12
NOMBRE, SALIDA = "ecualizador", "ecualizador.salida"
GUARDADO = Path.home() / ".config/hypr/ecualizador.json"
CORRE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
CONF, CANDADO = CORRE / "ecualizador.conf", CORRE / "ecualizador.pid"
ESTILOS = {
    "Plano": [0] * 10,
    "Graves": [7, 6, 4.5, 2, 0, 0, 0, 0, 0, 0],
    "Agudos": [0, 0, 0, 0, 0, 0, 1.5, 3.5, 5, 6],
    "Voz": [-4, -3, -1, 1, 3, 4, 4, 2.5, 0, -1],
    "Pop": [-1, 0, 2, 3, 3.5, 2.5, 0, -1, -1, -0.5],
    "Rock": [5, 4, 2.5, 0, -1.5, -1, 1, 3, 4, 4.5],
    "Electrónica": [6, 5, 2, 0, -2, 0, 1, 2, 4, 5],
    "Noche": [-6, -4, -1.5, 0, 1.5, 2, 1.5, 0, -2, -4],
}


# ---------------- Calculos ----------------
def filtro(i):
    """(tipo, frecuencia, Q) de cada banda."""
    return ("bq_lowshelf" if i == 0 else "bq_highshelf" if i == 9 else "bq_peaking", BANDAS[i], 0.71 if i in (0, 9) else 1.41)


def respuesta(ganancias, f, muestreo=48000):
    """Decibelios que suma el conjunto en la frecuencia f (formulas del Audio EQ Cookbook)."""
    z, total = cmath.exp(-2j * math.pi * f / muestreo), 0.0
    for i, g in enumerate(ganancias):
        if not g:
            continue
        tipo, f0, q = filtro(i)
        a, w = 10 ** (g / 40), 2 * math.pi * f0 / muestreo
        c, al = math.cos(w), math.sin(w) / (2 * q)
        if tipo == "bq_peaking":
            b, d = (1 + al * a, -2 * c, 1 - al * a), (1 + al / a, -2 * c, 1 - al / a)
        else:
            s, r = (1 if tipo == "bq_lowshelf" else -1), 2 * math.sqrt(a) * al
            b = (a * ((a + 1) - s * (a - 1) * c + r), s * 2 * a * ((a - 1) - s * (a + 1) * c), a * ((a + 1) - s * (a - 1) * c - r))
            d = ((a + 1) + s * (a - 1) * c + r, -s * 2 * ((a - 1) + s * (a + 1) * c), (a + 1) + s * (a - 1) * c - r)
        total += 20 * math.log10(abs((b[0] + b[1] * z + b[2] * z * z) / (d[0] + d[1] * z + d[2] * z * z)))
    return total


def previo(ganancias):
    """Cuanto hay que bajar el conjunto para que lo que se sube no distorsione (1 = nada)."""
    pico = max(respuesta(ganancias, 20 * 1000 ** (k / 90)) for k in range(91))
    return 10 ** (-max(0, pico) / 20)


# ---------------- Guardado ----------------
def leer():
    try:
        d = json.loads(GUARDADO.read_text())
        g = [max(-TOPE, min(TOPE, float(x))) for x in d["bandas"]]
        if len(g) == 10:
            return bool(d["encendido"]), g
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return False, [0.0] * 10


def guardar(encendido, ganancias):
    tmp = GUARDADO.with_suffix(".tmp")
    tmp.write_text(json.dumps({"encendido": encendido, "bandas": ganancias}))
    tmp.replace(GUARDADO)


# ---------------- PipeWire ----------------
def salida(*orden):
    try:
        return subprocess.run(orden, capture_output=True, text=True, timeout=4, env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def lista(que):
    try:
        return json.loads(salida("pactl", "-f", "json", "list", que))
    except ValueError:
        return []


def controles(ganancias):
    c = {"previo:Gain 1": previo(ganancias)}
    c.update({f"b{i}:Gain": g for i, g in enumerate(ganancias)})
    return c


def aplicar(ganancias):
    """Cambia las bandas en vivo, sin cortes. False si el ecualizador no esta corriendo."""
    nodo = next((s["properties"].get("object.id") for s in lista("sinks") if s["name"] == NOMBRE), None)
    if not nodo:
        return False
    p = " ".join(f'"{k}" {v:.4f}' for k, v in controles(ganancias).items())
    salida("pw-cli", "set-param", str(nodo), "Props", "{ params = [ " + p + " ] }")
    return True


def configuracion(ganancias):
    nodos = [f'{{ type = builtin name = previo label = mixer control = {{ "Gain 1" = {previo(ganancias):.4f} }} }}']
    for i, g in enumerate(ganancias):
        tipo, f, q = filtro(i)
        nodos.append(f'{{ type = builtin name = b{i} label = {tipo} control = {{ "Freq" = {f}.0 "Q" = {q} "Gain" = {g:.2f} }} }}')
    uniones = ['{ output = "previo:Out" input = "b0:In" }'] + [f'{{ output = "b{i}:Out" input = "b{i + 1}:In" }}' for i in range(9)]
    sep = "\n          "
    return f"""# Lo escribe Ecualizador.py cada vez que se enciende
context.properties = {{ log.level = 0 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }}
context.modules = [
  {{ name = libpipewire-module-rt args = {{ }} flags = [ ifexists nofail ] }}
  {{ name = libpipewire-module-protocol-native }}
  {{ name = libpipewire-module-client-node }}
  {{ name = libpipewire-module-adapter }}
  {{ name = libpipewire-module-filter-chain
    args = {{
      node.description = "Ecualizador"
      media.name = "Ecualizador"
      filter.graph = {{
        nodes = [
          {sep.join(nodos)}
        ]
        links = [
          {sep.join(uniones)}
        ]
        inputs = [ "previo:In 1" ]
        outputs = [ "b9:Out" ]
      }}
      audio.channels = 2
      audio.position = [ FL FR ]
      capture.props = {{ node.name = "{NOMBRE}" media.class = Audio/Sink priority.session = 1 priority.driver = 1 }}
      playback.props = {{ node.name = "{SALIDA}" node.passive = true state.restore-target = false state.restore-props = false }}
    }}
  }}
]
"""


def traer():
    """Lleva al ecualizador lo que suena por la salida de siempre."""
    sinks = {s["index"]: s["name"] for s in lista("sinks")}
    normal = salida("pactl", "get-default-sink").strip()
    if NOMBRE not in sinks.values() or normal == NOMBRE:
        return
    for p in lista("sink-inputs"):
        if sinks.get(p["sink"]) == normal and p["properties"].get("node.name") != SALIDA:
            salida("pactl", "move-sink-input", str(p["index"]), NOMBRE)


def servicio():
    """Mantiene vivo el filtro y le va pasando los programas que empiezan a sonar."""
    candado = open(CANDADO, "a+")
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return                                        # ya hay uno
    candado.truncate(0)
    candado.write(str(os.getpid()))
    candado.flush()
    CONF.write_text(configuracion(leer()[1]))
    morir = lambda: __import__("ctypes").CDLL(None).prctl(1, signal.SIGTERM)      # si este se cierra, el filtro tambien
    filtro_ = subprocess.Popen(["pipewire", "-c", str(CONF)], preexec_fn=morir, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    oir = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, text=True, preexec_fn=morir, env={**os.environ, "LC_ALL": "C"})

    def salir(*_):
        filtro_.terminate()
        oir.terminate()
        sys.exit(0)
    signal.signal(signal.SIGTERM, salir)
    signal.signal(signal.SIGINT, salir)
    for _ in range(40):
        if any(s["name"] == NOMBRE for s in lista("sinks")):
            break
        time.sleep(.1)
    aplicar(leer()[1])
    traer()
    for linea in oir.stdout:
        if filtro_.poll() is not None:
            break
        if ("'new' on sink-input" in linea) or ("'change' on server" in linea):
            time.sleep(.05)
            traer()
    salir()


def vivo():
    try:
        with open(CANDADO) as f:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            return 0
    except BlockingIOError:
        return int(CANDADO.read_text() or 0)
    except OSError:
        return 0


def encender():
    if not vivo():
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "servicio"], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def apagar():
    pid = vivo()
    if pid:
        os.kill(pid, signal.SIGTERM)


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if orden == "servicio":
        servicio()
    elif orden in ("encender", "apagar"):
        guardar(orden == "encender", leer()[1])
        encender() if orden == "encender" else apagar()
    elif orden == "iniciar":
        if leer()[0]:
            encender()
    else:
        print("encendido" if vivo() else "apagado")
