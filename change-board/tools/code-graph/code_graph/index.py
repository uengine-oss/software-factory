"""Recall indexes over the graph: identity (exact names/paths), verbatim lines, BM25 (code + Hangul bigrams), dense (bge-m3).

The dense channel is optional: without sentence-transformers (or without the model on disk) the index runs on the three
lexical channels and says so (`Index.dense_ok`), so the CLI and the tests keep working on a machine that has no model."""
import collections, hashlib, math, os, time
import numpy as np

from .text import tokens, ident_spans, line_key

ENTITY_KINDS = {'file', 'test', 'function', 'method', 'class', 'table', 'capability', 'requirement', 'scenario', 'change'}

class Index:
    def __init__(self, G, emb_cache='work/emb', model_name='BAAI/bge-m3', dense=True, log=print, embedder=None):
        self.G = G
        self.ids = [nid for nid, n in G.nodes.items() if n['kind'] in ENTITY_KINDS]
        self.pos = {nid: i for i, nid in enumerate(self.ids)}
        self.log = log
        t = time.time(); self._build_identity(); self.t_identity = time.time() - t
        t = time.time(); self._build_lines(); self.t_lines = time.time() - t
        t = time.time(); self._build_bm25(); self.t_bm25 = time.time() - t
        self.model = None
        self.E = None
        self.embedder = embedder        # tests: a callable list[str] -> ndarray (normalised), replaces the real model
        self.dense_ok = False
        self.dense_error = None
        if dense:
            t = time.time()
            try:
                self._build_dense(emb_cache, model_name)
                self.dense_ok = True
            except Exception as e:      # no sentence-transformers / no model on disk: lexical channels only
                self.E = None
                self.dense_error = f'{type(e).__name__}: {str(e)[:160]}'
                log(f'[dense] off — {self.dense_error}')
            self.t_dense = time.time() - t
        self._build_adj()

    # ---- identity: exact symbol names, file paths and path suffixes, table / change / capability names
    def _build_identity(self):
        self.ident = collections.defaultdict(set)
        for nid in self.ids:
            n = self.G.nodes[nid]
            k = n['kind']
            if k in ('function', 'method', 'class', 'table', 'change', 'capability'):
                self.ident[n['name'].lower()].add(nid)
            if k in ('file', 'test'):
                p = n['path'].lower()
                parts = p.split('/')
                for j in range(1, len(parts) + 1):
                    self.ident['/'.join(parts[-j:])].add(nid)
                base = parts[-1]
                if '.' in base:
                    self.ident[base.rsplit('.', 1)[0]].add(nid)   # file stem: 'agenda' for agenda.js

    def identity(self, q, k=50):
        scores = collections.Counter()
        for s in ident_spans(q):
            hits = self.ident.get(s.lower())
            if not hits or len(s) < 3:
                continue
            w = 1.0 / math.log2(1 + len(hits)) * min(1.0, len(s) / 6)
            for nid in hits:
                scores[nid] += w
        return scores.most_common(k)

    # ---- verbatim: a pasted line that occurs in exactly a few places points at its enclosing symbol
    def _build_lines(self):
        self.lines = collections.defaultdict(list)
        for (repo, path), lines in self.G.lines.items():
            for i, line in enumerate(lines, 1):
                key = line_key(line)
                if key:
                    self.lines[key].append((repo, path, i))
        common = [k for k, v in self.lines.items() if len(v) > 12]
        for k in common:
            del self.lines[k]

    def verbatim(self, q, k=30):
        scores = collections.Counter()
        for line in q.split('\n'):
            key = line_key(line)
            hits = self.lines.get(key) if key else None
            if not hits:
                continue
            w = 1.0 / len(hits)
            for repo, path, i in hits:
                sid = self.G.enclosing(repo, path, i)
                if sid:
                    scores[sid] += w
                fid = f'file:{repo}:{path}'
                if fid in self.pos:
                    scores[fid] += w * 0.5
        return scores.most_common(k)

    # ---- BM25 over node documents
    def _build_bm25(self, k1=1.2, b=0.75):
        post = collections.defaultdict(list)
        dl = np.zeros(len(self.ids), dtype=np.float32)
        for i, nid in enumerate(self.ids):
            n = self.G.nodes[nid]
            toks = tokens(f"{n['name']} {n.get('path') or ''} {n.get('title') or ''} {n['doc']}")
            dl[i] = len(toks)
            for t, c in collections.Counter(toks).items():
                post[t].append((i, c))
        N = len(self.ids)
        self.avgdl = float(dl.mean()) or 1.0
        self.dl = dl
        self.post = {}
        for t, lst in post.items():
            idx = np.fromiter((x[0] for x in lst), dtype=np.int32, count=len(lst))
            tf = np.fromiter((x[1] for x in lst), dtype=np.float32, count=len(lst))
            idf = math.log(1 + (N - len(lst) + 0.5) / (len(lst) + 0.5))
            self.post[t] = (idx, idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl[idx] / self.avgdl)))

    def bm25(self, q, k=50):
        s = np.zeros(len(self.ids), dtype=np.float32)
        for t in set(tokens(q)):
            p = self.post.get(t)
            if p is not None:
                s[p[0]] += p[1]
        top = np.argpartition(-s, min(k, len(s) - 1))[:k]
        top = top[np.argsort(-s[top])]
        return [(self.ids[i], float(s[i])) for i in top if s[i] > 0]

    # ---- dense: bge-m3 (multilingual; Korean questions against code and Korean specs)
    def _encode(self, texts, batch_size=32):
        if self.embedder is not None:
            return np.asarray(self.embedder(texts), dtype=np.float32)
        m = self._load_model(self.model_name)
        return m.encode(texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True)

    def _load_model(self, model_name):
        if self.model is None:
            from sentence_transformers import SentenceTransformer
            import torch
            dev = 'mps' if torch.backends.mps.is_available() else 'cpu'
            try:       # the model is normally on disk already: no network round trip (and no failure offline)
                self.model = SentenceTransformer(model_name, device=dev, local_files_only=True)
            except Exception:
                self.model = SentenceTransformer(model_name, device=dev)
            self.model.max_seq_length = 256
        return self.model

    def _build_dense(self, cache_dir, model_name):
        self.model_name = model_name
        os.makedirs(cache_dir, exist_ok=True)
        docs = []
        for nid in self.ids:
            n = self.G.nodes[nid]
            docs.append(f"{n['name']} · {n.get('path') or ''}\n{n.get('title') or ''}\n{n['doc']}"[:1200])
        keys = [hashlib.blake2b(d.encode(), digest_size=10).hexdigest() for d in docs]
        cache_f = os.path.join(cache_dir, ('bge-m3' if self.embedder is None else 'custom') + '.npz')
        cache = {}
        if os.path.exists(cache_f):
            z = np.load(cache_f)
            cache = dict(zip(z['keys'].tolist(), z['vecs']))
        todo = [i for i, k in enumerate(keys) if k not in cache]
        if todo:
            self.log(f'[dense] embedding {len(todo)} new documents (cached {len(keys) - len(todo)})')
            t = time.time()
            # longest first keeps batches tight
            order = sorted(todo, key=lambda i: -len(docs[i]))
            vecs = self._encode([docs[i] for i in order])
            for i, v in zip(order, vecs):
                cache[keys[i]] = v.astype(np.float16)
            self.log(f'[dense] {len(todo)} docs in {time.time() - t:.0f}s')
            ks = list(cache.keys())
            tmp = cache_f + '.tmp.npz'
            np.savez(tmp, keys=np.array(ks), vecs=np.stack([cache[k] for k in ks]))
            os.replace(tmp, cache_f)
        self.E = np.stack([cache[k] for k in keys]).astype(np.float32)
        self.model_name = model_name

    def dense(self, q, k=50):
        if self.E is None:
            return []
        v = self._encode([q])[0].astype(np.float32)
        s = self.E @ v
        top = np.argpartition(-s, min(k, len(s) - 1))[:k]
        top = top[np.argsort(-s[top])]
        return [(self.ids[i], float(s[i])) for i in top]

    # ---- adjacency for graph neighbourhood / context (link edges carry confidence)
    def _build_adj(self):
        self.adj = collections.defaultdict(list)
        self.dep_out = collections.defaultdict(list)    # code dependencies (calls / imports / inherits), kept out of `adj` (recall)
        self.dep_in = collections.defaultdict(list)
        self.edge_ev = {}                                # (a, b, rel) -> evidence, both directions
        for s, d, rel, conf, ev in self.G.edges:
            if rel in ('calls', 'imports', 'inherits'):
                self.dep_out[s].append((d, rel, conf))
                self.dep_in[d].append((s, rel, conf))
            if rel in ('calls', 'imports'):
                continue
            self.adj[s].append((d, rel, conf))
            self.adj[d].append((s, rel, conf))
            self.edge_ev[(s, d, rel)] = ev
            self.edge_ev[(d, s, rel)] = ev
