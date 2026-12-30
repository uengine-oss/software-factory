"""The local store: one pickled graph + meta.json under the cache home (design D2 · local first; the shared Postgres
store keeps the same `load_graph` / `meta` interface).

The pickle is written by this tool on this machine and read back by it — never fetched from anywhere.
"""
import json, os, pickle, time
from contextlib import contextmanager

from .paths import home

def graph_file():
    return home() / 'graph.pkl'

def meta_file():
    return home() / 'meta.json'

def read_meta():
    try:
        return json.loads(meta_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None

def write_meta(meta):
    home().mkdir(parents=True, exist_ok=True)
    tmp = meta_file().with_suffix('.tmp')
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, meta_file())

def save_graph(G):
    home().mkdir(parents=True, exist_ok=True)
    tmp = graph_file().with_suffix('.tmp')
    with open(tmp, 'wb') as f:
        pickle.dump(G, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, graph_file())

def load_graph():
    with open(graph_file(), 'rb') as f:
        return pickle.load(f)

def stamp():
    """changes whenever a new graph is written (the daemon reloads on a change)"""
    try:
        return meta_file().stat().st_mtime_ns
    except OSError:
        return 0

def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False

@contextmanager
def build_lock(max_age_s=4 * 3600):
    """One build at a time. A lock whose process is gone (or older than max_age_s) is taken over."""
    home().mkdir(parents=True, exist_ok=True)
    lock = home() / 'build.lock'
    acquired = False
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, json.dumps({'pid': os.getpid(), 'at': time.time()}).encode())
            os.close(fd)
            acquired = True
            break
        except FileExistsError:
            try:
                info = json.loads(lock.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                info = {}
            if (not _pid_alive(info.get('pid', 0))) or time.time() - info.get('at', 0) > max_age_s:
                try:
                    lock.unlink()
                except OSError:
                    pass
                continue
            break
    try:
        yield acquired
    finally:
        if acquired:
            try:
                lock.unlink()
            except OSError:
                pass
