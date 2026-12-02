# -*- coding: utf-8 -*-
"""
Panel - servidor para la compu.
El celu abre http://<IP-de-la-compu>:8770 (con la app o el navegador) y controla la PC.
En la compu, http://127.0.0.1:8770/info muestra la direccion y el PIN.
"""
import os, sys, json, time, threading, queue, secrets, shutil, subprocess, ctypes, io, uuid, datetime, re, math
import urllib.request, urllib.parse
# COM en modo multihilo: los objetos de audio se pueden liberar desde cualquier hilo sin colgar el proceso
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extras
import spotify as spotify_mod
import calendario
from codex_panel import CodexPanel
from ctypes import wintypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE, 'config.json')
LOG_PATH = os.path.join(BASE, 'panel.log')

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def log(*a):
    try:
        with open(LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')
    except Exception:
        pass


# ----------------------------------------------------------------- config
def default_config():
    return {
        "pin": "%06d" % secrets.randbelow(1000000),
        "puerto": 8770,
        "ciudad": "",
        "lat": None,
        "lon": None,
        "aprobar_desde_tablet": True,
        "codex_aprobar_desde_tablet": True,
        "claude_espera_segundos": 90,
        "codex_espera_segundos": 90,
        "apps": [
            {"nombre": "Spotify", "abrir": "spotify:"},
            {"nombre": "Chrome", "abrir": "chrome"},
            {"nombre": "Edge", "abrir": "msedge"},
            {"nombre": "VS Code", "abrir": "%LOCALAPPDATA%\\Programs\\Microsoft VS Code\\Code.exe"},
            {"nombre": "Discord", "abrir": "%LOCALAPPDATA%\\Discord\\Update.exe", "args": ["--processStart", "Discord.exe"]},
            {"nombre": "Steam", "abrir": "C:\\Program Files (x86)\\Steam\\steam.exe"},
            {"nombre": "Claude Code", "abrir": "powershell.exe", "args": ["-NoExit", "-Command", "claude.cmd"]},
            {"nombre": "Terminal", "abrir": "wt.exe"},
            {"nombre": "Archivos", "abrir": "explorer.exe"},
            {"nombre": "Calculadora", "abrir": "calc.exe"},
            {"nombre": "Bloc de notas", "abrir": "notepad.exe"},
            {"nombre": "Admin. tareas", "abrir": "taskmgr.exe"}
        ],
        "sitios": [
            {"nombre": "YouTube", "url": "https://www.youtube.com"},
            {"nombre": "YouTube Music", "url": "https://music.youtube.com"},
            {"nombre": "WhatsApp", "url": "https://web.whatsapp.com"},
            {"nombre": "Gmail", "url": "https://mail.google.com"},
            {"nombre": "Claude", "url": "https://claude.ai"},
            {"nombre": "Netflix", "url": "https://www.netflix.com"}
        ]
    }


CFG_LOCK = threading.Lock()


def load_config():
    cfg = default_config()
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                cfg.update(json.load(f))
        except Exception as e:
            log('config invalida, uso valores por defecto:', e)
            return cfg
    save_config(cfg)
    return cfg


def save_config(cfg):
    with CFG_LOCK:
        tmp = CONFIG_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_PATH)


CFG = load_config()


# ----------------------------------------------------------------- teclado
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDED = 0x0001
VK = {
    'ctrl': 0x11, 'alt': 0x12, 'shift': 0x10, 'win': 0x5B, 'tab': 0x09, 'enter': 0x0D, 'esc': 0x1B,
    'space': 0x20, 'left': 0x25, 'up': 0x26, 'right': 0x27, 'down': 0x28, 'f11': 0x7A, 'f5': 0x74,
    'del': 0x2E, 'back': 0x08, 'prtsc': 0x2C, 'home': 0x24, 'end': 0x23, 'pgup': 0x21, 'pgdn': 0x22,
    'playpause': 0xB3, 'next': 0xB0, 'prev': 0xB1, 'stop': 0xB2,
}
EXTENDED = set([0x25, 0x26, 0x27, 0x28, 0x2E, 0x24, 0x23, 0x21, 0x22, 0x5B, 0xB3, 0xB0, 0xB1, 0xB2])


def vk_of(k):
    if k in VK:
        return VK[k]
    if len(k) == 1:
        return ord(k.upper())
    raise ValueError('tecla desconocida: ' + k)


def press_combo(combo):
    """combo tipo 'ctrl+shift+t'."""
    keys = [vk_of(k) for k in combo.lower().split('+')]
    for k in keys:
        user32.keybd_event(k, 0, KEYEVENTF_EXTENDED if k in EXTENDED else 0, 0)
        time.sleep(0.01)
    for k in reversed(keys):
        user32.keybd_event(k, 0, (KEYEVENTF_EXTENDED if k in EXTENDED else 0) | KEYEVENTF_KEYUP, 0)
        time.sleep(0.01)


SHORTCUTS = {
    'copiar': 'ctrl+c', 'pegar': 'ctrl+v', 'cortar': 'ctrl+x', 'deshacer': 'ctrl+z', 'rehacer': 'ctrl+y',
    'todo': 'ctrl+a', 'guardar': 'ctrl+s', 'buscar': 'ctrl+f', 'alttab': 'alt+tab', 'escritorio': 'win+d',
    'recorte': 'win+shift+s', 'cerrarpestana': 'ctrl+w', 'nuevapestana': 'ctrl+t', 'reabrir': 'ctrl+shift+t',
    'sigpestana': 'ctrl+tab', 'antpestana': 'ctrl+shift+tab', 'pantallacompleta': 'f11', 'recargar': 'f5',
    'enter': 'enter', 'esc': 'esc', 'espacio': 'space', 'izq': 'left', 'der': 'right', 'arriba': 'up',
    'abajo': 'down', 'borrar': 'back', 'emojis': 'win+.', 'vistatareas': 'win+tab', 'explorador': 'win+e',
    'zoommas': 'ctrl+=', 'zoommenos': 'ctrl+-', 'cerrarventana': 'alt+f4', 'pgup': 'pgup', 'pgdn': 'pgdn',
    'minimizar': 'win+down', 'maximizar': 'win+up', 'pantallaizq': 'win+left', 'pantallader': 'win+right',
    'admintareas': 'ctrl+shift+esc', 'claude_si': 'enter', 'claude_esc': 'esc', 'claude_modo': 'shift+tab',
}
# teclas que vk_of no conoce por nombre
VK['='] = 0xBB
VK['-'] = 0xBD
VK['.'] = 0xBE
VK['f4'] = 0x73


# ----------------------------------------------------------------- audio
class Audio(threading.Thread):
    def __init__(self):
        threading.Thread.__init__(self, daemon=True)
        self.q = queue.Queue()
        self.state = {'vol': None, 'muted': False, 'mic_muted': None, 'apps': [], 'devices': [], 'device': ''}
        self.sessions = {}   # nombre -> [SimpleAudioVolume]

    def _ep(self, dev):
        from pycaw.pycaw import IAudioEndpointVolume
        from comtypes import CLSCTX_ALL
        if hasattr(dev, 'EndpointVolume'):
            return dev.EndpointVolume
        i = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        # QueryInterface suma la referencia como corresponde; ctypes.cast NO lo hacia y Windows
        # terminaba liberando el objeto dos veces (eso cerraba el programa cada pocos minutos)
        return i.QueryInterface(IAudioEndpointVolume)

    def all_sessions(self):
        """Sesiones de sonido de TODAS las salidas (no solo la predeterminada)."""
        from pycaw.pycaw import AudioUtilities, IAudioSessionControl2
        from pycaw.utils import AudioSession
        from pycaw.constants import EDataFlow, DEVICE_STATE
        out = []
        for d in AudioUtilities.GetAllDevices(EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value):
            try:
                mgr = d.AudioSessionManager
                if mgr is None:
                    continue
                en = mgr.GetSessionEnumerator()
                for i in range(en.GetCount()):
                    ctl = en.GetSession(i)
                    if ctl is not None:
                        out.append(AudioSession(ctl.QueryInterface(IAudioSessionControl2)))
            except Exception:
                continue
        return out

    def refresh_sessions(self):
        groups = {}
        for s in self.all_sessions():
            try:
                if s.State == 2:      # sesion vencida
                    continue
                if s.Process is not None:
                    raw = s.Process.name()
                    name = pretty_proc(raw)
                else:
                    name = 'Sonidos del sistema'
                g = groups.setdefault(name, {'vols': [], 'active': False})
                g['vols'].append(s.SimpleAudioVolume)
                g['active'] = g['active'] or s.State == 1
            except Exception:
                continue
        self.sessions = dict((k, v['vols']) for k, v in groups.items())
        apps = []
        for name, g in groups.items():
            try:
                v = g['vols'][0]
                apps.append({'name': name, 'vol': int(round(v.GetMasterVolume() * 100)),
                             'muted': bool(v.GetMute()), 'active': g['active']})
            except Exception:
                pass
        apps.sort(key=lambda a: (not a['active'], a['name'] == 'Sonidos del sistema', a['name'].lower()))
        self.state['apps'] = apps

    def refresh_devices(self):
        from pycaw.pycaw import AudioUtilities
        from pycaw.constants import EDataFlow, DEVICE_STATE
        devs = []
        for d in AudioUtilities.GetAllDevices(EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value):
            try:
                devs.append({'id': d.id, 'name': d.FriendlyName or 'Dispositivo'})
            except Exception:
                pass
        try:
            cur = AudioUtilities.GetSpeakers().id
        except Exception:
            cur = ''
        self.state['devices'] = devs
        self.state['device'] = cur

    def run(self):
        import comtypes
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        from pycaw.pycaw import AudioUtilities
        import gc
        spk = mic = None
        last_dev = 0
        last_sess = 0
        last_gc = 0
        while True:
            # la limpieza de memoria se hace SOLO en este hilo: los objetos de audio de Windows (COM)
            # cuelgan el programa si se liberan desde otro hilo
            if time.time() - last_gc > 3:
                gc.collect()
                last_gc = time.time()
            try:
                if spk is None or time.time() - last_dev > 5:
                    spk = self._ep(AudioUtilities.GetSpeakers())
                    try:
                        mic = self._ep(AudioUtilities.GetMicrophone())
                    except Exception:
                        mic = None
                    try:
                        self.refresh_devices()
                    except Exception as e:
                        log('dispositivos:', repr(e))
                    last_dev = time.time()
                if time.time() - last_sess > 1.5:
                    try:
                        self.refresh_sessions()
                    except Exception as e:
                        log('mezclador:', repr(e))
                    last_sess = time.time()
                try:
                    cmd = self.q.get(timeout=0.4)
                except queue.Empty:
                    cmd = None
                if cmd:
                    c = cmd[0]
                    if c == 'vol':
                        v = spk.GetMasterVolumeLevelScalar() + cmd[1]
                        spk.SetMasterVolumeLevelScalar(max(0.0, min(1.0, v)), None)
                        if cmd[1] > 0:
                            spk.SetMute(0, None)
                    elif c == 'setvol':
                        spk.SetMasterVolumeLevelScalar(max(0.0, min(1.0, cmd[1])), None)
                        spk.SetMute(0, None)
                    elif c == 'mute':
                        spk.SetMute(0 if spk.GetMute() else 1, None)
                    elif c == 'mic' and mic is not None:
                        mic.SetMute(0 if mic.GetMute() else 1, None)
                    elif c in ('appvol', 'appmute'):
                        for v in self.sessions.get(cmd[1], []):
                            try:
                                if c == 'appvol':
                                    v.SetMasterVolume(max(0.0, min(1.0, cmd[2])), None)
                                    v.SetMute(0, None)
                                else:
                                    v.SetMute(cmd[2], None)
                            except Exception:
                                pass
                        last_sess = 0
                    elif c == 'setdev':
                        from pycaw.constants import ERole
                        AudioUtilities.SetDefaultDevice(cmd[1], [ERole.eConsole, ERole.eMultimedia,
                                                                 ERole.eCommunications])
                        spk = None
                        last_dev = 0
                        continue
                self.state['vol'] = int(round(spk.GetMasterVolumeLevelScalar() * 100))
                self.state['muted'] = bool(spk.GetMute())
                self.state['mic_muted'] = bool(mic.GetMute()) if mic is not None else None
            except Exception as e:
                log('audio:', repr(e))
                spk = mic = None
                time.sleep(1)


def pretty_proc(raw):
    n = re.sub(r'\.exe$', '', raw or '', flags=re.I)
    known = {'spotify': 'Spotify', 'chrome': 'Chrome', 'msedge': 'Edge', 'firefox': 'Firefox', 'discord': 'Discord',
             'steam': 'Steam', 'steamwebhelper': 'Steam', 'vlc': 'VLC', 'obs64': 'OBS', 'whatsapp': 'WhatsApp',
             'teams': 'Teams', 'zoom': 'Zoom', 'brave': 'Brave', 'opera': 'Opera'}
    return known.get(n.lower(), n[:1].upper() + n[1:])


AUDIO = Audio()


# ----------------------------------------------------------------- musica (lo que suena)
MEDIA = {'title': '', 'artist': '', 'album': '', 'app': '', 'playing': False, 'pos': None, 'dur': None,
         'art': None}
ART = {'data': None, 'type': 'image/jpeg', 'key': None}


def pretty_app(aumid):
    if not aumid:
        return ''
    s = aumid.split('!')[-1]
    s = re.sub(r'\.exe$', '', s, flags=re.I)
    low = s.lower()
    for k, v in (('spotify', 'Spotify'), ('chrome', 'Chrome'), ('msedge', 'Edge'), ('firefox', 'Firefox'),
                 ('vlc', 'VLC'), ('zunemusic', 'Reproductor'), ('discord', 'Discord')):
        if k in low:
            return v
    return s


MEDIA_Q = queue.Queue()
PNG_MAGIC = bytes([0x89, 0x50, 0x4E, 0x47])
BROWSERS = ('Chrome', 'Edge', 'Firefox', 'Brave', 'Opera')
SONG_WORDS = re.compile(r'official\s*(music\s*)?(video|audio)|video\s*oficial|audio\s*oficial|videoclip|lyric|letra|'
                        r'visuali[sz]er|\bft\.|\bfeat\.|\bprod\.|remix|\bmv\b|live session|session #?\d|'
                        r'bzrp|\(audio\)|\[audio\]', re.I)
NOT_SONG = re.compile(r'cap[ií]tulo|episodio|temporada|\bcap\.\s*\d|\bep\.?\s*\d|partido|noticias|resumen|'
                      r'tutorial|clase|podcast|stream|trailer|tr[aá]iler|review|reacci[oó]n|reaccionando|'
                      r'\bflow\b|\bolga\b|\bluzu\b|blender|vorterix|gelatina|\bbondi\b|urbana play', re.I)


def is_song(title, artist, album):
    """Adivina si lo que suena en el navegador es una cancion (YouTube / YouTube Music)."""
    t, a = title.strip(), artist.strip().lower()
    if not t or NOT_SONG.search(t) or NOT_SONG.search(artist):
        return False
    if album.strip():                         # YouTube Music siempre manda el disco
        return True
    if a.endswith('- topic') or a.endswith('vevo') or 'records' in a or 'music' in a:
        return True
    if SONG_WORDS.search(t):
        return True
    return ' - ' in t and len(t) <= 100       # formato "Artista - Cancion"


def clean_artist(a):
    return re.sub(r'\s*-\s*Topic$|VEVO$', '', a).strip()


def media_thread():
    import asyncio
    try:
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
    except Exception as e:
        log('sin winrt (no se mostrara la cancion):', e)
        return

    async def read_thumb(ref):
        from winrt.windows.storage.streams import Buffer, InputStreamOptions, DataReader
        stream = await ref.open_read_async()
        size = int(stream.size)
        if size <= 0 or size > 8 * 1024 * 1024:
            return None
        buf = Buffer(size)
        res = await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
        try:
            return bytes(memoryview(res))
        except Exception:
            reader = DataReader.from_buffer(res)
            out = bytearray(res.length)
            reader.read_bytes(out)
            return bytes(out)

    async def pick(mgr):
        """Elige que mostrar: Spotify, o una cancion de YouTube / YouTube Music en el navegador.
        Todo lo demas (Flow, Netflix, videos comunes...) se ignora."""
        sessions = mgr.get_sessions()
        try:
            items = [sessions.get_at(i) for i in range(sessions.size)]
        except Exception:
            items = list(sessions)
        cands = []
        for sess in items:
            try:
                app = pretty_app(sess.source_app_user_model_id)
                if app != 'Spotify' and app not in BROWSERS:
                    continue
                props = await sess.try_get_media_properties_async()
                if app != 'Spotify' and not is_song(props.title or '', props.artist or '', props.album_title or ''):
                    continue
                playing = int(sess.get_playback_info().playback_status) == 4
                # primero lo que esta sonando; si empatan, Spotify antes que el navegador
                cands.append(((0 if playing else 1, 0 if app == 'Spotify' else 1), sess, props, playing, app))
            except Exception:
                continue
        if not cands:
            return None
        cands.sort(key=lambda c: c[0])
        return cands[0][1:]

    async def control(sess, cmd):
        if cmd == 'playpause':
            await sess.try_toggle_play_pause_async()
        elif cmd == 'play':
            await sess.try_play_async()
        elif cmd == 'next':
            await sess.try_skip_next_async()
        elif cmd == 'prev':
            await sess.try_skip_previous_async()

    async def main():
        mgr = await M.request_async()
        chosen = None
        last = 0
        while True:
            # ordenes del celu: van directo a la cancion que muestra el panel (no a lo que este al frente)
            while not MEDIA_Q.empty():
                cmd = MEDIA_Q.get_nowait()
                try:
                    if cmd == 'play_spotify':
                        found = None
                        sessions = mgr.get_sessions()
                        for i in range(sessions.size):
                            ss = sessions.get_at(i)
                            if pretty_app(ss.source_app_user_model_id) == 'Spotify':
                                found = ss
                        if found is not None:
                            await found.try_play_async()
                        else:
                            press_combo('playpause')
                    elif chosen is not None:
                        await control(chosen[0], cmd)
                    else:
                        press_combo(cmd if cmd != 'play' else 'playpause')
                except Exception as e:
                    log('control musica:', repr(e))
                last = 0
            if time.time() - last >= 1.0:
                last = time.time()
                try:
                    chosen = await pick(mgr)
                    if chosen is None:
                        MEDIA.update({'title': '', 'artist': '', 'album': '', 'app': '', 'playing': False,
                                      'pos': None, 'dur': None, 'art': None})
                    else:
                        s_, p, playing, app = chosen
                        pos = dur = None
                        try:
                            tl = s_.get_timeline_properties()
                            dur = tl.end_time.total_seconds() - tl.start_time.total_seconds()
                            pos = tl.position.total_seconds()
                            if playing and tl.last_updated_time:
                                lu = tl.last_updated_time
                                now = datetime.datetime.now(lu.tzinfo) if lu.tzinfo else datetime.datetime.now()
                                pos += max(0, (now - lu).total_seconds())
                            if not dur or dur <= 0:
                                pos = dur = None
                            else:
                                pos = min(pos, dur)
                        except Exception:
                            pos = dur = None
                        key = (p.title or '') + '|' + (p.artist or '')
                        if key != ART['key']:
                            ART['key'] = key
                            ART['data'] = None
                            try:
                                if p.thumbnail is not None:
                                    data = await read_thumb(p.thumbnail)
                                    if data:
                                        ART['data'] = data
                                        ART['type'] = 'image/png' if data[:4] == PNG_MAGIC else 'image/jpeg'
                            except Exception as e:
                                log('tapa del disco:', repr(e))
                        MEDIA.update({'title': p.title or '', 'artist': clean_artist(p.artist or ''),
                                      'album': p.album_title or '',
                                      'app': 'YouTube' if app in BROWSERS else app, 'playing': playing,
                                      'pos': pos, 'dur': dur,
                                      'art': (str(abs(hash(ART['key'])) % 10**9) if ART['data'] else None)})
                except Exception as e:
                    log('media:', repr(e))
            await asyncio.sleep(0.15)

    while True:
        try:
            asyncio.run(main())
        except Exception as e:
            log('media loop:', repr(e))
            time.sleep(5)


# ----------------------------------------------------------------- estadisticas
STATS = {'cpu': None, 'ram': None, 'ram_txt': '', 'disk': None, 'down': 0, 'up': 0, 'uptime': '',
         'gpu': None, 'gpu_temp': None, 'vram': None, 'disk_act': None, 'disks': [], 'ping': None,
         'cpu_name': '', 'gpu_name': '', 'hist': {'cpu': [], 'ram': [], 'gpu': [], 'down': [], 'up': []}}


def hw_names():
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command',
                              '(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_VideoController | '
                              'Where-Object { $_.Name -notmatch "Vega|Basic|Virtual" } | Select-Object -First 1).Name'],
                             capture_output=True, timeout=20, creationflags=0x08000000).stdout.decode('cp850', 'ignore')
        lines = [l.strip() for l in out.splitlines() if l.strip()]
        STATS['cpu_name'] = lines[0] if lines else ''
        STATS['gpu_name'] = lines[1] if len(lines) > 1 else ''
    except Exception:
        pass


def ping_thread():
    while True:
        STATS['ping'] = extras.ping_ms()
        time.sleep(10)


def push_hist(k, v):
    h = STATS['hist'][k]
    h.append(v if v is not None else 0)
    del h[:-60]


def stats_thread():
    try:
        import psutil
    except Exception:
        return
    hw_names()
    counters = extras.Counters({
        'gpu': r'\GPU Engine(*engtype_3D)\Utilization Percentage',
        'vram': r'\GPU Adapter Memory(*)\Dedicated Usage',
        'disk_act': r'\PhysicalDisk(_Total)\% Disk Time',
    })
    temp = extras.AmdTemp()
    procs = extras.Procesos(psutil)
    psutil.cpu_percent(None)
    last = psutil.net_io_counters()
    lt = time.time()
    n_disks = 0
    while True:
        time.sleep(2)
        try:
            c = counters.read()
            STATS['gpu'] = int(min(100, round(c['gpu']))) if c.get('gpu') is not None else None
            STATS['vram'] = round(c['vram'] / 1e9, 1) if c.get('vram') is not None else None
            STATS['disk_act'] = int(min(100, round(c['disk_act']))) if c.get('disk_act') is not None else None
            STATS['gpu_temp'] = temp.read()
            if n_disks % 15 == 0:
                disks = []
                for part in psutil.disk_partitions(all=False):
                    if 'cdrom' in part.opts or not part.fstype:
                        continue
                    try:
                        u = psutil.disk_usage(part.mountpoint)
                        if u.total < 2e9:
                            continue
                        disks.append({'name': part.mountpoint.rstrip('\\'), 'pct': int(round(u.percent)),
                                      'free': round(u.free / 1e9), 'total': round(u.total / 1e9)})
                    except Exception:
                        pass
                STATS['disks'] = disks
            n_disks += 1
        except Exception as e:
            log('stats gpu:', repr(e))
        try:
            vm = psutil.virtual_memory()
            n = psutil.net_io_counters()
            t = time.time()
            dt = max(0.1, t - lt)
            STATS.update({
                'cpu': int(round(psutil.cpu_percent(None))),
                'ram': int(round(vm.percent)),
                'ram_txt': '%.1f / %.0f GB' % (vm.used / 1e9, vm.total / 1e9),
                'disk': int(round(psutil.disk_usage('C:\\').percent)),
                'down': int((n.bytes_recv - last.bytes_recv) / dt),
                'up': int((n.bytes_sent - last.bytes_sent) / dt),
            })
            up = int(t - psutil.boot_time())
            STATS['uptime'] = '%dd %dh %dm' % (up // 86400, (up % 86400) // 3600, (up % 3600) // 60)
            last, lt = n, t
            for k in ('cpu', 'ram', 'gpu', 'down', 'up'):
                push_hist(k, STATS.get(k))
        except Exception as e:
            log('stats:', repr(e))
        if n_disks % 2 == 0:   # cada 4 segundos: recorrer todos los procesos cuesta un poco
            try:
                STATS['procs'] = procs.leer()
            except Exception as e:
                log('procesos:', repr(e))


# ----------------------------------------------------------------- clima (open-meteo, sin clave)
WEATHER = {'ok': False, 'msg': 'Configura tu ciudad en Extras > Ajustes'}
WEATHER_EVT = threading.Event()
WCODES = {0: 'Despejado', 1: 'Casi despejado', 2: 'Parcialmente nublado', 3: 'Nublado', 45: 'Niebla', 48: 'Niebla',
          51: 'Llovizna', 53: 'Llovizna', 55: 'Llovizna fuerte', 56: 'Llovizna helada', 57: 'Llovizna helada',
          61: 'Lluvia debil', 63: 'Lluvia', 65: 'Lluvia fuerte', 66: 'Lluvia helada', 67: 'Lluvia helada',
          71: 'Nieve debil', 73: 'Nieve', 75: 'Nieve fuerte', 77: 'Granizo fino', 80: 'Chaparrones',
          81: 'Chaparrones', 82: 'Chaparrones fuertes', 85: 'Nevadas', 86: 'Nevadas fuertes',
          95: 'Tormenta', 96: 'Tormenta con granizo', 99: 'Tormenta con granizo'}


def wkind(code):
    if code in (0, 1):
        return 'sol'
    if code in (2,):
        return 'solnube'
    if code in (3, 45, 48):
        return 'nube'
    if code >= 95:
        return 'tormenta'
    if code in (71, 73, 75, 77, 85, 86):
        return 'nieve'
    return 'lluvia'


def http_json(url, timeout=10):
    req = urllib.request.Request(url, headers={'User-Agent': 'PanelCompu/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def geocode(city):
    d = http_json('https://geocoding-api.open-meteo.com/v1/search?count=1&language=es&name=' +
                  urllib.parse.quote(city))
    res = (d.get('results') or [])
    if not res:
        return None
    r = res[0]
    name = r.get('name', city)
    if r.get('admin1'):
        name += ', ' + r['admin1']
    return name, r['latitude'], r['longitude']


def weather_thread():
    while True:
        lat, lon = CFG.get('lat'), CFG.get('lon')
        if lat is not None and lon is not None:
            try:
                d = http_json('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s'
                              '&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m'
                              '&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max'
                              '&timezone=auto&forecast_days=5' % (lat, lon))
                c = d['current']
                days = []
                dd = d['daily']
                for i in range(len(dd['time'])):
                    wc = dd['weather_code'][i]
                    days.append({'date': dd['time'][i], 'max': round(dd['temperature_2m_max'][i]),
                                 'min': round(dd['temperature_2m_min'][i]),
                                 'rain': dd['precipitation_probability_max'][i], 'kind': wkind(wc),
                                 'txt': WCODES.get(wc, '')})
                WEATHER.clear()
                WEATHER.update({'ok': True, 'city': CFG.get('ciudad', ''), 'temp': round(c['temperature_2m']),
                                'feels': round(c['apparent_temperature']), 'hum': c['relative_humidity_2m'],
                                'wind': round(c['wind_speed_10m']), 'kind': wkind(c['weather_code']),
                                'txt': WCODES.get(c['weather_code'], ''), 'days': days,
                                'updated': time.strftime('%H:%M')})
            except Exception as e:
                log('clima:', repr(e))
                if not WEATHER.get('ok'):
                    WEATHER.update({'ok': False, 'msg': 'No pude obtener el clima (sin internet?)'})
        WEATHER_EVT.wait(15 * 60)
        WEATHER_EVT.clear()


# ----------------------------------------------------------------- Claude Code
CL_LOCK = threading.Lock()
PENDING = {}     # id -> solicitud
HISTORY = []     # ultimas decisiones
SESSIONS = {}    # session_id -> estado
LAST_PANEL = [0.0]
CODEX_DESKTOP_LOCK = threading.Lock()
CODEX_DESKTOP = {'seen': 0.0, 'opened': float('-inf'), 'queued': False}


def summarize_tool(tool, inp):
    inp = inp or {}
    detail = ''
    title = tool
    if tool in ('Bash', 'PowerShell'):
        title = 'Ejecutar comando'
        detail = inp.get('command', '')
        if inp.get('description'):
            detail = inp['description'] + '\n\n' + detail
    elif tool in ('Edit', 'MultiEdit'):
        title = 'Editar archivo'
        detail = inp.get('file_path', '')
    elif tool == 'Write':
        title = 'Crear / sobrescribir archivo'
        detail = inp.get('file_path', '')
    elif tool == 'Read':
        title = 'Leer archivo'
        detail = inp.get('file_path', '')
    elif tool == 'NotebookEdit':
        title = 'Editar notebook'
        detail = inp.get('notebook_path', '')
    elif tool == 'WebFetch':
        title = 'Abrir pagina web'
        detail = inp.get('url', '')
    elif tool == 'WebSearch':
        title = 'Buscar en internet'
        detail = inp.get('query', '')
    elif tool == 'AskUserQuestion':
        title = 'Claude te pregunta'
        detail = '\n'.join(q.get('question', '') for q in (inp.get('questions') or []))
    elif tool == 'ExitPlanMode':
        title = 'Aprobar el plan'
        detail = inp.get('plan', '')
        if len(detail) > 8000:
            detail = detail[:8000] + ' ...'
        return title, detail
    elif tool.startswith('mcp__'):
        parts = tool.split('__')
        title = 'Herramienta ' + (parts[1] if len(parts) > 1 else 'MCP')
        detail = (parts[2] if len(parts) > 2 else '') + '\n' + json.dumps(inp, ensure_ascii=False)[:600]
    else:
        detail = json.dumps(inp, ensure_ascii=False)[:800]
    if len(detail) > 1500:
        detail = detail[:1500] + ' ...'
    return title, detail


def project_name(cwd):
    if not cwd:
        return ''
    return os.path.basename(os.path.normpath(cwd)) or cwd


def hook_provider(data):
    # Codex reutiliza el hook de este panel. Sus hooks de turno llevan turn_id.
    path = str(data.get('transcript_path') or '').replace('\\', '/')
    if '/.claude/' in path.lower():
        return 'claude'
    if path.rsplit('/', 1)[-1].startswith('rollout-'):
        return 'codex'
    if data.get('turn_id') and data.get('hook_event_name') in (
        'UserPromptSubmit', 'PermissionRequest', 'PreToolUse', 'PostToolUse', 'Stop', 'Interrupt',
    ):
        return 'codex'
    with CL_LOCK:
        return SESSIONS.get(data.get('session_id'), {}).get('provider', 'claude')


def touch_session(data, status, extra=None, provider='claude'):
    sid = data.get('session_id') or 'sin-id'
    s = SESSIONS.get(sid) or {'id': sid, 'project': project_name(data.get('cwd')), 'n': 0}
    s['provider'] = provider
    s['status'] = status
    s['t'] = time.time()
    if data.get('transcript_path'):
        s['transcript'] = data['transcript_path']
    if data.get('cwd'):
        s['project'] = project_name(data.get('cwd'))
    if extra:
        s.update(extra)
    SESSIONS[sid] = s
    # limpiar sesiones viejas
    for k in list(SESSIONS.keys()):
        if time.time() - SESSIONS[k]['t'] > 6 * 3600:
            del SESSIONS[k]


def add_history(req, result):
    HISTORY.insert(0, {'t': time.strftime('%H:%M'), 'title': req['title'], 'detail': req['detail'][:160],
                       'project': req['project'], 'result': result, 'provider': req.get('provider', 'claude')})
    del HISTORY[20:]


class LiveFeed(threading.Thread):
    """Lee en vivo el archivo de la sesion de Claude Code y arma lo mismo que se ve en la terminal:
    respuestas, herramientas que usa (con su resultado) y si esta pensando."""

    def __init__(self):
        threading.Thread.__init__(self, daemon=True)
        self.path = None
        self.pos = 0
        self.rest = b''
        self.items = []
        self.sid = None

    @staticmethod
    def short(t, n):
        t = ' '.join(str(t or '').split())
        return t if len(t) <= n else t[:n - 1] + '\u2026'

    def add(self, item):
        if item['k'] == 'think' and self.items and self.items[-1]['k'] == 'think':
            return
        self.items.append(item)
        del self.items[:-40]

    def parse(self, line):
        try:
            d = json.loads(line)
        except Exception:
            return
        t = d.get('type')
        msg = d.get('message') or {}
        cont = msg.get('content')
        if t == 'user':
            if isinstance(cont, str):
                if not cont.startswith('<'):
                    self.add({'k': 'user', 'text': self.short(cont, 300)})
                return
            for blk in cont or []:
                if blk.get('type') == 'tool_result':
                    c = blk.get('content')
                    if isinstance(c, list):
                        c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
                    first = (str(c or '').strip().splitlines() or [''])[0]
                    self.add({'k': 'result', 'text': self.short(first, 140) or 'listo', 'err': bool(blk.get('is_error'))})
                elif blk.get('type') == 'text' and not blk.get('text', '').startswith('<'):
                    self.add({'k': 'user', 'text': self.short(blk.get('text'), 300)})
        elif t == 'assistant':
            for blk in cont or []:
                bt = blk.get('type')
                if bt == 'thinking':
                    txt = blk.get('thinking') or ''
                    self.add({'k': 'think', 'text': self.short(txt, 400)})
                elif bt == 'text' and blk.get('text', '').strip():
                    self.add({'k': 'text', 'text': self.short(blk['text'], 700)})
                elif bt == 'tool_use':
                    name = blk.get('name', '')
                    inp = blk.get('input') or {}
                    arg = (inp.get('command') or inp.get('file_path') or inp.get('pattern') or inp.get('url')
                           or inp.get('query') or inp.get('description') or inp.get('prompt') or '')
                    if name.startswith('mcp__'):
                        name = name.split('__')[-1]
                    self.add({'k': 'tool', 'name': name, 'text': self.short(arg, 160)})

    def current(self):
        with CL_LOCK:
            cands = [x for x in SESSIONS.values() if x.get('transcript') and x.get('provider') != 'codex']
            if not cands:
                return None, None
            best = max(cands, key=lambda x: x['t'])
            return best['id'], best['transcript']

    def run(self):
        while True:
            time.sleep(1)
            try:
                sid, path = self.current()
                if not path or not os.path.exists(path):
                    continue
                if path != self.path:
                    self.path, self.sid, self.items, self.rest = path, sid, [], b''
                    size = os.path.getsize(path)
                    self.pos = max(0, size - 300000)
                    skip_first = self.pos > 0
                else:
                    skip_first = False
                size = os.path.getsize(path)
                if size < self.pos:
                    self.pos = 0
                if size == self.pos:
                    continue
                with open(path, 'rb') as f:
                    f.seek(self.pos)
                    data = f.read(min(size - self.pos, 2000000))
                self.pos += len(data)
                data = self.rest + data
                lines = data.split(b'\n')
                self.rest = lines.pop()
                if skip_first and lines:
                    lines = lines[1:]
                for ln in lines:
                    if ln.strip():
                        self.parse(ln.decode('utf-8', 'ignore'))
            except Exception as e:
                log('en vivo:', repr(e))
                time.sleep(3)

    def state(self):
        st = SESSIONS.get(self.sid) or {}
        return {'project': st.get('project', ''), 'items': list(self.items[-25:]),
                'busy': str(st.get('status', '')).startswith('Trabajando') or str(st.get('status', '')).startswith('Esperando permiso')}


LIVE = LiveFeed()


def hook_permission(data):
    provider = hook_provider(data)
    if provider == 'codex' and CODEX.handles_session(data.get('session_id')):
        return {'wait': False}  # App Server entregará el permiso a la sesión ya conectada.
    title, detail = summarize_tool(data.get('tool_name', ''), data.get('tool_input'))
    rid = uuid.uuid4().hex[:12]
    sugg = data.get('permission_suggestions') or []
    tool = data.get('tool_name', '')
    inp = data.get('tool_input') or {}
    kind = 'question' if tool == 'AskUserQuestion' else ('plan' if tool == 'ExitPlanMode' else 'perm')
    if provider == 'codex':
        kind = 'perm'   # El hook de Codex acepta allow/deny. Preguntas y planes llegan por App Server.
        if tool == 'apply_patch' and isinstance(inp, dict):
            title, detail = 'Modificar archivos', inp.get('command') or detail
    questions = []
    if kind == 'question':
        for q in inp.get('questions') or []:
            questions.append({'question': q.get('question', ''), 'header': q.get('header', ''),
                              'multi': bool(q.get('multiSelect')),
                              'options': [{'label': o.get('label', ''), 'description': o.get('description', '')}
                                          for o in (q.get('options') or [])]})
    req = {'id': rid, 'provider': provider, 'tool': tool, 'title': title, 'detail': detail, 'kind': kind, 'questions': questions,
           'tool_input': inp,
           'project': project_name(data.get('cwd')), 'created': time.time(), 'decision': None,
           'session': data.get('session_id') or 'sin-id',
           'can_always': provider == 'claude' and bool(sugg) and kind == 'perm', 'suggestions': sugg,
           'timeout': int(CFG.get(provider + '_espera_segundos', 90)) if kind == 'perm' else 300}
    panel_alive = time.time() - LAST_PANEL[0] < 20
    setting = 'codex_aprobar_desde_tablet' if provider == 'codex' else 'aprobar_desde_tablet'
    wait = bool(CFG.get(setting, True)) and panel_alive
    with CL_LOCK:
        touch_session(data, 'Esperando permiso', provider=provider)
        if wait:
            PENDING[rid] = req
    if wait and provider == 'codex':
        notify_codex_desktop()
    return {'id': rid, 'wait': wait, 'timeout': req['timeout']}


def open_codex_panel():
    with CODEX_DESKTOP_LOCK:
        now = time.monotonic()
        if now - CODEX_DESKTOP['opened'] < 3:
            return
        os.startfile('http://127.0.0.1:%d/?tab=ia&assistant=codex' % int(CFG['puerto']))
        CODEX_DESKTOP['opened'] = now


def notify_codex_desktop():
    with CODEX_DESKTOP_LOCK:
        if CODEX_DESKTOP['queued']:
            return
        CODEX_DESKTOP['queued'] = True
        started = time.monotonic()
    # Un panel visible tiene tiempo de mostrar el modal en su próxima consulta.
    timer = threading.Timer(1.5, show_unseen_codex_request, args=(started,))
    timer.daemon = True
    timer.start()


def show_unseen_codex_request(since):
    with CODEX_DESKTOP_LOCK:
        CODEX_DESKTOP['queued'] = False
        if CODEX_DESKTOP['seen'] >= since:
            return
    with CL_LOCK:
        hook_pending = any(r['provider'] == 'codex' and r['decision'] is None
                           and time.time() < r['created'] + r['timeout'] for r in PENDING.values())
    if hook_pending or CODEX.state(include_feed=False, desktop=True)['pending']:
        try:
            open_codex_panel()
        except OSError as exc:
            log('abriendo el Panel para Codex:', repr(exc))


def hook_decision(rid):
    with CL_LOCK:
        req = PENDING.get(rid)
        if req is None:
            return {'gone': True}
        d = req['decision']
        if d is None:
            return {'decision': None}
        del PENDING[rid]
        ses = SESSIONS.get(req.get('session'))
        if ses is not None:
            ses['status'] = 'Trabajando...' if d in ('allow', 'always', 'answer') else ('Esperando permiso' if d == 'pc' else 'Rechazado')
            ses['t'] = time.time()
        res = {'allow': 'Aprobado' if req.get('kind') == 'plan' else 'Permitido', 'always': 'Permitido siempre',
               'deny': 'Rechazado', 'pc': 'Respondido en la compu', 'answer': 'Respondido'}.get(d, d)
        if d == 'answer' and req.get('answers'):
            res = 'Respondido: ' + '; '.join(req['answers'].values())[:80]
        add_history(req, res)
        out = {'decision': d}
        if d == 'always':
            out['suggestions'] = req['suggestions']
        if d == 'answer':
            out['answers'] = req.get('answers') or {}
            out['tool_input'] = req.get('tool_input') or {}
        if d == 'deny' and req.get('msg'):
            out['message'] = req['msg']
        return out


# uso de Claude (lo manda la barra de estado de Claude Code)
USAGE = {'five': None, 'seven': None, 'updated': 0}


def to_epoch(v):
    if v in (None, ''):
        return None
    try:
        return int(float(v))
    except Exception:
        pass
    try:
        return int(datetime.datetime.fromisoformat(str(v).replace('Z', '+00:00')).timestamp())
    except Exception:
        return None


def hook_statusline(d):
    rl = d.get('rate_limits') or {}
    with CL_LOCK:
        for key, src in (('five', 'five_hour'), ('seven', 'seven_day')):
            r = rl.get(src) or {}
            if r.get('used_percentage') is not None:
                USAGE[key] = {'pct': round(float(r['used_percentage'])), 'resets': to_epoch(r.get('resets_at'))}
        USAGE['updated'] = int(time.time())
        sid = d.get('session_id')
        if sid:
            s = SESSIONS.get(sid)
            if s is None:
                touch_session(d, 'Activo')
                s = SESSIONS[sid]
            cw = d.get('context_window') or {}
            cost = d.get('cost') or {}
            if d.get('transcript_path'):
                s['transcript'] = d['transcript_path']
            s['model'] = re.sub(r'\s*\([^)]*[Cc]ontext\)', '', ((d.get('model') or {}).get('display_name') or ''))
            s['effort'] = d.get('_effort') or s.get('effort') or ''
            s['ctx'] = round(float(cw['used_percentage'])) if cw.get('used_percentage') is not None else None
            s['cost'] = cost.get('total_cost_usd')
            s['lines'] = [cost.get('total_lines_added') or 0, cost.get('total_lines_removed') or 0]
            if (d.get('workspace') or {}).get('current_dir'):
                s['project'] = project_name(d['workspace']['current_dir'])
    return {'ok': True}


def hook_cancel(rid):
    with CL_LOCK:
        req = PENDING.pop(rid, None)
        if req:
            add_history(req, 'Sin respuesta (se pregunto en la compu)')


def clear_pending(sid, tool=None, why='Respondido en la compu'):
    """Saca los pedidos que ya se contestaron en la terminal (para que no queden colgados en el celu)."""
    for rid, r in list(PENDING.items()):
        if r.get('session') == sid and r.get('decision') is None and (tool is None or r.get('tool') == tool):
            del PENDING[rid]
            add_history(r, why)


def hook_posttool(data):
    with CL_LOCK:
        clear_pending(data.get('session_id') or 'sin-id', data.get('tool_name'))
        s = SESSIONS.get(data.get('session_id') or 'sin-id')
        if s and s.get('status') == 'Esperando permiso':
            s['status'] = 'Trabajando...'
    return {}


def hook_event(data):
    mode = data.get('mode')
    provider = hook_provider(data)
    if provider == 'codex' and CODEX.handles_session(data.get('session_id')):
        return {'ok': True}
    with CL_LOCK:
        if mode in ('prompt', 'stop', 'end'):
            clear_pending(data.get('session_id') or 'sin-id')
        if mode == 'prompt':
            touch_session(data, 'Trabajando...', {'done': False, 'msg': ''}, provider)
        elif mode == 'notification':
            nt = data.get('notification_type', '')
            msg = data.get('message', '')
            if nt == 'permission_prompt':
                touch_session(data, 'Esperando permiso', {'msg': msg}, provider)
            elif nt == 'idle_prompt':
                touch_session(data, 'Esperando tu respuesta', {'msg': msg}, provider)
            else:
                touch_session(data, SESSIONS.get(data.get('session_id'), {}).get('status', 'Activo'), {'msg': msg}, provider)
        elif mode == 'stop':
            msg = (data.get('last_assistant_message') or '').strip()
            if len(msg) > 300:
                msg = msg[:300] + '...'
            s = SESSIONS.get(data.get('session_id') or 'sin-id')
            n = (s or {}).get('n', 0) + 1
            touch_session(data, 'Termino', {'done': True, 'msg': msg, 'n': n, 'done_t': time.time()}, provider)
        elif mode == 'pretool':
            touch_session(data, 'Trabajando...', {'done': False}, provider)
        elif mode == 'end':
            SESSIONS.pop(data.get('session_id') or 'sin-id', None)
            # si la sesion se cerro, sacar sus pedidos pendientes
    return {'ok': True}


# ----------------------------------------------------------------- acciones de sistema
PROTECTED = set(['explorer.exe', 'dwm.exe', 'csrss.exe', 'winlogon.exe', 'svchost.exe', 'system', 'lsass.exe',
                 'services.exe', 'smss.exe', 'wininit.exe', 'python.exe', 'pythonw.exe'])


def foreground_info():
    hwnd = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    name = ''
    try:
        import psutil
        name = psutil.Process(pid.value).name()
    except Exception:
        pass
    return {'pid': pid.value, 'name': name, 'title': buf.value}


def kill_pid(pid):
    import psutil
    p = psutil.Process(int(pid))
    name = p.name()
    if name.lower() in PROTECTED or int(pid) == os.getpid():
        return {'ok': False, 'msg': 'No cierro %s (es parte de Windows)' % name}
    # cerrar tambien los procesos con el mismo nombre que son hijos (ej. chrome)
    p.kill()
    return {'ok': True, 'msg': 'Cerrado: ' + name}


SPOTIFY_STARTING = [False]


def spotify_pids():
    try:
        import psutil
        return [p.pid for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower() == 'spotify.exe']
    except Exception:
        return []


def spotify_running():
    return bool(spotify_pids())


def minimize_spotify():
    """Minimiza las ventanas visibles de Spotify para que no tape la pantalla."""
    pids = set(spotify_pids())
    if not pids:
        return
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            found.append(hwnd)
        return True
    user32.EnumWindows(EnumProc(cb), 0)
    for h in found:
        user32.ShowWindow(h, 6)  # SW_MINIMIZE


def show_spotify():
    """Trae la ventana de Spotify al frente (aunque este minimizada o escondida en la bandeja)."""
    try:
        os.startfile('spotify:')      # con Spotify ya abierto, esto muestra su ventana
    except Exception:
        pass
    time.sleep(0.7)
    pids = set(spotify_pids())
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            found.append(hwnd)
        return True
    user32.EnumWindows(EnumProc(cb), 0)
    if not found:
        return False
    h = found[0]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    if user32.IsIconic(h):
        user32.ShowWindow(h, 9)       # SW_RESTORE
    press_combo('alt')                # Windows solo deja cambiar de ventana despues de una tecla
    user32.SetForegroundWindow(h)
    return True


def start_spotify_and_play(play=True):
    SPOTIFY_STARTING[0] = True
    try:
        os.startfile('spotify:')
        # esperar a que Spotify arranque y aparezca como reproductor de Windows
        t0 = time.time()
        while time.time() - t0 < 25:
            time.sleep(1)
            if spotify_running() and MEDIA.get('app') == 'Spotify':
                break
        time.sleep(2.5)
        minimize_spotify()
        if play and not (MEDIA.get('playing') and MEDIA.get('app') == 'Spotify'):
            MEDIA_Q.put('play_spotify')
            time.sleep(2)
            if not (MEDIA.get('playing') and MEDIA.get('app') == 'Spotify'):   # a veces el primer intento no llega
                MEDIA_Q.put('play_spotify')
        time.sleep(1)
        minimize_spotify()
    except Exception as e:
        log('spotify:', repr(e))
    finally:
        SPOTIFY_STARTING[0] = False


def launch(app):
    target = os.path.expandvars(app.get('abrir', ''))
    args = [os.path.expandvars(a) for a in app.get('args', [])]
    subprocess.Popen(['cmd', '/c', 'start', '', target] + args, creationflags=0x08000000, cwd=os.path.expanduser('~'))


def pictures_dir():
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders')
        v = winreg.QueryValueEx(k, 'My Pictures')[0]
        p = os.path.expandvars(v)
        if os.path.isdir(p):
            return p
    except Exception:
        pass
    return os.path.join(os.path.expanduser('~'), 'Pictures')


SHOT = {'path': None, 'jpg': None}


def screenshot():
    from PIL import ImageGrab
    img = ImageGrab.grab(all_screens=True)
    d = os.path.join(pictures_dir(), 'Capturas Panel')
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, time.strftime('captura_%Y-%m-%d_%H-%M-%S.png'))
    img.save(path)
    small = img.convert('RGB')
    small.thumbnail((1280, 1280))
    b = io.BytesIO()
    small.save(b, 'JPEG', quality=70)
    SHOT['path'] = path
    SHOT['jpg'] = b.getvalue()
    return path


# portapapeles
CF_UNICODETEXT = 13
kernel32.GlobalAlloc.restype = ctypes.c_void_p
kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
user32.OpenClipboard.argtypes = [ctypes.c_void_p]
user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
user32.SetClipboardData.restype = ctypes.c_void_p
user32.GetClipboardData.restype = ctypes.c_void_p
user32.GetClipboardData.argtypes = [ctypes.c_uint]


def open_clip():
    for _ in range(10):
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.05)
    return False


def set_clipboard(text):
    data = (text + '\0').encode('utf-16-le')
    if not open_clip():
        raise RuntimeError('portapapeles ocupado')
    try:
        user32.EmptyClipboard()
        h = kernel32.GlobalAlloc(0x0002, len(data))
        p = kernel32.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        kernel32.GlobalUnlock(h)
        user32.SetClipboardData(CF_UNICODETEXT, h)
    finally:
        user32.CloseClipboard()


def get_clipboard():
    if not open_clip():
        return ''
    try:
        h = user32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return ''
        p = kernel32.GlobalLock(h)
        try:
            return ctypes.wstring_at(p)
        finally:
            kernel32.GlobalUnlock(h)
    finally:
        user32.CloseClipboard()


def monitor_off():
    # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, 2 = apagar
    user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)


def open_claude():
    press_combo('alt')   # permiso de Windows para mostrar la ventana al frente
    try:
        user32.AllowSetForegroundWindow(-1)
    except Exception:
        pass
    subprocess.Popen(['cmd', '/c', 'start', '', 'powershell.exe', '-NoExit', '-Command', 'claude.cmd'],
                     cwd=os.path.expanduser('~'), creationflags=0x08000000)
    return {'ok': True, 'msg': 'Abriendo Claude Code en la compu'}


def open_codex():
    executable = shutil.which('codex.exe')
    launcher = executable or shutil.which('codex.cmd')
    if not launcher:
        return {'ok': False, 'msg': 'No encontré Codex CLI en el PATH de la compu'}
    cwd = os.path.expanduser('~')
    try:
        if executable:
            subprocess.Popen([executable], cwd=cwd, creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            os.startfile(launcher, cwd=cwd)   # lanzador de npm en Windows
    except OSError as e:
        log('error al abrir Codex:', repr(e))
        return {'ok': False, 'msg': 'No pude abrir Codex en la compu'}
    return {'ok': True, 'msg': 'Abriendo Codex en la compu'}


ASSISTANT_OPENERS = {'claude': open_claude, 'codex': open_codex}


CLAUDE_CMDS = ('remote-control',)
TERMINALS = ('windowsterminal.exe', 'powershell.exe', 'pwsh.exe', 'cmd.exe', 'conhost.exe', 'openconsole.exe',
             'code.exe', 'mintty.exe')


def focus_terminal():
    """Trae al frente la terminal (donde corre Claude Code). Si ya esta al frente, no hace nada."""
    fg = foreground_info()
    if (fg.get('name') or '').lower() in TERMINALS:
        return True
    try:
        import psutil
    except Exception:
        return False
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            try:
                name = psutil.Process(pid.value).name().lower()
            except Exception:
                name = ''
            if name in ('windowsterminal.exe', 'powershell.exe', 'pwsh.exe', 'cmd.exe'):
                found.append(hwnd)
        return True
    user32.EnumWindows(EnumProc(cb), 0)
    if not found:
        return False
    h = found[0]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    if user32.IsIconic(h):
        user32.ShowWindow(h, 9)   # SW_RESTORE
    press_combo('alt')            # Windows solo deja cambiar de ventana despues de una tecla
    user32.SetForegroundWindow(h)
    time.sleep(0.2)
    return (foreground_info().get('name') or '').lower() in TERMINALS


SCREEN_VIEWERS = [0]


class ScreenGrabber(threading.Thread):
    """Captura la pantalla una sola vez para todos los que miran. Usa la placa de video (dxcam, muy rapido);
    si no esta disponible usa la captura comun de Windows."""

    def __init__(self):
        threading.Thread.__init__(self, daemon=True)
        self.frame = None      # imagen PIL de la pantalla completa
        self.n = 0             # contador de cuadros nuevos
        self.cam = None
        self.lock = threading.Lock()

    def run(self):
        try:
            import dxcam
            self.cam = dxcam.create(output_color='RGB')
        except Exception as e:
            log('dxcam no disponible, uso captura comun:', repr(e))
            self.cam = None
        from PIL import Image, ImageGrab
        while True:
            if SCREEN_VIEWERS[0] <= 0:
                time.sleep(0.2)
                continue
            t0 = time.time()
            try:
                if self.cam is not None:
                    arr = self.cam.grab()          # None = la pantalla no cambio
                    if arr is not None:
                        img = Image.fromarray(arr)
                        with self.lock:
                            self.frame, self.n = img, self.n + 1
                else:
                    img = ImageGrab.grab().convert('RGB')
                    with self.lock:
                        self.frame, self.n = img, self.n + 1
            except Exception as e:
                log('captura:', repr(e))
                time.sleep(0.5)
            time.sleep(max(0.0, 1.0 / 30 - (time.time() - t0)))   # hasta 30 capturas por segundo


GRABBER = ScreenGrabber()


def encode_jpeg(img, quality):
    try:
        import simplejpeg, numpy
        return simplejpeg.encode_jpeg(numpy.asarray(img), quality=quality, colorspace='RGB', fastdct=True)
    except Exception:
        buf = io.BytesIO()
        img.save(buf, 'JPEG', quality=quality)
        return buf.getvalue()


def stream_screen(handler, q):
    """Manda la pantalla de la compu como video MJPEG (una foto JPEG atras de otra)."""
    from PIL import Image, ImageDraw
    import socket
    if SCREEN_VIEWERS[0] >= 3:
        return handler.send_json({'error': 'Ya hay 3 pantallas mirando'}, 429)
    width = min(1920, max(480, int((q.get('w') or ['960'])[0])))
    fps = min(30, max(1, int((q.get('fps') or ['20'])[0])))
    quality = min(85, max(30, int((q.get('q') or ['55'])[0])))
    try:
        handler.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # mandar sin esperar
    except Exception:
        pass
    handler.send_response(200)
    handler.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
    handler.send_header('Cache-Control', 'no-store')
    handler.end_headers()
    SCREEN_VIEWERS[0] += 1
    if not GRABBER.is_alive():
        try:
            GRABBER.start()
        except RuntimeError:
            pass
    pt = wintypes.POINT()
    last_n, last_cursor, last_sent = -1, None, 0
    CRLF = bytes([13, 10])
    try:
        while True:
            t0 = time.time()
            with GRABBER.lock:
                frame, n = GRABBER.frame, GRABBER.n
            cursor = (pt.x, pt.y) if user32.GetCursorPos(ctypes.byref(pt)) else None
            # solo mando si cambio la pantalla o se movio el mouse (o cada 2 s para mantener viva la conexion)
            if frame is not None and (n != last_n or cursor != last_cursor or t0 - last_sent > 2):
                scale = float(width) / frame.width
                img = frame if abs(scale - 1) < 0.01 else frame.resize((width, int(frame.height * scale)), Image.BILINEAR)
                if cursor:
                    if img is frame:
                        img = frame.copy()          # no dibujar sobre la captura compartida
                    cx, cy = int(cursor[0] * scale), int(cursor[1] * scale)
                    d = ImageDraw.Draw(img)
                    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=(255, 107, 61), width=3)
                    d.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=(255, 107, 61))
                data = encode_jpeg(img, quality)
                handler.wfile.write(b'--frame' + CRLF + b'Content-Type: image/jpeg' + CRLF + b'Content-Length: ' +
                                    str(len(data)).encode() + CRLF + CRLF + data + CRLF)
                handler.wfile.flush()
                last_n, last_cursor, last_sent = n, cursor, t0
            time.sleep(max(0.005, 1.0 / fps - (time.time() - t0)))
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
        pass
    finally:
        SCREEN_VIEWERS[0] -= 1


def do_mouse(b):
    """Pedidos del touchpad del celu: llegan muchos por segundo, sin respuesta pesada."""
    if b.get('abs'):
        # posicion como fraccion de la pantalla (0..1): viene de tocar la imagen en la pestana Pantalla
        extras.mouse_move_abs(float(b['abs'][0]), float(b['abs'][1]))
    if b.get('dx') or b.get('dy'):
        extras.mouse_move(b.get('dx', 0), b.get('dy', 0))
    if b.get('wheel'):
        extras.mouse_wheel(b['wheel'])
    if b.get('hwheel'):
        extras.mouse_wheel(b['hwheel'], horizontal=True)
    if b.get('btn'):
        extras.mouse_button(b['btn'], b.get('act', 'click'))
    return {'ok': True}


def do_action(b):
    a = b.get('a')
    v = b.get('v')
    if a == 'type':
        extras.type_text(str(v or ''))
        return {'ok': True}
    if a in ('assistant_open', 'claude_open'):
        assistant = 'claude' if a == 'claude_open' else v
        opener = ASSISTANT_OPENERS.get(assistant) if isinstance(assistant, str) else None
        return opener() if opener else {'ok': False, 'msg': 'Asistente desconocido'}
    if a == 'claude_prompt':
        text = ' '.join(str(v or '').split())[:4000]   # una sola linea: un Enter en el medio lo mandaria cortado
        if not text:
            return {'ok': False, 'msg': 'Escribi algo primero'}
        if not focus_terminal():
            return {'ok': False, 'msg': 'No encontre la terminal de Claude Code abierta'}
        time.sleep(0.25)
        extras.type_text(text)
        time.sleep(0.25)
        press_combo('enter')
        return {'ok': True, 'msg': 'Enviado a Claude'}
    if a == 'claude_cmd':
        v = str(v or '')
        if not (v in CLAUDE_CMDS or re.match(r'^model claude-(opus|sonnet|haiku|fable)-[0-9]+(-[0-9]+)?$', v)
                or re.match(r'^effort (low|medium|high|xhigh|max)$', v)):
            return {'ok': False, 'msg': 'Comando no permitido'}
        if not focus_terminal():
            return {'ok': False, 'msg': 'No encontre la terminal de Claude Code abierta'}
        time.sleep(0.25)
        extras.type_text('/' + v)
        time.sleep(0.2)
        press_combo('enter')
        return {'ok': True, 'msg': 'Enviado /' + v + ' a Claude Code'}
    if a == 'appvol':
        AUDIO.q.put(('appvol', b.get('app'), float(v) / 100.0))
        return {'ok': True}
    if a == 'appmute':
        AUDIO.q.put(('appmute', b.get('app'), 1 if v else 0))
        return {'ok': True}
    if a == 'setdev':
        for d in AUDIO.state.get('devices', []):
            if d['id'] == v:
                AUDIO.q.put(('setdev', v))
                return {'ok': True, 'msg': 'Sonido por: ' + d['name']}
        return {'ok': False, 'msg': 'Ese dispositivo ya no esta'}
    if a == 'media':
        if v in ('playpause', 'next', 'prev') and not MEDIA.get('app') and not spotify_running():
            # no hay nada sonando y Spotify esta cerrado: abrirlo (minimizado) y reproducir
            if not SPOTIFY_STARTING[0]:
                threading.Thread(target=start_spotify_and_play, daemon=True).start()
            return {'ok': True, 'msg': 'Abriendo Spotify en la compu...'}
        if v in ('playpause', 'next', 'prev'):
            MEDIA_Q.put(v)          # va directo a la cancion que muestra el panel
        elif v == 'stop':
            press_combo(v)
        return {'ok': True}
    if a == 'spotify':
        if not spotify_running():
            if not SPOTIFY_STARTING[0]:
                threading.Thread(target=start_spotify_and_play, args=(v == 'play',), daemon=True).start()
            return {'ok': True, 'msg': 'Abriendo Spotify en la compu...'}
        if v == 'play':
            show_spotify()
            MEDIA_Q.put('play_spotify')
            return {'ok': True, 'msg': 'Spotify al frente y sonando'}
        if v == 'close':
            subprocess.Popen(['taskkill', '/IM', 'Spotify.exe'], creationflags=0x08000000)
            return {'ok': True, 'msg': 'Cerrando Spotify'}
        if v == 'minimize':
            minimize_spotify()
            return {'ok': True, 'msg': 'Spotify minimizado'}
        return {'ok': True, 'msg': 'Spotify ya esta abierto'}
    if a == 'vol':
        AUDIO.q.put(('vol', float(v)))
        return {'ok': True}
    if a == 'setvol':
        AUDIO.q.put(('setvol', float(v) / 100.0))
        return {'ok': True}
    if a == 'mute':
        AUDIO.q.put(('mute',))
        return {'ok': True}
    if a == 'mic':
        AUDIO.q.put(('mic',))
        return {'ok': True}
    if a == 'key':
        combo = SHORTCUTS.get(v)
        if not combo:
            return {'ok': False, 'msg': 'Atajo desconocido'}
        press_combo(combo)
        return {'ok': True}
    if a == 'app':
        apps = CFG.get('apps', [])
        i = int(v)
        launch(apps[i])
        return {'ok': True, 'msg': 'Abriendo ' + apps[i]['nombre']}
    if a == 'app_name':
        for app in CFG.get('apps', []):
            if app.get('nombre', '').lower() == str(v).lower():
                launch(app)
                return {'ok': True, 'msg': 'Abriendo ' + app['nombre']}
        return {'ok': False, 'msg': 'No hay un programa llamado ' + str(v) + ' en config.json'}
    if a == 'site':
        s = CFG.get('sitios', [])[int(v)]
        os.startfile(s['url'])
        return {'ok': True, 'msg': 'Abriendo ' + s['nombre']}
    if a == 'lock':
        user32.LockWorkStation()
        return {'ok': True}
    if a == 'monitoroff':
        monitor_off()
        return {'ok': True, 'msg': 'Pantalla apagada (mueve el mouse para prenderla)'}
    if a == 'sleep':
        subprocess.Popen(['rundll32.exe', 'powrprof.dll,SetSuspendState', '0,1,0'])
        return {'ok': True}
    if a == 'shutdown':
        subprocess.Popen(['shutdown', '/s', '/t', '60'], creationflags=0x08000000)
        return {'ok': True, 'msg': 'La compu se apaga en 60 s (podes cancelar)'}
    if a == 'restart':
        subprocess.Popen(['shutdown', '/r', '/t', '60'], creationflags=0x08000000)
        return {'ok': True, 'msg': 'La compu se reinicia en 60 s (podes cancelar)'}
    if a == 'cancelshutdown':
        subprocess.Popen(['shutdown', '/a'], creationflags=0x08000000)
        return {'ok': True, 'msg': 'Apagado cancelado'}
    if a == 'fginfo':
        return dict(foreground_info(), ok=True)
    if a == 'kill':
        return kill_pid(v)
    if a == 'killname':
        import psutil
        return extras.cerrar_por_nombre(psutil, v, os.getpid())
    if a == 'screenshot':
        p = screenshot()
        return {'ok': True, 'msg': 'Guardada en ' + p}
    if a == 'openshots':
        d = os.path.join(pictures_dir(), 'Capturas Panel')
        os.makedirs(d, exist_ok=True)
        os.startfile(d)
        return {'ok': True}
    if a == 'clip_set':
        set_clipboard(v or '')
        if b.get('paste'):
            time.sleep(0.1)
            press_combo('ctrl+v')
        return {'ok': True, 'msg': 'Pegado en la compu' if b.get('paste') else 'Copiado al portapapeles de la compu'}
    if a == 'clip_get':
        return {'ok': True, 'text': get_clipboard()}
    return {'ok': False, 'msg': 'Accion desconocida'}


# ----------------------------------------------------------------- servidor HTTP
FAILS = {}
FAILS_LOCK = threading.Lock()


def local_ip():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))  # no manda nada: solo sirve para saber la IP local
        return s.getsockname()[0]
    except Exception:
        return '127.0.0.1'
    finally:
        s.close()


ADDRS = {'lan': None, 'tailscale': None, 't': 0}


def net_addrs():
    """Direcciones de la compu: la de la red de casa y la de Tailscale (100.64.x.x a 100.127.x.x), si esta instalado."""
    if time.time() - ADDRS['t'] < 30:
        return ADDRS
    ts = None
    try:
        import psutil, socket
        for name, addrs in psutil.net_if_addrs().items():
            for a in addrs:
                if a.family == socket.AF_INET and a.address.startswith('100.'):
                    second = int(a.address.split('.')[1])
                    if 64 <= second <= 127:
                        ts = a.address
    except Exception:
        pass
    ADDRS.update({'lan': local_ip(), 'tailscale': ts, 't': time.time()})
    return ADDRS


class GamepadBridge(threading.Thread):
    """Recibe el control que esta conectado al celu (por UDP) y lo hace aparecer en la compu
    como un control de Xbox virtual (driver ViGEmBus + vgamepad)."""
    PORT = 8771

    def __init__(self):
        threading.Thread.__init__(self, daemon=True)
        self.pad = None
        self.last = 0
        self.seq = -1
        self.name = ''
        self.err = ''

    def apply(self, d):
        import vgamepad as vg
        if self.pad is None:
            self.pad = vg.VX360Gamepad()
            log('control virtual conectado')
        r = self.pad.report
        r.wButtons = int(d.get('b', 0)) & 0xFFFF

        def axis(v):
            return int(max(-1.0, min(1.0, float(v))) * 32767)

        def trig(v):
            return int(max(0.0, min(1.0, float(v))) * 255)
        r.sThumbLX, r.sThumbLY = axis(d.get('lx', 0)), axis(d.get('ly', 0))
        r.sThumbRX, r.sThumbRY = axis(d.get('rx', 0)), axis(d.get('ry', 0))
        r.bLeftTrigger, r.bRightTrigger = trig(d.get('lt', 0)), trig(d.get('rt', 0))
        self.pad.update()

    def release(self):
        if self.pad is not None:
            try:
                self.pad.reset()
                self.pad.update()
            except Exception:
                pass
            self.pad = None    # al soltarlo, Windows lo desconecta
            log('control virtual desconectado')

    def receive(self, data):
        try:
            d = json.loads(data.decode('utf-8'))
            if not isinstance(d, dict) or str(d.get('k')) != str(CFG.get('pin')):
                return
            if d.get('bye'):
                self.release()
                return
            seq = int(d.get('s', 0))
            buttons = int(d.get('b', 0)) & 0xFFFF
            axes = {k: float(d.get(k, 0)) for k in ('lx', 'ly', 'rx', 'ry', 'lt', 'rt')}
            if not all(math.isfinite(value) for value in axes.values()):
                return
        except (ValueError, TypeError, OverflowError):
            return
        if self.pad is not None and 0 < self.seq - seq < 1000:
            return
        self.seq = seq
        self.last = time.time()
        self.name = str(d.get('n', ''))[:40]
        self.vals = dict(axes, b=buttons)
        self.seen_b = getattr(self, 'seen_b', 0) | buttons
        self.packets = getattr(self, 'packets', 0) + 1
        try:
            self.apply(self.vals)
        except Exception as e:
            self.err = str(e)
            log('control:', repr(e))

    def run(self):
        import socket
        try:
            import vgamepad  # noqa: F401  (si falta el driver, aviso y no hago nada)
        except Exception as e:
            self.err = 'Falta instalar vgamepad / ViGEmBus'
            log('control:', repr(e))
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(('0.0.0.0', self.PORT))
        except OSError as e:
            self.err = 'No pude abrir el puerto del control'
            log('control:', repr(e))
            sock.close()
            return
        sock.settimeout(1.0)
        while True:
            if self.pad is not None and time.time() - self.last > 3:
                self.release()
            try:
                data, _ = sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError as e:
                self.err = 'Se cortó la conexión del control'
                log('control:', repr(e))
                self.release()
                sock.close()
                return
            self.receive(data)

    def state(self):
        return {'active': self.pad is not None and time.time() - self.last < 3, 'name': self.name, 'err': self.err,
                'vals': getattr(self, 'vals', {}), 'seen_b': getattr(self, 'seen_b', 0), 'packets': getattr(self, 'packets', 0)}


GAMEPAD = GamepadBridge()


def ui_version():
    """Cambia cada vez que se modifica panel.html: el celu lo usa para recargarse solo."""
    try:
        f = os.path.join(BASE, 'panel.html')
        if os.path.getsize(f) < 20000:
            return ''          # archivo vacio o a medio escribir: el celu no se recarga
        return str(int(os.path.getmtime(f)))
    except OSError:
        return ''


class H(BaseHTTPRequestHandler):
    server_version = 'PanelCompu'

    def log_message(self, *a):
        pass

    def is_local(self):
        return self.client_address[0] in ('127.0.0.1', '::1')

    def send_bytes(self, data, ctype, code=200):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj, code=200):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8', code)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n == 0:
            return {}
        if n < 0 or n > 2 * 1024 * 1024:
            raise ValueError('Tamaño de solicitud inválido')
        body = json.loads(self.rfile.read(n).decode('utf-8'))
        if not isinstance(body, dict):
            raise ValueError('La solicitud tiene que ser un objeto JSON')
        return body

    def pin_ok(self):
        if self.is_local():
            return True
        ip = self.client_address[0]
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        pin = self.headers.get('X-Pin') or (q.get('k') or [''])[0]
        with FAILS_LOCK:
            current = time.monotonic()
            attempts, last = FAILS.get(ip, (0, 0))
            if current - last >= 300:
                attempts = 0
            if attempts >= 10:
                return False
            if secrets.compare_digest(pin.encode('utf-8'), str(CFG.get('pin')).encode('utf-8')):
                FAILS.pop(ip, None)
                return True
            FAILS[ip] = (attempts + 1, current)
            return False

    def origin_ok(self):
        origin = self.headers.get('Origin')
        if not origin:
            return True  # Clientes nativos y hooks locales no envían Origin.
        try:
            site = urllib.parse.urlsplit(origin)
        except ValueError:
            return False
        return site.scheme in ('http', 'https') and site.netloc.lower() == self.headers.get('Host', '').lower()

    def route(self):
        return urllib.parse.urlparse(self.path).path

    def do_GET(self):
        try:
            p = self.route()
            if p in ('/', '/panel', '/index.html'):
                with open(os.path.join(BASE, 'panel.html'), 'rb') as f:
                    return self.send_bytes(f.read(), 'text/html; charset=utf-8')
            if p == '/info':
                if not self.is_local():
                    return self.send_json({'error': 'solo desde la compu'}, 403)
                port = int(CFG.get('puerto', 8770))
                ts = net_addrs()['tailscale']
                extra = ('<br><br>Desde afuera de tu casa (Tailscale):<br><b style="font-size:24px">http://%s:%d</b>' % (ts, port)) if ts else ''
                return self.page('<div style="color:#ff6b3d;font-size:15px;margin-bottom:10px">REDECK</div>'
                                 'En el celu abr&iacute;:<br><b style="font-size:30px">http://%s:%d</b>%s'
                                 '<br><br>PIN: <b style="font-size:30px;letter-spacing:4px">%s</b>'
                                 % (local_ip(), port, extra, CFG['pin']))
            if p in ('/spotify/login', '/spotify/callback'):
                if not self.is_local():
                    return self.send_json({'error': 'solo desde la compu'}, 403)
                return self.spotify_page(p)
            if p == '/hook/decision':
                if not self.is_local():
                    return self.send_json({'error': 'solo local'}, 403)
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                return self.send_json(hook_decision((q.get('id') or [''])[0]))
            if p.startswith('/api/'):
                if not self.pin_ok():
                    return self.send_json({'error': 'pin'}, 401)
                if p == '/api/state':
                    LAST_PANEL[0] = time.time()
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query, keep_blank_values=True)
                    started = time.monotonic()
                    state = self.state((query.get('codex') or [None])[0])
                    if self.is_local() and query.get('focused') == ['1'] and state['codex']['pending']:
                        with CODEX_DESKTOP_LOCK:
                            CODEX_DESKTOP['seen'] = max(started, CODEX_DESKTOP['seen'])
                    return self.send_json(state)
                if p == '/api/art':
                    if ART['data']:
                        return self.send_bytes(ART['data'], ART['type'])
                    return self.send_bytes(b'', 'image/jpeg', 404)
                if p == '/api/shot':
                    if SHOT['jpg']:
                        return self.send_bytes(SHOT['jpg'], 'image/jpeg')
                    return self.send_bytes(b'', 'image/jpeg', 404)
                if p == '/api/check':
                    return self.send_json({'ok': True})
                if p == '/api/gamepad':
                    return self.send_json(GAMEPAD.state())
                if p == '/api/screen':
                    return stream_screen(self, urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
                if p == '/api/notes':
                    return self.send_json(NOTES.get())
            self.send_json({'error': 'no existe'}, 404)
        except Exception as e:
            log('GET error', self.path, repr(e))
            try:
                self.send_json({'ok': False, 'msg': str(e)}, 500)
            except Exception:
                pass

    def do_POST(self):
        try:
            p = self.route()
            if not self.origin_ok():
                return self.send_json({'error': 'origen'}, 403)
            try:
                b = self.body()
            except (ValueError, UnicodeError):
                return self.send_json({'ok': False, 'msg': 'Solicitud inválida'}, 400)
            if p.startswith('/hook/'):
                if not self.is_local():
                    return self.send_json({'error': 'solo local'}, 403)
                if p == '/hook/permission':
                    return self.send_json(hook_permission(b))
                if p == '/hook/cancel':
                    hook_cancel(b.get('id', ''))
                    return self.send_json({'ok': True})
                if p == '/hook/event':
                    return self.send_json(hook_event(b))
                if p == '/hook/posttool':
                    return self.send_json(hook_posttool(b))
                if p == '/hook/statusline':
                    q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                    b['_effort'] = (q.get('effort') or [''])[0]
                    return self.send_json(hook_statusline(b))
            if not self.pin_ok():
                return self.send_json({'error': 'pin'}, 401)
            if p == '/api/mouse':
                return self.send_json(do_mouse(b))
            if p == '/api/action':
                return self.send_json(do_action(b))
            if p == '/api/notes':
                return self.send_json({'ok': True, 'rev': NOTES.update(b)})
            if p == '/api/codex':
                result = CODEX.action(b, desktop=self.is_local())
                if result.pop('pc', False):
                    try:
                        open_codex_panel()
                    except OSError as exc:
                        log('abriendo el Panel para Codex:', repr(exc))
                        result['msg'] = 'Abrí IA → Codex en el Panel de la compu'
                return self.send_json(result)
            if p in ('/api/claude', '/api/hook/answer'):
                with CL_LOCK:
                    req = PENDING.get(b.get('id', ''))
                    decisions = ('allow', 'deny', 'pc') if req and req.get('provider') == 'codex' else (
                        'allow', 'always', 'deny', 'pc', 'answer')
                    if req and req['decision'] is None and b.get('d') in decisions:
                        if b['d'] == 'answer':
                            ans = b.get('answers') or {}
                            if not isinstance(ans, dict) or not ans:
                                return self.send_json({'ok': False, 'msg': 'Elegi una respuesta'})
                            req['answers'] = dict((str(k), str(v)[:500]) for k, v in ans.items())
                        if b.get('msg'):
                            req['msg'] = str(b['msg'])[:1000]
                        req['decision'] = b['d']
                        return self.send_json({'ok': True})
                return self.send_json({'ok': False, 'msg': 'Ese pedido ya no esta'})
            if p in ('/api/claude/dismiss', '/api/hook/dismiss'):
                with CL_LOCK:
                    s = SESSIONS.get(b.get('id', ''))
                    if s and ('turn' not in b or str(s['n']) == b['turn']):
                        s['done'] = False
                return self.send_json({'ok': True})
            if p == '/api/config':
                return self.send_json(self.set_config(b))
            self.send_json({'error': 'no existe'}, 404)
        except Exception as e:
            log('POST error', self.path, repr(e))
            try:
                self.send_json({'ok': False, 'msg': str(e)}, 500)
            except Exception:
                pass

    def spotify_page(self, p):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if p == '/spotify/login':
            if not SPOTIFY.client_id():
                return self.page('Falta el Client ID de Spotify en config.json')
            self.send_response(302)
            self.send_header('Location', SPOTIFY.login_url())
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        if q.get('error'):
            return self.page('Spotify no dio permiso (%s). Pod&eacute;s cerrar esta pesta&ntilde;a.' % urllib.parse.quote(q['error'][0]))
        try:
            SPOTIFY.callback((q.get('code') or [''])[0], (q.get('state') or [''])[0])
        except Exception as e:
            log('spotify callback:', repr(e))
            return self.page('No pude conectar Spotify: ' + str(e).replace('<', ''))
        return self.page('&iexcl;Listo! Spotify qued&oacute; conectado al Panel. Ya pod&eacute;s cerrar esta pesta&ntilde;a.')

    def page(self, msg):
        h = ('<!doctype html><meta charset="utf-8"><title>ReDeck</title><body style="background:#000;color:#f2f2f2;'
             'font-family:Segoe UI,Arial;display:flex;align-items:center;justify-content:center;height:100vh;margin:0">'
             '<div style="border:2px solid #ff6b3d;border-radius:16px;padding:30px 40px;font-size:22px;max-width:640px;'
             'text-align:center">' + msg + '</div>')
        return self.send_bytes(h.encode('utf-8'), 'text/html; charset=utf-8')

    def set_config(self, b):
        if 'codex_aprobar' in b:
            CFG['codex_aprobar_desde_tablet'] = bool(b['codex_aprobar'])
        if 'aprobar' in b:
            CFG['aprobar_desde_tablet'] = bool(b['aprobar'])
        if 'spotify_client_id' in b and self.is_local():
            cid = re.sub(r'[^0-9a-fA-F]', '', str(b['spotify_client_id']))
            if len(cid) != 32:
                return {'ok': False, 'msg': 'Ese Client ID no parece valido (son 32 letras y numeros)'}
            CFG['spotify_client_id'] = cid
        if 'calendario' in b:
            raw = str(b.get('calendario') or '').strip()
            if raw:
                u = calendario.normalizar_url(raw)
                if not u:
                    return {'ok': False, 'msg': 'Ese enlace no parece de un calendario (tiene que empezar con https://)'}
                CFG['calendarios'] = [u]
            else:
                CFG['calendarios'] = []
            save_config(CFG)
            AGENDA.refrescar()
            return {'ok': True, 'msg': 'Calendario guardado' if raw else 'Calendario quitado'}
        if 'tablero' in b:
            t = b.get('tablero')
            if not isinstance(t, list):
                return {'ok': False, 'msg': 'Tablero inválido'}
            CFG['tablero'] = [str(x)[:20] for x in t if isinstance(x, str) and re.match(r'^[a-z0-9_]+$', x)][:16]
            save_config(CFG)
            return {'ok': True}
        if b.get('ciudad'):
            g = geocode(b['ciudad'])
            if not g:
                return {'ok': False, 'msg': 'No encontre esa ciudad'}
            CFG['ciudad'], CFG['lat'], CFG['lon'] = g
            WEATHER.update({'ok': False, 'msg': 'Cargando clima...'})
            WEATHER_EVT.set()
        save_config(CFG)
        return {'ok': True, 'msg': 'Guardado' + (': ' + CFG['ciudad'] if b.get('ciudad') else '')}

    def state(self, codex_thread=None):
        with CL_LOCK:
            pending = {'claude': [], 'codex': []}
            for r in sorted(PENDING.values(), key=lambda r: r['created']):
                provider = r.get('provider', 'claude')
                if r['decision'] is not None:
                    continue
                view = {k: r.get(k) for k in ('id', 'title', 'detail', 'project', 'can_always', 'tool', 'kind', 'questions')}
                view.update(provider=provider, transport='hook', can_allow=True,
                            left=max(0, int(r['timeout'] - (time.time() - r['created']))))
                pending[provider].append(view)
            hook_done = [{'id': s['id'], 'turn': str(s['n']), 'provider': s.get('provider', 'claude'),
                          'project': s.get('project', ''), 'msg': s.get('msg', ''), 't': s.get('done_t', s['t'])}
                         for s in SESSIONS.values() if s.get('done')]
            sess = sorted((s for s in SESSIONS.values() if s.get('provider') != 'codex'), key=lambda s: -s['t'])
            sess = [{'id': s['id'], 'project': s.get('project', ''), 'status': s.get('status', ''),
                     'msg': s.get('msg', ''), 'done': s.get('done', False), 'n': s.get('n', 0),
                     'ago': int(time.time() - s['t']), 'model': s.get('model', ''), 'effort': s.get('effort', ''),
                     'ctx': s.get('ctx'),
                     'cost': s.get('cost'), 'lines': s.get('lines')} for s in sess[:6]]
            hist = [r for r in HISTORY if r.get('provider') != 'codex'][:10]
            usage = dict(USAGE)
        codex = CODEX.state(codex_thread, include_feed=codex_thread is not None, desktop=self.is_local())
        codex['pending'] += pending['codex']
        return {
            'now': int(time.time()),
            'audio': AUDIO.state,
            'media': MEDIA,
            'stats': STATS,
            'weather': WEATHER,
            'claude': {'pending': pending['claude'], 'sessions': sess, 'history': hist, 'usage': usage, 'live': LIVE.state(),
                       'aprobar': bool(CFG.get('aprobar_desde_tablet', True))},
            'codex': codex, 'hook_done': hook_done,
            'notifs': [n for n in NOTIFS.items[:12]],
            'notifs_ok': NOTIFS.ok,
            'notes_rev': NOTES.data.get('rev', 0),
            'spotify': SPOTIFY.info(),
            'apps': [a['nombre'] for a in CFG.get('apps', [])],
            'sitios': [s['nombre'] for s in CFG.get('sitios', [])],
            'ciudad': CFG.get('ciudad', ''),
            'agenda': AGENDA.state(),
            'tablero': CFG.get('tablero'),
            'pc': os.environ.get('COMPUTERNAME', 'PC'),
            'ui': ui_version(),
            'gamepad': GAMEPAD.state(),
            'addrs': {'lan': net_addrs()['lan'], 'tailscale': net_addrs()['tailscale'],
                      'port': int(CFG.get('puerto', 8770))},
        }


NOTIFS = extras.Notifications(log)
NOTES = extras.Notes(os.path.join(BASE, 'notas.json'))
SPOTIFY = spotify_mod.Spotify(BASE, CFG, log)
AGENDA = calendario.Agenda(CFG, log)
CODEX = CodexPanel(BASE, CFG, log, notify_pending=notify_codex_desktop)


def supervise():
    """Proceso vigilante: corre el servidor y lo vuelve a levantar si se cae."""
    while True:
        t0 = time.time()
        code = subprocess.call([sys.executable, os.path.abspath(__file__), '--child'], cwd=BASE,
                               creationflags=0x08000000)
        log('el servidor se cerro (codigo %s); lo reinicio' % code)
        time.sleep(5 if time.time() - t0 < 15 else 1)


def main():
    if '--child' not in sys.argv:
        return supervise()
    import faulthandler
    crash = open(os.path.join(BASE, 'crash.log'), 'a', encoding='utf-8')
    crash.write('\n=== inicio %s ===\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
    crash.flush()
    faulthandler.enable(crash, all_threads=True)
    import gc
    gc.disable()   # la recoleccion la hace el hilo de audio (ver Audio.run)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # coordenadas reales aunque Windows tenga zoom (125%, 150%...)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass
    port = int(CFG.get('puerto', 8770))
    AUDIO.start()
    NOTIFS.start()
    LIVE.start()
    GAMEPAD.start()
    AGENDA.start()
    threading.Thread(target=SPOTIFY.run, args=(MEDIA,), daemon=True).start()
    for t in (media_thread, stats_thread, weather_thread, ping_thread):
        threading.Thread(target=t, daemon=True).start()
    srv = ThreadingHTTPServer(('0.0.0.0', port), H)
    srv.daemon_threads = True
    msg = 'Panel listo. En el celu abri: http://%s:%d   PIN: %s' % (local_ip(), port, CFG['pin'])
    log(msg)
    print(msg)
    srv.serve_forever()


if __name__ == '__main__':
    main()
