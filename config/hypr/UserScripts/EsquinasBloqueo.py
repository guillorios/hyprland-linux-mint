#!/usr/bin/python3
"""Textos de las esquinas de la pantalla de bloqueo, con los iconos en color.

EsquinasBloqueo.py clima | bateria
"""
import json, os, re, subprocess, sys
from Traduccion import tr

AMARILLO, ROSA, AZUL, CELESTE = "#ffd36e", "#ff8ad8", "#7da6ff", "#5cc8ff"
VERDE, NARANJA, ROJO = "#9cf57a", "#ffb86c", "#ff7a93"


def pinta(texto, c):
    return f"<span foreground='{c}'>{texto}</span>"


def leer_clima(parte):
    """Texto de Clima.py sin los colores de la barra; aquí se ponen otros."""
    salida = subprocess.check_output([os.path.expanduser("~/.config/hypr/UserScripts/Clima.py"), parte], timeout=20)
    return re.sub(r"<[^>]*>", "", json.loads(salida)["text"])


def clima():
    try:
        t = leer_clima("barra")
        detalle = leer_clima("detalle")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return ""
    if "↑" in detalle:
        t += " " + detalle.partition(" ")[2]      # sin el dibujo: ya va el icono
    # "<icono> 15°C Casi despejado  ↑24° ↓12°  <gota> 80%"
    icono, _, resto = t.partition(" ")
    noche = "noche" in t.lower() or "\U000f0594" in icono       # luna
    lluvia = any(p in t.lower() for p in ("lluvia", "llovizna", "tormenta", "chubasco"))
    c = "#c9b8ff" if noche else CELESTE if lluvia else AMARILLO
    resto = re.sub(r"(↑-?\d+°)", lambda m: pinta(m[1], ROSA), resto)
    resto = re.sub(r"(↓-?\d+°)", lambda m: pinta(m[1], AZUL), resto)
    resto = re.sub(r"(\S+)( \d+%)$", lambda m: pinta(m[1], CELESTE) + m[2], resto)
    return pinta(icono, c) + " " + resto


def bateria():
    base = "/sys/class/power_supply/"
    bat = next((base + d for d in sorted(os.listdir(base)) if d.startswith("BAT")), None)
    if not bat:
        return ""
    nivel = int(open(bat + "/capacity").read())
    estado = open(bat + "/status").read().strip()
    c = VERDE if nivel > 50 else NARANJA if nivel > 20 else ROJO
    icono = "\U000f0079" if nivel >= 95 else chr(0xf007a + max(0, min(8, nivel // 10 - 1)))
    if estado == "Charging":
        return pinta("\U000f0084", AMARILLO) + f" {nivel}%  {tr('cargando')}"
    texto = {"Full": tr("llena"), "Not charging": tr("enchufado")}.get(estado, tr("con batería"))
    enchufe = "  " + pinta("\U000f06a5", AMARILLO) if estado in ("Full", "Not charging") else ""
    return pinta(icono, c) + f" {nivel}%{enchufe}  {texto}"


print({"clima": clima, "bateria": bateria}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: "")())
