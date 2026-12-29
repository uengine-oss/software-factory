"""Build one graph from (a) Graphify's graph.json per repo, (b) OpenSpec documents, (c) SQL tables, (d) evidence links.

Node ids:  file:<repo>:<path> · sym:<repo>:<graphify id> · table:<repo>:<name> · cap:<repo>:<cap>
           req:<repo>:<cap>#<title> · scn:<repo>:<cap>#<req>#<title> · chg:<repo>:<name> · repo:<repo>
Every link edge carries evidence (where it was seen) and a confidence in 0..1.
Only structure is parsed here (AST via Graphify, Markdown headings / code spans, SQL DDL nodes, git merge subjects);
nothing decides what a sentence means.
"""
import json, os, re, subprocess, collections, time

from .text import line_key

CODE_DOC_LINES = 24

def _is_test_path(p):
    low = p.lower()
    base = low.rsplit('/', 1)[-1]
    return ('/test/' in '/' + low or '/tests/' in '/' + low or low.startswith('e2e/') or '/e2e/' in low
            or '.test.' in base or '.spec.' in base or base.startswith(('test_', 'test.')))

def _vendorish(p):
    low = p.lower()
    return '/vendor/' in '/' + low or low.endswith('.min.js') or '/node_modules/' in low

class Graph:
    def __init__(self):
        self.nodes = {}
        self.edges = []          # (src, dst, rel, conf, evidence)
        self.lines = {}          # (repo, path) -> list of source lines (for docs and verbatim lookup)
        self.sym_starts = collections.defaultdict(list)  # (repo, path) -> [(line, sym id)]

    def add(self, nid, **kw):
        n = self.nodes.get(nid)
        if n is None:
            n = {'id': nid, 'doc': '', 'extra': ''}
            self.nodes[nid] = n
        n.update({k: v for k, v in kw.items() if v is not None})
        return n

    def edge(self, s, d, rel, conf=1.0, ev=None):
        if s in self.nodes and d in self.nodes and s != d:
            self.edges.append((s, d, rel, conf, ev))

    def enclosing(self, repo, path, line):
        best = None
        for start, sid in self.sym_starts.get((repo, path), ()):
            if start <= line:
                best = sid
            else:
                break
        return best

# ---------------------------------------------------------------- code (Graphify)

def load_graphify(G, repo, src_root, graph_json, include_vendor=False):
    g = json.load(open(graph_json, encoding='utf-8'))
    gn = {n['id']: n for n in g['nodes']}
    contains_src = {l['source'] for l in g['links'] if l['relation'] == 'contains'}
    idmap = {}
    files_seen = set()
    G.add(f'repo:{repo}', kind='repo', repo=repo, name=repo, doc=f'repository {repo}')

    def read_lines(path):
        key = (repo, path)
        if key not in G.lines:
            try:
                with open(os.path.join(src_root, path), encoding='utf-8', errors='replace') as f:
                    G.lines[key] = f.read().split('\n')
            except OSError:
                G.lines[key] = []
        return G.lines[key]

    sql_nodes = []
    for gid, n in gn.items():
        path = n.get('source_file') or ''
        loc = n.get('source_location') or ''
        if not path or not os.path.exists(os.path.join(src_root, path)):
            continue
        if not include_vendor and _vendorish(path):
            continue
        if n.get('file_type') != 'code':
            continue
        fid = f'file:{repo}:{path}'
        if fid not in G.nodes:
            G.add(fid, kind='test' if _is_test_path(path) else 'file', repo=repo, name=path.rsplit('/', 1)[-1], path=path, line=1)
            files_seen.add(path)
        is_file_node = gid in contains_src and not n.get('_callable') and n.get('label', '').split('/')[-1] == path.split('/')[-1]
        if is_file_node:
            idmap[gid] = fid
            continue
        line = int(loc[1:]) if loc.startswith('L') and loc[1:].isdigit() else None
        if path.endswith('.sql'):
            sql_nodes.append((gid, n, path, line))
            continue
        if not n.get('_callable'):
            continue   # variables / constants: folded into the file's text, not separate entities
        label = n.get('label', '')
        name = label.lstrip('.').removesuffix('()')
        kind = 'class' if n.get('_callable_class') else ('method' if label.startswith('.') else 'function')
        sid = f'sym:{repo}:{gid}'
        G.add(sid, kind=kind, repo=repo, name=name, path=path, line=line, community=n.get('community'))
        idmap[gid] = sid
        if line:
            G.sym_starts[(repo, path)].append((line, sid))

    for k in G.sym_starts:
        if k[0] == repo:
            G.sym_starts[k].sort()

    # SQL: canonical table nodes (one per table name per repo), defined in one or more migrations
    sql_src = collections.defaultdict(set)
    for l in g['links']:
        if l['source_file'].endswith('.sql') and l['relation'] in ('indexes', 'triggers', 'executes'):
            sql_src[l['source']].add(l['relation'])
    for gid, n, path, line in sql_nodes:
        label = n.get('label', '')
        if gid in sql_src or label.endswith(')'):
            continue   # index / trigger / function
        name = label.split('.')[-1].lower()
        tid = f'table:{repo}:{name}'
        t = G.add(tid, kind='table', repo=repo, name=name, path=path, line=line)
        t.setdefault('defs', []).append(f'{path}:{line}')
        idmap[gid] = tid
        G.edge(f'file:{repo}:{path}', tid, 'defines_table', 1.0, f'{path}:L{line}')

    # code edges from Graphify (calls / imports / contains / method / inherits / references between tables)
    keep = {'calls': 'calls', 'contains': 'contains', 'method': 'contains', 'imports_from': 'imports', 'imports': 'imports',
            'dynamic_import': 'imports', 'inherits': 'inherits', 'references': 'references', 'indirect_call': 'calls',
            'uses': 'uses', 'reads_from': 'reads', 'writes_to': 'writes'}
    for l in g['links']:
        s, d = idmap.get(l['source']), idmap.get(l['target'])
        rel = keep.get(l['relation'])
        if s and d and rel:
            conf = float(l.get('confidence_score') or (1.0 if l.get('confidence') == 'EXTRACTED' else 0.6))
            G.edge(s, d, rel, conf, f"{l.get('source_file')}:{l.get('source_location')} graphify:{l.get('confidence')}")

    # rationale (comments) attached to their target as extra text
    for l in g['links']:
        if l['relation'] == 'rationale_for':
            r, t = gn.get(l['source']), idmap.get(l['target'])
            if r and t:
                G.nodes[t]['extra'] = (G.nodes[t]['extra'] + ' ' + r.get('label', ''))[:600]

    # file -> symbol containment for files whose Graphify file node was not matched
    for (r, path), starts in G.sym_starts.items():
        if r != repo:
            continue
        for _, sid in starts:
            G.edge(f'file:{repo}:{path}', sid, 'contains', 1.0, 'graphify')
        G.edge(f'repo:{repo}', f'file:{repo}:{path}', 'contains', 1.0, None)

    # documents (text used for recall)
    for nid, n in G.nodes.items():
        if n.get('repo') != repo or n['kind'] not in ('function', 'method', 'class', 'file', 'test', 'table'):
            continue
        lines = read_lines(n['path'])
        if n['kind'] in ('function', 'method', 'class'):
            i = (n.get('line') or 1) - 1
            j = i
            while j > 0 and i - j < 4 and lines[j - 1].strip().startswith(('//', '#', '*', '/*', '"""')):
                j -= 1
            body = '\n'.join(lines[j:i + CODE_DOC_LINES])[:1400]
            n['doc'] = f"{n['kind']} {n['name']} in {n['path']}\n{body}\n{n['extra']}"
        elif n['kind'] in ('file', 'test'):
            names = [G.nodes[s]['name'] for _, s in G.sym_starts.get((repo, n['path']), [])][:40]
            n['doc'] = f"{n['kind']} {n['path']}\n" + '\n'.join(lines[:14])[:700] + '\nsymbols: ' + ' '.join(names)
        else:
            i = (n.get('line') or 1) - 1
            n['doc'] = f"table {n['name']} defined in {n['path']}\n" + '\n'.join(lines[max(0, i - 3):i + 18])[:900]
    return files_seen

# ---------------------------------------------------------------- OpenSpec

def _sections(text, level):
    """Split markdown into (heading, body_lines, start_line) at the given heading level ('### ')."""
    out, cur, start = [], None, 0
    for i, line in enumerate(text.split('\n')):
        if line.startswith(level) and not line.startswith(level + '#'):
            if cur is not None:
                out.append((cur, body, start))
            cur, body, start = line[len(level):].strip(), [], i + 1
        elif cur is not None:
            if line.startswith('#') and len(line) - len(line.lstrip('#')) < len(level.strip()):
                out.append((cur, body, start))
                cur = None
                continue
            body.append(line)
    if cur is not None:
        out.append((cur, body, start))
    return out

def code_spans(text):
    """Markdown inline code spans with their line numbers (structure only)."""
    out = []
    for ln, line in enumerate(text.split('\n'), 1):
        parts = line.split('`')
        for k in range(1, len(parts) - 1, 2):
            s = parts[k].strip()
            if s:
                out.append((s, ln))
    return out

def _title(text, fallback):
    for line in text.split('\n'):
        if line.startswith('# '):
            return line[2:].strip().removeprefix('Feature Specification:').strip()
    return fallback

def _after_prefix(heading, prefix):
    return heading[len(prefix):].strip() if heading.startswith(prefix) else None

_STORY = re.compile(r'^### User Story (\d+)\s*[-–—]\s*(.+?)\s*(?:\(Priority:[^)]*\))?\s*(?:\[(ADDED|MODIFIED|REMOVED)\].*)?$')
_ITEM = re.compile(r'^- \*\*((?:FR|EC)-\d+)([^*]*)\*\*\s*(?:\[(ADDED|MODIFIED|REMOVED)\])?\s*:?\s*(.*)$')
_FROM = re.compile(r'\s+<!-- 온 곳: [^>]*-->$')   # which changes added or changed the item (collector/changeboard/specmerge.py) - not part of its name
_GIVEN = re.compile(r'^\d+\.\s+\*\*Given\*\*\s*(.+)$')

def story_items(text):
    """A Spec Kit spec.md: its user stories, functional requirements and edge cases as [(id, name, op, line, body)]. Empty for the older format."""
    out, cur = [], None
    for i, line in enumerate(text.split('\n'), 1):
        line = _FROM.sub('', line)
        m, n = _STORY.match(line), _ITEM.match(line)
        if m:
            cur = ['US' + m.group(1), 'US%s %s' % (m.group(1), m.group(2)), m.group(3) or 'ADDED', i, []]
            out.append(cur)
        elif n:
            says = (n.group(2).strip(' :') or n.group(4)).strip()
            cur = [n.group(1), '%s %s' % (n.group(1), says[:80]), n.group(3) or 'ADDED', i, [n.group(4)]]
            out.append(cur)
        elif line.startswith('#'):
            cur = None
        elif cur is not None:
            cur[4].append(line)
    return [(a, b, op, ln, '\n'.join(body)) for a, b, op, ln, body in out]

def load_openspec(G, repo, root):
    """Specs, requirements, scenarios, changes (open and archived), change deltas, and markdown mentions to resolve later."""
    mentions = []   # (owner node id, span, doc path, line)
    os_root = os.path.join(root, 'openspec')
    if not os.path.isdir(os_root):
        return mentions
    spec_dir = os.path.join(os_root, 'specs')
    for cap in sorted(os.listdir(spec_dir)) if os.path.isdir(spec_dir) else []:
        p = os.path.join(spec_dir, cap, 'spec.md')
        if not os.path.isfile(p):
            continue
        text = open(p, encoding='utf-8', errors='replace').read()
        rel = f'openspec/specs/{cap}/spec.md'
        title = _title(text, cap)
        purpose = ''
        for h, body, _ in _sections(text, '## '):
            if h.lower().startswith('purpose'):
                purpose = '\n'.join(body).strip()[:500]
        cid = f'cap:{repo}:{cap}'
        G.add(cid, kind='capability', repo=repo, name=cap, path=rel, line=1, title=title, doc=f'spec {cap}: {title}\n{purpose}')
        G.edge(f'repo:{repo}', cid, 'contains')
        for h, body, start in _sections(text, '### '):
            rt = _after_prefix(h, 'Requirement:')
            if rt is None:
                continue
            rid = f'req:{repo}:{cap}#{rt}'
            btxt = '\n'.join(body)
            first = btxt.split('#### ')[0].strip()[:600]
            G.add(rid, kind='requirement', repo=repo, name=rt, path=rel, line=start, cap=cap, status='current',
                  doc=f'requirement ({title}) {rt}\n{first}')
            G.edge(cid, rid, 'contains')
            for sh, sbody, sstart in _sections(btxt, '#### '):
                st = _after_prefix(sh, 'Scenario:')
                if st is None:
                    continue
                sid = f'scn:{repo}:{cap}#{rt}#{st}'
                G.add(sid, kind='scenario', repo=repo, name=st, path=rel, line=start + sstart, cap=cap,
                      doc=f'scenario of {rt}: {st}\n' + '\n'.join(sbody)[:400])
                G.edge(rid, sid, 'contains')
            for s, ln in code_spans(btxt):
                mentions.append((rid, s, rel, start + ln))
        for iid, name, _, start, btxt in story_items(text):
            rid = f'req:{repo}:{cap}#{iid}'
            G.add(rid, kind='requirement', repo=repo, name=name, path=rel, line=start, cap=cap, status='current',
                  doc=f'requirement ({title}) {name}\n{btxt.strip()[:600]}')
            G.edge(cid, rid, 'contains')
            for k, l in enumerate(btxt.split('\n')):
                g = _GIVEN.match(l.strip())
                if g:
                    st = g.group(1).replace('**', '')
                    sid = f'scn:{repo}:{cap}#{iid}#{k}'
                    G.add(sid, kind='scenario', repo=repo, name=st[:100], path=rel, line=start + 1 + k, cap=cap, doc=f'scenario of {name}: Given {st[:400]}')
                    G.edge(rid, sid, 'contains')
            for s, ln in code_spans(btxt):
                mentions.append((rid, s, rel, start + ln))
        e2e = os.path.join(spec_dir, cap, 'e2e', 'README.md')
        for docp in (p, e2e):
            if os.path.isfile(docp):
                t = open(docp, encoding='utf-8', errors='replace').read()
                for s, ln in code_spans(t):
                    mentions.append((cid, s, os.path.relpath(docp, root), ln))

    ch_dir = os.path.join(os_root, 'changes')
    folders = []
    if os.path.isdir(ch_dir):
        for d in sorted(os.listdir(ch_dir)):
            if d == 'archive':
                continue
            if os.path.isfile(os.path.join(ch_dir, d, 'proposal.md')):
                folders.append((d, os.path.join(ch_dir, d), 'open', None))
        adir = os.path.join(ch_dir, 'archive')
        for d in sorted(os.listdir(adir)) if os.path.isdir(adir) else []:
            date, name = (d[:10], d[11:]) if len(d) > 11 and d[4] == '-' and d[7] == '-' and d[10] == '-' else (None, d)
            folders.append((name, os.path.join(adir, d), 'archived', date))
    for name, path, status, date in folders:
        prop = os.path.join(path, 'proposal.md')
        text = open(prop, encoding='utf-8', errors='replace').read() if os.path.isfile(prop) else ''
        chid = f'chg:{repo}:{name}'
        G.add(chid, kind='change', repo=repo, name=name, path=os.path.relpath(path, root), line=1, status=status, date=date,
              title=_title(text, name), doc=f'change {name} ({status} {date or ""}): {_title(text, name)}\n{text[:900]}')
        G.edge(f'repo:{repo}', chid, 'contains')
        for doc in ('proposal.md', 'design.md', 'tasks.md', 'record.md'):
            dp = os.path.join(path, doc)
            if os.path.isfile(dp):
                t = open(dp, encoding='utf-8', errors='replace').read()
                for s, ln in code_spans(t):
                    mentions.append((chid, s, os.path.relpath(dp, root), ln))
        sdir = os.path.join(path, 'specs')
        for cap in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
            dp = os.path.join(sdir, cap, 'spec.md')
            if not os.path.isfile(dp):
                continue
            t = open(dp, encoding='utf-8', errors='replace').read()
            op = None
            deltas = [(o, f'req:{repo}:{cap}#{iid}', says) for iid, says, o, _, _ in story_items(t)]
            for line in t.split('\n'):
                if line.startswith('## '):
                    op = line[3:].split(' ')[0].upper()   # ADDED / MODIFIED / REMOVED / RENAMED
                rt = _after_prefix(line, '### Requirement:')
                if rt is not None and op:
                    deltas.append((op, f'req:{repo}:{cap}#{rt}', rt))
            for op, rid, rt in deltas:
                if rid not in G.nodes:
                    cid = f'cap:{repo}:{cap}'
                    if cid not in G.nodes:
                        G.add(cid, kind='capability', repo=repo, name=cap, path=f'openspec/specs/{cap}/spec.md', line=1, title=cap,
                              doc=f'spec {cap} (new, proposed by {name})', status='proposed')
                    G.add(rid, kind='requirement', repo=repo, name=rt, path=os.path.relpath(dp, root), line=1, cap=cap,
                          status='proposed' if status == 'open' else 'removed-or-renamed', doc=f'requirement {rt} (in change {name})')
                    G.edge(cid, rid, 'contains')
                G.edge(chid, rid, 'changes_spec', 1.0, f'{os.path.relpath(dp, root)} {op}')
    return mentions

# ---------------------------------------------------------------- links (evidence)

def build_identity(G, repo):
    paths, suffix, tables, syms = {}, collections.defaultdict(set), {}, collections.defaultdict(set)
    for nid, n in G.nodes.items():
        if n.get('repo') != repo:
            continue
        if n['kind'] in ('file', 'test'):
            paths[n['path']] = nid
            parts = n['path'].split('/')
            for k in range(1, min(4, len(parts)) + 1):
                suffix['/'.join(parts[-k:])].add(nid)
        elif n['kind'] == 'table':
            tables[n['name']] = nid
        elif n['kind'] in ('function', 'method', 'class'):
            syms[n['name']].add(nid)
    return paths, suffix, tables, syms

def resolve_mentions(G, repo, mentions):
    paths, suffix, tables, syms = build_identity(G, repo)
    stats = collections.Counter()
    for owner, span, doc, ln in mentions:
        s = span.split()[0] if span.split() else span
        s = s.strip('()[]<>,;:"\'')
        if ':' in s and s.rsplit(':', 1)[1].replace('-', '').isdigit():
            s = s.rsplit(':', 1)[0]          # path:line
        s = s.removeprefix('./')
        ev = f'{doc}:L{ln} `{span[:60]}`'
        target, conf = None, 0
        if s in paths:
            target, conf = paths[s], 0.9
        elif s in suffix and len(suffix[s]) == 1 and '/' in s:
            target, conf = next(iter(suffix[s])), 0.8
        elif s.lower() in tables:
            target, conf = tables[s.lower()], 0.85
        else:
            name = s.removesuffix('()').split('.')[-1]
            # a plain lower-case word that happens to be one symbol's name (`pending`) is weak evidence: the shape of the
            # identifier (case / underscore / digits) is structure, not meaning
            shaped = any(c.isupper() or c.isdigit() or c == '_' for c in name) or s.endswith('()')
            if name in syms and len(syms[name]) == 1 and (shaped or len(name) >= 8) and len(name) > 3:
                target, conf = next(iter(syms[name])), 0.7 if shaped else 0.4
            elif name in syms and 1 < len(syms[name]) <= 3 and len(name) > 5:
                for t in syms[name]:
                    G.edge(owner, t, 'mentions', 0.35, ev + ' (same name in several places)')
                stats['ambiguous_symbol'] += 1
                continue
        if target:
            tk = G.nodes[target]['kind']
            rel = 'verified_by' if tk == 'test' else ('uses_table' if tk == 'table' else 'mentions')
            G.edge(owner, target, rel, conf, ev)
            stats[rel] += 1
        else:
            stats['unresolved'] += 1
    return stats

def merged_branch(subject):
    """the branch a merge commit names in its subject, or ''"""
    if subject.startswith('Merge pull request #') and ' from ' in subject:
        return (subject.split(' from ', 1)[1].split() or [''])[0]
    return subject.split("'")[1] if subject.startswith("Merge branch '") else ''

def link_git_merges(G, repo, git_dir, ref):
    """change --touches--> file, from merge commits whose merged branch is named like the change (identity of names)."""
    if not git_dir:
        return 0
    try:
        out = subprocess.run(['git', '-C', git_dir, 'log', '--first-parent', '--merges', ref, '--format=%H%x09%s', '-n', '3000'],
                             capture_output=True, encoding='utf-8', errors='replace', timeout=120).stdout
    except Exception:
        return 0
    changes = {n['name']: nid for nid, n in G.nodes.items() if n.get('repo') == repo and n['kind'] == 'change'}
    paths, *_ = build_identity(G, repo)
    count = 0
    for line in out.splitlines():
        sha, _, subj = line.partition('\t')
        branch = merged_branch(subj)
        if not branch:
            continue
        tail = branch.rsplit('/', 1)[-1]
        chid = changes.get(tail)
        if not chid:
            continue
        files = subprocess.run(['git', '-C', git_dir, 'diff', '--name-only', f'{sha}^1', sha], capture_output=True, encoding='utf-8', errors='replace').stdout.split()
        code_files = [f for f in files if f in paths]
        w = 0.8 if len(code_files) <= 25 else 0.5      # very wide merges say less about any one file
        for f in code_files:
            G.edge(chid, paths[f], 'touches', w, f'merge {sha[:8]} {subj[:70]}')
            count += 1
    return count

def link_table_uses(G, repo, tables=None, conf=0.7, note=''):
    """symbol/file --uses_table--> table where the exact table name occurs as an identifier in code (identity, not meaning).
    tables: name -> table node (default: this repo's own tables)."""
    if tables is None:
        tables = {n['name']: nid for nid, n in G.nodes.items() if n.get('repo') == repo and n['kind'] == 'table' and len(n['name']) >= 6 and '_' in n['name']}
    if not tables:
        return 0
    count = 0
    for (r, path), lines in G.lines.items():
        if r != repo or path.endswith('.sql'):
            continue
        seen = set()
        for i, line in enumerate(lines, 1):
            if '_' not in line:
                continue
            cur = ''
            for ch in line + ' ':
                if ch.isascii() and (ch.isalnum() or ch == '_'):
                    cur += ch
                else:
                    if cur in tables and (cur, path) not in seen:
                        seen.add((cur, path))
                        src = G.enclosing(repo, path, i) or f'file:{repo}:{path}'
                        G.edge(src, tables[cur], 'uses_table', conf, f'{path}:L{i}{note}')
                        count += 1
                    cur = ''
    return count

def build(repos, include_vendor=False, log=print):
    """repos: list of dicts {repo, src, graph, git, ref, copy_of?}"""
    G = Graph()
    t0 = time.time()
    for r in repos:
        load_graphify(G, r['repo'], r['src'], r['graph'], include_vendor=include_vendor)
        ments = load_openspec(G, r['repo'], r['src'])
        ms = resolve_mentions(G, r['repo'], ments)
        gm = link_git_merges(G, r['repo'], r.get('git'), r.get('ref', 'HEAD'))
        tu = link_table_uses(G, r['repo'])
        log(f"[build] {r['repo']}: mentions {dict(ms)} · merges->touches {gm} · table uses {tu}")
    # cross-repo: code in one repo naming a table that only another repo defines (shared database) — weaker evidence
    alltables = collections.defaultdict(list)
    for nid, n in G.nodes.items():
        if n['kind'] == 'table' and len(n['name']) >= 6 and '_' in n['name']:
            alltables[n['name']].append(nid)
    for r in repos:
        own = {n['name'] for n in G.nodes.values() if n['kind'] == 'table' and n.get('repo') == r['repo']}
        other = {name: ids[0] for name, ids in alltables.items() if name not in own and len(ids) == 1}
        x = link_table_uses(G, r['repo'], other, conf=0.5, note=' (다른 저장소의 테이블과 이름 같음)')
        if x:
            log(f"[build] {r['repo']}: cross-repo table uses {x}")
    kinds = collections.Counter(n['kind'] for n in G.nodes.values())
    rels = collections.Counter(e[2] for e in G.edges)
    log(f'[build] {len(G.nodes)} nodes {dict(kinds)}')
    log(f'[build] {len(G.edges)} edges {dict(rels)} in {time.time() - t0:.1f}s')
    return G
