"""Agenda del panel: lee calendarios en formato iCal (.ics) y arma la lista de los proximos eventos.

Sirve con Google Calendar ("Direccion secreta en formato iCal"), Outlook ("Publicar calendario" -> ICS),
iCloud (calendario publico) o cualquier enlace .ics. Sin librerias extra: el formato se lee a mano.

Repeticiones soportadas (RRULE): DAILY, WEEKLY (con BYDAY), MONTHLY (dia del mes o "2do martes"),
YEARLY, con INTERVAL, COUNT y UNTIL. Tambien EXDATE (dias salteados) y RECURRENCE-ID (un dia movido).
"""
import datetime as dt
import re
import threading
import time
import urllib.request

try:
    import zoneinfo
except Exception:   # Python viejo
    zoneinfo = None

DIAS = {'MO': 0, 'TU': 1, 'WE': 2, 'TH': 3, 'FR': 4, 'SA': 5, 'SU': 6}
MAX_BYTES = 8 * 1024 * 1024
DIAS_ADELANTE = 14


def normalizar_url(u):
    u = (u or '').strip()
    if u.lower().startswith('webcal://'):
        u = 'https://' + u[9:]
    if not re.match(r'^https?://[^\s/]+', u, re.I):
        return None
    return u


# ----------------------------------------------------------------- lectura del archivo
def _lineas(texto):
    """Junta las lineas partidas (en iCal, una linea que empieza con espacio sigue la anterior)."""
    out = []
    for ln in texto.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        if ln[:1] in (' ', '\t') and out:
            out[-1] += ln[1:]
        elif ln:
            out.append(ln)
    return out


def _prop(linea):
    """'DTSTART;TZID=America/X:20260101T100000' -> ('DTSTART', {'TZID': 'America/X'}, '20260101T100000')"""
    m = re.match(r'^([^:;]+)((?:;[^:;=]+=(?:"[^"]*"|[^:;]*))*):(.*)$', linea)
    if not m:
        return None, {}, ''
    params = {}
    for k, v in re.findall(r';([^:;=]+)=("[^"]*"|[^:;]*)', m.group(2)):
        params[k.upper()] = v.strip('"')
    return m.group(1).upper(), params, m.group(3)


def _texto(v):
    return v.replace('\\n', ' ').replace('\\N', ' ').replace('\\,', ',').replace('\\;', ';').replace('\\\\', '\\').strip()


def _offset(s):
    m = re.match(r'^([+-])(\d\d)(\d\d)', s or '')
    if not m:
        return None
    mins = int(m.group(2)) * 60 + int(m.group(3))
    return dt.timezone(dt.timedelta(minutes=mins if m.group(1) == '+' else -mins))


def _zona(nombre, vtz):
    """Zona horaria de un TZID. Primero la base de Python; si no esta, el desfase que trae el propio archivo;
    si tampoco, la hora de la compu (None)."""
    if not nombre:
        return None
    if zoneinfo is not None:
        try:
            return zoneinfo.ZoneInfo(nombre)
        except Exception:
            pass
    return vtz.get(nombre)


def _fecha(v, params, vtz):
    """Devuelve (datetime con zona o None=hora local, es_dia_entero)."""
    v = v.strip()
    if params.get('VALUE') == 'DATE' or re.match(r'^\d{8}$', v):
        d = dt.datetime.strptime(v[:8], '%Y%m%d')
        return d, True
    utc = v.endswith('Z')
    d = dt.datetime.strptime(v.rstrip('Z')[:15], '%Y%m%dT%H%M%S')
    if utc:
        return d.replace(tzinfo=dt.timezone.utc), False
    tz = _zona(params.get('TZID'), vtz)
    return (d.replace(tzinfo=tz) if tz else d), False


def _ts(d):
    if d.tzinfo is None:
        return time.mktime(d.timetuple())
    return d.timestamp()


def leer_ics(texto):
    """Lee el archivo y devuelve la lista de eventos tal como vienen (sin expandir repeticiones)."""
    eventos, vtz = [], {}
    actual, tz_id, en_tz, tz_std = None, None, False, None
    for ln in _lineas(texto):
        nombre, params, valor = _prop(ln)
        if nombre == 'BEGIN' and valor.upper() == 'VTIMEZONE':
            en_tz, tz_id, tz_std = True, None, None
        elif nombre == 'END' and valor.upper() == 'VTIMEZONE':
            if tz_id and tz_std:
                vtz[tz_id] = tz_std
            en_tz = False
        elif en_tz:
            if nombre == 'TZID':
                tz_id = valor
            elif nombre == 'BEGIN' and valor.upper() == 'STANDARD':
                tz_std = tz_std or 'pend'
            elif nombre == 'TZOFFSETTO' and tz_std == 'pend':
                tz_std = _offset(valor)
        elif nombre == 'BEGIN' and valor.upper() == 'VEVENT':
            actual = {'exdates': []}
        elif nombre == 'END' and valor.upper() == 'VEVENT':
            if actual is not None and actual.get('DTSTART'):
                eventos.append(actual)
            actual = None
        elif actual is not None and nombre:
            if nombre == 'EXDATE':
                for parte in valor.split(','):
                    actual['exdates'].append((parte, params))
            elif nombre not in actual:
                actual[nombre] = (valor, params)
    # las zonas del archivo recien se conocen al final: convertir las fechas ahora
    out = []
    for e in eventos:
        try:
            if (e.get('STATUS', ('',))[0] or '').upper() == 'CANCELLED':
                continue
            ini, entero = _fecha(e['DTSTART'][0], e['DTSTART'][1], vtz)
            if e.get('DTEND'):
                fin, _ = _fecha(e['DTEND'][0], e['DTEND'][1], vtz)
            elif e.get('DURATION'):
                fin = ini + _duracion(e['DURATION'][0])
            else:
                fin = ini + (dt.timedelta(days=1) if entero else dt.timedelta(0))
            rid = None
            if e.get('RECURRENCE-ID'):
                rid = _ts(_fecha(e['RECURRENCE-ID'][0], e['RECURRENCE-ID'][1], vtz)[0])
            out.append({
                'uid': e.get('UID', ('',))[0], 'titulo': _texto(e.get('SUMMARY', ('(sin título)',))[0]) or '(sin título)',
                'lugar': _texto(e.get('LOCATION', ('',))[0]), 'ini': ini, 'fin': fin, 'entero': entero,
                'rrule': e.get('RRULE', ('',))[0], 'rid': rid,
                'ex': set(_ts(_fecha(v, p, vtz)[0]) for v, p in e['exdates'] if v),
            })
        except Exception:
            continue
    return out


def _duracion(v):
    m = re.match(r'^([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$', v.strip())
    if not m:
        return dt.timedelta(0)
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return dt.timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)


# ----------------------------------------------------------------- repeticiones
def _sumar_meses(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return y, m


def _nth_dia(y, m, wd, n):
    """El n-esimo dia de semana wd del mes (n<0 cuenta desde el final). None si no existe."""
    if n > 0:
        d = dt.date(y, m, 1)
        d += dt.timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))
        return d if d.month == m else None
    y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
    d = dt.date(y2, m2, 1) - dt.timedelta(days=1)
    d -= dt.timedelta(days=(d.weekday() - wd) % 7 + 7 * (-n - 1))
    return d if d.month == m else None


def ocurrencias(ev, desde, hasta, limite=500):
    """Inicios (datetime) del evento entre desde y hasta (timestamps)."""
    ini = ev['ini']
    if not ev['rrule']:
        t0 = _ts(ini)
        return [ini] if max(_ts(ev['fin']), t0) >= desde and t0 <= hasta else []
    r = dict(p.split('=', 1) for p in ev['rrule'].upper().split(';') if '=' in p)
    freq = r.get('FREQ', '')
    paso = max(1, int(r.get('INTERVAL', '1') or 1))
    cuenta = int(r['COUNT']) if r.get('COUNT', '').isdigit() else None
    hasta_regla = None
    if r.get('UNTIL'):
        try:
            hasta_regla = _ts(_fecha(r['UNTIL'], {}, {})[0])
        except Exception:
            pass
    byday = [(int(x[:-2]) if x[:-2] not in ('', '+') else 0, DIAS[x[-2:]])
             for x in r.get('BYDAY', '').split(',') if x[-2:] in DIAS and re.match(r'^[+-]?\d*$', x[:-2])]
    bymd = [int(x) for x in r.get('BYMONTHDAY', '').split(',') if re.match(r'^-?\d+$', x)]

    def candidatos():
        k = 0
        while True:
            if freq == 'DAILY':
                yield [ini + dt.timedelta(days=k * paso)]
            elif freq == 'WEEKLY':
                base = ini + dt.timedelta(weeks=k * paso)
                if byday:
                    lunes = base - dt.timedelta(days=base.weekday())
                    yield sorted(lunes + dt.timedelta(days=wd) for _, wd in byday)
                else:
                    yield [base]
            elif freq == 'MONTHLY':
                y, m = _sumar_meses(ini, k * paso)
                dias = []
                if byday:
                    for n, wd in byday:
                        if n:
                            d = _nth_dia(y, m, wd, n)
                            if d:
                                dias.append(d)
                        else:
                            d = dt.date(y, m, 1)
                            while d.month == m:
                                if d.weekday() == wd:
                                    dias.append(d)
                                d += dt.timedelta(days=1)
                else:
                    for md in (bymd or [ini.day]):
                        try:
                            if md < 0:
                                y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
                                dias.append(dt.date(y2, m2, 1) + dt.timedelta(days=md))
                            else:
                                dias.append(dt.date(y, m, md))
                        except ValueError:
                            pass
                yield sorted(ini.replace(year=d.year, month=d.month, day=d.day) for d in dias)
            elif freq == 'YEARLY':
                try:
                    yield [ini.replace(year=ini.year + k * paso)]
                except ValueError:   # 29 de febrero
                    yield []
            else:
                yield [ini] if k == 0 else []
                return
            k += 1

    out, n, vueltas = [], 0, 0
    for grupo in candidatos():
        vueltas += 1
        if vueltas > 5000:
            break
        fin_grupo = False
        for d in grupo:
            if d < ini:
                continue
            t = _ts(d)
            if hasta_regla is not None and t > hasta_regla:
                fin_grupo = True
                break
            n += 1
            if cuenta is not None and n > cuenta:
                fin_grupo = True
                break
            if t > hasta:
                fin_grupo = True
                break
            dur = _ts(ev['fin']) - _ts(ev['ini'])
            if t + max(dur, 0) >= desde and t not in ev['ex']:
                out.append(d)
                if len(out) >= limite:
                    return out
        if fin_grupo:
            break
    return out


def proximos(eventos, ahora=None, dias=DIAS_ADELANTE, cal=0):
    ahora = ahora or time.time()
    hoy = dt.datetime.fromtimestamp(ahora).replace(hour=0, minute=0, second=0, microsecond=0)
    desde, hasta = _ts(hoy), _ts(hoy + dt.timedelta(days=dias))
    movidos = set((e['uid'], e['rid']) for e in eventos if e['rid'] is not None)
    out = []
    for e in eventos:
        dur = _ts(e['fin']) - _ts(e['ini'])
        if e['rid'] is not None:
            starts = ocurrencias(dict(e, rrule=''), desde, hasta)
        else:
            starts = ocurrencias(e, desde, hasta)
        for d in starts:
            t = _ts(d)
            if e['rid'] is None and (e['uid'], t) in movidos:
                continue
            fin = t + max(dur, 0)
            if e['entero']:
                fin = t + max(dur, 86400)
            if fin <= ahora and not e['entero']:
                continue
            if e['entero'] and fin <= desde:
                continue
            out.append({'t': int(t), 'fin': int(fin), 'entero': e['entero'], 'titulo': e['titulo'][:120],
                        'lugar': e['lugar'][:80], 'cal': cal})
    out.sort(key=lambda x: (x['t'], not x['entero']))
    return out


# ----------------------------------------------------------------- hilo que mantiene la agenda al dia
class Agenda(threading.Thread):
    CADA = 600   # segundos entre descargas

    def __init__(self, cfg, log):
        threading.Thread.__init__(self, daemon=True)
        self.cfg, self.log = cfg, log
        self.evt = threading.Event()
        self.cache = []        # eventos leidos de cada calendario
        self.estado = {'ok': False, 'configurado': False, 'msg': 'Sin calendario', 'eventos': [], 'act': 0}
        self._calc = (0, None)   # (cuando, resultado): se recalcula cada 30 s, no en cada pedido

    def urls(self):
        u = self.cfg.get('calendarios') or []
        return [x for x in u if isinstance(x, str)][:5]

    def refrescar(self):
        self._calc = (0, None)
        self.evt.set()

    def run(self):
        while True:
            urls = self.urls()
            if not urls:
                self.cache = []
                self._calc = (0, None)
                self.estado = {'ok': True, 'configurado': False, 'msg': 'Sin calendario', 'eventos': [], 'act': 0}
            else:
                todos, errores = [], []
                for i, u in enumerate(urls):
                    try:
                        req = urllib.request.Request(u, headers={'User-Agent': 'ReDeck/1.0'})
                        with urllib.request.urlopen(req, timeout=20) as r:
                            data = r.read(MAX_BYTES + 1)
                        if len(data) > MAX_BYTES:
                            raise ValueError('el calendario es demasiado grande')
                        texto = data.decode('utf-8', 'replace')
                        if 'BEGIN:VCALENDAR' not in texto[:4000].upper():
                            raise ValueError('ese enlace no es un calendario iCal')
                        todos.append((i, leer_ics(texto)))
                    except Exception as e:
                        errores.append(str(e)[:120])
                        self.log('agenda:', repr(e))
                self.cache = todos
                self._calc = (0, None)
                self.estado = {'ok': not errores or bool(todos), 'configurado': True,
                               'msg': ('No pude leer el calendario: ' + errores[0]) if errores else '',
                               'eventos': [], 'act': int(time.time())}
            self.evt.wait(self.CADA)
            self.evt.clear()

    def state(self):
        """Lo que va al celu. Se recalcula cada 30 s para que 'ahora' y 'hoy' esten al dia."""
        t, res = self._calc
        if res is not None and time.time() - t < 30:
            return res
        ev = []
        try:
            for i, lista in self.cache:
                ev.extend(proximos(lista, cal=i))
            ev.sort(key=lambda x: (x['t'], not x['entero']))
        except Exception as e:
            self.log('agenda state:', repr(e))
        res = dict(self.estado, eventos=ev[:40])
        self._calc = (time.time(), res)
        return res
