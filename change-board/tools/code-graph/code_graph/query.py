"""Query shapes over the graph (application-side BFS, no recursive SQL): spec of code, code of spec, table users
across repos, FK neighbours, path, and the gap report."""
import collections

LINK = ('touches', 'mentions', 'changes_spec', 'verified_by', 'uses_table', 'defines_table', 'references')

def _out(I, nid, rels, kinds=None):
    for d, rel, conf in I.adj.get(nid, ()):
        if rel in rels and (kinds is None or I.G.nodes[d]['kind'] in kinds):
            yield d, rel, conf

def file_of(I, nid):
    n = I.G.nodes[nid]
    return f"file:{n['repo']}:{n['path']}" if n['kind'] in ('function', 'method', 'class') else nid

def _ev(I, a, b):
    for rel in ('touches', 'mentions', 'verified_by', 'uses_table', 'changes_spec', 'defines_table'):
        e = I.edge_ev.get((a, b, rel))
        if e:
            return e
    return None

def spec_of_ev(I, nid):
    """code -> changes that touched / mentioned it -> requirements those changes changed (confidence = product).
    Returns [(target, confidence, evidence)] best first."""
    best = {}
    def put(t, c, ev):
        if c > best.get(t, (0, None))[0]:
            best[t] = (c, ev)
    for start in {nid, file_of(I, nid)}:
        for ch, rel, c1 in _out(I, start, ('touches', 'mentions'), {'change', 'capability', 'requirement'}):
            ev1 = I.edge_ev.get((start, ch, rel))
            if I.G.nodes[ch]['kind'] == 'change':
                for req, _, c2 in _out(I, ch, ('changes_spec',), {'requirement'}):
                    put(req, c1 * c2, f'{ev1} → {I.edge_ev.get((ch, req, "changes_spec"))}')
                put(ch, c1, ev1)
            else:
                put(ch, c1, ev1)
    return sorted(((t, c, e) for t, (c, e) in best.items()), key=lambda x: -x[1])

def spec_of(I, nid):
    return [(t, c) for t, c, _ in spec_of_ev(I, nid)]

CODE_KINDS = {'file', 'test', 'function', 'method', 'class', 'table'}

def code_of_ev(I, req):
    """requirement / capability / change -> files · symbols · tests · tables with evidence. [(target, confidence, evidence)]"""
    best = {}
    def put(t, c, ev):
        if c > best.get(t, (0, None))[0]:
            best[t] = (c, ev)
    kind = I.G.nodes[req]['kind']
    for d, rel, c in _out(I, req, ('mentions', 'verified_by', 'uses_table', 'touches')):
        put(d, c, I.edge_ev.get((req, d, rel)))
    if kind == 'requirement':
        for ch, _, c1 in _out(I, req, ('changes_spec',), {'change'}):
            for f, rel, c2 in _out(I, ch, ('touches', 'mentions', 'verified_by'), CODE_KINDS):
                put(f, c1 * c2, f'{I.edge_ev.get((ch, f, rel))} (change {I.G.nodes[ch]["name"]})')
        cap = f"cap:{I.G.nodes[req]['repo']}:{I.G.nodes[req].get('cap')}"
        for f, rel, c in _out(I, cap, ('mentions', 'verified_by', 'uses_table'), CODE_KINDS):
            put(f, c * 0.6, f'{I.edge_ev.get((cap, f, rel))} (스펙 단위 근거)')
    return sorted(((t, c, e) for t, (c, e) in best.items()), key=lambda x: -x[1])

def code_of(I, req):
    """requirement -> direct mentions + changes that changed it -> files they touched / mentioned."""
    out = collections.Counter()
    for d, rel, c in _out(I, req, ('mentions', 'verified_by', 'uses_table')):
        out[d] = max(out[d], c)
    for ch, _, c1 in _out(I, req, ('changes_spec',), {'change'}):
        for f, rel, c2 in _out(I, ch, ('touches', 'mentions', 'verified_by'), {'file', 'test', 'function', 'method', 'class', 'table'}):
            out[f] = max(out[f], c1 * c2)
    # the capability's own evidence (spec.md / e2e README name files for the whole spec) — weaker for one requirement
    cap = f"cap:{I.G.nodes[req]['repo']}:{I.G.nodes[req].get('cap')}"
    for f, rel, c in _out(I, cap, ('mentions', 'verified_by', 'uses_table'), {'file', 'test', 'function', 'method', 'class', 'table'}):
        out[f] = max(out[f], c * 0.6)
    return out.most_common()

def table_users(I, table):
    """every code node (any repo) whose code names this table, plus same-named tables in other repos."""
    name = I.G.nodes[table]['name']
    same = [nid for nid in I.ids if I.G.nodes[nid]['kind'] == 'table' and I.G.nodes[nid]['name'] == name]
    users = collections.defaultdict(list)
    for t in same:
        for d, rel, c in _out(I, t, ('uses_table',)):
            users[I.G.nodes[d]['repo']].append(d)
    return same, dict(users)

def fk(I, table):
    return [(d, c) for d, rel, c in _out(I, table, ('references',), {'table'})]

def path(I, a, b, max_hops=5, rels=LINK + ('contains',), min_conf=0.5):
    """shortest path over evidence edges at or above min_conf (weak name-only links are not walked)"""
    prev, frontier = {a: None}, [a]
    for _ in range(max_hops):
        nxt = []
        for x in frontier:
            for d, rel, c in I.adj.get(x, ()):
                if rel in rels and c >= min_conf and d not in prev and I.G.nodes[d]['kind'] != 'repo':
                    prev[d] = (x, rel)
                    if d == b:
                        out, cur = [], b
                        while prev[cur]:
                            out.append((prev[cur][0], prev[cur][1], cur)); cur = prev[cur][0]
                        return out[::-1]
                    nxt.append(d)
        frontier = nxt
    return None

def gaps(I, repo):
    """Requirements with no code evidence · code files with no spec/change evidence · requirements with no test · stale (code
    merged after the requirement's last change)."""
    G = I.G
    reqs = [n for n in I.ids if G.nodes[n]['kind'] == 'requirement' and G.nodes[n]['repo'] == repo and G.nodes[n].get('status') == 'current']
    no_code = [r for r in reqs if not any(G.nodes[d]['kind'] in ('file', 'function', 'method', 'class', 'table') for d, _ in code_of(I, r))]
    no_test = [r for r in reqs if not any(G.nodes[d]['kind'] == 'test' for d, _ in code_of(I, r))
               and not any(rel == 'verified_by' for _, rel, _ in _out(I, f"cap:{repo}:{G.nodes[r]['cap']}", ('verified_by',)))]
    files = [n for n in I.ids if G.nodes[n]['kind'] == 'file' and G.nodes[n]['repo'] == repo and not G.nodes[n]['path'].startswith(('openspec/', 'e2e/', 'scripts/'))]
    linked = set()
    for f in files:
        if any(G.nodes[d]['kind'] in ('change', 'capability', 'requirement') for d, rel, c in I.adj.get(f, ()) if rel in ('touches', 'mentions')):
            linked.add(f)
            continue
        syms = [d for d, rel, c in I.adj.get(f, ()) if rel == 'contains']
        if any(G.nodes[x]['kind'] in ('change', 'capability', 'requirement') for s in syms for x, rel, c in I.adj.get(s, ()) if rel == 'mentions'):
            linked.add(f)
    no_spec = [f for f in files if f not in linked]
    return {'requirements': len(reqs), 'req_without_code': no_code, 'req_without_test': no_test,
            'files': len(files), 'files_without_spec': no_spec}
