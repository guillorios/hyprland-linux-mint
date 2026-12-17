-- Configuracion de Hyprland en Lua (Hyprland 0.57 ya no lee los .conf).
-- Basada en los dotfiles de JaKooLit (https://github.com/JaKooLit/Hyprland-Dots), GPL-3.0.
-- Tus cambios van en personal.lua: se lee al final y el instalador nunca lo pisa.
-- Se siguen leyendo de su .conf, porque los menus los reescriben:
--   colores      -> wallust/wallust-hyprland.conf
--   animaciones  -> UserConfigs/UserAnimations.conf

local home        = os.getenv("HOME")
local hypr        = home .. "/.config/hypr"
local scripts     = hypr .. "/scripts"
local userScripts = hypr .. "/UserScripts"
local mod         = "SUPER"
local term        = "kitty"
local files       = "thunar"

local function trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end

local function readLines(path)
    local out, f = {}, io.open(path, "r")
    if not f then return out end
    for line in f:lines() do out[#out + 1] = trim((line:gsub("#.*$", ""))) end
    f:close()
    return out
end

---------------- MONITORES ----------------
-- Cualquier pantalla: su mejor resolución, colocada automáticamente.
-- Para fijar posiciones usa nwg-displays o personal.lua.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
-- nwg-displays guarda sus cambios en monitors.lua, que manda sobre lo de arriba.
-- Si el archivo no existe, se usan los valores de arriba.
do
    local f = io.open(hypr .. "/monitors.lua", "r")
    if f then
        f:close()
        require("monitors")
    end
end

-- Cuantos escritorios tiene cada pantalla: se elige en Super+C > Pantalla (UserScripts/Escritorios.py)
local escritorios = 0
for _, linea in ipairs(readLines(hypr .. "/escritorios")) do
    local pantalla, cuantos = linea:match("^(%S+)%s+(%d+)")
    for i = 1, tonumber(cuantos) or 0 do
        escritorios = escritorios + 1
        hl.workspace_rule({ workspace = tostring(escritorios), monitor = pantalla, default = i == 1 })
    end
end
if escritorios == 0 then escritorios = 10 end

-- Escritorio especial (Super+U) con margen alrededor; reemplaza al
-- special_scale_factor = 0.8, que quedo obsoleto en Hyprland 0.57
hl.workspace_rule({ workspace = "special:special", gaps_out = { top = 100, right = 190, bottom = 100, left = 190 } })

---------------- VARIABLES DE ENTORNO ----------------
hl.env("EDITOR", "nvim")
hl.env("DOTS_VERSION", "2.3.19")
hl.env("GDK_BACKEND", "wayland,x11,*")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("CLUTTER_BACKEND", "wayland")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
hl.env("QT_WAYLAND_DISABLE_WINDOWDECORATION", "1")
hl.env("QT_QPA_PLATFORMTHEME", "qt5ct")
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")
hl.env("QT_QUICK_CONTROLS_STYLE", "org.hyprland.style")
hl.env("GDK_SCALE", "1")
hl.env("QT_SCALE_FACTOR", "1")
hl.env("XCURSOR_THEME", "Bibata-Modern-Classic")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_THEME", "Bibata-Modern-Classic")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("MOZ_ENABLE_WAYLAND", "1")
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")
-- Solo con el controlador propietario de NVIDIA cargado
do
    local f = io.open("/proc/driver/nvidia/version", "r")
    if f then
        f:close()
        hl.env("LIBVA_DRIVER_NAME", "nvidia")
        hl.env("__GLX_VENDOR_LIBRARY_NAME", "nvidia")
        hl.env("NVD_BACKEND", "direct")
    end
end
hl.env("GSK_RENDERER", "ngl")

---------------- INICIO ----------------
local startup = {
    hypr .. "/initial-boot.sh",
    "test -f " .. hypr .. "/apariencia.dconf && dconf load /org/gnome/desktop/interface/ < " .. hypr .. "/apariencia.dconf",   -- iconos y letra elegidos en Super+C, aunque otro escritorio los cambie
    "swww-daemon --format xrgb",
    userScripts .. "/Fondo.sh restaurar",
    userScripts .. "/FondoVivo.py",          -- lluvia y luces en los fondos de FondosVivos.json
    userScripts .. "/Escritorio.py",         -- iconos del escritorio y barra lateral
    userScripts .. "/Mascota.sh iniciar",     -- oneko, si quedo activado
    "dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP",
    "systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP",
    scripts .. "/Dropterminal.sh 'kitty --class kitty-dropterm'",
    scripts .. "/Polkit.sh",
    "nm-applet --indicator",
    "swaync",
    userScripts .. "/Escritorios.py iniciar; exec waybar",     -- primero, cuantos escritorios lleva cada pantalla
    "wl-paste --type text --watch cliphist store",
    "wl-paste --type image --watch cliphist store",
    "hypridle",
    userScripts .. "/LimiteCPU.sh",           -- tope del procesador segun el modo de energia; sin permiso no hace nada
    scripts .. "/Hyprsunset.sh init",
    userScripts .. "/Ecualizador.py iniciar",   -- solo si quedo encendido en el panel
    "blueman-applet",
    "ags",
    "ags -b widgets -c " .. os.getenv("HOME") .. "/.config/ags-widgets/config.js",
}
hl.on("hyprland.start", function()
    for _, cmd in ipairs(startup) do hl.exec_cmd(cmd) end
end)

---------------- COLORES (wallust) ----------------
local c = { color0 = "rgb(3F3E40)", color1 = "rgb(151016)", color12 = "rgb(241A23)", color15 = "rgb(C8A7B9)" }
for _, line in ipairs(readLines(hypr .. "/wallust/wallust-hyprland.conf")) do
    local name, value = line:match("^%$(%w+)%s*=%s*(rgba?%(%x+%))")
    if name then c[name] = value end
end

---------------- AJUSTES ----------------
hl.config({
    general = {
        border_size = 1, gaps_in = 2, gaps_out = 4,
        col = { active_border = c.color13 or "rgb(9A9A9A)" },  -- borde con foco: color del tema (wallust)
        resize_on_border = true,
        layout = "dwindle",
    },
    decoration = {
        rounding = 0,
        active_opacity = 1.0, inactive_opacity = 0.9, fullscreen_opacity = 1.0,
        dim_inactive = true, dim_strength = 0.1, dim_special = 0.8,
        shadow = { enabled = false, range = 5, render_power = 1, color = c.color1, color_inactive = c.color12 },
        blur = {
            enabled = true, size = 5, passes = 2,
            ignore_opacity = true, new_optimizations = true, special = true, popups = true,
        },
    },
    group = {
        col = { border_active = c.color15 },
        groupbar = { col = { active = c.color0 } },
    },
    dwindle = { preserve_split = true },
    master = { new_status = "master", new_on_top = true, mfact = 0.5 },
    input = {
        kb_layout = "latam,us", kb_variant = ",intl", kb_model = "", kb_options = "", kb_rules = "",
        repeat_rate = 50, repeat_delay = 300,
        sensitivity = 0,
        numlock_by_default = true, left_handed = false,
        follow_mouse = 1, float_switch_override_focus = 0,
        touchpad = {
            disable_while_typing = true, natural_scroll = true, clickfinger_behavior = false,
            middle_button_emulation = false, tap_to_click = true, drag_lock = 0,
        },
        touchdevice = { enabled = true },
        tablet = { transform = 0, left_handed = false },
    },
    gestures = {
        workspace_swipe_distance = 500, workspace_swipe_invert = true,
        workspace_swipe_min_speed_to_force = 30, workspace_swipe_cancel_ratio = 0.5,
        workspace_swipe_create_new = true, workspace_swipe_forever = true,
    },
    misc = {
        disable_hyprland_logo = true, disable_splash_rendering = true,
        vrr = 2, mouse_move_enables_dpms = true,
        enable_swallow = false, swallow_regex = "^(kitty)$",
        focus_on_activate = false, initial_workspace_tracking = 0, middle_click_paste = false,
        enable_anr_dialog = true, anr_missed_pings = 15, allow_session_lock_restore = true,
    },
    binds = { workspace_back_and_forth = false, allow_workspace_cycles = true, pass_mouse_when_bound = false },
    xwayland = { enabled = true, force_zero_scaling = true },
    render = { direct_scanout = 0 },
    cursor = {
        sync_gsettings_theme = true, no_hardware_cursors = 1, enable_hyprcursor = true,
        warp_on_change_workspace = 2, no_warps = true,
    },
})

---------------- ANIMACIONES ----------------
local function tope(v) return math.max(-1, math.min(2, tonumber(v) or 0)) end   -- Hyprland no admite curvas mas alla
for _, line in ipairs(readLines(hypr .. "/UserConfigs/UserAnimations.conf")) do
    local key, value = line:match("^(%w+)%s*=%s*(.+)$")
    local p = {}
    for part in ((value or "") .. ","):gmatch("([^,]*),") do p[#p + 1] = trim(part) end
    if key == "enabled" then
        hl.config({ animations = { enabled = value == "yes" or value == "true" or value == "1" or value == "on" } })
    elseif key == "bezier" and #p >= 5 then
        hl.curve(p[1], { type = "bezier", points = { { tope(p[2]), tope(p[3]) }, { tope(p[4]), tope(p[5]) } } })
    elseif key == "animation" and #p >= 2 then
        local on = p[2] == "1" or p[2] == "yes" or p[2] == "true" or p[2] == "on"
        hl.animation({
            leaf = p[1], enabled = on, speed = math.min(tonumber(p[3]) or 1, 100), -- 100 es el maximo permitido
            bezier = p[4] or "default", style = p[5] ~= "" and p[5] or nil,
        })
    end
end

-- Cambios hechos en el panel de configuracion (UserScripts/Ajustes.py)
if #readLines(hypr .. "/ajustes.lua") > 0 then pcall(dofile, hypr .. "/ajustes.lua") end

---------------- GESTOS ----------------
local function zoom(mult)
    return function()
        local now = math.max(tonumber(hl.get_config("cursor.zoom_factor")) or 1, 1)
        hl.config({ cursor = { zoom_factor = math.max(now * mult, 1) } })
    end
end
hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 4, direction = "up",   action = zoom(1.5) })
hl.gesture({ fingers = 4, direction = "down", action = zoom(1 / 1.5) })
hl.gesture({ fingers = 3, direction = "up",   action = function() hl.exec_cmd(scripts .. "/OverviewToggle.sh") end })

---------------- ATAJOS ----------------
-- Guarda que hace cada atajo, para poder pulsarlo con el raton en la chuleta (UserScripts/Atajos.py)
atajos = {}                        -- "modo|modificadores|tecla" -> acciones
local submapa = ""
local function claveAtajo(keys)
    local m, tecla = { SHIFT = false, CTRL = false, ALT = false, SUPER = false }, ""
    for t in keys:gmatch("[^+]+") do
        tecla = trim(t):upper()
        for k in pairs(m) do m[k] = m[k] or tecla:find(k, 1, true) ~= nil end
    end
    local n = tonumber(tecla:match("^CODE:(%d+)$"))
    if n and n >= 10 and n <= 19 then tecla = tostring((n - 9) % 10) end
    return submapa .. "|" .. (m.SHIFT and 1 or 0) + (m.CTRL and 4 or 0) + (m.ALT and 8 or 0) + (m.SUPER and 64 or 0) .. "|" .. tecla:lower()
end
bind_original, unbind_original, submap_original = bind_original or hl.bind, unbind_original or hl.unbind, submap_original or hl.define_submap
hl.bind = function(keys, accion, ...)
    local c = claveAtajo(keys)
    atajos[c] = atajos[c] or {}
    table.insert(atajos[c], accion)
    return bind_original(keys, accion, ...)
end
hl.unbind = function(keys, ...)
    if type(keys) == "string" then
        if keys == "all" then atajos = {} else atajos[claveAtajo(keys)] = nil end
    end
    return unbind_original(keys, ...)
end
hl.define_submap = function(nombre, ...)
    local a = { ... }
    for i, f in ipairs(a) do
        if type(f) == "function" then
            a[i] = function(...)
                submapa = nombre
                local ok, e = pcall(f, ...)
                submapa = ""
                if not ok then error(e, 0) end
            end
        end
    end
    return submap_original(nombre, table.unpack(a))
end
-- ventana: la que estaba en uso antes de abrir la chuleta
function hacer_atajo(clave, ventana)
    local acciones = atajos[clave] or error("sin atajo: " .. clave, 0)
    local w = ventana and hl.get_window("address:" .. ventana)
    if w then hl.dispatch(hl.dsp.focus({ window = "address:" .. ventana })) end
    for _, a in ipairs(acciones) do
        if type(a) == "function" then a() else hl.dispatch(a) end
    end
end

local d = hl.dsp
local function bind(keys, desc, action, opts)
    opts = opts or {}
    opts.description = desc
    hl.bind(keys, type(action) == "string" and d.exec_cmd(action) or action, opts)
end
local M, MS, MC, MA = mod .. " + ", mod .. " + SHIFT + ", mod .. " + CTRL + ", mod .. " + ALT + "
local MCS, CA = mod .. " + CTRL + SHIFT + ", "CTRL + ALT + "

-- Aplicaciones y menus
local function floatAll()
    local ws = hl.get_active_workspace()
    if not ws then return end
    local wins, allFloating = hl.get_workspace_windows(ws), true
    for _, w in ipairs(wins) do allFloating = allFloating and w.floating end
    for _, w in ipairs(wins) do
        hl.dispatch(d.window.float({ window = w, action = allFloating and "unset" or "set" }))
    end
end

bind(M .. "D", "all applications", userScripts .. "/Rejilla.py")
bind(MS .. "D", "app launcher", userScripts .. "/Aplicaciones.sh")
bind(M .. "B", "open default browser", "xdg-open \"https://\"")
bind(M .. "A", "desktop overview", scripts .. "/OverviewToggle.sh")
bind(M .. "Return", "Open terminal", term)
bind(M .. "E", "file manager", files)
bind(MA .. "H", "help / cheat sheet", scripts .. "/KeyHints.sh")
bind(MA .. "R", "refresh bar and menus", scripts .. "/Refresh.sh")
bind(MA .. "E", "emoji menu", scripts .. "/RofiEmoji.sh")
bind(M .. "S", "web search", scripts .. "/RofiSearch.sh")
bind(MC .. "S", "window switcher", "rofi -show window")
bind(MA .. "O", "toggle blur", scripts .. "/ChangeBlur.sh")
bind(MS .. "G", "toggle game mode", scripts .. "/GameMode.sh")
bind(MA .. "L", "toggle master/dwindle layout", scripts .. "/ChangeLayout.sh")
bind(MA .. "V", "clipboard manager", scripts .. "/ClipManager.sh")
bind(MC .. "R", "rofi theme selector", scripts .. "/RofiThemeSelector.sh")
bind(MCS .. "R", "rofi theme selector (modified)", "pkill rofi || true && " .. scripts .. "/RofiThemeSelector-modified.sh")
bind(MS .. "F", "fullscreen", d.window.fullscreen({ mode = "fullscreen" }))
bind(MC .. "F", "maximize window", d.window.fullscreen({ mode = "maximized" }))
bind(M .. "SPACE", "Float current window", d.window.float({ action = "toggle" }))
bind(MA .. "SPACE", "Float all windows", floatAll)
bind(MS .. "Return", "DropDown terminal", scripts .. "/Dropterminal.sh 'kitty --class kitty-dropterm'")
bind(MA .. "mouse_down", "zoom in", zoom(2))
bind(MA .. "mouse_up", "zoom out", zoom(0.5))
bind("SUPER + CTRL + ALT + " .. "B", "toggle waybar on/off", "pkill -SIGUSR1 waybar")
bind(MC .. "B", "waybar styles menu", scripts .. "/WaybarStyles.sh")
bind(MA .. "B", "waybar layout menu", scripts .. "/WaybarLayout.sh")
bind(M .. "N", "toggle night light", scripts .. "/Hyprsunset.sh toggle")
bind(MS .. "M", "online music", userScripts .. "/RofiBeats.sh")
bind(M .. "C", "desktop settings (colors, windows, sound)", userScripts .. "/Ajustes.py")
bind(M .. "W", "wallpaper carousel", userScripts .. "/Fondos.py")
bind(MS .. "W", "wallpaper effects", userScripts .. "/WallpaperEffects.sh")
bind(CA .. "W", "random wallpaper", userScripts .. "/WallpaperRandom.sh")
bind(MC .. "O", "toggle active window opacity", d.window.set_prop({ prop = "opaque", value = "toggle" }))
bind(MA .. "K", "search keybinds", scripts .. "/KeyBinds.sh")
bind(MS .. "A", "animations menu", scripts .. "/Animations.sh")
bind(MS .. "O", "change oh-my-zsh theme", userScripts .. "/ZshChangeTheme.sh")
bind("Alt_L + Shift_L", "switch keyboard layout globally", userScripts .. "/Idioma.py alternar", { locked = true, non_consuming = true })
bind("Shift_L + Alt_L", "switch keyboard layout globally", userScripts .. "/Idioma.py alternar", { locked = true, non_consuming = true })
bind(MA .. "C", "calculator", userScripts .. "/RofiCalc.sh")
bind(MC .. "F9", "move workspace to left monitor", d.workspace.move({ monitor = "l" }))
bind(MC .. "F10", "move workspace to right monitor", d.workspace.move({ monitor = "r" }))
bind(MC .. "F11", "move workspace to up monitor", d.workspace.move({ monitor = "u" }))
bind(MC .. "F12", "move workspace to down monitor", d.workspace.move({ monitor = "d" }))
bind(CA .. "Delete", "exit Hyprland", d.exit())
bind(M .. "Q", "close active window", d.window.close())
bind(MS .. "Q", "Terminate active process", scripts .. "/KillActiveProcess.sh")
bind(CA .. "L", "lock screen", scripts .. "/LockScreen.sh")
bind(CA .. "P", "powermenu", scripts .. "/Wlogout.sh")
bind(MS .. "N", "notification panel", "swaync-client -t -sw")
bind(MS .. "E", "Quick settings menu", scripts .. "/Kool_Quick_Settings.sh")
bind(MC .. "D", "remove master", d.layout("removemaster"))
bind(M .. "I", "add master", d.layout("addmaster"))
bind(MC .. "Return", "swap with master", d.layout("swapwithmaster"))
bind(M .. "P", "toggle pseudo (dwindle)", d.window.pseudo())
bind(M .. "M", "set split ratio 0.3", d.layout("splitratio 0.3"))
bind("ALT + " .. "Tab", "cycle next window", d.window.cycle_next())
bind("ALT + " .. "Tab", "bring active to top", d.window.alter_zorder({ mode = "top" }))
bind("XF86AudioRaiseVolume", "volume up", scripts .. "/Volume.sh --inc", { locked = true, repeating = true })
bind("XF86AudioLowerVolume", "volume down", scripts .. "/Volume.sh --dec", { locked = true, repeating = true })
bind("XF86AudioMicMute", "toggle mic mute", scripts .. "/Volume.sh --toggle-mic", { locked = true })
bind("XF86AudioMute", "toggle mute", scripts .. "/Volume.sh --toggle", { locked = true })
bind("XF86Sleep", "sleep", "systemctl suspend", { locked = true })
bind("XF86RFKill", "airplane mode", scripts .. "/AirplaneMode.sh", { locked = true })
bind("XF86AudioPause", "pause", scripts .. "/MediaCtrl.sh --pause", { locked = true })
bind("XF86AudioPlay", "play", scripts .. "/MediaCtrl.sh --pause", { locked = true })
bind("XF86AudioNext", "next track", scripts .. "/MediaCtrl.sh --nxt", { locked = true })
bind("XF86AudioPrev", "previous track", scripts .. "/MediaCtrl.sh --prv", { locked = true })
bind("XF86AudioStop", "stop", scripts .. "/MediaCtrl.sh --stop", { locked = true })
bind(M .. "Print", "screenshot now", scripts .. "/ScreenShot.sh --now")
bind(MS .. "Print", "screenshot (area)", scripts .. "/ScreenShot.sh --area")
bind(MC .. "Print", "screenshot in 5s", scripts .. "/ScreenShot.sh --in5")
bind(MCS .. "Print", "screenshot in 10s", scripts .. "/ScreenShot.sh --in10")
bind("ALT + " .. "Print", "screenshot active window", scripts .. "/ScreenShot.sh --active")
bind(MS .. "S", "screenshot (swappy)", scripts .. "/ScreenShot.sh --swappy")
bind(MS .. "left", "resize left (-50)", d.window.resize({ x = -50, y = 0, relative = true }), { repeating = true })
bind(MS .. "right", "resize right (+50)", d.window.resize({ x = 50, y = 0, relative = true }), { repeating = true })
bind(MS .. "up", "resize up (-50)", d.window.resize({ x = 0, y = -50, relative = true }), { repeating = true })
bind(MS .. "down", "resize down (+50)", d.window.resize({ x = 0, y = 50, relative = true }), { repeating = true })
-- Flotante: avanza 50 px. Mosaico: se mueve en esa direccion.
local function moveWin(dir, x, y)
    return function()
        local w = hl.get_active_window()
        if not w then return end
        if w.floating then
            hl.dispatch(d.window.move({ x = x, y = y, relative = true }))
        else
            hl.dispatch(d.window.move({ direction = dir }))
        end
    end
end
bind(MC .. "left", "move window left", moveWin("left", -50, 0), { repeating = true })
bind(MC .. "right", "move window right", moveWin("right", 50, 0), { repeating = true })
bind(MC .. "up", "move window up", moveWin("up", 0, -50), { repeating = true })
bind(MC .. "down", "move window down", moveWin("down", 0, 50), { repeating = true })

-- Modo ventana (Win+R): WASD mueve, HJKL redimensiona, Espacio flota, C centra, Esc/Enter sale
bind(M .. "R", "window mode", d.submap("ventana"))
hl.define_submap("ventana", function()
    local rep = function() return { repeating = true } end
    bind("A", "window mode: move left", moveWin("left", -50, 0), rep())
    bind("D", "window mode: move right", moveWin("right", 50, 0), rep())
    bind("W", "window mode: move up", moveWin("up", 0, -50), rep())
    bind("S", "window mode: move down", moveWin("down", 0, 50), rep())
    bind("H", "window mode: narrower", d.window.resize({ x = -50, y = 0, relative = true }), rep())
    bind("L", "window mode: wider", d.window.resize({ x = 50, y = 0, relative = true }), rep())
    bind("K", "window mode: shorter", d.window.resize({ x = 0, y = -50, relative = true }), rep())
    bind("J", "window mode: taller", d.window.resize({ x = 0, y = 50, relative = true }), rep())
    bind("SPACE", "window mode: toggle float", d.window.float({ action = "toggle" }))
    bind("C", "window mode: center", d.window.center())
    bind("Escape", "window mode: exit", d.submap("reset"))
    bind("Return", "window mode: exit", d.submap("reset"))
    bind(M .. "R", "window mode: exit", d.submap("reset"))
end)
local avisoModo
hl.on("keybinds.submap", function()
    if avisoModo then avisoModo:dismiss(); avisoModo = nil end
    if hl.get_current_submap() == "ventana" then
        avisoModo = hl.notification.create({
            text = "WINDOW MODE   WASD move | HJKL resize | Space float | C center | Esc exit",
            timeout = 3600000, color = "rgb(89b4fa)", font_size = 16,
        })
    end
end)

-- Si cambio de pantalla sin mover el raton (clic en los fantasmitas de la barra),
-- el raton acompana al foco; si se queda atras, devuelve el foco a la otra pantalla.
-- Pantalla recien conectada: si no la conoce, le reparte escritorios
hl.on("monitor.added", function() hl.exec_cmd(userScripts .. "/Escritorios.py iniciar") end)
hl.on("monitor.focused", function(mon)
    mon = mon or hl.get_active_monitor()
    local cur = hl.get_monitor_at_cursor()
    if not mon or not cur or cur.name == mon.name then return end   -- cruzo con el raton: nada que hacer
    local destino = mon.name
    local x = math.floor(mon.x + mon.width / mon.scale / 2)
    local y = math.floor(mon.y + mon.height / mon.scale / 2)
    hl.timer(function()
        local ahora = hl.get_monitor_at_cursor()
        if ahora and ahora.name == destino then return end
        -- se lee aqui y no antes: el aviso llega antes de que cambie el escritorio
        local m = hl.get_monitor(destino)
        local ws = m and m.active_workspace
        if not ws then return end
        hl.dispatch(hl.dsp.cursor.move({ x = x, y = y }))
        hl.dispatch(hl.dsp.focus({ workspace = ws.id }))
    end, { timeout = 200, type = "oneshot" })
end)

bind(MA .. "left", "swap window left", d.window.swap({ direction = "left" }))
bind(MA .. "right", "swap window right", d.window.swap({ direction = "right" }))
bind(MA .. "up", "swap window up", d.window.swap({ direction = "up" }))
bind(MA .. "down", "swap window down", d.window.swap({ direction = "down" }))
bind(M .. "G", "toggle group", d.group.toggle())
bind(M .. "Tab", "Change Group Forward", d.group.next())
bind(MC .. "Tab", "change active in group", d.group.next())
bind(MS .. "Tab", "Change Group Back", d.group.prev())
bind(MC .. "K", "Move left into group", d.window.move({ into_group = "left" }))
bind(MC .. "L", "Move Right into group", d.window.move({ into_group = "right" }))
bind(MC .. "H", "Move active out of group", d.window.move({ out_of_group = true }))

-- Foco
for _, dir in ipairs({ "left", "right", "up", "down" }) do
    bind(M .. dir, "focus " .. dir, d.focus({ direction = dir }))
end

-- Teclado 60%: Win+HJKL cambia el foco, Win+Shift+HJKL intercambia ventanas
for key, dir in pairs({ H = "left", J = "down", K = "up", L = "right" }) do
    bind(M .. key, "focus " .. dir, d.focus({ direction = dir }))
    bind(MS .. key, "swap window " .. dir, d.window.swap({ direction = dir }))
end

-- Espacios de trabajo
bind(M .. "Tab", "next workspace", d.focus({ workspace = "m+1" }))
bind(MS .. "Tab", "previous workspace", d.focus({ workspace = "m-1" }))
bind(MS .. "U", "move to special workspace", d.window.move({ workspace = "special" }))
bind(M .. "U", "toggle special workspace", d.workspace.toggle_special())
for i = 1, math.min(escritorios, 10) do
    local key = "code:" .. (9 + i) -- code:10 = tecla 1 ... code:19 = tecla 0
    bind(M .. key, "workspace " .. i, d.focus({ workspace = i }))
    bind(MS .. key, "move to workspace " .. i, d.window.move({ workspace = i, follow = true }))
    bind(MC .. key, "move silently to workspace " .. i, d.window.move({ workspace = i, follow = false }))
end
bind(MS .. "bracketleft", "move to previous workspace", d.window.move({ workspace = "-1", follow = true }))
bind(MS .. "bracketright", "move to next workspace", d.window.move({ workspace = "+1", follow = true }))
bind(MC .. "bracketleft", "move silently to previous workspace", d.window.move({ workspace = "-1", follow = false }))
bind(MC .. "bracketright", "move silently to next workspace", d.window.move({ workspace = "+1", follow = false }))
bind(M .. "mouse_down", "next workspace", d.focus({ workspace = "e+1" }))
bind(M .. "mouse_up", "previous workspace", d.focus({ workspace = "e-1" }))
bind(M .. "period", "next workspace", d.focus({ workspace = "e+1" }))
bind(M .. "comma", "previous workspace", d.focus({ workspace = "e-1" }))

-- Raton
bind(M .. "mouse:272", "move window", d.window.drag(), { mouse = true })
bind(M .. "mouse:273", "resize window", d.window.resize(), { mouse = true })

-- Ventanitas emergentes (UserScripts/Ventanita.py): Escape las esconde sin cerrarlas.
-- La tecla llega igual a los programas.
local ventanitas = {
    spotify  = { clase = "^([Ss]potify)$", color = "rgb(1ed760)" },
    whatsapp = { clase = "^((msedge|chrome|brave|chromium|vivaldi)-(_?hnpfjngllnobngcgfapefoaidbinmjnm|web\\.whatsapp\\.com__).*)$", color = "rgb(25d366)" },
    discord  = { clase = "^(discord)$", color = "rgb(8c9eff)" },
    gmail    = { clase = "^((msedge|chrome|brave|chromium|vivaldi)-(_?fmgjjmmmlfnkbppncabfkddbjimcfncm|mail\\.google\\.com__).*)$", color = "rgb(ff6b5e)" },
}
local function es_ventanita(w)
    if not w.floating then return false end
    local c = w.class:lower()
    return c == "spotify" or c == "discord" or c:find("^%a+%-_?hnpfjngllnob") ~= nil or c:find("^%a+%-_?fmgjjmmmlfnk") ~= nil
        or c:find("^%a+%-web%.whatsapp%.com__") ~= nil or c:find("^%a+%-mail%.google%.com__") ~= nil
end
-- Las que se ven ahora, en cualquier pantalla
local function ventanitas_abiertas()
    local r = {}
    for _, w in ipairs(hl.get_windows()) do
        local m = w.monitor
        local aqui = m and m.active_workspace
        if aqui and w.workspace and w.workspace.name == aqui.name and es_ventanita(w) then r[#r + 1] = w end
    end
    return r
end
function esconder_ventanita()       -- tenga o no el foco
    for _, w in ipairs(ventanitas_abiertas()) do
        hl.dispatch(d.window.move({ workspace = "special:ventanitas", follow = false, window = w }))
    end
end
bind("Escape", "hide popup app window", function() esconder_ventanita() end, { non_consuming = true })

-- Un clic por fuera tambien las esconde, si empieza y termina fuera: asi se puede arrastrar un archivo hasta ellas.
-- No cuentan la barra (alli estan sus iconos) ni los dialogos de la propia aplicacion o el de elegir un archivo.
local function dentro(p, w)
    return p.x >= w.at.x and p.x < w.at.x + w.size.x and p.y >= w.at.y and p.y < w.at.y + w.size.y
end
function raton_fuera()
    local abiertas = ventanitas_abiertas()
    local p, m = hl.get_cursor_pos(), hl.get_monitor_at_cursor()
    if #abiertas == 0 or not p or not m then return false end
    local r, ancho, alto = m.reserved, m.width / m.scale, m.height / m.scale
    if p.x < m.x + r.left or p.x >= m.x + ancho - r.right or p.y < m.y + r.top or p.y >= m.y + alto - r.bottom then return false end
    local activa, debajo = hl.get_active_window(), false
    for _, w in ipairs(hl.get_windows()) do
        if w.workspace and m.active_workspace and w.workspace.name == m.active_workspace.name and dentro(p, w) then
            if es_ventanita(w) or w.floating and (w.class:lower():find("portal") or w.pid == abiertas[1].pid) then return false end
            debajo = true
        end
    end
    -- sobre otra ventana, pero el foco sigue en la ventanita: es un menu suyo que se sale del borde
    return not (debajo and activa and es_ventanita(activa))
end
local empezo_fuera = false
bind("mouse:272", "click outside: hide popup app window", function() empezo_fuera = raton_fuera() end, { non_consuming = true })
bind("mouse:272", "click outside: hide popup app window", function()
    if empezo_fuera and raton_fuera() then esconder_ventanita() end
    empezo_fuera = false
end, { non_consuming = true, release = true })

-- Portatil
bind("XF86KbdBrightnessDown", "keyboard brightness down", scripts .. "/BrightnessKbd.sh --dec", { repeating = true })
bind("XF86KbdBrightnessUp", "keyboard brightness up", scripts .. "/BrightnessKbd.sh --inc", { repeating = true })
bind("XF86MonBrightnessDown", "brightness down", scripts .. "/Brightness.sh --dec", { repeating = true })
bind("XF86MonBrightnessUp", "brightness up", scripts .. "/Brightness.sh --inc", { repeating = true })
bind("XF86Launch1", "rog control center", "rog-control-center")
bind("XF86Launch3", "keyboard RGB profile", "asusctl led-mode -n")
bind("XF86Launch4", "fan profile", "asusctl profile -n")
bind("XF86TouchpadToggle", "toggle touchpad", scripts .. "/TouchPad.sh")
bind(M .. "F6", "screenshot", scripts .. "/ScreenShot.sh --now")
bind(MS .. "F6", "screenshot (area)", scripts .. "/ScreenShot.sh --area")
bind(MC .. "F6", "screenshot (5 secs)", scripts .. "/ScreenShot.sh --in5")
bind(MA .. "F6", "screenshot (10 secs)", scripts .. "/ScreenShot.sh --in10")
bind("ALT + F6", "screenshot (active window)", scripts .. "/ScreenShot.sh --active")

---------------- REGLAS DE VENTANAS ----------------
local function rule(match, effects)
    effects.match = match
    hl.window_rule(effects)
end
rule({ class = "^([Ff]irefox|org.mozilla.firefox|[Ff]irefox-esr|[Ff]irefox-bin)$" }, { tag = "+browser" })
rule({ class = "^([Gg]oogle-chrome(-beta|-dev|-unstable)?)$" }, { tag = "+browser" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(chrome-.+-Default)$" }, { tag = "+browser" })
rule({ class = "^([Cc]hromium)$" }, { tag = "+browser" })
rule({ class = "^([Mm]icrosoft-edge(-stable|-beta|-dev|-unstable))$" }, { tag = "+browser" })
rule({ class = "^(Brave-browser(-beta|-dev|-unstable)?)$" }, { tag = "+browser" })
rule({ class = "^([Tt]horium-browser|[Cc]achy-browser)$" }, { tag = "+browser" })
rule({ class = "^(zen-alpha|zen)$" }, { tag = "+browser" })
rule({ class = "^(swaync-control-center|swaync-notification-window|swaync-client|class)$" }, { tag = "+notif" })
-- Vidrio de las notificaciones: desenfoca lo que hay detras de las tarjetas, no su sombra
hl.layer_rule({ match = { namespace = "^swaync-.*" }, blur = true, ignore_alpha = 0.55 })
hl.layer_rule({ match = { namespace = "^fondos$" }, blur = true, ignore_alpha = 0.5 })   -- carrusel de fondos
hl.layer_rule({ match = { namespace = "^ajustes$" }, blur = true, ignore_alpha = 0.5 })  -- panel de configuracion
rule({ title = "^(KooL Quick Cheat Sheet)$" }, { tag = "+KooL_Cheat" })
rule({ title = "^(KooL Hyprland Settings)$" }, { tag = "+KooL_Settings" })
rule({ class = "^(nwg-displays|nwg-look)$" }, { tag = "+KooL-Settings" })
rule({ class = "^(Alacritty|kitty|kitty-dropterm)$" }, { tag = "+terminal" })
rule({ class = "^([Tt]hunderbird|org.gnome.Evolution)$" }, { tag = "+email" })
rule({ class = "^(eu.betterbird.Betterbird)$" }, { tag = "+email" })
rule({ class = "^(codium|codium-url-handler|VSCodium)$" }, { tag = "+projects" })
rule({ class = "^(VSCode|code|code-url-handler)$" }, { tag = "+projects" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(jetbrains-.+)$" }, { tag = "+projects" })
rule({ class = "^(com.obsproject.Studio)$" }, { tag = "+screenshare" })
rule({ class = "^([Dd]iscord|[Ww]ebCord|[Vv]esktop)$" }, { tag = "+im" })
rule({ class = "^([Ff]erdium)$" }, { tag = "+im" })
rule({ class = "^([Ww]hatsapp-for-linux)$" }, { tag = "+im" })
rule({ class = "^(ZapZap|com.rtosta.zapzap)$" }, { tag = "+im" })
rule({ class = "^(org.telegram.desktop|io.github.tdesktop_x64.TDesktop)$" }, { tag = "+im" })
rule({ class = "^(teams-for-linux)$" }, { tag = "+im" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(im.riot.Riot|Element)$" }, { tag = "+im" })
rule({ class = "^(gamescope)$" }, { tag = "+games" })
rule({ class = "^(steam_app_\\d+)$" }, { tag = "+games" })
rule({ class = "^([Ss]team)$" }, { tag = "+gamestore" })
rule({ title = "^([Ll]utris)$" }, { tag = "+gamestore" })
rule({ class = "^(com.heroicgameslauncher.hgl)$" }, { tag = "+gamestore" })
rule({ class = "^([Tt]hunar|org.gnome.Nautilus|[Pp]cmanfm-qt)$" }, { tag = "+file-manager" })
rule({ class = "^(app.drey.Warp)$" }, { tag = "+file-manager" })
rule({ class = "^([Ww]aytrogen)$" }, { tag = "+wallpaper" })
rule({ class = "^([Aa]udacious)$" }, { tag = "+multimedia" })
rule({ class = "^([Mm]pv|vlc)$" }, { tag = "+multimedia_video" })
rule({ title = "^(ROG Control)$" }, { tag = "+settings" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(wihotspot(-gui)?)$" }, { tag = "+settings" })
-- (ya estaba inactiva en el .conf) rule({ class = "^([Bb]aobab|org.gnome.[Bb]aobab)$" }, { tag = "+settings" })
rule({ class = "^(gnome-disks|wihotspot(-gui)?)$" }, { tag = "+settings" })
rule({ title = "(Kvantum Manager)" }, { tag = "+settings" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(file-roller|org.gnome.FileRoller)$" }, { tag = "+settings" })
rule({ class = "^(nm-applet|nm-connection-editor|blueman-manager)$" }, { tag = "+settings" })
rule({ class = "^(com.saivert.pwvucontrol)$" }, { tag = "+settings" })
rule({ class = "^(qt5ct|qt6ct|[Yy]ad)$" }, { tag = "+settings" })
rule({ class = "(xdg-desktop-portal-gtk)" }, { tag = "+settings" })
rule({ class = "^(org.kde.polkit-kde-authentication-agent-1)$" }, { tag = "+settings" })
rule({ class = "^([Rr]ofi)$" }, { tag = "+settings" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(gnome-system-monitor|org.gnome.SystemMonitor|io.missioncenter.MissionCenter)$" }, { tag = "+viewer" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(evince)$" }, { tag = "+viewer" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(eog|org.gnome.Loupe)$" }, { tag = "+viewer" })
rule({ tag = "multimedia_video*" }, { opacity = "1.0" })
rule({ tag = "browser*" }, { opacity = "0.99 0.8" })
rule({ tag = "projects*" }, { opacity = "0.9 0.8" })
rule({ tag = "im*" }, { opacity = "0.94 0.86" })
rule({ tag = "multimedia*" }, { opacity = "0.94 0.86" })
rule({ tag = "file-manager*" }, { opacity = "0.9 0.8" })
rule({ tag = "terminal*" }, { opacity = "0.9 0.7" })
rule({ tag = "settings*" }, { opacity = "0.8 0.7" })
rule({ tag = "viewer*" }, { opacity = "0.82 0.75" })
rule({ tag = "wallpaper*" }, { opacity = "0.9 0.7" })
rule({ class = "^(gedit|org.gnome.TextEditor|mousepad)$" }, { opacity = "0.8 0.7" })
rule({ class = "^(deluge)$" }, { opacity = "0.9 0.8" })
-- (ya estaba inactiva en el .conf) rule({ class = "^(seahorse)$" }, { opacity = "0.9 0.8" })
rule({ title = "^(Picture-in-Picture)$" }, { opacity = "0.95 0.75" })
rule({ tag = "KooL_Cheat*" }, { size = { "monitor_w * 0.65", "monitor_h * 0.9" } })
rule({ tag = "wallpaper*" }, { size = { "monitor_w * 0.7", "monitor_h * 0.7" } })
rule({ tag = "settings*" }, { size = { "monitor_w * 0.7", "monitor_h * 0.7" } })
rule({ class = "^([Ww]hatsapp-for-linux|ZapZap|com.rtosta.zapzap)$" }, { size = { "monitor_w * 0.6", "monitor_h * 0.7" } })
rule({ class = "^([Ff]erdium)$" }, { size = { "monitor_w * 0.6", "monitor_h * 0.7" } })

-- Ventanitas: siempre emergentes, nunca en el mosaico
for k, v in pairs(ventanitas) do
    rule({ class = v.clase }, { float = true })
    rule({ class = v.clase, float = true }, { rounding = 14, border_size = 2, border_color = v.color,
        animation = k == "spotify" and "slide top" or "slide bottom" })
end
-- Flameshot (capturas): flotante para que no reordene las demás ventanas
rule({ class = "^(flameshot|org.flameshot.Flameshot)$" }, { float = true, no_anim = true })

-- Calculadora: siempre flotante y centrada
rule({ class = "^(gnome-calculator|org.gnome.Calculator)$" }, { float = true, center = true })

-- Volumen por dispositivo: ventana flotante junto al icono de la barra
rule({ class = "^(pavucontrol|org.pulseaudio.pavucontrol)$" }, {
    float = true, size = { 620, 480 }, move = { "monitor_w - 630", "monitor_h - 530" },
})

-- Ventana que pide la contraseña: centrada, con el resto de la pantalla oscurecido
rule({ class = "^(polkit-mate-authentication-agent-1)$" }, {
    float = true, center = true, dim_around = true, stay_focused = true, opacity = "1.0 override", rounding = 14,
})

-- Affinity (Wine): sus paneles y menús son ventanas sueltas que se roban el foco.
-- Sin atenuado, transparencia ni animaciones para que no parpadee el lienzo.
rule({ class = "^(affinity\\.exe)$" }, {
    no_dim = true, no_anim = true, no_blur = true, no_shadow = true, opacity = "1.0 override 1.0 override",
})
rule({ class = "^(affinity\\.exe)$", title = "^$", float = true }, { no_initial_focus = true })

---------------- AJUSTES PERSONALES ----------------
-- personal.lua no forma parte del repositorio: aquí mandas tú.
do
    local f = io.open(hypr .. "/personal.lua", "r")
    if f then
        f:close()
        require("personal")
    end
end
