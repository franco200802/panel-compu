---
name: fabrica-de-reels
description: Arma reels de ReDeck en serie con el estilo de la marca, capturas reales del panel y HyperFrames. Usala cuando pidan reels, videos cortos, promoción o contenido para Instagram/TikTok de ReDeck (Panel Compu).
---

# Fábrica de reels de ReDeck

Todo vive en `video/fabrica/`. Seguí estos pasos en orden.

## 1. Leer antes de escribir

1. `video/fabrica/estilo.md`: voz (rioplatense, de vos), colores, letras, ritmo, zona segura.
2. `video/fabrica/hechos.md`: lo único que se puede afirmar. Si una idea necesita algo que no está ahí, decilo y no lo inventes.
3. `video/fabrica/publicados.md`: qué funcionó. Repetí el formato de los que más se guardaron y mandaron.
4. `video/fabrica/ideas.md`: elegí ideas sin ✅. Si piden algo nuevo, sumalo como fila.

## 2. Capturas reales

- El panel tiene que estar corriendo (`servidor/server.py`). En `127.0.0.1` no pide PIN.
- Editá la lista `TOMAS` de `video/scripts/capturar_panel.mjs` (pestaña, toques, capturas "antes" y "después" en la misma pestaña) y corré:
  `node video/scripts/capturar_panel.mjs video/<reel>/assets/capturas <puerto>`
- Mirá cada PNG antes de usarlo: nada privado (mails, proyectos ajenos, notificaciones de otras personas). Para la agenda usá el calendario de prueba de `guiones.md`.
- Para armar el tablero que se ve: `POST /api/config {"tablero": [...]}` con ids de los widgets (`reloj`, `musica`, `claude`, `codex`, `rendimiento`, `procesos`, `agenda`, `clima`, `volumen`, `cpu`, `ram`, `gpu`, `red`, `discos`, `avisos`, `tareas`, `pomodoro`, `apps`, `sitios`, `atajos`). Al terminar, devolvé el tablero que tenía la persona.

## 3. Armar el video

- Cargá la skill `hyperframes` y seguí su contrato.
- Copiá `video/reel-tablero` a `video/reel-<tema>` (sin `.hyperframes/` ni `renders/`) y cambiá:
  - `compositions/titulos.html`: los títulos y pastillas (una palabra en naranja por título, ~12 letras por línea).
  - `compositions/demo.html`: las capturas y los estados de cámara. Para centrar un punto `P` (coordenadas de la ventana de cámara) con escala `s`: `x = -s·(P.x − 540)`, `y = -s·(P.y − 260)`. La pantalla del celu empieza en (60, 44) dentro de la ventana y mide 960×432 (captura de 2400 px → factor 0,4).
  - `index.html`: los sonidos (uno por causa en pantalla) y la duración.
- Los movimientos de cámara que no son el primero llevan `immediateRender: false`, si no el cuadro 0 muestra el último.
- `npx hyperframes check --json`: cero errores; revisá los avisos de zona segura de Instagram.
- `npx hyperframes snapshot --at ...` y mirá los cuadros (sobre todo el 0: es la miniatura).
- `npx hyperframes render -o ../reel-<tema>.mp4 -q delivery`, después normalizá el sonido a −16 LUFS:
  `ffmpeg -i in.mp4 -c:v copy -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 192k out.mp4`

## 4. Entregar

- Guion y texto para publicar en `video/fabrica/guiones.md` (con dos ganchos alternativos).
- Fila nueva en `publicados.md` (las métricas las completa la persona).
- Marcá la idea con ✅ en `ideas.md`.
- No publiques nada vos: subir a Instagram/TikTok lo hace la persona.
