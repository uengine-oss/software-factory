"""A subgraph around found nodes, as Mermaid (what the AI CTO stage would show) and as a standalone HTML page."""
import html, json, os

KIND_STYLE = {
    'change': ('([', '])', 'chg'), 'requirement': ('[/', '/]', 'req'), 'capability': ('[[', ']]', 'cap'),
    'function': ('[', ']', 'code'), 'method': ('[', ']', 'code'), 'class': ('[', ']', 'code'),
    'file': ('[', ']', 'file'), 'test': ('[', ']', 'test'), 'table': ('[(', ')]', 'tbl'), 'scenario': ('[/', '/]', 'req'),
}
REL_LABEL = {'touches': '바꿈', 'mentions': '언급', 'changes_spec': '스펙 바꿈', 'verified_by': '시험', 'uses_table': '테이블 씀',
             'defines_table': '정의', 'contains': '포함', 'references': 'FK', 'calls': '부름'}

def _label(n):
    k = n['kind']
    if k in ('function', 'method', 'class'):
        return f"{n['name']}()<br/>{n['path'].rsplit('/', 1)[-1]}:{n.get('line')}"
    if k in ('file', 'test'):
        return n['path']
    if k == 'change':
        return f"change {n['name']}<br/>{n.get('status')} {n.get('date') or ''}"
    if k == 'requirement':
        return f"{n.get('cap')}: {n['name'][:38]}"
    return f"{k} {n['name']}"

def subgraph(I, focus, hops=1, limit=28, rels=('touches', 'mentions', 'changes_spec', 'verified_by', 'uses_table', 'defines_table', 'references', 'contains')):
    """Focus nodes + their strongest link neighbours (by confidence), capped so the picture stays readable."""
    keep, edges = list(dict.fromkeys(focus)), []
    frontier = list(keep)
    for _ in range(hops):
        nxt = []
        for x in frontier:
            xk = I.G.nodes[x]['kind']
            # a file's own functions would crowd the picture: show them only when the file itself is the focus
            nb = sorted((t for t in I.adj.get(x, ()) if t[1] in rels and I.G.nodes[t[0]]['kind'] not in ('repo', 'scenario')
                         and not (t[1] == 'contains' and xk in ('file', 'test') and x not in focus)), key=lambda t: -t[2])
            for d, rel, conf in nb[:7]:
                if len(keep) >= limit and d not in keep:
                    continue
                if d not in keep:
                    keep.append(d); nxt.append(d)
                edges.append((x, d, rel, conf))
        frontier = nxt
    return keep, edges

def mermaid(I, nodes, edges, highlight=()):
    ids = {n: f'n{i}' for i, n in enumerate(nodes)}
    out = ['flowchart LR']
    for n in nodes:
        nd = I.G.nodes[n]
        a, b, cls = KIND_STYLE.get(nd['kind'], ('[', ']', 'code'))
        lab = _label(nd).replace('"', "'")
        out.append(f'  {ids[n]}{a}"{lab}"{b}:::{cls}')
    if not hasattr(I, '_dir'):
        I._dir = {(e[0], e[1], e[2]) for e in I.G.edges}
    seen = set()
    for s, d, rel, conf in edges:
        if (s, d, rel) not in I._dir and (d, s, rel) in I._dir:
            s, d = d, s      # the adjacency is undirected; draw the arrow the way the evidence points
        key = tuple(sorted((s, d)))
        if key in seen or s not in ids or d not in ids:
            continue
        seen.add(key)
        style = '-->' if conf >= 0.75 else '-.->'
        out.append(f'  {ids[s]} {style}|{REL_LABEL.get(rel, rel)} {conf:.1f}| {ids[d]}')
    out += ['  classDef chg fill:#fde68a,stroke:#b45309', '  classDef req fill:#dbeafe,stroke:#1d4ed8', '  classDef cap fill:#e0e7ff,stroke:#4338ca',
            '  classDef code fill:#dcfce7,stroke:#15803d', '  classDef file fill:#f1f5f9,stroke:#475569', '  classDef test fill:#fce7f3,stroke:#be185d',
            '  classDef tbl fill:#ffedd5,stroke:#c2410c', '  classDef hit stroke-width:4px,stroke:#dc2626']
    for h in highlight:
        if h in ids:
            out.append(f'  class {ids[h]} hit')
    return '\n'.join(out)

PAGE = """<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:-apple-system,'Apple SD Gothic Neo',sans-serif;margin:24px 32px;color:#0f172a;background:#fff}}
h1{{font-size:22px;margin:0 0 4px}} .q{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 16px;white-space:pre-wrap;font-size:15px}}
.grid{{display:grid;grid-template-columns:minmax(380px,1fr) 2fr;gap:24px;margin-top:16px}} table{{border-collapse:collapse;font-size:13px;width:100%}}
td,th{{border-bottom:1px solid #e2e8f0;padding:5px 6px;text-align:left;vertical-align:top}} .hit td{{background:#fef2f2;font-weight:600}}
.dec{{margin-top:10px;padding:10px 14px;border-radius:10px;background:#ecfdf5;border:1px solid #a7f3d0}} .ask{{background:#fffbeb;border-color:#fcd34d}}
.t{{color:#475569;font-size:13px}} .mermaid{{background:#fff;margin:0}} .mermaid svg{{max-height:740px;max-width:100%;height:auto}}</style></head><body>
<h1>{title}</h1><div class="t">{sub}</div><div class="q">{q}</div>
<div class="dec {deccls}">{dec}</div>
<div class="grid"><div><table><tr><th>#</th><th>후보</th><th>찾은 길</th></tr>{rows}</table><p class="t">{timing}</p></div>
<div><pre class="mermaid">{mm}</pre></div></div>
<script src="{mermaid_js}"></script><script>mermaid.initialize({{startOnLoad:true,flowchart:{{htmlLabels:true}},securityLevel:'loose'}});</script></body></html>"""

def page(I, q, res, ctx, title, sub, mermaid_js, expect=()):
    cands = res['cands'][:8]
    dec = res.get('decision') or {}
    focus = [dec['pick']] if dec.get('pick') else [c[0] for c in cands[:2]]
    nodes, edges = subgraph(I, focus, hops=2, limit=16)
    mm = mermaid(I, nodes, edges, highlight=focus)
    rows = []
    for i, (nid, sc) in enumerate(cands, 1):
        n = I.G.nodes[nid]
        via = [k for k, v in res['lists'].items() if nid in v]
        cls = ' class="hit"' if nid in expect or nid == dec.get('pick') else ''
        where = n.get('path') or ''
        rows.append(f"<tr{cls}><td>{i}</td><td>{html.escape(n['kind'])} · <b>{html.escape(n['name'][:60])}</b><br/><span class=t>{html.escape(n['repo'])} {html.escape(where)}</span></td><td>{' · '.join(via)}</td></tr>")
    if dec.get('decision') == 'pick':
        n = I.G.nodes[dec['pick']]
        d = f"판정: <b>{html.escape(n['kind'])} {html.escape(n['name'])}</b> ({html.escape(n['repo'])} {html.escape(n.get('path') or '')})"
    elif dec.get('decision') == 'ask':
        d = '판정: <b>되묻기</b> — ' + html.escape(dec.get('question') or '어느 것을 말씀하시나요?') + '<br/>' + ' / '.join(html.escape(I.G.nodes[o]['name']) for o in dec.get('options', []))
    else:
        d = '판정 없음(후보만)'
    T = res.get('T', {})
    timing = ' · '.join(f"{k} {v * 1000:.0f}ms" for k, v in T.items() if v)
    return PAGE.format(title=html.escape(title), sub=html.escape(sub), q=html.escape(q) + (f"\n\n맥락: {html.escape(json.dumps(ctx, ensure_ascii=False))}" if ctx else ''),
                       dec=d, deccls='ask' if dec.get('decision') == 'ask' else '', rows=''.join(rows), timing=timing, mm=html.escape(mm), mermaid_js=mermaid_js)
