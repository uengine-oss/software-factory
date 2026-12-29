"""The question-facing layer: find (entity recognition) · query (relations) · gaps (code ↔ spec ↔ test).

Everything returned is JSON-able and masked (secrets · mail · phones) because the answers end up on a screen, in a
voice engine or in a model prompt. Every answer carries the snapshot (repo → commit) it was made from.
"""
import os, time

from . import query as Q, view, store, __version__
from .index import Index
from .judge import StubJudge, LLMJudge, card as text_card
from .mask import mask
from .paths import home
from .resolve import Resolver

CODEISH = ('function', 'method', 'class', 'file', 'test')
SPECISH = ('capability', 'requirement', 'scenario', 'change')
KIND_KO = {'function': '함수', 'method': '메서드', 'class': '클래스', 'file': '파일', 'test': '시험 파일', 'table': '테이블',
           'capability': '스펙', 'requirement': '요구', 'scenario': '시나리오', 'change': 'change'}

def _loc(n):
    p = n.get('path')
    return f"{p}:{n['line']}" if p and n.get('line') and n['kind'] not in ('file', 'test') else (p or '')

class Engine:
    def __init__(self, G, meta=None, dense=True, emb_cache=None, embedder=None, log=lambda *a: None):
        self.G, self.meta = G, meta or {}
        t = time.time()
        self.I = Index(G, emb_cache=emb_cache or str(home() / 'emb'), dense=dense, log=log, embedder=embedder)
        self.index_s = round(time.time() - t, 1)
        self.stamp = store.stamp()

    @classmethod
    def load(cls, dense=True, **kw):
        if not store.graph_file().is_file():
            return None
        return cls(store.load_graph(), store.read_meta(), dense=dense, **kw)

    # ------------------------------------------------------------ common
    def snapshot(self):
        repos = (self.meta or {}).get('repos') or {}
        if repos:
            return {r: v.get('commit', '')[:8] for r, v in repos.items()}
        return {r: '' for r in sorted({n['repo'] for n in self.G.nodes.values() if n['kind'] == 'repo'})}

    def brief(self, nid, conf=None, ev=None, rel=None):
        n = self.G.nodes[nid]
        d = {'id': nid, 'kind': n['kind'], 'repo': n['repo'], 'name': n['name'], 'where': _loc(n)}
        if n['kind'] in SPECISH:
            d['title'] = n.get('title') or n['name']
            if n.get('status'):
                d['status'] = n['status']
        if rel:
            d['rel'] = rel
        if conf is not None:
            d['confidence'] = round(float(conf), 2)
        if ev:
            d['evidence'] = mask(str(ev))[:200]
        return d

    def links(self, nid, limit=8):
        """What the node is tied to, strongest first: specs/changes/tests/tables with the evidence for each tie."""
        I, G = self.I, self.G
        n = G.nodes[nid]
        out = {}
        def put(t, c, ev, rel):
            if t == nid or G.nodes[t]['kind'] in ('repo',) or c <= 0:
                return
            if t not in out or c > out[t][0]:
                out[t] = (c, ev, rel)
        if n['kind'] in CODEISH:
            for t, c, ev in Q.spec_of_ev(I, nid):
                put(t, c, ev, 'spec')
        for d, rel, c in I.adj.get(nid, ()):
            k = G.nodes[d]['kind']
            if rel in ('contains', 'defines_table') and k not in ('table',):
                continue
            if rel == 'contains':
                continue
            put(d, c, I.edge_ev.get((nid, d, rel)), rel)
        if n['kind'] in ('requirement', 'capability'):
            for t, c, ev in Q.code_of_ev(I, nid)[:limit]:
                put(t, c, ev, 'code')
        rank = sorted(out.items(), key=lambda kv: -kv[1][0])[:limit]
        return [self.brief(t, c, ev, rel) for t, (c, ev, rel) in rank]

    def card(self, nid, rank, score=None, via=()):
        n = self.G.nodes[nid]
        c = {'rank': rank, 'id': nid, 'kind': n['kind'], 'kind_ko': KIND_KO.get(n['kind'], n['kind']), 'repo': n['repo'], 'name': n['name'],
             'where': _loc(n), 'path': n.get('path'), 'line': n.get('line')}
        if n['kind'] in SPECISH:
            c['title'] = n.get('title') or n['name']
            for k in ('status', 'date', 'cap'):
                if n.get(k):
                    c[k] = n[k]
        if score is not None:
            c['score'] = round(float(score), 4)
        if via:
            c['via'] = list(via)
        body = [l.strip() for l in (n.get('doc') or '').split('\n')[1:] if l.strip()][:5]
        c['snippet'] = [mask(l[:140]) for l in body]
        c['links'] = self.links(nid)
        return c

    # ------------------------------------------------------------ context
    def parse_context(self, s):
        """`repo/change` · `repo` · a change name (when unique) → the context dict the resolver reads."""
        if not s:
            return None, None
        G = self.G
        if '/' in s:
            repo, _, name = s.partition('/')
            if f'chg:{repo}:{name}' in G.nodes:
                return {'change': s}, None
            return None, f'맥락 change 「{s}」 를 그래프에서 찾지 못했어요(무시)'
        if f'repo:{s}' in G.nodes:
            return {'repo': s}, None
        hits = [n for nid, n in G.nodes.items() if n['kind'] == 'change' and n['name'] == s]
        if len(hits) == 1:
            return {'change': f"{hits[0]['repo']}/{s}"}, None
        if len(hits) > 1:
            return None, f'맥락 「{s}」 는 change 가 여럿이에요 — repo/change 로 적어 주세요(무시)'
        return None, f'맥락 「{s}」 를 그래프에서 찾지 못했어요(무시)'

    # ------------------------------------------------------------ find
    def find(self, question, context=None, judge='none', k=12, diagram=False, judge_obj=None, llm_env=None):
        warns = []
        ctx = context if isinstance(context, dict) or context is None else None
        if isinstance(context, str):
            ctx, w = self.parse_context(context)
            if w:
                warns.append(w)
        j = judge_obj
        if j is None:
            if judge == 'llm':
                env = llm_env or os.environ
                if not (env.get('PRO_LLM_BASE_URL') and env.get('PRO_LLM_API_KEY') and env.get('PRO_LLM_MODEL')):
                    warns.append('판정 모델 환경 변수(PRO_LLM_*)가 없어 후보만 돌려줘요')
                else:
                    j = LLMJudge(k=k, env=env)
            elif judge == 'stub':
                j = StubJudge()
        R = Resolver(self.I, judge=j, n_cands=max(20, k))
        t0 = time.time()
        res = R.resolve(question, ctx)
        cands = res['cands'][:k]
        via = {}
        for ch, lst in res['lists'].items():
            for nid in lst:
                via.setdefault(nid, []).append(ch)
        cards = [self.card(nid, i + 1, sc, via.get(nid, ())) for i, (nid, sc) in enumerate(cands)]
        dec = res['decision']
        out = {'ok': True, 'tool': 'code-graph', 'version': __version__, 'question': mask(question), 'context': ctx,
               'snapshot': self.snapshot(), 'dense': self.I.dense_ok, 'candidates': cards,
               'timing_ms': {kk: round(v * 1000) for kk, v in res['T'].items() if v}, 'warnings': warns}
        if dec is None:
            out['verdict'] = 'candidates' if cards else 'none'
            out['say'] = ('후보 카드를 읽고 질문에 맞는 것을 고르세요. 맞는 것이 없으면 「그래프에서 찾지 못했어요」라고 말하세요.'
                          if cards else '그래프에서 찾지 못했어요')
        else:
            d = {'decision': dec['decision'], 'confidence': dec.get('confidence'), 'why': dec.get('why'), 'judge_ms': dec.get('ms')}
            if dec.get('error'):
                d['error'] = dec['error']
            if dec.get('pick'):
                d['pick'] = self.card(dec['pick'], 0)
            if dec.get('options'):
                d['options'] = [self.brief(o) for o in dec['options']]
            if dec.get('question'):
                d['question'] = dec['question']
            out['decision'] = d
            out['verdict'] = {'pick': 'found', 'ask': 'ask', 'none': 'none'}.get(dec['decision'], 'none')
            out['say'] = (f"찾았어요 — {d['pick']['kind_ko']} {d['pick']['name']} ({d['pick']['where']})" if out['verdict'] == 'found' and d.get('pick')
                          else (d.get('question') or '어느 것을 말씀하시나요?') if out['verdict'] == 'ask' else '그래프에서 찾지 못했어요')
        if diagram and cards:
            focus = [cards[0]['id']] if not (dec and dec.get('pick')) else [dec['pick']]
            out['diagram'] = self.diagram(focus)
        out['no_graph_for'] = self.repos_without_graph()
        return out

    def repos_without_graph(self):
        want = set((self.meta or {}).get('errors', {}))
        return sorted(want)

    def diagram(self, focus, hops=2, limit=16):
        nodes, edges = view.subgraph(self.I, focus, hops=hops, limit=limit)
        return view.mermaid(self.I, nodes, edges, highlight=focus)

    # ------------------------------------------------------------ node reference
    def resolve_ref(self, ref, repo=None):
        """node id · `path[:line]` · exact name (case-insensitive). -> (node id | None, candidates)"""
        G, I = self.G, self.I
        if ref in G.nodes:
            return ref, []
        r = ref.strip()
        line = None
        if ':' in r and r.rsplit(':', 1)[1].isdigit():
            r, line = r.rsplit(':', 1)[0], int(r.rsplit(':', 1)[1])
        hits = set(I.ident.get(r.lower(), ()))
        if repo:
            hits = {h for h in hits if G.nodes[h]['repo'] == repo}
        if line is not None:
            sym = [h for h in hits if G.nodes[h]['kind'] in ('file', 'test')]
            for f in sym:
                n = G.nodes[f]
                enc = G.enclosing(n['repo'], n['path'], line)
                if enc:
                    return enc, []
        if len(hits) == 1:
            return next(iter(hits)), []
        order = {'function': 0, 'method': 0, 'class': 0, 'table': 1, 'change': 2, 'capability': 3, 'file': 4, 'test': 5}
        cand = sorted(hits, key=lambda h: (order.get(G.nodes[h]['kind'], 9), h))
        return None, cand[:8]

    # ------------------------------------------------------------ query
    def query(self, ref, rels=None, to=None, repo=None, limit=12):
        I, G = self.I, self.G
        nid, cand = self.resolve_ref(ref, repo)
        if not nid:
            return {'ok': False, 'error': 'ambiguous' if cand else 'not-found', 'ref': ref,
                    'candidates': [self.brief(c) for c in cand], 'snapshot': self.snapshot(),
                    'say': '여러 곳에 있어요 — 하나를 골라 주세요' if cand else '그래프에서 찾지 못했어요'}
        n = G.nodes[nid]
        k = n['kind']
        default = {'table': ['users', 'fk', 'tables'], 'requirement': ['code', 'specs'], 'capability': ['code'], 'scenario': ['code'],
                   'change': ['code', 'specs']}.get(k, ['specs', 'deps', 'callers', 'tables', 'cross'])
        want = rels or default
        res = {}
        def pack(items):
            return [self.brief(t, c, e) for t, c, e in items[:limit]]
        for r in want:
            if r == 'specs':
                res[r] = pack(Q.spec_of_ev(I, nid))
            elif r == 'code':
                tgt = nid
                res[r] = pack(Q.code_of_ev(I, tgt))
            elif r == 'deps':
                ids = {nid} | ({d for d, rel, c in I.adj.get(nid, ()) if rel == 'contains'} if k in ('file', 'test') else set())
                items = {}
                for s in ids:
                    for d, rel, c in I.dep_out.get(s, ()):
                        if d not in ids:
                            items[(d, rel)] = c
                res[r] = [dict(self.brief(d, c), rel=rel) for (d, rel), c in sorted(items.items(), key=lambda x: -x[1])[:limit]]
            elif r == 'callers':
                ids = {nid} | ({d for d, rel, c in I.adj.get(nid, ()) if rel == 'contains'} if k in ('file', 'test') else set())
                items = {}
                for s in ids:
                    for d, rel, c in I.dep_in.get(s, ()):
                        if d not in ids:
                            items[(d, rel)] = c
                res[r] = [dict(self.brief(d, c), rel=rel) for (d, rel), c in sorted(items.items(), key=lambda x: -x[1])[:limit]]
            elif r == 'tables':
                items = []
                starts = {nid} | {d for d, rel, c in I.adj.get(nid, ()) if rel == 'contains'}
                for s in starts:
                    for d, rel, c in I.adj.get(s, ()):
                        if rel in ('uses_table', 'defines_table', 'references') and G.nodes[d]['kind'] == 'table':
                            items.append((d, c, I.edge_ev.get((s, d, rel))))
                if k == 'table':
                    items = [(d, c, e) for d, c, e in items]
                res[r] = pack(sorted(items, key=lambda x: -x[1]))
            elif r == 'users' and k == 'table':
                same, users = Q.table_users(I, nid)
                by = {}
                for t in same:
                    for u, rel, c in I.adj.get(t, ()):
                        if rel == 'uses_table':
                            by.setdefault(G.nodes[u]['repo'], []).append(self.brief(u, c, I.edge_ev.get((t, u, rel))))
                res[r] = {'same_name_tables': [self.brief(t) for t in same],
                          'users_by_repo': {rp: sorted(v, key=lambda x: -(x.get('confidence') or 0))[:limit] for rp, v in by.items()},
                          'user_counts': {rp: len(v) for rp, v in by.items()}}
            elif r == 'fk' and k == 'table':
                res[r] = [self.brief(d, c) for d, c in Q.fk(I, nid)[:limit]]
            elif r == 'cross':
                starts = {nid} | {d for d, rel, c in I.adj.get(nid, ()) if rel == 'contains'}
                items = {}
                for s in starts:
                    for d, rel, c in I.adj.get(s, ()):
                        if rel != 'contains' and G.nodes[d]['repo'] != n['repo']:
                            items[d] = max(items.get(d, (0, None, None)), (c, I.edge_ev.get((s, d, rel)), rel))
                res[r] = [dict(self.brief(d, c, e), rel=rl) for d, (c, e, rl) in sorted(items.items(), key=lambda x: -x[1][0])[:limit]]
            elif r == 'path':
                if not to:
                    res[r] = {'error': '--to <노드> 가 필요해요'}
                    continue
                tid, tc = self.resolve_ref(to, repo)
                if not tid:
                    res[r] = {'error': 'not-found', 'candidates': [self.brief(c) for c in tc]}
                    continue
                p = Q.path(I, nid, tid)
                res[r] = ([{'from': self.brief(a), 'rel': rel, 'to': self.brief(b), 'evidence': mask(str(I.edge_ev.get((a, b, rel)) or '구조(포함 관계)'))[:160]} for a, rel, b in p]
                          if p else None)
            else:
                res[r] = {'error': f'알 수 없는 --rel: {r}'}
        out = {'ok': True, 'node': self.card(nid, 0), 'rels': res, 'snapshot': self.snapshot()}
        flat = [x['id'] for v in res.values() if isinstance(v, list) for x in v if isinstance(x, dict) and 'id' in x][:14]
        if flat:
            out['diagram'] = self.diagram([nid], hops=1, limit=20)
        return out

    # ------------------------------------------------------------ gaps
    def gaps(self, repo=None, cap=None, limit=20, show_all=False):
        G, I = self.G, self.I
        repos = [repo] if repo else sorted({n['repo'] for n in G.nodes.values() if n['kind'] == 'repo'})
        out = {}
        for rp in repos:
            if f'repo:{rp}' not in G.nodes:
                out[rp] = {'error': f'그 저장소는 아직 그래프가 없어요: {rp}'}
                continue
            g = Q.gaps(I, rp)
            nc, nt = g['req_without_code'], g['req_without_test']
            nf = g['files_without_spec']
            if cap:
                keep = lambda x: G.nodes[x].get('cap') == cap
                nc, nt = [x for x in nc if keep(x)], [x for x in nt if keep(x)]
                nf = []
            lim = None if show_all else limit
            out[rp] = {'requirements': g['requirements'] if not cap else sum(1 for x in I.ids if G.nodes[x]['kind'] == 'requirement' and G.nodes[x]['repo'] == rp and G.nodes[x].get('cap') == cap and G.nodes[x].get('status') == 'current'),
                       'req_without_code': {'count': len(nc), 'items': [self.brief(x) for x in nc[:lim]]},
                       'req_without_test': {'count': len(nt), 'items': [self.brief(x) for x in nt[:lim]]},
                       'files': g['files'],
                       'files_without_spec': {'count': len(nf), 'items': [self.brief(x) for x in nf[:lim]]},
                       'say': f"코드 근거를 찾지 못한 요구 {len(nc)}개 · 시험 근거를 찾지 못한 요구 {len(nt)}개 · 스펙 근거를 찾지 못한 코드 파일 {len(nf)}개 (후보예요 — 빠졌다는 뜻은 아니에요)"}
        return {'ok': True, 'gaps': out, 'snapshot': self.snapshot(),
                'note': '갭은 근거가 이어지지 않은 후보예요. 근거가 없다는 말이지 빠졌다는 단정이 아니에요.'}

    def status(self):
        return {'ok': True, 'tool': 'code-graph', 'version': __version__, 'home': str(home()), 'meta': self.meta, 'dense': self.I.dense_ok,
                'dense_error': self.I.dense_error, 'index_s': self.index_s, 'nodes': len(self.I.ids)}
