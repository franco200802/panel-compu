# Toma 7: recorrida por toda la app con una canción sonando (solo la pantalla del celu).
import subprocess, time, json, urllib.request, os, sys

ADB = os.path.expanduser(r'~\AndroidBuild\sdk\platform-tools\adb.exe')
B = os.environ.get('PROMO_DIR') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # carpeta de trabajo: raw/, voz/, tmp4/
OUT = os.path.join(B, 'raw')
TAKE = sys.argv[1] if len(sys.argv) > 1 else '7'
TAB = {'inicio': 166, 'musica': 355, 'ia': 514, 'pantalla': 682, 'compu': 898, 'atajos': 1097, 'sistema': 1303, 'notas': 1510}


def adb(*a):
    subprocess.run([ADB, 'shell'] + list(a), check=False)


def api(path, data=None):
    req = urllib.request.Request('http://127.0.0.1:8770' + path, data=json.dumps(data).encode() if data is not None else None,
                                 method='POST' if data is not None else 'GET', headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=8).read())


st = api('/api/state')
vol0 = {a['name']: a['vol'] for a in st['audio']['apps']}
master0 = st['audio']['vol']
adb('settings', 'put', 'system', 'show_touches', '1')
adb('input', 'tap', str(TAB['musica']), '53')
api('/api/action', {'a': 'spotify', 'v': 'play'})          # abre Spotify y pone música
for _ in range(30):
    time.sleep(1)
    m = api('/api/state')['media']
    if m.get('playing') and m.get('title'):
        break
print('sonando:', m.get('title'), '-', m.get('artist'), flush=True)
time.sleep(3)
ph = subprocess.Popen([ADB, 'shell', 'screenrecord', '--bit-rate', '16000000', '--time-limit', '60', '/sdcard/promo_take%s.mp4' % TAKE])
t0 = time.time(); marks = []


def mark(n):
    marks.append((round(time.time() - t0, 2), n)); print(marks[-1], flush=True)


time.sleep(1.5)
mark('musica')
time.sleep(1.5)
# volumen de Spotify: lo baja y lo sube con el dedo
spot_y = None
apps = api('/api/state')['audio']['apps']
names = [a['name'] for a in apps]
if 'Spotify' in names:
    spot_y = 322 + 166 * names.index('Spotify')
    mark('vol_spotify'); adb('input', 'swipe', '2150', str(spot_y), '1760', str(spot_y), '900'); time.sleep(0.6)
    adb('input', 'swipe', '1760', str(spot_y), '2050', str(spot_y), '900'); time.sleep(1.5)
for tab, wait in (('inicio', 3.2), ('ia', 3.0), ('pantalla', 3.2), ('compu', 2.8), ('atajos', 2.6), ('sistema', 3.2), ('notas', 2.8), ('musica', 3.0)):
    mark(tab); adb('input', 'tap', str(TAB[tab]), '53'); time.sleep(wait)
mark('fin')
adb('pkill', '-INT', 'screenrecord'); time.sleep(2)
try:
    ph.wait(timeout=10)
except Exception:
    ph.kill()
subprocess.run([ADB, 'pull', '/sdcard/promo_take%s.mp4' % TAKE, os.path.join(OUT, 'phone_take%s.mp4' % TAKE)], check=False)
adb('rm', '/sdcard/promo_take%s.mp4' % TAKE)
# dejar todo como estaba: música en pausa, volúmenes y toques
adb('settings', 'put', 'system', 'show_touches', '0')
try:
    if api('/api/state')['media'].get('playing'):
        api('/api/action', {'a': 'media', 'v': 'playpause'})
except Exception:
    pass
for name, v in vol0.items():
    try:
        api('/api/action', {'a': 'appvol', 'app': name, 'v': v})
    except Exception:
        pass
json.dump(marks, open(os.path.join(OUT, 'marks_take%s.json' % TAKE), 'w'))
print('marcas', marks)
