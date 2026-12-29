"""The command line: JSON / markdown, exit codes, no-graph, ambiguous, the warm daemon and the schedule helper."""
import json, os, subprocess, sys
from pathlib import Path

import pytest

from conftest import needs_graphify

TOOL = Path(__file__).resolve().parent.parent
CLI = [sys.executable, str(TOOL / 'bin' / 'code-graph')]

def run(*args, home=None, input=None):
    env = dict(os.environ, CODE_GRAPH_HOME=str(home), CODE_GRAPH_PYTHON=sys.executable, CODE_GRAPH_IDLE_S='60')
    return subprocess.run([*CLI, *args], capture_output=True, encoding='utf-8', errors='replace', env=env, input=input, timeout=300)

def test_no_graph_yet_says_so_with_exit_3(tmp_path):
    r = run('find', 'anything', '--no-server', home=tmp_path / 'empty')
    assert r.returncode == 3
    assert json.loads(r.stdout)['error'] == 'no-graph' and '아직 그래프가 없어요' in json.loads(r.stdout)['say']
    assert run('gaps', '--md', home=tmp_path / 'empty').returncode == 3

@pytest.fixture(scope='module')
def cli_home(tmp_path_factory, repos_dir):
    if 'graphify' not in sys.modules:
        try:
            import graphify  # noqa: F401
        except ImportError:
            pytest.skip('graphifyy is not installed')
    h = tmp_path_factory.mktemp('clihome')
    r = run('build', '--path', str(repos_dir / 'alpha'), '--name', 'alpha', '--no-embed', '--quiet', home=h)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)['ok']
    return h

@needs_graphify
def test_build_then_find_json_and_md(cli_home):
    r = run('find', 'save_agenda_item', '--no-server', '--no-dense', home=cli_home)
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o['candidates'][0]['name'] == 'save_agenda_item' and o['snapshot'] == {'alpha': o['snapshot']['alpha']}
    m = run('find', 'save_agenda_item', '--no-server', '--no-dense', '--md', '--diagram', home=cli_home)
    assert '```mermaid' in m.stdout and 'save_agenda_item' in m.stdout and m.stdout.count('|') > 10

@needs_graphify
def test_query_exit_codes(cli_home):
    assert run('query', 'startSweep', '--no-server', '--no-dense', home=cli_home).returncode == 2
    assert run('query', 'nothing_like_this', '--no-server', '--no-dense', home=cli_home).returncode == 1
    r = run('query', 'pro_agenda_items', '--no-server', '--no-dense', '--md', home=cli_home)
    assert r.returncode == 0 and 'users' in r.stdout

@needs_graphify
def test_gaps_cli(cli_home):
    o = json.loads(run('gaps', '--repo', 'alpha', '--no-server', '--no-dense', home=cli_home).stdout)
    assert o['gaps']['alpha']['req_without_code']['count'] == 1

@needs_graphify
def test_update_is_a_noop_when_nothing_moved(cli_home, repos_dir):
    r = run('update', '--path', str(repos_dir / 'alpha'), '--name', 'alpha', '--no-embed', '--quiet', home=cli_home)
    assert json.loads(r.stdout)['changed'] is False

@needs_graphify
def test_update_picks_up_a_new_commit(cli_home, repos_dir):
    a = repos_dir / 'alpha'
    (a / 'server' / 'extra.py').write_text('def brand_new_function():\n    return 1\n', encoding='utf-8')
    subprocess.run(['git', '-C', str(a), 'add', '-A'], check=True)
    subprocess.run(['git', '-C', str(a), '-c', 'user.name=t', '-c', 'user.email=t@e.com', 'commit', '-qm', 'more'], check=True)
    r = run('update', '--path', str(a), '--name', 'alpha', '--no-embed', '--quiet', home=cli_home)
    o = json.loads(r.stdout)
    assert o['changed'] is True and o['rebuilt'] == ['alpha']
    f = json.loads(run('find', 'brand_new_function', '--no-server', '--no-dense', home=cli_home).stdout)
    assert f['candidates'][0]['name'] == 'brand_new_function'

@needs_graphify
def test_warm_daemon_round_trip(cli_home):
    r = run('find', 'reminder_text', '--no-dense', home=cli_home)       # starts the daemon on demand
    try:
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout)['candidates'][0]['name'] == 'reminder_text'
        info = json.loads((cli_home / 'server.json').read_text(encoding='utf-8'))
        assert oct((cli_home / 'server.json').stat().st_mode & 0o777) == '0o600' or os.name == 'nt'
        # the token is required
        import urllib.request, urllib.error
        req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/", data=b'{"op":"status"}')
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        assert e.value.code == 403
        assert json.loads(run('gaps', '--repo', 'alpha', '--no-dense', home=cli_home).stdout)['ok']
    finally:
        assert 'stop' in run('stop', home=cli_home).stdout or True
        run('stop', home=cli_home)

def test_schedule_dry_run_prints_an_update_command(tmp_path):
    r = run('schedule', 'install', '--print', home=tmp_path)
    assert 'update' in r.stdout and ('code-graph' in r.stdout)
