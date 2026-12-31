"""AI CTO 코드 그래프 도구: 훅 · 거절 · 빈 인자 · 결과 모양(그래프 명령줄은 대역)."""
import json
import stat

from voicefront import codegraph
from voicefront.tools import READ_TOOLS, TOOL_SPECS, FactoryTools, Session

from test_tools_guard import make


def test_specs_are_read_tools_without_path_args():
    for n in codegraph.NAMES:
        assert n in READ_TOOLS and n in TOOL_SPECS
        assert not {"path", "file", "dir", "filename"} & set(TOOL_SPECS[n]["properties"])


async def test_empty_args_do_not_call_the_graph(state, now):
    s, t = make(state, now)
    assert (await t.call("code_graph_find", {}))["ok"] is False
    assert (await t.call("code_graph_query", {}))["ok"] is False


async def test_remote_session_is_refused(state, now):
    from voicefront.tunnel import REMOTE_WHO
    s, t = make(state, now)
    assert t.allow_delegate is True   # 맡기기 설정은 켜진 채로 — 코드 그래프는 외부 세션이면 늘 거절
    for who in (REMOTE_WHO, REMOTE_WHO + ":읽기:현장"):   # 이름 붙은 현장 키도 외부 접속이다
        s.who = who
        r = await t.call("code_graph_find", {"query": "알림"})
        assert r["ok"] is False and "외부 접속" in r["say"]
    s.who = "access-key"


async def test_find_shapes_the_cli_answer(state, now, tmp_path, monkeypatch):
    fake = tmp_path / "code-graph"
    out = {"ok": True, "question": "q", "verdict": "candidates", "say": "후보", "snapshot": {"notes": "abc12345"},
           "candidates": [{"rank": 1, "id": "x", "kind": "function", "kind_ko": "함수", "repo": "notes", "name": "f", "where": "a.js:3", "links": [
               {"kind": "requirement", "name": "R", "rel": "spec", "confidence": 0.9, "evidence": "doc:L1"}]}]}
    fake.write_text("#!/usr/bin/env python3\nimport json\nprint(json.dumps(%r))\n" % out)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(codegraph, "LAUNCHER", fake)
    s, t = make(state, now)
    r = await t.call("code_graph_find", {"query": "f 어디"})
    assert r["ok"] and r["candidates"][0]["where"] == "a.js:3" and r["candidates"][0]["links"][0]["confidence"] == 0.9
    assert "| 1 |" in r["screen"]["md"] and r["snapshot"] == {"notes": "abc12345"}


async def test_no_graph_says_so(state, now, tmp_path, monkeypatch):
    fake = tmp_path / "code-graph"
    fake.write_text("#!/usr/bin/env python3\nimport json\nprint(json.dumps({'ok': False, 'error': 'no-graph', 'say': '아직 그래프가 없어요'}))\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(codegraph, "LAUNCHER", fake)
    s, t = make(state, now)
    r = await t.call("code_graph_find", {"query": "x"})
    assert r["ok"] is False and "아직 그래프가 없어요" in r["say"]
