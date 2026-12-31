"""대화 맥락(12-19 범위 넓힘) — 칸반에서 고른 change 로 대화를 한정: API · 기록 · 이어받기 · 도구의 빈 key · 작업 채팅 줄 · 엔진 알림.

fake 엔진(대본 = 시험이 정한 모델의 판단)과 합성 장부만 쓴다. 뜻 판단 규칙 없음 — 앞단은 빈 key 만 맥락 key 로 채운다.
"""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from fixtures.board_fixture import augment
from voicefront.app import Front, create_app
from voicefront.convctx import CTX_MARK, note_text, summary_line
from voicefront.history import ConversationLog, ConversationStore

SCRIPT = {
    "설계 보여 줘": {"call": "change_doc", "args": {"doc": "design"}},
    "자세히 띄워 줘": {"call": "show_board", "args": {"view": "detail"}},
    "다른 거 상태": {"call": "change_detail", "args": {"key": "notes/login-fix"}},
    "이거 담당자한테 물어봐 줘": {"call": "ask_orchestrator", "args": {"question": "이 change 지금 누가 보고 있나요?", "heard": "$heard"}},
    "이거 영상 다시 찍어": {"call": "readback", "args": {"text": "영상 다시 찍기", "heard": "$heard"}},
    "응": {"call": "delegate", "args": {"token": "$last_token"}},
}


@pytest.fixture
def ctx_cfg(cfg, state, tmp_path):
    augment(state)
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    return cfg


def test_note_and_summary_text():
    on = note_text({"key": "board/voice-front-phase1", "title": "음성 1단계", "stage": "구현 중"})
    assert on.startswith(CTX_MARK) and "board/voice-front-phase1" in on and "답하지 않는다" in on
    assert "「해제」" in note_text(None) and "전체" in note_text(None) and "(전체)" not in note_text(None) and summary_line(None) == ""
    assert "board/voice-front-phase1" in summary_line({"key": "board/voice-front-phase1", "title": "x"})


def test_context_title_is_masked(ctx_cfg, state):
    from voicefront.board import Board
    from voicefront.convctx import find_change

    p = state / "snapshot.json"
    snap = json.loads(p.read_text())
    for c in snap["changes"]:
        if c["key"] == "board/voice-front-phase1":
            c["title"] = "키 sk-proj-abcdefghijklmnopqrstuvwx1234 · someone@example.com 제목"
    p.write_text(json.dumps(snap, ensure_ascii=False))
    ctx, _ = find_change(Board(state, repos_file=ctx_cfg.repos_file), "voice-front-phase1")
    blob = json.dumps(ctx, ensure_ascii=False) + note_text(ctx) + summary_line(ctx)
    assert "sk-proj-abcdefghijklmnop" not in blob and "someone@example.com" not in blob


def test_context_api_without_session(ctx_cfg):
    front = Front(ctx_cfg)
    client = TestClient(create_app(front))
    h = {"X-Voice-Key": "k-test"}
    assert client.post("/api/context", json={"key": "voice-front-phase1"}).status_code == 401
    r = client.post("/api/context", json={"key": "voice-front-phase1"}, headers=h).json()
    assert r == {"ok": True, "key": "board/voice-front-phase1", "title": "공장 실시간 음성 1단계 — voice-front", "stage": "구현 중"}
    assert client.get("/api/context", headers=h).json()["key"] == "board/voice-front-phase1"
    items = [it for it in front.history.load("access-key") if it["type"] == "context"]
    assert items[-1]["key"] == "board/voice-front-phase1"  # 기록에 남음(다음 연결이 이어받음)
    assert client.post("/api/context", json={"key": "없는-change"}, headers=h).status_code == 404
    assert client.post("/api/context", json={"key": "notes"}, headers=h).status_code == 404  # 여럿이 맞으면 받지 않음
    assert client.post("/api/context", json={"key": None}, headers=h).json() == {"ok": True, "key": None, "title": None, "stage": None}
    assert client.get("/api/context", headers=h).json()["key"] is None


async def started(cfg, **kw):
    from voicefront.front import VoiceRuntime

    rt = VoiceRuntime(cfg, "me@example.invalid", **kw)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        sent.append(data)
        rt.history.record(data)

    rt.emit = capture
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt, sent


async def wait_for(cond, timeout=10.0):
    t = 0.0
    while not cond() and t < timeout:
        await asyncio.sleep(0.05)
        t += 0.05
    return cond()


def result(rt, name):
    return [r["result"] for r in rt.tool_results if r["name"] == name][-1]


async def test_context_scopes_tools_and_orchestrator_lines(ctx_cfg, tmp_path):
    store = ConversationStore(tmp_path / "hist", 12)
    rt, sent = await started(ctx_cfg, history=ConversationLog(store, "me@example.invalid"))
    try:
        await asyncio.sleep(0.6)  # 첫 문맥(kickoff)이 다 돈 뒤 — 같은 문맥 객체를 늦게 읽으면 fake 가 그 끝 줄에 답함(시험 틀의 경합)
        await rt.convctx.set({"key": "board/voice-front-phase1", "title": "음성 1단계", "stage": "구현 중"})
        assert sent[-1] == {"type": "context", "key": "board/voice-front-phase1", "title": "음성 1단계", "stage": "구현 중"}
        await asyncio.sleep(0.3)
        # 엔진 알림은 문맥에만(응답 없음 · 사람 말로 세지 않음)
        msgs = [m for m in rt.context.get_messages() if isinstance(m, dict) and m.get("role") == "system" and str(m.get("content", "")).startswith(CTX_MARK)]
        assert len(msgs) == 1 and not any(CTX_MARK in u["text"] for u in rt.user_lines) and not rt.bot_lines
        # key 가 빈 도구 → 맥락 key
        await rt.user_says("설계 보여 줘")
        assert await wait_for(lambda: any(r["name"] == "change_doc" for r in rt.tool_results))
        assert result(rt, "change_doc")["key"] == "board/voice-front-phase1"
        await rt.user_says("자세히 띄워 줘")
        assert await wait_for(lambda: any(m["type"] == "board" for m in sent))
        assert [m for m in sent if m["type"] == "board"][-1]["view"] == "detail" and "voice-front-phase1" in [m for m in sent if m["type"] == "board"][-1]["src"]
        # 다른 change 를 말하면 그것(막지 않음)
        await rt.user_says("다른 거 상태")
        assert await wait_for(lambda: any(r["name"] == "change_detail" for r in rt.tool_results))
        assert result(rt, "change_detail")["key"] == "notes/login-fix"
        # 작업 채팅 줄(묻기 · 맡기기)에 맥락
        await rt.user_says("이거 담당자한테 물어봐 줘")
        assert await wait_for(lambda: any(r["name"] == "ask_orchestrator" for r in rt.tool_results))
        await rt.user_says("이거 영상 다시 찍어")
        assert await wait_for(lambda: any(r["name"] == "readback" for r in rt.tool_results))
        await rt.user_says("응")
        assert await wait_for(lambda: any(r["name"] == "delegate" for r in rt.tool_results))
        assert result(rt, "delegate")["ok"]
        rows = [json.loads(x) for x in ctx_cfg.voice_inbox.read_text().splitlines()]
        assert [r["text"] for r in rows] == ["[맥락 board/voice-front-phase1] 이 change 지금 누가 보고 있나요?", "[맥락 board/voice-front-phase1] 영상 다시 찍기"]
        assert rows[0]["kind"] == "question" and rows[1].get("kind", "") != "question"
        assert "board/voice-front-phase1" in rt.renewal_summary()  # 세션 잇기 요약에도
        # 해제(공장 전체로)
        await rt.convctx.set(None)
        assert sent[-1]["key"] is None and rt.convctx.current is None and "voice-front-phase1" not in rt.renewal_summary()
        await rt.convctx.set({"key": "notes/login-fix", "title": "로그인", "stage": "검수 대기"})
    finally:
        await rt.stop()
    # 다시 연결 — 기록의 마지막 맥락을 이어받음
    rt2, _ = await started(ctx_cfg, history=ConversationLog(store, "me@example.invalid"))
    try:
        assert rt2.convctx.current["key"] == "notes/login-fix"
        assert "notes/login-fix" in rt2.renewal_summary()
        await rt2.reset_conversation()  # 「이 대화 지우기」
        assert rt2.convctx.current is None
    finally:
        await rt2.stop()


def test_same_token_keeps_first_context(tmp_path):
    """같은 되읽기 표 · 같은 분 질문은 맥락이 그 사이 바뀌어도 처음 붙인 맥락 그대로 — 줄 하나(같은 표 한 줄 약속)."""
    from types import SimpleNamespace

    from voicefront.convctx import _ContextInbox
    from voicefront.inbox import VoiceInbox

    ctx = SimpleNamespace(current={"key": "notes/a"})
    box = _ContextInbox(VoiceInbox(tmp_path / "vi.jsonl"), ctx)
    r1, new1 = box.append(who="w", text="영상 다시 찍기", heard="h", nonce="rb-1")
    ctx.current = {"key": "notes/b"}
    r2, new2 = box.append(who="w", text="영상 다시 찍기", heard="h", nonce="rb-1")
    assert new1 and not new2 and r1["id"] == r2["id"] and r2["text"] == "[맥락 notes/a] 영상 다시 찍기"
    r3, _ = box.append(who="w", text="다른 일", heard="h", nonce="rb-2")
    assert r3["text"] == "[맥락 notes/b] 다른 일"
    ctx.current = None
    r4, _ = box.append(who="w", text="맥락 없는 일", heard="h", nonce="rb-3")
    assert r4["text"] == "맥락 없는 일"
    # 같은 분(같은 nonce)의 질문: 같은 질문은 처음 맥락 · 맥락을 바꾼 뒤의 다른 질문은 그때의 맥락(spec-check 12-20 B4-1)
    ctx.current = {"key": "notes/a"}
    q1, _ = box.append(who="w", text="누가 보나요?", heard="h", nonce="q:202612200001", kind="question")
    ctx.current = {"key": "notes/b"}
    q2, new2 = box.append(who="w", text="누가 보나요?", heard="h", nonce="q:202612200001", kind="question")
    q3, _ = box.append(who="w", text="언제 끝나요?", heard="h", nonce="q:202612200001", kind="question")
    assert q2["id"] == q1["id"] and not new2 and q1["text"].startswith("[맥락 notes/a]") and q3["text"] == "[맥락 notes/b] 언제 끝나요?"


def test_board_vocabulary_matches_dashboard_and_collector():
    """단계 · 유형 · 처리 현황 칸 낱말을 대시보드 · 수집기에서 옮겨 왔다(두 렌더러) — 한쪽이 바뀌면 여기서 걸린다(spec-check B1-3 · A5-1)."""
    import re
    from pathlib import Path

    from voicefront import boardspec as bs
    from voicefront import collector_path  # noqa: F401
    from changeboard import people, throughput

    repo = Path(__file__).resolve().parents[2]
    dash = (repo / "dashboard" / "app.js").read_text(encoding="utf-8")
    block = dash[dash.index("const STAGES = ["): dash.index("const STAGE_BY")]
    assert tuple(re.findall(r"\{ name: '([^']+)'", block)) == bs.STAGES
    dtypes = re.search(r"const TYPES = \[([^\]]+)\]", dash).group(1)
    assert set(re.findall(r"'([^']+)'", dtypes)) == set(bs.TYPES) == set(people.TYPES)
    assert tuple(throughput.KINDS) == bs.TP_KINDS
    web = (repo / "voice" / "web" / "boardview.js").read_text(encoding="utf-8")
    cls = web[web.index("export const STAGE_CLS = {"): web.index("const VIEW_KO = ")]
    assert tuple(re.findall(r'"([^"]+)": "', cls)) == bs.STAGES
    views = re.search(r"const VIEW_KO = \{([^}]+)\}", web).group(1)
    assert set(re.findall(r'(\w+): "', views)) == set(bs.VIEWS)  # 무대가 여는 보기 = 엔진이 고를 수 있는 보기
