import pytest
from code_graph import schema, sqldiff

pytestmark = pytest.mark.skipif(not schema.available(), reason='pglast 없음')
BASE = {'db/1_a.sql': "create table notes (id int primary key, title text, status text check (status in ('a','b')));\ncreate table tags(id int);"}


def test_tables_before_and_after():
    head = dict(BASE, **{'db/2_b.sql': "alter table notes add column archived_at timestamptz;\nalter table notes alter column title type varchar(80);\n"
                                       "alter table notes alter column title set not null;\ndrop table tags;\ncreate table bins(id int, note_id int references notes(id) on delete cascade);"})
    d = {t['name']: t for t in sqldiff.diff(BASE, head)['tables']}
    assert d['public.tags']['op'] == 'drop' and d['public.bins']['op'] == 'add'
    assert {(r['op'], r['what'], r['before'], r['after']) for r in d['public.notes']['rows']} == {
        ('add', '칸 archived_at', '', 'timestamptz'), ('change', '칸 title', 'text', 'varchar(80) not null')}
    assert any(r['what'] == '외래 키 note_id' and 'CASCADE' in r['after'] for r in d['public.bins']['rows'])


def test_edited_file_gives_only_new_statements_and_plain_conditions():
    head = {'db/1_a.sql': BASE['db/1_a.sql'] + """
update notes set status = 'b' where status = 'a' and title is not null;
update notes set title = lower(title) where length(title) > 3;
update notes n set title = t.id from tags t where t.id = n.id;
delete from tags;
insert into tags values (70707);
do $$ begin update notes set title = 'x'; execute 'drop table x'; end $$;
create index concurrently i on notes(title);"""}
    got = sqldiff.diff(BASE, head)['statements']
    assert [(s['kind'], s['names'], s['where']) for s in got] == [
        ('update', ['notes'], "status = 'a' AND title IS NOT NULL"), ('update', ['notes'], None), ('update', ['notes'], None), ('delete', ['tags'], ''),
        ('insert', ['tags'], None), ('update', ['notes'], None), ('dynamic', [], None), ('index', ['notes'], None)]
    assert got[0]['line'] == 3
    assert '70707' not in str(got)          # 넣는 값은 싣지 않는다


def test_same_files_and_unreadable():
    assert sqldiff.diff(BASE, BASE) == {'ok': True, 'tables': [], 'statements': []}
    assert sqldiff.diff({}, {'x.sql': 'this is not sql;'})['statements'][0]['kind'] == 'unread'
