#!/usr/bin/env bash
# Barra de estado minima para Claude Code que ademas le pasa el uso del plan al Panel.
# Si ya tenes tu propia barra, copia solo la linea del "curl" despues de leer $input.
input=$(cat)
effort="${CLAUDE_EFFORT:-}"
( printf '%s' "$input" | curl -s -m 1 -X POST -H 'Content-Type: application/json' \
    --data-binary @- "http://127.0.0.1:8770/hook/statusline?effort=${effort}" >/dev/null 2>&1 & ) 2>/dev/null
printf '%s' "$input" | python -c "import sys,json; d=json.load(sys.stdin); m=(d.get('model') or {}).get('display_name',''); c=(d.get('context_window') or {}).get('used_percentage'); print(m + ('  ctx %d%%' % c if c is not None else ''))"
