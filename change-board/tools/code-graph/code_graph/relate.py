"""Spec <-> spec and spec <-> table, with where each link was seen (change spec-relation-mindmap); and the way back from a test to its specs.

    rel.json   pairs    [spec a, spec b, weight, why]   why is a list of
                          ['n', 0|1, line]              the text of a (0) or b (1) writes the other one's name
                          ['i', 0|1, line, number]      … a scenario number only the other one has
                          ['c', count, [names]]         requirements of both lead to the same code, by a written fact
                          ['t', count, [tables]]        both lead to the same table
                          ['g', count, [changes]]       a change that touched few specs changed both (weak: it does not say how they relate)
               tables   [spec, table id, how, path, line]   how 0 the spec writes its name · 1 code of its requirements does
               uses     [path, function, table id, line]    for the functions the requirements point at

Graphify knows none of these: it reads code, and a spec is not code to it. They come from the documents' own text, the trace
(trace.py), the SQL and the change folders. Only identity is looked at - names, numbers, the same place. A name shared by many
specs says little about two of them, so past WIDE (WIDE_TABLE) specs it makes no pair (its own neighbours still list them all).
"""
import re
from collections import Counter, defaultdict
from itertools import combinations

from . import build as B, trace as T

VERSION = 1
WIDE = 8                # code that more specs than this lead to is common ground, not a relation of two of them
WIDE_TABLE = 5          # the same for a table: past this come the ones everything keeps a column in (a profile, a definition)
WIDE_CHANGE = 6         # a change that touched more specs than this says nothing about two of them
SHOW = 3
ORIGIN = re.compile(r'<!--.*?-->')                       # `<!-- 온 곳: some-change -->` names a change, not a spec
WORD = re.compile(r'(?<![A-Za-z0-9_-])[a-z0-9]+(?:-[a-z0-9]+)+(?![A-Za-z0-9_-])')
IDENT = re.compile(r'[A-Za-z0-9_]+')
SHAPED = re.compile(r'[A-Z0-9_]')                       # `git` in a text is a command, `makeLink` is a function (as in build.resolve_mentions)

def named(docs):
    """(a, b) -> line of a that writes the name of b. A one-word name counts only as `code` or as a folder of specs/."""
    ids = {d['id']: i for i, d in enumerate(docs)}
    plain = {n for n in ids if '-' not in n}
    out = {}
    for a, d in enumerate(docs):
        for ln, line in enumerate(d['text'].split('\n'), 1):
            line = ORIGIN.sub('', line)
            hits = [w for w in WORD.findall(line) if w in ids and not _is_change(line, w)]
            if plain:
                hits += [s for s, _ in B.code_spans(line) if s in plain] + [w for w in plain if f'specs/{w}/' in line]
            for w in hits:
                if ids[w] != a:
                    out.setdefault((a, ids[w]), ln)
    return out

def _is_change(line, name):
    """`changes/<name>` is the folder of a change that happens to be called like a spec"""
    return f'changes/{name}' in line or re.search(r'changes/archive/[\d-]+' + re.escape(name), line) is not None

def numbered(docs):
    """(a, b) -> (line of a, number): a writes a scenario number that only b's titles have"""
    known, out = T.numbers(docs), {}
    for a, d in enumerate(docs):
        for ln, line in enumerate(d['text'].split('\n'), 1):
            for n in T.NUMBER.findall(ORIGIN.sub('', line)) if '-' in line else ():
                where = {t[0] for t in known.get(n, ())}
                if len(where) == 1 and a not in where:
                    out.setdefault((a, next(iter(where))), (ln, n))
    return out

def code_places(tr, core, docs):
    """spec -> {(path, name)} written at both ends: the number stands in that code, or the requirement names it. What a numbered
    test merely calls is left out - that is mostly helpers (`withTenant`, `git`) every spec's tests go through - unless the
    requirement writes that name as `code` too (the trace keeps one link per place, and "called" came first).
    For a spec without any, the files its text names."""
    out = defaultdict(set)
    said = {(si, ri): {w for s, _ in B.code_spans(r['text']) for w in IDENT.findall(s)} for si, d in enumerate(docs) for ri, r in enumerate(d['items'])}
    for si, ri, _, ci, how, _ in tr['links']:
        c = tr['code'][ci]
        if not c[4] and (how != 1 or (SHAPED.search(c[1]) and c[1] in said[(si, ri)])):
            out[si].add((c[0], c[1]))
    for si, fi, kind, _ in core['links']:
        if kind == 0 and si not in out and not core['files'][fi][4]:
            out[-si - 1].add((core['files'][fi][0], ''))
    return {(-k - 1 if k < 0 else k): v for k, v in out.items()}

def table_places(G, repo, tables):
    """{(path, function or ''): {table id: line}} of the code that writes a table's name"""
    out = defaultdict(dict)
    for s, d, rel, _, ev in G.edges:
        if rel != 'uses_table' or G.nodes[d]['name'] not in tables or G.nodes[s]['kind'] in ('capability', 'requirement', 'change'):
            continue
        n = G.nodes[s]
        at = (ev or '').rsplit(':L', 1)[-1].split(' ')[0]
        name = n['name'] if n['kind'] in ('function', 'method', 'class') else ''
        out[(n['path'], name)].setdefault(tables[G.nodes[d]['name']], int(at) if at.isdigit() else 0)
    return out

def tables_said(docs, tables):
    """{(spec, table id): (path, line)} - the tables a spec's text names, then the notes of its tests (e2e/README.md) next to it.
    The one place that decides it: core.tableSpec (the list next to a spec, the ERD) and rel.tables (the graph) both come from here.
    docs: [(path, text)] of each spec, in that order (documents_of)"""
    out = {}
    names = {n: t for n, t in tables.items() if '_' in n and len(n) >= 6}
    for si, d in enumerate(docs):
        for p, ln, line in ((p, ln, line) for p, text in d for ln, line in enumerate(text.split('\n'), 1)):
            for w in IDENT.findall(line) if '_' in line else ():
                if w.lower() in names:
                    out.setdefault((si, names[w.lower()]), (p, ln))
            for s, _ in B.code_spans(line) if '`' in line else ():
                s = s.removeprefix('public.').lower()
                if s in tables and s not in names and len(s) >= 5:      # a one-word table (`users`): only when the text sets it as code
                    out.setdefault((si, tables[s]), (p, ln))
    return out

def documents_of(p, read):
    """a spec and the notes of its tests: [(path, text)]"""
    out = [(p, read(p))]
    if p.endswith('/spec.md'):
        try:
            out.append((p[:-len('spec.md')] + 'e2e/README.md', read(p[:-len('spec.md')] + 'e2e/README.md')))
        except OSError:
            pass
    return out

def spec_tables(docs, tables, code, places):
    """[(spec, table id, how, path, line)] - what the text says first"""
    out = {k: (0, *v) for k, v in tables_said([d['docs'] for d in docs], tables).items()}
    for si, cs in code.items():
        for path, name in sorted(cs):
            for t, ln in places.get((path, name), {}).items():
                out.setdefault((si, t), (1, path, ln))
    return [(si, t, *v) for (si, t), v in sorted(out.items())]

def shared(sets, wide):
    """{(a, b): [(thing, number of specs that have it)]}"""
    by, out = defaultdict(set), defaultdict(list)
    for si, things in sets.items():
        for x in things:
            by[x].add(si)
    for x, ss in by.items():
        if 2 <= len(ss) <= wide:
            for p in combinations(sorted(ss), 2):
                out[p].append((x, len(ss)))
    return out

def collect(G, repo, specs, core, tr, tables, read):
    """-> (rel document, counts for the log)"""
    docs = [{'id': s['id'], 'p': s['p'], 'docs': documents_of(s['p'], read)} for s in specs]
    for d in docs:
        d['text'] = d['docs'][0][1]
        d['items'] = T.items_of(d['text'])
    code, places = code_places(tr, core, docs), table_places(G, repo, tables)
    tabs = spec_tables(docs, tables, code, places)
    of = defaultdict(set)
    for si, t, *_ in tabs:
        of[si].add(t)
    why, weight = defaultdict(list), Counter()
    def put(a, b, w, *what):
        why[(min(a, b), max(a, b))].append(list(what))
        weight[(min(a, b), max(a, b))] += w
    for (a, b), ln in sorted(named(docs).items()):
        put(a, b, 3, 'n', int(a > b), ln)
    for (a, b), (ln, n) in sorted(numbered(docs).items()):
        put(a, b, 3, 'i', int(a > b), ln, n)
    for kind, got, name in (('c', shared(code, WIDE), lambda x: x[1] or x[0].rsplit('/', 1)[-1]), ('t', shared(of, WIDE_TABLE), str)):
        for (a, b), xs in sorted(got.items()):
            xs.sort(key=lambda x: (x[1], x[0]))
            put(a, b, sum(1 / (n - 1) for _, n in xs), kind, len(xs), list(dict.fromkeys(name(x) for x, _ in xs))[:SHOW])
    did = shared({si: {c[0] for c in tr['changes'] if si in c[6] and len(c[6]) <= WIDE_CHANGE} for si in range(len(docs))}, WIDE_CHANGE)
    for (a, b), xs in sorted(did.items()):
        xs.sort(key=lambda x: (x[1], x[0]))
        put(a, b, sum(.5 / (n - 1) for _, n in xs), 'g', len(xs), [x for x, _ in xs][:SHOW])
    used = {(c[0], c[1]) for c in tr['code'] if not c[4] and c[1]}
    doc = {'v': VERSION, 'repo': repo, 'specs': [d['p'] for d in docs], 'pairs': [[a, b, round(weight[(a, b)], 2), w] for (a, b), w in sorted(why.items())],
           'tables': [list(t) for t in tabs], 'uses': [[p, n, t, ln] for (p, n), ts in sorted(places.items()) if (p, n) in used for t, ln in sorted(ts.items())]}
    return doc, counts(doc, tr)

def counts(doc, tr):
    """how much there is, and how many specs have nothing of a kind (the holes the screen has to be honest about)"""
    n = len(doc['specs'])
    kinds = Counter(w[0] for p in doc['pairs'] for w in {x[0]: x for x in p[3]}.values())
    strong = {s for a, b, _, w in doc['pairs'] for s in (a, b) if any(x[0] != 'g' for x in w)}
    code, tests = ({l[0] for l in tr['links'] if bool(tr['code'][l[3]][4]) == t} for t in (False, True))
    return {'pairs': len(doc['pairs']), 'by': dict(sorted(kinds.items())), 'tables': len(doc['tables']), 'tablesByText': sum(t[2] == 0 for t in doc['tables']),
            'none': {'specs': n - len({s for a, b, *_ in doc['pairs'] for s in (a, b)}), 'specsStrong': n - len(strong), 'tables': n - len({t[0] for t in doc['tables']}),
                     'code': n - len(code), 'tests': n - len(tests)}}

# ---------------------------------------------------------------- test <-> spec, for whoever picks tests

HOW = {0: 'number', 1: 'called', 2: 'named'}

def spec_tests(tr, files=None, specs=None):
    """[{test, title, line, spec, req, how}] from a trace document: the tests that check requirements, by written facts only.

    files: only these test files · specs: only specs with these ids. A requirement missing here has no test *found* - not no test."""
    out = []
    for si, ri, _, ci, how, _ in tr['links']:
        path, title, line, _, test = tr['code'][ci]
        s = tr['specs'][si]
        sid = s['p'].split('/')[-2] if s['p'].endswith('/spec.md') else s['p']
        if test and (files is None or path in files) and (specs is None or sid in specs):
            out.append({'test': path, 'title': title, 'line': line, 'spec': sid, 'req': s['reqs'][ri][0], 'how': HOW[how]})
    seen = set()
    return [x for x in out if (k := (x['test'], x['title'], x['spec'], x['req'])) not in seen and not seen.add(k)]
