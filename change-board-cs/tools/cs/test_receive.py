from pathlib import Path
import importlib.util
spec=importlib.util.spec_from_file_location("cs_receive",Path(__file__).with_name("receive.py"))
r=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
def test_delivery(tmp_path):
    d=tmp_path
    r.state=Path(d)
    r.base=r.state/"codex-poll"
    r.base.mkdir()
    seen=[]
    for v in (True,False):
        f=r.state/('voice-inbox.jsonl' if v else 'inbox.jsonl')
        c=r.state/('.orchestrator-voice-seen' if v else '.orchestrator-seen')
        c.write_text('1')
        f.write_bytes(b'{}\n{}\n{')
        try:r.pending(v,lambda *a:(_ for _ in ()).throw(RuntimeError()))
        except RuntimeError:pass
        assert c.read_text()=='1'
        for i in range(2):r.pending(v,lambda msg,key:seen.append(key))
        assert c.read_text()=='1' and r.position(v).read_text().strip()=='2'
    assert seen==['voice-2~2','2~2']
    (r.state/"voice").mkdir()
    (r.state/"voice/say-sent.jsonl").write_text('{"ref":"V-1"}\n')
    (r.state/"voice-inbox.jsonl").write_text('{}\n{}\n{"id":"V-1"}\n{"id":"V-2"}\n')
    r.pending(True,lambda msg,key:seen.append(key))
    assert seen==['voice-2~2','2~2','voice-4~4']
    print('OK independent, partial rows, retry, once')


def test_existing_inbox_without_checkpoint(tmp_path):
    r.state=tmp_path
    r.base=tmp_path/'poll'
    r.base.mkdir()
    (tmp_path/'inbox.jsonl').write_text('{}\n')
    try:
        r.position(False)
    except RuntimeError:
        assert not (r.base/'board.seen').exists()
    else:
        raise AssertionError("must not replay unknown history")
    assert r.position(True).read_text().strip()=='0'


def test_dedicated_thread_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(r, 'base', tmp_path)
    monkeypatch.setattr(r, 'target', tmp_path / 'inbox-thread')
    calls = []
    tid = str(r.uuid.uuid4())

    def call(method, params):
        calls.append(method)
        if method != 'thread/start':
            assert params['threadId'] == tid
        return {'thread': {'id': tid, 'cwd': str(r.root), 'status': {'type': 'notLoaded'}}}

    assert r.prepare(call) == tid
    assert r.prepare(call) == tid
    assert calls.count('thread/start') == 1
    assert calls.count('thread/resume') == 2
