# Reels con voz (HyperFrames)

`reel-tablero`, `reel-ram`, `reel-agenda`, `reel-claude` y `reel-widgets` se generan igual. 15–18 s, 1080×1920, voz de ElevenLabs con subtítulos palabra por palabra. Guiones y textos para publicar: [`../fabrica/guiones.md`](../fabrica/guiones.md).

## Cómo se arma uno

Desde `video/`:

1. **Capturas reales del panel** (el servidor tiene que estar corriendo; en 127.0.0.1 no pide PIN):
   `node scripts/capturar_panel.mjs reels/capturas-A.json capturas/A 8770`
2. **Voz:** ElevenLabs (Eleven v4, *Franco - Confident Publicity, Argentina*, `[con entusiasmo]` en cada frase), una sola toma por reel. Guardala en `voz/<reel>.mp3`.
3. **Tiempos de cada palabra:** `npx hyperframes transcribe voz/<reel>.mp3 -d voz/tx-<reel> -l es --engine parakeet`
4. **Guion:** las frases, capturas, cámara y toques están en [`../reels/escribir_guiones.py`](../reels/escribir_guiones.py) (escribe `reels/*.json`).
5. **Proyecto:** `python scripts/generar_reel.py reels/tablero.json` → escribe `reel-tablero/` (HTML de HyperFrames común, se puede seguir editando).
6. **Revisar y renderizar:** `npx hyperframes check`, `npx hyperframes snapshot --at ...` y `bash scripts/renderizar.sh reel-tablero` (deja el sonido a −14 LUFS).

La voz (`assets/voz.mp3`) y los efectos (`assets/sfx/*.mp3`) no están en el repo: la voz se genera de nuevo en ElevenLabs y los efectos vienen de la skill **media-use** (`~/.claude/skills/media-use/audio/assets/sfx`). El generador los copia solo.
