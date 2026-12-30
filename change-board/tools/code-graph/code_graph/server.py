"""A small local daemon that keeps the graph and its indexes warm (loading them takes ~15 s; a question takes ~50 ms).

It listens on 127.0.0.1 only, needs the token in server.json (mode 0600), reloads when a new graph is built, and exits
after CODE_GRAPH_IDLE_S (default 1800) without a request. The CLI starts it on demand; `--no-server` skips it.
"""
import json, os, secrets, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import store
from .engine import Engine
from .paths import home

def info_file():
    return home() / 'server.json'

def read_info():
    try:
        return json.loads(info_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None

class State:
    def __init__(self, dense):
        self.dense = dense
        self.engine = None
        self.lock = threading.Lock()
        self.last = time.time()

    def get(self):
        with self.lock:
            st = store.stamp()
            if self.engine is None or self.engine.stamp != st:
                self.engine = Engine.load(dense=self.dense)
            return self.engine

def make_handler(state, token):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            if self.headers.get('X-Token') != token:
                return self._send(403, {'ok': False, 'error': 'forbidden'})
            state.last = time.time()
            try:
                a = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
                op = a.get('op')
                if op == 'ping':
                    return self._send(200, {'ok': True, 'pid': os.getpid()})
                if op == 'stop':
                    self._send(200, {'ok': True})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return
                E = state.get()
                if E is None:
                    return self._send(200, {'ok': False, 'error': 'no-graph', 'say': '아직 그래프가 없어요 — code-graph build'})
                if op == 'find':
                    r = E.find(a['question'], a.get('context'), judge=a.get('judge', 'none'), k=a.get('k', 12), diagram=a.get('diagram', False),
                               llm_env=a.get('llm_env'))
                elif op == 'query':
                    r = E.query(a['ref'], a.get('rels'), a.get('to'), a.get('repo'), a.get('limit', 12))
                elif op == 'gaps':
                    r = E.gaps(a.get('repo'), a.get('cap'), a.get('limit', 20), a.get('all', False))
                elif op == 'status':
                    r = E.status()
                else:
                    r = {'ok': False, 'error': 'bad-op'}
                return self._send(200, r)
            except Exception as e:
                return self._send(500, {'ok': False, 'error': type(e).__name__, 'message': str(e)[:300]})
    return H

def serve(idle=None, dense=True):
    idle = idle or int(os.environ.get('CODE_GRAPH_IDLE_S', '1800'))
    state = State(dense)
    state.get()                                  # load before announcing, so a client waiting for server.json gets a ready server
    token = secrets.token_hex(16)
    srv = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(state, token))
    home().mkdir(parents=True, exist_ok=True)
    tmp = info_file().with_suffix('.tmp')
    fd = os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump({'pid': os.getpid(), 'port': srv.server_address[1], 'token': token, 'started': time.time()}, f)
    os.replace(tmp, info_file())

    def watchdog():
        while True:
            time.sleep(15)
            if time.time() - state.last > idle:
                srv.shutdown()
                return
    threading.Thread(target=watchdog, daemon=True).start()
    try:
        srv.serve_forever()
    finally:
        cur = read_info()
        if cur and cur.get('pid') == os.getpid():
            try:
                info_file().unlink()
            except OSError:
                pass

if __name__ == '__main__':
    serve(dense='--no-dense' not in sys.argv)
