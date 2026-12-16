#!/usr/bin/python3
"""Campanitas de los avisos, tan fuertes como la musica: las del sistema casi no se oyen.

Sonido.py agenda | descanso     con «No molestar» no suena. Se crean la primera vez en ~/.cache/gatico/sonidos.
Su volumen se cambia en el panel de volumen (Volumen.py).
"""
import array
import json
import math
import os
import subprocess
import sys
import wave
from pathlib import Path

DIR = Path.home() / ".cache/gatico/sonidos"
AJUSTE = Path.home() / ".config/escritorio/avisos.json"          # {"volumen": 0 a 100, "mudo": false}
VERSION, RITMO = 2, 44100
FUERZA = 0.6                # 0.1 es suave; 0.3, como una cancion
# (segundo en que empieza, nota en Hz)
NOTAS = {
    "agenda": [(0, 659.3), (0.16, 830.6), (0.32, 987.8), (0.95, 659.3), (1.11, 830.6), (1.27, 987.8)],
    "descanso": [(0, 1046.5), (0.28, 784.0), (0.56, 659.3), (0.84, 523.3)],
    "prueba": [(0, 659.3), (0.16, 830.6), (0.32, 987.8)],
}
SILENCIO = 0.35             # los audifonos Bluetooth tardan en despertar y se comen el comienzo


def ajuste():
    """(volumen, mudo)"""
    try:
        d = json.loads(AJUSTE.read_text())
        return max(0, min(100, int(d["volumen"]))), bool(d["mudo"])
    except (OSError, ValueError, KeyError, TypeError):
        return 100, False


def guardar_ajuste(volumen, mudo):
    AJUSTE.parent.mkdir(parents=True, exist_ok=True)
    tmp = AJUSTE.with_suffix(f".{os.getpid()}")
    tmp.write_text(json.dumps({"volumen": volumen, "mudo": mudo}))
    tmp.replace(AJUSTE)


def crear(nombre, ruta):
    notas = NOTAS[nombre]
    largo = int((SILENCIO + notas[-1][0] + 1.1) * RITMO)
    s = [0.0] * largo
    for ini, hz in notas:
        a = int((SILENCIO + ini) * RITMO)
        for parcial, peso, caida in ((1, 1.0, 4.0), (2, 0.45, 6.0), (3, 0.18, 9.0)):
            w = 2 * math.pi * hz * parcial / RITMO
            for i in range(min(largo - a, RITMO)):
                t = i / RITMO
                s[a + i] += peso * min(1, t / 0.004) * min(1, (1 - t) / 0.05) * math.exp(-caida * t) * math.sin(w * i)
    paso, tramo = RITMO // 20, RITMO // 5
    fuerte = max(math.sqrt(sum(x * x for x in s[i:i + tramo]) / tramo) for i in range(0, largo - tramo, paso))
    datos = array.array("h", (int(31000 * math.tanh(x * FUERZA / fuerte)) for x in s))      # tanh: sin chasquidos
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(f".{os.getpid()}")
    with wave.open(str(tmp), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RITMO)
        f.writeframes(datos.tobytes())
    tmp.replace(ruta)


def sonar(nombre):
    """Vuelve enseguida; el sonido sigue solo."""
    return subprocess.Popen([sys.executable, __file__, nombre], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(nombre):
    volumen, mudo = ajuste()
    if mudo or not volumen:
        return
    try:
        if nombre != "prueba" and subprocess.run(["swaync-client", "-D", "-sw"], capture_output=True, text=True, timeout=3).stdout.strip() == "true":
            return
    except (OSError, subprocess.SubprocessError):
        pass
    ruta = DIR / f"{nombre}-{VERSION}.wav"
    if not ruta.exists():
        crear(nombre, ruta)
    os.execlp("paplay", "paplay", f"--volume={65536 * volumen // 100}", "--property=media.role=event", str(ruta))


if __name__ == "__main__" and sys.argv[1:] and sys.argv[1] in NOTAS:
    main(sys.argv[1])
