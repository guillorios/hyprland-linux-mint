#!/usr/bin/python3
"""Citas y tareas del calendario del sistema (Google y otras cuentas en linea).

La usan Calendario.py y TextoGatico.py.   Agenda.py barra: icono para waybar.
Las cuentas se conectan en «Cuentas en línea» (gnome-online-accounts-gtk).
"""
import datetime as dt
import fcntl
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import Barras
from Traduccion import IDIOMA, con_iconos, tr

CITAS = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "texto-gatico/agenda.json"   # la escribe TextoGatico.py
ATASCO = Path.home() / ".cache/gatico/agenda-pendiente.json"      # {calendario: desde cuando tiene cambios sin subir}
MOVIDAS = Path.home() / ".cache/gatico/tareas-movidas.ics"        # copia de lo que subir_tareas() paso a Google
E = None


def cargar():
    """Carga las bibliotecas solo si hacen falta."""
    global E, ECal, ICal
    if E is None:
        import gi
        gi.require_version("ECal", "2.0")
        gi.require_version("EDataServer", "1.2")
        gi.require_version("ICalGLib", "3.0")
        from gi.repository import ECal, EDataServer as E, ICalGLib as ICal


def abrir(que, dia=None):
    """Las aplicaciones de GNOME, que usan las mismas cuentas: «calendario» (en ese dia) o «tareas»."""
    orden = ["endeavour"] if que == "tareas" else ["gnome-calendar", *([f"--date={dia:%Y-%m-%d}"] if dia else [])]
    try:
        subprocess.Popen(orden, start_new_session=True, env={**os.environ, "LANGUAGE": IDIOMA, "GDK_BACKEND": "wayland,x11"},
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


class Agenda:
    def __init__(self):
        cargar()
        self.reg = E.SourceRegistry.new_sync(None)
        self.clientes = {}

    # ---------- fuentes ----------
    def fuentes(self, ext):
        return [(s, s.get_extension(ext)) for s in self.reg.list_enabled(ext) if s.get_extension(ext).get_selected()]

    def cliente(self, fuente, tareas=False, espera=0):
        uid = fuente.get_uid()
        if uid not in self.clientes:
            tipo = ECal.ClientSourceType.TASKS if tareas else ECal.ClientSourceType.EVENTS
            # -1: usa lo guardado en el equipo sin esperar a internet
            self.clientes[uid] = ECal.Client.connect_sync(fuente, tipo, espera or 0xFFFFFFFF, None)
        return self.clientes[uid]

    def de_google(self, fuente):
        padre = self.reg.ref_source(fuente.get_parent() or "")
        return bool(padre and padre.has_extension(E.SOURCE_EXTENSION_COLLECTION)
                    and padre.get_extension(E.SOURCE_EXTENSION_COLLECTION).get_backend_name() == "google")

    def para_escribir(self, tareas=False):
        """El principal de Google si hay cuenta; si no, el del equipo."""
        ext = E.SOURCE_EXTENSION_TASK_LIST if tareas else E.SOURCE_EXTENSION_CALENDAR
        google = [s for s, _ in self.fuentes(ext) if self.de_google(s)]
        principal = ("mis tareas", "my tasks") if tareas else ("@",)
        google.sort(key=lambda s: not any(p in s.get_display_name().lower() for p in principal))
        for s in google:
            try:
                c = self.cliente(s, tareas)
                if not c.is_readonly():
                    return c
            except Exception as e:
                print(s.get_uid(), e, file=sys.stderr)
        return self.cliente(self.reg.ref_default_task_list() if tareas else self.reg.ref_default_calendar(), tareas)

    def sincronizar(self):
        """Pide a los servidores lo nuevo; llega en unos segundos."""
        for ext, t in ((E.SOURCE_EXTENSION_CALENDAR, False), (E.SOURCE_EXTENSION_TASK_LIST, True)):
            for s, _ in self.fuentes(ext):
                try:
                    c = self.cliente(s, t)
                    if c.check_refresh_supported():
                        c.refresh_sync(None)
                except Exception as e:
                    print(s.get_uid(), e, file=sys.stderr)

    def atascada(self):
        """True si algo hecho aqui lleva mas de una hora sin poder subir: asi tampoco baja lo nuevo.
        Pasa, por ejemplo, al cerrar el recordatorio de un cumpleaños que Google no deja modificar."""
        try:
            antes = json.loads(ATASCO.read_text())
        except (OSError, ValueError):
            antes = {}
        ahora, sigue = time.time(), {}
        for s, _ in self.fuentes(E.SOURCE_EXTENSION_CALENDAR):
            f = Path.home() / f".cache/evolution/calendar/{s.get_uid()}/cache.db"
            if not self.de_google(s) or not f.exists():
                continue
            try:
                con = sqlite3.connect(f"file:{f}?mode=ro", uri=True, timeout=2)
                try:
                    if con.execute("select count(*) from ECacheObjects where ECacheState <> 0").fetchone()[0]:
                        sigue[s.get_uid()] = antes.get(s.get_uid(), ahora)
                finally:
                    con.close()
            except sqlite3.Error:
                pass
        if sigue != antes:
            ATASCO.parent.mkdir(parents=True, exist_ok=True)
            ATASCO.write_text(json.dumps(sigue))
        return any(ahora - t > 3600 for t in sigue.values())

    # ---------- citas ----------
    def citas(self, desde, hasta):
        """Lista de {dia, t, texto, color, id}; t es None si dura todo el dia. hasta no se incluye."""
        ini = int(dt.datetime.combine(desde, dt.time()).timestamp())
        fin = int(dt.datetime.combine(hasta, dt.time()).timestamp())
        res = []
        for s, x in self.fuentes(E.SOURCE_EXTENSION_CALENDAR):
            nombre = s.get_display_name().lower()
            if any(p in nombre for p in ("festivos", "feriados", "holidays", "birthdays")):
                continue                        # los festivos ya los pone Calendario.py
            try:
                cli = self.cliente(s)

                def anotar(comp, a, b, *_):
                    if estado(comp) == ICal.PropertyStatus.CANCELLED:
                        return True
                    c = {"texto": comp.get_summary() or tr("(sin título)"), "color": x.get_color() or "#7da6ff",
                         "id": comp.get_uid(), "t": None}
                    if a.is_date():
                        dia = dt.date(a.get_year(), a.get_month(), a.get_day())
                        ultimo = dt.date(b.get_year(), b.get_month(), b.get_day()) if b and b.is_date() else dia
                        while True:
                            if desde <= dia < hasta:
                                res.append({**c, "dia": dia})
                            dia += dt.timedelta(days=1)
                            if dia >= min(ultimo, hasta):
                                break
                    else:
                        t = int(a.as_timet_with_zone(a.get_timezone() or cli.get_default_timezone()))
                        dia = dt.date.fromtimestamp(t)
                        if desde <= dia < hasta:
                            res.append({**c, "dia": dia, "t": t})
                    return True
                cli.generate_instances_sync(ini, fin, None, anotar)
            except Exception as e:
                print(s.get_uid(), e, file=sys.stderr)
        return sorted(res, key=lambda c: (c["dia"], c["t"] or 0, c["texto"]))

    def crear_cita(self, texto, dia=None, t=None):
        """Con t (hora Unix) dura media hora; solo con dia, todo el dia."""
        cli, ev = self.para_escribir(), ICal.Component.new_vevent()
        ev.set_summary(texto)
        if t is not None:
            utc = ICal.Timezone.get_utc_timezone()
            ev.set_dtstart(ICal.Time.new_from_timet_with_zone(int(t), 0, utc))
            ev.set_dtend(ICal.Time.new_from_timet_with_zone(int(t) + 1800, 0, utc))
        else:
            ev.set_dtstart(fecha_ical(dia))
            ev.set_dtend(fecha_ical(dia + dt.timedelta(days=1)))
        return cli, cli.create_object_sync(ev, ECal.OperationFlags.NONE, None)[1]

    # ---------- tareas ----------
    def tareas(self):
        res = []
        for s, _ in self.fuentes(E.SOURCE_EXTENSION_TASK_LIST):
            try:
                cli = self.cliente(s, True)
                for c in cli.get_object_list_sync("#t", None)[1]:
                    if estado(c) in (ICal.PropertyStatus.COMPLETED, ICal.PropertyStatus.CANCELLED):
                        continue
                    v = c.get_due()
                    vence = dt.date(v.get_year(), v.get_month(), v.get_day()) if v and not v.is_null_time() else None
                    res.append({"texto": c.get_summary() or tr("(sin título)"), "vence": vence, "comp": c, "cli": cli})
            except Exception as e:
                print(s.get_uid(), e, file=sys.stderr)
        return sorted(res, key=lambda x: (x["vence"] or dt.date.max, x["texto"].lower()))

    def crear_tarea(self, texto, dia=None):
        cli, c = self.para_escribir(True), ICal.Component.new_vtodo()
        c.set_summary(texto)
        c.set_status(ICal.PropertyStatus.NEEDSACTION)
        if dia:
            c.set_due(fecha_ical(dia))
        return cli, cli.create_object_sync(c, ECal.OperationFlags.NONE, None)[1]

    def subir_tareas(self):
        """Pasa a Google las tareas sin hacer de la lista del equipo: la bandeja de entrada de
        Endeavour siempre guarda ahi. Solo si la predeterminada es de Google (Agenda.py google). Espera 2 minutos, por si aun se estan escribiendo."""
        equipo = next((s for s, _ in self.fuentes(E.SOURCE_EXTENSION_TASK_LIST) if s.get_uid() == "system-task-list"), None)
        elegida = self.reg.ref_default_task_list()
        if not equipo or not elegida or not self.de_google(elegida):
            return 0
        MOVIDAS.parent.mkdir(parents=True, exist_ok=True)
        n = 0
        with open(os.open(MOVIDAS, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600), "a") as copia:
            fcntl.flock(copia, fcntl.LOCK_EX)           # hay una copia del texto por cada barra
            cli, destino = self.cliente(equipo, True), None
            for c in cli.get_object_list_sync("#t", None)[1]:
                if estado(c) in (ICal.PropertyStatus.COMPLETED, ICal.PropertyStatus.CANCELLED) or not (c.get_summary() or "").strip():
                    continue
                cambio = c.get_first_property(ICal.PropertyKind.LASTMODIFIED_PROPERTY) or c.get_first_property(ICal.PropertyKind.CREATED_PROPERTY)
                if cambio and time.time() - ICal.Time.new_from_string(cambio.get_value_as_string()).as_timet() < 120:
                    continue
                destino = destino or self.para_escribir(True)
                if not self.de_google(destino.get_source()):
                    return n
                nueva = ICal.Component.new_vtodo()
                nueva.set_summary(c.get_summary())
                nueva.set_status(ICal.PropertyStatus.NEEDSACTION)
                if c.get_description():
                    nueva.set_description(c.get_description())
                v = c.get_due()
                if v and not v.is_null_time():
                    nueva.set_due(fecha_ical(dt.date(v.get_year(), v.get_month(), v.get_day())))
                copia.write(c.as_ical_string() + "\n")
                copia.flush()
                uid = destino.create_object_sync(nueva, ECal.OperationFlags.NONE, None)[1]
                if uid and destino.get_object_sync(uid, None, None)[0]:     # solo si ya esta alla se quita de aqui
                    cli.remove_object_sync(c.get_uid(), None, ECal.ObjModType.ALL, ECal.OperationFlags.NONE, None)
                    n += 1
        return n

    def preferir_google(self):
        """Deja la lista principal de Google como predeterminada; asi se activa subir_tareas()."""
        s = self.para_escribir(True).get_source()
        if not self.de_google(s):
            return False
        self.reg.set_default_task_list(s)
        time.sleep(1)                           # que alcance a guardarse
        return True

    def marcar(self, tarea, hecha=True):
        c = tarea["comp"]
        c.set_status(ICal.PropertyStatus.COMPLETED if hecha else ICal.PropertyStatus.NEEDSACTION)
        ECal.util_component_remove_property_by_kind(c, ICal.PropertyKind.COMPLETED_PROPERTY, True)
        if hecha:
            c.add_property(ICal.Property.new_completed(
                ICal.Time.new_current_with_zone(ICal.Timezone.get_utc_timezone())))
        tarea["cli"].modify_object_sync(c, ECal.ObjModType.ALL, ECal.OperationFlags.NONE, None)


def estado(comp):
    """None si no lo trae, como las citas creadas en el equipo."""
    try:
        return comp.get_status()
    except ValueError:
        return None


def fecha_ical(d):
    t = ICal.Time.new_null_time()
    t.set_date(d.year, d.month, d.day)
    t.set_is_date(True)
    return t


def barra():
    """Icono del calendario, con las citas que quedan hoy."""
    try:
        citas = json.loads(CITAS.read_text())
    except (OSError, ValueError):
        citas = []
    ahora, hoy = time.time(), dt.date.today()
    quedan = [c for c in citas if c["t"] > ahora and dt.date.fromtimestamp(c["t"]) == hoy]
    from html import escape
    lineas = [f"{time.strftime('%I:%M %p', time.localtime(c['t'])).lstrip('0')}  {escape(c['texto'])}" for c in quedan[:6]]
    print(json.dumps({"text": "󰃭" + (("\n" if Barras.de_pie(0) else " ") + str(len(quedan)) if quedan else ""), "class": "con-citas" if quedan else "",
                      "tooltip": con_iconos("\n".join(lineas or [tr("No quedan citas hoy")]) + tr("\n\nClic: calendario y tareas"),
                                            *(["󰅐"] * len(lineas) or ["󰗠"]), "󰃭")}))


if __name__ == "__main__":
    if sys.argv[1:] == ["google"]:
        print(tr("Las tareas nuevas irán a Google") if Agenda().preferir_google() else tr("No hay una cuenta de Google con tareas"))
    else:
        barra()
