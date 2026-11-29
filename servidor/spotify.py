# -*- coding: utf-8 -*-
"""Conexion con la cuenta de Spotify (Web API, metodo PKCE: no hace falta clave secreta).
Solo se usa para leer la fila de reproduccion y mostrar la siguiente cancion."""
import os, json, time, base64, hashlib, secrets, threading, urllib.request, urllib.parse, urllib.error

REDIRECT = 'http://127.0.0.1:8770/spotify/callback'
SCOPES = 'user-read-playback-state user-read-currently-playing'


class Spotify(object):
    def __init__(self, base, cfg, log):
        self.path = os.path.join(base, 'spotify_token.json')
        self.cfg = cfg
        self.log = log
        self.tok = {}
        self.verifier = None
        self.state = None
        self.err = ''
        self.lock = threading.Lock()
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                self.tok = json.load(f)
        except Exception:
            pass

    # ---------------------------------------------------------------- estado
    def client_id(self):
        return (self.cfg.get('spotify_client_id') or '').strip()

    def info(self):
        return {'configured': bool(self.client_id()), 'connected': bool(self.tok.get('refresh_token')), 'err': self.err}

    # ---------------------------------------------------------------- login
    def login_url(self):
        self.verifier = base64.urlsafe_b64encode(os.urandom(48)).rstrip(b'=').decode()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).rstrip(b'=').decode()
        self.state = secrets.token_urlsafe(16)
        q = {'client_id': self.client_id(), 'response_type': 'code', 'redirect_uri': REDIRECT,
             'code_challenge_method': 'S256', 'code_challenge': challenge, 'scope': SCOPES, 'state': self.state}
        return 'https://accounts.spotify.com/authorize?' + urllib.parse.urlencode(q)

    def _token(self, data):
        req = urllib.request.Request('https://accounts.spotify.com/api/token',
                                     data=urllib.parse.urlencode(data).encode(),
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode('utf-8'))

    def _store(self, d):
        with self.lock:
            self.tok['access_token'] = d['access_token']
            self.tok['expires'] = time.time() + int(d.get('expires_in', 3600)) - 60
            if d.get('refresh_token'):
                self.tok['refresh_token'] = d['refresh_token']
            tmp = self.path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(self.tok, f)
            os.replace(tmp, self.path)

    def callback(self, code, state):
        if not self.state or state != self.state:
            raise ValueError('La autorizacion no coincide. Proba de nuevo desde el principio.')
        d = self._token({'grant_type': 'authorization_code', 'code': code, 'redirect_uri': REDIRECT,
                         'client_id': self.client_id(), 'code_verifier': self.verifier})
        self._store(d)
        self.state = None
        self.err = ''

    def disconnect(self):
        with self.lock:
            self.tok = {}
            try:
                os.remove(self.path)
            except OSError:
                pass

    def _access(self):
        if time.time() > self.tok.get('expires', 0):
            self._store(self._token({'grant_type': 'refresh_token', 'refresh_token': self.tok['refresh_token'],
                                     'client_id': self.client_id()}))
        return self.tok['access_token']

    # ---------------------------------------------------------------- fila
    def queue(self):
        req = urllib.request.Request('https://api.spotify.com/v1/me/player/queue',
                                     headers={'Authorization': 'Bearer ' + self._access()})
        with urllib.request.urlopen(req, timeout=15) as r:
            if r.status == 204:
                return None
            return json.loads(r.read().decode('utf-8') or 'null')

    @staticmethod
    def describe(item):
        if not item:
            return None
        imgs = (item.get('album') or {}).get('images') or item.get('images') or []
        img = None
        if imgs:
            small = sorted(imgs, key=lambda i: i.get('width') or 9999)
            img = next((i['url'] for i in small if (i.get('width') or 0) >= 60), small[-1]['url'])
        artist = ', '.join(a.get('name', '') for a in item.get('artists') or [])
        if not artist and item.get('show'):
            artist = item['show'].get('name', '')
        return {'title': item.get('name', ''), 'artist': artist, 'img': img}

    def run(self, media):
        last_key, last_t = None, 0
        while True:
            time.sleep(3)
            try:
                if not (self.client_id() and self.tok.get('refresh_token')):
                    media['next'] = None
                    continue
                if media.get('app') != 'Spotify':
                    media['next'] = None
                    last_key = None
                    continue
                key = (media.get('title'), media.get('artist'))
                if key == last_key and time.time() - last_t < 20:
                    continue
                q = self.queue()
                items = (q or {}).get('queue') or []
                media['next'] = self.describe(items[0]) if items else None
                last_key, last_t = key, time.time()
                self.err = ''
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    self.tok['expires'] = 0
                elif e.code == 429:
                    time.sleep(int(e.headers.get('Retry-After', '30')))
                elif e.code in (400, 403):
                    self.err = 'Spotify rechazo el pedido (%d)' % e.code
                    self.log('spotify:', e.code, e.read()[:300])
                    time.sleep(60)
            except Exception as e:
                self.err = 'Sin conexion con Spotify'
                self.log('spotify:', repr(e))
                time.sleep(20)
