"""그림 무대 「크게 보기」(V-1219-11) — 말로 켜고 끄기(엔진 도구 stage_view)와 끊긴 설명 잇기.

- 뜻(「크게 보여 줘」 · 「확대해서 보여 줘」 · 「원래대로」)은 엔진이 판단해 stage_view(mode) 를 부른다 — 앞단은 낱말로 가르지 않는다.
  fake 엔진은 대본(= 시험이 정한 모델의 판단)으로 부른다.
- 앞단은 화면에 stage-view(mode · 무대에 둘 그림 원문)를 보내고(화면은 창 가득 — Fullscreen API 는 사람의 누름에서만),
  그림 설명이 이 말로 막 끊겼으면 같은 계획 번호로 끊긴 단계부터 잇는다(엔진은 그 도구 결과에 답하지 않고 — 화면이 바뀐 것이 대답 —
  앞단이 그 결과가 엔진 뒤를 지난 뒤 끊긴 단계를 넣는다).
- 화면 쪽(단추 · 전체 화면 · Esc · 틀 · 배율)은 화면 시험 tests/e2e/stage_big_flow.py.
"""
import asyncio
import json

import pytest

from voicefront.diagram import last_stage_diagram
from voicefront.engines import tools_schema
from voicefront.explain import RESUME_GRACE, RESUME_WINDOW, Explainer
from voicefront.front import VoiceRuntime
from voicefront.history import ConversationLog, ConversationStore
from voicefront.prompts import FRONT_INSTRUCTIONS, STEP_MARK
from voicefront.tools import STAGE_MODES, STAGE_TOOLS, TOOL_SPECS, FactoryTools, Session

from test_stage_explain import MD, FLOW, StubRT, started, wait_for

SCRIPT = {
    "구조 그림으로 설명해 줘": {
        "call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "구조"},
        "then": {"call": "explain_diagram", "args": {"title": "음성 앞단 구조", "steps": [
            {"say": "PWA 가 웹RTC 로 음성 앞단에 붙어요.", "focus": ["PWA", "GW", "PWA-->GW"]},
            {"say": "앞단은 오픈AI 리얼타임과 말을 주고받아요.", "focus": ["GW", "ENG", "GW-->ENG"]},
            {"say": "공장 도구가 보드 장부를 읽어요.", "focus": ["TOOLS", "BOARD"]},
        ]}},
    },
    "크게 보여 줘": {"call": "stage_view", "args": {"mode": "full"}},
    "원래대로 보여 줘": {"call": "stage_view", "args": {"mode": "normal"}},
    "크게 보여 주고 설명은 그만해": {"call": "stage_view", "args": {"mode": "full", "resume": False}},
    "(시험) 모르는 보기": {"call": "stage_view", "args": {"mode": "huge"}},
}


@pytest.fixture
def view_cfg(cfg, tmp_path):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    cfg.fake_cps = 60.0
    return cfg


def results(rt, name):
    return [r["result"] for r in rt.tool_results if r["name"] == name]


# ---- 도구 설명 · 지시문 ------------------------------------------------------------------------
def test_stage_view_tool_spec_and_instructions():
    spec = TOOL_SPECS["stage_view"]
    assert spec["required"] == ["mode"] and spec["properties"]["mode"]["enum"] == list(STAGE_MODES) == ["full", "normal"]
    assert spec["properties"]["resume"]["type"] == "boolean"
    assert STAGE_TOOLS == ("stage_view",) and "stage_view" in [t.name for t in tools_schema().standard_tools]
    # 뜻은 엔진이 판단 — 지시문 · 도구 설명에 말의 보기와 할 일(낱말 목록으로 가르는 코드 없음)
    assert "stage_view(mode=full)" in FRONT_INSTRUCTIONS and "stage_view(mode=normal)" in FRONT_INSTRUCTIONS
    assert "확대해서" in spec["description"] and "원래대로" in spec["description"] and "resume=false" in spec["description"]


async def test_stage_view_needs_the_voice_screen(state, repos_file):
    from voicefront.board import Board
    from voicefront.inbox import VoiceInbox

    tools = FactoryTools(Board(state, repos_file=repos_file), VoiceInbox(state / "voice-inbox.jsonl"), Session("mcp:x"))
    r = await tools.call("stage_view", {"mode": "full"})
    assert r["ok"] is False and "음성 화면에서만" in r["say"]  # stdio MCP · 화면 없는 세션


# ---- 실제 Pipecat 파이프라인(fake 엔진) -------------------------------------------------------------
async def test_stage_view_full_and_normal_after_explanation(view_cfg):
    rt, sent = await started(view_cfg)
    try:
        await rt.user_says("크게 보여 줘")  # 그림이 아직 없음
        assert await wait_for(lambda: results(rt, "stage_view"), 8)
        [no] = results(rt, "stage_view")
        assert no["ok"] is False and "그림이 아직 화면에 없어요" in no["say"]
        assert not [m for m in sent if m["type"] == "stage-view"]
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: rt.explainer.history, 20)
        await rt.user_says("크게 보여 줘")
        assert await wait_for(lambda: len(results(rt, "stage_view")) == 2, 8)
        ok = results(rt, "stage_view")[1]
        assert ok["ok"] and ok["mode"] == "full" and ok["resumed"] is False and ok["say"] == "크게 띄웠어요."
        [ev] = [m for m in sent if m["type"] == "stage-view"]
        assert ev["mode"] == "full" and ev["src"].startswith("flowchart LR") and "PWA" in ev["src"]
        assert await wait_for(lambda: rt.bot_lines and rt.bot_lines[-1]["text"] == "크게 띄웠어요.", 5)
        await rt.user_says("원래대로 보여 줘")
        assert await wait_for(lambda: len([m for m in sent if m["type"] == "stage-view"]) == 2, 8)
        assert [m["mode"] for m in sent if m["type"] == "stage-view"] == ["full", "normal"]
        assert await wait_for(lambda: rt.bot_lines[-1]["text"] == "원래 크기로 돌렸어요.", 5)
        # 끝난 설명은 잇지 않음(새 계획 없음)
        assert len([m for m in sent if m["type"] == "plan"]) == 1
        await rt.user_says("(시험) 모르는 보기")
        assert await wait_for(lambda: len(results(rt, "stage_view")) == 4, 8)
        assert results(rt, "stage_view")[3]["ok"] is False and len([m for m in sent if m["type"] == "stage-view"]) == 2
        log = [json.loads(x) for f in (view_cfg.voice_dir / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        assert [(r["mode"], r["ok"]) for r in log if r["kind"] == "stage-view"] == [
            ("full", False), ("full", True), ("normal", True), (None, False)]
    finally:
        await rt.stop()


async def test_big_view_by_voice_resumes_the_interrupted_explanation(view_cfg):
    """설명 2단계 중에 「크게 보여 줘」 — 사람 말이 설명을 끊고(focus-end interrupted), 엔진이 stage_view(full) 을 부르면
    화면은 크게 보기로 바뀌고 같은 계획 번호로 끊긴 단계부터 다시 강조된다. 「원래대로」도 같다."""
    view_cfg.fake_cps = 4.0  # 한 단계가 몇 초 — 그 사이에 말함
    rt, sent = await started(view_cfg)
    try:
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: any(m["type"] == "focus" and m["step"] == 1 for m in sent), 20)
        await rt.user_says("크게 보여 줘")
        assert await wait_for(lambda: len([m for m in sent if m["type"] == "plan"]) == 2, 15)
        first, again = [m for m in sent if m["type"] == "plan"]
        assert again["id"] == first["id"] and again["resume"] is True and again["start"] == 1 and first["start"] == 0
        assert again["steps"] == first["steps"] and again["src"] == first["src"]
        [r] = results(rt, "stage_view")
        assert r["ok"] and r["resumed"] is True and r["plan"] == first["id"] and "say" not in r  # 엔진은 답하지 않음(run_llm 끔)
        ends = [m for m in sent if m["type"] == "focus-end"]
        assert ends[0]["reason"] == "interrupted"
        view = [m for m in sent if m["type"] == "stage-view"][0]
        # 차례: 끊김 → 무대 크게 → 이은 계획 → 끊긴 단계(2단계)의 말
        assert sent.index(ends[0]) < sent.index(view) < sent.index(again)
        assert await wait_for(lambda: len(rt.bot_lines) >= 3, 8)
        said = [b["text"] for b in rt.bot_lines]
        assert said[:3] == ["PWA 가 웹RTC 로 음성 앞단에 붙어요.", "앞단은 오픈AI 리얼타임과 말을 주고받아요.", "앞단은 오픈AI 리얼타임과 말을 주고받아요."]
        assert not any("띄웠어요" in t or "돌렸어요" in t for t in said)
        # 「원래대로」 — 다시 끊고 잇는다(끊긴 단계부터). 같은 계획 · 단계의 focus 알림은 내용이 같으므로 자리(차례 번호)로 센다
        def after(i, typ):
            return [(j, m) for j, m in enumerate(sent) if j > i and m["type"] == typ]

        i_again = max(j for j, m in enumerate(sent) if m["type"] == "plan")
        assert await wait_for(lambda: any(m["step"] == 1 for _, m in after(i_again, "focus")), 15)
        await rt.user_says("원래대로 보여 줘")
        assert await wait_for(lambda: len([m for m in sent if m["type"] == "plan"]) == 3, 15)
        i_third = max(j for j, m in enumerate(sent) if m["type"] == "plan")
        third = sent[i_third]
        assert third["id"] == first["id"] and third["start"] >= 1
        assert await wait_for(lambda: any(m["reason"] == "done" for _, m in after(i_third, "focus-end")), 30)
        assert [m["step"] for _, m in after(i_third, "focus")] == list(range(third["start"], 3))
        h = rt.explainer.history
        assert [x["reason"] for x in h] == ["interrupted", "interrupted", "done"]
        assert h[1]["resume_from"] == 1 and h[2]["resume_from"] == third["start"]
        assert h[2]["mismatch"] == 0 and h[2]["stray"] == 0
        assert [r["status"] for r in h[2]["rows"]][: third["start"]] == ["earlier"] * third["start"]
        # 단계 말 · 이어 말하기 안내는 사람 말이 아님
        assert not any(STEP_MARK in u["text"] for u in rt.user_lines)
        # 기록(대화 이어 붙이기)에는 계획 한 줄 · 끝 까닭은 마지막(done)
        assert [m["mode"] for m in sent if m["type"] == "stage-view"] == ["full", "normal"]
    finally:
        await rt.stop()


async def test_big_view_without_resume_when_asked_to_stop(view_cfg):
    view_cfg.fake_cps = 4.0
    rt, sent = await started(view_cfg)
    try:
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: any(m["type"] == "focus" for m in sent), 20)
        await rt.user_says("크게 보여 주고 설명은 그만해")
        assert await wait_for(lambda: results(rt, "stage_view"), 8)
        await asyncio.sleep(1.0)
        [r] = results(rt, "stage_view")
        assert r["ok"] and r["resumed"] is False and r["say"] == "크게 띄웠어요."
        assert len([m for m in sent if m["type"] == "plan"]) == 1
        assert [m["mode"] for m in sent if m["type"] == "stage-view"] == ["full"]
    finally:
        await rt.stop()


async def test_no_resume_when_another_turn_cut_the_explanation(view_cfg):
    """「잠깐」으로 끊고(엔진 「네, 멈출게요.」) 그 뒤 「크게 보여 줘」 — 그 말로 끊긴 설명이 아니므로 잇지 않는다(크게 보기만)."""
    view_cfg.fake_cps = 4.0
    script = dict(SCRIPT, **{"잠깐": {"say": "네, 멈출게요."}})
    view_cfg.fake_script.write_text(json.dumps(script, ensure_ascii=False))
    rt, sent = await started(view_cfg)
    try:
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: any(m["type"] == "focus" and m["step"] == 1 for m in sent), 20)
        await rt.user_says("잠깐")
        assert await wait_for(lambda: rt.bot_lines and rt.bot_lines[-1]["text"] == "네, 멈출게요.", 8)
        await asyncio.sleep(RESUME_GRACE + 0.5)  # 사람이 「네, 멈출게요」를 듣고 다음 말을 함(fake 는 답이 곧바로라 시간을 둠)
        await rt.user_says("크게 보여 줘")
        assert await wait_for(lambda: results(rt, "stage_view"), 8)
        [r] = results(rt, "stage_view")
        assert r["ok"] and r["resumed"] is False and r["say"] == "크게 띄웠어요."
        await asyncio.sleep(1.0)
        assert len([m for m in sent if m["type"] == "plan"]) == 1 and rt.explainer.interrupted is None
        assert [m["mode"] for m in sent if m["type"] == "stage-view"] == ["full"]
    finally:
        await rt.stop()


# ---- Explainer 만(말 맞춤 — 소리 있는 엔진 흉내) -------------------------------------------------------
async def play_step(ex, rt, seq):
    ex.on_gen_start(seq)
    ex.on_play_response_start(seq)
    rt.t += 0.5
    ex.on_play_speech_start()


async def test_explainer_resume_starts_at_the_interrupted_step():
    rt = StubRT()
    ex = Explainer(rt, has_audio=True)
    pid = ex.start([{"say": "하나", "focus": ["A"]}, {"say": "둘", "focus": ["B"]}, {"say": "셋", "focus": ["C"]}], title="t", src="flowchart LR\n A-->B")
    await asyncio.sleep(0.05)
    await play_step(ex, rt, 10)
    rt.t += 1
    ex.on_play_response_end(10)
    await asyncio.sleep(0.05)
    await play_step(ex, rt, 11)  # 2단계 말하는 중
    ex.cancel("interrupted")
    await asyncio.sleep(0.05)
    assert ex.interrupted["from"] == 1 and ex.interrupted["plan"]["id"] == pid
    n_inj = len(rt.injected)
    again = ex.resume(after_tool="stage_view")
    assert again == pid and ex.interrupted is None
    await asyncio.sleep(0.05)
    assert len(rt.injected) == n_inj  # 그 도구 결과가 엔진 뒤를 지나기 전에는 단계를 넣지 않음
    ex.on_tool_result("open_link")  # 다른 도구 결과는 상관없음
    await asyncio.sleep(0.05)
    assert len(rt.injected) == n_inj
    ex.on_tool_result("stage_view")
    await asyncio.sleep(0.15)
    plans = [m for m in rt.sent if m["type"] == "plan"]
    assert plans[-1]["id"] == pid and plans[-1]["start"] == 1 and plans[-1]["resume"] is True and plans[-1]["src"].startswith("flowchart")
    assert rt.injected[n_inj].startswith(STEP_MARK + " 2/3]")  # 끊긴 단계부터 다시
    for seq in (20, 21):
        await play_step(ex, rt, seq)
        rt.t += 1
        ex.on_play_response_end(seq)
        await asyncio.sleep(0.05)
    s = ex.history[-1]
    assert s["reason"] == "done" and s["resume_from"] == 1 and s["spoken"] == 2 and s["no_speech"] == 0 and s["mismatch"] == 0
    assert [r["status"] for r in s["rows"]] == ["earlier", "spoken", "spoken"]
    assert [m["step"] for m in rt.sent if m["type"] == "focus"][-2:] == [1, 2]
    assert ex.resume() is None  # 끝난 설명 — 이을 것 없음


async def test_resume_counts_turns_by_when_they_started():
    """화면의 글(RTVI send-text)은 끼어들기를 먼저 하고 글을 뒤에 넣는다 — 끊은 바로 뒤에 적힌 그 말은 「그 말로 끊김」으로 본다.
    끊은 뒤 RESUME_GRACE 가 지나 시작한 말이 있으면 다른 차례가 끼었다고 보고 잇지 않는다."""
    import time
    from types import SimpleNamespace

    rt = StubRT()
    rt.session = SimpleNamespace(user_turns=[])
    ex = Explainer(rt, has_audio=True)
    pid = ex.start([{"say": "하나", "focus": []}, {"say": "둘", "focus": []}])
    await asyncio.sleep(0.05)
    ex.cancel("interrupted")
    await asyncio.sleep(0.05)
    rt.session.user_turns.append((time.monotonic(), "크게 보여 줘"))  # 끊은 바로 뒤에 적힌 그 말
    assert ex.resume() == pid
    await asyncio.sleep(0.05)
    ex.cancel("interrupted")
    await asyncio.sleep(0.05)
    mono = ex.interrupted["mono"]
    rt.session.user_turns.append((mono + RESUME_GRACE + 1, "크게 보여 줘"))  # 한참 뒤에 시작한 다른 말
    assert ex.resume() is None and ex.interrupted is None


async def test_explainer_resume_window_and_new_plan_clear_it():
    rt = StubRT()
    ex = Explainer(rt, has_audio=True)
    ex.start([{"say": "하나", "focus": []}, {"say": "둘", "focus": []}])
    await asyncio.sleep(0.05)
    ex.cancel("interrupted")
    await asyncio.sleep(0.05)
    assert ex.interrupted["from"] == 0
    rt.t += RESUME_WINDOW + 1
    assert ex.resume() is None  # 오래된 끊김은 잇지 않음
    ex.start([{"say": "하나", "focus": []}])
    await asyncio.sleep(0.05)
    ex.cancel("notice")  # 사람 말이 아닌 까닭으로 멈춤 — 잇지 않음
    await asyncio.sleep(0.05)
    assert ex.interrupted is None and ex.resume() is None
    ex.start([{"say": "하나", "focus": []}, {"say": "둘", "focus": []}])
    await asyncio.sleep(0.05)
    ex.cancel("interrupted")
    await asyncio.sleep(0.05)
    assert ex.interrupted is not None
    ex.start([{"say": "새 설명", "focus": []}])  # 새 설명이 오면 앞의 끊김은 버림
    assert ex.interrupted is None
    ex.cancel("test")


# ---- 새로 고친 뒤 · 대화 지우기 ----------------------------------------------------------------------
def test_last_stage_diagram_follows_screen_replay_order():
    plan = {"type": "plan", "id": "P-1", "title": "설명", "src": "sequenceDiagram\n A->>B: x", "diagram_title": "순서"}
    doc = {"type": "doc", "title": "설계 · 구조", "md": MD}
    assert last_stage_diagram([]) is None and last_stage_diagram([{"type": "user", "text": "x"}]) is None
    assert last_stage_diagram([plan, doc]) == {"src": FLOW.strip("\n"), "title": "설계 · 구조"}
    assert last_stage_diagram([doc, plan]) == {"src": plan["src"], "title": "순서"}
    assert last_stage_diagram([doc, {"type": "doc", "title": "표만", "md": "| a |\n|---|"}])["title"] == "설계 · 구조"


def test_resumed_plan_is_not_recorded_twice(tmp_path):
    store = ConversationStore(tmp_path, hours=12)
    log = ConversationLog(store, "me")
    log.record({"type": "plan", "id": "P-1", "title": "t", "steps": [], "src": "flowchart LR\n A-->B"})
    log.record({"type": "focus-end", "plan": "P-1", "reason": "interrupted"})
    log.record({"type": "plan", "id": "P-1", "title": "t", "steps": [], "src": "flowchart LR\n A-->B", "resume": True, "start": 1})
    log.record({"type": "focus-end", "plan": "P-1", "reason": "done"})
    items = store.load("me")
    assert [it["type"] for it in items] == ["plan"] and items[0]["ended"] == "done"


async def test_stage_view_after_reload_uses_the_replayed_diagram(view_cfg):
    resume = [{"type": "user", "text": "voice-front 아키텍처 어떻게 됐어?", "via": "voice"},
              {"type": "doc", "title": "voice-front · 설계 · 구조", "md": MD}]
    rt = VoiceRuntime(view_cfg, "me@example.invalid", resume=resume)
    sent = []
    rt.rtvi_on = True

    async def capture(d):
        sent.append(d)

    rt.emit = capture
    r = rt._on_stage_view({"mode": "full"})
    await asyncio.sleep(0.05)
    assert r["ok"] and r["resumed"] is False
    assert sent == [{"type": "stage-view", "mode": "full", "src": FLOW.strip("\n"), "title": "voice-front · 설계 · 구조"}]
    await rt.reset_conversation()  # 「이 대화 지우기」 — 화면도 무대를 비움
    assert rt._on_stage_view({"mode": "full"})["ok"] is False
    assert rt._on_stage_view({"mode": "normal"})["ok"] is True  # 원래대로는 그림이 없어도 됨
