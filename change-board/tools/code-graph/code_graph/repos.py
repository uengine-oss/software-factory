"""The repositories the board knows (collector/repos.json): short name · local clone · default-branch ref."""
import json, os, subprocess
from pathlib import Path

from .paths import find_repos_file

def _git(path, *args, timeout=60):
    return subprocess.run(['git', '-C', str(path), *args], capture_output=True, encoding='utf-8', errors='replace', timeout=timeout)

def default_ref(path):
    """The default branch's tip, preferring the remote's: origin/main, main, origin/master, master, then HEAD."""
    for ref in ('origin/main', 'main', 'origin/master', 'master'):
        if _git(path, 'rev-parse', '--verify', '--quiet', ref + '^{commit}').returncode == 0:
            return ref
    return 'HEAD'

def commit_of(path, ref):
    r = _git(path, 'rev-parse', ref + '^{commit}')
    return r.stdout.strip() if r.returncode == 0 else None

def load_repos(repos_file=None, only=None):
    """-> list of {repo, path, ref, commit}; skips disabled repos, repos with no local clone and repos with no git."""
    f = find_repos_file(repos_file)
    if not f:
        return [], 'repos.json 를 찾지 못했어요(--repos-file 또는 CODE_GRAPH_REPOS)'
    data = json.loads(f.read_text(encoding='utf-8'))
    out = []
    for r in data.get('repos', []):
        if r.get('enabled') is False:
            continue
        if only and r['short'] not in only:
            continue
        path = next((Path(p).expanduser() for p in r.get('paths', []) if (Path(p).expanduser() / '.git').exists()), None)
        if not path:
            continue
        ref = default_ref(path)
        commit = commit_of(path, ref)
        if commit:
            out.append({'repo': r['short'], 'path': str(path), 'ref': ref, 'commit': commit, 'private': bool(r.get('repo') is None)})
    return out, str(f)

def adhoc(path, name=None, ref=None):
    path = Path(path).expanduser().resolve()
    ref = ref or default_ref(path)
    return {'repo': name or path.name, 'path': str(path), 'ref': ref, 'commit': commit_of(path, ref)}
