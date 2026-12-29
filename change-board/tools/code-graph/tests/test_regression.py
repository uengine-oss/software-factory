"""The spike's 34 evaluation cases against the merged implementation (recall only — no model, no network).

Needs the spike's frozen snapshots (CG_SPIKE_WORK, default ~/work/spikes/code-spec-graph/work) and the bge-m3
model on disk; otherwise it is skipped (CI). The model judge is opt-in: `bash eval/run_llm.sh`.
"""
import subprocess, sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent

def _have_snapshots():
    sys.path.insert(0, str(TOOL))
    from eval.run import spike_work
    w = spike_work()
    return all((w / 'src' / k).is_dir() and (w / 'gfy' / k / 'graphify-out' / 'graph.json').is_file() for k in ('board', 'notes'))

def _have_model():
    try:
        from huggingface_hub import try_to_load_from_cache
        return isinstance(try_to_load_from_cache('BAAI/bge-m3', 'config.json'), str)
    except Exception:
        return False

@pytest.mark.skipif(not _have_snapshots(), reason='the spike snapshots are not on this machine')
@pytest.mark.skipif(not _have_model(), reason='bge-m3 is not on disk')
def test_recall_matches_the_spike(tmp_path):
    r = subprocess.run([sys.executable, '-m', 'eval.run', '--pinned', '--check', '--out', str(tmp_path)],
                       cwd=str(TOOL), capture_output=True, text=True, timeout=1200, env={**{k: v for k, v in __import__('os').environ.items() if k != 'CODE_GRAPH_HOME'}, 'HF_HUB_OFFLINE': '1'})
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    assert 'OK: recall matches the spike baseline' in r.stdout

def test_case_file_is_the_spikes_34_cases():
    import json
    cases = [json.loads(l) for l in (TOOL / 'eval' / 'cases.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    assert len(cases) == 34 and {c['split'] for c in cases} == {'dev', 'heldout'}
