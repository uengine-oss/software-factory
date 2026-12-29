"""Markdown forms of the JSON answers (for `say --md`, the AI CTO screen and a terminal)."""

def _conf(x):
    return f" · 신뢰 {x['confidence']}" if x.get('confidence') is not None else ''

def _line(x):
    w = f" — `{x['where']}`" if x.get('where') else ''
    t = f" 「{x['title']}」" if x.get('title') and x['title'] != x['name'] else ''
    st = f" ({x['status']})" if x.get('status') else ''
    ev = f"\n    - 근거: {x['evidence']}" if x.get('evidence') else ''
    return f"- **{x['kind']}** {x['repo']} · `{x['name']}`{t}{st}{w}{_conf(x)}{ev}"

def snap(o):
    s = o.get('snapshot') or {}
    return '그래프 스냅숏: ' + (' · '.join(f'{r} {c}' for r, c in s.items()) or '(없음)')

def find_md(o):
    if not o.get('ok'):
        return o.get('say') or o.get('message') or '그래프를 쓸 수 없어요'
    out = [f"## 코드 · 스펙 그래프에서 찾기", f"질문: {o['question']}"]
    if o.get('context'):
        out.append(f"맥락: {o['context']}")
    v = o.get('verdict')
    d = o.get('decision') or {}
    if v == 'found':
        p = d['pick']
        out.append(f"\n**찾음** — {p['kind_ko']} `{p['name']}` (`{p['where']}`)" + (f" · 확신 {d['confidence']}" if d.get('confidence') is not None else ''))
    elif v == 'ask':
        out.append(f"\n**되묻기** — {d.get('question') or '어느 것인가요?'}")
    elif v == 'none':
        out.append('\n**그래프에서 찾지 못했어요.**')
    out.append('\n| # | 종류 | 저장소 | 이름 | 위치 | 이어진 것 |\n|---|---|---|---|---|---|')
    for c in o['candidates']:
        ln = ' · '.join(f"{l['kind']} {l['name'][:30]}({l.get('rel')} {l.get('confidence')})" for l in c['links'][:3])
        out.append(f"| {c['rank']} | {c['kind_ko']} | {c['repo']} | `{c['name'][:48]}` | `{c['where']}` | {ln} |")
    if o.get('diagram'):
        out.append('\n```mermaid\n' + o['diagram'] + '\n```')
    out.append('\n' + snap(o))
    for w in o.get('warnings') or []:
        out.append(f'- 주의: {w}')
    return '\n'.join(out)

def query_md(o):
    if not o.get('ok'):
        out = [o.get('say', '찾지 못했어요')]
        out += [_line(x) for x in o.get('candidates', [])]
        return '\n'.join(out)
    n = o['node']
    out = [f"## {n['kind_ko']} `{n['name']}`", f"`{n['where']}` · {n['repo']}"]
    for rel, items in o['rels'].items():
        out.append(f'\n### {rel}')
        if isinstance(items, list):
            out += [_line(x) if 'kind' in x else f"- {x}" for x in items] or ['- (없음)']
        elif isinstance(items, dict):
            out.append('- ' + ', '.join(f'{k}: {v if not isinstance(v, (list, dict)) else len(v)}' for k, v in items.items()))
            for rp, us in (items.get('users_by_repo') or {}).items():
                out.append(f'  - {rp}')
                out += ['    ' + _line(u) for u in us]
        else:
            out.append('- (없음)')
    if o.get('diagram'):
        out.append('\n```mermaid\n' + o['diagram'] + '\n```')
    out.append('\n' + snap(o))
    return '\n'.join(out)

def gaps_md(o):
    out = ['## 코드 ↔ 스펙 ↔ 시험 갭(후보)', o.get('note', '')]
    for rp, g in o['gaps'].items():
        if 'error' in g:
            out.append(f'\n### {rp}\n{g["error"]}')
            continue
        out.append(f"\n### {rp}\n{g['say']}")
        for k, lab in (('req_without_code', '코드 근거 없는 요구'), ('req_without_test', '시험 근거 없는 요구'), ('files_without_spec', '스펙 근거 없는 파일')):
            if g[k]['items']:
                out.append(f"\n**{lab}** {g[k]['count']}개 중 {len(g[k]['items'])}")
                out += [_line(x) for x in g[k]['items']]
    out.append('\n' + snap(o))
    return '\n'.join(out)

def status_md(o):
    m = o.get('meta') or {}
    out = ['## code-graph 상태', f"- 위치 `{o.get('home')}` · 노드 {o.get('nodes')} · 임베딩 {'켬' if o.get('dense') else '끔'}"]
    for r, v in (m.get('repos') or {}).items():
        out.append(f"- {r}: `{v.get('commit', '')[:8]}` ({v.get('ref')})")
    out.append(f"- 만든 때 {m.get('built_at')}")
    for r, e in (m.get('errors') or {}).items():
        out.append(f'- 실패 {r}: {e}')
    return '\n'.join(out)

def to_md(o):
    k = o.get('_kind')
    if o.get('ok') is False and k != 'query':
        return o.get('say') or o.get('message') or '쓸 수 없어요'
    return {'find': find_md, 'query': query_md, 'gaps': gaps_md, 'status': status_md}.get(k, lambda x: str(x))(o)
