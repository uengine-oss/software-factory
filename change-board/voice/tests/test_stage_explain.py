"""그림 무대 · 실시간 포커스(stage-ui · 12-19) — 설명 계획을 받아 단계마다 말하고, 그 말이 들리기 시작할 때 강조를 알린다.

- 그림 뼈대(diagram.py): Mermaid 원문에서 요소 id · 간선 · 메시지를 뽑고 계획의 id 를 확인(없는 id 는 빼고 알림).
- 엔진 길: change_doc 결과에 diagram(요소 id) → explain_diagram(steps) → 앞단이 단계마다 「[설명 단계 i/n] «…»」 → 엔진이 읽음.
- say 길: bin/say --steps — 화면 본문의 그림을 단계마다 말하며 강조.
- 말 맞춤(marin): 강조 알림은 그 단계 응답의 첫 소리가 「들리는 자리」(PlayTap)에 닿을 때, 단계 넘김은 그 응답의 말 끝에.
- 끼어들면(사람 말 · 글) 설명을 멈춘다.
"""
import asyncio
import json
import os
import subprocess
from pathlib import Path

import pytest

from voicefront.diagram import check_focus, diagram_blocks, engine_view, mermaid_blocks, norm_focus_id, outline, validate_steps
from voicefront.explain import Explainer, similarity
from voicefront.front import VoiceRuntime
from voicefront.prompts import FRONT_INSTRUCTIONS, STEP_MARK, step_body, step_text
from voicefront.sayq import FileSayQueue, make_item
from voicefront.tools import TOOL_SPECS

SAY = Path(__file__).resolve().parents[1] / "bin" / "say"
FLOW = """flowchart LR
  subgraph Mac["이 맥"]
    PWA["PWA 음성 페이지"] -->|WebRTC| GW["음성 앞단"]
  end
  GW <-->|WebSocket| ENG["OpenAI Realtime"]
  GW --> TOOLS["공장 도구"]
  TOOLS -->|읽기| BOARD["보드 장부"]
  TOOLS -.->|맡기기| VIN["voice-inbox.jsonl"]
  TOOLS --> BOARD
"""
MD = "## 구조\n\n```mermaid\n" + FLOW + "```\n\n| a | b |\n|---|---|\n"
STEPS = [
    {"say": "PWA 가 음성 앞단에 붙어요.", "focus": ["PWA", "GW", "PWA-->GW"]},
    {"say": "앞단은 엔진과 웹소켓으로 말해요.", "focus": ["GW", "ENG<-->GW"]},
    {"say": "도구가 장부를 읽어요.", "focus": ["TOOLS", "BOARD", "TOOLS-->BOARD#2"]},
]


# ---- 그림 뼈대 · 계획 확인 ---------------------------------------------------------------------
def test_outline_flowchart_nodes_edges_groups():
    ol = outline(FLOW)
    assert ol["kind"] == "flowchart"
    assert [n["id"] for n in ol["nodes"]] == ["PWA", "GW", "ENG", "TOOLS", "BOARD", "VIN"]
    assert {n["id"]: n["label"] for n in ol["nodes"]}["GW"] == "음성 앞단"
    assert [e["id"] for e in ol["edges"]] == ["PWA-->GW", "GW-->ENG", "GW-->TOOLS", "TOOLS-->BOARD", "TOOLS-->VIN", "TOOLS-->BOARD#2"]
    assert ol["edges"][0]["label"] == "WebRTC" and ol["groups"] == [{"id": "Mac", "label": "이 맥"}]
    view = engine_view(ol)
    assert "GW=음성 앞단" in view["nodes"] and "PWA-->GW(WebRTC)" in view["edges"] and view["groups"] == ["Mac=이 맥"]


def test_outline_sequence_class_state():
    seq = outline("sequenceDiagram\n  actor P as 사람\n  participant E as 엔진\n  P->>E: 「응」\n  E-->>P: 맡겼어요\n  Note over P: x")
    assert [n["id"] for n in seq["nodes"]] == ["P", "E"] and [m["id"] for m in seq["messages"]] == ["msg:1", "msg:2"]
    assert seq["messages"][1] == {"id": "msg:2", "from": "E", "to": "P", "label": "맡겼어요"}
    cls = outline("classDiagram\n  class Front {\n    +cfg\n  }\n  Front --> Runtime : 세션\n  Runtime <|-- Fake")
    assert [n["id"] for n in cls["nodes"]] == ["Front", "Runtime", "Fake"] and cls["edges"][0]["id"] == "Front-->Runtime"
    st = outline("stateDiagram-v2\n  [*] --> local\n  local --> engine: 느림\n  engine --> local")
    assert [n["id"] for n in st["nodes"]] == ["local", "engine"] and [e["id"] for e in st["edges"]] == ["local-->engine", "engine-->local"]


def test_focus_ids_normalised_and_checked():
    assert norm_focus_id("A -> B") == "A-->B" and norm_focus_id("A-.->B") == "A-->B" and norm_focus_id("A==>B#2") == "A-->B#2"
    assert norm_focus_id("msg:3") == "msg:3" and norm_focus_id("GW") == "GW"
    ol = outline(FLOW)
    ok, bad = check_focus(ol, ["GW", "ENG-->GW", "Mac", "TOOLS-->BOARD#2", "NOPE", "GW-->BOARD"])
    assert ok == ["GW", "ENG-->GW", "Mac", "TOOLS-->BOARD#2"] and bad == ["NOPE", "GW-->BOARD"]  # 거꾸로 쓴 간선도 찾음
    assert check_focus(None, ["X"]) == (["X"], [])  # 뼈대를 모르면 확인하지 않음


def test_validate_steps_drops_bad_and_reports():
    steps, notes = validate_steps([{"say": "  하나  ", "focus": "GW"}, {"say": "", "focus": ["GW"]}, "글만 있는 단계",
                                   {"say": "둘", "focus": ["X", "PWA"]}, 3], outline(FLOW))
    assert steps == [{"say": "하나", "focus": ["GW"]}, {"say": "글만 있는 단계", "focus": []}, {"say": "둘", "focus": ["PWA"]}]
    assert any("2단계" in n for n in notes) and any("그림에 없는 요소 X" in n for n in notes) and any("5단계" in n for n in notes)
    many, notes = validate_steps([{"say": str(i), "focus": []} for i in range(20)])
    assert len(many) == 12 and any("12개까지" in n for n in notes)
    assert validate_steps({"steps": "x"})[0] == [] and mermaid_blocks(MD) == [FLOW.rstrip("\n")]


def test_step_text_and_instructions():
    t = step_text(1, 4, "앞단은  엔진과\n말해요.")
    assert t.startswith(STEP_MARK + " 2/4]") and step_body(t) == "앞단은 엔진과 말해요."
    assert "explain_diagram" in FRONT_INSTRUCTIONS and "[설명 단계" in FRONT_INSTRUCTIONS
    spec = TOOL_SPECS["explain_diagram"]
    assert spec["required"] == ["steps"] and spec["properties"]["steps"]["items"]["required"] == ["say", "focus"]
    assert similarity("앞단은 엔진과, 말해요!", "앞단은 엔진과 말해요.") == 1.0 and similarity("가나다", "라마바") < 0.6


# ---- 실제 Pipecat 파이프라인(fake 엔진 — 소리 없음: 말 길이는 글자 수로 짐작) ---------------------------------
SCRIPT = {
    "구조 그림으로 설명해 줘": {
        "call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "구조"},
        "then": {"call": "explain_diagram", "args": {"title": "음성 앞단 구조", "steps": [
            {"say": "PWA 가 웹RTC 로 음성 앞단에 붙어요.", "focus": ["PWA", "GW", "PWA-->GW"]},
            {"say": "앞단은 오픈AI 리얼타임과 말을 주고받아요.", "focus": ["GW", "ENG", "GW-->ENG"]},
            {"say": "공장 도구가 보드 장부를 읽어요.", "focus": ["TOOLS", "BOARD", "없는요소"]},
        ]}},
    },
    "그림 없이 설명해 줘": {"call": "explain_diagram", "args": {"steps": [{"say": "하나", "focus": []}]}},
    # V-1219-08 — 한 화면(설계 「4. 그림」 절)에 그림 둘: 흐름도 · 순서도. 둘째 그림(순서도)을 고름
    "그림 절 순서도로 설명해 줘": {
        "call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "그림"},
        "then": {"call": "explain_diagram", "args": {"diagram": 1, "steps": [
            {"say": "사람 말이 앞단을 거쳐 엔진에 가요.", "focus": ["P", "G", "msg:1", "msg:2"]},
            {"say": "엔진이 공장 도구를 불러요.", "focus": ["E", "T", "msg:3", "msg:4", "msg:99"]},
        ]}},
    },
    "다섯째 그림 설명해 줘": {"call": "explain_diagram", "args": {"diagram": 5, "steps": [{"say": "하나", "focus": []}]}},
    "잠깐": {"say": "네, 멈출게요."},
}


@pytest.fixture
def stage_cfg(cfg, tmp_path):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    cfg.fake_cps = 60.0  # 시험은 빨리(한 단계 1.2초 안팎)
    return cfg


async def started(cfg, **kw):
    rt = VoiceRuntime(cfg, "me@example.invalid", **kw)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        sent.append(data)

    rt.emit = capture
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt, sent


async def wait_for(cond, timeout=15.0):
    t = 0.0
    while not cond() and t < timeout:
        await asyncio.sleep(0.05)
        t += 0.05
    return cond()


async def test_engine_explains_diagram_step_by_step(stage_cfg):
    rt, sent = await started(stage_cfg)
    try:
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: rt.explainer.history, 20)
        [doc] = [m for m in sent if m["type"] == "doc"]
        assert "```mermaid" in doc["md"]
        [res] = [r["result"] for r in rt.tool_results if r["name"] == "change_doc"]
        [view] = res["diagrams"]  # 엔진에 그림마다 번호 · 제목 · 요소 id
        assert view["index"] == 0 and view["kind"] == "flowchart" and view["title"] == "1. 구조"
        assert "PWA-->GW(WebRTC)" in view["edges"] and "GW=음성 앞단" in view["nodes"]
        [ex] = [r["result"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert ex["ok"] and ex["steps"] == 3 and any("없는요소" in n for n in ex["notes"])
        [plan] = [m for m in sent if m["type"] == "plan"]
        assert plan["title"] == "음성 앞단 구조" and plan["n"] == 3
        assert plan["steps"][2]["focus"] == ["TOOLS", "BOARD"]  # 그림에 없는 id 는 뺌
        focus = [m for m in sent if m["type"] == "focus"]
        assert [f["step"] for f in focus] == [0, 1, 2] and all(f["plan"] == plan["id"] for f in focus)
        assert sent.index(plan) < sent.index(focus[0])
        [end] = [m for m in sent if m["type"] == "focus-end"]
        assert end["reason"] == "done" and sent.index(end) > sent.index(focus[-1])
        # 엔진(fake)이 단계 글을 그대로 읽음 · 화면 말풍선은 설명 단계로 표시
        bots = [m for m in sent if m["type"] == "bot" and m.get("plan") == plan["id"]]
        assert [b["step"] for b in bots] == [0, 1, 2] and bots[0]["text"] == "PWA 가 웹RTC 로 음성 앞단에 붙어요."
        # 단계 말은 사람 말로 세지 않음(되읽기 확인 · 기록)
        assert not any(STEP_MARK in u["text"] for u in rt.user_lines)
        assert not any(STEP_MARK in t for _, t in rt.session.user_turns)
        s = rt.explainer.history[-1]
        assert s["spoken"] == 3 and s["mismatch"] == 0 and s["stray"] == 0 and s["reason"] == "done"
        assert all(r["match"] == 1.0 for r in s["rows"])
        # 단계 사이: 앞 단계의 말 끝 뒤에 다음 단계가 들림(넘김은 말 끝 사건)
        rows = s["rows"]
        assert all(rows[i]["t_play"] >= rows[i - 1]["t_end"] for i in range(1, 3))
        log = [json.loads(x) for f in (stage_cfg.voice_dir / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        assert [r["step"] for r in log if r["kind"] == "explain-step"] == [0, 1, 2]
        assert [r for r in log if r["kind"] == "explain-end"][0]["mismatch"] == 0
    finally:
        await rt.stop()


async def test_explain_needs_a_diagram_on_screen(stage_cfg):
    rt, sent = await started(stage_cfg)
    try:
        await rt.user_says("그림 없이 설명해 줘")
        assert await wait_for(lambda: any(r["name"] == "explain_diagram" for r in rt.tool_results), 8)
        [ex] = [r["result"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert ex["ok"] is False and "그림이 화면에 없어요" in ex["say"]
        assert not any(m["type"] == "plan" for m in sent)
    finally:
        await rt.stop()


async def test_typed_words_interrupt_the_explanation(stage_cfg):
    stage_cfg.fake_cps = 4.0  # 한 단계가 몇 초 — 그 사이에 사람이 글로 말함
    rt, sent = await started(stage_cfg)
    try:
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: any(m["type"] == "focus" for m in sent), 10)
        await rt.user_says("잠깐")
        assert await wait_for(lambda: rt.explainer.history, 8)
        [end] = [m for m in sent if m["type"] == "focus-end"]
        assert end["reason"] == "interrupted"
        assert rt.explainer.history[-1]["reason"] == "interrupted"
        assert await wait_for(lambda: rt.bot_lines and rt.bot_lines[-1]["text"] == "네, 멈출게요.", 5)
    finally:
        await rt.stop()


async def test_say_with_steps_speaks_lead_then_steps(stage_cfg):
    rt, sent = await started(stage_cfg)
    try:
        notes = []
        item = make_item("구조를 그림으로 설명할게요", ref="V-1219-02", md=MD, steps=STEPS + [{"say": "끝", "focus": ["X"]}], notes=notes)
        assert item["steps"][3]["focus"] == [] and notes == ["4단계: 그림에 없는 요소 X"]
        await rt.dispatcher.submit(item)
        assert await wait_for(lambda: rt.explainer.history, 20)
        [notice] = [m for m in sent if m["type"] == "notice"]
        assert notice["md"] == item["md"].strip("\n") or notice["md"] == item["md"]
        [plan] = [m for m in sent if m["type"] == "plan"]
        assert [s["focus"] for s in plan["steps"]][:3] == [["PWA", "GW", "PWA-->GW"], ["GW", "ENG-->GW"], ["TOOLS", "BOARD", "TOOLS-->BOARD#2"]]
        texts = [b["text"] for b in rt.bot_lines]
        assert texts[0] == "구조를 그림으로 설명할게요" and texts[1:5] == ["PWA 가 음성 앞단에 붙어요.", "앞단은 엔진과 웹소켓으로 말해요.", "도구가 장부를 읽어요.", "끝"]
        assert sent.index(notice) < sent.index(plan)
        s = rt.explainer.history[-1]
        assert s["source"] == "say" and s["spoken"] == 4 and s["mismatch"] == 0
    finally:
        await rt.stop()


async def test_pending_item_with_steps_explains_after_opening(stage_cfg):
    pending = [make_item("", ref="V-1216-03", md=MD, steps=STEPS)]
    rt, sent = await started(stage_cfg, pending=pending)
    try:
        # 앱의 _ready 와 같은 순서 — 첫마디 뒤 그 계획
        rt.remember_diagram(MD, "")
        rt.start_explain(pending[0]["steps"], source="say", ref="V-1216-03", after_lead=True)
        assert await wait_for(lambda: rt.explainer.history, 20)
        assert rt.bot_lines[0]["text"] == "(접수 V-1216-03) 화면에 정리해 뒀어요."
        assert [m["step"] for m in sent if m["type"] == "focus"] == [0, 1, 2]
    finally:
        await rt.stop()


# ---- 말 맞춤(marin — 소리 있는 엔진): 들리는 자리의 사건으로만 강조 · 넘김 -----------------------------------
class StubRT:
    """Explainer 만 시험 — 앞단 세션 대신(엔진에 넣은 글 · 화면 알림 · 시각을 적음)."""

    def __init__(self):
        self.t = 0.0
        self.sent, self.injected = [], []
        self.responding = self.speaking = False
        self.tools_in_flight = set()
        self.worker = None
        outer = self

        class Log:
            def write(self, kind, **kw):
                pass

        class Eng:
            async def inject(self, _w, text):
                outer.injected.append(text)

        self.log, self.engine = Log(), Eng()

    def now(self):
        return round(self.t, 3)

    async def emit(self, d):
        self.sent.append(d)

    def _emit_soon(self, d):
        self.sent.append(d)


async def test_marin_focus_follows_heard_speech_and_steps_advance_on_speech_end():
    rt = StubRT()
    ex = Explainer(rt, has_audio=True)
    ex.start([{"say": "하나", "focus": ["A"]}, {"say": "둘", "focus": ["B"]}], title="t")
    await asyncio.sleep(0.05)
    assert len(rt.injected) == 1 and rt.injected[0].startswith(STEP_MARK + " 1/2]")
    rt.t = 1.0
    ex.on_gen_start(10)  # 엔진이 단계 1 응답을 만들기 시작(OutTap)
    rt.t = 1.1
    ex.on_play_response_start(10)  # 응답 시작이 들리는 자리를 지남 — 아직 소리 없음
    assert not [m for m in rt.sent if m["type"] == "focus"]
    rt.t = 1.8
    ex.on_play_speech_start()  # 첫 소리가 들림 → 강조
    assert [m["step"] for m in rt.sent if m["type"] == "focus"] == [0]
    await asyncio.sleep(0.05)
    assert len(rt.injected) == 1  # 말이 끝나기 전에는 다음 단계를 넣지 않음
    ex.on_gen_start(11)  # 단계가 아닌 응답(알림 등)이 끼어듦 → 어긋남
    rt.t = 3.0
    ex.on_play_response_end(10)  # 단계 1 말 끝 → 다음 단계
    await asyncio.sleep(0.05)
    assert len(rt.injected) == 2 and rt.injected[1].startswith(STEP_MARK + " 2/2]")
    rt.t = 3.2
    ex.on_gen_start(12)
    ex.on_play_response_start(12)
    rt.t = 3.9
    ex.on_play_speech_start()
    ex.on_bot_text(12, "둘")
    rt.t = 4.5
    ex.on_play_response_end(12)
    await asyncio.sleep(0.05)
    [end] = [m for m in rt.sent if m["type"] == "focus-end"]
    assert end["reason"] == "done"
    s = ex.history[-1]
    assert s["spoken"] == 2 and s["stray"] == 1 and s["mismatch"] == 1
    r0, r1 = s["rows"]
    assert r0["inject_to_play"] == 1.8 and r0["emit_lag"] == 0.0 and r1["gap"] == 0.9  # 단계 사이 틈 = 다음 첫 소리 − 앞 말 끝
    assert r1["match"] == 1.0


async def test_marin_step_without_speech_is_skipped_and_counted(monkeypatch):
    import voicefront.explain as exmod

    monkeypatch.setattr(exmod, "STEP_START_TIMEOUT", 0.2)
    rt = StubRT()
    ex = Explainer(rt, has_audio=True)
    ex.start([{"say": "하나", "focus": []}], title="t")
    await asyncio.sleep(0.5)
    s = ex.history[-1]
    assert s["no_speech"] == 1 and s["mismatch"] == 1 and s["rows"][0]["status"] == "no-speech"


async def test_new_plan_replaces_running_one():
    rt = StubRT()
    ex = Explainer(rt, has_audio=True)
    first = ex.start([{"say": "하나", "focus": []}])
    await asyncio.sleep(0.05)
    second = ex.start([{"say": "둘", "focus": []}])
    await asyncio.sleep(0.05)
    assert first != second and ex.history[0]["reason"] == "replaced"
    # 바뀐 것도 끝을 알림(화면이 앞 설명 말풍선의 「지금 단계」를 지움 — V-1219-08)
    assert [m["reason"] for m in rt.sent if m["type"] == "focus-end" and m["plan"] == first] == ["replaced"]
    ex.cancel("test")


# ---- bin/say --steps ---------------------------------------------------------------------------------
def run_say(args, state, stdin=None):
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_SAY_PORT": "9"}  # 앞단 없음 → 파일 큐
    env.pop("VOICE_LOG_DIR", None)
    return subprocess.run(["/usr/bin/python3", str(SAY), *args], env=env, input=stdin, capture_output=True, text=True, timeout=20)


def test_say_steps_file_json_and_errors(state, tmp_path):
    md = tmp_path / "a.md"
    md.write_text(MD, encoding="utf-8")
    steps = tmp_path / "s.json"
    steps.write_text(json.dumps(STEPS + [{"say": "넷", "focus": ["없는것"]}], ensure_ascii=False), encoding="utf-8")
    r = run_say(["구조를 설명할게요", "--md", str(md), "--steps", str(steps), "--ref", "V-1219-02"], state)
    assert r.returncode == 0, r.stderr
    assert "4단계: 그림에 없는 요소 없는것" in r.stderr  # 그림에 없는 id 는 빼고 알림(말은 남김)
    r = run_say(["--steps", json.dumps([{"say": "그림 무대의 그림을 다시 짚어요", "focus": ["GW"]}], ensure_ascii=False)], state)
    assert r.returncode == 0, r.stderr  # 글 · 본문 없이 단계만(지금 무대의 그림)
    a, b = FileSayQueue(state / "voice" / "say-queue.jsonl").peek()
    assert [s["focus"] for s in a["steps"]] == [["PWA", "GW", "PWA-->GW"], ["GW", "ENG-->GW"], ["TOOLS", "BOARD", "TOOLS-->BOARD#2"], []]
    assert a["ref"] == "V-1219-02" and b["steps"] == [{"say": "그림 무대의 그림을 다시 짚어요", "focus": ["GW"]}]
    assert run_say(["x", "--steps", "[1, 2"], state).returncode == 2  # JSON 이 깨짐
    assert run_say(["x", "--steps", "[]"], state).returncode == 2  # 단계 없음
    assert run_say(["x", "--md", "-", "--steps", "-"], state, stdin="").returncode == 2


async def test_urgent_notice_stops_the_explanation(stage_cfg):
    """설명 중에 급한 알림 — 설명을 멈추고(focus-end notice) 알림을 전한다(끼어든 응답으로 세지 않음)."""
    stage_cfg.fake_cps = 4.0
    rt, sent = await started(stage_cfg)
    try:
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: any(m["type"] == "focus" for m in sent), 10)
        await rt.dispatcher.submit({"id": "S-9", "text": "운영 배포가 끝났어요", "ref": "", "urgent": True})
        assert await wait_for(lambda: rt.explainer.history, 8)
        [end] = [m for m in sent if m["type"] == "focus-end"]
        assert end["reason"] == "notice" and rt.explainer.history[-1]["stray"] == 0
        assert await wait_for(lambda: rt.bot_lines and rt.bot_lines[-1]["text"] == "운영 배포가 끝났어요", 5)
    finally:
        await rt.stop()


async def test_renewal_stops_a_running_explanation(stage_cfg):
    """59분 상한에서 설명 중에 새 세션으로 이을 때 — 설명을 먼저 멈춘다(focus-end renew)."""
    stage_cfg.fake_cps = 4.0
    rt, sent = await started(stage_cfg)
    try:
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: any(m["type"] == "focus" for m in sent), 10)
        assert rt.busy()  # 쉬는 틈이 아님(설명 중) — 55분 잇기는 기다린다
        await rt.renew()
        assert await wait_for(lambda: rt.explainer.history, 8)
        [end] = [m for m in sent if m["type"] == "focus-end"]
        assert end["reason"] == "renew" and rt.renewals == 1
    finally:
        await rt.stop()


# ---- V-1219-08 — 한 번 설명한 뒤 이어지는 그림 설명 ----------------------------------------------------------
TWO = "## 그림\n\n### 소리 길\n\n```mermaid\n" + FLOW + "```\n\n### 흐름 — 말 한 차례\n\n```mermaid\nsequenceDiagram\n  P->>G: 말\n  G-->>P: 답\n```\n"


def test_diagram_blocks_carry_nearest_heading():
    a, b = diagram_blocks(TWO)
    assert a["title"] == "소리 길" and a["src"] == FLOW.rstrip("\n")
    assert b["title"] == "흐름 — 말 한 차례" and b["src"].startswith("sequenceDiagram")
    assert diagram_blocks("```mermaid\nflowchart LR\n  A-->B\n```")[0]["title"] == ""
    assert len(diagram_blocks("".join(f"## {i}\n```mermaid\nflowchart LR\n  A-->B\n```\n" for i in range(9)))) == 6


async def test_engine_explains_the_second_diagram_of_the_same_screen(stage_cfg):
    """설계 「그림」 절처럼 한 화면에 그림이 여럿 — 엔진은 그림마다 id 를 받고, 계획은 고른 그림(diagram)으로 확인 ·
    그 그림 원문(src)을 화면에 보내 무대가 그 그림으로 바뀐다(V-1219-08: 첫 그림만 주어 순서도를 계획으로 못 씀)."""
    rt, sent = await started(stage_cfg)
    try:
        await rt.user_says("그림 절 순서도로 설명해 줘")
        assert await wait_for(lambda: rt.explainer.history, 20)
        [res] = [r["result"] for r in rt.tool_results if r["name"] == "change_doc"]
        views = res["diagrams"]
        assert [(v["index"], v["kind"]) for v in views] == [(0, "flowchart"), (1, "sequence")]
        assert views[1]["title"].startswith("4-2. 흐름") and "msg:3=E→T change_doc · list_changes" in views[1]["messages"]
        [ex] = [r["result"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert ex["ok"] and ex["diagram"] == 1 and any("msg:99" in n for n in ex["notes"])
        [plan] = [m for m in sent if m["type"] == "plan"]
        assert plan["src"].startswith("sequenceDiagram") and plan["diagram_title"].startswith("4-2. 흐름")
        assert plan["steps"][1]["focus"] == ["E", "T", "msg:3", "msg:4"]  # 순서도의 id 로 확인(없는 msg:99 만 뺌)
        s = rt.explainer.history[-1]
        assert s["reason"] == "done" and s["spoken"] == 2 and s["stray"] == 0 and s["mismatch"] == 0
        assert s["diagram_kind"] == "sequenceDiagram"  # 설명한 그림 종류(측정 틀 요약)
        log = [json.loads(x) for f in (stage_cfg.voice_dir / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        [end] = [r for r in log if r["kind"] == "explain-end"]  # 기록 줄의 「kind」(줄 종류)와 겹치지 않음
        assert end["diagram_kind"] == "sequenceDiagram" and end["plan"] == plan["id"]
    finally:
        await rt.stop()


async def test_explain_rejects_a_diagram_not_on_screen(stage_cfg):
    rt, sent = await started(stage_cfg)
    try:
        rt.remember_diagram(TWO, "그림")
        await rt.user_says("다섯째 그림 설명해 줘")
        assert await wait_for(lambda: any(r["name"] == "explain_diagram" for r in rt.tool_results), 8)
        [ex] = [r["result"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert ex["ok"] is False and "그림은 2개" in ex["say"] and not any(m["type"] == "plan" for m in sent)
    finally:
        await rt.stop()


async def test_realtime_like_double_start_counts_one_response(stage_cfg):
    """OpenAI Realtime 은 한 응답에 시작 프레임이 둘(response.create · 답 말 생김) — fake 도 그렇게 보낸다.
    앞단은 응답 하나로 센다: 단계 말이 그 단계에 묶이고(설명 말풍선) 「끼어든 응답」으로 세지 않는다(V-1219-08)."""
    rt, sent = await started(stage_cfg)
    try:
        seq0 = rt.response_seq
        await rt.user_says("잠깐")
        assert await wait_for(lambda: rt.bot_lines and rt.bot_lines[-1]["text"] == "네, 멈출게요.", 5)
        assert rt.response_seq == seq0 + 1 and not rt.response_open
        await rt.user_says("구조 그림으로 설명해 줘")
        assert await wait_for(lambda: rt.explainer.history, 20)
        plan_id = [m for m in sent if m["type"] == "plan"][0]["id"]
        steps = [m for m in sent if m["type"] == "bot" and m.get("plan") == plan_id]
        assert [b["step"] for b in steps] == [0, 1, 2]
        assert rt.explainer.history[-1]["stray"] == 0 and rt.explainer.history[-1]["mismatch"] == 0
    finally:
        await rt.stop()


async def test_late_events_of_a_replaced_plan_are_ignored():
    """새 설명이 오면 앞 설명을 깨끗이 끝낸다 — 앞 단계 응답의 늦은 소리 · 끝 사건이 새 설명의 강조 · 넘김을 건드리지 않는다."""
    rt = StubRT()
    ex = Explainer(rt, has_audio=True)
    a = ex.start([{"say": "하나", "focus": ["A"]}, {"say": "둘", "focus": ["B"]}])
    await asyncio.sleep(0.05)
    ex.on_gen_start(10)
    ex.on_play_response_start(10)  # 앞 설명 1단계 응답 — 아직 소리 없음
    b = ex.start([{"say": "셋", "focus": ["C"]}])
    await asyncio.sleep(0.05)
    ex.on_play_speech_start()  # 앞 설명 응답의 늦은 첫 소리
    ex.on_play_response_end(10)  # 앞 설명 응답의 늦은 끝
    assert not [m for m in rt.sent if m["type"] == "focus"]
    assert [m["reason"] for m in rt.sent if m["type"] == "focus-end" and m["plan"] == a] == ["replaced"]
    assert len(rt.injected) == 2 and rt.injected[1].startswith(STEP_MARK + " 1/1]")
    ex.on_gen_start(11)
    ex.on_play_response_start(11)
    ex.on_play_speech_start()
    ex.on_play_response_start(11)  # 같은 응답의 둘째 시작 프레임(답 말이 둘) — 강조를 다시 보내지 않음
    ex.on_play_speech_start()
    assert [(m["plan"], m["step"]) for m in rt.sent if m["type"] == "focus"] == [(b, 0)]
    ex.on_play_response_end(11)
    await asyncio.sleep(0.05)
    s = ex.history[-1]
    assert s["plan"] == b and s["reason"] == "done" and s["stray"] == 0 and s["mismatch"] == 0


async def test_say_steps_without_md_use_the_diagram_on_stage(stage_cfg):
    """say --steps 를 본문 없이 보내면 지금 무대의 그림 — 엔진이 둘째 그림(순서도)을 설명한 뒤면 그 순서도로 확인한다(spec-check A1-3)."""
    rt, sent = await started(stage_cfg)
    try:
        rt.remember_diagram(TWO, "그림")
        res = rt._on_explain({"diagram": 1, "steps": [{"say": "말이 가요.", "focus": ["msg:1"]}]})
        assert res["ok"] and await wait_for(lambda: rt.explainer.history, 10)
        await rt.dispatcher.submit(make_item("", ref="V-1219-08", steps=[{"say": "답이 와요.", "focus": ["G", "msg:2"]}]))
        assert await wait_for(lambda: len(rt.explainer.history) == 2, 10)
        plans = [m for m in sent if m["type"] == "plan"]
        assert plans[-1]["src"].startswith("sequenceDiagram") and plans[-1]["steps"][0]["focus"] == ["G", "msg:2"]
        rt.remember_diagram(MD, "구조")  # 새 그림 본문이 오면 그 첫 그림이 무대에
        assert rt.stage_diagram["src"].startswith("flowchart")
    finally:
        await rt.stop()
