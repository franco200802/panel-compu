<p align="center"><img src="docs/icono.png" width="96" alt=""></p>

<h1 align="center">ReDeck</h1>

<p align="center"><i>(antes Panel Compu)</i></p>

<p align="center">Un celular viejo convertido en panel de control para la compu: música, volumen, Claude Code, Codex, mouse, atajos, estado del sistema y más.<br>Anda en tu red de casa y, si querés, desde cualquier lado con Tailscale.</p>

![Pestaña de Claude](docs/claude.png)

## Qué es

Es un proyecto personal. Vi en un reel una herramienta para usar un Android viejo como panel de la compu. La quise probar con una tablet de 2013 que tenía guardada, pero era demasiado vieja. Entonces armé mi propia versión y terminé usándola en un Samsung Galaxy A31, acostado al lado del teclado.

Tiene dos partes:

- **Un servidor en Python** que corre en la compu con Windows. Es el que sube el volumen, lee qué canción suena, mueve el mouse, etc.
- **Una app de Android** muy liviana (25 KB) que muestra el panel a pantalla completa. También se puede abrir desde cualquier navegador.

El celu y la compu se hablan por el Wi-Fi de tu casa. Nada sale a internet, salvo el clima y, si lo activás, Spotify.

## Qué tiene

| Pestaña | Qué hace |
|---|---|
| **Inicio** | Reloj, clima, lo que está sonando, accesos rápidos y los últimos avisos de Windows |
| **Tablero** | **Armalo a tu gusto con 20 widgets**: reloj, música, plan de Claude y de Codex, rendimiento, lo que más consume, agenda, clima, volumen, tareas, pomodoro, atajos y más. Tocá **Editar** para sumar, sacar y ordenar; queda guardado en la compu |
| **Música** | Tapa del disco, **siguiente canción de la fila**, controles, volumen general, **volumen por programa** y **cambiar la salida de sonido** (auriculares, parlantes, HDMI) |
| **IA** | **Claude Code** y **Codex**, con sesiones en vivo, pedidos escritos o dictados, modelo y esfuerzo, uso del plan, permisos, preguntas y revisión de planes. Claude también tiene `/remote-control`. |
| **Pantalla** | Tu pantalla en vivo (hasta 25 cuadros por segundo), que **funciona como pantalla táctil**: tocar = clic, mantener = clic derecho, arrastrar = arrastrar, dos dedos = scroll. Además: escribir o dictar texto en la compu, Enter/Borrar/Esc y scroll |
| **Compu** | Abrir programas y páginas, cerrar un programa trabado, capturas, bloquear, suspender, apagar |
| **Atajos** | 42 atajos de teclado: copiar, pegar, Alt+Tab, pestañas, flechas, etc. |
| **Sistema** | Procesador, memoria, placa de video (con temperatura si es AMD), internet, ping y discos, con gráficos. **Lo que más consume**: los programas ordenados por procesador o memoria, y un botón para cerrarlos (lo que es de Windows no se puede cerrar) |
| **Notas** | Notas y tareas que se guardan en la compu, **dictado por voz**, **agenda** (Google Calendar, Outlook o iCloud) y pomodoro |

Además vibra cuando Claude te necesita o termina, y muestra en el celu las notificaciones de Windows (WhatsApp, Discord, etc.). También tiene un modo reloj nocturno.

| | |
|---|---|
| ![Sistema](docs/sistema.png) | ![Compu](docs/compu.png) |
| ![Notas](docs/notas.png) | ![Atajos](docs/atajos.png) |

## Qué necesitás

- Una compu con **Windows 10 u 11**
- **Python 3.10 o más nuevo** ([python.org](https://www.python.org/downloads/)). Al instalarlo marcá *"Add python.exe to PATH"*.
- Un **Android 5.0 o más nuevo** conectado al mismo Wi-Fi que la compu. La compu puede estar por cable al mismo router.

## Instalación

### 1. En la compu

```bash
git clone https://github.com/franco200802/panel-compu.git
cd panel-compu/servidor
pip install -r requirements.txt
```

Después hacé **doble clic en `servidor/iniciar_panel.vbs`**. El servidor arranca sin abrir ninguna ventana.

> La primera vez Windows puede preguntar si dejás que Python use la red. Decile que **sí**.

Para ver la dirección y el PIN, abrí en la compu **http://127.0.0.1:8770/info**.

**Para que arranque solo con Windows:** apretá `Win + R`, escribí `shell:startup` y pegá ahí un acceso directo a `iniciar_panel.vbs`.

### 2. En el celular

1. Descargá **`Panel.apk`** desde [Releases](https://github.com/franco200802/panel-compu/releases) y abrilo. Android te va a pedir permiso para instalar apps de fuera de la tienda.
2. Abrí la app **Panel** y escribí la dirección que te mostró la compu (por ejemplo `192.168.0.10`).
3. Poné el PIN. Lo pide una sola vez.

¿No querés instalar nada? Abrí la dirección en el navegador del celu y anda igual, solo que con la barra del navegador arriba.

## Usar el control de la Play en la compu a través del celu (opcional)

Conectá tu control (PS4, Xbox o cualquier Bluetooth) **al celu**, abrí la app Panel y la compu lo ve como un **control de Xbox**. Anda en Steam y en casi todos los juegos.

1. En la compu instalá el driver **ViGEmBus**. Viene con `pip install vgamepad`; si Windows no lo instala solo, corré el instalador que trae, `ViGEmBusSetup_x64.msi`, dentro de la carpeta de `vgamepad`.
2. En el celu emparejá el control por Bluetooth. En el de PS4: mantené **PS + Share** hasta que la luz titile.
3. Abrí la app Panel y tocá cualquier botón del control. Arriba aparece 🎮 y la compu suma un control de Xbox.

Tiene unos 10 a 30 ms de retraso por Wi-Fi: alcanza para jugar normal, no para competitivo. La app tiene que estar abierta y en primer plano.

## Usarlo desde afuera de casa (opcional)

Con [Tailscale](https://tailscale.com) (gratis para uso personal) el panel anda desde el trabajo, con datos móviles o desde donde sea. Arma una red privada y cifrada solo entre tus aparatos, sin tocar el router ni abrir puertos a internet.

1. Instalá Tailscale en la compu (`winget install Tailscale.Tailscale`) y en el celu (Play Store). Iniciá sesión con la misma cuenta en los dos.
2. En Windows, permití el puerto del panel **solo por Tailscale**. Abrí PowerShell como administrador y corré:
   ```powershell
   New-NetFirewallRule -DisplayName "Panel Compu (Tailscale)" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8770 -InterfaceAlias "Tailscale"
   ```
3. Abrí la app Panel una vez estando en tu casa. El panel le pasa sola la dirección de Tailscale.

Listo: la app prueba primero la dirección de tu casa y, si no la encuentra, la de Tailscale. Arriba a la derecha dice **afuera** cuando estás conectado por Tailscale. La compu tiene que estar prendida.

## IA (opcional)

La pestaña **IA** recuerda el asistente que elegiste en el celu.

### Claude Code

Si usás [Claude Code](https://code.claude.com), el panel puede mostrar el uso del plan y dejarte responderle desde el celu.

1. Abrí `servidor/claude-settings-ejemplo.json`.
2. Copiá la parte de `"hooks"` en tu `~/.claude/settings.json` y cambiá `RUTA/A/panel-compu` por la carpeta donde lo bajaste.
3. Para el uso del plan, el modelo y el esfuerzo, usá `servidor/statusline-panel.sh` como barra de estado. Si ya tenés tu propia barra, copiá solo la línea del `curl` en tu script.
4. Abrí una sesión nueva de Claude Code.

**Cómo funciona:**

- Cuando Claude pide permiso y el panel está abierto en el celu, el pedido aparece en una ventana grande con **Permitir / Rechazar / Permitir siempre**.
- Si no contestás en 90 segundos (5 minutos para preguntas y planes), Claude pregunta en la terminal como siempre.
- Si lo contestás en la compu, desaparece del celu.
- Si el panel está cerrado, todo funciona exactamente igual que sin él.

### Codex

Con **Codex CLI** instalado y con la sesión iniciada en Windows, elegí **IA → Codex**. Tocá **Nueva** o enviá el primer pedido para abrir una sesión. Las sesiones del panel se pueden reanudar desde la lista. Cuando el servidor compartido de Codex ya corre en la compu, la lista también muestra sus sesiones activas y podés tocar una para seguirla desde el panel.

- Escribí o dictá un pedido y seguí la respuesta y las herramientas en **En vivo**. **Enter** envía el pedido, **Esc** detiene el turno y las flechas recorren los pedidos anteriores. Elegí el modelo y el esfuerzo para el próximo turno.
- **Tu Codex** muestra las cuotas y, cuando llegan datos de la sesión, el contexto, los tokens y las líneas modificadas.
- Los pedidos de permisos, preguntas y revisión de planes aparecen en el **Panel de la compu**. Si el panel ya está al frente, el aviso aparece ahí. Si hace falta, Windows abre el panel en el navegador. Con **Aprobar desde el celu** también podés responder en el teléfono. La primera respuesta válida cierra el aviso en los dos. Al vencer la espera en el celu, los pedidos de las sesiones del Panel siguen disponibles en la compu. Los permisos por sesión y las reglas permanentes aparecen cuando Codex los ofrece.
- Tocá **Modo** para alternar entre normal y Plan. Cuando llegue un plan, podés aprobarlo, pedirle cambios o revisarlo desde la compu.
- **/remote-control** maneja el control remoto de Codex de la CLI instalada y permite generar un código de vinculación cuando el servicio se conecta.
- Para cambiar la carpeta de trabajo de las sesiones nuevas, agregá `"codex_carpeta"` a `servidor/config.json` con la ruta de tu proyecto y reiniciá el panel. Por defecto arranca en la carpeta del panel.

## Spotify: la siguiente canción (opcional)

Windows solo informa la canción actual. Para ver la que sigue en la fila, el panel se conecta a tu cuenta de Spotify. Usa el método PKCE, así que no hace falta guardar ninguna clave secreta.

1. Entrá a [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) y creá una app.
2. En *Redirect URIs* poné exactamente `http://127.0.0.1:8770/spotify/callback` y marcá *Web API*.
3. Copiá el **Client ID** y pegalo en `servidor/config.json`, en `"spotify_client_id"`. Después reiniciá el panel.
4. En la compu abrí **http://127.0.0.1:8770/spotify/login** y aceptá.

El panel solo pide permiso para **leer** lo que estás escuchando. No puede cambiar nada de tu cuenta.

## Agenda (opcional)

El panel muestra tus próximos eventos (14 días) en la pestaña **Notas**, en el widget **Agenda** del tablero y en el reloj ("Próximo · en 15 min"). Lee el calendario con un enlace iCal, sin pedir permiso a tu cuenta:

- **Google Calendar:** en la compu, Configuración → elegí tu calendario → **Dirección secreta en formato iCal**.
- **Outlook:** Configuración → Calendario → Calendarios compartidos → **Publicar un calendario** → enlace ICS.
- **iCloud:** compartí el calendario como **Calendario público** y copiá el enlace (`webcal://` también sirve).

Pegalo en el panel, en el engranaje ⚙ → **Calendario** → Guardar. Se actualiza cada 10 minutos. Para quitarlo, guardá el campo vacío.

> El enlace secreto deja ver tu calendario a quien lo tenga: queda guardado solo en `servidor/config.json`, en tu compu.

## Configuración

`servidor/config.json` se crea solo la primera vez:

| Campo | Para qué sirve |
|---|---|
| `pin` | El PIN que pide el celu (se genera al azar) |
| `puerto` | Por defecto `8770` |
| `apps` | Los 12 programas de la pestaña Compu (`nombre`, `abrir` y, si hace falta, `args`) |
| `sitios` | Las 6 páginas de la pestaña Compu |
| `claude_espera_segundos` | Cuánto espera un permiso de Claude antes de preguntar en la compu |
| `spotify_client_id` | Ver la sección de Spotify |
| `calendarios` | El enlace iCal de la agenda (se carga desde el panel) |
| `tablero` | Los widgets del Tablero, en orden (se arma desde el panel con **Editar**) |

La ciudad del clima se cambia desde el panel, en el engranaje ⚙.

## Seguridad

- Está pensado para **tu red de casa**. **No abras el puerto 8770 a internet.**
- Todo lo que viene del celu pide el PIN, y después de 10 intentos fallidos bloquea ese aparato por 5 minutos.
- Lo que viene de Claude Code (los pedidos de permiso) solo se acepta desde la propia compu (`127.0.0.1`).
- **Cuidá el PIN:** con él se puede mover el mouse y escribir en la compu, igual que con un teclado remoto. Si lo querés cambiar, borralo de `config.json` y se genera uno nuevo.
- La conexión es HTTP común, sin cifrar, igual que la mayoría de estos paneles caseros. Usalo en una red de confianza.

## Fabricar la app vos mismo

No hace falta Android Studio. Con [Git Bash](https://git-scm.com/downloads):

```bash
cd android
./preparar-herramientas.sh   # una sola vez: baja Java y las herramientas de Android (~600 MB) a ./herramientas
./build.sh                   # deja Panel.apk en la carpeta android
```

## Si algo no anda

- **El celu no conecta:**
  - Revisá que esté en el mismo Wi-Fi, no en datos móviles y no en la red de invitados.
  - Revisá que el panel esté prendido. Abrí `127.0.0.1:8770/info` en la compu para confirmarlo.
  - Revisá que el firewall de Windows deje pasar a Python.
- **No aparece la canción:** el panel lee lo que Windows muestra en los controles multimedia. Spotify, Chrome (YouTube) y la mayoría de los reproductores lo informan.
- **No hay temperatura del procesador:** Windows no la da sin programas extra. La de la placa de video sí aparece en placas AMD.
- **La agenda no aparece:** el enlace tiene que ser el iCal (termina en `.ics` o empieza con `webcal://`), no el de la página del calendario. Si el calendario usa una zona horaria con cambio de horario, sumá `tzdata` (`pip install -r requirements.txt` ya lo instala).
- **Errores:** quedan anotados en `servidor/panel.log` y `servidor/crash.log`. Si el servidor se cae, se vuelve a levantar solo.

## Créditos

- Idea inspirada en [PhoneBox](https://github.com/ersinkoc/phonebox). Yo no lo pude usar: mi tablet era demasiado vieja y Windows bloquea su programa porque todavía no está firmado. Por eso armé esto.
- Hecho con la ayuda de [Claude Code](https://code.claude.com).
- Clima de [Open-Meteo](https://open-meteo.com) (gratis, sin cuenta).

## Licencia

[MIT](LICENSE): usalo, cambialo y compartilo como quieras.
