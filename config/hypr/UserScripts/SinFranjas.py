#!/usr/bin/python3
"""Quita las franjas negras que traen pintadas dos fondos, para que llenen la pantalla.   SinFranjas.py

Busca las imagenes en la carpeta de fondos y deja una copia recortada al lado; las originales no se tocan.
FondosVivos.json tiene una escena para cada copia.
"""
import os
from pathlib import Path

from PIL import Image

CARPETA = Path(os.environ.get("WALLPAPERS") or Path.home() / "Wallpapers")
# nombre: medida del original, y el pedazo que se deja (x, y, ancho, alto), de 16:9
RECORTES = {"Lofi-Anime-Room.png": ((2912, 1632), (40, 118, 2588, 1456)), "Lofi-Cafe2.png": ((2912, 1632), (300, 98, 2610, 1468))}

for nombre, (medida, (x, y, w, h)) in RECORTES.items():
    original = next(CARPETA.rglob(nombre), None)
    if not original:
        print(f"No encontré {nombre} en {CARPETA}")
        continue
    copia = original.with_stem(original.stem + "-sin-franjas")
    with Image.open(original) as i:
        if i.size != medida:
            print(f"{nombre} mide {i.size[0]}x{i.size[1]} y esperaba {medida[0]}x{medida[1]}: no lo toco")
        elif copia.exists():
            print(f"Ya estaba {copia}")
        else:
            i.convert("RGB").crop((x, y, x + w, y + h)).save(copia)
            print(f"Listo: {copia}")
