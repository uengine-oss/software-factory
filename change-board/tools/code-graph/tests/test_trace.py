"""Requirement -> code and tests (trace.py): numbers, what a numbered test calls, names in the text, what a change made, titles of tests, what a model is asked."""
import json, subprocess

import pytest

from conftest import needs_graphify
from fixture_repo import _git, _w

pytest.importorskip('pglast')
from code_graph import atlas, trace   # noqa: E402

SPEC = """# note-share

## Requirements

### Requirement: 링크로 나눈다
시스템은 링크를 만들어야 한다(SHALL).

#### Scenario: E-SHR-1 링크를 만든다
- **WHEN** 누르면
- **THEN** 생긴다

#### Scenario: E-SHR-2 링크를 끊는다
- **WHEN** 끊으면
- **THEN** 없다

### Requirement: 목록은 한 곳에서 낸다
`server/list.py` 는 목록을 내야 한다(SHALL).

#### Scenario: E-SHR-3 목록을 본다
- **WHEN** 열면
- **THEN** 보인다

### Requirement: 메모에 색을 붙인다
시스템은 메모에 색을 붙여야 한다(SHALL).

#### Scenario: 고른 색
- **WHEN** 색을 고르면
- **THEN** 바뀐다
"""
VERIFY = """## 원칙

| 원칙 | 판정 | 근거 | 까닭 |
|---|---|---|---|
| P1 원천 | 지킴 | 시트는 거울 | - |
| P2 가리기 | 어긋남 | sk-live-AbCdEf0123456789AbCdEf0123 이 보임 | 급해서 |
| P3 | 모름 | - | - |
"""


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    d = tmp_path_factory.mktemp('trace')
    root = d / 'memo'; root.mkdir()
    _git(root, 'init', '-q', '-b', 'main')
    _w(root, 'openspec/specs/note-share/spec.md', SPEC)
    _w(root, 'server/share.py', '# 링크 하나를 만든다\ndef make_link(note):\n    return note + "/link-of-the-note"\n\n\ndef cut_link(note):\n    return note.replace("/link-of-the-note", "")\n')
    _w(root, 'server/list.py', 'def list_notes(rows):\n    return sorted(rows)\n')
    _w(root, 'tests/test_share.py', '"""note-share"""\nfrom server.share import make_link, cut_link\n\n\ndef test_make():\n    """E-SHR-1"""\n    assert make_link("a")\n\n\ndef test_nothing_numbered():\n    assert cut_link("a") == "a"\n')
    _git(root, 'add', '-A'); _git(root, 'commit', '-q', '-m', 'first')
    _w(root, 'openspec/changes/archive/2026-12-02-note-color/proposal.md', '# 메모 색\n')
    _w(root, 'openspec/changes/archive/2026-12-02-note-color/verify.md', VERIFY)
    _w(root, 'openspec/changes/archive/2026-12-02-note-color/specs/note-share/spec.md', '## ADDED Requirements\n\n### Requirement: 메모에 색을 붙인다\n시스템은 메모에 색을 붙여야 한다(SHALL).\n')
    _w(root, 'server/paint.py', 'def paint_note(note, color):\n    note["color_of_the_note"] = color\n    return note\n')
    _w(root, 'web/paint.test.js', "check('메모에 고른 색이 보인다', async () => {\n  const painted_note_color = await page.locator('.color')\n  expect(painted_note_color)\n})\nfunction helper_of_the_paint_test() {\n  return 'some long helper line here'\n}\n")
    _git(root, 'add', '-A'); _git(root, 'commit', '-q', '-m', 'feat: 메모 색')
    commit = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, encoding='utf-8', errors='replace').stdout.strip()
    mp = pytest.MonkeyPatch(); mp.setenv('CODE_GRAPH_HOME', str(d / 'home'))
    try:
        meta = atlas.export({'repo': 'memo', 'path': str(root), 'ref': 'main', 'commit': commit}, d / 'out', log=lambda *a: None)
    finally:
        mp.undo()
    assert meta['trace']['ok'], meta
    return [json.loads((d / 'out' / f'{n}.json').read_text(encoding='utf-8')) for n in ('trace', 'ask')]


def links(t, name):
    s = t['specs'][0]
    ri = next(i for i, r in enumerate(s['reqs']) if r[1].startswith(name))
    return {(t['code'][l[3]][1] or t['code'][l[3]][0], l[2], l[4]) for l in t['links'] if l[1] == ri}


@needs_graphify
def test_a_number_leads_to_the_test_and_to_what_the_test_calls(out):
    t, _ = out
    assert links(t, '링크로') == {('test_make', 0, 0), ('make_link', 0, 1)}       # E-SHR-2 is written nowhere: nothing is said about it

@needs_graphify
def test_a_file_named_in_the_text(out):
    assert ('server/list.py', -1, 2) in links(out[0], '목록은')

@needs_graphify
def test_what_a_change_made_is_kept_on_the_change_with_its_tests_first(out):
    t, _ = out
    c = t['changes'][0]
    assert (c[0], c[1], c[3]) == ('note-color', '2026-12-02', 1)
    places = [t['code'][i][1] for i, *_ in c[4]]
    assert places[0] == 'paint_note' and places.index('메모에 고른 색이 보인다') < places.index('helper_of_the_paint_test')
    assert [r[5] for r in t['specs'][0]['reqs']] == [[], [], [0]] and links(t, '메모에') == set()

@needs_graphify
def test_a_review_that_kept_or_broke_a_principle(out):
    t, _ = out
    assert [r[1:3] for r in t['rules']] == [['P1', '지킴'], ['P2', '어긋남']] and 'sk-live' not in json.dumps(t)

@needs_graphify
def test_only_requirements_without_a_written_link_are_asked_about(out):
    t, a = out
    r = {x['name']: x for x in a['specs'][0]['reqs']}
    pick = lambda name, k: [a['code'][i][1] for i in r[name][k]]
    assert '링크로 나눈다' not in r                                         # both its code and its test are written
    assert pick('메모에 색을 붙인다', 'c')[0] == 'paint_note' and pick('메모에 색을 붙인다', 't')[0] == '메모에 고른 색이 보인다'
    listed = next(x for n, x in r.items() if n.startswith('목록은'))
    assert listed['c'] == [] and listed['t']                                 # its code is written, its test is not
    assert ['tests/test_share.py', 'test_nothing_numbered', 10] in a['tests']

def test_titles_of_tests_written_as_calls():
    js = ["  await check('한 줄 · 두 줄', async () => {", "    a()", "  })", "it(\"opens the list\", { timeout: 9 }, () => {", "})", "test('with a word', function () {", "})", "t.test(`in back ticks`, async (t) => {", "})",
          "button.on('click', () => {})", "check('no body here', 3)", "const x = f('two words', g)"]
    assert [(a, n) for a, _, n in trace.titled(js)] == [(1, '한 줄 · 두 줄'), (4, 'opens the list'), (6, 'with a word'), (8, 'in back ticks')]
    assert trace.titled(js)[0][1] == 2

def test_a_word_with_a_number_is_not_ours_unless_the_specs_count_it():
    item = lambda name, *scns: {'name': name, 'key': name, 'scns': [[s, 1] for s in scns], 'local': False}
    got = trace.numbers([{'items': [item('UTF-8 로 읽는다'), item('나누기', 'A-1 가', 'A-2 나', 'A-3 다')]}])
    assert set(got) == {'A-1', 'A-2', 'A-3'} and got['A-2'] == [(0, 1, 1)]

def test_a_title_is_hidden_before_it_is_cut():
    from code_graph.mask import mask
    title = '가 ' * 52 + 'to kim.owner@example.com and on'          # the cut falls inside the address
    (_, _, got), = trace.titled([f"check('{title}', async () => {{", '})'])
    assert 'kim' in got[:115] and 'kim' not in trace.shown(got, mask) and len(trace.shown(got, mask)) <= 120

def test_a_file_called_test_is_a_test():
    from code_graph.build import _is_test_path
    assert _is_test_path('dashboard/tools/test.mjs') and _is_test_path('a/x.test.js') and not _is_test_path('server/latest.js') and not _is_test_path('server/contest.mjs')

def test_a_change_that_came_in_with_another_ones_merge_is_read_from_its_own_commits(tmp_path):
    _git(tmp_path, 'init', '-q', '-b', 'main')
    _w(tmp_path, 'a.py', 'first = "the line of the start"\n')
    _git(tmp_path, 'add', '-A'); _git(tmp_path, 'commit', '-q', '-m', 'first')
    _git(tmp_path, 'checkout', '-q', '-b', 'feat/outer-change')
    for name in ('inner-change', 'outer-change'):
        _w(tmp_path, f'openspec/changes/{name}/proposal.md', '# x\n')
        _w(tmp_path, f'{name[:5]}.py', f'def of_{name[:5]}():\n    return "made by {name}"\n')
        _git(tmp_path, 'add', '-A'); _git(tmp_path, 'commit', '-q', '-m', 'work')
    _git(tmp_path, 'checkout', '-q', 'main'); _git(tmp_path, 'merge', '-q', '--no-ff', '-m', "Merge branch 'feat/outer-change'", 'feat/outer-change')
    here = {'inner.py': {trace.line_key('    return "made by inner-change"'): [2]}, 'outer.py': {trace.line_key('    return "made by outer-change"'): [2]}}
    assert trace.own_commits(str(tmp_path), 'HEAD', {'inner-change'}, here) == {('inner.py', trace.line_key('    return "made by inner-change"')): 'inner-change'}
