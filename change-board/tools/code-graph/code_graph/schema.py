"""SQL files -> the database design as it stands now (tables · columns · keys · relations), for the ERD.

Every statement is read with PostgreSQL's own grammar (libpg_query through `pglast`), never with patterns: the files of one
folder are replayed in file-name order (`02` before `10`), so what comes out is the state after the last migration, not the
first CREATE. Nothing connects to a database.

A *set* is one folder that defines tables. A repository can have several (its own migrations, a docker init folder, a
compatibility schema): they are different databases or different histories, so they are never merged; the set with the most
tables comes first. What cannot be read (a psql-only file, SQL built as a string at run time) is counted and named, not hidden.

What the authors wrote about it comes along with the place it was read from: COMMENT ON, the comment beside or right above a
column, the comment right above CREATE TABLE. A closed list of values comes from an enum type or from a CHECK that lists them
(`x IN (…)`, `x = ANY (…)`, `x = 'a' OR x = 'b'`), a number range from a CHECK that compares with numbers.

Column defaults, inserted rows and every other check expression are left out on purpose: literal values can be written there
that are not part of the design (such a check is only counted).
"""
import json, posixpath

try:
    from pglast.parser import parse_sql_json, parse_plpgsql_json, scan, split
except ImportError:                                   # the tool still works without the ERD
    parse_sql_json = parse_plpgsql_json = scan = split = None

DESC_MAX = 320

def available():
    return parse_sql_json is not None

# ---------------------------------------------------------------- names and types

def natural_key(path):
    """`2_x.sql` before `10_x.sql`: runs of digits compare as numbers."""
    out, cur, digit = [], '', None
    for ch in posixpath.basename(path).lower():
        d = ch.isdigit() and ch.isascii()
        if d != digit and cur:
            out.append((0, int(cur), '') if digit else (1, 0, cur)); cur = ''
        cur += ch; digit = d
    if cur:
        out.append((0, int(cur), '') if digit else (1, 0, cur))
    return out, path

def _s(node):
    """a String node -> its text"""
    if not isinstance(node, dict):
        return ''
    v = node.get('String') or {}
    return v.get('sval') or v.get('str') or ''

def _names(lst):
    return [x for x in (_s(n) for n in lst or []) if x]

SHORT = {'int4': 'integer', 'int8': 'bigint', 'int2': 'smallint', 'bool': 'boolean', 'float8': 'double', 'float4': 'real',
         'timestamptz': 'timestamptz', 'bpchar': 'char'}

def type_text(tn):
    if not tn:
        return ''
    names = [x for x in _names(tn.get('names')) if x != 'pg_catalog']
    t = SHORT.get(names[-1], '.'.join(names)) if names else '?'
    mods = []
    for m in tn.get('typmods') or []:
        v = ((m.get('A_Const') or {}).get('ival') or {})
        if v:
            mods.append(str(v.get('ival', 0)))
    if mods and t not in ('interval',):
        t += '(' + ','.join(mods) + ')'
    return t + '[]' * len(tn.get('arrayBounds') or [])

# ---------------------------------------------------------------- the state while replaying

FK_ACTION = {'c': 'CASCADE', 'n': 'SET NULL', 'd': 'SET DEFAULT', 'r': 'RESTRICT'}

class State:
    def __init__(self):
        self.tables = {}        # 'schema.name' -> table dict
        self.views = {}
        self.enums = {}         # type name -> its values in order
        self.path = ['public']
        self.unread = []        # {file, line, why}
        self.dynamic = 0        # statements built as a string at run time: they cannot be read from the file
        self.pending = []       # ALTERs of a table no file has made yet (a later file, or another system, makes it)

    def key(self, rv):
        return f"{rv.get('schemaname') or self.path[0]}.{rv.get('relname')}"

    def find(self, rv):
        """the table a statement means: its own schema, else the search path, else a table of that name when only one exists"""
        name = rv.get('relname')
        if rv.get('schemaname'):
            return self.tables.get(f"{rv['schemaname']}.{name}")
        for s in self.path + ['public']:
            t = self.tables.get(f'{s}.{name}')
            if t:
                return t
        same = [t for t in self.tables.values() if t['name'] == name]
        return same[0] if len(same) == 1 else None

def _table(schema, name, file, line):
    return {'schema': schema, 'name': name, 'file': file, 'line': line, 'cols': [], 'pk': [], 'fks': [], 'uniq': [], 'desc': '', 'checks': {}, 'src': []}

def _col(t, name):
    return next((c for c in t['cols'] if c['name'] == name), None)

def _constraint(st, t, con, col=None):
    kind = con.get('contype')
    keys = _names(con.get('keys')) or ([col] if col else [])
    name = con.get('conname')
    if kind == 'CONSTR_PRIMARY':
        t['pk'] = keys
        t['pkname'] = name or t['name'] + '_pkey'
        for k in keys:
            c = _col(t, k)
            if c:
                c['nn'] = True
    elif kind == 'CONSTR_UNIQUE':
        t['uniq'].append({'cols': keys, 'cname': name or f"{t['name']}_{'_'.join(keys)}_key"})
    elif kind == 'CONSTR_NOTNULL':
        c = _col(t, col or '')
        if c:
            c['nn'] = True
    elif kind == 'CONSTR_CHECK':
        t['checks'][name or f"{t['name']}_{col}_check" if col else name or f"{t['name']}_check{len(t['checks'])}"] = _check(con.get('raw_expr') or {})
    elif kind == 'CONSTR_FOREIGN':
        src = _names(con.get('fk_attrs')) or keys
        rv = con.get('pktable') or {}
        t['fks'].append({'cols': src, 'to': f"{rv.get('schemaname') or st.path[0]}.{rv.get('relname')}", 'given': bool(rv.get('schemaname')),
                         'refs': _names(con.get('pk_attrs')), 'del': FK_ACTION.get(con.get('fk_del_action'), ''),
                         'cname': name or f"{t['name']}_{'_'.join(src)}_fkey"})

# ---------------------------------------------------------------- what a CHECK says about one column

def _const(n):
    if 'TypeCast' in n:
        return _const(n['TypeCast'].get('arg') or {})
    c = n.get('A_Const')
    if c is None or c.get('isnull'):
        return None
    if 'sval' in c:
        return c['sval'].get('sval', '')
    if 'ival' in c:
        return c['ival'].get('ival', 0)
    if 'fval' in c:
        return float(c['fval'].get('fval', '0'))
    return None

def _column_of(n):
    while 'TypeCast' in n:
        n = n['TypeCast'].get('arg') or {}
    names = _names((n.get('ColumnRef') or {}).get('fields'))
    return names[-1] if names else None

def _array(n):
    while 'TypeCast' in n:
        n = n['TypeCast'].get('arg') or {}
    return (n.get('A_ArrayExpr') or {}).get('elements') or []

FLIP = {'<': '>', '>': '<', '<=': '>=', '>=': '<=', '=': '='}

def _check(e):
    """-> {'col', 'vals': [text …]} for a list of values, {'col', 'range': [[op, number] …]} for number limits, or {} (only counted)"""
    if 'BoolExpr' in e:
        op, args = e['BoolExpr'].get('boolop'), e['BoolExpr'].get('args') or []
        args = [a for a in args if not (op == 'OR_EXPR' and (a.get('NullTest') or {}).get('nulltesttype') == 'IS_NULL')]
        got = [_check(a) for a in args]
        if not got or any(not g or g['col'] != got[0]['col'] for g in got):
            return {}
        if len(got) == 1:
            return got[0]
        if op == 'OR_EXPR' and all('vals' in g for g in got):
            return {'col': got[0]['col'], 'vals': list(dict.fromkeys(v for g in got for v in g['vals']))}
        if op == 'AND_EXPR' and all('range' in g for g in got):
            return {'col': got[0]['col'], 'range': [x for g in got for x in g['range']]}
        return {}
    x = e.get('A_Expr') or {}
    op, kind = (_names(x.get('name')) or [''])[-1], x.get('kind')
    left, right = x.get('lexpr') or {}, x.get('rexpr') or {}
    if kind in ('AEXPR_IN', 'AEXPR_OP_ANY') and op == '=':
        items = ((right.get('List') or {}).get('items') or []) if kind == 'AEXPR_IN' else _array(right)
        vals = [_const(i) for i in items]
        return {'col': _column_of(left), 'vals': [str(v) for v in vals]} if _column_of(left) and vals and None not in vals else {}
    if kind == 'AEXPR_BETWEEN' and _column_of(left):
        lo, hi = ([_const(i) for i in (right.get('List') or {}).get('items') or []] + [None, None])[:2]
        return {'col': _column_of(left), 'range': [['>=', lo], ['<=', hi]]} if all(isinstance(v, (int, float)) for v in (lo, hi)) else {}
    if kind == 'AEXPR_OP' and op in FLIP:
        if not _column_of(left):
            left, right, op = right, left, FLIP[op]
        col, v = _column_of(left), _const(right)
        if col is None or v is None:
            return {}
        if op == '=':
            return {'col': col, 'vals': [str(v)]}
        return {'col': col, 'range': [[op, v]]} if isinstance(v, (int, float)) else {}
    return {}

# ---------------------------------------------------------------- what the authors wrote beside it

def _said(lines):
    text = ' '.join(' '.join(x.strip().lstrip('-*/').rstrip('*/').strip(' -=─━*#') for x in lines).split())
    return text[:DESC_MAX].rstrip() + ('…' if len(text) > DESC_MAX else '')

def _comments(sql):
    """[(line index, column, text, stands alone on its line)] of one statement's text"""
    if '--' not in sql and '/*' not in sql:
        return []
    out = []
    try:
        toks = scan(sql)
    except Exception:
        return []
    for t in toks:
        if t.name in ('SQL_COMMENT', 'C_COMMENT'):
            nl = sql.rfind('\n', 0, t.start) + 1
            first = sql.count('\n', 0, t.start)
            alone = not sql[nl:t.start].strip()
            for i, x in enumerate(sql[t.start:t.end + 1].split('\n')):
                out.append((first + i, t.start - nl, x, alone or i > 0))
    return out

def _above(notes, row):
    """the comment lines that end right above `row`, without a blank line between"""
    by, got = {n[0]: n for n in notes if n[3]}, []
    while row - 1 in by:
        row -= 1
        got.insert(0, by[row][2])
    return got

def _char(sql, byte):
    return len(sql.encode('utf-8')[:byte].decode('utf-8', 'ignore'))

def _own_notes(t, s, file, line, sql):
    """comments inside CREATE TABLE belong to the column on their line, or to the column right below; those right above CREATE to the table"""
    notes = _comments(sql)
    skipped = len(sql) - len(_skip_blank(sql))
    top = sql.count('\n', 0, skipped)                # the row of CREATE in this text; `line` is its line in the file
    t['src'].append((file, line, line + len(sql[skipped:].rstrip().split('\n')) - 1))
    if not notes:
        return
    if not t['desc']:
        t['desc'] = _said(_above(notes, top))
        if t['desc']:
            # a block that opens the file speaks of the file: shown only when nothing better says what the table is
            t['said'] = ('file' if line - len(_above(notes, top)) <= 1 else 'note', file, line)
    rows = {}
    for e in s.get('tableElts') or []:
        cd = e.get('ColumnDef')
        if cd:
            rows[sql.count('\n', 0, _char(sql, cd.get('location', 0)))] = cd.get('colname')      # the last column on that row
    beside = {n[0]: n for n in notes if not n[3]}
    used = set()
    for row, n in beside.items():                     # a comment that goes on below, in the same place
        lines, r = [n[2]], row + 1
        while any(x[0] == r and x[3] and x[1] == n[1] for x in notes) and n[1] > 8:
            lines.append(next(x[2] for x in notes if x[0] == r)); used.add(r); r += 1
        c = _col(t, rows.get(row, ''))
        if c and not c['desc']:
            c['desc'] = _said(lines)
            c['said'] = ('note', file, line + row - top)
    rest = [n for n in notes if n[0] not in used]
    for row, name in rows.items():
        c = _col(t, name)
        got = _said(_above(rest, row)) if c and not c['desc'] and row > top else ''
        if got:
            c['desc'], c['said'] = got, ('note', file, line + row - top)

def _add_column(st, t, cd):
    if _col(t, cd.get('colname')):
        return
    t['cols'].append({'name': cd.get('colname'), 'type': type_text(cd.get('typeName')), 'nn': bool(cd.get('is_not_null')), 'desc': ''})
    for k in cd.get('constraints') or []:
        _constraint(st, t, k.get('Constraint') or {}, col=cd.get('colname'))

def _drop_column(t, name):
    t['cols'] = [c for c in t['cols'] if c['name'] != name]
    t['pk'] = [] if name in t['pk'] else t['pk']
    t['fks'] = [f for f in t['fks'] if name not in f['cols']]
    t['uniq'] = [u for u in t['uniq'] if name not in u['cols']]

def _create(st, s, file, line, sql=''):
    rv = s.get('relation') or {}
    if rv.get('relpersistence') == 't':
        return
    key = st.key(rv)
    if key in st.tables:
        return                                  # IF NOT EXISTS on a table that is there: PostgreSQL does nothing either
    schema, name = key.split('.', 1)
    t = _table(schema, name, file, line)
    st.tables[key] = t
    if s.get('partbound') and s.get('inhRelations'):
        p = st.find((s['inhRelations'][0].get('RangeVar')) or {})
        t['partOf'] = p['name'] if p else (s['inhRelations'][0].get('RangeVar') or {}).get('relname')
        if p:
            t['cols'] = [dict(c) for c in p['cols']]
    later = []
    for e in s.get('tableElts') or []:
        if 'ColumnDef' in e:
            _add_column(st, t, e['ColumnDef'])
        elif 'Constraint' in e:
            later.append(e['Constraint'])
        elif 'TableLikeClause' in e:
            src = st.find(e['TableLikeClause'].get('relation') or {})
            for c in (src or {}).get('cols', []):
                t['cols'].append(dict(c))
    for c in later:
        _constraint(st, t, c)
    _own_notes(t, s, file, line, sql)

def _alter(st, s, file, line, sql=''):
    if s.get('objtype') not in (None, 'OBJECT_TABLE'):
        return True
    t = st.find(s.get('relation') or {})
    if t is None:
        return False
    adds = [c for c in s.get('cmds') or [] if (c.get('AlterTableCmd') or {}).get('subtype') == 'AT_AddColumn']
    for c in s.get('cmds') or []:
        c = c.get('AlterTableCmd') or {}
        sub, name, d = c.get('subtype'), c.get('name'), c.get('def') or {}
        if sub == 'AT_AddColumn':
            cd = d.get('ColumnDef') or {}
            new = not _col(t, cd.get('colname'))
            _add_column(st, t, cd)
            if new and sql:
                row = sql.count('\n', 0, _char(sql, cd.get('location', 0)))
                top = sql.count('\n', 0, len(sql) - len(_skip_blank(sql)))
                notes, col = _comments(sql), _col(t, cd.get('colname'))
                said = _said([n[2] for n in notes if n[0] == row and not n[3]] or _above(notes, row if row > top else top if len(adds) == 1 else -1))
                t['src'].append((file, line + row - top, line + row - top))
                col['row'] = (file, line + row - top)
                if said:
                    col['desc'], col['said'] = said, ('note', file, line + row - top)
        elif sub == 'AT_DropColumn':
            _drop_column(t, name)
        elif sub == 'AT_AlterColumnType' and _col(t, name):
            _col(t, name)['type'] = type_text((d.get('ColumnDef') or {}).get('typeName'))
        elif sub in ('AT_SetNotNull', 'AT_DropNotNull') and _col(t, name):
            _col(t, name)['nn'] = sub == 'AT_SetNotNull'
        elif sub == 'AT_AddConstraint':
            _constraint(st, t, d.get('Constraint') or {})
        elif sub == 'AT_DropConstraint':
            t['fks'] = [f for f in t['fks'] if f['cname'] != name]
            t['uniq'] = [u for u in t['uniq'] if u['cname'] != name]
            t['checks'].pop(name, None)
            if t.get('pkname') == name:
                t['pk'] = []
    return True

def _rename(st, s):
    t = st.find(s.get('relation') or {}) if s.get('relation') else None
    if t is None:
        return
    if s.get('renameType') == 'OBJECT_TABLE':
        old = f"{t['schema']}.{t['name']}"
        st.tables.pop(old, None)
        t['name'] = s.get('newname')
        new = f"{t['schema']}.{t['name']}"
        st.tables[new] = t
        for o in st.tables.values():
            for f in o['fks']:
                if f['to'] == old:
                    f['to'] = new
    elif s.get('renameType') == 'OBJECT_COLUMN':
        a, b = s.get('subname'), s.get('newname')
        sub = lambda lst: [b if x == a else x for x in lst]
        for c in t['cols']:
            if c['name'] == a:
                c['name'] = b
        t['pk'] = sub(t['pk'])
        for x in t['fks'] + t['uniq']:
            x['cols'] = sub(x['cols'])
        for x in t['checks'].values():
            if x.get('col') == a:
                x['col'] = b

def _drop(st, s):
    kind = s.get('removeType')
    for o in s.get('objects') or []:
        names = _names((o.get('List') or {}).get('items')) or ([_s(o)] if _s(o) else [])
        if not names:
            continue
        if kind == 'OBJECT_SCHEMA':
            for k in [k for k in st.tables if k.startswith(names[-1] + '.')]:
                st.tables.pop(k)
            continue
        rv = {'relname': names[-1], 'schemaname': names[-2] if len(names) > 1 else None}
        if kind == 'OBJECT_TABLE':
            t = st.find(rv)
            if t:
                st.tables.pop(f"{t['schema']}.{t['name']}", None)
        elif kind in ('OBJECT_VIEW', 'OBJECT_MATVIEW'):
            st.views.pop(f"{rv['schemaname'] or st.path[0]}.{rv['relname']}", None)

def _comment(st, s, file, line):
    items = _names(((s.get('object') or {}).get('List') or {}).get('items'))
    text = ' '.join((s.get('comment') or '').split())[:DESC_MAX]
    if s.get('objtype') == 'OBJECT_TABLE' and items:
        t = st.find({'relname': items[-1], 'schemaname': items[-2] if len(items) > 1 else None})
        if t:
            t['desc'], t['said'] = text, ('comment', file, line)
    elif s.get('objtype') == 'OBJECT_COLUMN' and len(items) > 1:
        t = st.find({'relname': items[-2], 'schemaname': items[-3] if len(items) > 2 else None})
        c = _col(t, items[-1]) if t else None
        if c:
            c['desc'], c['said'] = text, ('comment', file, line)

def _queries(node, out, dyn):
    """the SQL statements written inside a DO block (their text, as the plpgsql parser hands it over)"""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == 'PLpgSQL_stmt_execsql':
                q = (((v.get('sqlstmt') or {}).get('PLpgSQL_expr')) or {}).get('query')
                if q:
                    out.append(q)
            elif k == 'PLpgSQL_stmt_dynexecute':
                dyn.append(1)
            _queries(v, out, dyn)
    elif isinstance(node, list):
        for x in node:
            _queries(x, out, dyn)

def _apply(st, stmt, file, line, sql):
    """one parsed statement on the state"""
    kind, s = next(iter(stmt.items()))
    if kind == 'CreateStmt':
        _create(st, s, file, line, sql)
    elif kind == 'AlterTableStmt':
        if not _alter(st, s, file, line, sql):
            st.pending.append((s, file, line))
    elif kind == 'RenameStmt':
        _rename(st, s)
    elif kind == 'DropStmt':
        _drop(st, s)
    elif kind == 'CommentStmt':
        _comment(st, s, file, line)
    elif kind == 'CreateEnumStmt':
        st.enums[_names(s.get('typeName'))[-1]] = _names(s.get('vals'))
    elif kind == 'AlterEnumStmt':
        vals = st.enums.get(_names(s.get('typeName'))[-1])
        if vals is not None and s.get('oldVal'):
            vals[:] = [s.get('newVal') if v == s['oldVal'] else v for v in vals]
        elif vals is not None and s.get('newVal') not in vals:
            near = s.get('newValNeighbor')
            vals.insert(vals.index(near) + bool(s.get('newValIsAfter')) if near in vals else len(vals), s.get('newVal'))
    elif kind == 'AlterObjectSchemaStmt' and s.get('objectType') == 'OBJECT_TABLE':
        t = st.find(s.get('relation') or {})
        if t:
            st.tables.pop(f"{t['schema']}.{t['name']}")
            t['schema'] = s.get('newschema')
            st.tables[f"{t['schema']}.{t['name']}"] = t
    elif kind == 'IndexStmt' and s.get('unique') and not s.get('whereClause'):
        t = st.find(s.get('relation') or {})
        cols = [(p.get('IndexElem') or {}).get('name') for p in s.get('indexParams') or []]
        if t and cols and all(cols):
            t['uniq'].append({'cols': cols, 'cname': s.get('idxname') or ''})
    elif kind == 'CreateTableAsStmt':
        rv = ((s.get('into') or {}).get('rel')) or {}
        if s.get('objtype') == 'OBJECT_MATVIEW':
            st.views[st.key(rv)] = {'file': file, 'line': line}
        elif rv.get('relpersistence') != 't' and rv.get('relname') and st.key(rv) not in st.tables:
            schema, name = st.key(rv).split('.', 1)
            t = _table(schema, name, file, line)
            t['fromQuery'] = True
            st.tables[st.key(rv)] = t
    elif kind == 'ViewStmt':
        st.views[st.key(s.get('view') or {})] = {'file': file, 'line': line}
    elif kind == 'VariableSetStmt' and s.get('name') == 'search_path':
        vals = [((a.get('A_Const') or {}).get('sval') or {}).get('sval') for a in s.get('args') or []]
        vals = [v for v in vals if v and v != '"$user"']
        st.path = vals or ['public']
    elif kind == 'DoStmt':
        qs, dyn = [], []
        try:
            _queries(json.loads(parse_plpgsql_json(sql)), qs, dyn)
        except Exception:
            st.dynamic += 1
        st.dynamic += len(dyn)
        for q in qs:
            for sub in _parse(q):
                if sub is not None:
                    _apply(st, sub[0], file, line, sub[1])

def _parse(sql):
    """-> [(statement, its text)], or [None] when the grammar does not accept it"""
    try:
        data = json.loads(parse_sql_json(sql))
    except Exception:
        return [None]
    return [(s['stmt'], sql) for s in data.get('stmts') or [] if s.get('stmt')]

def _plain(text):
    """psql's own commands (a line that starts with a backslash) are not SQL: blanked, so that line numbers stay"""
    return '\n'.join('' if l.lstrip().startswith('\\') else l for l in text.split('\n'))

def replay(st, file, text):
    text = _plain(text)
    try:
        parts = split(text, with_parser=False, only_slices=True)
    except Exception as e:
        st.unread.append({'file': file, 'line': 1, 'why': '문장을 나누지 못함'})
        return
    st.path = ['public']                 # each file is its own session
    line, at = 1, 0
    for sl in parts:
        body = text[sl]
        head = body.split('\n', 1)[0].strip()
        same = text[text.rfind('\n', 0, sl.start) + 1:sl.start].strip()
        if same and '\n' in body and head.startswith(('--', '/*')):      # `…; -- note`: it belongs to the statement that just ended
            _beside(st, file, text.count('\n', 0, sl.start) + 1, head)
            body = ' ' * body.index('\n') + body[body.index('\n'):]
        lead = len(body) - len(_skip_blank(body))
        start = sl.start + lead
        line += text.count('\n', at, start); at = start
        for got in _parse(body):
            if got is None:
                st.unread.append({'file': file, 'line': line, 'why': 'PostgreSQL 문법이 아님'})
            else:
                _apply(st, got[0], file, line, got[1])

def _puts_rows(stmt):
    """a statement that itself writes rows (INSERT anywhere in it, COPY, a DO block with either). A function's body is code, not rows."""
    kind = next(iter(stmt))
    if kind == 'DoStmt':
        return None
    return kind in ('CopyStmt', 'MergeStmt') or kind != 'CreateFunctionStmt' and '"InsertStmt"' in json.dumps(stmt)

def without_rows(text):
    """the file with every statement that puts rows in, or that cannot be read, blanked (line numbers stay): a row may be a
    customer's or a person's. A file that cannot be cut into statements is blanked whole."""
    plain, lines = _plain(text), text.split('\n')
    try:
        parts = split(plain, with_parser=False, only_slices=True)
    except Exception:
        return '\n' * (len(lines) - 1)
    end = 0
    for sl in parts:
        body = plain[sl]
        start = sl.start + len(body) - len(_skip_blank(body))
        end = max(end, sl.stop)
        drop = False
        for got in _parse(body):
            puts = None if got is None else _puts_rows(got[0])
            if puts is None and got is not None:             # DO: gone when it says INSERT anywhere, or runs text made at run time
                puts = any(w in got[1].lower() for w in ('insert', 'execute'))
            drop = drop or puts is not False
        if drop:
            a, b = plain.count('\n', 0, start), plain.count('\n', 0, start + len(plain[start:sl.stop].rstrip()))
            lines[a:b + 1] = [''] * (b - a + 1)
    if plain[end:].strip(' \t\r\n;'):
        a = plain.count('\n', 0, end)
        lines[a:] = [''] * (len(lines) - a)
    return '\n'.join(lines)

def _beside(st, file, line, note):
    for t in st.tables.values():
        for c in t['cols']:
            if c.get('row') == (file, line) and c.get('said', ('note',))[0] == 'note':
                c['desc'], c['said'] = _said([note]), ('note', file, line)

def _skip_blank(s):
    """the statement without the blank space and comments before it (so its line number is its own)"""
    i, n = 0, len(s)
    while i < n:
        if s[i].isspace():
            i += 1
        elif s.startswith('--', i):
            j = s.find('\n', i)
            i = n if j < 0 else j + 1
        elif s.startswith('/*', i):
            j = s.find('*/', i + 2)
            i = n if j < 0 else j + 2
        else:
            break
    return s[i:]

# ---------------------------------------------------------------- one repository

def read_sets(files, mask=lambda s: s):
    """files: {path: text} of a repository's .sql files -> [set …], the one with the most tables first"""
    by_dir = {}
    for p in files:
        by_dir.setdefault(posixpath.dirname(p), []).append(p)
    out = []
    for d, paths in sorted(by_dir.items()):
        st = State()
        paths = sorted(paths, key=natural_key)
        for p in paths:
            replay(st, p, files[p])
        orphans = set()
        for s, file, line in st.pending:          # a table made by a later file of the same folder
            if not _alter(st, s, file, line):
                orphans.add((s.get('relation') or {}).get('relname'))
        if not st.tables:
            continue
        out.append(_finish(d, paths, st, orphans, mask))
    out.sort(key=lambda s: (-len(s['tables']), s['dir']))
    return out

def _finish(d, paths, st, orphans, mask):
    # a relation is drawn to the table it means: its own schema, or the only table of that name
    tables, srcs = [], {}
    place = lambda x: {'from': x['said'][0], 'at': [x['said'][1], x['said'][2]]} if x['desc'] and x.get('said') else {}
    for key, t in sorted(st.tables.items()):
        fks = []
        for f in t['fks']:
            schema, name = f['to'].split('.', 1)
            target = st.tables.get(f['to']) or (None if f['given'] else st.find({'relname': name}))
            to = f"{target['schema']}.{target['name']}" if target else f['to']
            refs = f['refs'] or (target['pk'] if target else [])
            fks.append({'cols': f['cols'], 'to': to, 'refs': refs, 'del': f['del'], 'known': bool(target)})
        r = {'id': key, 'schema': t['schema'], 'name': t['name'], 'file': t['file'], 'line': t['line'], 'desc': mask(t['desc']),
             'cols': [{**{k: v for k, v in (('name', c['name']), ('type', c['type']), ('nn', c['nn']), ('desc', mask(c['desc']))) if v}, **place(c),
                       **_limits(st, t, c, mask)} for c in t['cols']], **place(t),
             'pk': t['pk'], 'fks': fks, 'uniq': [u['cols'] for u in t['uniq']]}
        if t.get('partOf'):
            r['partOf'] = t['partOf']
        if t.get('fromQuery'):
            r['fromQuery'] = True
        other = sum(not x for x in t['checks'].values())
        if other:
            r['checks'] = other
        srcs[key] = t['src']
        tables.append(r)
    return {'dir': d or '.', 'files': len(paths), 'last': paths[-1], 'tables': tables, 'views': len(st.views), 'dynamic': st.dynamic,
            'unread': st.unread[:50], 'unreadCount': len(st.unread), 'elsewhere': sorted(x for x in orphans if x)[:100], 'src': srcs}

def _limits(st, t, c, mask):
    """{'vals', 'by': 'enum' | 'check'} — the closed list a column takes its value from; {'range'} — number limits"""
    base = c['type'].split('.')[-1].rstrip('[]')
    if base in st.enums:
        return {'vals': [mask(v) for v in st.enums[base]], 'by': 'enum'}
    out = {}
    for k in t['checks'].values():
        if k.get('col') == c['name'] and k.get('vals'):
            out.update(vals=[mask(v) for v in k['vals']], by='check')
        elif k.get('col') == c['name'] and k.get('range'):
            out['range'] = ' · '.join(f'{op} {v:g}' if isinstance(v, float) else f'{op} {v}' for op, v in k['range'])
    return out
