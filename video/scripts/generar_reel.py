# -*- coding: utf-8 -*-
"""Arma un reel de ReDeck (proyecto HyperFrames) a partir de un guion con voz.

    python generar_reel.py ../reels/ram.json

El guion (JSON) dice qué frase va con qué captura, a qué widget va la cámara y dónde toca el dedo.
La voz es el reloj: cada momento empieza cuando arranca su frase y cada toque cae en una palabra
(tiempos sacados de la transcripción de la voz, `npx hyperframes transcribe ... --engine parakeet`).

Lo que escribe es HTML común de HyperFrames: se puede seguir editando a mano o en la app de HyperFrames.
Rutas del JSON: relativas a la carpeta video/.
"""
import json
import os
import re
import shutil
import subprocess
import sys

VIDEO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX_SKILL = os.path.expanduser('~/.claude/skills/media-use/audio/assets/sfx')
ACCENT = '#ff6b3d'

# Geometría (ver compositions/demo.html): ventana de cámara 1080×520 en y=630; la pantalla del celu
# arranca en (60, 44) dentro de la ventana y mide 960×432; las capturas miden 2400 px de ancho.
STAGE_TOP, STAGE_W, STAGE_H = 630, 1080, 520
SCR_X, SCR_Y, F = 60, 44, 960 / 2400
OX, OY = 540, 260                        # origen de la cámara (centro de la ventana)
PH_L, PH_R, PH_T, PH_B = 39, 1041, 23, 497  # bordes del celu dentro de la ventana


def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;'))


def palabras(frase):
    return [w for w in re.split(r'\s+', frase.strip()) if re.search(r'\w', w)]


def cam_para(rect, zmax=2.6):
    if rect is None:
        return {'scale': 1, 'x': 0, 'y': 0}
    x, y, w, h = rect
    s = min(zmax, 0.86 * STAGE_W / (w * F), 0.80 * STAGE_H / (h * F))
    s = max(1.0, s)
    px, py = SCR_X + (x + w / 2) * F, SCR_Y + (y + h / 2) * F
    cx, cy = -s * (px - OX), -s * (py - OY)
    # que el celu siga llenando la ventana (sin bordes vacíos)
    if s * (PH_R - PH_L) >= STAGE_W:
        cx = min(cx, -OX + s * (OX - PH_L))
        cx = max(cx, (STAGE_W - OX) - s * (PH_R - OX))
    else:
        cx = 0
    if s * (PH_B - PH_T) >= STAGE_H:
        cy = min(cy, -OY + s * (OY - PH_T))
        cy = max(cy, (STAGE_H - OY) - s * (PH_B - OY))
    else:
        cy = 0
    return {'scale': round(s, 3), 'x': round(cx, 1), 'y': round(cy, 1)}


def en_pantalla(rect, cam):
    """Dónde se ve el centro de un rectángulo de la captura, con la cámara en ese estado (coords de la ventana)."""
    x, y, w, h = rect
    px, py = SCR_X + (x + w / 2) * F, SCR_Y + (y + h / 2) * F
    return (round(OX + cam['x'] + cam['scale'] * (px - OX), 1), round(OY + cam['y'] + cam['scale'] * (py - OY), 1))


def js_obj(d):
    return '{ scale: %s, x: %s, y: %s }' % (d['scale'], d['x'], d['y'])


def titulo_html(lineas, bid):
    n = max(len(l.replace('*', '')) for l in lineas)
    size = min(100, int(860 / (n * 0.8)))
    out = []
    for l in lineas:
        ws = []
        for w in l.split(' '):
            ac = w.startswith('*') or w.endswith('*') or ('*' in w)
            ws.append('<span class="w%s">%s</span>' % (' ac' if ac else '', esc(w.replace('*', ''))))
        out.append('<span class="l" style="font-size:%dpx">%s</span>' % (size, ' '.join(ws)))
    return '<div id="%s-in">%s</div>' % (bid, ''.join(out))


def main(spec_path):
    spec = json.load(open(spec_path, encoding='utf-8'))
    rid = spec['id']
    out = os.path.join(VIDEO, rid)
    caps = os.path.join(VIDEO, spec['capturas'])
    rects = json.load(open(os.path.join(caps, 'rects.json'), encoding='utf-8'))
    tx = json.load(open(os.path.join(VIDEO, spec['transcripcion']), encoding='utf-8'))
    frases = spec['frases']
    beats = spec['beats']
    assert len(beats) == len(frases) - 1, 'un momento por frase, salvo la última (el cierre)'

    # --- tiempos de cada palabra, con el texto del guion (la transcripción solo da los tiempos)
    total = sum(len(palabras(f)) for f in frases)
    if total != len(tx):
        sys.exit('La transcripción tiene %d palabras y el guion %d: revisá el texto' % (len(tx), total))
    pw, k = [], 0
    for f in frases:
        ws = palabras(f)
        pw.append([{'w': w, 'start': tx[k + i]['start'], 'end': tx[k + i]['end']} for i, w in enumerate(ws)])
        k += len(ws)

    def t_palabra(i, j):
        return pw[i][j]['start']

    starts = [0.0] + [round(max(0, pw[i][0]['start'] - 0.12), 3) for i in range(1, len(frases))]
    cierre_t = starts[-1]
    fin_voz = pw[-1][-1]['end']
    cierre_dur = round(max(3.0, fin_voz - cierre_t + 2.0), 2)
    dur = round(cierre_t + cierre_dur, 2)
    vis_dur = round(cierre_t + 0.6, 2)

    # --- carpeta del proyecto
    os.makedirs(os.path.join(out, 'compositions'), exist_ok=True)
    os.makedirs(os.path.join(out, 'assets', 'capturas'), exist_ok=True)
    os.makedirs(os.path.join(out, 'assets', 'sfx'), exist_ok=True)
    usadas = []
    for b in beats:
        for p in [b['pantalla']] + [t['pantalla'] for t in b.get('toques', []) if t.get('pantalla')]:
            if p not in usadas:
                usadas.append(p)
    for p in usadas:
        shutil.copy(os.path.join(caps, p), os.path.join(out, 'assets', 'capturas', p))
    shutil.copy(os.path.join(VIDEO, '..', 'docs', 'icono.png'), os.path.join(out, 'assets', 'icono.png'))
    shutil.copy(os.path.join(VIDEO, spec['voz']), os.path.join(out, 'assets', 'voz.mp3'))
    for s in ('click-soft', 'click', 'whoosh', 'whoosh-short', 'whoosh-cinematic', 'pop', 'impact-bass-1'):
        src = os.path.join(SFX_SKILL, s + '.mp3')
        if os.path.exists(src):
            shutil.copy(src, os.path.join(out, 'assets', 'sfx', s + '.mp3'))

    def R(name):
        return rects[name] if isinstance(name, str) else name

    # --- cámara, pantallas y toques en el tiempo
    tl = []           # líneas de GSAP de la escena demo
    sfx = []          # (archivo, t, volumen)
    img_id = {p: 'd-img%d' % i for i, p in enumerate(usadas)}
    actual = beats[0]['pantalla']
    b0 = beats[0]
    cam = cam_para(R(b0['cam_inicio']), b0.get('zoom', 2.6)) if b0.get('cam_inicio') else cam_para(
        None if b0['cam'] == 'full' else R(b0['cam']), b0.get('zoom', 2.6))
    tl.append('tl.fromTo(cam, %s, { ...%s, duration: 0.01 }, 0);' % (js_obj(cam), js_obj(cam)))
    whooshes = ['whoosh', 'whoosh-short', 'whoosh-cinematic']
    nw = [0]
    taps = []

    def mover(nuevo, t, d=0.5, ease='power2.inOut'):
        nonlocal cam
        if nuevo == cam:
            return
        tl.append('tl.fromTo(cam, %s, { ...%s, duration: %s, ease: "%s", immediateRender: false }, %.3f);'
                  % (js_obj(cam), js_obj(nuevo), d, ease, t))
        big = abs(nuevo['scale'] - cam['scale']) > 0.25 or abs(nuevo['x'] - cam['x']) + abs(nuevo['y'] - cam['y']) > 250
        if big:
            f = whooshes[nw[0] % 3]
            nw[0] += 1
            sfx.append((f, max(0, t - 0.05), 0.5 if f != 'whoosh-cinematic' else 0.4, 0.6 if f != 'whoosh-cinematic' else 1.0))
        cam = nuevo

    def cambiar(p, t, d):
        nonlocal actual
        if p == actual:
            return
        tl.append('tl.fromTo("#%s", { opacity: 0 }, { opacity: 1, duration: %s, immediateRender: false }, %.3f);' % (img_id[p], d, t))
        tl.append('tl.fromTo("#%s", { opacity: 1 }, { opacity: 0, duration: %s, immediateRender: false }, %.3f);' % (img_id[actual], d, t + 0.01))
        actual = p

    for i, b in enumerate(beats):
        t0 = starts[i]
        if i > 0:
            if b['pantalla'] != actual:
                cambiar(b['pantalla'], t0, 0.16)
                if b.get('cam') is None or cam_para(None if b['cam'] == 'full' else R(b['cam']), b.get('zoom', 2.6)) == cam:
                    sfx.append(('whoosh-short', max(0, t0 - 0.05), 0.4, 0.6))
            mover(cam_para(None if b['cam'] == 'full' else R(b['cam']), b.get('zoom', 2.6)), t0)
        elif b.get('cam_inicio'):
            j = b.get('cam_en', 2)
            mover(cam_para(None if b['cam'] == 'full' else R(b['cam']), b.get('zoom', 2.6)), t_palabra(0, j) - 0.1, 1.0)
        eventos = [(t_palabra(i, tq['en']), 1, tq) for tq in b.get('toques', [])]
        if b.get('cam2'):
            eventos.append((t_palabra(i, b['cam2']['en']) - 0.1, 0, b['cam2']))
        for t, tipo, tq in sorted(eventos, key=lambda e: (e[0], e[1])):
            if tipo == 0:
                mover(cam_para(None if tq['a'] == 'full' else R(tq['a']), tq.get('zoom', 2.6)), t, 0.55)
                continue
            sx, sy = en_pantalla(R(tq['rect']), cam)
            taps.append((t - 0.12, sx, sy))
            sfx.append(('click-soft', max(0, t - 0.1), 0.9, 0.36))
            if tq.get('pantalla'):
                if tq.get('iris'):
                    rx, ry, rw, rh = R(tq['rect'])
                    ix, iy = round((rx + rw / 2) * F), round((ry + rh / 2) * F)
                    pid = img_id[tq['pantalla']]
                    tl.append('tl.fromTo("#%s", { opacity: 1, clipPath: "circle(0px at %dpx %dpx)" }, { opacity: 1, clipPath: "circle(1100px at %dpx %dpx)", duration: 0.3, ease: "power3.in", immediateRender: false }, %.3f);'
                              % (pid, ix, iy, ix, iy, t))
                    tl.append('tl.fromTo("#%s", { opacity: 1 }, { opacity: 0, duration: 0.01, immediateRender: false }, %.3f);' % (img_id[actual], t + 0.31))
                    actual = tq['pantalla']
                else:
                    cambiar(tq['pantalla'], t, 0.01)
    for (t, x, y) in taps:
        tl.append('tap(%.3f, %s, %s);' % (t, x, y))
    tl.append('tl.fromTo("#d-stage", { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(10px)", duration: 0.3, ease: "power2.in", immediateRender: false }, %.3f);' % (cierre_t + 0.1))

    imgs = '\n'.join('            <img id="%s" src="assets/capturas/%s" alt="Captura del panel" />' % (img_id[p], p) for p in usadas)
    ocultas = ', '.join('#' + img_id[p] for p in usadas if p != beats[0]['pantalla'])
    demo = DEMO.replace('%IMGS%', imgs).replace('%OCULTAS%', ocultas or '#nada').replace('%TL%', '\n    '.join(tl))
    open(os.path.join(out, 'compositions', 'demo.html'), 'w', encoding='utf-8').write(demo)

    # --- títulos: uno por momento, arriba del celu
    estilos = ['blur', 'gris', 'linea']
    tt, tts = [], []
    for i, b in enumerate(beats):
        bid = 't%d' % i
        t0, t1 = starts[i], (starts[i + 1] if i + 1 < len(starts) else cierre_t)
        tt.append('    <div id="%s" class="tt clip" data-start="%.3f" data-duration="%.3f">%s</div>'
                  % (bid, t0, round(t1 - t0 + (0.3 if i == len(beats) - 1 else 0), 3), titulo_html(b['titulo'], bid)))
        if i == 0:
            tts.append('tl.set("#%s-in", { opacity: 1, filter: "blur(0px)" }, 0);' % bid)
        else:
            e = estilos[(i - 1) % 3]
            if e == 'blur':
                tts.append('tl.fromTo("#%s .w", { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.14, stagger: 0.08, ease: "power2.out" }, %.3f);' % (bid, t0 + 0.02))
            elif e == 'gris':
                tts.append('tl.fromTo("#%s .w", { opacity: 0.18 }, { opacity: 1, duration: 0.1, stagger: 0.09, ease: "none" }, %.3f);' % (bid, t0 + 0.02))
            else:
                tts.append('tl.fromTo("#%s-in", { opacity: 0, filter: "blur(10px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power2.out" }, %.3f);' % (bid, t0 + 0.04))
        tts.append('tl.fromTo("#%s-in", { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(8px)", duration: 0.16, ease: "power2.in", immediateRender: false }, %.3f);'
                   % (bid, t1 - 0.18 + (0.3 if i == len(beats) - 1 else 0)))
    tit = TITULOS.replace('%TT%', '\n'.join(tt)).replace('%TL%', '\n    '.join(tts))
    open(os.path.join(out, 'compositions', 'titulos.html'), 'w', encoding='utf-8').write(tit)

    # --- subtítulos: lo que dice la voz, de a 2–3 palabras, la palabra que suena en naranja
    grupos = []
    for i in range(len(frases) - 1):
        ws, g = pw[i], []
        for w in ws:
            g.append(w)
            txt = ' '.join(x['w'] for x in g)
            if len(g) >= 3 or len(txt) >= 16 or re.search(r'[.,?!:]$', w['w']):
                grupos.append(g)
                g = []
        if g:
            grupos.append(g)
    sb, sbt = [], []
    for n, g in enumerate(grupos):
        t0 = g[0]['start']
        t1 = grupos[n + 1][0]['start'] if n + 1 < len(grupos) else cierre_t
        t1 = min(t1, g[-1]['end'] + 0.6)
        words = ' '.join('<span class="sw" id="s%d-%d">%s</span>' % (n, j, esc(w['w'])) for j, w in enumerate(g))
        sb.append('    <div id="s%d" class="sub clip" data-start="%.3f" data-duration="%.3f"><span class="sp">%s</span></div>' % (n, t0, max(0.2, t1 - t0), words))
        for j, w in enumerate(g):
            sbt.append('tl.fromTo("#s%d-%d", { color: "#f4f4f4" }, { color: "%s", duration: 0.04, immediateRender: false }, %.3f);' % (n, j, ACCENT, w['start']))
            if j < len(g) - 1:
                sbt.append('tl.fromTo("#s%d-%d", { color: "%s" }, { color: "#f4f4f4", duration: 0.04, immediateRender: false }, %.3f);' % (n, j, ACCENT, g[j + 1]['start']))
    subs = SUBS.replace('%SB%', '\n'.join(sb)).replace('%TL%', '\n    '.join(sbt))
    open(os.path.join(out, 'compositions', 'subs.html'), 'w', encoding='utf-8').write(subs)

    # --- cierre
    ci = spec.get('cierre', {})
    cierre = CIERRE.replace('%TAG%', esc(ci.get('tag', 'Tu celu viejo, panel de tu compu'))).replace('%CTA%', esc(ci.get('cta', 'LINK EN LA BIO')))
    open(os.path.join(out, 'compositions', 'cierre.html'), 'w', encoding='utf-8').write(cierre)
    sfx.append(('impact-bass-1', cierre_t + 0.16, 0.8, 2.1))
    sfx.append(('pop', cierre_t + 1.68, 0.55, 0.7))

    # --- raíz
    auds = ['      <audio id="voz" class="clip" src="assets/voz.mp3" data-start="0" data-duration="%.3f" data-volume="1" data-track-index="9"></audio>' % (fin_voz + 0.3)]
    for n, (f, t, v, d) in enumerate(sorted(sfx, key=lambda x: x[1])):
        if t + d > dur:
            d = round(dur - t, 3)
        auds.append('      <audio id="sfx%d" class="clip" src="assets/sfx/%s.mp3" data-start="%.3f" data-duration="%s" data-volume="%s" data-track-index="%d"></audio>'
                    % (n, f, t, d, v, 10 + n % 4))
    index = (INDEX.replace('%DUR%', str(dur)).replace('%VIS%', str(vis_dur)).replace('%CT%', '%.3f' % cierre_t)
             .replace('%CD%', str(cierre_dur)).replace('%AUD%', '\n'.join(auds)))
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(index)
    for f in ('package.json', 'hyperframes.json', 'meta.json'):
        src = os.path.join(VIDEO, 'reel-tablero', f)
        if os.path.exists(src) and not os.path.exists(os.path.join(out, f)):
            txt = open(src, encoding='utf-8').read().replace('reel-tablero', rid)
            open(os.path.join(out, f), 'w', encoding='utf-8').write(txt)
    print('%s: %.1f s, %d momentos, %d subtítulos, %d capturas' % (rid, dur, len(beats), len(grupos), len(usadas)))


DEMO = r'''<template>
  <style>
    #root { position: absolute; inset: 0; }
    /* Ventana de la cámara: lo que se agranda queda recortado acá, nunca tapa los títulos. */
    #d-stage { position: absolute; left: 0; top: 630px; width: 1080px; height: 520px; overflow: hidden; }
    #d-cam { position: absolute; inset: 0; transform-origin: 540px 260px; }
    /* El celu en horizontal; la pantalla es la captura real del panel (2400×1079). */
    #d-phone { position: absolute; left: 39px; top: 23px; width: 1002px; height: 474px; border-radius: 46px;
      background: #0b0b0b; border: 3px solid #2c2c2c; box-shadow: 0 30px 90px rgba(255, 107, 61, 0.16), inset 0 0 0 2px #151515; }
    #d-screen { position: absolute; left: 18px; top: 18px; width: 960px; height: 432px; border-radius: 24px; overflow: hidden; background: #000; }
    #d-screen img { position: absolute; left: 0; top: 0; width: 960px; height: 432px; }
    %OCULTAS% { opacity: 0; }
    /* El toque del dedo (como "mostrar toques" de Android) */
    #d-tap { position: absolute; left: -36px; top: -36px; width: 72px; height: 72px; border-radius: 50%;
      background: rgba(255, 255, 255, 0.32); border: 3px solid rgba(255, 255, 255, 0.85); opacity: 0; }
  </style>
  <div id="root" data-composition-id="demo" data-width="1080" data-height="1920" data-motion-blur="on">
    <div id="d-stage" data-layout-allow-overflow>
      <div id="d-cam">
        <div id="d-phone">
          <div id="d-screen">
%IMGS%
          </div>
        </div>
      </div>
      <div id="d-tap"></div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    const cam = "#d-cam";
    function tap(t, x, y) {
      tl.fromTo("#d-tap", { x, y, scale: 0.6, opacity: 0 }, { x, y, scale: 1, opacity: 1, duration: 0.1, ease: "power2.out", immediateRender: false }, t);
      tl.to("#d-tap", { opacity: 0, scale: 1.15, duration: 0.22, ease: "power2.in" }, t + 0.3);
    }
    %TL%
    window.__timelines["demo"] = tl;
  </script>
</template>
'''

TITULOS = r'''<template>
  <style>
    #root { position: absolute; inset: 0; }
    /* Títulos arriba del celu (zona segura: debajo de 245 px) */
    .tt { position: absolute; left: 0; top: 245px; width: 1080px; height: 370px; display: flex; flex-direction: column;
      align-items: center; justify-content: center; text-align: center; font-family: "Archivo Black", sans-serif;
      color: #f4f4f4; line-height: 1.04; letter-spacing: -0.01em; }
    .tt .l { display: block; white-space: nowrap; }
    .tt .w { display: inline-block; }
    .tt .ac { color: var(--accent, #ff6b3d); }
  </style>
  <div id="root" data-composition-id="titulos" data-width="1080" data-height="1920">
%TT%
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    %TL%
    window.__timelines["titulos"] = tl;
  </script>
</template>
'''

SUBS = r'''<template>
  <style>
    #root { position: absolute; inset: 0; }
    /* Subtítulos de la voz, debajo del celu (zona segura: arriba de 1330 px) */
    .sub { position: absolute; left: 0; top: 1176px; width: 1080px; display: flex; justify-content: center; }
    .sp { display: inline-block; padding: 10px 26px 14px; border-radius: 22px; background: rgba(12, 12, 12, 0.92);
      border: 2px solid #262626; font-family: "Inter", sans-serif; font-weight: 900; font-size: 50px; color: #f4f4f4; white-space: nowrap; }
    .sw { display: inline-block; }
  </style>
  <div id="root" data-composition-id="subs" data-width="1080" data-height="1920">
%SB%
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    %TL%
    window.__timelines["subs"] = tl;
  </script>
</template>
'''

CIERRE = r'''<template>
  <style>
    #root { position: absolute; inset: 0; }
    #c-ground { position: absolute; inset: 0; background: radial-gradient(ellipse 70% 35% at 50% 36%, rgba(255, 107, 61, 0.22), transparent 70%), #050505; }
    #c-icon { position: absolute; left: 420px; top: 400px; width: 240px; height: 240px; border-radius: 54px; }
    #c-word { position: absolute; left: 0; top: 680px; width: 1080px; text-align: center; font-family: "Archivo Black", sans-serif;
      font-size: 128px; line-height: 1; color: #f4f4f4; letter-spacing: -0.02em; }
    #c-word .k { display: inline-block; }
    #c-word .ac { color: var(--accent, #ff6b3d); }
    #c-tag { position: absolute; left: 0; top: 870px; width: 1080px; text-align: center; font-family: "Inter", sans-serif;
      font-weight: 700; font-size: 40px; color: #d8d8d8; }
    #c-facts { position: absolute; left: 0; top: 960px; width: 1080px; display: flex; justify-content: center; gap: 16px; }
    .f { font-family: "Inter", sans-serif; font-weight: 800; font-size: 36px; padding: 10px 24px 12px; border-radius: 30px;
      border: 2px solid #333; color: #f4f4f4; background: #121212; }
    .f.hot { background: var(--accent, #ff6b3d); border-color: var(--accent, #ff6b3d); color: #000; }
    #c-cta { position: absolute; left: 240px; top: 1100px; width: 600px; height: 130px; border-radius: 65px; background: var(--accent, #ff6b3d);
      display: flex; align-items: center; justify-content: center; font-family: "Archivo Black", sans-serif; font-size: 52px; color: #000;
      box-shadow: 0 20px 60px rgba(255, 107, 61, 0.35); }
  </style>
  <div id="root" data-composition-id="cierre" data-width="1080" data-height="1920">
    <div id="c-ground"></div>
    <img id="c-icon" src="assets/icono.png" alt="Ícono de ReDeck" />
    <div id="c-word"><span class="k">R</span><span class="k">e</span><span class="k ac">D</span><span class="k ac">e</span><span class="k ac">c</span><span class="k ac">k</span></div>
    <div id="c-tag">%TAG%</div>
    <div id="c-facts"><span class="f hot">GRATIS</span><span class="f">Android 5+</span><span class="f">Código abierto</span></div>
    <div id="c-cta" data-var-text="cta">%CTA%</div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    tl.fromTo("#c-ground", { opacity: 0 }, { opacity: 1, duration: 0.22, ease: "power2.out" }, 0);
    tl.fromTo("#c-icon", { opacity: 0, scale: 1.9, filter: "blur(12px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.2, ease: "power3.in" }, 0);
    tl.to("#c-icon", { keyframes: [{ scale: 0.94, duration: 0.07 }, { scale: 1, duration: 0.25, ease: "back.out(2)" }] }, 0.2);
    tl.fromTo("#c-word .k", { opacity: 0.25, filter: "blur(4px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.12, stagger: 0.07, ease: "power2.out" }, 0.38);
    tl.fromTo("#c-tag", { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power2.out" }, 0.95);
    tl.fromTo("#c-facts .f", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.25, stagger: 0.07, ease: "expo.out" }, 1.2);
    tl.fromTo("#c-cta", { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.35, ease: "back.out(1.5)" }, 1.7);
    window.__timelines["cierre"] = tl;
  </script>
</template>
'''

INDEX = r'''<!doctype html>
<html lang="es" data-resolution="portrait"
  data-composition-variables='[{"id":"cta","type":"string","label":"Llamada a la acción","default":"LINK EN LA BIO"},{"id":"accent","type":"color","label":"Color de acento","default":"#ff6b3d"}]'>
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      :root { --ground: #050505; --accent: #ff6b3d; }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: var(--ground); }
      #root { width: 100%; height: 100%; position: relative; font-family: "Inter", sans-serif; }
      #bg { position: absolute; inset: 0; background:
        radial-gradient(ellipse 70% 30% at 50% 47%, rgba(255, 107, 61, 0.16), transparent 70%),
        radial-gradient(ellipse 90% 60% at 50% 105%, rgba(255, 107, 61, 0.08), transparent 70%), var(--ground); }
    </style>
  </head>
  <body>
    <!-- Hecho con video/scripts/generar_reel.py. La voz es el reloj: cada momento arranca con su frase. -->
    <div id="root" data-composition-id="main" data-start="0" data-duration="%DUR%" data-width="1080" data-height="1920">
      <div id="bg"></div>
      <div id="demo" data-composition-id="demo" data-composition-src="compositions/demo.html" data-start="0" data-duration="%VIS%"
        data-track-index="1" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index: 2"></div>
      <div id="titulos" data-composition-id="titulos" data-composition-src="compositions/titulos.html" data-start="0" data-duration="%VIS%"
        data-track-index="2" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index: 3"></div>
      <div id="subs" data-composition-id="subs" data-composition-src="compositions/subs.html" data-start="0" data-duration="%VIS%"
        data-track-index="3" data-track-kind="captions" data-width="1080" data-height="1920" style="z-index: 4"></div>
      <div id="cierre" data-composition-id="cierre" data-composition-src="compositions/cierre.html" data-start="%CT%" data-duration="%CD%"
        data-track-index="4" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index: 5"></div>
      <!-- Voz (ElevenLabs) y efectos con causa en pantalla. La música en tendencia se suma en la app. -->
%AUD%
    </div>
    <script>
      window.__timelines = window.__timelines || {};
      window.__timelines["main"] = gsap.timeline({ paused: true });
    </script>
  </body>
</html>
'''

if __name__ == '__main__':
    main(sys.argv[1])
