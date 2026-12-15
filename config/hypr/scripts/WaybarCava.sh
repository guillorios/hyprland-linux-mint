#!/usr/bin/env bash
# WaybarCava.sh — safer single-instance handling, cleanup, and robustness
# Original concept by JaKooLit; this variant focuses on lifecycle hardening.

set -euo pipefail

# Ensure cava exists
if ! command -v cava >/dev/null 2>&1; then
  echo "cava not found in PATH" >&2
  exit 1
fi

# 0..20 → ▁▂▃▄▅▆▇█  (curva raiz: lo suave tambien se nota). De mayor a menor,
# para que el 1 no se coma al 10.
bar="▁▂▃▄▅▆▇█"
alturas=(0 2 2 3 3 4 4 4 4 5 5 5 5 6 6 6 6 6 7 7 7)
dict=""
for ((i = 20; i >= 0; i--)); do
  dict+="s/$i;/${bar:${alturas[i]}:1};/g;"
done
# Un color por barrita, de rosa a verde (tantos como "bars" abajo)
colores=(ff1f6b ff1f8f ff24b4 ff2bd9 f03cff d048ff b054ff 9560ff 7a6cff 5f7bff
         458dff 2ba2ff 14b8ff 00cfff 00e5f5 00f0d0 00f7a6 1dfc7c 5aff50 9dff2e)
for c in "${colores[@]}"; do
  dict+="s/\\([^;>]\\);/<span color='#$c'>\\1<\\/span>/;"
done

# Single-instance guard (only kill our previous instance if it’s still alive)
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
pidfile="$RUNTIME_DIR/waybar-cava.pid"
if [[ -f "$pidfile" ]]; then
  oldpid="$(cat "$pidfile" || true)"
  if [[ -n "$oldpid" ]] && kill -0 "$oldpid" 2>/dev/null; then
    kill "$oldpid" 2>/dev/null || true
    sleep 0.1 || true
  fi
fi
printf '%d' $$ >"$pidfile"

# Unique temp config + cleanup on exit
config_file="$(mktemp "$RUNTIME_DIR/waybar-cava.XXXXXX.conf")"
cleanup() { rm -f "$config_file" "$pidfile"; }
trap cleanup EXIT INT TERM

cat >"$config_file" <<EOF
[general]
framerate = 30
bars = 20
lower_cutoff_freq = 50
higher_cutoff_freq = 8000

[input]
method = pulse
source = auto

[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = 20

[smoothing]
noise_reduction = 60
EOF

# Stream cava output and translate digits 0..20 to bar glyphs
exec cava -p "$config_file" | LC_ALL=C.UTF-8 sed -u "$dict"
