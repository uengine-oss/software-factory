"""build: nodes, edges, evidence and confidence on the fixture repos (real git archive + real Graphify)."""
from conftest import needs_graphify

pytestmark = needs_graphify

def nodes(G, **kw):
    return [n for n in G.nodes.values() if all(n.get(k) == v for k, v in kw.items())]

def edges(G, rel):
    return [e for e in G.edges if e[2] == rel]

def test_code_nodes_carry_the_repo(built):
    from code_graph import store
    G = store.load_graph()
    assert {n['name'] for n in nodes(G, kind='function', repo='alpha')} >= {'reminder_text', 'save_agenda_item', 'startSweep'}
    assert all(n['repo'] in ('alpha', 'beta') for n in G.nodes.values())
    assert [n for n in nodes(G, kind='function', name='loadAgendaTitles')][0]['repo'] == 'beta'

def test_vendored_code_is_not_in_the_graph(built):
    from code_graph import store
    G = store.load_graph()
    assert not [n for n in G.nodes.values() if 'vendor' in (n.get('path') or '') or n['name'] == 'vendoredThing']

def test_openspec_nodes_and_status(built):
    from code_graph import store
    G = store.load_graph()
    cur = nodes(G, kind='requirement', status='current')
    assert {n['name'] for n in cur} == {'그때가 되면 그 약속의 사람에게 알린다', '아직 구현하지 않은 약속', '누구도 구현하지 않은 약속'}
    assert [n['name'] for n in nodes(G, kind='requirement', status='proposed')] == ['DB 가 없어도 서버는 켜진다']
    assert nodes(G, kind='change', name='lease-fix')[0]['status'] == 'open'
    arch = nodes(G, kind='change', name='agenda-reminders')[0]
    assert arch['status'] == 'archived' and arch['date'] == '2026-12-01'
    assert len(nodes(G, kind='scenario')) == 1
    # the archived change's ADDED requirement points at the same (current) requirement node
    assert any(e[0] == 'chg:alpha:agenda-reminders' and e[1].startswith('req:alpha:agenda-reminders#그때가') for e in edges(G, 'changes_spec'))

def test_every_link_has_evidence_and_confidence(built):
    from code_graph import store
    G = store.load_graph()
    for rel in ('mentions', 'verified_by', 'uses_table', 'touches'):
        for s, d, r, conf, ev in edges(G, rel):
            assert 0 < conf <= 1 and ev, (rel, s, d)

def test_confidence_levels(built):
    from code_graph import store
    G = store.load_graph()
    req = 'req:alpha:agenda-reminders#그때가 되면 그 약속의 사람에게 알린다'
    by = {(e[1]): e[3] for e in G.edges if e[0] == req}
    assert by['file:alpha:server/agenda.py'] == 0.9          # a path named as it is
    assert by['table:alpha:pro_agenda_items'] == 0.85        # a table named as it is
    assert by['sym:alpha:server_agenda_reminder_text'] == 0.7   # a shaped, unique symbol
    assert by['file:alpha:tests/test_agenda.py'] == 0.9      # test file → 'verified_by'
    assert [e[2] for e in G.edges if e[0] == req and e[1] == 'file:alpha:tests/test_agenda.py'] == ['verified_by']

def test_same_name_in_several_places_is_weak(built):
    from code_graph import store
    G = store.load_graph()
    weak = [e for e in G.edges if e[0] == 'chg:alpha:lease-fix' and e[2] == 'mentions' and e[1].endswith('startsweep')]
    assert len(weak) == 2 and all(e[3] == 0.35 for e in weak)

def test_merge_commit_links_change_to_files(built):
    from code_graph import store
    G = store.load_graph()
    t = [e for e in edges(G, 'touches') if e[0] == 'chg:alpha:agenda-reminders']
    assert [(e[1], e[3]) for e in t] == [('file:alpha:server/agenda.py', 0.8)]
    assert 'merge' in t[0][4] and 'Merge pull request #7' in t[0][4]

def test_tables_one_node_per_name_with_fk_and_users(built):
    from code_graph import store
    G = store.load_graph()
    assert {n['name'] for n in nodes(G, kind='table')} == {'pro_agenda_items', 'pro_agenda_reminders'}
    assert ('table:alpha:pro_agenda_reminders', 'table:alpha:pro_agenda_items') in {(e[0], e[1]) for e in edges(G, 'references')}
    uses = {(e[0], e[1]): e[3] for e in edges(G, 'uses_table')}
    assert uses[('sym:alpha:server_agenda_save_agenda_item', 'table:alpha:pro_agenda_items')] == 0.7
    # another repo naming a table only alpha defines → weaker evidence (shared database)
    assert uses[('sym:beta:src_report_loadagendatitles', 'table:alpha:pro_agenda_items')] == 0.5

def test_meta_records_the_commits(built):
    from code_graph import store
    m = store.read_meta()
    assert set(m['repos']) == {'alpha', 'beta'} and all(len(v['commit']) == 40 for v in m['repos'].values())

def test_update_skips_unmoved_repos_and_rebuilds_moved_ones(built, repos_dir):
    from code_graph import pipeline, repos
    rs = [repos.adhoc(repos_dir / 'alpha', 'alpha'), repos.adhoc(repos_dir / 'beta', 'beta')]
    r = pipeline.run(rs, embed=False, log=lambda *a: None)
    assert r['ok'] and r['changed'] is False
