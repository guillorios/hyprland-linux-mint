#!/usr/bin/python3
"""Visualizadores a los lados de la cancion.  Visualizador.py izq | der (en espejo)
Solo trabajan mientras la cancion esta en la barra (aviso de Musica.py)."""
import os, signal, subprocess, sys, tempfile, time
import Barras

DE_PIE = Barras.de_pie(0)          # a un lado caben la mitad
BARRAS = 10 if DE_PIE else 20
COLORES = ("ff1f6b ff1f8f ff24b4 ff2bd9 f03cff d048ff b054ff 9560ff 7a6cff 5f7bff "
           "458dff 2ba2ff 14b8ff 00cfff 00e5f5 00f0d0 00f7a6 1dfc7c 5aff50 9dff2e").split()[::2 if DE_PIE else 1]
# Altura (0-7) para cada nivel de cava (0-20): mas baja = menos sensible
ALTURAS = [0, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 6, 6, 6, 7]
VISIBLE = os.environ["XDG_RUNTIME_DIR"] + "/musica-barra/visible"
CONF = f"""[general]
framerate = 30
bars = {BARRAS}
lower_cutoff_freq = 50
higher_cutoff_freq = 8000
[input]
method = pulse
source = auto
[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = 20
[smoothing]
noise_reduction = 60
"""
espejo = (sys.argv[1:] == ["der"]) != DE_PIE      # de pie, el texto se lee de abajo arriba
padre = os.getppid()
cava = None


def salir(*_):
    if cava:
        cava.kill()
    os._exit(0)


signal.signal(signal.SIGTERM, salir)
signal.signal(signal.SIGINT, salir)


def sonar(conf):
    """Dibuja hasta que la cancion se esconda."""
    global cava
    cava = subprocess.Popen(["cava", "-p", conf], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    antes, revisar = None, 0
    for linea in cava.stdout:
        ahora = time.monotonic()
        if ahora > revisar:
            revisar = ahora + 0.5
            if not os.path.exists(VISIBLE) or os.getppid() != padre:
                break
        if linea == antes:
            continue
        antes = linea
        try:
            v = [int(x) for x in linea.strip().strip(";").split(";")]
        except ValueError:
            continue
        s = [f"<span color='#{c}'>{'▁▂▃▄▅▆▇█'[ALTURAS[min(n, 20)]]}</span>" for n, c in zip(v, COLORES)]
        print("".join(reversed(s) if espejo else s), flush=True)
    cava.kill()
    cava.wait()
    cava = None


with tempfile.NamedTemporaryFile("w", suffix=".conf") as f:
    f.write(CONF)
    f.flush()
    try:
        print("", flush=True)
        while os.getppid() == padre:
            if os.path.exists(VISIBLE):
                sonar(f.name)
                print("", flush=True)
            time.sleep(0.5)
    except BrokenPipeError:
        salir()
