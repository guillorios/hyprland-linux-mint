#!/usr/bin/python3
"""Luces de los teclados para jugar.   LucesJuego.py juego|normal|alternar|estado|grabar

Portatil (Acer, modulo facer): 4 zonas. Jugando, solo la de WASD y la de las flechas; si no, un color fijo en cada una.
USB (EVision 320F:5000, de 60 %): tecla por tecla, con OpenRGB; si no, el efecto que se
guardo con «grabar» (el que tenga puesto el teclado en ese momento) o, sin ninguno, la ola.
"""
import os
import re
import select
import shutil
import subprocess
import sys
import time
from pathlib import Path

MARCA = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "luces-juego"
ROJO, VERDE, AZUL, MORADO, NADA = "FF0000", "00FF00", "0000FF", "FF00FF", "000000"

# ---- portatil: zonas de izquierda a derecha
ZONAS_JUEGO = [ROJO, NADA, AZUL, NADA]           # la 1 tiene WASD y la 3 las flechas
ZONAS_NORMAL = ["FF0080", "A000FF", "0040FF", "00C8FF"]      # rosa, violeta, azul y celeste
ZONAS, EFECTO = Path("/dev/acer-gkbbl-static-0"), Path("/dev/acer-gkbbl-0")

# ---- USB: 6 filas de 21 luces, de izquierda a derecha
TECLAS = {
    ROJO: [21, 44, 64, 65, 66],                  # Esc W A S D
    VERDE: [84, *range(96, 105)],                # Shift izquierdo y derecho
    AZUL: [55, 56, 76, 77],                      # Enter
    MORADO: range(108, 113),                     # espacio
}
OPENRGB = Path.home() / ".local/share/openrgb"
GUARDADO = Path.home() / ".config/hypr/luces-usb"          # 8 numeros: efecto, brillo, velocidad, direccion, al azar, color
EMPEZAR, TERMINAR, LEER, ESCRIBIR = 1, 2, 5, 6


def nodos():
    """Carpetas en /sys/class/hidraw de este teclado USB (tiene dos)."""
    return [h for h in Path("/sys/class/hidraw").glob("*") if "0000320F:00005000" in (h / "device/uevent").read_text()]


def portatil(zonas):
    if not (os.access(ZONAS, os.W_OK) and os.access(EFECTO, os.W_OK)):
        return
    for i, c in enumerate(zonas):
        ZONAS.write_bytes(bytes([1 << i]) + bytes.fromhex(c))
        time.sleep(.05)
    EFECTO.write_bytes(bytes([0, 0, 100, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0]))     # fijo, brillo 100


def usb(*orden):
    """OpenRGB encerrado: sin red y viendo solo este teclado."""
    aparatos = [f"/dev/{h.name}" for h in nodos()]
    if not aparatos or not shutil.which("bwrap") or not (OPENRGB / "squashfs-root/AppRun").exists():
        return
    caja = ["bwrap", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
            "--ro-bind", "/etc", "/etc", "--ro-bind", "/sys", "/sys", "--ro-bind", "/run/udev", "/run/udev", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--ro-bind", OPENRGB, OPENRGB, "--bind", OPENRGB / "home", OPENRGB / "home",
            "--tmpfs", OPENRGB / "home/.config/OpenRGB/logs", "--unshare-all", "--die-with-parent",
            "--setenv", "HOME", OPENRGB / "home", "--setenv", "XDG_CONFIG_HOME", OPENRGB / "home/.config", "--setenv", "QT_QPA_PLATFORM", "offscreen",
            "--unsetenv", "DISPLAY", "--unsetenv", "WAYLAND_DISPLAY"]
    for n in aparatos:
        caja += ["--dev-bind", n, n]
    r = subprocess.run([str(x) for x in (*caja, OPENRGB / "squashfs-root/AppRun", "--noautoconnect", "-d", "0", *orden)],
                       capture_output=True, text=True, timeout=30)
    # aunque rechace la orden sale con 0: se mira lo que dice
    if r.returncode or re.search(r"Wrong number|Please provide|[Ee]rror|[Ii]nvalid|not found|not supported|No device", r.stdout + r.stderr):
        sys.exit(f"OpenRGB: {r.returncode}\n{r.stdout[-800:]}{r.stderr[-800:]}")


class Teclado:
    """Habla directo con el teclado USB para leer o poner su efecto; OpenRGB no sabe leerlo."""
    def __enter__(self):
        self.f = None
        for h in nodos():
            if b"\x06\x1c\xff" in (h / "device/report_descriptor").read_bytes():
                self.f = os.open(f"/dev/{h.name}", os.O_RDWR | os.O_NONBLOCK)
                return self
        return None

    def __exit__(self, *_):
        if self.f is not None:
            os.close(self.f)

    def pedir(self, orden, datos=b"", n=0):
        p = bytearray(64)
        p[0], p[3], p[4] = 4, orden, n or len(datos)
        p[8:8 + len(datos)] = datos
        p[1:3] = sum(p[3:]).to_bytes(2, "little")
        while select.select([self.f], [], [], 0)[0]:
            os.read(self.f, 64)
        os.write(self.f, bytes(p))
        while select.select([self.f], [], [], .5)[0]:
            r = os.read(self.f, 64)
            if r[0] == 4 and r[3] == orden:
                return r
        sys.exit("El teclado USB no respondio")

    def efecto(self):
        return self.pedir(LEER, n=8)[8:16]

    def poner_efecto(self, e):
        self.pedir(EMPEZAR)
        self.pedir(ESCRIBIR, e)
        self.pedir(TERMINAR)


def grabar():
    if MARCA.exists():
        sys.exit("Sal primero del modo juego")
    with Teclado() as t:
        if not t:
            sys.exit("No esta conectado el teclado USB")
        e = t.efecto()
    GUARDADO.write_text(e.hex(" ") + "\n")
    print("guardado:", e.hex(" "))


def usb_normal():
    if not GUARDADO.exists():
        return usb("-m", "Color Wave", "-c", "random", "-b", "100", "-s", "50")      # sin -c no hace nada
    with Teclado() as t:
        if t:
            t.poner_efecto(bytes.fromhex(GUARDADO.read_text()))


def poner(juego):
    if juego and not GUARDADO.exists() and nodos() and (OPENRGB / "squashfs-root/AppRun").exists():
        grabar()                  # la primera vez, para poder devolverle su efecto
    MARCA.touch() if juego else MARCA.unlink(missing_ok=True)
    portatil(ZONAS_JUEGO if juego else ZONAS_NORMAL)
    if juego:
        luces = [NADA] * 126
        for color, teclas in TECLAS.items():
            for i in teclas:
                luces[i] = color
        usb("-m", "Custom", "-c", ",".join(c[2:4] + c[:2] + c[4:] for c in luces))      # lleva verde y rojo al reves
    else:
        usb_normal()


def usb_conectado():
    return bool(nodos())


def hay():
    """Si hay algun teclado que se pueda iluminar; si no, el panel no muestra el boton."""
    return os.access(ZONAS, os.W_OK) or usb_conectado() and (OPENRGB / "squashfs-root/AppRun").exists()


if __name__ == "__main__":
    que = sys.argv[1] if len(sys.argv) > 1 else "alternar"
    if que == "estado":
        print("si" if MARCA.exists() else "no")
    elif que == "grabar":
        grabar()
    elif que in ("juego", "normal", "alternar"):
        poner(que == "juego" or que == "alternar" and not MARCA.exists())
    else:
        sys.exit(__doc__)
