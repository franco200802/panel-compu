# Versión 4: la app entera en horizontal dentro de un marco de celu, con zooms a lo importante,
# la compu arriba cuando hay un efecto que mostrar, y el cierre sin precio ("menos de 1/10 de un Stream Deck").
import os, subprocess, math
from PIL import Image, ImageDraw, ImageFont

B = os.environ.get('PROMO_DIR') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # carpeta de trabajo: raw/, voz/, tmp4/
RAW, VOZ, TMP = os.path.join(B, 'raw'), os.path.join(B, 'voz'), os.path.join(B, 'tmp4')
SFX = os.path.expanduser(r'~\.claude\skills\media-use\audio\assets\sfx')
os.makedirs(TMP, exist_ok=True)
P7 = os.path.join(RAW, 'phone_take7_cfr.mp4')
P6, PC6 = os.path.join(RAW, 'phone_take6_cfr.mp4'), os.path.join(RAW, 'pc_take6.mp4')
P4 = os.path.join(RAW, 'phone_take4_cfr.mp4')
W, H, FPS = 1080, 1920, 30
AC = (255, 107, 61)
XF = 0.16
F_CAP = r'C:\Windows\Fonts\seguibl.ttf'
SW, SH = 1020, 460            # pantalla del celu dentro del marco
BEZ = 26                      # borde del marco

# toma: (duración, transición, celu (archivo, desde, velocidad), zoom (Z, cx, cy, modo), compu (desde, recorte) o None)
# modo: 'in' = entra al detalle; 'out' = arranca en el detalle y se abre; 'hold' = quieto en el detalle
SHOTS = [
    (1.95, None, (P7, 1.6, 1.0), (1.45, 0.32, 0.45, 'out'), None),                 # gancho: música sonando
    (0.50, 'slideleft', (P7, 7.5, 1.0), (1.0, 0.5, 0.5, 'in'), None),              # inicio
    (0.50, 'slideup', (P7, 17.2, 1.0), (1.0, 0.5, 0.5, 'in'), None),               # compu
    (0.50, 'slideleft', (P7, 20.0, 1.0), (1.0, 0.5, 0.5, 'in'), None),             # atajos
    (0.55, 'slideup', (P7, 22.8, 1.0), (1.0, 0.5, 0.5, 'in'), None),               # sistema
    (0.70, 'zoomin', (P7, 28.9, 1.0), (1.55, 0.3, 0.42, 'in'), None),              # música: tapa y canción
    (1.55, 'slideright', (P7, 3.0, 1.0), (1.75, 0.84, 0.42, 'in'), None),          # volumen por programa
    (1.30, 'slideup', (P6, 15.3, 1.0), (1.0, 0.5, 0.5, 'in'), (15.4, (180, 120, 1000, 420))),   # pantalla en vivo
    (2.35, 'wipeleft', (P6, 18.5, 1.25), (1.0, 0.5, 0.5, 'in'), (18.5, (180, 120, 1000, 420))),  # escribir
    (1.15, 'zoomin', (P6, 25.55, 1.0), (1.0, 0.5, 0.5, 'in'), (25.6, (0, 0, 1366, 520))),        # abrir Claude
    (1.25, 'slideleft', (P6, 42.6, 1.25), (1.0, 0.5, 0.5, 'in'), (46.3, (0, 40, 1100, 400))),    # pedido
    (1.30, 'slideup', (P6, 48.9, 1.3), (1.0, 0.5, 0.5, 'in'), (48.9, (0, 40, 1100, 400))),       # lo hace
    (1.10, 'zoomin', (P4, 30.2, 1.0), (1.35, 0.78, 0.25, 'in'), None),             # permitir
    (7.00, 'zoomin', (P7, 28.0, 1.0), (1.0, 0.5, 0.5, 'in'), 'cta'),
]
TOTAL = round(sum(s[0] for s in SHOTS), 3)


def run(cmd):
    subprocess.run(cmd, check=True)


def even(x):
    return int(round(x / 2)) * 2


def bezel_png(path, w, h):
    im = Image.new('RGBA', (w + 2 * BEZ, h + 2 * BEZ), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 58, fill=(22, 22, 22, 255), outline=(70, 70, 70, 255), width=3)
    d.rounded_rectangle((BEZ - 4, BEZ - 4, BEZ + w + 3, BEZ + h + 3), 26, fill=(0, 0, 0, 255))
    d.ellipse((10, im.height // 2 - 7, 24, im.height // 2 + 7), fill=(45, 45, 45, 255))   # cámara
    im.save(path)


BEZEL = os.path.join(TMP, 'bezel.png')
bezel_png(BEZEL, SW, SH)


def zoom_filters(Z, cx, cy, mode):
    """Zoom animado con zoompan (sobre la imagen original del celu, 2400x1080)."""
    if Z <= 1.0:
        Z, cx, cy, mode = 1.04, 0.5, 0.5, 'in'
    if mode == 'out':
        z = '%.3f-%.3f*min(it/0.55\,1)' % (Z, Z - 1)
    else:
        z = '1+%.3f*min(it/0.35\,1)' % (Z - 1)
    return ("zoompan=z='%s':x='max(0\,min(iw-iw/zoom\,%.3f*iw-iw/zoom/2))':y='max(0\,min(ih-ih/zoom\,%.3f*ih-ih/zoom/2))'"
            ":d=1:s=%dx%d:fps=30" % (z, cx, cy, SW, SH))


def shot_clip(i, s):
    D, _, (pfile, pa, sp), (Z, cx, cy, mode), pc = s
    L = D + (XF if i < len(SHOTS) - 1 else 0) + 0.05
    out = os.path.join(TMP, 'shot%02d.mp4' % i)
    src_len = L * sp
    pa -= 0.15 if pfile == P6 else 0.0
    inputs = ['-i', pfile, '-i', BEZEL]
    f = ['[0:v]trim=%.3f:%.3f,setpts=(PTS-STARTPTS)/%.3f,fps=30,format=yuv420p,split[ps][pbg]' % (pa, pa + src_len, sp),
         '[pbg]scale=-2:1920,crop=1080:1920,boxblur=40:4,eq=brightness=-0.36:saturation=0.85[bg]']
    if pc == 'cta':
        f.append('[bg]eq=brightness=-0.08[out];[ps]nullsink;[1:v]nullsink')
    else:
        f.append('[ps]%s[scr]' % zoom_filters(Z, cx, cy, mode))
        if pc:
            pt, (x, y, w, h) = pc
            ph_ = min(330, even(1000 * h / w))
            pw_ = even(ph_ * w / h)
            inputs += ['-i', PC6]
            f.append('[2:v]trim=%.3f:%.3f,setpts=(PTS-STARTPTS)/%.3f,fps=30,crop=%d:%d:%d:%d,scale=%d:%d,format=yuv420p[pcv]'
                     % (pt, pt + src_len, sp, w, h, x, y, pw_, ph_))
            top = 420
            f.append('[bg][pcv]overlay=%d:%d[b1]' % ((W - pw_) // 2, top))
            fy = top + ph_ + 40
            f.append('[b1][1:v]overlay=%d:%d[b2];[b2][scr]overlay=%d:%d,format=yuv420p[out]'
                     % ((W - SW - 2 * BEZ) // 2, fy, (W - SW) // 2, fy + BEZ))
        else:
            fy = 760 - (SH + 2 * BEZ) // 2 + 40
            f.append('[bg][1:v]overlay=%d:%d[b2];[b2][scr]overlay=%d:%d,format=yuv420p[out]'
                     % ((W - SW - 2 * BEZ) // 2, fy, (W - SW) // 2, fy + BEZ))
    run(['ffmpeg', '-loglevel', 'error', '-y'] + inputs + ['-filter_complex', ';'.join(f), '-map', '[out]',
         '-t', '%.3f' % L, '-c:v', 'libx264', '-preset', 'fast', '-crf', '16', '-r', '30', out])
    return out


clips = [shot_clip(i, s) for i, s in enumerate(SHOTS)]
ins, fc, prev, acc = [], [], '0:v', 0.0
for p in clips:
    ins += ['-i', p]
for i in range(1, len(clips)):
    acc += SHOTS[i - 1][0]
    fc.append('[%s][%d:v]xfade=transition=%s:duration=%.3f:offset=%.3f[x%d]' % (prev, i, SHOTS[i][1], XF, acc - XF / 2, i))
    prev = 'x%d' % i
base = os.path.join(TMP, 'base.mp4')
run(['ffmpeg', '-loglevel', 'error', '-y'] + ins + ['-filter_complex', ';'.join(fc), '-map', '[%s]' % prev,
     '-t', '%.3f' % TOTAL, '-c:v', 'libx264', '-preset', 'fast', '-crf', '16', '-r', '30', base])

# ---------- subtítulos y cierre
CTA0 = TOTAL - SHOTS[-1][0]
CAPS = [
    (0.0, 0.92, '¡NO COMPRES', [], 120),
    (0.92, 1.95, 'UN STREAM DECK!', ['STREAM', 'DECK!'], 110),
    (2.0, 2.95, 'TU CELU VIEJO', ['VIEJO'], 100),
    (2.95, 4.0, 'HACE TODO ESTO', ['TODO'], 100),
    (4.05, 4.75, 'MÚSICA', ['MÚSICA'], 110),
    (4.75, 6.3, 'VOLUMEN DE CADA APP', ['VOLUMEN'], 92),
    (6.3, 7.6, 'PANTALLA EN VIVO', ['EN', 'VIVO'], 96),
    (7.65, 8.75, '¡Y ESCRIBÍS EN LA COMPU', ['COMPU'], 84),
    (8.75, 9.95, 'DESDE EL CELU!', ['CELU!'], 100),
    (10.0, 11.15, 'ABRÍS CLAUDE CODE', ['CLAUDE', 'CODE'], 96),
    (11.15, 12.4, 'LE PEDÍS ALGO…', ['PEDÍS'], 100),
    (12.4, 13.7, '¡Y LO HACE!', ['HACE!'], 120),
    (13.7, CTA0, 'APROBÁS PERMISOS', ['PERMISOS'], 96),
]
CAP_Y = 270
VOICE = [('01', 0.05), ('02', 2.0), ('03', 4.05), ('04', 7.65), ('05', 10.05), ('07', CTA0 + 0.15)]
font_cache = {}


def font(sz):
    if sz not in font_cache:
        font_cache[sz] = ImageFont.truetype(F_CAP, sz)
    return font_cache[sz]


def text_img(text, hl, sz, maxw=980):
    f = font(sz)
    d0 = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
    sp = d0.textlength(' ', font=f)
    lines, cur = [], []
    for wd in text.split(' '):
        if cur and d0.textlength(' '.join(cur + [wd]), font=f) > maxw:
            lines.append(cur); cur = [wd]
        else:
            cur.append(wd)
    lines.append(cur)
    lh = int(sz * 1.12)
    im = Image.new('RGBA', (W, lh * len(lines) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for li, ln in enumerate(lines):
        tw = sum(d.textlength(wd, font=f) for wd in ln) + sp * (len(ln) - 1)
        x = (W - tw) / 2
        for wd in ln:
            d.text((x, 20 + li * lh), wd, font=f, fill=AC if wd in hl else (255, 255, 255),
                   stroke_width=max(6, sz // 11), stroke_fill=(0, 0, 0))
            x += d.textlength(wd, font=f) + sp
    return im


def pop_scale(t):
    if t < 0:
        return 0
    if t >= 0.22:
        return 1.0
    return 1 + (-0.45) * math.exp(-t * 22) * math.cos(t * 30)


cap_imgs = [text_img(c[2], c[3], c[4]) for c in CAPS]
CTA = [(CTA0 + 0.1, text_img('LA APP ES', [], 84), 380), (CTA0 + 0.35, text_img('GRATIS', ['GRATIS'], 180), 540),
       (CTA0 + 1.45, text_img('+ LA SKILL PARA QUE TU IA TE LA ARME', [], 58, 920), 735),
       (CTA0 + 3.3, text_img('MENOS DE 1/10', ['1/10'], 118, 1040), 905),
       (CTA0 + 3.6, text_img('DE LO QUE SALE UN STREAM DECK', [], 54, 1000), 1035)]
btn = Image.new('RGBA', (W, 190), (0, 0, 0, 0))
d = ImageDraw.Draw(btn)
d.rounded_rectangle(((W - 820) // 2, 20, (W + 820) // 2, 170), 75, fill=AC + (255,))
t_ = 'LINK EN LA BIO ↓'
d.text(((W - d.textlength(t_, font=font(64))) / 2, 52), t_, font=font(64), fill=(11, 11, 11))
BTN_T = CTA0 + 5.4
CTA += [(BTN_T, btn, 1262)]


def frame(t):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(im)
    dd.rectangle((0, 0, int(W * min(t / TOTAL, 1)), 10), fill=AC + (255,))
    if t >= CTA0 + 0.02:
        k = min((t - CTA0) / 0.25, 1)
        dd.rectangle((0, 12, W, H), fill=(11, 11, 11, int(190 * k)))
        for t0, img, cy in CTA:
            s = pop_scale(t - t0)
            if s <= 0:
                continue
            if t0 == BTN_T and t - t0 > 0.3:
                s = 1 + 0.035 * math.sin((t - t0 - 0.3) * 7)
            w2, h2 = max(1, int(img.width * s)), max(1, int(img.height * s))
            im.alpha_composite(img.resize((w2, h2), Image.LANCZOS), (int((W - w2) / 2), int(cy - h2 / 2)))
        return im
    for (a, b, *_), img in zip(CAPS, cap_imgs):
        if a <= t < b:
            s = 1.0 if a == 0 else pop_scale(t - a)
            w2, h2 = max(1, int(img.width * s)), max(1, int(img.height * s))
            im.alpha_composite(img.resize((w2, h2), Image.LANCZOS), (int((W - w2) / 2), int(CAP_Y - h2 / 2)))
    if t < 0.07:
        dd.rectangle((0, 12, W, H), fill=(255, 255, 255, 90))
    return im


over = os.path.join(TMP, 'overlay.mov')
p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', '%dx%d' % (W, H),
                      '-r', '30', '-i', '-', '-c:v', 'qtrle', '-pix_fmt', 'argb', over], stdin=subprocess.PIPE)
for k in range(int(round(TOTAL * FPS))):
    p.stdin.write(frame(k / FPS).tobytes())
p.stdin.close(); p.wait()

# ---------- audio
cuts, acc = [], 0
for s in SHOTS[:-1]:
    acc += s[0]; cuts.append(acc)
FX = [('impact-bass-1.mp3', 0.0, 0.0, 0.9, 1.93)]
wh = ['whoosh-short.mp3', 'whoosh.mp3']
for i, c in enumerate(cuts[:-1]):
    FX.append((wh[i % 2], c, 0.16, 0.42, 0))
FX.append(('pop.mp3', 9.3, 0.12, 0.5, 0))
FX.append(('click.mp3', 10.2, 0.07, 0.7, 0))
FX.append(('pop.mp3', 12.9, 0.12, 0.5, 0))
FX.append(('click.mp3', CTA0 - 0.45, 0.07, 0.8, 0))
FX.append(('riser.mp3', CTA0 + 0.02, 3.47, 0.35, 1.9))
FX.append(('impact-bass-2.mp3', CTA0 + 0.05, 2.06, 0.85, 0))
for t0 in (CTA0 + 0.35, CTA0 + 3.3, BTN_T):
    FX.append(('pop.mp3', t0, 0.12, 0.55, 0))
ins, fc, labels, k = [], [], [], 0
for n_, t0 in VOICE:
    ins += ['-i', os.path.join(VOZ, n_ + '.wav')]
    ms = int(t0 * 1000)
    fc.append('[%d:a]aresample=48000,adelay=%d|%d[v%d]' % (k, ms, ms, k)); labels.append('[v%d]' % k); k += 1
for fname, hit, peak, vol, trim in FX:
    ins += ['-i', os.path.join(SFX, fname)]
    ms = int(max(0.0, hit - (peak - trim) + 1 / FPS) * 1000)
    fc.append('[%d:a]atrim=start=%.3f,asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume=%.2f,adelay=%d|%d[f%d]'
              % (k, trim, vol, ms, ms, k)); labels.append('[f%d]' % k); k += 1
fc.append(''.join(labels) + 'amix=inputs=%d:normalize=0,alimiter=limit=0.89,loudnorm=I=-14:TP=-1.5:LRA=11,apad[aud]' % len(labels))
aud = os.path.join(TMP, 'audio.wav')
run(['ffmpeg', '-loglevel', 'error', '-y'] + ins + ['-filter_complex', ';'.join(fc), '-map', '[aud]', '-t', '%.3f' % TOTAL, aud])
final = os.path.join(B, 'panel-compu-reel-v4.mp4')
run(['ffmpeg', '-loglevel', 'error', '-y', '-i', base, '-i', over, '-i', aud, '-filter_complex',
     '[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]', '-map', '[v]', '-map', '2:a',
     '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-r', '30', '-c:a', 'aac', '-b:a', '192k',
     '-t', '%.3f' % TOTAL, '-movflags', '+faststart', final])
print('LISTO', final, TOTAL)
