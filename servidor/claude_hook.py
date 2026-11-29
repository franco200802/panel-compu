# -*- coding: utf-8 -*-
"""
Hook de Claude Code para el Panel Tablet.
  python claude_hook.py permission    -> PermissionRequest: espera la respuesta desde la tablet
  python claude_hook.py prompt|stop|notification|pretool|end  -> solo avisa el estado
Si el panel no esta abierto (o el servidor apagado) no hace nada y Claude pregunta en la terminal como siempre.
"""
import sys, json, time, urllib.request

URL = 'http://127.0.0.1:8770'


def call(method, path, data=None, timeout=3):
    body = json.dumps(data).encode('utf-8') if data is not None else None
    req = urllib.request.Request(URL + path, data=body, method=method,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'permission'
    try:
        data = json.loads(sys.stdin.buffer.read().decode('utf-8', 'replace') or '{}')
    except Exception:
        return

    if mode != 'permission':
        try:
            data['mode'] = mode
            call('POST', '/hook/event', data, timeout=2)
        except Exception:
            pass
        return

    try:
        r = call('POST', '/hook/permission', data)
    except Exception:
        return  # servidor apagado -> pregunta normal en la terminal
    if not r.get('wait'):
        return

    rid = r['id']
    deadline = time.time() + min(int(r.get('timeout', 90)), 320)
    decided = False
    try:
        while time.time() < deadline:
            try:
                d = call('GET', '/hook/decision?id=' + rid)
            except Exception:
                return
            if d.get('gone'):
                decided = True
                return
            dec = d.get('decision')
            if dec:
                decided = True
                if dec == 'pc':
                    return  # que pregunte en la terminal
                if dec in ('allow', 'always'):
                    decision = {'behavior': 'allow'}
                    if dec == 'always' and d.get('suggestions'):
                        decision['updatedPermissions'] = d['suggestions']
                elif dec == 'answer':
                    # respuesta a AskUserQuestion: se devuelve la misma entrada con las respuestas elegidas
                    new_input = dict(d.get('tool_input') or data.get('tool_input') or {})
                    new_input['answers'] = d.get('answers') or {}
                    decision = {'behavior': 'allow', 'updatedInput': new_input}
                else:
                    decision = {'behavior': 'deny',
                                'message': d.get('message') or 'Rechazado desde el celular.'}
                out = {'hookSpecificOutput': {'hookEventName': 'PermissionRequest', 'decision': decision}}
                sys.stdout.write(json.dumps(out))
                sys.stdout.flush()
                return
            time.sleep(0.4)
    finally:
        if not decided:
            try:
                call('POST', '/hook/cancel', {'id': rid}, timeout=2)
            except Exception:
                pass


if __name__ == '__main__':
    main()
