"""Notificaciones de las citas y las tareas. Las pide TextoGatico.py con lo que guarda de la agenda; aqui no se cambia nada en el calendario.

Citas: 10 minutos antes y al empezar. Tareas: un aviso al dia, desde las 8, con las de hoy y las atrasadas.
Un clic en la notificacion abre la aplicacion. Con «No molestar» quedan en la campana, sin sonar.
"""
import datetime as dt
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from Traduccion import tr

DIR = Path(os.environ.get("TEXTO_GATICO_DIR", Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "texto-gatico"))
DIA_AVISADO = Path(os.environ.get("TEXTO_GATICO_DIR", Path.home() / ".cache/gatico")) / "tareas-avisadas"
MINUTOS, HORA_TAREAS = 10, 8
SONIDO = "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga"


def leer(ruta):
    try:
        return json.loads(ruta.read_text())
    except (OSError, ValueError):
        return []


def una_vez(nombre):
    """True solo para el primero que llega: hay una copia del texto por cada barra."""
    try:
        os.close(os.open(DIR / ("avisada-" + nombre.replace("/", "_")[:200]), os.O_CREAT | os.O_EXCL))
        return True
    except OSError:
        return False


def mandar(que, dia, titulo, texto):
    subprocess.Popen([sys.executable, __file__, que, dia, titulo, texto], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def citas(ahora):
    for c in leer(DIR / "agenda.json"):
        falta, clave = c["t"] - ahora, f"{c['id']}{c['t']}"
        dia = dt.date.fromtimestamp(c["t"]).isoformat()
        hora = time.strftime("%I:%M %p", time.localtime(c["t"])).lstrip("0")
        if 45 < falta <= MINUTOS * 60:
            if una_vez("antes-" + clave):
                mandar("calendario", dia, c["texto"], tr("Empieza en {} min, a las {}").format(round(falta / 60), hora))
        elif -120 <= falta <= 0 and una_vez("ya-" + clave):
            mandar("calendario", dia, c["texto"], tr("Empieza ahora, a las {}").format(hora))


def tareas(ahora):
    hoy = dt.date.fromtimestamp(ahora)
    f = DIR / "tareas.json"
    try:                                        # que ya esten al dia con Google en esta sesion
        if dt.datetime.fromtimestamp(ahora).hour < HORA_TAREAS or f.stat().st_mtime < (DIR / "sincronizado").stat().st_mtime + 5 \
                or dt.date.fromtimestamp(f.stat().st_mtime) != hoy:
            return
    except OSError:
        return
    DIA_AVISADO.parent.mkdir(parents=True, exist_ok=True)
    with open(DIA_AVISADO, "a+") as c:
        fcntl.flock(c, fcntl.LOCK_EX)
        c.seek(0)
        if c.read().strip() == hoy.isoformat():
            return
        c.truncate(0)
        c.write(hoy.isoformat())
    de_hoy = [t["texto"] for t in leer(f) if t["vence"] == hoy.isoformat()]
    tarde = [t["texto"] for t in leer(f) if t["vence"] < hoy.isoformat()]
    lineas = ["• " + t for t in de_hoy[:5]] + ["• " + tr("{} (atrasada)").format(t) for t in tarde[:5]]
    sobra = len(de_hoy) + len(tarde) - len(lineas)
    if sobra:
        lineas.append(tr("y {} más").format(sobra))
    if lineas:
        n = len(de_hoy) + len(tarde)
        mandar("tareas", hoy.isoformat(), tr("Tienes 1 tarea para hoy") if n == 1 else tr("Tienes {} tareas para hoy").format(n), "\n".join(lineas))


def revisar(ahora):
    try:
        citas(ahora)
        tareas(ahora)
    except (OSError, KeyError, TypeError, ValueError) as e:
        print(e, file=sys.stderr)


def notificar(que, dia, titulo, texto):
    """Espera hasta una hora por si la pulsan, tambien desde la campana."""
    try:
        callado = subprocess.run(["swaync-client", "-D", "-sw"], capture_output=True, text=True, timeout=3).stdout.strip() == "true"
    except (OSError, subprocess.SubprocessError):
        callado = False
    if not callado and os.path.exists(SONIDO):
        subprocess.Popen(["paplay", SONIDO], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    texto = texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    r = subprocess.run(["timeout", "3600", "notify-send", "-a", tr("Agenda"), "-i", "org.gnome.Calendar" if que == "calendario" else "org.gnome.Todo",
                        "-t", "20000", "-A", "default=" + tr("Abrir"), "--", titulo, texto], capture_output=True, text=True).stdout
    if r.strip() == "default":
        import Agenda
        Agenda.abrir(que, dt.date.fromisoformat(dia))


if __name__ == "__main__" and len(sys.argv) == 5:
    notificar(*sys.argv[1:])
