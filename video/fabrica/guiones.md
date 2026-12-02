# Guiones

## Reels con voz (hechos) ✅

Los cinco se arman con [`../scripts/generar_reel.py`](../scripts/generar_reel.py) a partir de [`../reels/*.json`](../reels) (frases, capturas, cámara y toques). La voz es de ElevenLabs (Eleven v4, *Franco - Confident Publicity, Argentina*, `[con entusiasmo]` en cada frase), una toma por reel; los tiempos de cada palabra salen de `npx hyperframes transcribe <voz> -l es --engine parakeet`. Subtítulos palabra por palabra, sonido a −14 LUFS.

| Reel | Archivo | Voz |
|---|---|---|
| Tablero | `reel-tablero.mp4` (17,6 s) | ¡Tu celu viejo ahora es un tablero! · Lo armás a tu gusto: hay veinte widgets. · ¿La compu anda lenta? Ves qué la traba, y lo cerrás desde el celu. · Tu agenda, siempre a la vista. · Y cuánto te queda del plan de Claude Code. · Es gratis. ¡Link en la bio! |
| RAM | `reel-ram.mp4` (15 s) | ¿Qué te está comiendo la RAM? · Lo ves desde el celu, ordenado por memoria. · ¡Ahí está el culpable! · Lo cerrás con un toque, y otro para confirmar. · Y lo que es de Windows, ni te deja tocarlo. · Es gratis. ¡Link en la bio! |
| Agenda | `reel-agenda.mp4` (15 s) | ¿Se te pasan las reuniones? · Pegás el link de tu calendario en el panel… y tu agenda queda al lado del teclado. · Te dice cuánto falta para lo próximo. · Anda con Google, Outlook o iCloud. · Es gratis. ¡Link en la bio! |
| Claude Code | `reel-claude.mp4` (15 s) | ¿Usás Claude Code? Mirá esto. · Ves cuánto te queda del plan, en vivo. · Le escribís o le dictás desde el celu. · Si te pide permiso, lo aprobás desde acá. · Y te avisa cuando termina. · Es gratis. ¡Link en la bio! |
| 20 widgets | `reel-widgets.mp4` (16,9 s) | Veinte widgets para tu celu viejo. · Si programás: Claude, Codex y lo que más consume. · Si estudiás: pomodoro, tareas y agenda. · Si jugás: placa de video, internet y volumen. · ¿Cuál armás vos? ¡Link en la bio! |

Datos reales: procesos, uso del plan de Claude, clima y sistema. Datos de demostración (para no mostrar nada privado): el calendario de prueba, tres tareas, y en el de Claude un pedido de permiso (`npm test`) y el aviso de "terminó" mandados al panel de prueba.

### Textos para publicar

**Tablero**
> Tu celu viejo, convertido en el tablero de tu compu 📱➡️🖥️
> Armalo con los widgets que quieras: lo que más consume (y cerralo desde el celu), tu agenda, el clima, el plan de Claude Code, música, volumen, pomodoro… son 20.
> ReDeck es gratis y de código abierto. Android 5 o más nuevo + Windows. Link en la bio 👆
> 🔖 Guardalo para cuando cambies de celu.
> #android #setup #claudecode #productividad #windows

**RAM**
> ¿La compu anda lenta y no sabés por qué? 🐢
> Desde el celu ves qué programa se está comiendo la RAM, ordenado por memoria, y lo cerrás con doble toque. Lo que es de Windows no te deja tocarlo, así no rompés nada.
> ReDeck: gratis y de código abierto. Link en la bio 👆
> 📲 Mandáselo al que tiene 40 pestañas de Chrome abiertas.
> #windows #pc #ram #setup #productividad

**Agenda**
> Tu agenda, siempre al lado del teclado 📅
> Pegás el link iCal de Google Calendar, Outlook o iCloud y el celu te muestra lo que viene y cuánto falta. Sin darle acceso a tu cuenta: el link queda solo en tu compu.
> ReDeck: gratis y de código abierto. Link en la bio 👆
> #productividad #googlecalendar #setup #android #estudio

**Claude Code**
> Claude Code, en tu celu viejo 🤖📱
> Ves cuánto te queda del plan en vivo, le escribís o le dictás pedidos, aprobás permisos desde el celu y vibra cuando termina.
> ReDeck: gratis y de código abierto. Link en la bio 👆
> #claudecode #ia #programacion #setup #devtools

**20 widgets**
> 20 widgets para tu celu viejo: ¿cuál armás vos? 👇
> 💻 Si programás: Claude, Codex y lo que más consume.
> 📚 Si estudiás: pomodoro, tareas y agenda.
> 🎮 Si jugás: placa de video, internet y volumen.
> Comentá cuál sería el tuyo. ReDeck es gratis: link en la bio 👆
> #setup #android #gaming #estudio #productividad

---

## 1. "Tu celu viejo ahora es un tablero" (primera versión, sin voz)

La primera versión de este reel, sin voz y con textos en pantalla. 21 s, 1080×1920. El proyecto `reel-tablero` ahora tiene la versión con voz (la de arriba).

| Tiempo | En pantalla | Toma |
|---|---|---|
| 0:00 | **TU CELU VIEJO AHORA ES UN TABLERO** | Cerca de los anillos de Rendimiento, se abre al tablero entero |
| 0:03 | **ARMALO A TU GUSTO** · pastilla "20 WIDGETS" | Toque en Editar → se abre el editor → toque en Listo |
| 0:06,5 | **¿LA COMPU ANDA LENTA?** · "Cerrá lo que la traba" | Zoom a "Lo que más consume" → toque en Cerrar de Chrome → "¿Seguro?" |
| 0:09,8 | **TU AGENDA, A LA VISTA** · "Google, Outlook o iCloud" | Barrido a la agenda → al reloj: "Próximo · en 19 min" |
| 0:13,6 | **TU PLAN DE CLAUDE CODE** · "Lo que te queda, en vivo" | Anillos 5 h y 7 d |
| 0:16,9 | ReDeck · GRATIS · Android 5+ · Código abierto · **LINK EN LA BIO** | Cierre |

Datos reales: procesos, uso del plan de Claude (16 % y 24 %) y clima. La agenda es un **calendario de prueba** (para no mostrar eventos privados).

**Texto para publicar**

> Tu celu viejo, convertido en el tablero de tu compu 📱➡️🖥️
>
> Armalo con los widgets que quieras: lo que más consume (y cerralo desde el celu), tu agenda, el clima, el plan de Claude Code, música, volumen, pomodoro… son 20.
>
> ReDeck es gratis y de código abierto. Android 5 o más nuevo + Windows. Link en la bio 👆
>
> 🔖 Guardalo para cuando cambies de celu.
>
> #android #setup #claudecode #productividad #windows

**Ganchos alternativos** (para un reel de prueba):

- "¿Tenés un celu en un cajón? Ahora es un tablero."
- "Mi compu andaba lenta. Lo descubrí desde el celu."

## 2. "¿Tenés un celu en un cajón?" (con voz)

30 s. Para grabar con tu voz (ElevenLabs o vos) y el método de `../README.md`.

| Tiempo | Voz | En pantalla | Toma |
|---|---|---|---|
| 0:00 | "¿Tenés un celu viejo en un cajón?" | **¿TENÉS UN CELU EN UN CAJÓN?** | Abrís el cajón y sacás el celu (toma tuya, 1 s) |
| 0:02 | "No lo tires. Hacé esto." | — | El celu parado al lado del teclado, se prende |
| 0:04 | "Instalás ReDeck, ponés el PIN…" | "1 minuto" | Pantalla de PIN → tablero |
| 0:08 | "…y tenés un tablero con lo que quieras." | **20 WIDGETS** | Editor del tablero, sumar Clima |
| 0:12 | "Ves qué te come la compu y lo cerrás desde acá." | "Cerrá lo que la traba" | Lo que más consume → ¿Seguro? |
| 0:17 | "Tu agenda, la música, y hasta Claude Code." | — | Montaje rápido: agenda, música, IA |
| 0:23 | "Es gratis. Link en la bio." | **GRATIS** · LINK EN LA BIO | Cierre |

**Texto para publicar**

> Tenés un celu en un cajón que todavía sirve 👀
>
> ReDeck lo convierte en el panel de tu compu: tablero con 20 widgets, música, volumen de cada programa, lo que más consume, agenda y Claude Code.
>
> ⚠️ Solo Android 5 o más nuevo + Windows. Se baja de GitHub (no está en Google Play).
>
> 📲 Mandáselo a quien guarda celus en un cajón.
>
> #android #setup #reciclaje #claudecode #productividad

## 3. "Claude Code me avisa en el celu"

20 s, sin voz. Necesita una grabación de la compu con Claude Code trabajando (ver `grabar_causa_efecto.py`).

| Tiempo | En pantalla | Toma |
|---|---|---|
| 0:00 | **CLAUDE CODE ME AVISA EN EL CELU** | El celu vibrando con "Terminó" (cuadro 0) |
| 0:02 | "Le pido algo desde el celu" | Pestaña IA, pedido dictado |
| 0:06 | "Trabaja en la compu" | Compu arriba: Claude escribiendo |
| 0:10 | "Me pide permiso → lo apruebo acá" | Tarjeta grande Permitir / Rechazar |
| 0:14 | "Y me avisa cuando termina" | Vibra + "Terminó" |
| 0:17 | GRATIS · LINK EN LA BIO | Cierre |

**Texto para publicar**

> Dejé de mirar la terminal: Claude Code me avisa en el celu 📳
>
> Le pido cosas escribiendo o con la voz, apruebo los permisos desde el celu y vibra cuando termina. También muestra cuánto te queda del plan.
>
> ReDeck, gratis y de código abierto. Link en la bio 👆
>
> #claudecode #ia #programacion #setup #productividad

## Calendario de prueba

Para que la agenda no muestre eventos privados, armá un `.ics` con eventos inventados:

1. Creá `prueba.ics` con 4 o 5 eventos de hoy y mañana (`DTSTART`, `DTEND`, `SUMMARY`).
2. Servilo en la compu: `python -m http.server 8899 --bind 127.0.0.1` en esa carpeta.
3. En el panel, Ajustes → Calendario → `http://127.0.0.1:8899/prueba.ics` → Guardar.
4. Al terminar, guardá el campo vacío para quitarlo.
