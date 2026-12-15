# Las dos letras de la barra

Se instalan en `~/.local/share/fonts/hyprland-mint`. Para rehacerlas hace falta `python3-fonttools`.

- **Gato CPU** (`gato.py`): los seis dibujos de [gnome-runcat](https://github.com/win0err/gnome-runcat), GPL-3.0.

      git clone --depth 1 https://github.com/win0err/gnome-runcat
      python3 gato.py gnome-runcat/src/resources/icons/runcat

- **Barritas** (`barritas.py`): los bloques ▁▂▃▄▅▆▇█ de JetBrains Mono, algo más angostos. Licencia OFL 1.1 (`OFL.txt`).

      python3 barritas.py JetBrainsMonoNerdFont-Bold.ttf Barritas-Bold.ttf
