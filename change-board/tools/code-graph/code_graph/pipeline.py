"""build / update: git snapshot → Graphify (code only) → OpenSpec · tables · evidence → one graph → local store.

Reads each repository's default branch through `git archive` (read-only: nothing is written to the repo, no fetch).
Uncommitted work and open PR branches are not in the graph (spec: 코드 그래프는 Graphify 산출물로 만들고 …).
`update` is `build` that skips repos whose default-branch commit has not moved; Graphify's own cache and the embedding
cache make a moved repo cheap.
"""
import os, shutil, subprocess, sys, tarfile, time
from pathlib import Path

from . import store, __version__
from .build import build as build_graph
from .paths import home

SKIP_DIRS = {'node_modules', 'vendor', '.git', '__pycache__', '.venv', 'venv'}
SKIP_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.svg', '.mp4', '.mov', '.webm', '.mp3', '.wav', '.ogg', '.pdf', '.zip', '.gz', '.tar',
            '.woff', '.woff2', '.ttf', '.eot', '.otf', '.pptx', '.xlsx', '.docx', '.hwpx', '.bin', '.pkl', '.npz', '.onnx', '.pt', '.map', '.lock'}
MAX_FILE = 600_000

SECRET_EXT = {'.pem', '.key', '.p12', '.pfx', '.jks', '.keystore', '.kdbx', '.asc', '.gpg'}
SECRET_NAMES = {'.npmrc', '.netrc', '.pypirc', '.htpasswd', 'credentials', 'credentials.json', 'client_secret.json', 'secrets.json', 'secrets.yaml', 'secrets.yml',
                'secret.yaml', 'secret.yml', 'token.json', 'id_rsa', 'id_ed25519', 'id_ecdsa', 'kubeconfig'}

def is_secret_file(path):
    """Files whose job is to hold secrets (`.env` and its variants, key files, credential stores): never unpacked, never parsed."""
    base = path.rsplit('/', 1)[-1].lower()
    return base == '.env' or base.startswith(('.env.', '.envrc')) or base in SECRET_NAMES or os.path.splitext(base)[1] in SECRET_EXT

def snapshot(repo_path, ref, dest, skip=is_secret_file):
    """`git archive` the ref into dest (a fresh folder), leaving out secret files, vendored code, media and huge files."""
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    p = subprocess.Popen(['git', '-C', str(repo_path), 'archive', '--format=tar', ref], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    n = 0
    with tarfile.open(fileobj=p.stdout, mode='r|') as tf:
        for m in tf:
            if not m.isreg():
                continue
            name = m.name
            parts = name.split('/')
            if name.startswith('/') or '..' in parts or any(x in SKIP_DIRS for x in parts[:-1]):
                continue
            if os.path.splitext(name)[1].lower() in SKIP_EXT or m.size > MAX_FILE or skip(name):
                continue
            try:
                tf.extract(m, str(dest), filter='data')
            except TypeError:
                tf.extract(m, str(dest))
            n += 1
    err = p.stderr.read().decode('utf-8', 'replace')
    if p.wait() != 0:
        raise RuntimeError(f'git archive {ref} failed: {err[:200]}')
    return n

def run_graphify(src, out, log=print, timeout=3 * 3600):
    """graphify extract --code-only (no LLM, no network). Returns the graph.json path."""
    code = "import sys; from graphify.__main__ import main; sys.argv=['graphify']+sys.argv[1:]; sys.exit(main())"
    env = dict(os.environ, GRAPHIFY_QUERY_LOG_DISABLE='1', PYTHONIOENCODING='utf-8')
    kw = {}
    if os.name == 'posix':
        kw['preexec_fn'] = lambda: os.nice(10)       # heavy indexing stays out of the way
    r = subprocess.run([sys.executable, '-c', code, 'extract', str(src), '--code-only', '--out', str(out)],
                       capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=timeout, **kw)
    g = Path(out) / 'graphify-out' / 'graph.json'
    if r.returncode != 0 or not g.is_file():
        raise RuntimeError(f'graphify failed ({r.returncode}): {(r.stderr or r.stdout)[-300:]}')
    return g

def _repo_dir(name):
    return home() / 'repos' / name

def prepare_repo(r, force=False, log=print):
    """Make sure repos/<name>/{src,gfy} match r['commit']; returns the entry for build() and whether it was rebuilt."""
    d = _repo_dir(r['repo'])
    mark = d / 'COMMIT'
    gj = d / 'gfy' / 'graphify-out' / 'graph.json'
    cur = mark.read_text(encoding='utf-8').strip() if mark.is_file() else None
    if not force and cur == r['commit'] and (d / 'src').is_dir() and gj.is_file():
        return {'repo': r['repo'], 'src': str(d / 'src'), 'graph': str(gj), 'git': r['path'], 'ref': r['commit']}, False
    t = time.time()
    new = d / 'src.new'
    n = snapshot(r['path'], r['commit'], new)
    log(f"[{r['repo']}] snapshot {r['commit'][:8]} · {n} files · {time.time() - t:.0f}s")
    t = time.time()
    run_graphify(new, d / 'gfy', log=log)
    log(f"[{r['repo']}] graphify {time.time() - t:.0f}s")
    shutil.rmtree(d / 'src', ignore_errors=True)
    os.replace(new, d / 'src')
    mark.write_text(r['commit'], encoding='utf-8')
    return {'repo': r['repo'], 'src': str(d / 'src'), 'graph': str(gj), 'git': r['path'], 'ref': r['commit']}, True

def run(repos, force=False, embed=True, log=print):
    """repos: [{repo, path, ref, commit}]. Returns a result dict (also written to meta.json)."""
    t0 = time.time()
    with store.build_lock() as got:
        if not got:
            return {'ok': False, 'error': 'busy', 'message': '다른 빌드가 돌고 있어요'}
        old = store.read_meta() or {}
        entries, rebuilt, errors = [], [], {}
        for r in repos:
            try:
                e, changed = prepare_repo(r, force=force, log=log)
                entries.append(e)
                if changed:
                    rebuilt.append(r['repo'])
            except Exception as ex:      # one failing repo must not lose the others (its older snapshot, if any, stays)
                errors[r['repo']] = str(ex)[:300]
                log(f"[{r['repo']}] FAILED {str(ex)[:200]}")
                d = _repo_dir(r['repo'])
                gj = d / 'gfy' / 'graphify-out' / 'graph.json'
                if (d / 'src').is_dir() and gj.is_file():
                    entries.append({'repo': r['repo'], 'src': str(d / 'src'), 'graph': str(gj), 'git': r['path'], 'ref': r['commit']})
        if not entries:
            return {'ok': False, 'error': 'no-repos', 'message': '만들 저장소가 없어요', 'errors': errors}
        if not rebuilt and not force and store.graph_file().is_file() and set(old.get('repos', {})) == {e['repo'] for e in entries}:
            return {'ok': True, 'changed': False, 'repos': old.get('repos'), 'message': '바뀐 저장소가 없어요', 'errors': errors}
        G = build_graph(entries, log=log)
        repo_meta = {}
        for r in repos:
            if any(e['repo'] == r['repo'] for e in entries):
                d = _repo_dir(r['repo'])
                cm = (d / 'COMMIT').read_text(encoding='utf-8').strip() if (d / 'COMMIT').is_file() else r['commit']
                repo_meta[r['repo']] = {'commit': cm, 'ref': r['ref'], 'path': r['path']}
        store.save_graph(G)
        from collections import Counter
        meta = {'tool': __version__, 'built_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'repos': repo_meta,
                'nodes': len(G.nodes), 'edges': len(G.edges), 'kinds': dict(Counter(n['kind'] for n in G.nodes.values())),
                'rebuilt': rebuilt, 'errors': errors, 'seconds': round(time.time() - t0, 1)}
        store.write_meta(meta)
        if embed:
            try:
                from .index import Index
                I = Index(G, emb_cache=str(home() / 'emb'), dense=True, log=log)
                meta['dense'] = I.dense_ok
                store.write_meta(meta)
            except Exception as ex:
                log(f'[embed] skipped: {ex}')
        return {'ok': True, 'changed': True, **meta}
