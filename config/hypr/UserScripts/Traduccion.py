#!/usr/bin/python3
"""El idioma de todo lo nuestro: español o inglés.

Los textos se escriben en español y pasan por tr(); el inglés sale de Traduccion.json. Lo que falte se queda en español.
   Traduccion.py              dice el idioma puesto (es o en)
   Traduccion.py es|en        lo cambia y recarga la barra
   Traduccion.py aplicar      pone los textos fijos de la barra y los menús, sin recargar nada (lo usa el instalador)
   Traduccion.py tr "texto"   traduce un texto, para los guiones de shell
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVO = Path.home() / ".config/hypr/idioma"
TEXTOS_BARRA = Path.home() / ".config/waybar/Textos"


def puesto():
    """El elegido en Super+C; si nunca se eligió, el del sistema."""
    for x in (os.environ.get("GATICO_IDIOMA"), ARCHIVO.read_text().strip() if ARCHIVO.exists() else ""):
        if x in ("es", "en"):
            return x
    return "es" if (os.environ.get("LANGUAGE") or os.environ.get("LANG") or "").startswith("es") else "en"


IDIOMA = puesto()
ES = IDIOMA == "es"


def cargar():
    try:
        return json.loads((AQUI / "Traduccion.json").read_text())
    except (OSError, ValueError):
        return {}


INGLES = {} if ES else cargar()


def tr(t):
    """El texto en el idioma puesto. Los iconos y espacios de los lados se respetan."""
    if ES or not t:
        return t
    if t in INGLES:
        return INGLES[t]
    _, antes, medio, despues = re.split(r"^([\s-\U000f0000-\U000fffff]*)(.*?)(\s*)$", t, maxsplit=1, flags=re.S)[:4]
    return antes + INGLES.get(medio, medio) + despues


def con_iconos(t, *iconos):
    """Pone un icono delante de cada linea con texto; "" deja la linea igual. Van dos espacios porque el dibujo se sale de su letra."""
    quedan = iter(iconos)
    return "\n".join(f"{i}  {x}" if x.strip() and (i := next(quedan, "")) else x for x in t.split("\n"))


DIAS = [tr(x) for x in ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")]
MESES = [tr(x) for x in ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")]


def dia_mes(d):
    """15 de diciembre / December 15"""
    return f"{d.day} de {MESES[d.month - 1]}" if ES else f"{MESES[d.month - 1]} {d.day}"


def dia_mes_corto(d):
    """15 dic / Dec 15"""
    m = MESES[d.month - 1][:3]
    return f"{d.day} {m}" if ES else f"{m} {d.day}"


def fecha(d):
    """Martes, 15 de diciembre / Tuesday, December 15"""
    return f"{DIAS[d.weekday()].capitalize()}, {dia_mes(d)}"


def fecha_larga(d):
    """Martes, 15 de diciembre de 2026 / Tuesday, December 15, 2026"""
    return fecha(d) + (f" de {d.year}" if ES else f", {d.year}")


def textos_barra():
    """Lo que la barra trae fijo. Va de primero en los include de waybar, y por eso gana."""
    d = json.loads((AQUI / "Traduccion-barra.json").read_text())[IDIOMA]
    TEXTOS_BARRA.write_text("// Lo escribe UserScripts/Traduccion.py segun el idioma; los textos estan en Traduccion-barra.json\n"
                            + json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def textos_archivos():
    """Los textos que viven dentro de archivos de configuracion se cambian alli mismo; si alguien los edito, no se tocan."""
    for ruta, pares in json.loads((AQUI / "Traduccion-archivos.json").read_text()).items():
        f = Path.home() / ".config" / ruta
        try:
            viejo = nuevo = f.read_text()
            for es, en in pares:
                nuevo = nuevo.replace(*((en, es) if ES else (es, en)))
            if nuevo != viejo:
                f.write_text(nuevo)
        except (OSError, UnicodeDecodeError) as e:
            print(e, file=sys.stderr)


def lanzar(*orden):
    subprocess.Popen([str(x) for x in orden], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def recargar():
    """Lo que ya estaba abierto se vuelve a abrir, para que tome los textos nuevos."""
    def corre(*a):
        return subprocess.run(["pgrep", *a], stdout=subprocess.DEVNULL).returncode == 0
    (Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "rofi-categorias/modos").unlink(missing_ok=True)
    subprocess.run(["pkill", "-USR2", "-x", "waybar"])
    lanzar("swaync-client", "-R")
    escritorio = f"^/usr/bin/python3 {AQUI}/Escritorio.py"
    if corre("-f", escritorio):
        subprocess.run(["pkill", "-f", escritorio])
        lanzar("sh", "-c", 'sleep 1; exec "$0"', AQUI / "Escritorio.py")
    for copia, orden in (("widgets", f"ags -b widgets -c {Path.home()}/.config/ags-widgets/config.js"), ("ags", "ags")):
        patron = "com.github.Aylur.ags -b widgets" if copia == "widgets" else "com.github.Aylur.ags$"
        if corre("-f", patron):
            subprocess.run(["pkill", "-f", patron])
            lanzar("sh", "-c", f"sleep 1; exec {orden}")


def cambiar(idioma):
    global IDIOMA, ES, INGLES
    ARCHIVO.write_text(idioma + "\n")
    IDIOMA, ES = idioma, idioma == "es"
    INGLES = {} if ES else cargar()
    textos_barra()
    textos_archivos()
    recargar()


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(IDIOMA)
    elif a[0] in ("es", "en"):
        cambiar(a[0])
    elif a[0] == "aplicar":
        textos_barra()
        textos_archivos()
    elif a[0] == "tr" and len(a) == 2:
        print(tr(a[1]))
    else:
        sys.exit(__doc__)
