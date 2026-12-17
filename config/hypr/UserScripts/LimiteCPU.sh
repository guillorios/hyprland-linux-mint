#!/usr/bin/env bash
# El tope de velocidad del procesador (Intel) segun el modo de energia: Rendimiento lo suelta; los demas, 75 %.
# Asi no llega a 92 grados con cualquier tarea corta. Vale para el panel, la barra y Super+C, porque escucha el cambio de modo.
# Necesita permiso una sola vez:
#   echo "z /sys/devices/system/cpu/intel_pstate/max_perf_pct 0664 root $(id -gn)" | sudo tee /etc/tmpfiles.d/limite-cpu.conf
#   sudo systemd-tmpfiles --create /etc/tmpfiles.d/limite-cpu.conf
# Sin ese permiso no cambia nada.
TOPE=75
archivo=/sys/devices/system/cpu/intel_pstate/max_perf_pct
[[ -e $archivo ]] || exit 0
exec 9> "${XDG_RUNTIME_DIR:-/tmp}/limite-cpu.lock"
flock -n 9 || exit 0            # uno solo

poner() {
    [[ -w $archivo ]] || return
    case $(powerprofilesctl get) in
        performance) echo 100 > "$archivo" ;;
        balanced | power-saver) echo "$TOPE" > "$archivo" ;;
    esac
}

poner
while read -r linea; do
    [[ $linea == *ActiveProfile* ]] && poner
done < <(exec gdbus monitor --system --dest net.hadess.PowerProfiles --object-path /net/hadess/PowerProfiles 9>&-)
