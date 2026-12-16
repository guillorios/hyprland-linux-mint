#!/usr/bin/env bash
# Hyprland en Linux Mint 22.x — instalador
# https://github.com/JaKooLit hizo los dotfiles en los que se basa este repositorio.
#
#   ./instalar.sh                  instala todo (programas y configuración)
#   ./instalar.sh --solo-config    solo copia la configuración
#   ./instalar.sh --solo-programas solo instala los programas
#   ./instalar.sh --sin-ags        sin vista general (Super+A) ni widgets de reloj y sistema
#   ./instalar.sh --ciudad "Bogotá, Colombia"    ciudad para el clima
#
# No borra nada: lo que ya tengas se guarda en ~/hyprland-copia-FECHA.
set -euo pipefail

AQUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PROGRAMAS=1 CONFIG=1 AGS=1 CIUDAD=""
# Versiones probadas
SWWW=v0.11.2  WALLUST=3.4.0  ROFI=1.7.8+wayland1  SWAPPY=v1.8.0
AGS_REV=2b6f6c6b32c30c3be012e3a0081b644cda5c1581

while [ $# -gt 0 ]; do
    case "$1" in
    --solo-config) PROGRAMAS=0 ;;
    --solo-programas) CONFIG=0 ;;
    --sin-ags) AGS=0 ;;
    --ciudad) CIUDAD=${2:?falta la ciudad}; shift ;;
    -h | --help) sed -n '2,12s/^# \?//p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1 (usa --help)" >&2; exit 2 ;;
    esac
    shift
done

paso() { printf '\n\033[1;35m==> %s\033[0m\n' "$*"; }
nota() { printf '\033[1;33m    %s\033[0m\n' "$*"; }
fallo() { printf '\033[1;31mError: %s\033[0m\n' "$*" >&2; exit 1; }
PENDIENTE=()     # lo opcional que no se pudo instalar

[ "$(id -u)" -ne 0 ] || fallo "ejecútalo con tu usuario, sin sudo; pedirá la contraseña cuando haga falta."
. /etc/os-release
[ "${UBUNTU_CODENAME:-}" = noble ] ||
    fallo "necesita Linux Mint 22.x (base Ubuntu 24.04). Tu sistema es ${PRETTY_NAME:-desconocido}."
[ "$(uname -m)" = x86_64 ] || fallo "el PPA de Hyprland solo se ha probado en x86_64."

# ---------------------------------------------------------------- Programas
# Pasos tomados de install-scripts/ags.sh, de JaKooLit/Ubuntu-Hyprland (GPL-3.0)
instalar_ags() (
    set -e
    sudo apt-get install -y npm gjs libgjs-dev gobject-introspection libgirepository1.0-dev \
        gir1.2-gtk-4.0 libgtk-layer-shell-dev libadwaita-1-dev libpam0g-dev libpulse-dev \
        libdbusmenu-gtk3-dev libsoup-3.0-dev
    git init -q "$1/ags" && cd "$1/ags"
    git fetch -q --depth 1 https://github.com/JaKooLit/ags_v1.9.0.git "$AGS_REV"
    git checkout -q FETCH_HEAD
    npm install
    PATH="$PWD/node_modules/.bin:$PATH"     # el TypeScript de Ubuntu es demasiado antiguo
    meson setup build
    meson compile -C build
    sudo meson install --no-rebuild -C build
    # AGS 1.9 busca sus bibliotecas con una llamada que el GJS de Mint 22 ya no acepta:
    # se quita y se indica la ruta con variables de entorno
    local base=/usr/local/share/com.github.Aylur.ags/com.github.Aylur.ags
    sudo sed -i -e '/Repository\.prepend_search_path/d' -e '/Repository\.prepend_library_path/d' \
        -e '/gi:\/\/GIRepository/d' "$base"
    sudo chmod 644 "$base"
    sudo rm -f /usr/local/bin/ags
    sudo tee /usr/local/bin/ags >/dev/null <<'AGS'
#!/usr/bin/env bash
lib=/usr/local/lib/x86_64-linux-gnu
export GI_TYPELIB_PATH="$lib:$lib/girepository-1.0:/usr/local/lib/girepository-1.0:/usr/local/lib/ags:$lib/ags${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
export LD_LIBRARY_PATH="$lib:$lib/ags:/usr/local/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec gjs -m /usr/local/share/com.github.Aylur.ags/com.github.Aylur.ags "$@"
AGS
    sudo chmod 755 /usr/local/bin/ags
    ags --version
)

instalar_programas() {
    local obra; obra=$(mktemp -d)
    trap "rm -rf '$obra'" EXIT

    paso "Repositorio de Hyprland (PPA cppiber/hyprland)"
    sudo apt-get update
    sudo apt-get install -y software-properties-common curl git ca-certificates
    sudo add-apt-repository -y ppa:cppiber/hyprland
    sudo apt-get update

    paso "Hyprland y programas del escritorio"
    sudo apt-get install -y \
        hyprland hypridle hyprlock hyprsunset hyprpicker xdg-desktop-portal-hyprland waybar \
        sway-notification-center wlogout kitty thunar nemo mate-polkit \
        grim slurp wl-clipboard cliphist cava playerctl bluez speech-dispatcher speech-dispatcher-espeak-ng pavucontrol pamixer pulseaudio-utils sound-theme-freedesktop brightnessctl \
        network-manager-gnome blueman imagemagick ffmpeg jq bc socat psmisc rsync unzip libnotify-bin \
        btop nvtop qalc gnome-calculator gnome-system-monitor loupe mousepad cups-client \
        qt5ct qt6ct qt5-style-kvantum qt5-style-kvantum-themes \
        python3-gi python3-gi-cairo python3-cairo python3-pil python3-numpy gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1 \
        gir1.2-nm-1.0 gir1.2-ecal-2.0 gir1.2-edataserver-1.2 gir1.2-ical-3.0 gnome-calendar endeavour baobab \
        gir1.2-gmenu-3.0 gir1.2-cmenu-3.0 gir1.2-gdkpixbuf-2.0 \
        dconf-cli fonts-noto-core fonts-noto-color-emoji fonts-font-awesome

    paso "Herramientas para compilar lo que no está en los repositorios"
    sudo apt-get install -y build-essential meson ninja-build pkg-config cmake bison flex gettext scdoc \
        liblz4-dev libwayland-dev wayland-protocols libxkbcommon-dev libxkbcommon-x11-dev \
        libcairo2-dev libpango1.0-dev libgdk-pixbuf-2.0-dev libstartup-notification0-dev libgtk-3-dev \
        libxcb1-dev libxcb-keysyms1-dev libxcb-ewmh-dev libxcb-cursor-dev libxcb-icccm4-dev libxcb-randr0-dev \
        libxcb-render-util0-dev libxcb-util-dev libxcb-xkb-dev libxcb-xinerama0-dev libxcb-imdkit-dev

    # El Rust de Ubuntu 24.04 (1.75) es demasiado antiguo para swww y wallust
    if ! command -v swww >/dev/null || ! command -v wallust >/dev/null; then
        [ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"
        if ! command -v rustup >/dev/null; then
            paso "Rust (rustup, en ~/.cargo)"
            curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
            . "$HOME/.cargo/env"
        fi
        rustup toolchain install stable --profile minimal
    fi
    if ! command -v swww >/dev/null; then
        paso "swww $SWWW (fondos de pantalla)"
        git clone --depth 1 -b "$SWWW" https://github.com/LGFae/swww.git "$obra/swww"
        (cd "$obra/swww" && cargo +stable build --release --locked)
        sudo install -m755 "$obra"/swww/target/release/swww{,-daemon} /usr/local/bin/
    fi
    if ! command -v wallust >/dev/null; then
        paso "wallust $WALLUST (colores según el fondo)"
        cargo +stable install --locked --root "$obra/wallust" wallust@"$WALLUST"
        sudo install -m755 "$obra/wallust/bin/wallust" /usr/local/bin/
    fi
    if ! rofi -version 2>/dev/null | grep wayland >/dev/null; then
        paso "rofi $ROFI (menús)"
        curl -fL "https://github.com/lbonn/rofi/releases/download/${ROFI/+/%2B}/rofi-$ROFI.tar.gz" | tar xz -C "$obra"
        (cd "$obra/rofi-$ROFI" && meson setup build -Dcheck=disabled && ninja -C build && sudo ninja -C build install)
    fi
    if ! command -v swappy >/dev/null; then
        paso "swappy $SWAPPY (editar capturas)"
        git clone --depth 1 -b "$SWAPPY" https://github.com/jtheoof/swappy.git "$obra/swappy"
        (cd "$obra/swappy" && meson setup build && ninja -C build && sudo ninja -C build install)
    fi

    if ! fc-list | grep -i 'JetBrainsMono Nerd Font Propo' >/dev/null; then
        paso "Letra JetBrainsMono Nerd Font (iconos de la barra)"
        mkdir -p ~/.local/share/fonts/JetBrainsMonoNerd
        curl -fL https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.tar.xz |
            tar xJ -C ~/.local/share/fonts/JetBrainsMonoNerd
        fc-cache -f
    fi

    if [ $AGS = 1 ] && ! command -v ags >/dev/null; then
        paso "AGS 1.9.0 (vista general y widgets; opcional)"
        # Es opcional: si falla, se avisa al final y se sigue
        set +e; instalar_ags "$obra"; local ags=$?; set -e
        [ $ags = 0 ] || PENDIENTE+=("AGS no se pudo compilar: sin vista general (Super+A) ni widgets")
    fi
}

# ------------------------------------------------------------ Configuración
instalar_config() {
    command -v rsync >/dev/null || fallo "falta rsync: sudo apt install rsync"
    local copia d
    copia=$HOME/hyprland-copia-$(date +%Y%m%d-%H%M%S)
    paso "Copia de seguridad de lo que ya tengas"
    for d in "$AQUI"/config/*/; do
        d=.config/$(basename "$d")
        [ -e "$HOME/$d" ] && mkdir -p "$copia/.config" && cp -a "$HOME/$d" "$copia/.config/"
    done
    if [ -d "$copia" ]; then nota "Guardada en $copia"; else nota "No había nada que guardar"; fi

    paso "Copiando la configuración"
    mkdir -p ~/.config ~/.local/share ~/.themes ~/Wallpapers
    rsync -a "$AQUI/config/" ~/.config/
    rsync -a "$AQUI/local/share/" ~/.local/share/
    rsync -a "$AQUI/themes/" ~/.themes/
    fc-cache -f ~/.local/share/fonts || true     # el gatito y las barritas de la musica son letras
    chmod +x ~/.config/hypr/{scripts,UserScripts}/*.{sh,py} ~/.config/hypr/initial-boot.sh \
        ~/.local/share/bluetooth-panel/panel.py 2>/dev/null || true

    # Con hyprland.lua, un hyprland.conf antiguo solo confunde (ya está en la copia)
    rm -f ~/.config/hypr/hyprland.conf

    ln -sfn "$HOME/.config/waybar/configs/[TOP & BOT] SummitSplit" ~/.config/waybar/config
    ln -sfn "$HOME/.config/waybar/style/[Colored] Translucent.css" ~/.config/waybar/style.css

    # personal.lua es de cada quien: se crea una vez, con el teclado de este equipo
    if [ ! -e ~/.config/hypr/personal.lua ]; then
        local dist=latam var=""
        [ -r /etc/default/keyboard ] && . /etc/default/keyboard && dist=${XKBLAYOUT:-latam} var=${XKBVARIANT:-}
        sed -e "s/@DISTRIBUCION@/$dist/" -e "s/@VARIANTE@/$var/" "$AQUI/docs/personal.lua.ejemplo" \
            > ~/.config/hypr/personal.lua
        nota "Teclado detectado: $dist $var (se cambia en ~/.config/hypr/personal.lua)"
    fi

    if [ -z "$CIUDAD" ] && [ ! -e ~/.config/escritorio/clima.json ] && [ -t 0 ]; then
        read -rp "    Ciudad para el clima (ej.: Bogotá, Colombia; Enter para omitir): " CIUDAD || true
    fi
    # Idioma de las ventanas: el del equipo (español o inglés). Se cambia con un clic en Super+C > Sistema
    [ -e ~/.config/hypr/idioma ] || ~/.config/hypr/UserScripts/Traduccion.py > ~/.config/hypr/idioma
    ~/.config/hypr/UserScripts/Traduccion.py aplicar
    nota "Idioma: $(cat ~/.config/hypr/idioma)"

    if [ -n "$CIUDAD" ]; then
        ~/.config/hypr/UserScripts/Clima.py ciudad "$CIUDAD" || PENDIENTE+=("Clima: no se pudo guardar la ciudad")
    fi
}

[ $PROGRAMAS = 1 ] && instalar_programas
[ $CONFIG = 1 ] && instalar_config

paso "Listo"
for p in "${PENDIENTE[@]}"; do nota "Pendiente -> $p"; done
cat <<'FIN'
    1. Cierra la sesión.
    2. En la pantalla de entrada pulsa el icono de sesión y elige «Hyprland».
    3. Super+Alt+H muestra la ayuda y Super+Alt+K busca entre todos los atajos.
    Cinnamon sigue instalado: puedes volver a elegirlo cuando quieras.
FIN
