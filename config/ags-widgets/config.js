// Widgets del escritorio: reloj al centro y anillos de sistema arriba a la derecha, en la primera pantalla.
// Iniciar: ags -b widgets -c ~/.config/ags-widgets/config.js    Cerrar: ags -b widgets -q
import GLib from 'gi://GLib';
import Gdk from 'gi://Gdk?version=3.0';


// ---- Colores del fondo (wallust) ----
const WALLUST = `${GLib.get_user_config_dir()}/hypr/wallust/wallust-hyprland.conf`;
const css = () => {
    const pal = { background: '2B2523', foreground: 'EEDAC4', color14: 'CF9657' };
    for (const m of Utils.readFile(WALLUST).matchAll(/^\$(\w+)\s*=\s*rgb\((\w{6})\)/gm)) pal[m[1]] = m[2];
    return `
@define-color bg #${pal.background}; @define-color fg #${pal.foreground}; @define-color ac #${pal.color14};
* { font-family: "JetBrainsMono Nerd Font"; color: @fg; }
window { background: transparent; }
.card { background: alpha(@bg, .78); border-radius: 14px; padding: 13px; }
.txt { font-size: 12px; }
.dig-h, .dig-f { text-shadow: 0 2px 8px alpha(black, .8); }
.dig-h { font-size: 112px; font-weight: 200; }
.dig-f { font-size: 22px; }
.ring { min-width: 68px; min-height: 68px; font-size: 6px; color: @ac; background: alpha(@fg, .15); }
.ring-v { font-size: 14px; font-weight: bold; }
`;
};

// ---- Reloj ----
// Idioma: el que elige el panel de configuración (Super+C)
const INGLES = Utils.exec(`${Utils.HOME}/.config/hypr/UserScripts/Traduccion.py`).trim() === 'en';
const DIAS = INGLES ? ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'] : ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
const MESES = INGLES ? ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
    'September', 'October', 'November', 'December'] : ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
    'septiembre', 'octubre', 'noviembre', 'diciembre'];
const p2 = n => String(n).padStart(2, '0');
const now = Variable(new Date(), { poll: [1000, () => new Date()] });
// Ancho fijo: si la ventana tiene que crecer justo al crearse, se atasca y no aparece
const digital = () => Widget.Box({ vertical: true, widthRequest: 400, children: [
    Widget.Label({ class_name: 'dig-h', xalign: 0.5,
        label: now.bind().as(d => `${p2(d.getHours())}:${p2(d.getMinutes())}`) }),
    Widget.Label({ class_name: 'dig-f', xalign: 0.5,
        label: now.bind().as(d => INGLES ? `${DIAS[d.getDay()]}, ${MESES[d.getMonth()]} ${d.getDate()}`
            : `${DIAS[d.getDay()]}, ${d.getDate()} de ${MESES[d.getMonth()]}`) }),
]});

// ---- Sistema (valores de 0 a 1) ----
const BATERIA = ['BAT0', 'BAT1', 'BAT2'].map(b => `/sys/class/power_supply/${b}/capacity`)
    .find(r => GLib.file_test(r, GLib.FileTest.EXISTS));
let prev = [0, 0];
function readStats() {
    const c = Utils.readFile('/proc/stat').split('\n')[0].trim().split(/\s+/).slice(1, 9).map(Number);
    const total = c.reduce((a, b) => a + b, 0), idle = c[3] + c[4];
    const cpu = 1 - (idle - prev[1]) / Math.max(1, total - prev[0]);
    prev = [total, idle];
    const mi = Utils.readFile('/proc/meminfo');
    const g = k => Number(mi.match(new RegExp(`${k}:\\s+(\\d+)`))[1]);
    const df = Utils.exec('df --output=pcent /').match(/(\d+)%/);
    return {
        cpu: Math.min(1, Math.max(0, cpu)),
        ram: 1 - g('MemAvailable') / g('MemTotal'),
        disco: df ? Number(df[1]) / 100 : 0,
        bat: Number(BATERIA && Utils.readFile(BATERIA) || 0) / 100,
    };
}
const stats = Variable(readStats(), { poll: [2000, readStats] });
const ITEMS = [['cpu', 'CPU'], ['ram', 'RAM'], ['disco', INGLES ? 'Disk' : 'Disco'], ...(BATERIA ? [['bat', INGLES ? 'Battery' : 'Batería']] : [])];
const anillos = () => Widget.Box({ class_name: 'card', vertical: true, spacing: 11, children: ITEMS.map(([k, n]) =>
    Widget.Box({ vertical: true, spacing: 4, children: [
        Widget.CircularProgress({ class_name: 'ring', rounded: true, start_at: 0.75,
            value: stats.bind().as(s => s[k]),
            child: Widget.Label({ class_name: 'ring-v',
                label: stats.bind().as(s => `${Math.round(s[k] * 100)}%`) }) }),
        Widget.Label({ class_name: 'txt', label: n }),
    ]})) });

// ---- Ventanas: (nombre, pantalla, contenido, posición). La pantalla 0 es la primera ----
const disp = Gdk.Display.get_default();
// El panel de configuracion (Ajustes.py) escribe aqui los que se ocultan: reloj, anillos
const OCULTOS = `${App.configDir}/ocultos`;
const ventana = (name, monitor, child, pos) => {
    if (Utils.readFile(OCULTOS).split(/\s+/).includes(name)) return [];
    return disp.get_monitor(monitor) === null ? [] : [Widget.Window({ name, monitor, layer: 'bottom', exclusivity: 'normal',
        keymode: 'none', click_through: true, child: child(), ...pos })];
};
const ventanas = () => [
    ...ventana('reloj', 0, digital, {}), // sin anchor = centrado
    ...ventana('anillos', 0, anillos, { anchor: ['top', 'right'], margins: [14, 14] }),
];

// Los estilos van antes que las ventanas, para que nazcan con su tamaño final
App.applyCss(css());
App.config({ windows: ventanas() });

// Al conectar o desconectar una pantalla, rehacer las ventanas
let pend = 0;
const rehacer = () => {
    if (pend) GLib.source_remove(pend);
    pend = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, () => {
        pend = 0;
        for (const n of ['reloj', 'anillos'])
            if (App.windows.some(w => w.name === n)) App.removeWindow(n);
        ventanas().forEach(w => App.addWindow(w));
        return GLib.SOURCE_REMOVE;
    });
};
disp.connect('monitor-added', rehacer);
disp.connect('monitor-removed', rehacer);
globalThis.rehacer = rehacer;

// Al cambiar el fondo, actualizar los colores
Utils.monitorFile(WALLUST, () => { App.resetCss(); App.applyCss(css()); });
Utils.monitorFile(OCULTOS, () => rehacer());
