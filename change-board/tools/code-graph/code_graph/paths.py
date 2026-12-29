"""Where things live. Everything is under one cache directory on this machine (nothing leaves it).

CODE_GRAPH_HOME (env) overrides the default `~/.cache/change-board/code-graph` (Windows: %LOCALAPPDATA%\\change-board\\code-graph).
"""
import os, sys
from pathlib import Path

def default_home():
    return _default()

def home():
    env = os.environ.get('CODE_GRAPH_HOME')
    if env:
        return Path(env).expanduser()
    return _default()

def _default():
    if sys.platform == 'win32' and os.environ.get('LOCALAPPDATA'):
        return Path(os.environ['LOCALAPPDATA']) / 'change-board' / 'code-graph'
    base = os.environ.get('XDG_CACHE_HOME')
    return (Path(base).expanduser() if base and sys.platform != 'darwin' else Path.home() / '.cache') / 'change-board' / 'code-graph'

def venv_dir():
    """The tool's venv does not move with CODE_GRAPH_HOME (tests point HOME elsewhere but share the one venv)."""
    return Path(os.environ.get('CODE_GRAPH_VENV') or default_home() / 'venv')

def tool_dir():
    return Path(__file__).resolve().parent.parent

def board_root():
    """The change-board checkout this tool sits in (tools/code-graph → two levels up), if it looks like one."""
    r = tool_dir().parent.parent
    return r if (r / 'collector').is_dir() else None

def find_repos_file(explicit=None):
    cands = [explicit, os.environ.get('CODE_GRAPH_REPOS'), os.environ.get('CHANGEBOARD_REPOS'),
             str(Path.home() / '.config' / 'change-board' / 'repos.json')]
    r = board_root()
    if r:
        cands.append(str(r / 'collector' / 'repos.json'))
    cands.append(str(tool_dir().parent.parent / 'change-board' / 'collector' / 'repos.json'))
    for c in cands:
        if c and Path(c).expanduser().is_file():
            return Path(c).expanduser()
    return None
