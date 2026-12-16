#!/usr/bin/python3
"""Chuleta de atajos (Super+Alt+H, o el bombillo de la barra). Otra vez la cierra; Esc tambien.

Usa la ventana y los colores de Ajustes.py. Solo se ven los atajos que Hyprland tiene activos:
si quitas uno desaparece, y los que agregues en personal.lua salen en «Más».
Se escribe para buscar; las flechas cambian de seccion.
Con un clic se hace lo que dice la tarjeta, sobre la ventana que estaba en uso: lo ejecuta hacer_atajo(), de hyprland.lua.
"""
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import Ajustes as A
import Escritorios
import Fondos
from gi.repository import Gdk, GLib, Gtk
from Ajustes import boton, clase, columna, fila, marcar, rgba, texto
from Traduccion import tr

MODS = {"Super": 64, "Ctrl": 4, "Alt": 8, "Shift": 1}
# como se muestra -> como lo llama Hyprland (en minusculas)
TECLAS = {"Enter": "return", "Esc": "escape", "←": "left", "→": "right", "↑": "up", "↓": "down", "Supr": "delete", "Espacio": "space",
          "Impr": "print", ",": "comma", ".": "period", "[": "bracketleft", "]": "bracketright", "Rueda ↕": "mouse_up",
          "Clic izquierdo": "mouse:272", "Clic derecho": "mouse:273", "Clic rueda": "mouse:274", "Rueda ⇠": "mouse:275", "Rueda ⇢": "mouse:276",
          "Pulgar ↑": "mouse:277", "Pulgar ↓": "mouse:278", "Shift": "shift_l", "Vol +": "xf86audioraisevolume", "Vol −": "xf86audiolowervolume",
          "Mudo": "xf86audiomute", "Micro": "xf86audiomicmute", "Play": "xf86audioplay", "Sig.": "xf86audionext", "Ant.": "xf86audioprev",
          "Avión": "xf86rfkill", "Dormir": "xf86sleep", "Brillo −": "xf86monbrightnessdown", "Brillo +": "xf86monbrightnessup",
          "Luz −": "xf86kbdbrightnessdown", "Luz +": "xf86kbdbrightnessup", "Touchpad": "xf86touchpadtoggle"}
# sin clic: arrastrar y la rueda necesitan el raton; salir del modo ventana no hace falta desde aqui
SIN_CLIC = {"mouse:272", "mouse:273", "mouse_up", "mouse_down"}
SALIR_MODO = {("ventana", 0, "escape"), ("ventana", 0, "return"), ("ventana", 64, "r")}
# piden un segundo clic
DELICADAS = {("", 64, "q"), ("", 65, "q"), ("", 68, "escape"), ("", 12, "delete"), ("", 0, "xf86sleep"), ("", 0, "xf86rfkill")}
ESTA = ("", 72, "h")
GESTOS = ("3 dedos ↔", "3 dedos ↑", "4 dedos ↕")
# no se repiten en «Más»: teclas gemelas de otras que ya salen
GEMELAS = {(0, "xf86audiopause"), (0, "xf86audiostop"), (9, "alt_l"), (0, "xf86launch1"), (0, "xf86launch3"), (0, "xf86launch4")}   # launch: portatiles ASUS
# (clave, icono, nombre, [(teclas, que hace, detalle)]).  Teclas: "Super Shift|H J K L"; las de despues de | son alternativas
HOJAS = [
    ("basico", "󰓎", "Lo esencial", [
        ("Super|D", "Todas las aplicaciones", "Con páginas, categorías y buscador"),
        ("Super Shift|D", "Buscador de antes", "Escribe, o Tab para categorías"),
        ("Super|Enter", "Terminal", "kitty"),
        ("Super|E", "Archivos", "Tus carpetas"),
        ("Super|B", "Navegador", "El que uses siempre"),
        ("Super|Q", "Cerrar ventana", "El programa puede pedir guardar"),
        ("Super|A", "Vista general", "Todos los escritorios a la vez"),
        ("Super|C", "Configuración", "Wifi, colores, barra, sonido…"),
        ("Super|W", "Carrusel de fondos", "Cambia el color de todo"),
        ("Ctrl Alt|L", "Bloquear la pantalla", ""),
        ("Ctrl Alt|P", "Apagar o salir", "También reiniciar"),
        ("Super Alt|H", "Esta chuleta", "Otra vez, o Esc, para cerrarla"),
        ("Super Ctrl|Esc", "¡Emergencia!", "Suelta el ratón, cierra Deskflow"),
    ]),
    ("ventanas", "󰖲", "Ventanas", [
        ("Super|H J K L", "Cambiar de ventana", "O con las flechas"),
        ("Super Shift|H J K L", "Intercambiarlas", "O Alt y flechas"),
        ("Super Ctrl|← ↓ ↑ →", "Mover", "Con las flechas"),
        ("Super Shift|← ↓ ↑ →", "Cambiar tamaño", "De 50 en 50 px"),
        ("Super|Espacio", "Flotante o fija", "Solo esta ventana"),
        ("Super Alt|Espacio", "Todas flotantes o fijas", "Las de este escritorio"),
        ("Super Shift|F", "Pantalla completa", ""),
        ("Super Ctrl|F", "Maximizar", "Deja ver la barra"),
        ("Alt|Tab", "Siguiente ventana", ""),
        ("Super Ctrl|S", "Lista de ventanas", "Con buscador"),
        ("Super Ctrl|O", "Quitar transparencia", "Otra vez la devuelve"),
        ("Super Shift|Q", "Cerrar a la fuerza", "Se pierde lo no guardado"),
    ]),
    ("modo", "󰆾", "Modo ventana", [
        ("Super|R", "Entrar al modo ventana", "Luego, estas teclas solas"),
        ("ventana:|W A S D", "Mover", "Arriba, izquierda, abajo, derecha"),
        ("ventana:|H L", "Más angosta, más ancha", ""),
        ("ventana:|K J", "Más baja, más alta", ""),
        ("ventana:|Espacio", "Flotante o fija", ""),
        ("ventana:|C", "Centrar", ""),
        ("ventana:|Esc Enter", "Salir", "También con Super + R"),
    ]),
    ("escritorios", "󰕰", "Escritorios", [
        ("Super|1 … 0", "Ir al escritorio", "{pantallas}"),
        ("Super Shift|1 … 0", "Llevar la ventana", "Tú vas con ella"),
        ("Super Ctrl|1 … 0", "Mandar la ventana", "Tú te quedas"),
        ("Super|, .", "Anterior, siguiente", "O Super + rueda del ratón"),
        ("Super Shift|[ ]", "Llevar la ventana al lado", "Anterior, siguiente"),
        ("Super|Tab", "Siguiente escritorio", "Con Shift, el anterior"),
        ("Super|U", "Escritorio escondido", "Mostrarlo u ocultarlo"),
        ("Super Shift|U", "Esconder la ventana ahí", ""),
        ("Super Ctrl|F9 F10", "Pasar a otra pantalla", "Izquierda, derecha"),
        ("Super Ctrl|F11 F12", "Pasar a otra pantalla", "Arriba, abajo"),
    ]),
    ("grupos", "󰓩", "Grupos y orden", [
        ("Super|G", "Agrupar ventanas", "Como pestañas. Otra vez, las separa"),
        ("Super Ctrl|Tab", "Siguiente pestaña", "Super + Shift + Tab, la anterior"),
        ("Super Ctrl|K L", "Meterla al grupo", "El de la izquierda, el de la derecha"),
        ("Super Ctrl|H", "Sacarla del grupo", ""),
        ("Super Alt|L", "Cambiar el orden", "Repartidas, o una principal"),
        ("Super|I", "Otra ventana principal", "Super + Ctrl + D la quita"),
        ("Super Ctrl|Enter", "Hacerla la principal", ""),
        ("Super|P", "Dejarla a su tamaño", "Sin estirarla"),
        ("Super|M", "Repartir al 30 %", ""),
    ]),
    ("capturas", "󰄀", "Capturas", [
        ("Super|Impr", "Toda la pantalla", "Sin tecla Impr, usa F6"),
        ("Super Shift|Impr", "Escoger un pedazo", ""),
        ("Super Shift|S", "Un pedazo, y dibujar encima", "Abre swappy"),
        ("Alt|Impr", "Solo esta ventana", ""),
        ("Super Ctrl|Impr", "En 5 segundos", ""),
        ("Super Ctrl Shift|Impr", "En 10 segundos", ""),
    ]),
    ("herramientas", "󰦬", "Herramientas", [
        ("Super Alt|V", "Portapapeles", "Lo que has copiado"),
        ("Super Alt|C", "Calculadora", ""),
        ("Super Alt|E", "Emojis", ""),
        ("Super|S", "Buscar en internet", ""),
        ("Super Shift|Enter", "Terminal desplegable", ""),
        ("Super Shift|N", "Notificaciones", ""),
        ("Super Shift|M", "Música en línea", ""),
        ("Super Alt|K", "Buscar atajos", "La lista sencilla"),
        ("Alt|Shift", "Idioma del teclado", ""),
        ("Super Alt|R", "Recargar la barra", "Si algo se queda pegado"),
        ("Ctrl Alt|Supr", "Salir de Hyprland", "De una, sin preguntar"),
    ]),
    ("apariencia", "󰏘", "Apariencia", [
        ("Super|N", "Luz nocturna", "Encender o apagar"),
        ("Super Shift|W", "Efectos del fondo", ""),
        ("Ctrl Alt|W", "Fondo al azar", ""),
        ("Super Alt|O", "Menos desenfoque", "Otra vez, normal"),
        ("Super Shift|A", "Animaciones", ""),
        ("Super Shift|G", "Modo juego", "Sin efectos, más rápido"),
        ("Super Ctrl Alt|B", "Esconder la barra", "Otra vez la muestra"),
        ("Super Ctrl|B", "Estilos de la barra", ""),
        ("Super Alt|B", "Formas de la barra", ""),
        ("Super Ctrl|R", "Temas de los menús", "Con Shift, otro selector"),
        ("Super Shift|O", "Tema de la terminal", "oh-my-zsh"),
        ("Super Shift|E", "Ajustes de JaKooLit", "El menú original"),
    ]),
    ("raton", "󰍽", "Ratón y música", [
        ("Super|Clic izquierdo", "Arrastrar ventana", ""),
        ("Super|Clic derecho", "Cambiar tamaño", ""),
        ("Super Alt|Rueda ↕", "Acercar la pantalla", ""),
        ("*|3 dedos ↔", "Cambiar de escritorio", "Touchpad"),
        ("*|3 dedos ↑", "Vista general", "Touchpad"),
        ("*|4 dedos ↕", "Acercar la pantalla", "Touchpad"),
        ("|Clic rueda", "Spotify: abrir o pausar", "Ratón G502"),
        ("|Rueda ⇠ Rueda ⇢", "Canción anterior, siguiente", "Ratón G502"),
        ("|Pulgar ↑ Pulgar ↓", "Volumen", "Ratón G502"),
        ("|Vol − Vol + Mudo", "Volumen", "Teclado"),
        ("|Ant. Play Sig.", "Música", "Teclado"),
        ("|Micro Avión Dormir", "Otras teclas", "Teclado"),
        ("|Brillo − Brillo +", "Brillo de la pantalla", "Teclado"),
        ("|Luz − Luz +", "Luz del teclado", "Teclado"),
        ("|Touchpad", "Touchpad sí o no", "Teclado"),
    ]),
]
# otras formas de lo mismo, dichas en el detalle
DICHAS = [("Super", "← → ↑ ↓"), ("Super Alt", "← → ↑ ↓"), ("Super", "Rueda ↕"), ("Super Shift", "Tab"), ("Super Ctrl", "D [ ]"),
          ("Super Ctrl Shift", "R"), ("Super", "F6"), ("Super Shift", "F6"), ("Super Ctrl", "F6"), ("Super Alt", "F6"), ("Alt", "F6"), ("ventana:Super", "R")]


def simple(t):
    """En minusculas y sin tildes, para que buscar «musica» encuentre «Música»."""
    return "".join(x for x in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(x))


def partir(t):
    """'Super Shift|H J' -> ('', ['Super', 'Shift'], ['H', 'J']); las teclas de dos palabras van enteras."""
    izq, _, der = t.partition("|")
    modo, _, izq = izq.rpartition(":")
    largas = sorted((k for k in (*TECLAS, *GESTOS) if " " in k), key=len, reverse=True)
    return modo, izq.split(), re.findall("|".join(map(re.escape, largas)) + r"|\S+", der)


def codigos(modo, mods, teclas):
    if mods == ["Alt"] and teclas == ["Shift"]:          # Hyprland lo apunta con los dos modificadores
        return [(modo, 9, "shift_l")]
    m = sum(MODS[x] for x in mods)
    if "…" in teclas:
        teclas = "1234567890"
    r = [(modo, m, TECLAS.get(k, k.lower())) for k in teclas]
    return r + [(modo, m, "mouse_down")] if "Rueda ↕" in teclas else r


def acciones(modo, mods, teclas, hay):
    """Por cada tecla de la tarjeta, el atajo que se hace al pulsarla, o None. Con «1 … 0» van los que haya."""
    if mods == ["*"]:
        return [None] * len(teclas)
    if "…" in teclas:
        return [c for c in codigos(modo, mods, teclas) if c in hay]
    return [c if c in hay and c[2] not in SIN_CLIC and c not in SALIR_MODO else None
            for c in (codigos(modo, mods, [k])[0] for k in teclas)]


def activos():
    """{(modo, modificadores, tecla): descripcion} de lo que Hyprland atiende ahora."""
    r = {}
    for b in Fondos.hypr("binds"):
        t = b["key"].lower() or (str((b["keycode"] - 9) % 10) if 10 <= b["keycode"] <= 19 else f"code:{b['keycode']}")
        r.setdefault((b["submap"], b["modmask"], t), b["description"] or b["dispatcher"])
    return r


def pantallas():
    """'Monitor: 1–5, portátil: 6–10', si los escritorios estan repartidos entre pantallas."""
    try:
        reglas = [(int(x["workspaceString"]), x["monitor"]) for x in Fondos.hypr("workspacerules") if x.get("monitor") and x["workspaceString"].isdigit()]
        marca = Escritorios.nombres(Escritorios.pantallas())
    except (subprocess.SubprocessError, ValueError, KeyError):
        return ""
    de = {}
    for n, m in sorted(reglas):
        if m in marca:
            de.setdefault(m, []).append(n)
    return ", ".join(f"{marca[m]}: " + (f"{n[0]}–{n[-1]}" if len(n) > 1 else str(n[0])) for m, n in de.items()) if len(de) > 1 else ""


def hojas():
    """Las secciones, sin lo que no exista en este equipo y con «Más» para lo que falte."""
    hay, dichas, lista = activos(), set(), []
    for mods, teclas in DICHAS:
        dichas.update(codigos(*partir(f"{mods}|{teclas}")))
    for clave, glifo, nombre, filas in HOJAS:
        salen = []
        for t, que, detalle in filas:
            modo, mods, teclas = partir(t)
            if mods != ["*"]:                                # * : gestos, que Hyprland no lista
                c = codigos(modo, mods, teclas)
                if not any(x in hay for x in c):
                    continue
                dichas.update(c)
                if teclas == ["1", "…", "0"]:                # con menos escritorios, hasta donde lleguen
                    van = [x[2] for x in c if x in hay]
                    teclas = ["1", "…", van[-1]] if len(van) > 1 else van
            salen.append((mods, [tr(k) for k in teclas], tr(que), pantallas() if detalle == "{pantallas}" else tr(detalle),
                          acciones(modo, mods, teclas, hay)))
        if salen:
            lista.append((clave, glifo, tr(nombre), salen))
    al_reves = {v: k for k, v in TECLAS.items()}
    mas = [([n for n, v in MODS.items() if m & v], [tr(al_reves[t]) if t in al_reves else (t.upper() if len(t) == 1 else t.capitalize())], que[:1].upper() + que[1:],
            tr("Modo: {}").format(modo) if modo else "", [None if t in SIN_CLIC else (modo, m, t)]) for (modo, m, t), que in hay.items() if (modo, m, t) not in dichas and (m, t) not in GEMELAS
           and not (modo == "" and m == 0 and t in ("escape", "mouse:272"))]   # solo esconden las ventanitas
    if mas:
        lista.append(("mas", "󰐕", tr("Más"), mas))
    return lista


def estilo():
    p = Fondos.paleta()
    v, o, t, b = p["vivo"], p["otro"], p["texto"], p["base"]
    return A.estilo() + f"""
    .tecla {{ background-image: linear-gradient(180deg, rgba(255,255,255,0.20), rgba(255,255,255,0.09)); border: 1px solid rgba(255,255,255,0.20);
              border-bottom: 3px solid rgba(0,0,0,0.40); border-radius: 8px; padding: 2px 8px; min-width: 12px; font-size: 12px; font-weight: 600; color: {rgba(t)}; }}
    .tecla.super {{ background-image: linear-gradient(135deg, {rgba(Fondos.mezcla(v, b, .25), .95)}, {rgba(Fondos.mezcla(o, b, .35), .90)}); border-color: {rgba(v, .7)};
                    border-bottom-color: rgba(0,0,0,0.40); color: #fff; }}
    .mas {{ color: {rgba(t, .45)}; font-size: 11px; }}
    .que {{ font-weight: 600; }}
    .atajo {{ background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.08); border-radius: 14px; padding: 0; }}
    button.atajo:hover {{ background: {rgba(v, .20)}; border-color: {rgba(v, .65)}; }}
    button.atajo:active {{ background: {rgba(v, .38)}; }}
    button.suelta {{ background: transparent; border: none; border-radius: 8px; padding: 0; min-width: 0; min-height: 0; }}
    button.suelta:hover .tecla {{ background-image: none; background-color: {rgba(Fondos.mezcla(v, b, .25), .95)}; border-color: {rgba(v, .9)}; color: #fff; }}
    button.numero .tecla {{ padding: 2px 4px; min-width: 10px; }}
    .seguro .que {{ color: #ffb454; }}
    .atajo.seguro, button.atajo.seguro:hover {{ border-color: #ffb454; background: rgba(255,180,84,0.14); }}
    entry {{ background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.14); border-radius: 18px; padding: 7px 14px; color: {rgba(t)}; caret-color: {rgba(v)}; }}
    entry:focus {{ border-color: {rgba(v, .7)}; }}
    entry image {{ color: {rgba(t, .6)}; }}
    """.encode()


def ficha(mods, teclas, que, detalle, codigo, hacer):
    """Una tarjeta: que hace a la izquierda y las teclas a la derecha. Con una sola tecla se pulsa entera;
    con varias, cada tecla es un boton. hacer(codigo) lo ejecuta."""
    diez = "…" in teclas
    varias = len(teclas) > 1 and not diez

    def pulsar(c):
        if c not in DELICADAS or "seguro" in e.get_style_context().list_classes():
            return hacer(c)
        clase(e, "seguro")
        titulo.set_text(tr("¿Seguro? Pulsa otra vez"))

        def olvidar():
            e.get_style_context().remove_class("seguro")
            titulo.set_text(que)
            return False
        GLib.timeout_add(3000, olvidar)

    def suelta(k, c):
        b = clase(Gtk.Button(can_focus=False, valign=Gtk.Align.CENTER), "suelta")
        b.add(texto(k, "tecla", x=.5))
        b.connect("clicked", lambda *_: pulsar(c))
        return b

    def desplegar(*_):
        """«1 … 0» se abre en los diez numeros."""
        for w in t.get_children():
            w.destroy()
        t.set_spacing(1)
        for c in codigo:
            t.pack_start(clase(suelta(c[2], c), "numero"), False, False, 0)
        t.show_all()
    t = Gtk.Box(spacing=5, valign=Gtk.Align.CENTER)
    for i, m in enumerate(x for x in mods if x != "*"):
        if i:
            t.pack_start(texto("+", "mas"), False, False, 0)
        t.pack_start(clase(texto(m, "tecla", x=.5), *(["super"] if m == "Super" else [])), False, False, 0)
    if t.get_children():
        t.pack_start(texto("+", "mas"), False, False, 0)
    for k in teclas:
        c = codigo[teclas.index(k)] if varias else None
        t.pack_start(suelta(k, c) if c else texto(k, *(["mas"] if k == "…" else ["tecla"]), x=.5), False, False, 0)
    titulo = texto(que, "que")
    izq = columna(titulo, *([texto(detalle, "tenue")] if detalle else []), sep=1, valign=Gtk.Align.CENTER)
    for w in izq.get_children():
        w.set_tooltip_text(w.get_text())
    c = Gtk.Box(spacing=12, margin_start=16, margin_end=14)      # el EventBox no hace caso del padding
    c.pack_start(izq, True, True, 0)
    c.pack_end(t, False, False, 0)
    entera = not varias and codigo[0]
    e = clase(Gtk.Button(can_focus=False) if entera else Gtk.EventBox(), "atajo")
    if entera:
        e.connect("clicked", desplegar if diez else lambda *_: pulsar(codigo[0]))
    e.add(c)
    e.set_size_request(-1, 58)
    return e


class Chuleta(A.App):
    def do_activate(self):
        if self.panel:
            return self.quit()
        self.css = Gtk.CssProvider()
        self.css.load_from_data(estilo())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.todas, self.menu = hojas(), {}
        try:                                         # la ventana en uso, sobre la que se haran los atajos
            self.previa = Fondos.hypr("activewindow").get("address", "")
        except (OSError, ValueError, subprocess.SubprocessError):
            self.previa = ""
        lado = clase(columna(fila(texto("󰌌", "glifo"), texto(tr("Atajos"), "marca"), margin_start=10, margin_bottom=8), sep=4), "lado")
        lado.set_size_request(200, -1)
        for clave, glifo, nombre, _ in self.todas:
            b = boton(fila(texto(glifo, "glifo"), texto(nombre)), lambda c=clave: self.abrir(c))
            b.set_can_focus(False)
            self.menu[clave] = b
            lado.pack_start(b, False, False, 0)
        lado.pack_end(texto(tr("󰄛  hecho en casa"), "tenue", x=.5), False, False, 0)
        self.glifo, self.titulo = texto("", "insignia", x=.5), texto("", "grande")
        self.busca = Gtk.SearchEntry(placeholder_text=tr("Escribe para buscar…"), width_chars=24, valign=Gtk.Align.CENTER)
        self.busca.connect("changed", lambda *_: self.buscar())
        self.busca.connect("key-press-event", self.tecla)
        self.busca.connect("stop-search", lambda *_: self.salir())
        cerrar = boton("✕", self.quit, "redondo")
        cerrar.set_can_focus(False)
        arriba = Gtk.Box(spacing=14)
        arriba.pack_start(self.glifo, False, False, 0)
        arriba.pack_start(self.titulo, True, True, 0)
        arriba.pack_end(cerrar, False, False, 0)
        arriba.pack_end(self.busca, False, False, 0)
        self.rollo = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        derecha = columna(arriba, sep=14)
        derecha.pack_start(self.rollo, True, True, 0)
        derecha.pack_start(texto(tr("Clic  hacerlo ya      Escribe para buscar      ↑ ↓  cambiar de sección      Esc  cerrar"), "tenue", x=.5), False, False, 0)
        self.panel = clase(Gtk.Box(spacing=20), "panel")
        self.panel.set_size_request(1140, 690)
        self.panel.pack_start(lado, False, False, 0)
        self.panel.pack_start(derecha, True, True, 0)
        self.abrir(self.todas[0][0])
        self.ventana()
        self.busca.grab_focus()

    def abrir(self, clave):
        self.actual = clave
        if self.busca.get_text():
            return self.busca.set_text("")           # al vaciarse, buscar() vuelve aqui
        _, glifo, nombre, filas = next(h for h in self.todas if h[0] == clave)
        self.mostrar(glifo, nombre, filas)
        for c, b in self.menu.items():
            marcar(b, c == clave)

    def buscar(self):
        partes = simple(self.busca.get_text()).replace("+", " ").split()
        if not partes:
            return self.abrir(self.actual)
        def casan(con_seccion):
            return [f for h in self.todas for f in h[3]
                    if all(p in (simple(" ".join(f[1])).split() if len(p) == 1 else      # una letra sola es una tecla
                                 simple(f"{h[2] if con_seccion else ''} {' '.join(f[0] + f[1])} {f[2]} {f[3]}")) for p in partes)]
        salen = casan(False) or casan(True)          # por el nombre de la seccion, solo si no hay nada mejor
        for b in self.menu.values():
            marcar(b, False)
        self.mostrar("󰍉", (tr("{} encontrado") if len(salen) == 1 else tr("{} encontrados")).format(len(salen)) if salen else tr("No encontré nada"), salen)

    def mostrar(self, glifo, nombre, filas):
        self.glifo.set_text(glifo)
        self.titulo.set_text(nombre)
        viejo = self.rollo.get_child()
        if viejo:
            viejo.destroy()
        malla = Gtk.Grid(row_spacing=10, column_spacing=10, column_homogeneous=True, margin_end=8, valign=Gtk.Align.START)
        for i, f in enumerate(filas):
            malla.attach(ficha(*f, self.hacer), i % 2, i // 2, 1, 1)
        if len(filas) == 1:
            malla.attach(Gtk.Box(), 1, 0, 1, 1)
        self.rollo.add(malla)
        self.rollo.show_all()
        self.rollo.get_vadjustment().set_value(0)

    def hacer(self, c):
        """Cierra la chuleta y hace el atajo. Volumen, brillo y musica la dejan abierta, para pulsar varias veces."""
        if c == ESTA:
            return self.quit()
        modo, m, t = c
        sigue = not modo and not m and t not in ("xf86sleep", "mouse:274")
        clave = json.dumps(f"{modo}|{m}|{t}")
        orden = f"hacer_atajo({clave})" if sigue or not self.previa else f"hacer_atajo({clave}, {json.dumps(self.previa)})"
        # la espera deja que la ventana recupere el teclado
        A.lanzar("sh", "-c", 'sleep "$1"; r=$(hyprctl eval "$2"); case $r in error*) notify-send -i preferences-desktop-keyboard-shortcuts -a "$3" "$4" "$r";; esac',
                 "sh", "0" if sigue else "0.3", orden, tr("Atajos"), tr("No se pudo hacer ese atajo"))
        if not sigue:
            self.quit()

    def salir(self):
        self.busca.set_text("") if self.busca.get_text() else self.quit()

    def tecla(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            self.salir()
            return True
        if e.keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            claves = [h[0] for h in self.todas]
            self.abrir(claves[(claves.index(self.actual) + (1 if e.keyval == Gdk.KEY_Down else -1)) % len(claves)])
            return True
        return False


def lista():
    """Todo en texto, para el buscador de Super+Alt+K."""
    for _, _, seccion, filas in hojas():
        for mods, teclas, que, detalle, _ in filas:
            print(" + ".join([*(m for m in mods if m != "*"), " ".join(teclas)]), "—", que + (f" ({detalle})" if detalle else ""), f"· {seccion}")


if __name__ == "__main__":
    if sys.argv[1:] == ["lista"]:
        sys.exit(lista())
    Chuleta(application_id="local.Atajos").run([])
