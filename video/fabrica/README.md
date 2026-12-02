# Fábrica de reels

Una carpeta para que Claude Code saque reels de ReDeck **en serie y con tu estilo**, sin explicarle todo cada vez. La idea viene de un reel que mostraba cómo "una carpeta" le alcanza a Claude para hacer 50 reels mientras uno está en el gimnasio: el truco no es la IA, es tener escrito **cómo hablás, qué podés afirmar y qué funcionó**.

## Qué hay acá

| Archivo | Para qué |
|---|---|
| [`estilo.md`](estilo.md) | Cómo habla ReDeck, colores, letras, ritmo y reglas de Instagram. Lo que hace que todos los reels parezcan de la misma marca. |
| [`hechos.md`](hechos.md) | Lo que **sí** se puede decir de la app (y lo que no). Claude no inventa funciones ni precios. |
| [`ideas.md`](ideas.md) | Banco de ideas con gancho, momentos y qué capturar. Se tachan las que ya se hicieron. |
| [`guiones.md`](guiones.md) | Guiones listos para grabar o para armar con HyperFrames, con el texto para publicar. |
| [`ia-local.md`](ia-local.md) | Generar tomas con IA gratis en la compu (Wan 2.2 + ComfyUI): cuándo vale la pena y cuándo no. |
| [`publicados.md`](publicados.md) | Registro de lo publicado y cómo le fue. Es lo que hace que los próximos salgan mejores. |

## Cómo se usa

En Claude Code, desde la carpeta del proyecto:

```
Usá la fábrica de reels y armame 3 reels nuevos de ideas.md
```

La skill [`.claude/skills/fabrica-de-reels`](../../.claude/skills/fabrica-de-reels/SKILL.md) le dice a Claude qué leer y en qué orden:

1. Lee `estilo.md`, `hechos.md` y `publicados.md`.
2. Elige ideas de `ideas.md` que no se hayan hecho.
3. Saca capturas **reales** del panel con [`scripts/capturar_panel.mjs`](../scripts/capturar_panel.mjs) (Chrome sin ventana, tamaño de celu, no hace falta el celu ni `adb`).
4. Copia el proyecto [`reel-tablero`](../reel-tablero) como plantilla, cambia títulos, tomas y cámara, revisa con `npx hyperframes check` y renderiza.
5. Escribe el texto para publicar en `guiones.md` y anota el reel en `publicados.md`.

Para reels con tu voz (como el primero), seguí [`../README.md`](../README.md): ahí está el método con grabación del celu por `adb` y voz de ElevenLabs.

## Después de publicar

Anotá en `publicados.md` las visitas, guardados, envíos y comentarios a las 48 horas. Con eso, la próxima vez Claude repite lo que funcionó (el gancho, la duración, el tema) y deja lo que no.
