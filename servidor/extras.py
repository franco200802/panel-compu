# -*- coding: utf-8 -*-
"""Funciones extra del panel: mouse/teclado remotos, GPU y temperatura, notificaciones de Windows, notas."""
import os, re, json, time, html, ctypes, sqlite3, threading, subprocess, pathlib
from ctypes import wintypes

user32 = ctypes.windll.user32

# ============================================================ mouse y teclado (SendInput)
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0001, 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x0020, 0x0040
MOUSEEVENTF_WHEEL, MOUSEEVENTF_HWHEEL = 0x0800, 0x1000
KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x0002, 0x0004


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', wintypes.LONG), ('dy', wintypes.LONG), ('mouseData', wintypes.DWORD),
                ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wintypes.WORD), ('wScan', wintypes.WORD), ('dwFlags', wintypes.DWORD),
                ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [('uMsg', wintypes.DWORD), ('wParamL', wintypes.WORD), ('wParamH', wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [('mi', MOUSEINPUT), ('ki', KEYBDINPUT), ('hi', HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [('type', wintypes.DWORD), ('u', _INPUTUNION)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT


def _send(inputs):
    arr = (INPUT * len(inputs))(*inputs)
    return user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _mouse(flags, dx=0, dy=0, data=0):
    i = INPUT(type=INPUT_MOUSE)
    i.u.mi = MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
    return i


MOUSEEVENTF_ABSOLUTE = 0x8000


def mouse_move_abs(fx, fy):
    """Mueve el mouse a una posicion de la pantalla principal (fx, fy entre 0 y 1) como un movimiento real."""
    x = int(max(0.0, min(1.0, fx)) * 65535)
    y = int(max(0.0, min(1.0, fy)) * 65535)
    _send([_mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, x, y)])


def mouse_move(dx, dy):
    dx, dy = int(dx), int(dy)
    if dx or dy:
        _send([_mouse(MOUSEEVENTF_MOVE, dx, dy)])


BUTTONS = {'left': (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
           'right': (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
           'middle': (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP)}


def mouse_button(btn, act):
    down, up = BUTTONS.get(btn, BUTTONS['left'])
    if act == 'down':
        _send([_mouse(down)])
    elif act == 'up':
        _send([_mouse(up)])
    elif act == 'double':
        _send([_mouse(down), _mouse(up), _mouse(down), _mouse(up)])
    else:
        _send([_mouse(down), _mouse(up)])


def mouse_wheel(n, horizontal=False):
    n = int(n)
    if n:
        _send([_mouse(MOUSEEVENTF_HWHEEL if horizontal else MOUSEEVENTF_WHEEL, data=n)])


def type_text(text):
    """Escribe el texto en la ventana activa, letra por letra (sirve con acentos y emojis)."""
    ins = []
    for ch in text.replace('\r\n', '\n'):
        if ch == '\n':
            for f in (0, KEYEVENTF_KEYUP):
                k = INPUT(type=INPUT_KEYBOARD)
                k.u.ki = KEYBDINPUT(0x0D, 0, f, 0, 0)
                ins.append(k)
            continue
        b = ch.encode('utf-16-le')
        for j in range(0, len(b), 2):
            unit = b[j] | (b[j + 1] << 8)
            for f in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
                k = INPUT(type=INPUT_KEYBOARD)
                k.u.ki = KEYBDINPUT(0, unit, f, 0, 0)
                ins.append(k)
    for i in range(0, len(ins), 200):
        _send(ins[i:i + 200])
        time.sleep(0.01)


# ============================================================ contadores de Windows (GPU, disco)
pdh = ctypes.windll.pdh
pdh.PdhOpenQueryW.argtypes = [wintypes.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(wintypes.HANDLE)]
pdh.PdhAddEnglishCounterW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(wintypes.HANDLE)]
pdh.PdhCollectQueryData.argtypes = [wintypes.HANDLE]
pdh.PdhGetFormattedCounterArrayW.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                             ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
for _f in (pdh.PdhOpenQueryW, pdh.PdhAddEnglishCounterW, pdh.PdhCollectQueryData, pdh.PdhGetFormattedCounterArrayW):
    _f.restype = wintypes.LONG
PDH_FMT_DOUBLE = 0x00000200


class PDH_FMT_COUNTERVALUE(ctypes.Structure):
    _fields_ = [('CStatus', wintypes.DWORD), ('doubleValue', ctypes.c_double)]


class PDH_FMT_COUNTERVALUE_ITEM_W(ctypes.Structure):
    _fields_ = [('szName', wintypes.LPWSTR), ('FmtValue', PDH_FMT_COUNTERVALUE)]


class Counters(object):
    """Suma de todas las instancias de cada contador (ej. uso de GPU de todos los procesos)."""

    def __init__(self, paths):
        self.q = wintypes.HANDLE()
        self.h = {}
        if pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.q)) != 0:
            return
        for k, p in paths.items():
            h = wintypes.HANDLE()
            if pdh.PdhAddEnglishCounterW(self.q, p, 0, ctypes.byref(h)) == 0:
                self.h[k] = h
        pdh.PdhCollectQueryData(self.q)

    def read(self):
        out = {}
        if not self.h:
            return out
        pdh.PdhCollectQueryData(self.q)
        for k, h in self.h.items():
            size, count = wintypes.DWORD(0), wintypes.DWORD(0)
            pdh.PdhGetFormattedCounterArrayW(h, PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), None)
            if not size.value:
                out[k] = 0.0
                continue
            buf = (ctypes.c_byte * size.value)()
            if pdh.PdhGetFormattedCounterArrayW(h, PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), buf) != 0:
                out[k] = None
                continue
            items = ctypes.cast(buf, ctypes.POINTER(PDH_FMT_COUNTERVALUE_ITEM_W))
            tot = 0.0
            for i in range(count.value):
                if items[i].FmtValue.CStatus in (0, 1):
                    tot += items[i].FmtValue.doubleValue
            out[k] = tot
        return out


# ============================================================ temperatura de la placa AMD (ADL)
class AmdTemp(object):
    def __init__(self):
        self.ok = False
        try:
            self.adl = ctypes.CDLL('atiadlxx.dll')
        except OSError:
            return
        msvcrt = ctypes.cdll.msvcrt
        msvcrt.malloc.restype = ctypes.c_void_p
        msvcrt.malloc.argtypes = [ctypes.c_size_t]
        MALLOC = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_int)
        self._malloc = MALLOC(lambda n: msvcrt.malloc(n))
        self.ctx = ctypes.c_void_p()
        try:
            if self.adl.ADL2_Main_Control_Create(self._malloc, 1, ctypes.byref(self.ctx)) != 0:
                return
            n = ctypes.c_int(0)
            self.adl.ADL2_Adapter_NumberOfAdapters_Get(self.ctx, ctypes.byref(n))
            self.index = None
            for i in range(n.value):
                t = ctypes.c_int(0)
                if self.adl.ADL2_OverdriveN_Temperature_Get(self.ctx, i, 1, ctypes.byref(t)) == 0 and 1000 < t.value < 125000:
                    self.index = i
                    break
            self.ok = self.index is not None
        except Exception:
            self.ok = False

    def read(self):
        if not self.ok:
            return None
        t = ctypes.c_int(0)
        if self.adl.ADL2_OverdriveN_Temperature_Get(self.ctx, self.index, 1, ctypes.byref(t)) == 0:
            return round(t.value / 1000.0)
        return None


def ping_ms(host='8.8.8.8'):
    try:
        out = subprocess.run(['ping', '-n', '1', '-w', '1500', host], capture_output=True,
                             creationflags=0x08000000, timeout=4).stdout.decode('cp850', 'ignore')
        m = re.search(r'[=<](\d+)\s*ms', out)
        return int(m.group(1)) if m else None
    except Exception:
        return None


# ============================================================ notificaciones de Windows
APP_NAMES = (('whatsapp', 'WhatsApp'), ('discord', 'Discord'), ('telegram', 'Telegram'), ('outlook', 'Outlook'),
             ('chrome', 'Chrome'), ('msedge', 'Edge'), ('edge', 'Edge'), ('spotify', 'Spotify'), ('steam', 'Steam'),
             ('teams', 'Teams'), ('mail', 'Correo'), ('windowsterminal', 'Terminal'), ('claude', 'Claude'),
             ('instagram', 'Instagram'), ('securityhealth', 'Seguridad de Windows'), ('defender', 'Windows Defender'),
             ('windows.systemtoast', 'Windows'), ('powershell', 'PowerShell'), ('code', 'VS Code'))


def pretty_app_id(pid):
    low = (pid or '').lower()
    for k, v in APP_NAMES:
        if k in low:
            return v
    s = re.split(r'[\\/!]', pid or '')
    s = [x for x in s if x] or ['App']
    name = s[-1] if s[-1].lower() != 'app' or len(s) == 1 else s[-2]
    name = re.sub(r'\.exe$', '', name, flags=re.I)
    name = name.split('_')[0].split('.')[-1]
    return name[:30] or 'App'


def parse_toast(payload):
    if isinstance(payload, bytes):
        payload = payload.decode('utf-8', 'ignore')
    texts = [html.unescape(re.sub(r'<[^>]+>', '', t)).strip()
             for t in re.findall(r'<text\b[^>]*>(.*?)</text>', payload or '', re.S)]
    texts = [t for t in texts if t]
    return (texts[0] if texts else ''), ' '.join(texts[1:])


class Notifications(threading.Thread):
    def __init__(self, log):
        threading.Thread.__init__(self, daemon=True)
        self.log = log
        self.items = []    # mas nuevas primero
        self.last_id = 0
        self.ok = None
        self.db = pathlib.Path(os.path.expandvars('%LOCALAPPDATA%')) / 'Microsoft' / 'Windows' / 'Notifications' / 'wpndatabase.db'

    def _query(self, since):
        c = sqlite3.connect('file:' + self.db.as_posix() + '?mode=ro', uri=True, timeout=2)
        try:
            return c.execute("select n.Id, h.PrimaryId, n.ArrivalTime, n.Payload from Notification n "
                             "join NotificationHandler h on h.RecordId = n.HandlerId "
                             "where n.Type = 'toast' and n.Id > ? order by n.Id", (since,)).fetchall()
        finally:
            c.close()

    def run(self):
        first = True
        while True:
            try:
                rows = self._query(self.last_id)
                self.ok = True
                for nid, app, arr, payload in rows:
                    self.last_id = max(self.last_id, nid)
                    title, body = parse_toast(payload)
                    if not title and not body:
                        continue
                    try:
                        t = int(arr) / 1e7 - 11644473600 if arr else time.time()
                    except Exception:
                        t = time.time()
                    self.items.insert(0, {'id': nid, 'app': pretty_app_id(app), 'title': title[:120],
                                          'body': body[:300], 't': int(t), 'old': first})
                del self.items[30:]
                first = False
            except Exception as e:
                if self.ok is not False:
                    self.log('notificaciones:', repr(e))
                self.ok = False
            time.sleep(2)


# ============================================================ notas y tareas
class Notes(object):
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.data = {'text': '', 'todos': [], 'rev': 0}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                self.data.update(json.load(f))
        except Exception:
            pass

    def _save(self):
        self.data['rev'] = int(self.data.get('rev', 0)) + 1
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def get(self):
        with self.lock:
            return json.loads(json.dumps(self.data))

    def update(self, b):
        with self.lock:
            if 'text' in b:
                self.data['text'] = str(b['text'])[:20000]
            todos = self.data.setdefault('todos', [])
            if b.get('add'):
                todos.append({'id': int(time.time() * 1000), 'text': str(b['add'])[:200], 'done': False})
            if 'toggle' in b:
                for t in todos:
                    if t['id'] == b['toggle']:
                        t['done'] = not t['done']
            if 'remove' in b:
                self.data['todos'] = [t for t in todos if t['id'] != b['remove']]
            if b.get('clear_done'):
                self.data['todos'] = [t for t in todos if not t['done']]
            self._save()
            return self.data['rev']


# ----------------------------------------------------------------- procesos que mas consumen
# Los que no se pueden cerrar desde el panel: son parte de Windows o el propio panel.
SISTEMA = set(['system', 'system idle process', 'registry', 'memory compression', 'secure system', 'smss.exe',
               'csrss.exe', 'wininit.exe', 'winlogon.exe', 'services.exe', 'lsass.exe', 'lsaiso.exe', 'svchost.exe',
               'dwm.exe', 'explorer.exe', 'fontdrvhost.exe', 'sihost.exe', 'ctfmon.exe', 'audiodg.exe',
               'searchhost.exe', 'startmenuexperiencehost.exe', 'shellexperiencehost.exe', 'textinputhost.exe',
               'runtimebroker.exe', 'msmpeng.exe', 'nissrv.exe', 'securityhealthservice.exe', 'spoolsv.exe',
               'wudfhost.exe', 'dllhost.exe', 'conhost.exe', 'taskhostw.exe', 'lockapp.exe', 'python.exe',
               'pythonw.exe', 'mpdefendercoreservice.exe', 'smartscreen.exe', 'applicationframehost.exe',
               'wmiprvse.exe', 'searchindexer.exe', 'msedgewebview2.exe'])
OCULTOS = set(['system idle process', 'idle'])


class Procesos:
    """Junta los procesos por nombre (Chrome abre 30, se muestra uno) y suma procesador y memoria.
    psutil guarda los objetos entre llamadas, asi que cpu_percent(None) da el uso desde la vez anterior."""

    def __init__(self, psutil):
        self.ps = psutil
        self.ncpu = psutil.cpu_count() or 1
        for p in psutil.process_iter():
            try:
                p.cpu_percent(None)
            except Exception:
                pass

    def leer(self, cuantos=10):
        grupos = {}
        for p in self.ps.process_iter(['name', 'memory_info']):
            try:
                nombre = p.info['name'] or ''
                if not nombre or nombre.lower() in OCULTOS or p.pid in (0, 4):
                    continue
                cpu = p.cpu_percent(None) / self.ncpu
                mem = p.info['memory_info'].rss if p.info['memory_info'] else 0
            except Exception:
                continue
            g = grupos.get(nombre.lower())
            if g is None:
                g = grupos[nombre.lower()] = {'name': nombre, 'cpu': 0.0, 'mem': 0, 'n': 0}
            g['cpu'] += cpu
            g['mem'] += mem
            g['n'] += 1
        lista = list(grupos.values())
        por_cpu = sorted(lista, key=lambda g: -g['cpu'])[:cuantos]
        por_mem = sorted(lista, key=lambda g: -g['mem'])[:cuantos]
        out, vistos = [], set()
        for g in por_cpu + por_mem:
            if g['name'] in vistos:
                continue
            vistos.add(g['name'])
            out.append({'name': g['name'], 'label': nombre_lindo(g['name']), 'cpu': round(g['cpu'], 1),
                        'mem': int(g['mem'] / 1048576), 'n': g['n'], 'sys': g['name'].lower() in SISTEMA})
        return out


NOMBRES = {'msmpeng.exe': 'Antivirus de Windows', 'svchost.exe': 'Servicios de Windows', 'explorer.exe': 'Explorador',
           'msedgewebview2.exe': 'Edge WebView', 'msedge.exe': 'Edge', 'code.exe': 'VS Code', 'dwm.exe': 'Ventanas de Windows',
           'searchhost.exe': 'Búsqueda de Windows', 'memory compression': 'Memoria comprimida', 'python.exe': 'Python',
           'wmiprvse.exe': 'WMI de Windows', 'windowsterminal.exe': 'Terminal', 'steamwebhelper.exe': 'Steam',
           'discord.exe': 'Discord', 'spotify.exe': 'Spotify', 'obs64.exe': 'OBS', 'csrss.exe': 'Sistema de Windows',
           'lsass.exe': 'Seguridad de Windows', 'audiodg.exe': 'Audio de Windows', 'node.exe': 'Node.js'}


def nombre_lindo(n):
    """'chrome.exe' -> 'Chrome', 'Code.exe' -> 'Code'"""
    if n.lower() in NOMBRES:
        return NOMBRES[n.lower()]
    base = n[:-4] if n.lower().endswith('.exe') else n
    return base[:1].upper() + base[1:] if base.islower() else base


def cerrar_por_nombre(psutil, nombre, propio_pid):
    nombre = (nombre or '').strip()
    if not nombre:
        return {'ok': False, 'msg': 'Falta el programa'}
    if nombre.lower() in SISTEMA:
        return {'ok': False, 'msg': 'No cierro %s (es parte de Windows)' % nombre}
    n = 0
    for p in psutil.process_iter(['name']):
        try:
            if (p.info['name'] or '').lower() == nombre.lower() and p.pid != propio_pid:
                p.kill()
                n += 1
        except Exception:
            pass
    if not n:
        return {'ok': False, 'msg': 'No encontré %s abierto' % nombre}
    return {'ok': True, 'msg': 'Cerrado: ' + nombre_lindo(nombre)}
