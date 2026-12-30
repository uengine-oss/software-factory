"""Integration: build the graph of the change-board repository itself (this checkout's HEAD) and ask it real questions."""
import pytest

from conftest import needs_graphify, fake_embedder
from code_graph.paths import board_root

pytestmark = needs_graphify

@pytest.fixture(scope='module')
def board_engine(tmp_path_factory):
    root = board_root()
    if root is None or not (root / '.git').exists():
        pytest.skip('not inside a change-board git checkout')
    import os
    old = os.environ.get('CODE_GRAPH_HOME')
    os.environ['CODE_GRAPH_HOME'] = str(tmp_path_factory.mktemp('boardhome'))
    try:
        from code_graph import pipeline, repos
        res = pipeline.run([repos.adhoc(root, 'board', 'HEAD')], embed=False, log=lambda *a: None)
        assert res['ok'], res
        from code_graph.engine import Engine
        yield Engine.load(dense=True, embedder=fake_embedder)
    finally:
        if old is None:
            os.environ.pop('CODE_GRAPH_HOME', None)
        else:
            os.environ['CODE_GRAPH_HOME'] = old

def test_graph_has_code_specs_and_changes(board_engine):
    G = board_engine.G
    kinds = {n['kind'] for n in G.nodes.values()}
    assert {'file', 'function', 'method', 'requirement', 'capability', 'change', 'test'} <= kinds
    assert 'file:board:collector/changeboard/reqledger.py' in G.nodes
    assert any(n['kind'] == 'change' and n['name'] == 'code-spec-knowledge-graph' for n in G.nodes.values())

def test_find_a_file_by_name_and_a_spec_by_circumstance(board_engine):
    r = board_engine.find('reqledger.py 어디 있어?')
    assert r['candidates'][0]['where'] == 'collector/changeboard/reqledger.py'
    r = board_engine.find('채팅 · 음성 요청을 요청 장부에 남기는 약속')
    assert any(c['kind'] == 'requirement' and '요청' in c['name'] for c in r['candidates'][:6])

def test_code_to_spec_and_spec_to_code(board_engine):
    r = board_engine.query('collector/changeboard/reqledger.py', rels=['specs'])
    assert any(x['kind'] in ('requirement', 'change') and x['evidence'] for x in r['rels']['specs'])
    req = next(x for x in r['rels']['specs'] if x['kind'] == 'requirement')
    back = board_engine.query(req['id'], rels=['code'])
    assert 'file:board:collector/changeboard/reqledger.py' in {x['id'] for x in back['rels']['code']}

def test_gaps_report_runs_and_is_phrased_as_candidates(board_engine):
    g = board_engine.gaps('board', limit=5)['gaps']['board']
    assert g['requirements'] > 50 and g['files'] > 50
    assert '빠졌다는 뜻은 아니에요' in g['say']

def test_diagram_for_a_change_stays_small(board_engine):
    r = board_engine.query('chg:board:code-spec-knowledge-graph', rels=['code'])
    assert r['diagram'].count(':::') <= 28
