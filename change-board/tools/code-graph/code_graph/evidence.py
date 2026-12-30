"""What a description of a table, a file or a function may be written from (change architecture-explorer).

`collect` picks, for each thing the authors left without a description, the lines that say something about it: the SQL that
makes a table, the places of the code that name it, the spec lines that mention it; the first lines and the function lines of a
file; the first lines of a function. Every line keeps its path and number, so that what a model writes from it can point back.

Nothing is judged here. A table is found in code by its exact name; which places come first is their form (a write before a
read, code before tests, one file before the next), never what a word seems to mean. The lines are masked and go to a private
file of the job (ctx.json, never to the sheet).
"""
from collections import Counter, defaultdict

from . import schema

LINE_MAX = 170
TABLE_SQL, TABLE_WINDOWS, SPEC_WINDOWS = 90, 8, 3
FILE_HEAD, FILE_SYMS, FILE_MAX = 36, 16, 400
SQL_HEAD = 10
SYM_LINES, SYM_MAX = 28, 400
MIN_FILE = 8

def _clip(s, mask):
    return mask(s.rstrip()[:LINE_MAX])

def _windows(path, lines, spots, before, after, mask):
    out, last = [], 0
    for i in sorted(spots):
        for n in range(max(last + 1, i - before), min(len(lines), i + after) + 1):
            if lines[n - 1].strip():
                out.append([path, n, _clip(lines[n - 1], mask)])
        last = max(last, min(len(lines), i + after))
    return out

WORDS = {'from': 1, 'join': 1, 'into': 0, 'update': 0, 'table': 1}

def _names_in(line, plain, short):
    """(table name, order) for each exact table name in a line. A short or one-word name counts only as a quoted text of its own or
    right after an SQL word that takes a table (from · into · update · join)."""
    cur, start, prev = '', 0, ''
    for i, ch in enumerate(line + ' '):
        if ch.isascii() and (ch.isalnum() or ch == '_'):
            if not cur:
                start = i
            cur += ch
            continue
        if cur:
            word = WORDS.get(prev.lower())
            if cur in plain or cur in short and (word is not None or start and line[start - 1] in '\'"`' and i < len(line) and line[i] == line[start - 1]):
                yield cur, 2 if word is None else word
            prev = prev if ch == '.' else cur if ch in ' \t' else ''          # `into erp.lines`: the schema stands between
            cur = ''
        elif ch not in ' \t."`':
            prev = ''

def _tables(sets, sql, code, docs, tests, mentions, mask):
    out = []
    first = sets[0] if sets else {'tables': []}
    names = {t['name'] for t in first['tables']}
    plain = {n for n in names if '_' in n and len(n) >= 6}
    hits, spec_hits = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    for path, lines in code.items():
        for i, line in enumerate(lines, 1):
            for name, order in _names_in(line, plain, names - plain):
                hits[name][path].append((order, i))
    made = defaultdict(list)                          # the lines that define a table are shown first anyway
    for t in first['tables']:
        for f, a, b in first['src'].get(t['id'], []) if first.get('src') else []:
            made[t['name'], f].append((a, b))
    if sets:
        for path, text in sql.items():                # functions written in SQL read and write tables too
            for i, line in enumerate(text.split('\n'), 1):
                for name, order in _names_in(line, plain, names - plain):
                    if order < 2 and not any(a <= i <= b for a, b in made[name, path]):
                        hits[name][path].append((order, i))
    for span, path, ln in mentions:
        if span in names:
            spec_hits[span].append((path, ln))
    for si, s in enumerate(sets):
        for t in s['tables']:
            ls, at_most = [], TABLE_SQL
            for f, a, b in s['src'].get(t['id'], []):
                body = sql[f].split('\n')
                part = [[f, n, _clip(body[n - 1], mask)] for n in range(a, min(b, len(body)) + 1) if body[n - 1].strip()][:at_most]
                ls += part; at_most -= len(part)
            top = sql[t['file']].split('\n')[:min(SQL_HEAD, t['line'] - 1)]       # what the file says about itself
            ls = [[t['file'], n, _clip(l, mask)] for n, l in enumerate(top, 1) if l.strip()] + ls
            if si == 0:
                spots, by = [], hits.get(t['name'], {})
                queues = [[(p, i) for _, i in sorted(v)] for p, v in sorted(by.items(), key=lambda kv: (kv[0] in tests, min(kv[1])[0], -len(kv[1]), kv[0]))]
                while queues and len(spots) < TABLE_WINDOWS:                # one from each file, then a second from each …
                    spots += [q.pop(0) for q in queues][:TABLE_WINDOWS - len(spots)]
                    queues = [q for q in queues if q]
                per = defaultdict(list)
                for p, i in spots:
                    per[p].append(i)
                for p, v in per.items():
                    ls += _windows(p, code[p] if p in code else sql[p].split('\n'), v, 2, 11, mask)
                for p, i in sorted(set(spec_hits.get(t['name'], [])))[:SPEC_WINDOWS]:
                    ls += _windows(p, docs.get(p) or [], [i], 0, 2, mask)
            cols = [{'n': c['name'], 't': c['type'], **({'d': c['desc']} if c.get('desc') else {}), **({'v': c['vals']} if c.get('vals') else {}),
                     **({'r': c['range']} if c.get('range') else {})} for c in t['cols']]
            key = {'pk': t['pk'], 'fks': [[f['cols'], f['to']] for f in t['fks']]}
            out.append({'k': 't', 'id': f"{si}:{t['id']}", 'name': t['name'], 'said': t['desc'] if t.get('from') != 'file' else '', 'cols': cols, **key, 'lines': ls})
    return out

def collect(core, syms, sets, sql, code, docs, mentions, mask=lambda s: s):
    """core · syms: the documents make_map wrote; sets: the ERD with 'src'; sql · code · docs: {path: text} · {path: lines} · {path: lines}"""
    sql = {p: schema.without_rows(t) for p, t in sql.items()}
    files, tests = core['files'], {f[0] for f in core['files'] if f[4]}
    out = _tables(sets, sql, code, docs, tests, mentions, mask)
    used = Counter()
    for i in range(0, len(core['uses']), 3):
        a, b, w = core['uses'][i:i + 3]
        if not files[a][4]:
            used[b] += w
    mine = defaultdict(list)
    for s in syms['syms']:
        mine[s[0]].append(s)
    todo = [i for i, f in enumerate(files) if not f[4] and not f[3] and f[2] >= MIN_FILE]
    for i in sorted(todo, key=lambda i: (-used[i], files[i][0]))[:FILE_MAX]:
        p = files[i][0]
        lines = code.get(p) or []
        head = [[p, n, _clip(l, mask)] for n, l in enumerate(lines, 1) if l.strip()][:FILE_HEAD]
        have = {x[1] for x in head}
        body = [[p, s[3], _clip(lines[s[3] - 1], mask)] for s in sorted(mine[i], key=lambda s: s[3]) if s[3] and s[3] <= len(lines) and s[3] not in have][:FILE_SYMS]
        out.append({'k': 'f', 'id': p, 'name': p, 'lines': head + body})
    # functions other files call, without a comment of their own: the most called first
    called = defaultdict(set)
    for i in range(0, len(syms['calls']), 2):
        a, b = syms['syms'][syms['calls'][i]], syms['calls'][i + 1]
        if a[0] != syms['syms'][b][0]:
            called[b].add(a[0])
    pick = sorted((b for b in called if not syms['syms'][b][4] and syms['syms'][b][3]), key=lambda b: (-len(called[b]), files[syms['syms'][b][0]][0], syms['syms'][b][3]))
    seen = set()
    for b in pick:
        s = syms['syms'][b]
        p = files[s[0]][0]
        sid = f'{p}#{s[1]}'
        if sid in seen or len(seen) >= SYM_MAX:
            continue
        seen.add(sid)
        lines = code.get(p) or []
        nxt = min((x[3] for x in mine[s[0]] if x[3] > s[3]), default=len(lines) + 1)
        body = [[p, n, _clip(lines[n - 1], mask)] for n in range(s[3], min(len(lines) + 1, s[3] + SYM_LINES, max(nxt, s[3] + 4))) if lines[n - 1].strip()]
        out.append({'k': 's', 'id': sid, 'name': s[1], 'line': s[3], 'lines': body})
    return out
