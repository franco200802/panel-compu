"""Cliente local de Codex App Server para sesiones del Panel y de Codex compartido."""
import base64
import hashlib
import json
import os
import queue
import shutil
import struct
import subprocess
import threading
import time
import uuid
from pathlib import Path


class CodexError(Exception):
    pass


class ProxyStream:
    """WebSocket sobre el socket privado de Codex, mediante su proxy oficial."""
    def __init__(self, process):
        self.source, self.sink = process.stdout, process.stdin
        self.lock = threading.Lock()
        key = base64.b64encode(os.urandom(16))
        self.sink.write(b'GET / HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\n'
                        b'Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: ' + key + b'\r\n\r\n')
        self.sink.flush()
        status = self.source.readline(4096)
        headers = {}
        while True:
            line = self.source.readline(4096)
            if line in (b'', b'\r\n'):
                break
            name, sep, value = line.partition(b':')
            if sep:
                headers[name.lower()] = value.strip()
        expected = base64.b64encode(hashlib.sha1(key + b'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest())
        if not status.startswith(b'HTTP/1.1 101 ') or headers.get(b'sec-websocket-accept') != expected:
            raise CodexError('El socket compartido de Codex no aceptó la conexión')

    def send(self, payload, opcode=1):
        length = len(payload)
        if length < 126:
            header = bytes([0x80 | opcode, 0x80 | length])
        elif length <= 65535:
            header = bytes([0x80 | opcode, 0xfe]) + struct.pack('!H', length)
        else:
            header = bytes([0x80 | opcode, 0xff]) + struct.pack('!Q', length)
        mask = os.urandom(4)
        with self.lock:
            self.sink.write(header + mask + bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload)))
            self.sink.flush()

    def __iter__(self):
        message = bytearray()
        while True:
            header = self.source.read(2)
            if len(header) < 2:
                return
            first, second = header
            if first & 0x70 or second & 0x80:
                raise CodexError('El socket de Codex envió un mensaje inválido')
            opcode, length = first & 15, second & 127
            if length in (126, 127):
                size = 2 if length == 126 else 8
                extended = self.source.read(size)
                if len(extended) != size:
                    return
                length = int.from_bytes(extended, 'big')
            if length + len(message) > 32 * 1024 * 1024:
                raise CodexError('El socket de Codex envió un mensaje demasiado grande')
            payload = self.source.read(length)
            if len(payload) != length or opcode == 8:
                return
            if opcode == 9:
                self.send(payload, opcode=10)
            elif opcode in (0, 1):
                message.extend(payload)
                if first & 0x80:
                    yield bytes(message)
                    message.clear()


class AppServer:
    def __init__(self, cwd, on_message, on_close, shared=False):
        executable = shutil.which('codex.exe') or shutil.which('codex.cmd')
        if not executable:
            raise CodexError('No encontré Codex CLI en el PATH de la compu')
        # Los argumentos son fijos incluso si Windows abre el lanzador de npm con cmd.
        self.shared = shared
        self.process = subprocess.Popen(
            [executable, 'app-server'] + (['proxy'] if shared else []), cwd=cwd,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.lock = threading.Lock()
        self.requests = {}
        self.sequence = 0
        self.closed = False
        self.ready = threading.Event()
        self.proxy = None
        self.on_message = on_message
        self.on_close = on_close

    def start(self):
        threading.Thread(target=self._read, daemon=True).start()
        if not self.ready.wait(timeout=3) or self.closed:
            raise CodexError('No pude conectar con el servidor de Codex')
        self.request('initialize', {
            'clientInfo': {'name': 'panel-compu', 'title': 'Panel Compu', 'version': '1.0'},
            'capabilities': {'experimentalApi': True},
        }, timeout=3 if self.shared else 9)
        self.write({'method': 'initialized'})

    def write(self, message):
        try:
            wire = json.dumps(message, ensure_ascii=False).encode('utf-8')
            with self.lock:
                if self.proxy:
                    self.proxy.send(wire)
                else:
                    self.process.stdin.write(wire + b'\n')
                    self.process.stdin.flush()
        except (OSError, ValueError) as exc:
            raise CodexError('Se desconectó Codex') from exc

    def request(self, method, params=None, timeout=9):
        reply = queue.Queue(1)
        with self.lock:
            if self.closed:
                raise CodexError('Se desconectó Codex')
            self.sequence += 1
            rid = self.sequence
            self.requests[rid] = reply
        try:
            msg = {'id': rid, 'method': method, 'params': params or {}}
            self.write(msg)
            try:
                response = reply.get(timeout=timeout)
            except queue.Empty as exc:
                raise CodexError('Codex tardó en responder a ' + method) from exc
            if 'error' in response:
                raise CodexError(response['error'].get('message') or 'Codex devolvió un error')
            return response.get('result') or {}
        finally:
            with self.lock:
                self.requests.pop(rid, None)

    def _read(self):
        try:
            if self.shared:
                self.proxy = ProxyStream(self.process)
            self.ready.set()
            source = self.proxy if self.shared else self.process.stdout
            for line in source:
                try:
                    message = json.loads(line)
                except (ValueError, UnicodeError):
                    continue
                if 'method' in message:
                    self.on_message(self, message)
                elif 'id' in message:
                    with self.lock:
                        reply = self.requests.pop(message['id'], None)
                        if reply:
                            reply.put_nowait(message)
        except (OSError, CodexError):
            pass
        finally:
            with self.lock:
                self.closed = True
                for reply in self.requests.values():
                    reply.put_nowait({'error': {'message': 'Se desconectó Codex'}})
                self.requests.clear()
            self.ready.set()
            self.on_close(self)

    def close(self):
        with self.lock:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait()


APPROVALS = {
    'item/commandExecution/requestApproval': 'Ejecutar comando',
    'item/fileChange/requestApproval': 'Modificar archivos',
    'item/permissions/requestApproval': 'Conceder permisos',
}
TURN_STATES = {'completed': 'Terminó', 'interrupted': 'Interrumpido', 'failed': 'Falló'}
IMPLEMENT_PLAN = 'Implementá el plan propuesto en esta sesión.'


class CodexPanel:
    def __init__(self, base, config, log, notify_pending=None):
        self.config = config
        self.base = Path(base)
        self.log = log
        self.notify_pending = notify_pending
        self.path = self.base / 'codex-panel.json'
        self.lock = threading.RLock()
        self.operations = threading.Lock()
        self.client = None
        self.models = []
        self.usage = []
        self.remote = 'disabled'
        self.requests = {}
        self.sessions = {}
        self.error = ''
        try:
            for row in json.loads(self.path.read_text(encoding='utf-8')):
                if isinstance(row, dict) and isinstance(row.get('id'), str):
                    self.sessions[row['id']] = self._session(row)
        except (OSError, ValueError, TypeError):
            pass

    def _workspace(self):
        default = self.base.parent if self.base.name == 'servidor' else self.base
        configured = self.config.get('codex_carpeta')
        if isinstance(configured, str) and configured.strip():
            return os.path.abspath(os.path.expanduser(os.path.expandvars(configured)))
        return str(default)

    @staticmethod
    def _session(thread):
        return {
            'id': thread['id'], 'cwd': thread.get('cwd', ''), 'name': thread.get('name') or '',
            'model': thread.get('model') or '', 'effort': thread.get('effort') or thread.get('reasoningEffort') or '',
            'status': 'Lista', 'turn': None, 'done': None, 'loaded': False, 'external': False,
            'items': {}, 'plan': None, 'steps': [], 'context': None, 'tokens': None, 'lines': None,
        }

    def _save(self):
        rows = [{k: s[k] for k in ('id', 'cwd', 'name', 'model', 'effort')}
                for s in self.sessions.values() if not s['external']]
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        tmp.replace(self.path)

    def state(self, selected=None, include_feed=True, desktop=False):
        with self.lock:
            sessions = list(self.sessions.values())[::-1]
            current = self.sessions.get(selected) or next((s for s in sessions if not s['external']), None)
            pending, waiting_on_pc = [], set()
            for request in self.requests.values():
                if request.get('sent'):
                    continue
                on_pc = self._desktop_only(request)
                if on_pc:
                    waiting_on_pc.add(request['thread'])
                if desktop or not on_pc:
                    view = dict(request['view'])
                    view['left'] = None if desktop else max(0, int(request['deadline'] - time.monotonic()))
                    pending.append(view)
            for session in sessions:
                plan = session['plan']
                if not session['loaded'] or session['turn'] or not plan or 'deadline' not in plan:
                    continue
                on_pc = self._desktop_only(plan)
                if on_pc:
                    waiting_on_pc.add(session['id'])
                if desktop or not on_pc:
                    pending.append({'id': 'codex-plan-' + session['id'] + '-' + plan['id'],
                                    'provider': 'codex', 'project': session['name'], 'kind': 'plan',
                                    'title': 'Aprobar el plan', 'detail': plan['text'],
                                    'thread': session['id'], 'plan': plan['id'],
                                    'left': None if desktop else max(0, int(plan['deadline'] - time.monotonic()))})
            rows = [{**{k: s[k] for k in ('id', 'name', 'status', 'done')},
                     'project': Path(s['cwd']).name, 'waiting_pc': s['id'] in waiting_on_pc} for s in sessions]
            feed = None
            if current and include_feed:
                feed = {k: current[k] for k in ('id', 'cwd', 'model', 'effort', 'status', 'turn', 'plan', 'steps', 'context', 'loaded', 'tokens', 'lines')}
                if feed['plan']:
                    plan = feed['plan']
                    feed['plan'] = {'id': plan['id'], 'text': plan['text'],
                                    'can_review': desktop or not self._desktop_only(plan)}
                items, remaining = [], 45000
                for item in reversed(list(current['items'].values())[-35:]):
                    items.append(item)
                    remaining -= len(item['text'])
                    if remaining <= 0:
                        break
                feed['items'] = items[::-1]
            return {
                'connected': bool(self.client), 'shared': bool(getattr(self.client, 'shared', False)),
                'error': self.error, 'sessions': rows, 'current': feed,
                'models': self.models, 'usage': self.usage, 'workspace': self._workspace(),
                'pending': pending, 'waiting_pc': bool(waiting_on_pc),
                'aprobar': bool(self.config.get('codex_aprobar_desde_tablet', True)),
                'desktop': desktop, 'remote': self.remote,
            }

    def _desktop_only(self, request):
        return (request.get('desktop_only') or time.monotonic() >= request.get('deadline', float('inf'))
                or not self.config.get('codex_aprobar_desde_tablet', True))

    def handles_session(self, sid):
        with self.lock:
            return bool(self.client and self.sessions.get(sid, {}).get('loaded'))

    def _connect(self):
        with self.lock:
            if self.client:
                return self.client
            self.error = ''
        cwd = self._workspace()
        if not os.path.isdir(cwd):
            raise CodexError('La carpeta de Codex no existe: ' + cwd)
        home = Path(os.environ.get('CODEX_HOME') or (Path(os.path.expanduser('~')) / '.codex'))
        socket_path = home / 'app-server-control' / 'app-server-control.sock'
        try:
            reuse_daemon = socket_path.exists()
        except OSError:
            reuse_daemon = False
        for shared in (True, False) if reuse_daemon else (False,):
            client = AppServer(cwd, self._event, self._disconnected, shared)
            with self.lock:
                self.client = client
            try:
                client.start()
                self._models(client)
            except (CodexError, OSError):
                client.close()
                self._disconnected(client)
                if not shared:
                    raise
            else:
                break
        threading.Thread(target=self._refresh_account, args=(client,), daemon=True).start()
        if client.shared:
            threading.Thread(target=self._watch_shared, args=(client,), daemon=True).start()
        return client

    def _watch_shared(self, client):
        while not client.closed:
            try:
                rows = client.request('thread/loaded/list', {'limit': 30}).get('data', [])
                with self.lock:
                    if self.client is not client:
                        return
                    known = set(self.sessions)
                    for sid, session in list(self.sessions.items()):
                        if session['external'] and not session['loaded'] and sid not in rows:
                            del self.sessions[sid]
                for sid in rows:
                    if sid in known:
                        continue
                    thread = client.request('thread/read', {'threadId': sid, 'includeTurns': False}).get('thread')
                    if not thread or thread.get('ephemeral'):
                        continue
                    active = (thread.get('status') or {}).get('type') == 'active'
                    if not active and not thread.get('preview'):
                        continue
                    session = self._session(thread)
                    session['name'] = (thread.get('name') or thread.get('preview') or 'Sesión de la compu')[:100]
                    session['external'] = True
                    if active:
                        session['status'] = 'Trabajando'
                    with self.lock:
                        if self.client is not client:
                            return
                        self.sessions.setdefault(sid, session)
            except (CodexError, OSError) as exc:
                self.log('leyendo sesiones de Codex:', str(exc))
            time.sleep(5)

    def _models(self, client):
        response = client.request('model/list')
        models = [{
            'id': m['model'], 'name': m['displayName'], 'default': m['isDefault'],
            'effort': m['defaultReasoningEffort'],
            'efforts': [row['reasoningEffort'] for row in m['supportedReasoningEfforts']],
        } for m in response.get('data', []) if not m.get('hidden')]
        with self.lock:
            if client is self.client:
                self.models = models

    def _refresh_account(self, client):
        try:
            result = client.request('account/rateLimits/read')
        except CodexError:
            pass
        else:
            self._rate_limits(client, result.get('rateLimits') or {})
        try:
            result = client.request('remoteControl/status/read')
        except CodexError:
            pass
        else:
            self._remote_status(client, result)

    def _remote_status(self, client, data):
        with self.lock:
            if client is self.client and data.get('status'):
                self.remote = data['status']

    def _rate_limits(self, client, limits):
        windows = []
        for key in ('primary', 'secondary'):
            limit = limits.get(key)
            if limit and isinstance(limit.get('usedPercent'), (int, float)):
                windows.append({'pct': min(100, max(0, round(limit['usedPercent']))),
                                'resets': limit.get('resetsAt'), 'minutes': limit.get('windowDurationMins')})
        with self.lock:
            if client is self.client and windows:
                self.usage = windows

    def _disconnected(self, client):
        with self.lock:
            if client is not self.client:
                return
            self.client = None
            self.requests.clear()
            self.remote = 'disabled'
            for sid, s in list(self.sessions.items()):
                if s['external']:
                    del self.sessions[sid]
                else:
                    s.update(loaded=False, turn=None, status='Desconectada', steps=[])

    def action(self, body, desktop=False):
        if not isinstance(body, dict):
            return {'ok': False, 'msg': 'Acción de Codex inválida'}
        try:
            with self.operations:
                return self._action(body, desktop)
        except (CodexError, OSError) as exc:
            with self.lock:
                if not self.client:
                    self.error = str(exc)
            return {'ok': False, 'msg': str(exc)}

    def _action(self, body, desktop):
        action = body.get('action')
        if action == 'answer':
            return self._answer(body, desktop)
        if action == 'desktop_open':
            return {'ok': True, 'pc': True, 'msg': 'Abriendo el Panel de Codex en la compu'}
        if action in ('remote_enable', 'remote_disable', 'remote_pair'):
            client = self._connect()
            method = {'remote_enable': 'remoteControl/enable', 'remote_disable': 'remoteControl/disable',
                      'remote_pair': 'remoteControl/pairing/start'}[action]
            result = client.request(method)
            self._remote_status(client, result)
            if action == 'remote_pair':
                code = result.get('manualPairingCode') or result.get('pairingCode')
                if not code:
                    raise CodexError('Codex no devolvió un código de vinculación')
                return {'ok': True, 'code': code, 'expires': result.get('expiresAt')}
            return {'ok': True, 'remote': self.remote}
        if action not in ('connect', 'new', 'resume', 'prompt', 'approve_plan', 'revise_plan', 'plan_pc', 'interrupt', 'dismiss'):
            raise CodexError('Acción de Codex desconocida')
        text = body.get('text', '')
        if action == 'prompt' and (not isinstance(text, str) or not text.strip() or len(text) > 12000):
            raise CodexError('Escribí un pedido de hasta 12.000 caracteres')
        sid = body.get('thread')
        if action in ('connect', 'new') or (action == 'prompt' and sid is None):
            client = self._connect()
            if action == 'connect':
                return {'ok': True}
            session = self._start_thread(client)
            sid = session['id']
            if action == 'new':
                return {'ok': True, 'thread': sid}

        with self.lock:
            session = self.sessions.get(sid) if isinstance(sid, str) else None
            if session is None:
                raise CodexError('Elegí una sesión de Codex')
            if action == 'dismiss':
                if session['done'] and session['done']['id'] == body.get('turn'):
                    session['done'] = None
                return {'ok': True}
            turn = session['turn']
            plan = session['plan']
            if action in ('approve_plan', 'revise_plan', 'plan_pc'):
                if not plan or turn or plan['id'] != body.get('plan'):
                    raise CodexError('Ese plan ya no está pendiente')
                if action == 'plan_pc':
                    plan['desktop_only'] = True
                    return {'ok': True, 'pc': True}
                if not desktop and self._desktop_only(plan):
                    raise CodexError('Revisá el plan desde el Panel en la compu')
        if action == 'interrupt':
            if not turn:
                raise CodexError('Codex ya terminó este pedido')
            self._connect().request('turn/interrupt', {'threadId': sid, 'turnId': turn})
            return {'ok': True}
        client = self._connect()
        if not session['loaded']:
            params = {'threadId': sid}
            if getattr(client, 'shared', False):
                params.update(excludeTurns=True, initialTurnsPage={'limit': 10, 'sortDirection': 'desc', 'itemsView': 'full'})
            try:
                result = client.request('thread/resume', params)
            except CodexError as exc:
                if session['external'] or session['name'] != 'Sesión nueva' or 'no rollout found' not in str(exc).lower():
                    raise
                # Codex todavía no había persistido esta sesión vacía cuando se reinició.
                session = self._start_thread(client, session['cwd'], replace_id=sid)
                sid = session['id']
            else:
                with self.lock:
                    self._load_thread(session, result)
        if action == 'resume':
            return {'ok': True, 'thread': sid}
        if action == 'prompt' and session['turn']:
            client.request('turn/steer', {'threadId': sid, 'expectedTurnId': session['turn'],
                                          'input': [{'type': 'text', 'text': text.strip(), 'text_elements': []}]})
            return {'ok': True, 'thread': sid}
        if session['turn'] or session['status'] == 'Trabajando':
            raise CodexError('Esperá a que termine el pedido actual')

        model, effort = self._turn_settings(session, body)
        mode = 'plan' if action == 'revise_plan' or (action == 'prompt' and body.get('mode') == 'plan') else 'default'
        if action == 'approve_plan':
            text = IMPLEMENT_PLAN + '\n\n' + plan['text']
        elif action == 'revise_plan':
            feedback = body.get('msg')
            feedback = feedback.strip()[:4000] if isinstance(feedback, str) else ''
            text = 'Revisá el plan propuesto y prepará una versión ajustada.'
            if feedback:
                text += '\n\n' + feedback
        params = {'threadId': sid, 'input': [{'type': 'text', 'text': text.strip(), 'text_elements': []}]}
        if model:
            params['collaborationMode'] = {'mode': mode, 'settings': {
                'model': model, 'reasoning_effort': effort or None, 'developer_instructions': None,
            }}
        elif mode == 'plan':
            raise CodexError('Elegí un modelo antes de usar el modo Plan')
        with self.lock:
            previous_plan = session['plan']
            session.update(status='Trabajando', plan=None, steps=[], done=None, lines=None)
        try:
            result = client.request('turn/start', params)
        except CodexError:
            with self.lock:
                if not session['turn'] and session['status'] == 'Trabajando':
                    session.update(status='Lista', plan=previous_plan)
            raise
        with self.lock:
            turn_info = result.get('turn') or {}
            if session['status'] == 'Trabajando' and not session['turn']:
                session['turn'] = turn_info.get('id')
            session.update(model=model, effort=effort)
            try:
                self._save()
            except OSError as exc:
                self.log('guardando ajustes de Codex:', str(exc))
        return {'ok': True, 'thread': sid}

    def _start_thread(self, client, cwd=None, replace_id=None):
        result = client.request('thread/start', {'cwd': cwd or self._workspace()})
        session = self._session(result['thread'])
        with self.lock:
            if replace_id:
                self.sessions.pop(replace_id, None)
            self.sessions[session['id']] = session
            self._load_thread(session, result)
        return session

    def _turn_settings(self, session, body):
        requested = body.get('model')
        model = next((m for m in self.models if m['id'] == requested), None)
        if requested and model is None:
            raise CodexError('Ese modelo ya no está disponible')
        if model is None:
            model = next((m for m in self.models if m['id'] == session['model']), None)
        if model is None:
            return session['model'], session['effort']
        effort = body.get('effort') or session['effort']
        if effort not in model['efforts']:
            effort = model['effort']
        return model['id'], effort

    def _load_thread(self, session, result):
        thread = result['thread']
        items = session['items']
        page = result.get('initialTurnsPage')
        turns = list(reversed(page.get('data', []))) if page else thread.get('turns', [])
        if turns and not session['turn']:
            items.clear()
            for turn in turns[-10:]:
                session['plan'] = None
                for item in turn.get('items', []):
                    self._item(session, item, True)
                if turn.get('status') != 'completed':
                    session['plan'] = None
        name = thread.get('name') or thread.get('preview') or session['name'] or 'Sesión nueva'
        session.update(cwd=thread.get('cwd', session['cwd']), name=name[:100], loaded=True,
                       model=result.get('model') or session['model'],
                       effort=result.get('reasoningEffort') or session['effort'])
        if not session['turn']:
            active_turn = next((t for t in reversed(turns) if t.get('status') == 'inProgress'), None)
            if active_turn:
                session.update(turn=active_turn['id'], status='Trabajando')
            elif (thread.get('status') or {}).get('type') == 'active':
                session['status'] = 'Trabajando'
            else:
                session['status'] = 'Lista'
        self._save()

    def _event(self, client, message):
        try:
            if self._handle_event(client, message) and self.notify_pending:
                self.notify_pending()
        except (CodexError, OSError, TypeError, KeyError, ValueError) as exc:
            self.log('evento de Codex:', message.get('method'), str(exc))

    def _handle_event(self, client, message):
        method, p = message['method'], message.get('params') or {}
        with self.lock:
            if client is not self.client:
                return
            session = self.sessions.get(p.get('threadId'))
            if 'id' in message:
                return self._request(client, message['id'], method, p, session)
            elif method == 'account/rateLimits/updated':
                self._rate_limits(client, p.get('rateLimits') or {})
            elif method == 'remoteControl/status/changed':
                self._remote_status(client, p)
            elif method == 'serverRequest/resolved':
                for key, request in list(self.requests.items()):
                    if request['rid'] == p.get('requestId'):
                        del self.requests[key]
            elif session:
                return self._thread_event(session, method, p)

    def _thread_event(self, s, method, p):
        if method == 'turn/started':
            if s['turn'] != p['turn']['id']:
                s['plan'] = None
            s.update(turn=p['turn']['id'], status='Trabajando', steps=[])
        elif method == 'turn/completed':
            turn = p['turn']
            status = TURN_STATES.get(turn.get('status'), 'Lista')
            if s['turn'] and turn['id'] != s['turn']:
                return
            for item in turn.get('items') or []:
                self._item(s, item, True)
            if status != 'Terminó':
                s['plan'] = None
            elif s['plan']:
                s['plan']['deadline'] = time.monotonic() + 300
                s['plan']['desktop_only'] = not self.config.get('codex_aprobar_desde_tablet', True)
            s.update(turn=None, status=status, done={'id': turn['id'], 'status': status, 't': time.time()})
            error = (turn.get('error') or {}).get('message')
            if error:
                self._entry(s, turn['id'], 'error', error)
            for key, request in list(self.requests.items()):
                if request['thread'] == s['id'] and request['turn'] == turn['id']:
                    del self.requests[key]
            return s['loaded'] and s['plan'] is not None
        elif method in ('item/started', 'item/completed'):
            self._item(s, p['item'], method == 'item/completed')
        elif method in ('item/agentMessage/delta', 'item/plan/delta', 'item/commandExecution/outputDelta'):
            kinds = {'item/agentMessage/delta': 'text', 'item/plan/delta': 'plan', 'item/commandExecution/outputDelta': 'tool'}
            key = p['itemId']
            previous = s['items'].get(key, {}).get('text', '')
            self._entry(s, key, kinds[method], previous + p['delta'])
        elif method == 'turn/plan/updated':
            s['steps'] = [{'text': row['step'], 'status': row['status']} for row in p.get('plan', [])][:12]
        elif method == 'thread/tokenUsage/updated':
            usage = p.get('tokenUsage') or {}
            window = usage.get('modelContextWindow') or 0
            if window > 0:
                s['context'] = min(100, round((usage.get('last') or {}).get('totalTokens', 0) * 100 / window))
            s['tokens'] = (usage.get('total') or {}).get('totalTokens')
        elif method == 'turn/diff/updated':
            added, removed, in_hunk = 0, 0, False
            for line in p.get('diff', '').splitlines():
                if line.startswith('diff --git'):
                    in_hunk = False
                elif line.startswith('@@'):
                    in_hunk = True
                elif in_hunk:
                    added += line.startswith('+')
                    removed += line.startswith('-')
            s['lines'] = [added, removed]
        elif method == 'thread/status/changed' and s['external'] and not s['turn']:
            status = (p.get('status') or {}).get('type')
            if status == 'active':
                s['status'] = 'Trabajando'
            elif s['status'] == 'Trabajando':
                s['status'] = 'Lista'

    def _item(self, s, item, complete):
        kind, key = item.get('type'), item.get('id')
        if kind == 'userMessage':
            value = '\n'.join(p['text'] for p in item.get('content', []) if p.get('type') == 'text')
            if not s['name'] or s['name'] == 'Sesión nueva':
                s['name'] = value.split('\n', 1)[0][:100] or 'Sesión nueva'
            self._entry(s, key, 'user', value)
        elif kind in ('agentMessage', 'plan'):
            value = item.get('text')
            if value:
                self._entry(s, key, 'plan' if kind == 'plan' else 'text', value)
                if complete and kind == 'plan':
                    s['plan'] = {'id': key, 'text': value}
        elif kind == 'commandExecution':
            output = item.get('aggregatedOutput')
            if output or key not in s['items']:
                command = item.get('command') or 'Ejecutar comando'
                self._entry(s, key, 'tool', command + ('\n' + output[-2200:] if output else ''))
        elif kind == 'fileChange':
            paths = '\n'.join(c['path'] for c in item.get('changes', []))
            self._entry(s, key, 'tool', 'Archivos modificados\n' + paths)
        elif kind in ('mcpToolCall', 'dynamicToolCall', 'webSearch'):
            self._entry(s, key, 'tool', str(item.get('tool') or item.get('query') or 'Herramienta'))

    @staticmethod
    def _entry(s, key, kind, value):
        if key and value:
            s['items'][key] = {'id': key, 'kind': kind, 'text': value[:7000]}
            while len(s['items']) > 45:
                s['items'].pop(next(iter(s['items'])))

    def _request(self, client, rid, method, p, session):
        question = method == 'item/tool/requestUserInput'
        if not session or not (method in APPROVALS or question):
            if getattr(client, 'shared', False) and (not session or session['external']):
                return
            client.write({'id': rid, 'error': {'code': -32601, 'message': 'Solicitud no disponible en Panel Compu'}})
            return
        if any(request['rid'] == rid for request in self.requests.values()):
            return
        key = 'codex-' + uuid.uuid4().hex
        view = {'id': key, 'provider': 'codex', 'project': session['name'],
                'kind': 'question' if question else 'perm', 'title': APPROVALS.get(method, 'Codex te pregunta')}
        if question:
            view['questions'] = [{
                'id': q['id'], 'question': q['question'], 'header': q['header'],
                'secret': bool(q.get('isSecret')), 'options': q.get('options') or [],
            } for q in p.get('questions', [])]
        else:
            details = [p.get('reason'), p.get('command'), p.get('cwd') or p.get('grantRoot')]
            network = p.get('networkApprovalContext')
            if network:
                view['title'] = 'Acceso a la red'
                details = [p.get('reason'), str(network.get('protocol') or '') + ' · ' + str(network.get('host') or '')]
            if method == 'item/fileChange/requestApproval':
                details.append(session['items'].get(p.get('itemId'), {}).get('text'))
            if p.get('permissions') or p.get('additionalPermissions'):
                details.append(json.dumps(p.get('permissions') or p['additionalPermissions'], ensure_ascii=False, indent=2))
            decisions = p.get('availableDecisions')
            view['can_allow'] = decisions is None or 'accept' in decisions
            view['can_always'] = method != 'item/permissions/requestApproval' and (
                decisions is None or 'acceptForSession' in decisions)
            if method == 'item/commandExecution/requestApproval':
                persistent = next((d for d in decisions or [] if isinstance(d, dict)
                                   and d.get('acceptWithExecpolicyAmendment')), None)
                if decisions is None and p.get('proposedExecpolicyAmendment'):
                    persistent = {'acceptWithExecpolicyAmendment': {
                        'execpolicy_amendment': p['proposedExecpolicyAmendment'],
                    }}
                if persistent:
                    prefix = persistent['acceptWithExecpolicyAmendment'].get('execpolicy_amendment')
                    if isinstance(prefix, list) and prefix and all(isinstance(v, str) for v in prefix):
                        p['panel_persistent_decision'] = persistent
                        view['can_persist'] = True
                        details.append('Regla que quedará guardada\n' + json.dumps(prefix, ensure_ascii=False))
            view['detail'] = '\n\n'.join(str(v) for v in details if v)
        timeout = 300 if question else self.config.get('codex_espera_segundos', 90)
        if not isinstance(timeout, (int, float)) or not 0 < timeout <= 3600:
            timeout = 90
        self.requests[key] = {'view': view, 'method': method, 'rid': rid, 'thread': session['id'],
                              'turn': p.get('turnId'), 'params': p, 'deadline': time.monotonic() + timeout,
                              'desktop_only': not self.config.get('codex_aprobar_desde_tablet', True)}
        return True

    def _answer(self, body, desktop):
        key = body.get('id')
        decision = body.get('d')
        with self.lock:
            req = self.requests.get(key) if isinstance(key, str) else None
            if not req or req.get('sent') or not self.client:
                raise CodexError('Ese pedido ya no está pendiente')
            if decision == 'pc':
                req['desktop_only'] = True
                return {'ok': True, 'pc': True}
            if not desktop and self._desktop_only(req):
                raise CodexError('Respondé este pedido desde el Panel en la compu')
            client = self.client
            view = req['view']
            if view['kind'] == 'question':
                values = body.get('answers')
                if decision != 'answer' or not isinstance(values, dict):
                    raise CodexError('Elegí una respuesta')
                answers = {}
                for q in view['questions']:
                    value = values.get(q['id'])
                    if not isinstance(value, str) or not value.strip():
                        raise CodexError('Completá todas las respuestas')
                    answers[q['id']] = {'answers': [value[:4000]]}
                result = {'answers': answers}
            else:
                choices = {'allow': 'accept', 'always': 'acceptForSession', 'deny': 'decline',
                           'persist': req['params'].get('panel_persistent_decision')}
                if (not isinstance(decision, str) or not choices.get(decision)
                        or (decision == 'always' and not view['can_always'])
                        or (decision == 'allow' and not view['can_allow'])):
                    raise CodexError('Ese permiso no admite esa respuesta')
                if req['method'] == 'item/permissions/requestApproval':
                    result = {'permissions': (req['params'].get('permissions') or {}) if decision == 'allow' else {},
                              'scope': 'turn'}
                else:
                    permitted = req['params'].get('availableDecisions')
                    value = choices[decision]
                    if decision == 'deny' and permitted is not None and value not in permitted:
                        value = 'cancel'
                    result = {'decision': value}
            client.write({'id': req['rid'], 'result': result})
            req['sent'] = True
        return {'ok': True}
