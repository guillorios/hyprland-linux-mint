# Hyprland en Linux Mint

Un escritorio [Hyprland](https://hypr.land) completo para **Linux Mint 22.x**, en español o inglés y con instalador.
Cinnamon no se toca: eliges uno u otro al iniciar sesión.

> **In English:** a complete Hyprland desktop for Linux Mint 22.x, with an installer. The whole desktop speaks English or Spanish:
> it follows your system language, and you can switch with one click in **Super+C → System**. [See it in English](capturas/ingles.webp).
> This guide is in Spanish.

![Escritorio con el buscador de aplicaciones](capturas/colores.webp)

**[▶ Ver el recorrido en video](capturas/recorrido.mp4)** (1 min 26 s, sin sonido, con datos inventados)

> [!IMPORTANT]
> **Basado en el trabajo de [JaKooLit](https://github.com/JaKooLit).** Este repositorio parte de sus
> [Hyprland-Dots](https://github.com/JaKooLit/Hyprland-Dots) y de sus guiones
> [Ubuntu-Hyprland](https://github.com/JaKooLit/Ubuntu-Hyprland). Ese proyecto está archivado y lo continúa
> [LinuxBeginnings](https://github.com/LinuxBeginnings/Hyprland-Dots). Si esto te sirve, pasa a darles una estrella.

## Contenido

- [Capturas](#capturas)
- [Qué cambia respecto al original](#qué-cambia-respecto-al-original)
- [Instalación](#instalación)
- [Atajos de teclado](#atajos-de-teclado)
- [Fondos de pantalla](#fondos-de-pantalla)
- [El panel de configuración, a fondo](#el-panel-de-configuración-a-fondo)
- [El texto del gatico, a fondo](#el-texto-del-gatico-a-fondo)
- [Las ventanitas, a fondo](#las-ventanitas-a-fondo)
- [Los audífonos, a fondo](#los-audífonos-a-fondo)
- [Conectar el calendario de Google](#conectar-el-calendario-de-google)
- [Programas que combinan bien](#programas-que-combinan-bien)
- [Ajustes a tu gusto](#ajustes-a-tu-gusto)
- [Problemas frecuentes](#problemas-frecuentes)
- [Volver atrás](#volver-atrás)
- [Créditos y licencia](#créditos-y-licencia)

## Capturas

| Ventanas en mosaico | Pantalla de bloqueo |
|---|---|
| ![Terminal, archivos y btop](capturas/ventanas.webp) | ![Bloqueo con reloj analógico](capturas/bloqueo.webp) |
| **Clima** | **Calendario, citas y tareas** |
| ![Panel del clima](capturas/clima.webp) | ![Panel del calendario](capturas/calendario.webp) |
| **Carrusel de fondos** | **Vista general de escritorios** |
| ![Carrusel de fondos](capturas/fondos.webp) | ![Vista general](capturas/vista-general.webp) |
| **Redes wifi** | **Dispositivos Bluetooth** |
| ![Panel de redes wifi](capturas/wifi.webp) | ![Panel de dispositivos Bluetooth](capturas/dispositivos.webp) |

### Fondos que cobran vida

Llueve detrás de la ventana, el pelo se mueve con el viento, las pantallas escriben código. No son videos: se dibuja solo lo
que se mueve, encima de la imagen. Hay dieciséis, y se eligen con **Super+W**, en **Con movimiento**.

![Cuarto de neón: llueve afuera y titilan las luces del equipo](capturas/fondo-anime-room.gif)

| La lluvia rebota en la sombrilla | Teclea al ritmo de la música |
|---|---|
| ![Chica con sombrilla bajo la lluvia](capturas/fondo-manga-girl-rain.gif) | ![Programador en pixel art](capturas/fondo-retro-programmer.gif) |
| **Código, registros y gráficas en cada pantalla** | **Nubes, pelo y aves con el viento** |
| ![Técnico entre servidores](capturas/fondo-it-guy.gif) | ![Samurái frente a las nubes](capturas/fondo-miyamoto.gif) |
| **Faroles y avisos de la ciudad** | **Rieles, vitrinas y banderas** |
| ![Calle con cafés de noche](capturas/fondo-lofi-urban-nightscape.gif) | ![Calle morada de noche](capturas/fondo-purple-night-street.gif) |

El gatico parpadea, mueve las orejas y ladea la cabeza mientras gira el disco y su dueño programa:

![Gato negro junto a un programador con audífonos](capturas/fondo-lofi-anime-room.gif)

[Cuáles son y cómo usarlos](#fondos-con-movimiento) · [De quién son las imágenes](#créditos-y-licencia)

### Todas las aplicaciones

**Super+D**, o un clic en la gota de la barra de abajo, abre todas tus aplicaciones a pantalla completa. Escribe para buscar, o elige
una categoría: *Más usadas* trae las que más abres y las recientes. Arriba están los escritorios de esa pantalla, en miniatura.

- **Carpetas propias:** arrastra una aplicación encima de otra. Dentro de la carpeta, un clic en el nombre lo cambia.
- **Clic derecho:** abrir, mover a una carpeta, esconder o desinstalar. Las escondidas quedan en su propia categoría.
- Desinstalar usa la herramienta de Linux Mint y siempre pregunta antes. Los juegos de Steam los quita Steam.

![Rejilla de aplicaciones con buscador, escritorios y categorías](capturas/rejilla.webp)

### Panel de configuración

Con **Super+C**, o con el engranaje de la barra, se cambia casi todo sin editar archivos: colores, vidrio, animaciones, dónde va cada barra y qué sale en ella, brillo y sonido.

Abre en **Inicio**: tu foto, el equipo, la música, la hora y botones rápidos para el wifi, el Bluetooth, la luz nocturna y los avisos.

![Panel de configuración, en la sección de inicio](capturas/inicio.webp)

![Panel de configuración, en la sección de colores](capturas/ajustes.webp)

| Dónde va cada barra y qué se ve | Sonido |
|---|---|
| ![Botones para llevar cada barra arriba, abajo o a los lados, y para mostrar u ocultar sus partes](capturas/ajustes-barra.webp) | ![Salidas, micrófono y programas](capturas/ajustes-sonido.webp) |
| **Vidrio y ventanas** | **Ecualizador** |
| ![Desenfoque, opacidad, esquinas y espacios](capturas/ajustes-ventanas.webp) | ![Ecualizador de diez bandas](capturas/ecualizador.webp) |

[Qué hace cada sección](#el-panel-de-configuración-a-fondo)

### Español o inglés, con un clic

En **Super+C → Sistema** se elige el idioma. Cambian las ventanas, la barra, los menús, el reloj, la pantalla de bloqueo y hasta lo que dice el gatico.

| El idioma y las ventanas del sistema | El escritorio en inglés |
|---|---|
| ![Sección Sistema del panel](capturas/ajustes-sistema.webp) | ![Escritorio en inglés](capturas/ingles.webp) |

### La chuleta de atajos

**Super+Alt+H**, o un clic en el bombillo de la barra. Solo salen los atajos que tienes activos, y se busca escribiendo.

**Un clic hace la acción**, sobre la ventana que estabas usando. Si la tarjeta tiene varias teclas, cada una es un botón, y «1 … 0»
se abre en los diez números. Cerrar ventanas, dormir, el modo avión o salir de Hyprland piden un segundo clic. Los atajos que
agregues en `personal.lua` también se pueden pulsar.

![Chuleta de atajos, en inglés](capturas/atajos.webp)

### Notificaciones

Tarjetas de vidrio que toman el color del fondo. **Super+Shift+N** abre el centro de notificaciones.

| Al llegar | Centro de notificaciones |
|---|---|
| ![Cuatro notificaciones](capturas/notificaciones.webp) | ![Centro de notificaciones](capturas/notificaciones-panel.webp) |

### La música, en el centro de la barra

Carátula, canción, botones y un visualizador a cada lado. Un clic en el nombre abre el panel grande, y el icono del final,
la aplicación que suena. Sin música queda solo una nota: un clic abre Spotify. En el panel, la carátula gira como un disco
mientras suena, y debajo está el volumen.

Debajo se mueven unas **ondas psicodélicas** al ritmo de lo que suena, como las de Winamp. Un clic cambia entre los cinco efectos:
*Ondas*, *Túnel*, *Flor*, *Fuego* y *Estrellas*. En pausa se calman en una línea suave.

![Los cinco efectos: ondas, túnel, flor, fuego y estrellas](capturas/ondas.webp)

![Barritas de música en movimiento](capturas/musica.gif)

![Panel de la música](capturas/musica-panel.webp)

### Tus audífonos, con un clic

Al conectar unos audífonos Bluetooth sale su icono con la carga. Un clic abre su panel: volumen y modo, **Música** (suena mejor) o
**Llamada** (con micrófono). Con unos Sony compatibles, también la cancelación de ruido y su propio ecualizador.

![Panel de los audífonos, con el ecualizador plegado y desplegado](capturas/audifonos.webp)

[Qué funciona con cada marca](#los-audífonos-a-fondo)

### Escritorios con juego

Los escritorios de la barra son un juego: Pac-Man, Gatico, Espacio, Marcianos o, si prefieres algo sobrio, Números.
Tú eliges cuál, cuántos escritorios hay, cuántos van en cada pantalla y de qué color, en **Super+C → Pantalla**.

![Los cinco juegos de los escritorios](capturas/juegos.webp)

### Aplicaciones en ventanitas

WhatsApp, Discord, Gmail y Spotify se asoman sobre el escritorio sin mover las demás ventanas, y enseñan cuántos mensajes
hay sin leer.

![Iconos con mensajes sin leer](capturas/aplicaciones.webp)

| WhatsApp | Discord |
|---|---|
| ![Ventanita de WhatsApp](capturas/ventanita-whatsapp.webp) | ![Ventanita de Discord](capturas/ventanita-discord.webp) |
| **Gmail** | **Spotify** |
| ![Ventanita de Gmail](capturas/ventanita-gmail.webp) | ![Ventanita de Spotify](capturas/ventanita-spotify.webp) |

[Cómo usarlas](#las-ventanitas-a-fondo)

### Citas y tareas

El calendario de la barra muestra y crea citas y tareas, también las de Google, y marca los festivos de Colombia.
El icono lleva la cuenta de las citas que quedan hoy.

- **Abrir** lleva a la aplicación Calendario, en el día elegido, o a Endeavour, la de tareas. El otro botón actualiza al momento.
- **Poner hora** abre un reloj que se ajusta con flechas o con la rueda del ratón. Sin hora, la cita dura todo el día.
- **Notificaciones**: las citas, 10 minutos antes y al empezar; las tareas de hoy y las atrasadas, una vez al día desde las 8.
  Un clic abre la aplicación. Con «No molestar» quedan en el centro de notificaciones, sin sonar.
- El volumen de esas campanitas y las del temporizador se cambia en el panel de volumen, en **Notificaciones**.
- Se sincroniza cada 5 minutos. Si Google rechaza un cambio y la sincronización se detiene, el panel lo dice en rojo.

![Calendario con citas y tareas](capturas/agenda.webp)

[Cómo conectar Google](#conectar-el-calendario-de-google)

### El gatico

Vive en la barra de abajo. Corre más rápido cuanto más trabaja la CPU, se pone rojo si va muy cargada y se duerme cuando está
tranquila. Con un clic sale a perseguir el ratón y deja su huella; otro clic y vuelve.

![El gatico duerme, corre y sale a pasear](capturas/gatico.gif)

![El gatico persigue el ratón y se sienta a su lado](capturas/gatico-persigue.gif)

### El texto del gatico

A su izquierda cuenta lo más importante del momento: el equipo muy caliente, poca batería, sin internet, el disco casi lleno,
un pendiente cercano o que Claude ya terminó. Si no pasa nada, muestra la ventana activa.

![Avisos del gatico en la barra](capturas/texto-gatico.gif)

Con un clic te lleva a lo que avisa. Sin avisos, o con clic derecho, abre el temporizador y los pendientes:

![Menú con temporizador y pendientes](capturas/menu-gatico.webp)

[Cómo usarlo y ajustarlo](#el-texto-del-gatico-a-fondo)

### La hora en otros países

Un clic en la hora abre las horas del mundo. La franja de cada ciudad es su día completo, con el amanecer y el atardecer de hoy,
y la bolita marca qué hora es allá. Al pasar el ratón por la hora se despliega la fecha.

![Horas de siete ciudades, con su franja de día y noche](capturas/horas.webp)

### El cielo, en el panel del clima

Detrás del tiempo de ahora se mueve el cielo que hace afuera: sol, nubes, lluvia, tormenta, nieve o niebla, la luna con estrellas
de noche, y colores de atardecer cuando sale o se pone el sol.

![El cielo con sol y nubes, lluvia, noche despejada y atardecer](capturas/clima-cielo.webp)

### El equipo, a la vista

Al pasar el ratón por la temperatura salen el procesador, la gráfica, la memoria y el disco. Un clic en cualquiera de ellos abre
un panel con sus gráficas del último minuto, cada núcleo, la NVIDIA, el espacio de los discos y los programas que más gastan.

![Panel del equipo, con gráficas de procesador, NVIDIA, memoria y discos](capturas/equipo.webp)

Un clic en la temperatura abre el suyo, con el **modo de energía**: ahorro, equilibrado o rendimiento, sin pedir clave.

![Panel de la temperatura, con el modo de energía](capturas/temperatura.webp)

Solo gastan mientras están abiertos, y lo que tu equipo no tenga, no sale. Si tu portátil se calienta con cualquier cosa, el modo
puede [limitar también la velocidad del procesador](#problemas-frecuentes).

### Lo que se despliega

Para que la barra quede limpia, los medidores salen al pasar el ratón por la temperatura, y el detalle del clima, al pasarlo
por los grados. La gota de abajo despliega archivos, terminal, navegador y ajustes.

![Medidores y clima, plegados y desplegados](capturas/plegables.webp)

Al dejar el ratón sobre un botón, la ayuda dice qué hace cada clic, con un icono en cada línea:

![Ayudas de los botones de la barra, con iconos](capturas/ayudas.webp)

Todo lo que se ve en las capturas es inventado: redes, dispositivos, canciones, citas, chats y correos. Las ventanas de
WhatsApp, Discord, Gmail y Spotify son maquetas; en tu equipo se abren las aplicaciones de verdad.

## Qué cambia respecto al original

- **Configuración en Lua** (`hyprland.lua`), el formato que lee Hyprland 0.57.
- **Rejilla de aplicaciones** (Super+D) a pantalla completa, con buscador, las más usadas y las categorías del menú de Cinnamon.
- **Buscador con categorías** (Super+Shift+D), más pequeño, en una lista.
- **Panel de configuración** (Super+C) con diez secciones, entre ellas un **inicio** con botones rápidos y un **ecualizador** para todo lo que suena.
- **Chuleta de atajos que se puede pulsar** (Super+Alt+H): cada tarjeta hace lo que dice.
- **Barras donde quieras**: cada una arriba, abajo, a la izquierda o a la derecha, desde el panel.
- **Carrusel de fondos** (Super+W), con buscador y filtro de estáticos y con movimiento.
- **Fondos con movimiento**: lluvia, neones, pantallas, vapor o viento dentro de 16 fondos conocidos, sin usar videos.
- **Luces de juego** en teclados compatibles: se iluminan WASD y las teclas que más se usan.
- **Notificaciones de vidrio** que cambian con el fondo.
- **Iconos en el escritorio y barra lateral** que aparece al llevar el ratón al borde izquierdo (al derecho, si pones una barra a la izquierda). Sus aplicaciones se ordenan arrastrándolas, y los iconos crecen un poco al pasar el ratón.
- **Escritorios a tu medida**: hasta diez, repartidos por pantalla, con cinco juegos y el color que quieras.
- **Panel de audífonos Bluetooth**: carga, volumen y modo de música o de llamada. En Sony compatibles, ruido y ecualizador.
- **Paneles desde la barra**: wifi, Bluetooth, volumen por aplicación, música, clima y calendario.
- **Panel del equipo** con gráficas de procesador, NVIDIA, memoria y discos, y otro de **temperatura** con el modo de energía.
- **Horas del mundo** con un clic en la hora.
- **Ayudas con iconos** en los botones de la barra, que dicen qué hace cada clic.
- **Música en el centro de la barra**, con visualizadores, y medidores y clima plegables.
- **WhatsApp, Discord, Gmail y Spotify en ventanitas**, con los mensajes sin leer en la barra.
- **Citas y tareas en el calendario de la barra**, con Google si conectas tu cuenta.
- **Pantalla de bloqueo** con reloj analógico y avisos de mayúsculas e idioma del teclado.
- **Avisos de actualizaciones de Linux Mint** en la barra.
- **Avisos con la voz del gatico**, temporizador de trabajo y pendientes desde la barra.
- **Escritorios de Pac-Man**, que crecen un poco al pasar el ratón, y un gatico que corre según la CPU, duerme y sale a perseguir el ratón.
- **Colores automáticos** según el fondo de pantalla (esto ya venía en el original, con wallust).

Los paneles están en español. La lista de atajos y varios menús heredados siguen en inglés.

## Instalación

### Requisitos

- Linux Mint 22, 22.1, 22.2 o 22.3 de 64 bits.
- Unos 5 GB libres e internet. Se compilan algunos programas, así que tarda un buen rato.
- Gráfica Intel, AMD o NVIDIA. Con NVIDIA, instala antes el controlador recomendado en *Gestor de controladores*.

Antes de empezar conviene crear una instantánea con **Timeshift**, que ya viene en Mint.

### Instalar

```bash
sudo apt install git
git clone https://github.com/guillorios/hyprland-linux-mint.git
cd hyprland-linux-mint
./instalar.sh
```

Ejecútalo con tu usuario, **sin** `sudo`; pedirá la contraseña cuando la necesite. Después:

1. Cierra la sesión.
2. En la pantalla de entrada pulsa el icono de sesión, junto a tu nombre, y elige **Hyprland**.
3. Pulsa **Super+Alt+H** para ver la ayuda.

### Opciones

| Orden | Qué hace |
|---|---|
| `./instalar.sh` | Programas y configuración |
| `./instalar.sh --solo-config` | Solo la configuración (si ya tienes Hyprland 0.57 o posterior) |
| `./instalar.sh --solo-programas` | Solo los programas |
| `./instalar.sh --sin-ags` | Sin vista general (Super+A) ni widgets de reloj y sistema |
| `./instalar.sh --ciudad "Lima, Perú"` | Deja elegida la ciudad del clima |

### Instalarlo con ayuda de Claude

Si usas [Claude Code](https://claude.com/claude-code), abre una terminal, escribe `claude` y pégale esto:

```text
Quiero instalar en mi Linux Mint este escritorio Hyprland:
https://github.com/guillorios/hyprland-linux-mint

1. Comprueba que tengo Linux Mint 22.x de 64 bits, al menos 5 GB libres e internet, y mira qué gráfica uso.
   Si es NVIDIA, revisa que tenga el controlador recomendado.
2. Clona el repositorio, lee el README y todo instalar.sh, y explícame en pocas palabras qué va a cambiar.
3. Recuérdame crear una instantánea con Timeshift y pregúntame la ciudad para el clima.
4. Espera mi visto bueno. El instalador pide mi contraseña de sudo: dame la orden exacta para ejecutarla yo
   en otra terminal, y no me pidas la contraseña en el chat.
5. Cuando termine, revisa que todo quedó instalado y ayúdame con lo que haya fallado.
6. Dime cómo entrar a Hyprland, los atajos básicos y cómo volver a Cinnamon.

No borres mi configuración actual ni toques Cinnamon. Háblame en español y sin tecnicismos.
```

Después puedes pedirle cambios con tus palabras: otros colores, otros iconos en la barra o un atajo nuevo.

### Qué hace el instalador

1. Añade el PPA [`cppiber/hyprland`](https://launchpad.net/~cppiber/+archive/ubuntu/hyprland), que empaqueta
   Hyprland para Ubuntu 24.04, la base de Mint 22. Es un repositorio de terceros, no oficial.
2. Instala con `apt` Hyprland, Waybar, kitty, las notificaciones y demás herramientas.
3. Compila lo que no está en los repositorios: [swww](https://github.com/LGFae/swww) 0.11.2,
   [wallust](https://codeberg.org/explosion-mental/wallust) 3.4.0, [rofi](https://github.com/lbonn/rofi) 1.7.8 para Wayland,
   [swappy](https://github.com/jtheoof/swappy) y [AGS](https://github.com/JaKooLit/ags_v1.9.0) 1.9.0.
   Para ello instala Rust con rustup en `~/.cargo`.
4. Descarga la letra [JetBrainsMono Nerd Font](https://github.com/ryanoasis/nerd-fonts).
5. Guarda tu configuración anterior en `~/hyprland-copia-FECHA` y copia la nueva.

## Atajos de teclado

**Super** es la tecla de Windows. Con **Super+Alt+H** se abre la chuleta con todos, y con **Super+Alt+K** una lista sencilla para buscar.

### Lo esencial

| Atajo | Acción |
|---|---|
| `Super` + `D` | Todas las aplicaciones. `Tab` cambia de categoría |
| `Super` + `Shift` + `D` | Buscador de aplicaciones en lista |
| `Super` + `Enter` | Terminal |
| `Super` + `Shift` + `Enter` | Terminal desplegable |
| `Super` + `E` | Archivos |
| `Super` + `B` | Navegador |
| `Super` + `Q` | Cerrar la ventana |
| `Super` + `Shift` + `Q` | Forzar el cierre del programa |
| `Super` + `A` | Vista general de escritorios |
| `Super` + `Alt` + `H` | Chuleta de atajos |
| `Super` + `Alt` + `K` | Buscar atajos |
| `Super` + `C` | Panel de configuración |
| `Super` + `Shift` + `E` | Menú de ajustes |
| `Ctrl` + `Alt` + `L` | Bloquear la pantalla |
| `Ctrl` + `Alt` + `P` | Apagar, reiniciar o suspender |
| `Ctrl` + `Alt` + `Supr` | Salir de Hyprland (inmediato) |

### Ventanas

| Atajo | Acción |
|---|---|
| `Super` + flechas o `H` `J` `K` `L` | Cambiar el foco |
| `Super` + `Shift` + `H` `J` `K` `L` | Intercambiar ventanas |
| `Super` + `Ctrl` + flechas | Mover la ventana |
| `Super` + `Shift` + flechas | Cambiar el tamaño |
| `Super` + arrastrar (clic izquierdo / derecho) | Mover / cambiar el tamaño |
| `Super` + `Espacio` | Flotante o en mosaico |
| `Super` + `Alt` + `Espacio` | Todas flotantes o en mosaico |
| `Super` + `Shift` + `F` | Pantalla completa |
| `Super` + `Ctrl` + `F` | Maximizar |
| `Super` + `G` | Agrupar ventanas en pestañas |
| `Alt` + `Tab` | Siguiente ventana |
| `Super` + `R` | Modo ventana: `WASD` mueve, `HJKL` cambia el tamaño, `Esc` sale |

### Escritorios

| Atajo | Acción |
|---|---|
| `Super` + `1` … `0` | Ir al escritorio 1 … 10, o hasta los que tengas |
| `Super` + `Shift` + `1` … `0` | Llevar la ventana y seguirla |
| `Super` + `Ctrl` + `1` … `0` | Llevar la ventana sin cambiar de escritorio |
| `Super` + rueda del ratón | Escritorio anterior o siguiente |
| `Super` + `U` | Mostrar u ocultar el escritorio especial |
| `Super` + `Shift` + `U` | Enviar la ventana al escritorio especial |
| Tres dedos a los lados en el touchpad | Cambiar de escritorio |

### Aspecto

| Atajo | Acción |
|---|---|
| `Super` + `W` | Carrusel de fondos |
| `Super` + `Shift` + `W` | Efectos para el fondo |
| `Ctrl` + `Alt` + `W` | Fondo al azar |
| `Super` + `N` | Luz nocturna |
| `Super` + `Ctrl` + `B` | Estilo de la barra |
| `Super` + `Alt` + `B` | Disposición de la barra |
| `Super` + `Shift` + `A` | Animaciones |
| `Super` + `Alt` + `O` | Más o menos desenfoque |
| `Super` + `Shift` + `G` | Modo juego (sin animaciones; enciende las luces de juego si tu teclado es compatible) |
| `Super` + `Alt` + `R` | Reiniciar la barra y las notificaciones |

### Utilidades

| Atajo | Acción |
|---|---|
| `Super` + `Impr` | Captura de pantalla |
| `Super` + `Shift` + `Impr` | Captura de una zona |
| `Super` + `Shift` + `S` | Captura de una zona y editarla |
| `Alt` + `Impr` | Captura de la ventana activa |
| `Super` + `Alt` + `V` | Historial del portapapeles |
| `Super` + `Alt` + `C` | Calculadora |
| `Super` + `Alt` + `E` | Emojis |
| `Super` + `S` | Buscar en internet |
| `Super` + `Shift` + `N` | Panel de notificaciones |
| `Super` + `Alt` + rueda | Lupa |
| `Alt` + `Shift` | Cambiar el idioma del teclado (si configuras varios) |

## Fondos de pantalla

Pon tus imágenes en `~/Wallpapers` (las subcarpetas también cuentan) y elige con **Super+W**. La barra, los bordes y la
terminal toman los colores del fondo. Si la carpeta está vacía, se usa el fondo de Linux Mint.

En el carrusel, pasa con las flechas o la rueda, escribe para buscar, pulsa `Intro` para poner el fondo y `Esc` para salir.
Con varias pantallas, cambia la activa.

### Fondos con movimiento

Algunos fondos cobran vida: llueve detrás de la ventana, titilan los equipos, se mueve el pelo con el viento. No son videos:
`FondoVivo.py` dibuja solo esos pedazos encima de la imagen. Están en el carrusel, en **Con movimiento**, y llevan la marca ▶.
Si el fondo puesto es uno de ellos, el carrusel se abre en ese grupo.

| Fondo | Qué se mueve |
|---|---|
| `Anime-Room.png` | Lluvia en las ventanas y luces del equipo de sonido |
| `Anime-Girl5.png` | Equipos, parlante y ciudad |
| `IT_guy.png` | Servidores, y código, registros y gráficas en las pantallas |
| `Linux-user-Room.png` | Lluvia, terminal, luces y parlante de la radio, y videojuego |
| `Lofi-Anime-Room-sin-franjas.png` * | Gato, disco, manos en el teclado, terminal y luces |
| `Lofi - Chill Room.png` | Televisores, teclado y vapor |
| `Lofi - Chill Room2.jpeg` | Lluvia, ciudad, parlante, televisor y código |
| `Lofi-Cafe2.png` | Lluvia, toldo que gotea, bombillos, hojas y vapor |
| `Lofi-Cafe2-sin-franjas.png` * | El mismo café, a pantalla completa |
| `Lofi-Urban-Nightscape.png` | Ciudad, avisos, faroles y árboles |
| `Manga-Girl-Rain.png` | Lluvia que rebota en la sombrilla, pelo y bandera |
| `miyamoto.jpg` | Nubes, pelo y aves |
| `Purple-bedroom-monsters.jpg` | Estática, lámpara de lava y neones |
| `Purple-night-street-view.jpg` | Rieles, vitrinas, neones y banderas |
| `Retro - Programmer.jpeg` | Programador, terminal, discos, notas y carros voladores |
| `Scifi-Room.png` | Lluvia, neones y un gato que parpadea |

\* `Lofi-Anime-Room.png` y `Lofi-Cafe2.png` traen franjas negras pintadas. Si los tienes en `~/Wallpapers`, esto hace una copia
que llena la pantalla, sin tocar los originales:

```bash
~/.config/hypr/UserScripts/SinFranjas.py
```

- Las imágenes no vienen aquí. Se reconocen por el **nombre del archivo**: si tienes la misma imagen con otro nombre, ponle el de la tabla.
- Funcionan en pantallas 16:9. Se detienen si una ventana los tapa o si el portátil está sin cargador.
- Mientras se ven, gastan más o menos entre 20 % y 40 % de un núcleo, según el fondo (medido en seis de ellos). Se apagan en **Super+C > Escritorio**.
- Las escenas están en `FondosVivos.json`, con medidas de 1920x1080. Puedes agregar las tuyas.

Este repositorio no incluye fondos, porque cada uno tiene su autor. Algunos sitios donde encontrarlos:

| Sitio | Qué tiene |
|---|---|
| [JaKooLit/Wallpaper-Bank](https://github.com/JaKooLit/Wallpaper-Bank) | La colección del proyecto original (cerca de 1 GB) |
| [LinuxBeginnings/Wallpaper-Bank](https://github.com/LinuxBeginnings/Wallpaper-Bank) | La misma colección en el proyecto que lo continúa |
| [mylinuxforwork/wallpaper](https://github.com/mylinuxforwork/wallpaper) | Fondos de ML4W |
| [D3Ext/aesthetic-wallpapers](https://github.com/D3Ext/aesthetic-wallpapers) | Estética minimalista y anime |
| [orangci/walls](https://github.com/orangci/walls) | Colección variada |
| [dharmx/walls](https://github.com/dharmx/walls) | Colección ordenada por temas |
| [Wallhaven](https://wallhaven.cc) | Buscador enorme, filtra por resolución y color |
| [MoeWalls](https://moewalls.com) | Fondos animados (necesitan `mpvpaper`, que no se instala aquí) |

Por ejemplo, para bajar la colección original:

```bash
git clone --depth 1 https://github.com/JaKooLit/Wallpaper-Bank.git ~/Wallpapers/Wallpaper-Bank
```

## El panel de configuración, a fondo

Se abre con **Super+C**. Los cambios se ven al momento y se conservan al reiniciar.

| Sección | Qué cambia |
|---|---|
| Inicio | Wifi, Bluetooth, bloqueo automático, luz nocturna, avisos, modo de energía y luces de juego. También la música y cómo va el equipo |
| Colores | Automáticos según el fondo, más o menos intensos, o uno de los temas fijos. También los efectos del fondo |
| Vidrio y ventanas | Desenfoque, opacidad, esquinas, espacios, bordes y cómo se acomodan |
| Animaciones | Cómo entran, salen y se mueven las ventanas |
| Barra | El lado de cada barra (arriba, abajo, izquierda o derecha) y qué iconos se ven |
| Escritorio | El reloj, los medidores, los fondos con movimiento y el gatico suelto. También los iconos, la letra y el modo oscuro de los programas |
| Pantalla | Brillo del portátil y luz nocturna. Cuántos escritorios tiene cada pantalla, su juego y su color. Con `nwg-displays` instalado, también la posición de los monitores. Con el teclado USB compatible, grabar su efecto |
| Sonido | Salida, micrófono y volumen de cada programa |
| Ecualizador | Diez bandas y ocho estilos, de *Graves* a *Noche* |
| Herramientas | Modo juego, atajos, portapapeles, calculadora y más |
| Sistema | Español o inglés, y las ventanas de Linux Mint que también sirven en Hyprland: impresoras, usuarios, fecha, controladores… |

- **Inicio** usa la foto de `~/.face`; sin ella, pone tu inicial. Solo salen los botones de lo que tenga tu equipo.
  *No dormir* evita el bloqueo automático, pero el candado de arriba sigue bloqueando.
- **Barra**: si eliges un lado ocupado, las dos barras se cambian. A los lados, los textos se acortan o se giran, y los paneles
  salen junto a su barra. Está pensado para el estilo y la disposición que trae el instalador; con muchas ventanas abiertas,
  la de las ventanas puede no caber entera. También desde la terminal: `~/.config/hypr/UserScripts/Barras.py 0 left`.
- **Pantalla**: hay diez escritorios en total; puedes poner menos y repartirlos entre las pantallas conectadas. Una pantalla nueva
  recibe los suyos al conectarla. Se guarda en `~/.config/hypr/escritorios`. También desde la terminal:
  `~/.config/hypr/UserScripts/Escritorios.py 3 7`, `… juego gatico` o `… color 1 ff8ad8`.
- **Escritorio**: solo salen los iconos y las letras que tengas instalados. Se guarda en `~/.config/hypr/apariencia.dconf`.
- **Vidrio y ventanas** se guarda en `~/.config/hypr/ajustes.lua`. Para volver al principio, usa el botón *Dejar como estaba*.
  Si `personal.lua` cambia lo mismo, manda `personal.lua`.
- **El ecualizador** viene apagado. Funciona con PipeWire, el sonido que ya trae Mint 22, y no instala nada. Encendido gasta unos
  30 MB de memoria; apagado, nada. Baja un poco el volumen general para que los realces no distorsionen.

## Luces de juego

Es opcional: si tu teclado no es compatible, el botón no aparece. Se encienden en **Super+C → Inicio** o con el modo juego (Super+Shift+G).

| Teclado | Jugando | Normal | Qué necesita |
|---|---|---|---|
| Portátiles Acer con teclado de 4 zonas. Probado en un Nitro AN515-58 | Solo la zona de WASD y la de las flechas | Un color fijo por zona | El módulo [facer](https://github.com/JafarAkhondali/acer-predator-turbo-and-rgb-keyboard-linux-module), con permiso de escritura en `/dev/acer-gkbbl-0` y `/dev/acer-gkbbl-static-0` |
| USB EVision `320f:5000`. Probado en uno de 60 % | Esc, WASD, Shift, Enter y espacio | El efecto que tenía | [OpenRGB](https://openrgb.org) 1.1 y sus reglas udev |

El instalador no trae ni el módulo ni OpenRGB. Para OpenRGB, baja el AppImage de su página y descomprímelo aquí:

```bash
mkdir -p ~/.local/share/openrgb/home/.config/OpenRGB/logs && cd ~/.local/share/openrgb
chmod +x ~/Descargas/OpenRGB_*.AppImage && ~/Descargas/OpenRGB_*.AppImage --appimage-extract
```

- La primera vez se guarda el efecto que tenga el teclado USB, para devolvérselo. Para cambiarlo, pon otro y pulsa
  **Super+C → Pantalla → Grabar efecto actual**. Los colores pintados tecla por tecla no se pueden guardar: se pierden.
- Los colores y las teclas están en las primeras líneas de `~/.config/hypr/UserScripts/LucesJuego.py`.
- Las luces no cambian solas al iniciar sesión. Si lo quieres, hay un ejemplo en `personal.lua`.

## El texto del gatico, a fondo

Muestra un solo aviso, el primero de esta lista que se cumpla. Deja el ratón encima para ver los demás.

| Aviso | Cuándo sale | Al hacer clic |
|---|---|---|
| Calor | La CPU pasa un minuto seguido a 90 °C o más | Monitor del sistema |
| Batería | 15 % o menos, sin cargador | Quita el aviso |
| Sin internet | La conexión falla dos veces seguidas | Panel de wifi |
| Disco | Quedan menos de 10 GB | Analizador de disco |
| Claude te necesita, se detuvo o terminó | Estás en otra ventana | Su terminal |
| Pendiente | Faltan 15 minutos o menos | Calendario |
| Claude trabajando | Estás en otra ventana | Su terminal |
| Ninguno | Muestra la ventana activa; sin ventanas, habla el gatico | Temporizador y pendientes |

- **Temporizador**: 25 o 50 minutos, con pausa. Al terminar avisa con un sonido y empiezan 5 minutos de descanso.
- **Pendientes**: escribe qué hay que hacer y elige 30 min, 1 h, 2 h, o toca **Poner hora** para escoger el día y la hora con las flechas o la rueda del ratón. Se guardan en el calendario
  del sistema, el mismo de la aplicación Calendario. También avisa de los eventos que ya tengas ahí.
- **Ajustes**: los límites están en las primeras líneas de `~/.config/hypr/UserScripts/TextoGatico.py`. Con `VOZ = False`
  los avisos usan texto normal, como «Claude: terminó».

### Avisos de Claude Code

Son opcionales y el instalador no los activa. Si usas [Claude Code](https://claude.com/claude-code):

```bash
~/.config/hypr/UserScripts/EstadoClaude.py instalar
```

Después cierra y vuelve a abrir Claude Code. La orden añade unos *hooks* a `~/.claude/settings.json`, guarda antes una copia
y respeta los que ya tengas. Solo anota si Claude trabaja, espera o terminó: no guarda la conversación ni envía datos.
Para quitarlos, usa `quitar` en lugar de `instalar`.

## Las ventanitas, a fondo

| Acción | Qué hace |
|---|---|
| Clic en el icono | Abre la ventanita; otro clic la esconde |
| Clic derecho | La abre como ventana normal, en el mosaico |
| `Escape` o un clic por fuera | La esconde, sin cerrar la aplicación. No hace falta que tenga el foco |

- Nada se abre al iniciar sesión. La primera vez tarda lo que tarde la aplicación; después aparece al instante.
- Al esconderla sigue abierta: la música suena y llegan los mensajes, pero también gasta memoria. Para liberarla, ciérrala.
- **WhatsApp y Gmail** son páginas web. Necesitan Edge, Chrome, Brave, Chromium o Vivaldi; con Firefox se abren como una
  pestaña normal. Si las instalas como aplicación desde el menú del navegador, se usa esa.
- **Discord y Spotify** deben estar instalados, con su paquete o por Flatpak.
- El número sale del título de la ventana, así que solo aparece con la aplicación abierta. Discord enseña un número si te
  nombran o te escriben, y un punto si solo hay algo nuevo.
- Para cambiar tamaños o aplicaciones, edita `APPS` en `~/.config/hypr/UserScripts/Ventanita.py`.

### Números de WhatsApp y Gmail

Como aplicaciones instaladas, WhatsApp y Gmail no siempre ponen el número en el título. Este repositorio trae una extensión
pequeña que lo añade:

1. Abre `edge://extensions` (o `chrome://extensions`) y activa el **modo de desarrollador**.
2. Pulsa **Cargar desempaquetada** y elige la carpeta `extras/mensajes-sin-leer` de este repositorio. No la borres después.
3. Cierra del todo WhatsApp y Gmail y vuelve a abrirlos.

Solo actúa en esas dos páginas. Mira los globitos de sin leer, no los mensajes; no guarda nada ni se conecta a ningún sitio.
En WhatsApp cuenta los chats con mensajes nuevos que estén a la vista en la lista. Si alguna de las dos páginas cambia por dentro, puede dejar de contar.

## Los audífonos, a fondo

| | Cualquier marca | Sony compatibles |
|---|---|---|
| Icono y carga en la barra | Sí, si los audífonos informan su carga | Sí |
| Volumen | Sí | Sí |
| Modo Música o Llamada | Sí, si tienen los dos | Sí |
| Cancelar ruido, Ambiente o Normal | No | Sí |
| Ecualizador de los propios audífonos | No | Sí |

Está probado con unos **Sony WH-1000XM5**. Otros Sony recientes que hablen el mismo idioma pueden funcionar, pero no se han probado.
A las demás marcas no les sale la parte de Sony. El ecualizador de **Super+C** sí sirve con todos.

- **Llamada** pone también el micrófono de los audífonos, y **Música** devuelve el que usabas.
- En los Sony, volver de Llamada a Música tarda unos 9 segundos: pausa lo que suena y los reconecta, porque a veces se quedaban mudos.
  Si una aplicación los cambia sola y quedan mudos, apágalos y préndelos.
- El ecualizador se guarda en los audífonos. Si mueves una banda, pasa a **Manual**; *Personal 1* y *Personal 2* no se tocan.
- Si dice que no contestan, cierra la aplicación de Sony del teléfono.
- El computador dice en voz alta el modo de ruido que elijas.
- Clic derecho en el icono abre el panel de Bluetooth.

## Conectar el calendario de Google

1. Instala el panel de cuentas, si no lo tienes: `sudo apt install gnome-online-accounts-gtk`
2. Ábrelo desde el buscador (Super+D), elige **Google** e inicia sesión en la página de Google.
3. Deja activado **Calendario**. En unos minutos aparecen tus citas y tus tareas.

Lo que anotes en la barra se guarda en esa cuenta. Sin cuenta también funciona: todo queda en el calendario del equipo.
La contraseña la maneja el sistema; estos guiones no la ven.

La bandeja de entrada de Endeavour guarda las tareas solo en el equipo. Si quieres que también lleguen a Google, ejecuta una vez
`~/.config/hypr/UserScripts/Agenda.py google`: las tareas nuevas irán a tu lista de Google, y las pendientes de la lista
«Personal» del equipo se pasarán allí solas, con nombre, fecha y nota, pero sin hora ni subtareas.

## Programas que combinan bien

Son opcionales. Los que se quedan en segundo plano dejan su icono en la barra de abajo. El instalador **no** los incluye:
instala los que quieras.

| Programa | Para qué | Dónde |
|---|---|---|
| Flameshot | Capturas con flechas, texto y recortes | [flameshot.org](https://flameshot.org) · [Flathub](https://flathub.org/apps/org.flameshot.Flameshot) |
| nwg-displays | Colocar los monitores con el ratón; el panel lo abre si está instalado | [github.com/nwg-piotr/nwg-displays](https://github.com/nwg-piotr/nwg-displays) |
| Deskflow | Un solo teclado y ratón para varios equipos | [github.com/deskflow/deskflow](https://github.com/deskflow/deskflow) |
| Discord | Chat y voz | [discord.com/download](https://discord.com/download) |
| Spotify | Música; aparece en el centro de la barra y en su ventanita | [spotify.com/download/linux](https://www.spotify.com/download/linux/) |

## Ajustes a tu gusto

Tus cambios van en **`~/.config/hypr/personal.lua`**. Se lee al final, manda sobre lo demás y el instalador nunca lo pisa.
Trae ejemplos comentados de teclado, pantallas, programas al inicio y atajos propios. Para aplicar los cambios:

```bash
hyprctl reload
```

| Quiero cambiar… | Dónde |
|---|---|
| Colores, ventanas, barra y sonido | El panel: **Super+C** |
| Teclado, pantallas, atajos, inicio | `~/.config/hypr/personal.lua` |
| Idioma del escritorio | **Super+C → Sistema**. Los textos en inglés están en `~/.config/hypr/UserScripts/Traduccion.json` |
| Ciudades de las horas del mundo | `CIUDADES`, en `~/.config/hypr/UserScripts/Horas.py` |
| Ciudad del clima | `~/.config/hypr/UserScripts/Clima.py ciudad "Quito, Ecuador"` |
| Qué muestra la barra | `~/.config/waybar/configs/[TOP & BOT] SummitSplit` |
| Aspecto de la barra | `~/.config/waybar/style/[Colored] Translucent.css` |
| Cuándo duerme o corre el gatico | `~/.config/hypr/UserScripts/GatoCPU.py` (primeras líneas) |
| Avisos del gatico | `~/.config/hypr/UserScripts/TextoGatico.py` (primeras líneas) |
| Tamaño y lista de las ventanitas | `APPS`, en `~/.config/hypr/UserScripts/Ventanita.py` |
| Sensibilidad de las barritas de música | `ALTURAS`, en `~/.config/hypr/UserScripts/Visualizador.py` |
| Colores y teclas de las luces de juego | `~/.config/hypr/UserScripts/LucesJuego.py` (primeras líneas) |
| Notificaciones | `~/.config/swaync/style.css` |
| Pantalla de bloqueo | `~/.config/hypr/hyprlock.conf` |
| Minutos hasta el bloqueo | `~/.config/hypr/hypridle.conf` |
| Aplicaciones de la barra lateral | Botón `+`; clic derecho para ordenar o quitar |

## Problemas frecuentes

<details>
<summary><b>No aparece Hyprland en la pantalla de entrada</b></summary>

Comprueba que existe `/usr/share/wayland-sessions/hyprland.desktop`. Si no, repite `./instalar.sh --solo-programas` y
mira si `apt` mostró algún error.
</details>

<details>
<summary><b>Pantalla negra con NVIDIA</b></summary>

Instala el controlador recomendado en *Gestor de controladores* y reinicia. Comprueba también que
`cat /sys/module/nvidia_drm/parameters/modeset` responde `Y`. La [wiki de Hyprland](https://wiki.hypr.land/Nvidia/)
tiene una página dedicada.
</details>

<details>
<summary><b>Las teclas de brillo no hacen nada en un portátil con dos gráficas</b></summary>

Mira qué controles hay con `ls /sys/class/backlight`. Si no sale `intel_backlight` ni `amdgpu_bl…`, puede ayudar el
parámetro `acpi_backlight=native` en GRUB. En un Acer Nitro 5 fue la solución.
</details>

<details>
<summary><b>Se ven cuadritos en lugar de iconos</b></summary>

Falta la letra JetBrainsMono Nerd Font. Ejecuta `fc-cache -f`, cierra la sesión y vuelve a entrar.
</details>

<details>
<summary><b>Super+A no hace nada o no salen los widgets</b></summary>

Dependen de AGS, que es opcional. Repite `./instalar.sh --solo-programas` y mira si falla al compilarlo.
</details>

<details>
<summary><b>El procesador llega a más de 90 °C con tareas cortas (Intel)</b></summary>

Puedes ponerle un tope de velocidad. En un Nitro 5 con un i5-12450H, los picos bajaron de unos 92 °C a unos 72 °C, y una tarea
corta pasó de 1 a 1,2 segundos. En otro equipo cambiará.

Con este permiso, **Rendimiento** deja toda la velocidad, y **Equilibrado** y **Ahorro** la limitan al 75 %. Se da una sola vez:

```bash
echo "z /sys/devices/system/cpu/intel_pstate/max_perf_pct 0664 root $(id -gn)" | sudo tee /etc/tmpfiles.d/limite-cpu.conf
sudo systemd-tmpfiles --create /etc/tmpfiles.d/limite-cpu.conf
```

Cierra la sesión y vuelve a entrar. Permite a tu grupo de usuario cambiar solo ese límite. El 75 se cambia en `LimiteCPU.sh` (`TOPE`).
Para quitarlo, borra `/etc/tmpfiles.d/limite-cpu.conf` y reinicia. Necesita `power-profiles-daemon`.
</details>

<details>
<summary><b>La música salta o se calla en los audífonos Bluetooth</b></summary>

Prueba en este orden:

1. Apaga y prende el Bluetooth del computador, y vuelve a conectar los audífonos.
2. Mira si también están conectados al teléfono. Déjalo solo para llamadas, o quita en la aplicación de los audífonos la conexión
   a dos aparatos a la vez.
3. Mira si Blueman busca cada minuto un aparato que ya no usas: `gsettings get org.blueman.plugins.autoconnect services`.
   Si sale alguno, vacía la lista con `gsettings set org.blueman.plugins.autoconnect services "[]"`.

Si el sonido sale distorsionado, revisa en **Super+C → Sonido** que ningún programa pase del 100 %.
</details>

<details>
<summary><b>Una actualización de Hyprland rompió algo</b></summary>

Hyprland cambia deprisa. `hyprctl configerrors` dice qué línea falla. Abre un *issue* con ese texto y la salida de
`hyprctl version`.
</details>

## Volver atrás

Para usar Cinnamon basta con elegirlo al iniciar sesión. Para recuperar tu configuración anterior:

```bash
cp -a ~/hyprland-copia-FECHA/.config/. ~/.config/
```

Para quitar Hyprland y su repositorio:

```bash
sudo apt remove hyprland hyprlock hypridle hyprsunset
sudo add-apt-repository --remove ppa:cppiber/hyprland
```

## Colaborar

Se agradecen los *issues* y los *pull requests*. Si informas de un fallo, incluye tu versión de Mint, tu gráfica y la
salida de `hyprctl version`.

## Créditos y licencia

- **[JaKooLit](https://github.com/JaKooLit)**: autor de [Hyprland-Dots](https://github.com/JaKooLit/Hyprland-Dots) y
  [Ubuntu-Hyprland](https://github.com/JaKooLit/Ubuntu-Hyprland), la base de todo esto.
- **[LinuxBeginnings](https://github.com/LinuxBeginnings)**: continúa ese proyecto.
- **[Constantin Piber](https://launchpad.net/~cppiber)**: mantiene el PPA de Hyprland.
- **[Hyprland](https://github.com/hyprwm/Hyprland)** y los autores de Waybar, rofi, swww, wallust, AGS, kitty y swaync.
- Animaciones de [ML4W](https://github.com/mylinuxforwork/dotfiles), [HyDE](https://github.com/HyDE-Project/HyDE),
  [end-4](https://github.com/end-4/dots-hyprland) y Mahaveer, incluidas en el original.
- **Gatico de la CPU**: dibujos de RunCat, de [Kyome22](https://github.com/Kyome22), tomados de
  [gnome-runcat](https://github.com/win0err/gnome-runcat) (GPL-3.0). La idea de llevarlo a Waybar con una letra propia es de
  [runcat-text](https://github.com/bzglve/runcat-text). Cuando sale a pasear usa los dibujos del *oneko* clásico.
- Las barritas de música son bloques de [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), recortados, con su
  licencia [OFL](docs/fuentes/OFL.txt). En `docs/fuentes` está cómo se hicieron las dos letras.
- La idea del panel de configuración y de las tarjetas de vidrio se inspira en [Vitrum](https://github.com/kalugz/Vitrum), de
  [kalugz](https://github.com/kalugz). Es una inspiración: el código de aquí es propio.
- Los mensajes de los audífonos Sony se conocen gracias a [Gadgetbridge](https://codeberg.org/Freeyourgadget/Gadgetbridge), que los
  descifró y documentó.
- La rejilla de aplicaciones se inspira en la de [GNOME](https://www.gnome.org) en Ubuntu.
- Las ondas de la música siguen la idea de MilkDrop, el visualizador de Winamp creado por [Ryan Geiss](https://www.geisswerks.com).
- El clima viene de [Open-Meteo](https://open-meteo.com).
- Hecho por [guillorios](https://github.com/guillorios) con ayuda de **[Claude](https://claude.com/claude-code)**, de Anthropic:
  los paneles, el carrusel, el ecualizador, el gatico y sus avisos, la música en la barra, las ventanitas, la agenda, el instalador y esta guía salieron de conversaciones con Claude Code.
- Las imágenes de los fondos que salen en las capturas y en los GIF no son mías. Vienen de
  [wallpaper-archive](https://github.com/santoshxshrestha/wallpaper-archive), una colección que no indica autores ni licencias.
  La de la chica con sombrilla (`Manga-Girl-Rain.png`) lleva la firma de **BAKAIRIS**. Aquí solo se ven como muestra, en pequeño,
  y los archivos originales no se incluyen: si una es tuya, abre un *issue* y pongo tu nombre o la retiro. Los demás fondos del
  selector vienen con Linux Mint y Ubuntu.
- El icono de Gmail viene de [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Gmail_icon_(2026).svg). Gmail, WhatsApp,
  Discord y Spotify son marcas de sus dueños; este proyecto no tiene relación con ellos.

Se distribuye con la licencia [GPL-3.0](LICENSE), la misma del proyecto original.
