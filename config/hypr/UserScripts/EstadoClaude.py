#!/usr/bin/python3
"""Claude Code en el texto del gatico: trabajando, te espera o terminó. Es opcional.

  EstadoClaude.py instalar   añade los hooks a ~/.claude/settings.json (guarda una copia)
  EstadoClaude.py quitar     los quita

Sin argumentos lo llama Claude Code: anota el estado en $XDG_RUNTIME_DIR/texto-gatico,
de donde lo lee TextoGatico.py. No guarda nada de la conversación ni envía datos.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

AJUSTES = Path.home() / ".claude/settings.json"
ORDEN = '"$HOME/.config/hypr/UserScripts/EstadoClaude.py" 2>/dev/null || true'
# Después de cada herramienta solo hace falta si había una pregunta pendiente
SI_ESPERA = f'if ls "$XDG_RUNTIME_DIR"/texto-gatico/claude/*.espera >/dev/null 2>&1; then {ORDEN}; fi'
HOOKS = {"UserPromptSubmit": (None, ORDEN), "Stop": (None, ORDEN), "StopFailure": (None, ORDEN),
         "SessionEnd": (None, ORDEN), "Notification": ("permission_prompt|elicitation_dialog", ORDEN),
         "PostToolUse": ("*", SI_ESPERA), "PostToolUseFailure": ("*", SI_ESPERA)}


def configurar(poner):
    datos = {}
    if AJUSTES.exists():
        try:
            datos = json.loads(AJUSTES.read_text())
        except ValueError:
            sys.exit(f"{AJUSTES} no es un JSON válido; no se ha cambiado nada.")
        shutil.copy2(AJUSTES, f"{AJUSTES}.copia-{time.strftime('%Y%m%d-%H%M%S')}")
    elif not poner:
        return
    hooks = datos.setdefault("hooks", {})
    for evento in list(hooks):                 # quita los nuestros y respeta los demás
        hooks[evento] = [g for g in hooks[evento]
                         if not any("EstadoClaude.py" in h.get("command", "") for h in g.get("hooks", []))]
        if not hooks[evento]:
            del hooks[evento]
    if poner:
        for evento, (filtro, orden) in HOOKS.items():
            grupo = {"hooks": [{"type": "command", "command": orden, "timeout": 5}]}
            if filtro:
                grupo = {"matcher": filtro, **grupo}
            hooks.setdefault(evento, []).append(grupo)
    if not hooks:
        del datos["hooks"]
    AJUSTES.parent.mkdir(parents=True, exist_ok=True)
    AJUSTES.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n")
    print("Listo. Cierra y vuelve a abrir Claude Code." if poner else "Quitado.")


def ventana():
    """Ventana de la terminal desde la que corre Claude."""
    pids, pid = set(), os.getppid()
    while pid > 1:
        pids.add(pid)
        try:
            pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    try:
        r = subprocess.run(["hyprctl", "clients", "-j"], capture_output=True, text=True, timeout=3)
        return next((v for v in json.loads(r.stdout) if v["pid"] in pids), {})
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def anotar():
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return
    datos = json.load(sys.stdin)
    ident = re.sub(r"[^\w-]", "", datos.get("session_id") or "") or "sesion"
    carpeta = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "texto-gatico/claude"
    archivo, espera = carpeta / f"{ident}.json", carpeta / f"{ident}.espera"
    evento = datos.get("hook_event_name")
    if evento == "SessionEnd":
        archivo.unlink(missing_ok=True)
        espera.unlink(missing_ok=True)
        return
    estado = {"Stop": "fin", "StopFailure": "error", "Notification": "espera"}.get(evento, "trabajando")
    v = ventana()
    carpeta.mkdir(parents=True, exist_ok=True)
    tmp = archivo.with_suffix(f".{os.getpid()}")
    tmp.write_text(json.dumps({"estado": estado, "hora": time.time(),
                               "direccion": v.get("address"), "pid": v.get("pid")}))
    tmp.replace(archivo)
    if estado == "espera":
        espera.touch()
    else:
        espera.unlink(missing_ok=True)


if __name__ == "__main__":
    if sys.argv[1:] in (["instalar"], ["quitar"]):
        configurar(sys.argv[1] == "instalar")
    elif sys.argv[1:]:
        sys.exit(__doc__)
    else:
        anotar()
