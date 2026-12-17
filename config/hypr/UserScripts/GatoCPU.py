#!/usr/bin/env python3
"""Gatico de la barra: corre según el uso de la CPU y se duerme si está tranquila.
Con un clic (Mascota.sh alternar) sale a pasear y en la barra queda su huella.
Dibujos de RunCat (Kyome22), tomados de win0err/gnome-runcat (GPL-3)."""
import json, os, subprocess, time
from Traduccion import con_iconos, tr

DUERME, DESPIERTA = 6, 10      # % de CPU: se duerme por debajo / despierta por encima
LENTO, RAPIDO = 4, 20          # dibujos por segundo con poca / mucha CPU
CORRE = [chr(0xE900 + i) for i in range(5)]
DORMIDO = chr(0xE905)
HUELLA = chr(0xF03E9)
ACTIVA = os.path.expanduser(os.environ.get("GATO_ACTIVA", "~/.local/share/mascota/activa"))
MASCOTA = "^/usr/bin/python3 .*/oneko.py"

BARRA = os.getppid()

def paseando():
    """Mascota.sh crea ACTIVA al sacarlo; si el gato se cerró solo, vuelve a la barra."""
    if os.getppid() != BARRA:        # la barra se cerró
        raise SystemExit
    try:
        reciente = time.time() - os.stat(ACTIVA).st_mtime < 5
    except OSError:
        return False
    return reciente or subprocess.run(["pgrep", "-f", MASCOTA], stdout=subprocess.DEVNULL).returncode == 0

def leer():
    with open("/proc/stat") as f:
        n = list(map(int, f.readline().split()[1:9]))
    return sum(n), n[3] + n[4]          # total, inactivo

def mostrar(texto, clase, uso):
    estado = {"dormido": tr("durmiendo"), "fuera": tr("de paseo")}.get(clase, tr("corriendo"))
    clic = tr("volver a la barra") if clase == "fuera" else tr("sacarlo a pasear")
    print(json.dumps({"text": texto, "class": clase,
                      "tooltip": con_iconos(tr("CPU {:.0f} % · gatico {}\nClic: {}").format(uso, estado, clic), "󰄛", "󰏩")}), flush=True)

def main():
    total, libre = leer()
    time.sleep(0.5)
    uso, marca, dormido, i, primera = 0.0, 0.0, False, 0, True
    while True:
        if paseando():
            mostrar(HUELLA, "fuera", uso)
            while paseando():
                time.sleep(0.5)
            total, libre = leer()
            marca, dormido = time.monotonic(), False
        ahora = time.monotonic()
        if ahora - marca >= 1:
            t, l = leer()
            if t > total:
                actual = 100 * (1 - (l - libre) / (t - total))
                uso = actual if primera else 0.5 * uso + 0.5 * actual
                primera = False
            total, libre, marca = t, l, ahora
            antes = dormido
            dormido = uso < (DESPIERTA if dormido else DUERME)
            if dormido and not antes:
                mostrar(DORMIDO, "dormido", uso)
        if dormido:
            time.sleep(0.3)
            continue
        mostrar(CORRE[i], "fuerte" if uso >= 75 else "corre", uso)
        i = (i + 1) % 5
        time.sleep(1 / (LENTO + (RAPIDO - LENTO) * min(uso, 100) / 100))

try:
    main()
except (KeyboardInterrupt, BrokenPipeError):
    pass
