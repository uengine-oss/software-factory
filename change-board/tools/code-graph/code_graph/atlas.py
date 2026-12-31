"""One repository -> the documents the dashboard's 「아키텍처」 screen shows (change architecture-explorer).

    map     core.json · symbols.json    files, which file uses which, main modules, spec <-> file and table <-> file links;
                                        functions and classes of the non-test files, and who calls whom
    erd     erd.json                    the database design read from the repository's SQL (schema.py)
    specs   specs.json · spec-<h>.json  the list of spec documents; the text of one document (opened one at a time)
    meta.json                           per artefact: made at, source commit, seconds, size, counts, or why it failed

The three artefacts are independent files: when one fails, the caller keeps its previous version next to the two new ones.

The code structure is Graphify's (pipeline.py, build.py); this module only reshapes it. Modules are folders: which folders are
shown first is decided by the size and shape of the folder tree (`cut_modules`), never by what a name seems to mean. A file's
one-line description is the comment its author put at the top of it.

Not in the input: secret files, configuration files and media (`skip_input`). Free text (comments, spec text) passes the
collector's masking before it is written. File bodies, default values and inserted rows are never written to these documents.

    trace.json  requirement -> function and test, with why (trace.py) · ask.json  what a model may be asked about it
    rel.json    spec <-> spec and spec <-> table, with why (relate.py)
    ctx.json    not a document: the lines a description may be written from (evidence.py), for the job that asks the model
"""
import ast, contextlib, hashlib, json, os, posixpath, shutil, subprocess, time
from collections import Counter, defaultdict
from pathlib import Path

from . import build as B, evidence, pipeline, relate, schema, trace
from .mask import mask

VERSION = 1
DESC_MAX, SYM_DESC_MAX = 150, 90
SPEC_MAX = 400_000
CODE_REL = {'calls', 'imports', 'uses', 'inherits', 'references', 'reads', 'writes'}
MODULES_MAX, EXPAND_MAX = 14, 8        # how many folders the first picture may hold · how many a folder may open into
PART_FILES = {'map': ('core', 'symbols'), 'erd': ('erd',), 'specs': ('specs', 'spec-')}

# ---------------------------------------------------------------- what may be read

CONFIG_EXT = {'.json', '.yaml', '.yml', '.toml', '.ini', '.conf', '.cfg', '.properties', '.xml', '.plist', '.tfvars', '.tfstate', '.csv', '.tsv',
              '.txt', '.log', '.jsonl', '.ndjson', '.html'}
RESOLVE = {'package.json', 'tsconfig.json', 'jsconfig.json'}     # Graphify needs these to follow import aliases; nothing of them is written out

def skip_input(path):
    base = posixpath.basename(path).lower()
    if pipeline.is_secret_file(path):
        return True
    if base in RESOLVE or (base.startswith('tsconfig.') and base.endswith('.json')):
        return False
    return os.path.splitext(base)[1] in CONFIG_EXT

# ---------------------------------------------------------------- a file's own description

def _clean_comment(lines, limit):
    text = ' '.join(' '.join(lines).split()).strip(' -=─━*#/')
    return cut_text(text, limit)

def cut_text(text, limit):
    if len(text) <= limit:
        return text
    head = text[:limit]
    sp = head.rfind(' ')
    return (head[:sp] if sp > limit * 0.6 else head).rstrip(' ,;:(「') + '…'

LINE_MARK = {'.py': '#', '.sh': '#', '.rb': '#', '.sql': '--', '.lua': '--'}

def leading_comment(path, lines, limit=DESC_MAX):
    """The first comment of a file, before any code other than imports (a docstring for Python)."""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.py':
        try:
            d = ast.get_docstring(ast.parse('\n'.join(lines)))
            if d:
                return _clean_comment(d.split('\n\n')[0].split('\n'), limit)
        except (SyntaxError, ValueError, RecursionError):
            pass
    mark = LINE_MARK.get(ext, '//')
    got, block = [], False
    for raw in lines[:60]:
        s = raw.strip()
        if block:
            end = '*/' in s
            got.append(s.split('*/')[0].lstrip('*').strip())
            if end:
                break
            continue
        if s.startswith(mark):
            t = s[len(mark):].strip(' /-=─━')
            if t.startswith(('eslint', '@ts-', 'prettier', '!', 'SPDX')):
                continue
            if t or got:
                got.append(t)
            continue
        if s.startswith('/*') and mark == '//':
            body = s[2:].lstrip('*').strip()
            if '*/' in body:
                got.append(body.split('*/')[0].strip()); break
            got.append(body); block = True
            continue
        if got and any(got):
            break
        got = []
        if not s or s.startswith(('<script', '<template', '#!', 'import ', 'from ', 'package ', "'use ", '"use ', 'export {', 'const {', '}', 'require', 'set ', '<!--')) or ' from ' in s:
            continue
        break
    return _clean_comment([g for g in got if g], limit)

def symbol_comment(lines, line, path):
    """the comment block right above a function"""
    if not line or line < 2:
        return ''
    mark = LINE_MARK.get(os.path.splitext(path)[1].lower(), '//')
    got, i = [], line - 2
    while i >= 0 and len(got) < 40:
        s = lines[i].strip() if i < len(lines) else ''
        if s.startswith(mark) or s.startswith(('/*', '*')):
            t = s.lstrip('/*#- ').replace('*/', '').strip()
            if t:
                got.append(t)
            i -= 1
        else:
            break
    return _clean_comment(got[::-1], SYM_DESC_MAX) if got else ''

# ---------------------------------------------------------------- main modules (folders)

def tree_of(paths):
    """{folder: {'files': [direct files], 'dirs': {child folder paths}, 'n': files under it}}"""
    T = defaultdict(lambda: {'files': [], 'dirs': set(), 'n': 0})
    for p in paths:
        d = posixpath.dirname(p)
        T[d]['files'].append(p)
        while True:
            T[d]['n'] += 1
            if not d:
                break
            up = posixpath.dirname(d)
            T[up]['dirs'].add(d)
            d = up
    return T

def _deep(T, d):
    """a folder that only holds one folder is shown as the one inside (android/app/src/main/java/org → …)"""
    while not T[d]['files'] and len(T[d]['dirs']) == 1:
        d = next(iter(T[d]['dirs']))
    return d

def cut_modules(paths, most=MODULES_MAX, widest=EXPAND_MAX):
    """The folders a newcomer sees first: open the biggest folder while the picture stays small.

    -> [{'path', 'direct': only the files directly in it (its folders are modules of their own), 'n', 'minor'}]
    A folder with more than `widest` real folders in it stays closed (it opens when it is chosen). `minor` marks the small
    ones (under 1% of the files, or past the `most` biggest): the screen lists them beside the picture instead of drawing them."""
    T = tree_of(paths)
    if not T:
        return []
    total = T['']['n']
    small = max(3, total * 0.01)
    def children(d):
        out = [(_deep(T, c), False) for c in sorted(T[d]['dirs'])] + ([(d, True)] if T[d]['files'] else [])
        return [{'path': p, 'direct': x, 'n': len(T[p]['files']) if x else T[p]['n']} for p, x in out]
    big = lambda ms: [m for m in ms if m['n'] >= small]
    nodes = children(_deep(T, ''))
    while True:
        open_ = []
        for m in nodes:
            kids = [] if m['direct'] or not T[m['path']]['dirs'] or m['n'] <= total * 0.08 else children(m['path'])
            if kids and 1 < len(big(kids)) <= widest and len(big(nodes)) - 1 + len(big(kids)) <= most:
                open_.append((m['n'], m['path'], m, kids))
        if not open_:
            break
        _, _, m, kids = max(open_, key=lambda x: x[:2])
        nodes.remove(m)
        nodes += kids
    if not big(nodes):
        small = 0
    nodes.sort(key=lambda m: (-m['n'], m['path'], m['direct']))
    return [{**m, 'minor': m['n'] < small or i >= most} for i, m in enumerate(nodes)]

def has_code(root):
    from graphify.detect import CODE_EXTENSIONS
    return any(os.path.splitext(f)[1].lower() in CODE_EXTENSIONS for _, _, fs in os.walk(root) for f in fs)

# ---------------------------------------------------------------- specs

def spec_docs(root):
    """The spec documents of a repository, by the place they are kept: OpenSpec, Spec Kit (specs/<n>/spec.md), docs/specs."""
    out = []
    def add(kind, sid, rel):
        if os.path.isfile(os.path.join(root, rel)):
            out.append({'kind': kind, 'id': sid, 'path': rel})
    def ls(rel):
        d = os.path.join(root, rel)
        return sorted(os.listdir(d)) if os.path.isdir(d) else []
    for c in ls('openspec/specs'):
        add('OpenSpec', c, f'openspec/specs/{c}/spec.md')
    for c in ls('specs'):
        add('Spec Kit', c, f'specs/{c}/spec.md')
    for c in ls('docs/specs'):
        if c.endswith('.md'):
            add('문서', c[:-3], f'docs/specs/{c}')
    return out

def last_changed(git, ref, paths):
    """path -> ISO time of the last commit that touched it (one pass over the log)"""
    want, out = set(paths), {}
    if not want or not git:
        return out
    roots = sorted({'/'.join(p.split('/')[:2]) if p.startswith(('openspec/', 'docs/')) else p.split('/')[0] for p in want})
    p = subprocess.Popen(['git', '-C', git, 'log', '--format=%x01%cI', '--name-only', '--no-renames', ref, '--', *roots],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding='utf-8', errors='replace')
    at = None
    for line in p.stdout:
        line = line.rstrip('\n')
        if line.startswith('\x01'):
            at = line[1:]
        elif line in want and line not in out:
            out[line] = at
            if len(out) == len(want):
                break
    p.stdout.close(); p.kill(); p.wait()
    return out

def spec_facts(text, fallback):
    title = B._title(text, fallback)
    purpose = next((' '.join(' '.join(b).split()) for h, b, _ in B._sections(text, '## ') if h.lower().startswith('purpose')), '')
    if purpose.upper().startswith('TBD'):
        purpose = ''
    reqs = [r for r in (B._after_prefix(h, 'Requirement:') for h, _, _ in B._sections(text, '### ')) if r]
    stories = [n.split(' ', 1)[1] for i, n, *_ in B.story_items(text) if i.startswith('US')]
    reqs += stories
    if not purpose and (stories or not reqs):   # a Spec Kit / free document: its first paragraph
        purpose = next((l.strip() for l in text.split('\n') if l.strip() and not l.startswith(('#', '**', '|', '-', '>', '<'))), '')
    if not purpose and reqs:               # no purpose written yet: what it requires says what it is
        purpose = '요구: ' + ' · '.join(reqs)
    return title, cut_text(purpose, 220), reqs

# ---------------------------------------------------------------- the export

def _write(out, name, data):
    p = Path(out) / f'{name}.json'
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    p.write_text(text, encoding='utf-8')
    return len(text.encode('utf-8'))

def _loads(path):
    return open(path, encoding='utf-8', errors='replace').read()

def make_erd(src, tables_out, sql=None):
    """the ERD, and {table name: set index} of the first set for linking to code"""
    if not schema.available():
        raise RuntimeError('SQL 문법기(pglast)가 설치되지 않음')
    files, tests = {}, set()
    for d, _, fs in os.walk(src):
        for f in fs:
            if f.endswith('.sql'):
                rel = os.path.relpath(os.path.join(d, f), src).replace(os.sep, '/')
                if B._is_test_path(rel) or '/e2e/' in f'/{rel}':
                    tests.add(rel)
                else:
                    files[rel] = _loads(os.path.join(d, f))
    sets = schema.read_sets(files, mask=mask)
    if sql is not None:
        sql.update(files)
    if sets:
        tables_out.update({t['name']: t['id'] for t in sets[0]['tables']})
    return {'sets': sets, 'sqlFiles': len(files), 'testSql': len(tests)}

def make_specs(G, repo, src, git, commit, out):
    docs = spec_docs(src)
    when = last_changed(git, commit, [d['path'] for d in docs])
    rows, mentions, total = [], [], 0
    for d in docs:
        text = _loads(os.path.join(src, d['path']))
        title, purpose, reqs = spec_facts(text, d['id'])
        nid = f"cap:{repo}:{d['id']}" if d['kind'] == 'OpenSpec' else f"doc:{repo}:{d['path']}"
        if nid not in G.nodes:
            G.add(nid, kind='capability', repo=repo, name=d['id'], path=d['path'])
            mentions += [(nid, s, d['path'], ln) for s, ln in B.code_spans(text)]
        body = mask(text)
        cut = len(body) > SPEC_MAX
        name = 'spec-' + hashlib.sha1(d['path'].encode()).hexdigest()[:10]
        total += _write(out, name, {'path': d['path'], 'body': body[:SPEC_MAX] + ('\n\n…(뒤는 GitHub 에서)' if cut else '')})
        rows.append({'k': d['kind'], 'id': d['id'], 'p': d['path'], 't': mask(title), 'd': mask(purpose), 'r': len(reqs), 'at': when.get(d['path']), 'f': name, 'n': nid})
    total += _write(out, 'specs', {'repo': repo, 'specs': [{k: v for k, v in r.items() if k != 'n' and v not in (None, '')} for r in rows]})
    return rows, mentions, total

def make_map(G, repo, src, specs, tables, gh, read):
    files = sorted((n['path'], nid) for nid, n in G.nodes.items() if n['kind'] in ('file', 'test') and n['repo'] == repo and not n['path'].endswith('.sql'))
    fidx, rows = {}, []
    syms = defaultdict(list)
    for nid, n in G.nodes.items():
        if n['kind'] in ('function', 'method', 'class') and n.get('repo') == repo:
            syms[n['path']].append((n.get('line') or 0, nid))
    for i, (p, nid) in enumerate(files):
        fidx[nid] = i
        lines = G.lines.get((repo, p)) or []
        rows.append([p, len(syms.get(p, ())), len(lines), mask(leading_comment(p, lines)), 1 if G.nodes[nid]['kind'] == 'test' else 0])
    # files -> files
    of_file = lambda nid: f"file:{repo}:{G.nodes[nid]['path']}" if G.nodes[nid]['kind'] in ('function', 'method', 'class') else nid
    use = Counter()
    for s, d, rel, conf, ev in G.edges:
        if rel in CODE_REL:
            a, b = fidx.get(of_file(s)), fidx.get(of_file(d))
            if a is not None and b is not None and a != b:
                use[(a, b)] += 1
    # symbols (not of tests) and calls
    sidx, srows, per = {}, [], {}
    for p, nid in files:
        i = fidx[nid]
        if rows[i][4]:
            continue
        lines = G.lines.get((repo, p)) or []
        lst = []
        for line, sid in sorted(syms.get(p, ())):
            sidx[sid] = len(srows)
            n = G.nodes[sid]
            srows.append([i, n['name'], n['kind'][0], line, mask(symbol_comment(lines, line, p))])
    calls = Counter()
    for s, d, rel, conf, ev in G.edges:
        if rel == 'calls' and s in sidx and d in sidx and s != d:
            calls[(sidx[s], sidx[d])] += 1
    # spec <-> file, with why
    chg = sorted({n['name'] for n in G.nodes.values() if n['kind'] == 'change'})
    cidx = {c: i for i, c in enumerate(chg)}
    spec_i = {r['n']: i for i, r in enumerate(specs)}
    direct, via, touches, req_of = {}, defaultdict(set), defaultdict(list), defaultdict(set)
    for s, d, rel, conf, ev in G.edges:
        ks = G.nodes[s]['kind']
        if ks == 'change' and rel == 'touches':
            touches[s].append((fidx.get(d), conf))
        elif ks == 'change' and rel == 'changes_spec':
            req_of[s].add(f"cap:{repo}:{G.nodes[d].get('cap')}")
        elif ks in ('capability', 'requirement') and rel in ('mentions', 'verified_by') and conf >= 0.6:
            si = spec_i.get(s if ks == 'capability' else f"cap:{repo}:{G.nodes[s].get('cap')}")
            fi = fidx.get(of_file(d))
            if si is not None and fi is not None:
                direct.setdefault((si, fi), (ev or '').split(' ')[0])
    for c, caps in req_of.items():
        for cap in caps:
            si = spec_i.get(cap)
            if si is None:
                continue
            for fi, conf in touches.get(c, ()):
                if fi is not None and conf >= 0.8:              # a very wide merge says little about one file
                    via[(si, fi)].add(cidx[G.nodes[c]['name']])
    links = [[si, fi, 0, ev] for (si, fi), ev in sorted(direct.items())]
    per_spec = defaultdict(list)
    for (si, fi), cs in via.items():
        if (si, fi) not in direct:
            per_spec[si].append((-len(cs), fi, sorted(cs)))
    for si, lst in sorted(per_spec.items()):
        links += [[si, fi, 1, cs[:4]] for _, fi, cs in sorted(lst)[:30]]
    # table <-> file
    tuse = []
    for s, d, rel, conf, ev in G.edges:
        if rel == 'uses_table' and G.nodes[d]['kind'] == 'table' and G.nodes[d]['name'] in tables and G.nodes[s]['kind'] not in ('capability', 'requirement', 'change'):
            fi = fidx.get(of_file(s))
            if fi is not None:
                tuse.append([tables[G.nodes[d]['name']], fi, int(ev.split(':L')[1].split()[0]) if ':L' in (ev or '') and ev.split(':L')[1].split()[0].isdigit() else 0])
    modules = cut_modules([r[0] for r in rows if not r[4]])
    core = {'v': VERSION, 'repo': repo, 'gh': gh, 'files': rows, 'uses': [x for (a, b), w in sorted(use.items()) for x in (a, b, w)], 'modules': modules,
            'about': folder_titles(src, [m['path'] for m in modules] + sorted({posixpath.dirname(r[0]) for r in rows})),
            'specs': [r['p'] for r in specs], 'changes': chg, 'links': links,
            'tableUse': dedupe(tuse), 'tableSpec': [list(x) for x in sorted(relate.tables_said([relate.documents_of(r['p'], read) for r in specs], tables))]}
    return core, {'syms': srows, 'calls': [x for (a, b), w in sorted(calls.items()) for x in (a, b)]}

def dedupe(rows):
    seen, out = set(), []
    for t, f, l in sorted(rows):
        if (t, f) not in seen:
            seen.add((t, f)); out.append([t, f, l])
    return out

def folder_titles(src, dirs):
    """{folder: first line of its README} — what the authors say the folder is"""
    out = {}
    for d in dict.fromkeys(dirs):
        for name in ('README.md', 'readme.md'):
            p = os.path.join(src, d, name)
            if os.path.isfile(p):
                lines = _loads(p).split('\n')
                head = next((l.lstrip('# ').strip() for l in lines if l.startswith('# ')), '')
                para = next((l.strip() for l in lines if l.strip() and not l.lstrip().startswith(('#', '!', '[', '<', '|', '-', '>', '`', '*'))), '')
                text = head if not para else (f'{head} — {para}' if head else para)
                if text:
                    out[d] = mask(cut_text(text, DESC_MAX))
                break
    return out

@contextlib.contextmanager
def _alone(folder):
    """One export of a repository at a time: a run whose parent was killed goes on alone, and would delete the unpacked tree of the next one."""
    folder.mkdir(parents=True, exist_ok=True)
    try:
        import fcntl
    except ImportError:                              # Windows
        fcntl = None
        import msvcrt
    with open(folder / 'atlas.lock', 'a+') as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield
            return
        while True:                                  # the first byte is the lock; freed with the file or the process
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(0.05)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

def export(r, out, gh=None, log=print):
    with _alone(pipeline._repo_dir(r['repo'])):
        return _export(r, out, gh, log)

def _export(r, out, gh, log):
    """r: {repo, path, ref, commit}. Writes the documents into `out` (a fresh folder); -> the meta dict.

    Each artefact stands alone: SQL that cannot be read does not lose the map, and the reason is recorded."""
    out = Path(out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    os.chmod(out, 0o700)
    t0 = time.time()
    meta = {'v': VERSION, 'repo': r['repo'], 'commit': r['commit'], 'ref': r['ref'], 'parts': {}}
    def part(name, fn):
        t = time.time()
        try:
            info, value = fn()
            meta['parts'][name] = {'ok': True, 'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'commit': r['commit'], 'seconds': round(time.time() - t, 1), **info}
            return value
        except Exception as e:
            meta['parts'][name] = {'ok': False, 'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'commit': r['commit'], 'seconds': round(time.time() - t, 1),
                                   'error': mask(f'{type(e).__name__}: {e}')[:300]}
            log(f"[{r['repo']}] {name} FAILED {type(e).__name__}: {str(e)[:200]}")
            return None
    d = pipeline._repo_dir(r['repo'])
    src = d / 'src.atlas'
    t = time.time()
    n = pipeline.snapshot(r['path'], r['commit'], src, skip=skip_input)
    if not n:
        raise RuntimeError('저장소에서 읽을 파일이 하나도 풀리지 않음')
    meta['snapshot'] = {'files': n, 'seconds': round(time.time() - t, 1)}
    try:
        tables, G, specs, mentions, sql, said = {}, B.Graph(), [], [], {}, {}
        def _erd():
            e = make_erd(src, tables, sql)
            said['sets'] = [dict(s) for s in e['sets']]
            for s in e['sets']:
                s.pop('src')
            size = _write(out, 'erd', e)
            first = e['sets'][0] if e['sets'] else {'tables': []}
            return {'bytes': size, 'tables': len(first['tables']), 'relations': sum(len(x['fks']) for x in first['tables']), 'sets': len(e['sets'])}, e
        erd = part('erd', _erd)
        def _map_graph():
            if not has_code(src):            # a repository of documents only: an empty map, not a failure
                return {}, True
            gj = pipeline.run_graphify(src, d / 'gfy.atlas', log=log)
            B.load_graphify(G, r['repo'], str(src), str(gj))
            return {}, True
        t_map = time.time()
        graph_ok = part('map', _map_graph)
        def _specs():
            ments = B.load_openspec(G, r['repo'], str(src))
            rows, more, size = make_specs(G, r['repo'], str(src), r['path'], r['commit'], out)
            specs.extend(rows); mentions.extend(ments + more)
            return {'specs': len(rows), 'bytes': size}, rows
        part('specs', _specs)
        def _map():
            if not graph_ok:
                raise RuntimeError(meta['parts']['map'].get('error') or '코드 그래프를 만들지 못함')
            known = {n['name'] for n in G.nodes.values() if n['kind'] == 'table'}
            for s in (erd or {}).get('sets', [])[:1]:
                for t in s['tables']:
                    if t['name'].lower() not in known:
                        G.add(f"table:{r['repo']}:{t['name']}", kind='table', repo=r['repo'], name=t['name'], path=t['file'], line=t['line'])
            B.resolve_mentions(G, r['repo'], mentions)
            B.link_git_merges(G, r['repo'], r['path'], r['commit'])
            B.link_table_uses(G, r['repo'], {n['name']: nid for nid, n in G.nodes.items() if n['kind'] == 'table' and n['name'] in tables and '_' in n['name'] and len(n['name']) >= 6})
            if not src.is_dir():
                raise RuntimeError('읽는 도중에 풀어 둔 폴더가 없어짐')
            core, sy = make_map(G, r['repo'], str(src), specs, tables, gh, lambda p: _loads(src / p))
            core['commit'] = sy['commit'] = r['commit']
            size = _write(out, 'core', core) + _write(out, 'symbols', sy)
            said.update(core=core, syms=sy)
            return {'bytes': size, 'files': len(core['files']), 'symbols': len(sy['syms']), 'modules': len(core['modules']), 'uses': len(core['uses']) // 3}, core
        core = part('map', _map)
        if core is not None:
            meta['parts']['map']['seconds'] = round(time.time() - t_map, 1)
        if specs and core is None:                    # no functions to point at: an empty trace would wipe the last one and what was guessed on it
            meta['trace'] = {'ok': False, 'error': meta['parts']['map'].get('error') or '구성 요소 지도를 만들지 못함'}
        elif specs:                                   # requirement -> code: without it the documents above still stand
            t = time.time()
            try:
                tr, ask = trace.collect(G, r['repo'], str(src), r['path'], r['commit'], specs, lambda p: _loads(src / p), mask)
                tr['commit'] = ask['commit'] = r['commit']
                size = _write(out, 'trace', tr)
                _write(out, 'ask', ask)
                meta['trace'] = {'ok': True, 'bytes': size, 'seconds': round(time.time() - t, 1), 'reqs': sum(len(s['reqs']) for s in tr['specs']), 'links': len(tr['links'])}
            except Exception as e:
                meta['trace'] = {'ok': False, 'error': mask(f'{type(e).__name__}: {e}')[:300]}
            else:
                t = time.time()
                try:
                    rl, n = relate.collect(G, r['repo'], specs, core, tr, tables, lambda p: _loads(src / p))
                    rl['commit'] = r['commit']
                    meta['rel'] = {'ok': True, 'bytes': _write(out, 'rel', rl), 'seconds': round(time.time() - t, 2), **n}
                except Exception as e:                # the trace stands without it
                    meta['rel'] = {'ok': False, 'error': mask(f'{type(e).__name__}: {e}')[:300]}
        if erd is not None or core is not None:
            t = time.time()
            try:
                empty = {'files': [], 'uses': []}, {'syms': [], 'calls': []}
                docs = {s['p']: _loads(src / s['p']).split('\n') for s in specs}
                todo = evidence.collect(said.get('core', empty[0]), said.get('syms', empty[1]), said.get('sets', []), sql,
                                        {p: l for (_, p), l in G.lines.items() if not p.endswith('.sql') and p not in docs}, docs,
                                        [(m[1], m[2], m[3]) for m in mentions], mask)
                size = _write(out, 'ctx', {'v': VERSION, 'commit': r['commit'], 'items': todo})
                meta['ctx'] = {'items': len(todo), 'bytes': size, 'seconds': round(time.time() - t, 1)}
            except Exception as e:                    # descriptions are an extra: the documents above stand without them
                meta['ctx'] = {'error': mask(f'{type(e).__name__}: {e}')[:300]}
    finally:
        shutil.rmtree(src, ignore_errors=True)
    meta['seconds'] = round(time.time() - t0, 1)
    _write(out, 'meta', meta)
    return meta
