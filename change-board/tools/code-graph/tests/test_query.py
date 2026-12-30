"""query / gaps / diagrams on the fixture graph."""
from conftest import needs_graphify

pytestmark = needs_graphify

REQ = 'req:alpha:agenda-reminders#그때가 되면 그 약속의 사람에게 알린다'

def test_specs_of_code(engine):
    r = engine.query('server/agenda.py', rels=['specs'])
    ids = {x['id']: x for x in r['rels']['specs']}
    assert REQ in ids and 'chg:alpha:agenda-reminders' in ids
    assert ids[REQ]['evidence'] and ids[REQ]['confidence'] > 0 and r['snapshot']['alpha']

def test_code_of_requirement_has_evidence(engine):
    r = engine.query(REQ, rels=['code'])
    got = {x['id']: x for x in r['rels']['code']}
    assert {'file:alpha:server/agenda.py', 'table:alpha:pro_agenda_items', 'file:alpha:tests/test_agenda.py'} <= set(got)
    assert all(x['evidence'] for x in got.values())

def test_table_users_across_projects_and_fk(engine):
    r = engine.query('pro_agenda_items', rels=['users', 'fk'])
    users = r['rels']['users']
    assert set(users['users_by_repo']) == {'alpha', 'beta'}
    assert users['users_by_repo']['beta'][0]['name'] == 'loadAgendaTitles' and users['users_by_repo']['beta'][0]['confidence'] == 0.5
    r2 = engine.query('pro_agenda_reminders', rels=['fk'])
    assert [x['name'] for x in r2['rels']['fk']] == ['pro_agenda_items']

def test_cross_project_links_from_code(engine):
    r = engine.query('loadAgendaTitles', rels=['cross'])
    assert [x['name'] for x in r['rels']['cross']] == ['pro_agenda_items']

def test_dependencies_and_callers(engine):
    d = engine.query('server/agenda.py', rels=['deps'])
    assert 'deps' in d['rels']
    c = engine.query('tests/test_agenda.py', rels=['deps'])
    assert 'server/agenda.py' in {x['where'] for x in c['rels']['deps']}
    cal = engine.query('server/agenda.py', rels=['callers'])
    assert 'tests/test_agenda.py' in {x['where'] for x in cal['rels']['callers']}

def test_path_between_nodes_walks_evidence_only(engine):
    r = engine.query('server/lease.js', rels=['path'], to='pro_agenda_items')
    p = r['rels']['path']
    assert p is None or all(h['evidence'] for h in p)
    r = engine.query('chg:alpha:agenda-reminders', rels=['path'], to='server/agenda.py')
    assert len(r['rels']['path']) == 1 and r['rels']['path'][0]['rel'] in ('mentions', 'touches')

def test_ambiguous_and_missing_nodes(engine):
    r = engine.query('startSweep')
    assert r['ok'] is False and r['error'] == 'ambiguous' and len(r['candidates']) == 2
    assert engine.query('startSweep', repo='alpha')['ok'] is False      # still two (both in alpha)
    assert engine.query('doesNotExistAnywhere')['error'] == 'not-found'
    assert engine.query('server/agenda.py:6')['node']['name'] == 'reminder_text'      # path:line → the enclosing symbol

def test_diagram_is_mermaid_with_at_most_28_nodes(engine):
    r = engine.query('chg:alpha:agenda-reminders', rels=['code'])
    d = r['diagram']
    assert d.startswith('flowchart LR') and 'classDef hit' in d and d.count(':::') <= 28
    assert '-.->' in d or '-->' in d

def test_gaps(engine):
    g = engine.gaps('alpha')['gaps']['alpha']
    assert g['requirements'] == 3
    assert [x['name'] for x in g['req_without_code']['items']] == ['누구도 구현하지 않은 약속']
    assert [x['name'] for x in g['req_without_test']['items']] == ['누구도 구현하지 않은 약속']
    names = {x['name'] for x in g['files_without_spec']['items']}
    assert '001_agenda.sql' in names and 'agenda.py' not in names and 'lease.js' not in names
    assert '빠졌다는 뜻은 아니에요' in g['say']
    assert 'error' in engine.gaps('erp')['gaps']['erp']       # a repo with no graph yet is said so

def test_gaps_for_one_capability(engine):
    g = engine.gaps('alpha', cap='orphan-cap')['gaps']['alpha']
    assert g['requirements'] == 1 and g['req_without_code']['count'] == 1
    g = engine.gaps('alpha', cap='agenda-reminders')['gaps']['alpha']
    assert g['requirements'] == 2 and g['req_without_code']['count'] == 0

def test_status(engine):
    s = engine.status()
    assert s['ok'] and s['meta']['repos'].keys() == {'alpha', 'beta'}
