# Toma 5: lo más importante, con causa (celu) y efecto (compu) a la vista.
# 1) volumen por programa -> mezclador de Windows  2) escribir desde el celu  3) Claude Code real: abrir, pedir, aprobar.
import subprocess, time, json, urllib.request, os, sys, ctypes
from ctypes import wintypes
import psutil

ADB = os.path.expanduser(r'~\AndroidBuild\sdk\platform-tools\adb.exe')
B = os.environ.get('PROMO_DIR') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # carpeta de trabajo: raw/, voz/, tmp4/
OUT = os.path.join(B, 'raw')
TAKE = sys.argv[1] if len(sys.argv) > 1 else '5'
user32 = ctypes.windll.user32
TERMS = ('windowsterminal.exe', 'powershell.exe', 'pwsh.exe', 'cmd.exe', 'openconsole.exe')


def adb(*a):
    subprocess.run([ADB, 'shell'] + list(a), check=False)


def tap(x, y):
    adb('input', 'tap', str(x), str(y))


def swipe(x1, y1, x2, y2, ms):
    adb('input', 'swipe', str(x1), str(y1), str(x2), str(y2), str(ms))


def api(path, data=None):
    req = urllib.request.Request('http://127.0.0.1:8770' + path, data=json.dumps(data).encode() if data is not None else None,
                                 method='POST' if data is not None else 'GET', headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=5).read())


def term_windows():
    out = []
    cb_t = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        if user32.IsWindowVisible(h) and user32.GetWindowTextLengthW(h) > 0:
            pid = wintypes.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            try:
                n = psutil.Process(pid.value).name().lower()
            except Exception:
                n = ''
            if n in TERMS:
                out.append(h)
        return True
    user32.EnumWindows(cb_t(cb), 0)
    return out


def bring(h):
    user32.keybd_event(0x12, 0, 0, 0); user32.keybd_event(0x12, 0, 2, 0)  # Alt: permiso para cambiar de ventana
    if user32.IsIconic(h):
        user32.ShowWindow(h, 9)
    user32.SetForegroundWindow(h)
    time.sleep(0.3)
    return user32.GetForegroundWindow() == h


TAB = {'inicio': 166, 'musica': 355, 'ia': 514, 'pantalla': 682, 'sistema': 1303}
marks, t0 = [], [None]


def mark(n):
    marks.append((round(time.time() - t0[0], 2), n)); print(marks[-1], flush=True)


# ---- preparar
vol0 = {a['name']: a['vol'] for a in api('/api/state')['audio']['apps']}
adb('settings', 'put', 'system', 'show_touches', '1')
PROF = os.path.join(os.environ['TEMP'], 'panel-promo-chrome')
piz = 'file:///' + os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pizarra.html').replace(os.sep, '/')
kiosk = subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe', '--user-data-dir=' + PROF,
                          '--no-first-run', '--kiosk', '--app=' + piz])
time.sleep(4)
subprocess.run(['taskkill', '/IM', 'SndVol.exe', '/F'], capture_output=True)
subprocess.Popen(['SndVol.exe'])
time.sleep(2.5)
hv = user32.FindWindowW(None, None)
# agrandar el mezclador y centrarlo
cb_t = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
snd = []


def cbs(h, _):
    pid = wintypes.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    try:
        if psutil.Process(pid.value).name().lower() == 'sndvol.exe' and user32.IsWindowVisible(h):
            snd.append(h)
    except Exception:
        pass
    return True


user32.EnumWindows(cb_t(cbs), 0)
if snd:
    user32.MoveWindow(snd[0], 233, 90, 900, 560, True)
    bring(snd[0])
tap(TAB['musica'], 53)
terms_before = set(term_windows())
time.sleep(1.5)

pc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'gdigrab', '-framerate', '30', '-draw_mouse', '0',
                       '-i', 'desktop', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '18', '-pix_fmt', 'yuv420p',
                       os.path.join(OUT, 'pc_take%s.mp4' % TAKE)], stdin=subprocess.PIPE)
ph = subprocess.Popen([ADB, 'shell', 'screenrecord', '--bit-rate', '16000000', '--time-limit', '170',
                       '/sdcard/promo_take%s.mp4' % TAKE])
t0[0] = time.time()
time.sleep(1.5)

# ---- 1) volumen por programa
mark('vol_chrome'); swipe(1700, 320, 2200, 320, 1400); time.sleep(1.2)
mark('vol_terminal'); swipe(1700, 488, 2150, 488, 1200); time.sleep(1.2)
mark('vol_sonidos'); swipe(1700, 652, 2100, 652, 1200); time.sleep(1.5)
# ---- montaje
mark('inicio'); tap(TAB['inicio'], 53); time.sleep(2.2)
mark('sistema'); tap(TAB['sistema'], 53); time.sleep(2.2)
# ---- 2) escribir desde el celu
subprocess.run(['taskkill', '/IM', 'SndVol.exe', '/F'], capture_output=True)
time.sleep(0.5)
mark('pantalla'); tap(TAB['pantalla'], 53); time.sleep(2.5)
mark('caja'); tap(1982, 614); time.sleep(1.0)
mark('texto'); adb('input', 'text', 'Hola%sdesde%sel%scelu'); time.sleep(1.5)
mark('enter'); adb('input', 'keyevent', '66'); time.sleep(0.8)
adb('input', 'keyevent', '4'); time.sleep(2.5)
# ---- 3) Claude Code de verdad
mark('ia'); tap(TAB['ia'], 53); time.sleep(1.5)
mark('abrir_claude'); tap(2249, 871)
new = None
for _ in range(60):
    time.sleep(0.5)
    nw = [h for h in term_windows() if h not in terms_before]
    if nw:
        new = nw[0]; break
mark('terminal_abierta' if new else 'terminal_NO')
ok = False
if new:
    time.sleep(1.5)
    user32.ShowWindow(new, 3)  # maximizada, para que se lea
    time.sleep(4.5)            # aparece la pregunta de confianza de la carpeta
    ok = bring(new)
mark('foco_ok' if ok else 'foco_NO')
if ok:
    # Claude pregunta si confía en la carpeta: desde el celu, flecha abajo ("Yes, I trust this folder") y Enter
    mark('flecha'); tap(2030, 871); time.sleep(1.2)
    if user32.GetForegroundWindow() == new:
        mark('confiar'); tap(1812, 763)
    time.sleep(7)              # que termine de cargar
    ok = bring(new)
if ok:
    mark('caja_claude'); tap(1073, 372); time.sleep(1.0)
    adb('input', 'text', 'Crea%sel%sarchivo%shola.txt%scon%sel%stexto:%sHola%sdesde%sel%scelu')
    time.sleep(1.2)
    # justo antes de enviar, confirmar que al frente sigue la terminal nueva (nunca esta sesión)
    if user32.GetForegroundWindow() != new:
        bring(new)
    if user32.GetForegroundWindow() == new:
        mark('enviar'); adb('input', 'keyevent', '66'); time.sleep(0.6); adb('input', 'keyevent', '4')
        rid = None
        for _ in range(120):
            time.sleep(0.5)
            pend = api('/api/state')['claude'].get('pending') or []
            if pend:
                rid = pend[0].get('id'); break
        mark('permiso' if rid else 'permiso_NO')
        if rid:
            time.sleep(2.0)
            mark('permitir'); tap(1860, 137)
            time.sleep(9)
    else:
        mark('envio_cancelado_foco')
mark('fin')
time.sleep(1)
adb('pkill', '-INT', 'screenrecord')
time.sleep(2)
pc.stdin.write(b'q'); pc.stdin.flush(); pc.wait(timeout=30)
try:
    ph.wait(timeout=10)
except Exception:
    ph.kill()
time.sleep(1)
subprocess.run([ADB, 'pull', '/sdcard/promo_take%s.mp4' % TAKE, os.path.join(OUT, 'phone_take%s.mp4' % TAKE)], check=False)
adb('rm', '/sdcard/promo_take%s.mp4' % TAKE)

# ---- dejar todo como estaba
adb('settings', 'put', 'system', 'show_touches', '0')
for name, v in vol0.items():
    try:
        api('/api/action', {'a': 'appvol', 'app': name, 'v': v})
    except Exception:
        pass
subprocess.run(['taskkill', '/T', '/F', '/PID', str(kiosk.pid)], capture_output=True)
for p in psutil.process_iter(['name', 'cmdline', 'create_time']):
    try:
        if p.info['name'] and p.info['name'].lower() == 'powershell.exe' and p.info['create_time'] > t0[0] \
                and 'claude.cmd' in ' '.join(p.info['cmdline'] or []):
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
    except Exception:
        pass
tap(TAB['musica'], 53)
json.dump(marks, open(os.path.join(OUT, 'marks_take%s.json' % TAKE), 'w'))
print('marcas', marks)
