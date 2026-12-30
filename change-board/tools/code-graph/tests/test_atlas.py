"""The dashboard's architecture documents (atlas.py · schema.py): the ERD replay, the folder map, spec list, links, and what must not be in them."""
import json, os, subprocess
from pathlib import Path

import pytest

from conftest import needs_graphify
from fixture_repo import make_alpha, _git, _w

schema = pytest.importorskip('code_graph.schema')
if not schema.available():
    pytest.skip('pglast is not installed', allow_module_level=True)
from code_graph import atlas, evidence, pipeline   # noqa: E402


def one(sql, name='sql/001.sql'):
    return schema.read_sets({name: sql} if isinstance(sql, str) else sql)[0]

def table(s, name):
    return next(t for t in s['tables'] if t['name'] == name)

def test_migrations_are_replayed_in_order():
    s = one({'db/001.sql': "create table a (id int primary key, old text, x text default 'sk-secret-default'); create table gone (id int);",
             'db/002.sql': "alter table a rename column old to title; alter table a add column b_id uuid not null; drop table gone; create table b (id uuid primary key);"
                           "alter table a add constraint f foreign key (b_id) references b(id) on delete cascade; comment on table a is '첫 테이블';",
             'db/003.sql': "alter table a drop column x; alter table b rename to bb;"})
    assert [t['name'] for t in s['tables']] and {t['name'] for t in s['tables']} == {'a', 'bb'}
    a = table(s, 'a')
    assert [c['name'] for c in a['cols']] == ['id', 'title', 'b_id'] and a['desc'] == '첫 테이블' and a['pk'] == ['id']
    assert a['fks'][0]['to'].endswith('bb') and a['fks'][0]['known']
    assert 'sk-secret-default' not in json.dumps(s)

def test_rows_and_check_text_never_leave_the_sql():
    s = one("create table t (id int primary key, k text check (k <> 'hidden-word')); insert into t values (1, 'row-secret');")
    assert 'hidden-word' not in json.dumps(s) and 'row-secret' not in json.dumps(s)

ORDERS = """-- 파일 머리

-- 주문 한 건
create table orders (
  id int primary key, -- 번호
  -- 주문이
  -- 어디까지 왔나
  st text check (st in ('a','b')),      -- 상태
                                        -- 이어지는 말
  k kind not null,
  n int check (n >= 0 and n < 5),
  z text check (z <> 'hidden'),
  m text check (m is null or m = any(array['x','y']::text[]))
);
alter table orders add column memo text; -- 적어 둔 말
-- 끝난 때
alter table orders add column done_at timestamptz;
create type kind as enum ('p','q'); alter type kind add value 'r' before 'q'; alter type kind rename value 'p' to 'pp';
alter table orders drop constraint orders_st_check; alter table orders add constraint c check (st = 'a' or st = 'b' or st = 'c');
comment on column orders.k is '갈래';"""

def test_what_the_authors_wrote_comes_with_its_place():
    t = table(one(ORDERS), 'orders')
    c = {x['name']: x for x in t['cols']}
    assert (t['desc'], t['from'], t['at']) == ('주문 한 건', 'note', ['sql/001.sql', 4])
    assert (c['id']['desc'], c['id']['at'][1]) == ('번호', 5)
    assert c['st']['desc'] == '상태 이어지는 말'                         # the comment beside wins over the one above
    assert (c['memo']['desc'], c['memo']['at'][1], c['done_at']['desc']) == ('적어 둔 말', 15, '끝난 때')
    assert (c['k']['desc'], c['k']['from'], c['k']['at'][1]) == ('갈래', 'comment', 20)
    assert 'desc' not in c['n'] and 'desc' not in c['z']

def test_closed_lists_and_limits_are_the_last_state():
    t = table(one(ORDERS), 'orders')
    c = {x['name']: x for x in t['cols']}
    assert (c['st']['vals'], c['st']['by']) == (['a', 'b', 'c'], 'check') and c['m']['vals'] == ['x', 'y']
    assert (c['k']['vals'], c['k']['by']) == (['pp', 'r', 'q'], 'enum')
    assert c['n']['range'] == '>= 0 · < 5' and 'vals' not in c['z'] and t['checks'] == 1 and 'hidden' not in json.dumps(t)

def test_a_comment_that_opens_the_file_is_the_files():
    s = one("-- People: who joined\n-- and who left.\ncreate table a (id int);\n\n-- 휴가 한 건\ncreate table b (id int);")
    assert (table(s, 'a')['from'], table(s, 'b')['from'], table(s, 'b')['desc']) == ('file', 'note', '휴가 한 건')

def test_table_names_in_code():
    names = lambda line: list(evidence._names_in(line, {'pro_items'}, {'jobs'}))
    assert names("await db.from('jobs').select()") == [('jobs', 2)] and names('insert into erp.jobs values') == [('jobs', 0)]
    assert names('const jobs = 3') == [] and names('x = pro_items2') == [] and names('update pro_items set') == [('pro_items', 0)]

def test_evidence_lines_are_masked_and_only_for_what_has_no_words():
    core = {'files': [['a.js', 1, 9, '', 0], ['b.js', 1, 9, '적힌 말', 0], ['t.js', 0, 9, '', 1]], 'uses': []}
    syms = {'syms': [[0, 'go', 'f', 3, ''], [1, 'run', 'f', 2, '']], 'calls': [1, 0]}
    code = {'a.js': ['x'] * 2 + ['function go() {', "  db.from('jobs').insert({ st: 'open' })", '}'] + ['y'] * 4, 'b.js': ['z'] * 9, 't.js': ['q'] * 9}
    sql = {'s.sql': "create table jobs (id int, st text);\ncreate function f() as $$ insert into jobs values (1) $$;"}
    sets = schema.read_sets(sql)
    got = evidence.collect(core, syms, sets, sql, code, {'spec.md': ['# x', '`jobs` 는 일감']}, [('jobs', 'spec.md', 2)], mask=lambda s: s.replace('open', '***'))
    assert [(x['k'], x['id']) for x in got] == [('t', '0:public.jobs'), ('f', 'a.js'), ('s', 'a.js#go')]
    lines = {(p, n): t for p, n, t in got[0]['lines']}
    assert lines[('s.sql', 1)].startswith('create table') and ('s.sql', 2) in lines and ('spec.md', 2) in lines
    assert "'***'" in lines[('a.js', 4)] and 'open' not in json.dumps(got)

ROWS = {
    'plain': "insert into pro_jobs values\n  (1, 'Kim'),\n  (2, 'Lee');",
    'with': "with a as (insert into pro_jobs values (1, 'Kim') returning id) select 1;",
    'copy': "copy pro_jobs from stdin;\n3\tPark insert into pro_jobs\n\\.\n",
    'merge': "merge into pro_jobs j using (values (1, 'Kim')) v(id, st) on j.id = v.id when not matched then insert values (v.id, v.st);",
    'broken': "insert into pro_jobs values (1, 'Kim',,);",
    'do': "do $$ begin\n if true then\n insert into pro_jobs values (1, 'Kim');\n end if; end $$;",
    'do for': "do $$ declare r record; begin\n for r in insert into pro_jobs values (1, 'Kim') returning id loop null; end loop; end $$;",
    'do text': "do $$ begin\n execute format('insert into pro_jobs values (1, %L)', 'Kim'); end $$;",
    'do text parts': "do $$ begin\n execute 'ins' || 'ert into pro_jobs values (''Kim'')'; end $$;",
    'unclosed': "insert into pro_jobs values (1, 'Kim'); insert into pro_jobs values ('Lee",
}

@pytest.mark.parametrize('kind', ROWS)
@pytest.mark.parametrize('where', ['db/1.sql', 'db/2.sql', 'seeds/1.sql'])
def test_rows_put_in_by_sql_are_never_evidence(kind, where):
    sql = {'db/1.sql': "create table pro_jobs (id int, st text default 'new');\ncreate function f() returns void language sql as $$ insert into pro_jobs values (1, 'open') $$;\n"}
    sql[where] = sql.get(where, '') + ROWS[kind]
    got = evidence.collect({'files': [], 'uses': []}, {'syms': [], 'calls': []}, schema.read_sets(sql), sql, {}, {}, [])
    text = json.dumps(got)
    assert [n for n in ('Kim', 'Lee', 'Park') if n in text] == []
    if (where, kind) != ('db/1.sql', 'unclosed'):          # a file that cannot be cut into statements gives no table either
        assert "'open'" in text and "'new'" in text

def test_what_cannot_be_read_is_counted_not_hidden():
    s = one("create table t (id int);\ncreate table broken (id int,,);\ncreate table u (id int);")
    assert {t['name'] for t in s['tables']} >= {'t', 'u'} and s['unreadCount'] == 1

def test_folders_with_sql_are_separate_designs():
    sets = schema.read_sets({'a/1.sql': 'create table t (id int);', 'b/1.sql': 'create table t (id int); create table u (id int);'})
    assert [x['dir'] for x in sets] == ['b', 'a']

@pytest.mark.parametrize('path,secret', [('.env', True), ('a/.env.production', True), ('k/server.pem', True), ('id_rsa', True), ('server/lib/env.js', False), ('README.md', False)])
def test_secret_files(path, secret):
    assert pipeline.is_secret_file(path) is secret

def test_config_files_are_not_input():
    assert atlas.skip_input('deploy/values.yaml') and atlas.skip_input('config/app.json')
    assert not atlas.skip_input('web/tsconfig.json') and not atlas.skip_input('server/a.py')

def test_modules_open_the_biggest_folder_while_the_picture_stays_small():
    paths = [f'server/{d}/{i}.js' for d in ('lib', 'routes', 'eval') for i in range(40)] + [f'web/{i}.js' for i in range(30)] + ['tiny/a.js']
    ms = atlas.cut_modules(paths)
    major = {m['path'] for m in ms if not m['minor']}
    assert major == {'server/lib', 'server/routes', 'server/eval', 'web'} and len(major) <= atlas.MODULES_MAX
    assert sum(m['n'] for m in ms) == len(paths)

def test_picture_never_has_more_folders_than_the_limit():
    ms = atlas.cut_modules([f'm{d}/f{i}.js' for d in range(30) for i in range(30)])
    assert len(ms) == 30 and sum(not m['minor'] for m in ms) == atlas.MODULES_MAX == 14

@pytest.fixture(scope='module')
def out(tmp_path_factory):
    d = tmp_path_factory.mktemp('atlas')
    root = make_alpha(d / 'alpha')
    _w(root, '.env', 'DB_PASSWORD=super-secret-value\n')
    _w(root, 'deploy/prod.yaml', 'token: yaml-secret-value\n')
    _git(root, 'add', '-A', '-f'); _git(root, 'commit', '-q', '-m', 'config')
    old = os.environ.get('CODE_GRAPH_HOME')
    os.environ['CODE_GRAPH_HOME'] = str(d / 'home')
    try:
        commit = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, encoding='utf-8', errors='replace').stdout.strip()
        meta = atlas.export({'repo': 'alpha', 'path': str(root), 'ref': 'main', 'commit': commit}, d / 'out', gh='o/alpha', log=lambda *a: None)
    finally:
        if old is None:
            os.environ.pop('CODE_GRAPH_HOME')
        else:
            os.environ['CODE_GRAPH_HOME'] = old
    return d / 'out', meta, commit

@needs_graphify
def test_export_links_files_specs_and_tables(out):
    d, meta, commit = out
    assert all(p['ok'] and p['commit'] == commit and p['seconds'] >= 0 for p in meta['parts'].values()), meta
    core, sy, erd, specs = (json.loads((d / f'{n}.json').read_text(encoding='utf-8')) for n in ('core', 'symbols', 'erd', 'specs'))
    assert core['commit'] == sy['commit'] == commit
    paths = [f[0] for f in core['files']]
    ag = paths.index('server/agenda.py')
    assert core['files'][ag][3].startswith('약속 알림 문구')
    assert not any(p.endswith(('.sql', '.min.js')) for p in paths)
    assert {s[1] for s in sy['syms'] if s[0] == ag} >= {'reminder_text', 'AgendaStore', 'cancel_agenda_item'}
    items = next(t['id'] for t in erd['sets'][0]['tables'] if t['name'] == 'pro_agenda_items')
    assert [items, ag] in [x[:2] for x in core['tableUse']]
    si = next(i for i, p in enumerate(core['specs']) if 'agenda-reminders' in p)
    assert [si, ag, 0] in [x[:3] for x in core['links']]
    assert 'src' not in erd['sets'][0] and 'ctx' in meta and meta['ctx']['items'] == len(json.loads((d / 'ctx.json').read_text(encoding='utf-8'))['items'])
    s = specs['specs'][si]
    assert s['r'] == 2 and s['at'] and json.loads((d / f"{s['f']}.json").read_text(encoding='utf-8'))['body'].startswith('# agenda-reminders')

@needs_graphify
def test_no_secret_reaches_the_documents(out):
    d, _, _ = out
    text = '\n'.join(p.read_text(encoding='utf-8') for p in d.glob('*.json'))
    for w in ('super-secret-value', 'yaml-secret-value', 'sk-live-AbCdEf', 'kim.owner@example.com', '.env"', 'prod.yaml'):
        assert w not in text, w

def test_a_repository_without_code_is_an_empty_map_not_a_failure(tmp_path, monkeypatch):
    monkeypatch.setenv('CODE_GRAPH_HOME', str(tmp_path / 'home'))
    root = tmp_path / 'docs'; root.mkdir()
    _git(root, 'init', '-q', '-b', 'main'); _w(root, 'README.md', '# 문서만\n'); _git(root, 'add', '-A'); _git(root, 'commit', '-q', '-m', 'x')
    meta = atlas.export({'repo': 'docs', 'path': str(root), 'ref': 'main', 'commit': 'HEAD'}, tmp_path / 'out', log=lambda *a: None)
    assert meta['parts']['map']['ok'] and meta['parts']['map']['files'] == 0

@needs_graphify
def test_one_failed_artefact_leaves_the_others(tmp_path, monkeypatch):
    monkeypatch.setenv('CODE_GRAPH_HOME', str(tmp_path / 'home'))
    root = make_alpha(tmp_path / 'alpha')
    monkeypatch.setattr(pipeline, 'run_graphify', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('graphify died')))
    meta = atlas.export({'repo': 'alpha', 'path': str(root), 'ref': 'main', 'commit': 'HEAD'}, tmp_path / 'out', log=lambda *a: None)
    assert not meta['parts']['map']['ok'] and 'graphify died' in meta['parts']['map']['error']
    assert meta['parts']['erd']['ok'] and meta['parts']['specs']['ok'] and not (tmp_path / 'out' / 'core.json').exists()
    assert not meta['trace']['ok'] and 'graphify died' in meta['trace']['error'] and not (tmp_path / 'out' / 'trace.json').exists() and not (tmp_path / 'out' / 'ask.json').exists()

def test_two_exports_of_one_repository_take_turns(tmp_path):
    import threading, time
    seen = []
    def one(n):
        with atlas._alone(tmp_path / 'r'):
            seen.append(('in', n)); time.sleep(.05); seen.append(('out', n))
    ts = [threading.Thread(target=one, args=(i,)) for i in range(3)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert all(a[0] == 'in' and b == ('out', a[1]) for a, b in zip(seen[::2], seen[1::2]))
