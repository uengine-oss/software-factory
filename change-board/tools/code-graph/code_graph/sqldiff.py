"""Two versions of a repository's .sql files -> what a change does to the database: tables and columns before and after,
and the statements it adds (the ones that touch rows, with their condition).

Reads with the same grammar and the same replay as the ERD (`schema.py`) — nothing is matched by pattern and nothing connects to
a database. Values are left out: an inserted row or a literal can be a customer's, so a statement is named, not quoted; a condition
is only given back when it is made of columns and constants of one table (that is all a row count needs).

    python -m code_graph.sqldiff < {"base": {path: text}, "head": {path: text}}   ->  JSON on stdout
"""
import json, sys

from . import schema

PLAIN = {'ColumnRef', 'A_Const', 'A_Expr', 'BoolExpr', 'NullTest', 'BooleanTest', 'TypeCast', 'List', 'String', 'A_ArrayExpr', 'Integer'}
KIND = {'UpdateStmt': 'update', 'DeleteStmt': 'delete', 'InsertStmt': 'insert', 'MergeStmt': 'merge', 'CopyStmt': 'copy', 'TruncateStmt': 'truncate', 'IndexStmt': 'index',
        'CreateFunctionStmt': 'function', 'ViewStmt': 'view', 'CreateTrigStmt': 'trigger', 'CreatePolicyStmt': 'policy', 'GrantStmt': 'grant', 'DropStmt': 'drop',
        'CreateStmt': 'create table', 'AlterTableStmt': 'alter table', 'RenameStmt': 'rename', 'CreateTableAsStmt': 'create table as', 'AlterEnumStmt': 'alter enum'}


def _tables(files):
    """the state after the last statement of every folder: {(folder, 'schema.name'): table}"""
    out = {}
    for s in schema.read_sets(files):
        for t in s['tables']:
            out[s['dir'], t['id']] = t
    return out


def _col(c):
    return c['type'] + (' not null' if c.get('nn') else '') + (' (' + ', '.join(c['vals'][:12]) + ')' if c.get('vals') else '')


def _keys(t):
    fk = {'외래 키 ' + ', '.join(f['cols']): '%s(%s)%s' % (f['to'], ', '.join(f['refs']), ' ' + f['del'] if f['del'] else '') for f in t['fks']}
    uq = {'유일 ' + ', '.join(u): '있음' for u in t['uniq']}
    return dict({'기본 키': ', '.join(t['pk'])} if t['pk'] else {}, **fk, **uq)


def _diff(a, b):
    """{name: text} before and after -> rows"""
    out = []
    for k in list(b) + [k for k in a if k not in b]:
        if a.get(k) != b.get(k):
            out.append({'op': 'add' if k not in a else 'drop' if k not in b else 'change', 'what': k, 'before': a.get(k) or '', 'after': b.get(k) or ''})
    return out


def tables(base, head):
    a, b, out = _tables(base), _tables(head), []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        face = lambda t: dict({'칸 ' + c['name']: _col(c) for c in t['cols']}, **_keys(t)) if t else {}
        rows = _diff(face(x), face(y))
        if rows or not x or not y:
            out.append({'name': k[1], 'dir': k[0], 'file': (y or x)['file'], 'op': 'add' if not x else 'drop' if not y else 'change', 'rows': rows})
    return out


def _names(kind, s):
    rel = s.get('relation') or s.get('into', {}).get('rel') or s.get('view') or s.get('table') or {}
    if kind == 'TruncateStmt':
        return [((r.get('RangeVar') or {}).get('relname')) for r in s.get('relations') or []]
    if kind == 'CreateFunctionStmt':
        return ['.'.join(schema._names(s.get('funcname')))]
    if kind == 'DropStmt':
        return ['.'.join(schema._names((o.get('List') or {}).get('items')) or [schema._s(o)]) for o in s.get('objects') or []]
    return [('%s.%s' % (rel['schemaname'], rel['relname']) if rel.get('schemaname') else rel['relname'])] if rel.get('relname') else []


def _statements(path, text):
    """[(what it is, text without blanks)] of a file, a DO block opened up"""
    out = []
    plain = schema._plain(text)
    try:
        parts = schema.split(plain, with_parser=False, only_slices=True)
    except Exception:
        return [({'kind': 'unread', 'names': [], 'file': path, 'line': 1, 'where': None}, plain)]
    for sl in parts:
        body = plain[sl]
        own = schema._skip_blank(body)
        line = plain.count('\n', 0, sl.start + len(body) - len(own)) + 1
        for got in schema._parse(body):
            if got is None:
                out.append(({'kind': 'unread', 'names': [], 'file': path, 'line': line, 'where': None}, own))
                continue
            out += _one(got[0], path, line, own, False)
    return out


def _one(stmt, path, line, own, inside):
    kind, s = next(iter(stmt.items()))
    if kind == 'DoStmt':
        qs, dyn, out = [], [], []
        try:
            schema._queries(json.loads(schema.parse_plpgsql_json(own)), qs, dyn)
        except Exception:
            dyn.append(1)
        for q in qs:
            for sub in schema._parse(q):
                if sub:
                    out += _one(sub[0], path, line, q, True)
        return out + [({'kind': 'dynamic', 'names': [], 'file': path, 'line': line, 'where': None}, own)] * bool(dyn)
    if kind not in KIND:
        return []
    r = {'kind': KIND[kind], 'names': [n for n in _names(kind, s) if n], 'file': path, 'line': line, 'where': None}
    if kind in ('UpdateStmt', 'DeleteStmt') and not inside:
        r['where'] = where_of(own)
    if kind == 'IndexStmt':
        r['concurrent'] = bool(s.get('concurrent'))
    return [(r, own)]


def where_of(sql):
    """'' = every row · a condition of plain comparisons · None = cannot be counted without running the change's own logic"""
    from pglast import ast, parse_sql
    from pglast.stream import RawStream
    try:
        s = parse_sql(sql)[0].stmt
        if s.withClause or (s.fromClause if isinstance(s, ast.UpdateStmt) else s.usingClause):
            return None
        if s.whereClause is None:
            return ''
        if not _plain_only(s.whereClause):
            return None
        return ' '.join(RawStream()(s.whereClause).split())
    except Exception:
        return None


def _plain_only(n):
    from pglast import ast
    if isinstance(n, (tuple, list)):
        return all(_plain_only(x) for x in n)
    if isinstance(n, ast.Node):
        if type(n).__name__ not in PLAIN | {'Float', 'Boolean', 'BitString', 'TypeName'}:
            return False
        return all(_plain_only(getattr(n, k)) for k in n)
    return True


def statements(base, head):
    """statements that are in the new files and were not in the old ones"""
    old = {' '.join(t.split()) for p, x in base.items() for _, t in _statements(p, x)}
    return [r for p in sorted(head, key=schema.natural_key) if base.get(p) != head[p] for r, t in _statements(p, head[p]) if ' '.join(t.split()) not in old]


def diff(base, head):
    if not schema.available():
        return {'ok': False, 'error': 'SQL 문법기(pglast)가 없음'}
    return {'ok': True, 'tables': tables(base, head), 'statements': statements(base, head)}


if __name__ == '__main__':
    d = json.load(sys.stdin)
    json.dump(diff(d['base'], d['head']), sys.stdout, ensure_ascii=False)
