# Video promocional (Reels / TikTok / Shorts)

Cómo se armó el reel de ReDeck y cómo hacer otro igual. Formato vertical 1080×1920, 22 segundos, voz con IA, subtítulos animados, efectos de sonido y cierre con llamada a la acción.

![Cuadros del video](cuadros.png)

> **Para hacer reels en serie** usá la [fábrica de reels](fabrica/README.md): estilo, lo que se puede afirmar, ideas y guiones, más una skill para que Claude Code los arme. El segundo reel, [`reel-tablero`](reel-tablero), se hizo así: capturas reales con [`scripts/capturar_panel.mjs`](scripts/capturar_panel.mjs) (sin celu ni `adb`) y HyperFrames.

## La idea en una línea

Mostrar **causa y efecto**: se toca el celu y algo pasa en la compu. La app se ve **entera, en horizontal, dentro de un marco de celu**, y la cámara hace zoom a lo importante. Cuando hay un efecto en la compu (mezclador, texto, Claude Code), la compu aparece arriba.

## Estructura (lo que funcionó)

| Tiempo | Voz | En pantalla |
|---|---|---|
| 0:00 | "¡No compres un Stream Deck!" | Pestaña Música con una canción sonando. Arranca con zoom y se abre. Texto grande desde el cuadro 0 (es la miniatura). |
| 0:02 | "Tu celu viejo hace todo esto." | Montaje rápido de 0,5 s por toma: Inicio, Compu, Atajos, Sistema. |
| 0:04 | "Música, volumen de cada programa, tu pantalla en vivo…" | Zoom a la tapa y la canción, después zoom a "Volumen por programa" mientras el dedo mueve una barra. Pantalla en vivo con la compu arriba. |
| 0:07 | "¡Y escribís en la compu desde el celu!" | Celu escribiendo, compu arriba mostrando el texto. |
| 0:10 | "¡Hasta le aprobás permisos a Claude Code!" | Abrir Claude desde el celu, pedido desde el celu, Claude lo hace en la compu, tarjeta "Permitir". |
| 0:15 | "La app es gratis. Y la skill para que tu IA te la arme, ¡menos de la décima parte de un Stream Deck! Link en la bio." | Cierre animado: GRATIS, MENOS DE 1/10, botón "LINK EN LA BIO". **Sin precio.** |

Reglas que seguimos (de las skills `reels-script` y HyperFrames):

- **Gancho en los primeros 3 segundos**, por voz, texto y la imagen a la vez. El texto ya está en el cuadro 0.
- **Cortes cada 0,5 a 2 segundos.** Nada de pantallas quietas.
- **Tiene que entenderse sin sonido:** subtítulos de 2 a 4 palabras, con la palabra clave en naranja.
- **Zona segura:** nada importante arriba de 168 px ni abajo de 1330 px (ahí van los botones de la app).
- **Transiciones con motivo** (deslizar, zoom, barrido), un "whoosh" en cada corte, "pop" cuando aparece algo, "click" en los toques, riser e impacto en el cierre.
- **Barra de progreso** naranja arriba, para que se quede hasta el final.
- **Sin precio en el video.** La comparación tiene que ser cierta: el Stream Deck más barato (Mini) sale unos USD 60, así que USD 5 es menos de 1/10.
- **La música en tendencia se agrega en la app** (Instagram / TikTok), no en el archivo.

## Cómo hacer otro

### 1. Lo que hace falta

- Windows, Python 3 con `pillow`, `numpy` y `psutil`, y **ffmpeg** en el PATH.
- El Panel corriendo en la compu y el **celu conectado por cable** con depuración USB (se usa `adb`).
- Las skills de `skills/` instaladas en Claude Code (`~/.claude/skills/`).
- Efectos de sonido: los de la skill **media-use** (Pixabay, uso libre). No están en este repo; el script los busca en `~/.claude/skills/media-use/audio/assets/sfx`.
- Voz: **ElevenLabs**, modelo Eleven v4, voz *Franco - Confident Publicity, Argentina*, estabilidad ~20 %, cada frase con la etiqueta `[con entusiasmo]`.

### 2. Guion

Con la skill `guiones-para-reels` o `reels-script`: una idea, gancho de 3 s, 5 o 6 frases cortas, cierre con una sola acción. El guion de este video está en [`publicacion.md`](publicacion.md).

### 3. Voces (una frase por archivo)

En ElevenLabs generá **cada frase por separado** (gasta menos y se puede rehacer una sola). Guardalas como `voz/01.mp3`, `voz/02.mp3`… y recortales el silencio y aceleralas un poco:

```bash
ffmpeg -i voz/01.mp3 -af "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,atempo=1.07,aresample=48000" -ac 2 voz/01.wav
```

### 4. Grabar

Los scripts graban **a la vez** la pantalla del celu (`adb screenrecord`) y la de la compu (`ffmpeg gdigrab`) mientras tocan el celu solos. Guardan los videos en `raw/` y un archivo de marcas con el segundo exacto de cada toque.

- `scripts/grabar_recorrida.py`: pone música en Spotify, mueve el volumen y recorre todas las pestañas.
- `scripts/grabar_causa_efecto.py`: mezclador de Windows, escribir en la compu (con `pizarra.html` de fondo) y Claude Code de verdad (abrir, confiar en la carpeta, pedido, resultado).

Antes de grabar:

- **Privacidad:** `pizarra.html` se abre a pantalla completa de fondo para que no se vea nada personal (mails, videos, otras ventanas).
- Se prende "mostrar toques" en el celu mientras graba, y al final se apaga.
- Los scripts dejan todo como estaba: volúmenes, música en pausa, ventanas cerradas.
- Las coordenadas de los toques son para un celu de 2400×1080 en horizontal. Si cambia el celu, sacá una captura (`adb exec-out screencap -p > cap.png`) y ajustalas.

Después, pasá la grabación del celu a 30 cuadros fijos (screenrecord solo guarda cuadros cuando algo cambia):

```bash
ffmpeg -i raw/phone_take7.mp4 -vf fps=30 -fps_mode cfr -c:v libx264 -crf 14 -pix_fmt yuv420p raw/phone_take7_cfr.mp4
```

### 5. Armar

```bash
python scripts/armar_reel.py
```

`SHOTS` es la lista de tomas: duración, transición, de qué grabación y desde qué segundo, zoom (cuánto y hacia dónde) y si se ve la compu arriba. `CAPS` son los subtítulos y `CTA` el cierre. El script:

1. arma cada toma (fondo difuminado, marco de celu, zoom con `zoompan`, compu arriba si corresponde);
2. las une con transiciones (`xfade`);
3. dibuja subtítulos, barra de progreso y cierre cuadro por cuadro (Pillow) con un "salto" al aparecer;
4. mezcla voces y efectos, y normaliza a −14 LUFS (lo que piden las redes).

### 6. Revisar antes de publicar

- Una hoja de contacto para ver todo de un vistazo: `ffmpeg -i video.mp4 -vf "fps=1.5,scale=216:-1,tile=11x3" -frames:v 1 hoja.png`
- Que no se vea nada privado (mails, rutas, conversaciones).
- Volumen: `ffmpeg -i video.mp4 -af ebur128 -f null -` → cerca de −14 LUFS.

## Lecciones

- La grabación del celu tiene que estar **a 30 cuadros fijos** antes de cortar, si no los tramos quietos quedan cortos.
- Para zooms animados usar **`zoompan`**. `scale` con `eval=frame` + `crop` no centra bien.
- Al mandar texto por `adb input text`, primero vaciá la caja: si quedó algo de antes, se mezcla.
- Para cerrar el teclado del celu: tecla **Atrás (4)** mientras el teclado está abierto. Escape (111) saca la app.
- Claude Code pregunta si confiás en la carpeta la primera vez: se responde con ↓ y Enter desde la pestaña IA.
- Las sesiones nuevas de Claude pueden arrancar en modo automático y no pedir permisos. Para mostrar la tarjeta, usá una sesión en modo normal.

## Skills usadas

| Skill | Para qué | Dónde está |
|---|---|---|
| `guiones-para-reels` | Guion con tiempos, ganchos alternativos y caption | [`skills/guiones-para-reels`](skills/guiones-para-reels) |
| `reels-script` | Reglas de Instagram: gancho de 3 s, sin sonido, retención, envíos | [`skills/terceros/reels-script`](skills/terceros/reels-script) (MIT, social-media-skills) |
| `instagram-reels-publishing` | Medidas, zona segura, portada y publicación | [`skills/terceros/instagram-reels-publishing`](skills/terceros/instagram-reels-publishing) (MIT, social-media-skills) |
| `reels-scripting` | Guion a partir de un reel de referencia (necesita Apify y Gemini) | [`skills/terceros/reels-scripting`](skills/terceros/reels-scripting) (MIT, charlie947) |
| `technical-video-script` | Guiones de demos técnicas y screencasts | [`skills/terceros/technical-video-script`](skills/terceros/technical-video-script) (MIT, samber) |
| HyperFrames | Reglas de ritmo, transiciones, subtítulos, sonido y zona segura | Skill `hyperframes` (no incluida) |
| media-use | Efectos de sonido libres (Pixabay) | Skill `media-use` (no incluida) |

Las licencias de las skills de terceros están en `skills/terceros/LICENSE-*.txt`.
