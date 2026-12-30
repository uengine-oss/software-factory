import os, shutil, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture_repo import make_alpha, make_beta   # noqa: E402

try:
    import graphify   # noqa: F401
    HAVE_GRAPHIFY = True
except ImportError:
    HAVE_GRAPHIFY = False

needs_graphify = pytest.mark.skipif(not HAVE_GRAPHIFY, reason='graphifyy is not installed (python install.py)')

def fake_embedder(texts):
    """A deterministic stand-in for the embedding model: a hashed bag of character trigrams (no model download in tests)."""
    import numpy as np, hashlib
    out = np.zeros((len(texts), 256), dtype=np.float32)
    for i, t in enumerate(texts):
        t = (t or '').lower()
        for j in range(len(t) - 2):
            out[i, int(hashlib.md5(t[j:j + 3].encode()).hexdigest(), 16) % 256] += 1
    n = np.linalg.norm(out, axis=1, keepdims=True)
    return out / np.maximum(n, 1e-9)

@pytest.fixture(scope='session')
def repos_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp('repos')
    make_alpha(d / 'alpha')
    make_beta(d / 'beta')
    return d

@pytest.fixture(scope='session')
def home_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp('cghome')
    os.environ['CODE_GRAPH_HOME'] = str(d)
    return d

@pytest.fixture(scope='session')
def built(repos_dir, home_dir):
    """Build the graph of the two fixture repos once (real git archive + real Graphify)."""
    if not HAVE_GRAPHIFY:
        pytest.skip('graphifyy is not installed')
    from code_graph import pipeline, repos
    rs = [repos.adhoc(repos_dir / 'alpha', 'alpha'), repos.adhoc(repos_dir / 'beta', 'beta')]
    res = pipeline.run(rs, embed=False, log=lambda *a: None)
    assert res['ok'] and res['changed'], res
    return res

@pytest.fixture(scope='session')
def engine(built):
    from code_graph.engine import Engine
    return Engine.load(dense=True, embedder=fake_embedder)
