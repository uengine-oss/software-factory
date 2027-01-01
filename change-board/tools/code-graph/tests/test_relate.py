"""Spec <-> spec and spec <-> table (relate.py): names, numbers, shared code and tables, what a narrow change did together, and what is left out."""
import json, subprocess, sys

import pytest

from conftest import needs_graphify
from fixture_repo import _git, _w

pytest.importorskip('pglast')
from code_graph import atlas, relate   # noqa: E402

def _spec(title, *reqs):
    return f'# {title}\n\n## Requirements\n\n' + '\n\n'.join(f'### Requirement: {t}\n{body}\n\n#### Scenario: {sc}\n- **WHEN** 하면\n- **THEN** 된다' for t, body, sc in reqs) + '\n'

SPECS = {
    'note-share': _spec('메모 나누기', ('링크로 나눈다', '`make_link` 로 만든다(SHALL). 목록은 스펙 `note-list` 를 따른다.', 'E-SHR-1 만든다'), ('끊는다', '끊는다(SHALL).', 'E-SHR-2 끊는다'), ('막는다', '막는다(SHALL).', 'E-SHR-3 막는다')),
    'note-list': _spec('메모 목록', ('모아 본다', '`note_items` 를 읽는다(SHALL).', '연다')),
    'note-color': _spec('메모 색', ('색을 붙인다', '<!-- 온 곳: note-list --> `make_link` 를 쓴다(SHALL). E-SHR-2 와 같다. openspec/changes/note-list/design.md 를 본다.', '고른다')),
    'note-trash': _spec('버린 메모', ('버린다', '버리면 note_items 에서 빠진다(SHALL).', '버린다')),
    'alone': _spec('혼자', ('혼자 있다', '아무것도 가리키지 않는다(SHALL). alone 이라는 낱말은 이름이 아니다.', '본다')),
    'plain': _spec('한 낱말', ('한 낱말', '`alone` 처럼 적으면 이름이다(SHALL).', '본다')),
}


@pytest.fixture(scope='module')
def made(tmp_path_factory):
    d = tmp_path_factory.mktemp('relate')
    root = d / 'memo'; root.mkdir()
    _git(root, 'init', '-q', '-b', 'main')
    for sid, text in SPECS.items():
        _w(root, f'openspec/specs/{sid}/spec.md', text)
    _w(root, 'openspec/specs/note-color/e2e/README.md', '# 시험\n\n메모는 `note_items` 에 넣는다.\n')
    _w(root, 'server/share.py', 'def make_link(note):\n    return "insert into share_links values (1)" + note\n\n\ndef helper(x):\n    return "select 1 from note_items"\n')
    _w(root, 'server/sql/001.sql', 'create table note_items (id text primary key);\ncreate table share_links (id text primary key, item text references note_items(id));\n')
    _w(root, 'tests/test_share.py', '"""note-share"""\nfrom server.share import make_link, helper\n\n\ndef test_make():\n    """E-SHR-1"""\n    assert make_link("a") and helper(1)\n')
    for c, specs in (('narrow', ['note-list', 'note-trash']), ('wide', list(SPECS))):
        _w(root, f'openspec/changes/archive/2026-12-0{len(specs)}-{c}/proposal.md', f'# {c}\n')
        for s in specs:
            _w(root, f'openspec/changes/archive/2026-12-0{len(specs)}-{c}/specs/{s}/spec.md', '## MODIFIED Requirements\n\n' + SPECS[s].split('## Requirements\n\n')[1])
    for i in range(7):     # a change that touched seven specs is too wide to say anything of two of them
        _w(root, f'openspec/specs/extra-{i}/spec.md', _spec(f'덤 {i}', (f'덤 {i}', '덤(SHALL).', '본다')))
        _w(root, f'openspec/changes/archive/2026-12-06-wide/specs/extra-{i}/spec.md', '## MODIFIED Requirements\n\n' + f'### Requirement: 덤 {i}\n덤(SHALL).\n\n#### Scenario: 본다\n- **WHEN** 하면\n- **THEN** 된다\n')
    _git(root, 'add', '-A'); _git(root, 'commit', '-q', '-m', 'first')
    sha = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    import os
    old, os.environ['CODE_GRAPH_HOME'] = os.environ.get('CODE_GRAPH_HOME'), str(d / 'home')
    try:
        meta = atlas.export({'repo': 'memo', 'path': str(root), 'ref': 'main', 'commit': sha}, d / 'out', log=lambda *_: None)
    finally:
        os.environ.pop('CODE_GRAPH_HOME') if old is None else os.environ.update(CODE_GRAPH_HOME=old)
    return meta, json.loads((d / 'out' / 'rel.json').read_text(encoding='utf-8')), json.loads((d / 'out' / 'trace.json').read_text(encoding='utf-8')), d

def pairs(rel):
    sid = [p.split('/')[-2] for p in rel['specs']]
    return {tuple(sorted((sid[a], sid[b]))): {w[0]: w for w in why} for a, b, _, why in rel['pairs']}

@needs_graphify
def test_pairs_say_why(made):
    meta, rel, _, _ = made
    assert meta['rel']['ok'] and rel['commit'] == meta['commit']
    got = pairs(rel)
    assert set(got[('note-list', 'note-share')]) == {'n'}                  # the name in the text
    assert got[('note-color', 'note-share')]['i'][3] == 'E-SHR-2'          # a number only the other one has
    assert got[('note-color', 'note-share')]['c'][1:] == [1, ['make_link']]
    assert got[('note-list', 'note-trash')]['t'][1:] == [1, ['public.note_items']]
    assert got[('note-list', 'note-trash')]['g'][1:] == [1, ['narrow']]    # the wide change is not a reason
    assert 'n' in got[('alone', 'plain')]                                  # one word: only when it is set as code
    lines = SPECS['note-share'].split('\n')
    i = rel['specs'].index('openspec/specs/note-share/spec.md')
    a, b, _, why = next(p for p in rel['pairs'] if i in p[:2] and p[3][0][0] == 'n')
    assert '`note-list`' in lines[why[0][2] - 1] and (a, b)[why[0][1]] == i

@needs_graphify
def test_a_change_or_an_origin_mark_is_not_a_spec(made):
    _, rel, _, _ = made
    assert 'n' not in pairs(rel)[('note-color', 'note-list')]                   # only `온 곳: note-list` and changes/note-list/ are written there
    assert not any('extra-0' in k for k in pairs(rel))

@needs_graphify
def test_tables_by_text_and_through_code(made):
    _, rel, _, _ = made
    sid = [p.split('/')[-2] for p in rel['specs']]
    got = {(sid[s], t): (how, p, line) for s, t, how, p, line in rel['tables']}
    assert got[('note-list', 'public.note_items')][0] == 0
    assert got[('note-trash', 'public.note_items')][0] == 0                # bare in the sentence, not in backquotes
    assert got[('note-share', 'public.share_links')] == (1, 'server/share.py', 2)
    assert got[('note-color', 'public.note_items')] == (0, 'openspec/specs/note-color/e2e/README.md', 3)      # the notes of its tests
    core = json.loads((made[3] / 'out' / 'core.json').read_text(encoding='utf-8'))
    assert {(core['specs'][s], t) for s, t in core['tableSpec']} == {(rel['specs'][s], t) for s, t, how, *_ in rel['tables'] if how == 0}      # the list and the graph say the same
    assert ('note-share', 'public.note_items') not in got                  # `helper` is only called by the numbered test
    assert ['server/share.py', 'make_link', 'public.share_links', 2] in rel['uses']

@needs_graphify
def test_a_table_many_specs_share_makes_no_pair(made):
    assert relate.shared({i: {'t'} for i in range(relate.WIDE_TABLE + 1)}, relate.WIDE_TABLE) == {}
    assert len(relate.shared({i: {'t'} for i in range(3)}, relate.WIDE_TABLE)) == 3

@needs_graphify
def test_spec_tests_by_file_and_by_spec(made):
    _, _, tr, d = made
    got = relate.spec_tests(tr)
    assert [(x['test'], x['spec'], x['req'], x['how']) for x in got] == [('tests/test_share.py', 'note-share', '링크로 나눈다', 'number')]
    assert relate.spec_tests(tr, files=['tests/other.py']) == [] and relate.spec_tests(tr, specs=['note-list']) == []
    import os
    r = subprocess.run([sys.executable, '-m', 'code_graph', 'spec-tests', '--trace', str(d / 'out' / 'trace.json'), '--spec', 'note-share'], capture_output=True, encoding='utf-8', env=dict(os.environ, PYTHONUTF8='1', PYTHONPATH=os.path.dirname(os.path.dirname(relate.__file__))))
    assert json.loads(r.stdout)['links'] == got, r.stderr

@needs_graphify
def test_counts_say_how_many_specs_have_nothing(made):
    meta, rel, _, _ = made
    n = len(rel['specs'])
    assert meta['rel']['none']['tables'] == n - 4 and meta['rel']['none']['tests'] == n - 1 and meta['rel']['none']['code'] == n - 2

@needs_graphify
def test_relate_failing_leaves_the_trace(made, tmp_path, monkeypatch):
    _, _, _, d = made
    monkeypatch.setenv('CODE_GRAPH_HOME', str(tmp_path / 'home'))
    monkeypatch.setattr(relate, 'collect', lambda *a: 1 / 0)
    sha = subprocess.run(['git', '-C', str(d / 'memo'), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    meta = atlas.export({'repo': 'memo', 'path': str(d / 'memo'), 'ref': 'main', 'commit': sha}, tmp_path / 'out', log=lambda *_: None)
    assert meta['trace']['ok'] and not meta['rel']['ok'] and 'ZeroDivisionError' in meta['rel']['error'] and not (tmp_path / 'out' / 'rel.json').exists()
