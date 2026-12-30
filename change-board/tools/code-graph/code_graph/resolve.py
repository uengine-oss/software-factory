"""Multi-stage entity recognition: wide recall (identity · verbatim · BM25 · dense) → fusion → graph neighbourhood
→ context prior → (optional cross-encoder rerank) → judge (model picks or asks back)."""
import collections, time

DEFAULT_W = {'identity': 1.5, 'verbatim': 2.0, 'bm25': 1.0, 'dense': 1.0, 'graph': 0.15}
LINK_RELS = {'touches', 'mentions', 'changes_spec', 'verified_by', 'uses_table', 'defines_table', 'contains', 'references'}

def rrf(lists, weights, k=60):
    s = collections.Counter()
    for name, lst in lists.items():
        w = weights.get(name, 1.0)
        for r, (nid, _) in enumerate(lst):
            s[nid] += w / (k + r + 1)
    return s

class Resolver:
    def __init__(self, I, weights=None, channels=('identity', 'verbatim', 'bm25', 'dense', 'graph'), ctx_boost=0.6,
                 repo_boost=0.3, reranker=None, judge=None, n_cands=20):
        self.I = I
        self.w = dict(DEFAULT_W, **(weights or {}))
        self.channels = set(channels)
        self.ctx_boost, self.repo_boost = ctx_boost, repo_boost
        self.reranker, self.judge, self.n_cands = reranker, judge, n_cands

    def context_set(self, context):
        """Nodes near what the person has selected: the change, its files / requirements / tables, and their symbols."""
        I = self.I
        out = set()
        ch = (context or {}).get('change')
        if ch:
            repo, _, name = ch.partition('/')
            cid = f'chg:{repo}:{name}'
            if cid in I.G.nodes:
                out.add(cid)
                frontier = [cid]
                for hop in range(2):
                    nxt = []
                    for x in frontier:
                        for d, rel, conf in I.adj.get(x, ()):
                            if rel in LINK_RELS and d not in out and I.G.nodes[d]['kind'] != 'repo':
                                out.add(d); nxt.append(d)
                    frontier = nxt
        return out

    def fold(self, lst):
        """A scenario is shown as its requirement (the person talks about behaviour; the scenario is evidence under it)."""
        out, seen = [], set()
        for nid, sc in lst:
            n = self.I.G.nodes[nid]
            if n['kind'] == 'scenario':
                nid = f"req:{n['repo']}:{nid.split(':', 2)[2].rsplit('#', 1)[0]}"
                if nid not in self.I.G.nodes:
                    continue
            if nid not in seen:
                seen.add(nid); out.append((nid, sc))
        return out

    def recall(self, q, context=None):
        I = self.I
        T = {}
        lists = {}
        for name, fn in (('identity', I.identity), ('verbatim', I.verbatim), ('bm25', I.bm25), ('dense', I.dense)):
            if name in self.channels:
                t = time.time(); lists[name] = self.fold(fn(q)); T[name] = time.time() - t
        fused = rrf(lists, self.w)
        if 'graph' in self.channels:
            t = time.time()
            g = collections.Counter()
            for nid, sc in fused.most_common(10):
                nbrs = sorted(I.adj.get(nid, ()), key=lambda x: -x[2])[:30]
                for d, rel, conf in nbrs:
                    if rel in LINK_RELS and I.G.nodes[d]['kind'] != 'repo':
                        g[d] += sc * conf
            lists['graph'] = self.fold(g.most_common(30))
            fused = rrf(lists, self.w)
            T['graph'] = time.time() - t
        ctx = self.context_set(context)
        repo = (context or {}).get('repo') or ((context or {}).get('change') or '').partition('/')[0] or None
        if ctx or repo:
            for nid in list(fused):
                b = 1.0
                if nid in ctx:
                    b += self.ctx_boost
                if repo and I.G.nodes[nid].get('repo') == repo:
                    b += self.repo_boost
                fused[nid] *= b
        cands = fused.most_common(self.n_cands)
        return cands, lists, T

    def resolve(self, q, context=None):
        t0 = time.time()
        cands, lists, T = self.recall(q, context)
        if self.reranker:
            t = time.time(); cands = self.reranker.rerank(self.I, q, cands); T['rerank'] = time.time() - t
        T['recall_total'] = time.time() - t0
        decision = self.judge.decide(self.I, q, context, cands) if self.judge else None
        T['judge'] = (decision or {}).get('ms', 0) / 1000
        return {'cands': cands, 'lists': {k: [x[0] for x in v[:10]] for k, v in lists.items()}, 'decision': decision, 'T': T}

class CrossEncoderReranker:
    """bge-reranker-v2-m3 over the fused top candidates (local model, no network)."""
    def __init__(self, model='BAAI/bge-reranker-v2-m3', top=20, keep_rrf=0.3):
        from sentence_transformers import CrossEncoder
        import torch
        self.m = CrossEncoder(model, device='mps' if torch.backends.mps.is_available() else 'cpu', max_length=384)
        self.top, self.keep = top, keep_rrf
    def rerank(self, I, q, cands):
        head = cands[:self.top]
        docs = [f"{I.G.nodes[n]['kind']} {I.G.nodes[n]['name']} {I.G.nodes[n].get('path') or ''}\n{I.G.nodes[n]['doc'][:700]}" for n, _ in head]
        s = self.m.predict([(q, d) for d in docs], batch_size=16, show_progress_bar=False)
        mx = max(x for _, x in head) or 1
        mixed = [(n, float(sc) + self.keep * (r / mx)) for (n, r), sc in zip(head, s)]
        mixed.sort(key=lambda x: -x[1])
        return mixed + cands[self.top:]
