// Saca capturas del panel REAL con el tamaño de pantalla de un celu en horizontal, sin el celu ni adb.
// Usa Chrome sin ventana (headless) y su protocolo de depuración. No necesita instalar nada: Node 22+ trae WebSocket.
//
//   node capturar_panel.mjs <tomas.json> <carpeta-salida> [puerto-del-panel]
//
// tomas.json: [{ "url": "?tab=tablero", "pasos": [[...], ...] }, ...]
// Pasos:
//   ["wait", ms]                      esperar
//   ["click", "selector css"]          tocar un elemento (el mismo click que hace el dedo)
//   ["js", "código"]                   correr código en la página
//   ["post", "/ruta", {cuerpo}]        mandarle algo al servidor del panel (por ej. un permiso de ejemplo)
//   ["shot", "archivo.png"]            guardar una captura
//   ["rect", "nombre", "selector"]     guardar dónde está un elemento (en píxeles de la captura) en rects.json
// Sacá el "antes" y el "después" de un toque en la misma toma: así lo único que cambia es lo que hizo el toque.
// El panel tiene que estar corriendo en la compu (en 127.0.0.1 no pide PIN).
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';

const [SPEC, OUT = 'capturas', PORT = '8770'] = process.argv.slice(2);
if (!SPEC) { console.error('Uso: node capturar_panel.mjs <tomas.json> <carpeta-salida> [puerto]'); process.exit(1); }
const TOMAS = JSON.parse(readFileSync(SPEC, 'utf8'));
const BASE = `http://127.0.0.1:${PORT}`;
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const DEBUG = 9333;
// Galaxy A31 en horizontal: 2400×1080 px físicos, 2.625 px por punto → 914×411 puntos.
const PANTALLA = { width: 914, height: 411, deviceScaleFactor: 2.625, mobile: false };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  mkdirSync(OUT, { recursive: true });
  const rectsPath = join(OUT, 'rects.json');
  const rects = existsSync(rectsPath) ? JSON.parse(readFileSync(rectsPath, 'utf8')) : {};
  const perfil = join(tmpdir(), 'redeck-capturas-' + Date.now());
  const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${DEBUG}`, `--user-data-dir=${perfil}`,
    '--hide-scrollbars', '--no-first-run', '--no-default-browser-check', 'about:blank'], { stdio: 'ignore' });
  try {
    let ver = null;
    for (let i = 0; i < 40 && !ver; i++) {
      try { ver = await (await fetch(`http://127.0.0.1:${DEBUG}/json/version`)).json(); } catch { await sleep(250); }
    }
    if (!ver) throw new Error('Chrome no arrancó');
    for (const toma of TOMAS) {
      const t = await (await fetch(`http://127.0.0.1:${DEBUG}/json/new?about:blank`, { method: 'PUT' })).json();
      const cdp = await conectar(t.webSocketDebuggerUrl);
      await cdp('Emulation.setDeviceMetricsOverride', PANTALLA);
      await cdp('Page.enable');
      await cdp('Page.navigate', { url: BASE + '/' + (toma.url || '') });
      for (const [tipo, a, b] of toma.pasos) {
        if (tipo === 'wait') await sleep(a);
        else if (tipo === 'click') {
          const r = await cdp('Runtime.evaluate', { expression: `(() => { const e = document.querySelector(${JSON.stringify(a)}); if (!e) return false; e.click(); return true; })()`, returnByValue: true });
          if (!r.result.value) throw new Error('No encontré para tocar: ' + a);
        } else if (tipo === 'js') await cdp('Runtime.evaluate', { expression: a, awaitPromise: true });
        else if (tipo === 'post') {
          await fetch(BASE + a, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) });
        } else if (tipo === 'rect') {
          const r = await cdp('Runtime.evaluate', {
            expression: `(() => { const e = document.querySelector(${JSON.stringify(b)}); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()`,
            returnByValue: true });
          if (!r.result.value) throw new Error('No encontré: ' + b);
          rects[a] = r.result.value.map((v) => Math.round(v * PANTALLA.deviceScaleFactor));
        } else if (tipo === 'shot') {
          const s = await cdp('Page.captureScreenshot', { format: 'png' });
          writeFileSync(join(OUT, a), Buffer.from(s.data, 'base64'));
          console.log('ok', a);
        } else throw new Error('Paso desconocido: ' + tipo);
      }
      await fetch(`http://127.0.0.1:${DEBUG}/json/close/${t.id}`);
      cdp.close();
    }
    writeFileSync(rectsPath, JSON.stringify(rects, null, 1));
  } finally {
    chrome.kill();
  }
}

function conectar(url) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(url);
    let id = 0;
    const espera = new Map();
    ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.id && espera.has(m.id)) {
        const { ok, ko } = espera.get(m.id);
        espera.delete(m.id);
        m.error ? ko(new Error(m.error.message)) : ok(m.result);
      }
    };
    ws.onerror = reject;
    ws.onopen = () => {
      const cdp = (method, params = {}) => new Promise((ok, ko) => {
        const n = ++id;
        espera.set(n, { ok, ko });
        ws.send(JSON.stringify({ id: n, method, params }));
      });
      cdp.close = () => ws.close();
      resolve(cdp);
    };
  });
}

main().catch((e) => { console.error(e); process.exit(1); });
