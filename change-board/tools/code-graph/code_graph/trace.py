"""Requirement -> the functions that carry it out and the tests that check it, with where each link was seen (change spec-first-trace-to-code).

    trace.json   every requirement and scenario of the spec documents, the code each one is linked to and why, the changes that made or
                 changed it with the functions whose lines still come from those changes, and the principle verdicts of the reviews
    ask.json     not a document: for the requirements no written fact leads to a function (or to a test), the functions and tests a model may
                 choose from: those the same changes made first, then the ones whose words are nearest (the job that asks)

How a link is known (`how`):
    0 number     the scenario's or requirement's own number is written at that place of the code or the test
    1 called     that numbered test calls the function
    2 named      the requirement's text names the file or function
  What a change did together is kept on the change, not on the requirement: a change that rewrote ten requirements says so.
Only identity is looked at here (numbers, names, paths, lines that are the same); what a sentence means is never decided.
"""
import posixpath, re, subprocess
from collections import Counter, defaultdict

from . import build as B
from .text import line_key

VERSION = 1
NUMBER = re.compile(r'(?<![A-Za-z0-9_-])[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+(?![A-Za-z0-9_-])')
LOCAL = re.compile(r'(?<![A-Za-z0-9_-])(?:US-?|FR-|EC-)\d+(?![A-Za-z0-9_-])')      # numbers that start again in every Spec Kit document
SERIES_MIN = 3                 # `UTF-8` is not a number of ours: a number belongs to a series the specs themselves count
CALLS_MAX, CHANGE_CODE, CHANGE_TESTS = 8, 40, 20
OWN, NEAR, OWN_T, NEAR_T = 8, 5, 8, 5       # candidates of one requirement: functions its changes made, functions with near words, and the same for tests
COMMON = 8                     # a function the numbered tests of more specs than this call is a helper of the tests, not what one requirement asks for
COMMENT = ('//', '#', '*', '/*', '"""', '--', '<!--')
VERDICTS = ('지킴', '어긋남')

def items_of(text):
    """[{key, name, line, end, text, scns: [[name, line]], from: [change]}] - requirements of either spec format, in the order written"""
    lines, out = text.split('\n'), []
    for h, body, start in B._sections(text, '### '):
        t = B._after_prefix(B._FROM.sub('', h), 'Requirement:')
        if t:
            btxt = '\n'.join(body)
            scns = [[s, start + ln] for s, ln in ((B._after_prefix(sh, 'Scenario:'), ln) for sh, _, ln in B._sections(btxt, '#### ')) if s]
            out.append({'key': t, 'name': t, 'line': start, 'end': start + len(body), 'text': btxt.split('#### ')[0].strip(), 'scns': scns, 'local': False})
    for iid, name, _, start, btxt in B.story_items(text):
        scns = [[g.group(1).replace('**', '')[:160], start + 1 + k] for k, g in ((k, B._GIVEN.match(l.strip())) for k, l in enumerate(btxt.split('\n'))) if g] if iid.startswith('US') else []
        out.append({'key': iid, 'name': name.split(' ', 1)[1] if ' ' in name else name, 'line': start, 'end': start + btxt.count('\n'), 'text': btxt.strip(), 'scns': scns, 'local': True})
    for it in out:
        m = re.search(r'<!-- 온 곳: ([\w., -]+) -->', lines[it['line'] - 1])
        it['from'] = [x.strip() for x in m.group(1).split(',')] if m else []
    return sorted(out, key=lambda x: x['line'])

class Places:
    """a line of code -> the function it belongs to (a comment right above a function belongs to that function)"""
    def __init__(self, G, repo):
        self.G, self.repo, self.code, self.idx = G, repo, [], {}
        self.tests = {p: titled(ls) for (r, p), ls in G.lines.items() if r == repo and B._is_test_path(p)}

    def sym(self, path, line):
        lines, starts = self.G.lines.get((self.repo, path)) or [], self.G.sym_starts.get((self.repo, path)) or []
        i = line - 1
        while i < len(lines) and lines[i].strip().startswith(COMMENT):
            i += 1
        if i != line - 1:
            for start, sid in starts:
                if start == i + 1:
                    return sid
        return self.G.enclosing(self.repo, path, line)

    def put(self, path, name, line, kind, test):
        k = (path, name, line)
        if k not in self.idx:
            self.idx[k] = len(self.code)
            self.code.append([path, name, line, kind, 1 if test else 0])
        return self.idx[k]

    def of_sym(self, sid):
        n = self.G.nodes[sid]
        return self.put(n['path'], n['name'], n.get('line') or 1, n['kind'][0], B._is_test_path(n['path']))

    def of_file(self, path, line=1):
        return self.put(path, '', line, '', B._is_test_path(path))

    def at(self, path, line):
        inside = [t for t in self.tests.get(path, ()) if t[0] <= line <= t[1]]
        if inside:
            a, _, title = max(inside)
            return self.put(path, title, a, 't', True)
        sid = self.sym(path, line)
        return self.of_sym(sid) if sid else self.of_file(path, line)

def shown(name, mask):
    """a name as it is written out: hidden parts first, then the length (a title is a sentence, a function's name is not)"""
    s = mask(name)
    return s[:120] if ' ' in s else s

def quoted(line, at):
    """the text in quotes around a position when it is given to something (a test's title, not a docstring), or ''"""
    for q in '\'"`':
        a, b = line.rfind(q, 0, at), line.find(q, at)
        if a >= 0 and b > a and line[:a].rstrip()[-1:] in ('(', ',', ':', '[', '='):
            return line[a + 1:b]
    return ''

# a test written as a call with its title and its body: check('...', async () => {   it("...", () => {   test('...', { timeout: 9 }, function () {
TITLED = re.compile(r"""^\s*(?:await\s+)?[\w$.]+\(\s*(['"`])(.*?\s.*?)\1\s*,\s*(?:\{[^{}]*\}\s*,\s*)?(?:async\b|\(|function\b|[\w$]+\s*=>)""")

def titled(lines):
    """[(first line, last line, title)] of the tests written as calls, in one file"""
    out = []
    for i, l in enumerate(lines, 1):
        m = TITLED.match(l) if len(l) < 2000 and '(' in l and ',' in l else None
        if m:
            out.append((i, block(lines, i)[1], m.group(2)[:600]))
    return out

def is_unit(c):
    """a place that is one test (not a helper of the tests)"""
    return c[3] == 't' or c[1].startswith('test_')

def block(lines, line):
    """the lines of a test that starts here: until something stands as far left as its first line"""
    ind = lambda s: len(s) - len(s.lstrip())
    a, i = ind(lines[line - 1]), line
    while i < len(lines) and (not lines[i].strip() or ind(lines[i]) > a):
        i += 1
    return line, i

def numbers(docs):
    """number -> [(spec, requirement, scenario or -1)], for numbers of a series that the titles of the specs count"""
    at, series = defaultdict(set), defaultdict(set)
    for si, d in enumerate(docs):
        for ri, r in enumerate(d['items']):
            for ci, title in [(-1, r['name'])] + [(i, s[0]) for i, s in enumerate(r['scns'])]:
                if r['local'] and ci < 0:
                    continue
                for n in NUMBER.findall(title):
                    if not LOCAL.fullmatch(n):
                        at[n].add((si, ri, ci))
                        series[n.rsplit('-', 1)[0]].add(n)
    return {n: sorted(v) for n, v in at.items() if len(series[n.rsplit('-', 1)[0]]) >= SERIES_MIN}

def reached(G, repo):
    """test file -> {function name: [function]} of the files it imports or calls into"""
    of = lambda nid: G.nodes[nid].get('path')
    uses, syms = defaultdict(set), defaultdict(list)
    for s, d, rel, _, _ in G.edges:
        if rel in ('imports', 'calls', 'uses', 'references') and G.nodes[s].get('repo') == repo and of(s) and of(d) and of(s) != of(d):
            if B._is_test_path(of(s)) and not B._is_test_path(of(d)):
                uses[of(s)].add(of(d))
    for (r, p), starts in G.sym_starts.items():
        if r == repo:
            syms[p] = [sid for _, sid in starts]
    out = {}
    for t, fs in uses.items():
        out[t] = defaultdict(list)
        for f in fs:
            for sid in syms[f]:
                out[t][G.nodes[sid]['name']].append(sid)
    return out

CALLED = re.compile(r'([A-Za-z_$][\w$]*)\s*\(')

def by_number(G, repo, docs, delta, P):
    links, known, calls = {}, numbers(docs), reached(G, repo)
    tested = []                                       # (targets, place of the test, functions it calls, evidence)
    about = {}
    def mine(path, si, ri):
        """does this test file say which spec or change it is about?"""
        if path not in about:
            about[path] = set(re.findall(r'[a-z0-9]+(?:-[a-z0-9]+)+', path + '\n' + '\n'.join(G.lines[(repo, path)][:40])))
        return docs[si]['id'] in about[path] or bool(delta[(si, ri)] & about[path])
    names = {d['id']: i for i, d in enumerate(docs)}
    local = {(si, r['key'].replace('-', '')): ri for si, d in enumerate(docs) for ri, r in enumerate(d['items']) if r['local']}
    for (r, path), lines in G.lines.items():
        if r != repo or path.endswith('.sql'):
            continue
        test, seen = B._is_test_path(path), defaultdict(list)
        for i, line in enumerate(lines, 1):
            if '-' not in line or len(line) > 2000:
                continue
            for m in NUMBER.finditer(line):
                if m.group(0) in known:
                    seen[m.group(0)].append((i, m.start(), known[m.group(0)]))
            for m in LOCAL.finditer(line):            # `FR-003` means something only beside the name of its spec
                for word in re.findall(r'[a-z0-9]+(?:-[a-z0-9]+)+', line):
                    si = names.get(word)
                    ri = local.get((si, m.group(0).replace('-', ''))) if si is not None else None
                    if ri is not None:
                        seen[word + ' ' + m.group(0)].append((i, m.start(), [(si, ri, -1)]))
        for n, spots in seen.items():
            titled = [s for s in spots if test and quoted(lines[s[0] - 1], s[1])]
            for line, at, targets in (titled or spots[:1])[:4]:
                ci = P.put(path, quoted(lines[line - 1], at)[:600], line, 't', True) if titled else P.at(path, line)
                called = []
                if test:
                    a, b = block(lines, line) if titled else span(G, repo, path, line)
                    got = calls.get(path) or {}
                    called = [got[w][0] for w in dict.fromkeys(CALLED.findall('\n'.join(lines[a - 1:b]))) if len(got.get(w, ())) == 1]
                tested.append((n, targets, path, ci, called, f'{path}:{line} {n}'))
    # the same number written in several test files: when some of them say they are about this spec or its change, only those count
    said = defaultdict(set)
    for n, targets, path, *_ in tested:
        for t in targets:
            if mine(path, t[0], t[1]):
                said[(n, t)].add(path)
    tested = [(n, [t for t in ts if not said[(n, t)] or path in said[(n, t)] or not B._is_test_path(path)], path, ci, called, ev) for n, ts, path, ci, called, ev in tested]
    wide = defaultdict(set)
    for _, targets, _, _, called, _ in tested:
        for sid in called:
            wide[sid] |= {t[0] for t in targets}
    for n, targets, path, ci, called, ev in tested:
        near = sorted((c for c in called if len(wide[c]) <= COMMON), key=lambda c: len(wide[c]))[:CALLS_MAX]
        for t in targets:
            links.setdefault((*t, ci), (0, ev))
            for c in near:
                links.setdefault((*t, P.of_sym(c)), (1, ev))
    return links

def span(G, repo, path, line):
    starts = [s for s, _ in G.sym_starts.get((repo, path)) or []]
    if not any(s <= line for s in starts):
        return line, line
    return max(s for s in starts if s <= line), min((s - 1 for s in starts if s > line), default=len(G.lines[(repo, path)]))

def by_name(G, repo, docs, P):
    """the requirement's own text names a file or a function (resolve_mentions already found them)"""
    where = {f"req:{repo}:{d['id']}#{r['key']}": (si, ri) for si, d in enumerate(docs) for ri, r in enumerate(d['items'])}
    links = {}
    for s, d, rel, conf, ev in G.edges:
        if s in where and rel in ('mentions', 'verified_by') and conf >= 0.6:
            n = G.nodes[d]
            ci = P.of_sym(d) if n['kind'] in ('function', 'method', 'class') else P.of_file(n['path'])
            links.setdefault((*where[s], -1, ci), (2, ev or ''))
    return links

def change_names(G, repo):
    return {n['name']: n for n in G.nodes.values() if n['kind'] == 'change' and n.get('repo') == repo}

def own_commits(git, commit, names, here):
    """A change that reached main inside the merge of another one owns no line there: read the commits that wrote its folder."""
    out = {}
    for c in sorted(names):
        args = ['git', '-C', git, 'log', '--no-merges', '-p', '-U0', '--no-color', '--no-ext-diff', '--no-textconv', '--no-renames', '--full-diff', '-n', '200', '--format=', commit,
                '--', f'openspec/changes/{c}', f':(glob)openspec/changes/archive/*-{c}/**']
        path = None
        for raw in subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.split(b'\n'):
            if raw.startswith(b'+++ '):
                path = raw[6:].decode('utf-8', 'replace').strip('"')
                path = path if path in here else None
            elif path and raw[:1] == b'+':
                k = line_key(raw[1:].decode('utf-8', 'replace'))
                if k and k in here[path]:
                    out.setdefault((path, k), c)
    return out

def by_change(G, repo, git, commit, names, P):
    """{change: Counter(place)} of the lines a change added that are still there, and the places whose comment names the change.

    The newest commit that added a line owns it, whether or not we know its change - like blame, in one pass over the log."""
    here = {}                                         # (path, line text) -> [line numbers]
    for (r, path), lines in G.lines.items():
        if r == repo and not path.endswith('.sql'):
            d = here[path] = defaultdict(list)
            for i, l in enumerate(lines, 1):
                k = line_key(l)
                if k:
                    d[k].append(i)
    owner, out, noted = {}, defaultdict(Counter), defaultdict(dict)
    if git and names:
        p = subprocess.Popen(['git', '-C', git, 'log', '--first-parent', '-m', '-p', '-U0', '--no-color', '--no-ext-diff', '--no-textconv', '--no-renames', '-n', '3000',
                              '--format=%x01%s', commit, '--', '.', ':(exclude)*.lock', ':(exclude)*.svg', ':(exclude)*.json', ':(exclude)*.min.js'],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        subject, path, folders, added = '', None, set(), []
        def close():
            tail = B.merged_branch(subject).rsplit('/', 1)[-1]
            who = tail if tail in names else next(iter(folders)) if len(folders) == 1 else None
            for k in added:
                owner.setdefault(k, who)
        for raw in p.stdout:
            if raw[:1] == b'\x01':
                close()
                subject, path, folders, added = raw[1:].decode('utf-8', 'replace').rstrip('\n'), None, set(), []
            elif raw.startswith(b'+++ '):
                path = raw[4:].decode('utf-8', 'replace').rstrip('\n').strip('"')
                path = path[2:] if path.startswith('b/') else None
                if path and path.startswith('openspec/changes/'):
                    c = path.split('/')[3 if path.startswith('openspec/changes/archive/') else 2]
                    c = c[11:] if path.startswith('openspec/changes/archive/') else c
                    if c in names:
                        folders.add(c)
                path = path if path in here else None
            elif path and raw[:1] == b'+':
                k = line_key(raw[1:].decode('utf-8', 'replace').rstrip('\n'))
                if k and k in here[path]:
                    added.append((path, k))
        close()
        p.stdout.close(); p.wait()
        carried = set(names) - set(owner.values())
        owner.update(own_commits(git, commit, carried, here))
    for (path, k), who in owner.items():
        if who:
            for i in here[path][k]:
                out[who][P.at(path, i)] += 1
    long = {n for n in names if n.count('-') >= 1 and len(n) >= 8}
    for path in here:
        for i, line in enumerate(G.lines[(repo, path)], 1):
            if '-' in line and len(line) < 2000:
                for w in re.findall(r'[a-z0-9]+(?:-[a-z0-9]+)+', line):
                    if w in long:
                        noted[w].setdefault(P.at(path, i), i)
    return out, noted

def verdicts(text):
    """the principle table of a review (verify.md, written by spec-check): [(principle, verdict, basis, why)]"""
    out, on = [], False
    for line in text.split('\n'):
        cells = [c.strip() for c in line.strip().strip('|').split('|')] if line.startswith('|') else []
        if cells[:2] == ['원칙', '판정']:
            on = True
        elif on and len(cells) >= 3 and cells[1] in VERDICTS:
            out.append((cells[0].split(' ')[0], cells[1], cells[2], cells[3] if len(cells) > 3 else ''))
        elif on and not cells:
            on = False
    return out

def collect(G, repo, src, git, commit, specs, read, mask=lambda s: s):
    """specs: the rows make_specs made. -> (trace document, what to ask a model)"""
    P, docs = Places(G, repo), []
    for s in specs:
        docs.append({'id': s['id'], 'p': s['p'], 't': s['t'], 'items': items_of(read(s['p']))})
    names = change_names(G, repo)
    delta, chg_specs = defaultdict(set), defaultdict(set)          # which change made or changed a requirement
    by_id = {d['id']: i for i, d in enumerate(docs) if d['p'].startswith('openspec/')}
    rules = []
    for name, n in names.items():
        folder = posixpath.join(src, n['path'])
        for si in by_id.values():
            try:
                t = read(posixpath.join(n['path'], 'specs', docs[si]['id'], 'spec.md'))
            except OSError:
                continue
            chg_specs[name].add(si)
            said = {(x['key'], x['name']) for x in items_of(t)}
            for ri, r in enumerate(docs[si]['items']):
                if not r['from'] and (r['key'], r['name']) in said:
                    delta[(si, ri)].add(name)
        try:
            rules += [(name, *v) for v in verdicts(read(posixpath.join(n['path'], 'verify.md')))]
        except OSError:
            pass
    for si, d in enumerate(docs):
        for ri, r in enumerate(d['items']):
            delta[(si, ri)] |= {c for c in r['from'] if c in names}
            for c in delta[(si, ri)]:
                chg_specs[c].add(si)
    links = by_number(G, repo, docs, delta, P)
    have = {(k[0], k[1], k[3]) for k in links}
    links.update({k: v for k, v in by_name(G, repo, docs, P).items() if (k[0], k[1], k[3]) not in have})
    done, noted = by_change(G, repo, git, commit, names, P)
    made = Counter(c for cs in delta.values() for c in cs)
    when = lambda c: names[c].get('date') or '9999'
    full_t = {}
    used = sorted({c for c in names if made[c] or chg_specs[c]}, key=lambda c: (when(c), c), reverse=True)
    cidx, changes, full = {c: i for i, c in enumerate(used)}, [], {}
    for c in used:
        got = Counter(done.get(c, {}))
        rank = sorted(set(got) | set(noted.get(c, {})), key=lambda i: (not P.code[i][1], i not in noted.get(c, {}), -got[i], P.code[i][:3]))
        full[c] = [i for i in rank if not P.code[i][4] and P.code[i][1]]
        full_t[c] = [i for i in rank if P.code[i][4] and is_unit(P.code[i])]
        keep = [i for i in rank if not P.code[i][4]][:CHANGE_CODE] + sorted((i for i in rank if P.code[i][4]), key=lambda i: not is_unit(P.code[i]))[:CHANGE_TESTS]
        changes.append([c, names[c].get('date') or '', names[c].get('status') or '', made[c], [[i, got[i], noted.get(c, {}).get(i, 0)] for i in keep], len(rank), sorted(chg_specs[c]), names[c]['path']])
    ask = to_ask(G, repo, docs, delta, links, full, full_t, P, mask)
    # only the places something points at are written out
    use = sorted({k[3] for k in links} | {x[0] for c in changes for x in c[4]})
    new = {old: i for i, old in enumerate(use)}
    for c in changes:
        c[4] = [[new[i], n, l] for i, n, l in c[4]]
    order = lambda cs: sorted((cidx[c] for c in cs))
    doc = {'v': VERSION, 'repo': repo, 'code': [[P.code[i][0], shown(P.code[i][1], mask), *P.code[i][2:]] for i in use], 'changes': changes,
           'specs': [{'p': d['p'], 'ch': order(c for c in used if si in chg_specs[c]),
                      'reqs': [[mask(r['key']), mask(r['name']), r['line'], r['end'], [[mask(s), l] for s, l in r['scns']], order(delta[(si, ri)])] for ri, r in enumerate(d['items'])]} for si, d in enumerate(docs)],
           'links': [[*k[:3], new[k[3]], how, mask(ev)[:160]] for k, (how, ev) in sorted(links.items())],
           'rules': [[cidx[c], p, v, mask(a)[:240], mask(b)[:160]] for c, p, v, a, b in rules if c in cidx]}
    return doc, ask

def to_ask(G, repo, docs, delta, links, full, full_t, P, mask):
    """For each requirement that no written fact leads to a function (or to a test): what its changes made, and what has the nearest words."""
    has = [{k[:2] for k in links if P.code[k[3]][4] == t} for t in (0, 1)]
    todo = [(si, ri) for si, d in enumerate(docs) for ri, _ in enumerate(d['items']) if (si, ri) not in has[0] or (si, ri) not in has[1]]
    def body(path, line):                             # a test says what it is about in what it does, more than in its name
        return ' '.join(l.strip()[:160] for l in (G.lines.get((repo, path)) or [])[line - 1:line + 11])
    fns, tests = {}, {}                               # (path, name) -> the node the words are looked up in
    for nid, n in G.nodes.items():
        if n['kind'] in ('function', 'method', 'class') and n.get('repo') == repo and n['name']:
            t = B._is_test_path(n['path'])
            if not t:
                fns.setdefault((n['path'], n['name']), dict(n, line=n.get('line') or 1))
            elif n['name'].startswith('test_'):
                tests.setdefault((n['path'], n['name']), dict(n, line=n.get('line') or 1, doc=body(n['path'], n.get('line') or 1)))
    for path, ts in P.tests.items():
        for a, _, title in ts:
            tests.setdefault((path, title), {'kind': 'test', 'name': title, 'path': path, 'line': a, 'repo': repo, 'doc': body(path, a)})
    every = sorted([p, shown(n, mask), x['line']] for (p, n), x in tests.items())
    if not todo or not fns and not tests:
        return {'v': VERSION, 'specs': [], 'code': [], 'tests': every}
    from .index import Index
    def words(nodes):
        g = B.Graph()
        g.nodes = nodes
        return Index(g, dense=False, log=lambda *a: None) if nodes else None
    I, T = words(fns), words(tests)
    code, cidx, out = [], {}, defaultdict(list)
    def show(k, n):
        if k not in cidx:
            lines, i = G.lines.get((repo, n['path'])) or [], n['line'] - 1
            j = i
            while j > 0 and i - j < 3 and lines[j - 1].strip().startswith(COMMENT):
                j -= 1
            cidx[k] = len(code)
            code.append([n['path'], shown(n['name'], mask), n['line'], ' / '.join(mask(' '.join(l.split()))[:120] for l in lines[j:i + 3] if l.strip())[:240]])
        return cidx[k]
    def pick(index, nodes, q, own, n_own, n_near):
        if not index:
            return []
        near = [k for k, _ in index.bm25(q, 400)]
        rank = {k: i for i, k in enumerate(near)}
        mine = sorted((k for k in dict.fromkeys(tuple(P.code[i][:2]) for i in own) if k in nodes), key=lambda k: rank.get(k, 10 ** 6))
        return [show(k, nodes[k]) for k in dict.fromkeys(mine[:n_own] + near[:n_near])]
    for si, ri in todo:
        r, cs = docs[si]['items'][ri], sorted(delta[(si, ri)])
        q = f"{docs[si]['id']} {r['name']} {r['text'][:600]}"
        qt = q + ' ' + ' '.join(s[0] for s in r['scns'])[:400]
        out[si].append({'key': mask(r['key']), 'name': mask(r['name']), 'text': mask(r['text'])[:360], 'scns': [mask(s[0])[:80] for s in r['scns'][:6]], 'ch': cs,
                        'c': pick(I, fns, q, [i for c in cs for i in full.get(c, ())], OWN, NEAR) if (si, ri) not in has[0] else [],
                        't': pick(T, tests, qt, [i for c in cs for i in full_t.get(c, ())], OWN_T, NEAR_T) if (si, ri) not in has[1] else []})
    return {'v': VERSION, 'specs': [{'p': docs[si]['p'], 'id': docs[si]['id'], 't': docs[si]['t'], 'reqs': v} for si, v in out.items()], 'code': code, 'tests': every}
