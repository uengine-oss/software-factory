"""CLI → daemon. Starts the daemon when it is not running; falls back to in-process when that fails."""
import json, os, subprocess, sys, time, urllib.request

from .paths import home, tool_dir
from .server import read_info

def _post(info, payload, timeout=120):
    req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/", data=json.dumps(payload).encode(),
                                 headers={'X-Token': info['token'], 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def _alive(info):
    try:
        return bool(info) and _post(info, {'op': 'ping'}, timeout=3).get('ok')
    except Exception:
        return False

def ensure_server(wait=240):
    info = read_info()
    if _alive(info):
        return info
    log = open(home() / 'server.log', 'ab') if home().is_dir() else subprocess.DEVNULL
    kw = {}
    if os.name == 'nt':
        kw['creationflags'] = 0x00000008 | 0x00000200      # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw['start_new_session'] = True
        kw['preexec_fn'] = lambda: os.nice(5)
    try:
        os.unlink(home() / 'server.json')
    except OSError:
        pass
    subprocess.Popen([sys.executable, '-X', 'utf8', '-m', 'code_graph.server'], cwd=str(tool_dir()), stdout=log, stderr=log, stdin=subprocess.DEVNULL, **kw)
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(0.5)
        info = read_info()
        if info and _alive(info):
            return info
    return None

def call(payload, use_server=True):
    """Returns the answer dict, or None when no server could be used (caller then answers in-process)."""
    if not use_server:
        return None
    info = ensure_server()
    if not info:
        return None
    try:
        return _post(info, payload)
    except Exception:
        return None

def stop():
    info = read_info()
    if _alive(info):
        try:
            _post(info, {'op': 'stop'}, timeout=5)
            return True
        except Exception:
            pass
    return False
