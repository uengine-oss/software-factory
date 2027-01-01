"""무대 — 다른 그림의 설명 자막 · 흐림이 남음 · 오케스트레이터가 띄운 그림을 짚지 못함(2026-12-20 06:02 녹화 · voice-front-stage-stale-focus).

- 화면(stage.js): 설명 계획은 자기 그림에만 묶인다 — 다른 그림이 뜨면 앞 계획의 점 · 자막 · 강조 · 다시 보던 단계를 지운다.
  한 단계의 요소를 그 그림에서 하나도 못 찾으면 흐리게 하지 않는다. (화면 쪽은 정적 web/ 을 띄운 머리 없는 브라우저로 본다)
- 앞단: 오케스트레이터 say --md 본문의 그림이 대화의 그림 목록(rt.diagrams)에 들고, 엔진도 알림 · 첫마디 · 앞 연결 요약 끝의
  「[화면 그림 …] diagrams=…」로 그 번호 · 요소 id 를 받는다 → explain_diagram 으로 그 그림의 요소를 짚는다.
- 엔진에 알림: 짚을 요소를 고른 그림에서 하나도 찾지 못하면 explain_diagram 결과 notes 가 그렇게 말한다.
"""
import asyncio
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from voicefront.diagram import diagram_blocks, engine_diagrams, engine_view, last_diagram_md, outline
from voicefront.front import VoiceRuntime
from voicefront.prompts import DIAGRAMS_MARK, NOTICE_MARK, diagrams_note
from voicefront.sayq import make_item

WEB = Path(__file__).resolve().parents[1] / "web"
B_SRC = """flowchart LR
  W1["브라우저 작업 완료"] --> J1["습관 판정"]
  J1 -->|"그 밖의 방"| S3[("browser_allows habit")]
  A1["승인 카드 다음부터 묻지 않기"] --> S4[("browser_allows irreversible")]
  S3 --> R1["다음 브라우저 작업"]
  S4 --> R2["지우기 의도 판정 by_approval"]"""
B_MD = "## 습관 저장 구조\n\n| 종류 | 저장 |\n|---|---|\n| 지우기 승인 기억 | browser_allows irreversible |\n\n```mermaid\n" + B_SRC + "\n```\n"
ASK = "그림의 「승인 카드 다음부터 묻지 않기」 부분 설명해 줘"
B_STEPS = [
    {"say": "승인 카드에서 다음부터 묻지 않기를 고르면 지우기 승인이 기억돼요.", "focus": ["A1", "S4", "A1-->S4"]},
    {"say": "그 기억은 지우기 의도 판정에서 승인으로 쓰여요.", "focus": ["S4", "R2", "S4-->R2"]},
]
SCRIPT = {ASK: {"call": "explain_diagram", "args": {"title": "지우기 승인 기억", "diagram": 0, "steps": B_STEPS}}}


# ---- 그림 목록의 꼴 ------------------------------------------------------------------------------
def test_engine_diagrams_same_shape_as_tool_result():
    views = engine_diagrams(B_MD)
    # 도구 결과(engines.register_tools)와 같은 꼴 · 같은 번호
    assert views == [{"index": i, "title": b["title"], **engine_view(outline(b["src"]))} for i, b in enumerate(diagram_blocks(B_MD))]
    [v] = views
    assert v["index"] == 0 and v["kind"] == "flowchart" and v["title"] == "습관 저장 구조"
    assert "A1=승인 카드 다음부터 묻지 않기" in v["nodes"] and "S4=browser_allows irreversible" in v["nodes"] and "A1-->S4" in v["edges"]
    assert engine_diagrams("표만 있는 본문\n\n| a |\n|---|\n") == [] and engine_diagrams("") == []


def test_last_diagram_md_and_note():
    items = [{"md": B_MD}, {"md": "표만 | a |"}, {"type": "user", "text": "x"}]
    assert last_diagram_md(items) == B_MD and last_diagram_md([{"md": "글"}]) == "" and last_diagram_md([]) == ""
    assert diagrams_note([]) == ""
    note = diagrams_note(engine_diagrams(B_MD))
    assert note.startswith("\n" + DIAGRAMS_MARK) and "소리 내어 읽지 않는다" in note
    assert json.loads(note.split("diagrams=", 1)[1]) == engine_diagrams(B_MD)  # 목록은 JSON 그대로


# ---- 앞단: say --md 본문의 그림 → 엔진의 그림 목록 → explain_diagram -------------------------------------
@pytest.fixture
def sf_cfg(cfg, tmp_path):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    cfg.fake_cps = 60.0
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


def _texts(rt) -> list[str]:
    out = []
    for m in rt.context.get_messages():
        c = m.get("content") if isinstance(m, dict) else None
        if isinstance(c, str):
            out.append(c)
        elif isinstance(c, list):
            out.append(" ".join(p.get("text", "") for p in c if isinstance(p, dict)))
    return out


def _logs(cfg) -> list[dict]:
    return [json.loads(x) for f in (cfg.voice_dir / "log").glob("*.jsonl") for x in f.read_text().splitlines()]


async def test_say_body_diagram_is_registered_and_explainable(sf_cfg):
    """녹화 재현: 오케스트레이터 say --md(그림 B · 단계 없음) → 「그림의 「…」 부분 설명해 줘」 → B 의 A1 을 짚는 계획."""
    rt, sent = await started(sf_cfg)
    try:
        await rt.dispatcher.submit(make_item("습관은 네 곳에 나뉘어 있어요.", ref="V-1220-01", md=B_MD))
        assert await wait_for(lambda: any(b["text"] == "습관은 네 곳에 나뉘어 있어요." for b in rt.bot_lines), 8)
        # 대화의 그림 목록에 들었고(explain_diagram 이 고르는 곳), 엔진은 알림 끝에서 그 번호 · 요소 id 를 받았다
        assert [d["src"] for d in rt.diagrams] == [B_SRC]
        [notice] = [t for t in _texts(rt) if t.startswith(NOTICE_MARK)]
        assert DIAGRAMS_MARK in notice and "A1=승인 카드 다음부터 묻지 않기" in notice and '"index":0' in notice
        assert "diagrams=" not in rt.bot_lines[0]["text"]  # 목록은 읽지 않는다(fake 는 알림 글만 읽음)
        assert [r.get("diagrams") for r in _logs(sf_cfg) if r["kind"] == "say"] == [1]
        # 사람이 무대의 노드를 눌러 묻는다 — 어느 요소인지는 엔진(여기서는 대본)이 판단
        await rt.user_says(ASK)
        assert await wait_for(lambda: rt.explainer.history, 15)
        [ex] = [r["result"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert ex["ok"] and ex["diagram"] == 0 and ex["notes"] == []
        [plan] = [m for m in sent if m["type"] == "plan"]
        assert plan["src"] == B_SRC and plan["steps"][0]["focus"] == ["A1", "S4", "A1-->S4"]
        assert [m["step"] for m in sent if m["type"] == "focus"] == [0, 1]
        assert rt.explainer.history[-1]["reason"] == "done" and rt.explainer.history[-1]["mismatch"] == 0
    finally:
        await rt.stop()


async def test_say_body_without_diagram_adds_no_list(sf_cfg):
    rt, _sent = await started(sf_cfg)
    try:
        await rt.dispatcher.submit(make_item("표만 정리했어요.", ref="V-1220-02", md="| a | b |\n|---|---|\n| 1 | 2 |"))
        assert await wait_for(lambda: rt.bot_lines, 8)
        [notice] = [t for t in _texts(rt) if t.startswith(NOTICE_MARK)]
        assert DIAGRAMS_MARK not in notice and rt.diagrams == []
        assert [r.get("diagrams") for r in _logs(sf_cfg) if r["kind"] == "say"] == [0]
    finally:
        await rt.stop()


async def test_pending_body_diagrams_in_opening(sf_cfg):
    """녹화의 실제 길: V-1220-01 은 끊긴 사이에 와서 연결 첫마디(쌓인 알림)로 전해졌다."""
    pending = [make_item("받았어요 — 조사를 시작해요.", ref="V-1220-02"), make_item("", ref="V-1220-01", md=B_MD)]
    rt, _sent = await started(sf_cfg, pending=pending)
    try:
        first = _texts(rt)[0]
        assert first.startswith(NOTICE_MARK) and DIAGRAMS_MARK in first and "S4=browser_allows irreversible" in first
        rt.remember_diagram(pending[1]["md"], "")  # 앱의 _ready 와 같은 순서(화면에 알림을 보내며 기억)
        assert await wait_for(lambda: rt.bot_lines, 8)
        assert "diagrams=" not in rt.bot_lines[0]["text"]
        await rt.user_says(ASK)
        assert await wait_for(lambda: rt.explainer.history, 15)
        [plan_src] = [r["result"]["diagram"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert plan_src == 0 and rt.stage_diagram["src"] == B_SRC
    finally:
        await rt.stop()


def test_opening_list_matches_what_ready_remembers(sf_cfg):
    """쌓인 알림이 여럿 — 단계가 있는 마지막 알림의 본문을 _ready 가 마지막으로 기억하므로 첫마디 목록도 그것(spec-check ⚠ 같은 번호)."""
    other = B_MD.replace("A1[", "X9[").replace("A1 -->", "X9 -->")
    pending = [make_item("", ref="V-1", md=B_MD, steps=[{"say": "하나", "focus": ["A1"]}]), make_item("", ref="V-2", md=other)]
    rt = VoiceRuntime(sf_cfg, "me@example.invalid", pending=pending)
    first = _texts(rt)[0]
    assert "A1=승인 카드 다음부터 묻지 않기" in first and "X9=" not in first
    rt2 = VoiceRuntime(sf_cfg, "me@example.invalid", pending=[make_item("", ref="V-1", md=B_MD), make_item("", ref="V-2", md=other)])
    assert "X9=승인 카드 다음부터 묻지 않기" in _texts(rt2)[0]  # 단계가 없으면 그림이 든 마지막 본문


async def test_resume_keeps_last_diagram_body(sf_cfg):
    """끊었다 다시 이어도(새로 고침 · 네트워크) 화면이 「그림 다시 열기」로 둔 마지막 그림을 짚을 수 있다."""
    resume = [{"type": "user", "text": "습관 어떻게 저장돼?", "via": "voice"},
              {"type": "notice", "text": "습관은 네 곳에 나뉘어 있어요.", "ref": "V-1220-01", "md": B_MD},
              {"type": "doc", "title": "열린 change", "md": "| a |\n|---|\n| 1 |"},  # 뒤에 표만 든 본문이 와도 그림은 그대로
              {"type": "bot", "text": "화면에 정리해 뒀어요."}]
    rt, _sent = await started(sf_cfg, resume=resume)
    try:
        assert [d["src"] for d in rt.diagrams] == [B_SRC] and rt.stage_diagram is None and rt.stage_last["src"] == B_SRC  # 무대 그림은 stage_last
        assert DIAGRAMS_MARK in rt.resume_text and "A1=승인 카드 다음부터 묻지 않기" in rt.resume_text
        await rt.user_says(ASK)
        assert await wait_for(lambda: rt.explainer.history, 15)
        [ex] = [r["result"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert ex["ok"] and ex["diagram"] == 0
    finally:
        await rt.stop()


async def test_session_renewal_keeps_the_list(sf_cfg):
    """55분 세션 잇기 — 새 세션 지시문의 요약 끝에도 지금 그림 목록(같은 번호)을 붙인다(spec-check A2-2)."""
    rt, _sent = await started(sf_cfg)
    try:
        assert DIAGRAMS_MARK not in rt.renewal_summary()  # 그림이 없으면 붙이지 않음
        rt.remember_diagram(B_MD, "")
        s = rt.renewal_summary()
        assert DIAGRAMS_MARK in s and "A1=승인 카드 다음부터 묻지 않기" in s and '"index":0' in s
        assert json.loads(s.split("diagrams=", 1)[1]) == engine_diagrams(B_MD)
        # 「이 대화 지우기」 뒤에는 목록을 잊는다 — 잇기 요약에 다시 들지 않고 explain_diagram 도 그림이 없다고 함(spec-check)
        await rt.reset_conversation()
        assert rt.diagrams == [] and DIAGRAMS_MARK not in rt.renewal_summary()
        assert rt._on_explain({"steps": [{"say": "x", "focus": ["A1"]}]})["ok"] is False
    finally:
        await rt.stop()


async def test_say_body_with_board_lists_the_board(sf_cfg):
    """say --md(그림) --board — 무대에 남는 보드 보기가 목록이다: 엔진 알림의 목록과 앞단의 목록이 같은 번호(spec-check A1-2)."""
    rt, sent = await started(sf_cfg)
    try:
        await rt.dispatcher.submit(make_item("칸반으로 정리했어요.", ref="V-1220-05", md=B_MD, board={"view": "kanban"}))
        assert await wait_for(lambda: any(b["text"] == "칸반으로 정리했어요." for b in rt.bot_lines), 10)
        assert rt.diagrams[0].get("board") and rt.diagrams[0]["src"].startswith("board:")
        [notice] = [t for t in _texts(rt) if t.startswith(NOTICE_MARK)]
        [v] = json.loads(notice.split("diagrams=", 1)[1])
        assert v["index"] == 0 and v["kind"] == "board-kanban" and "nodes" not in v
        assert any(e.startswith("col:검수 대기=") for e in v["elements"])  # show_board 결과와 같은 「id=이름표」
        assert v == rt.diagram_views()[0]
    finally:
        await rt.stop()


def test_pending_board_adds_no_list_to_opening(sf_cfg):
    """쌓인 알림에 보드 보기가 있으면 첫마디에 목록을 붙이지 않는다 — 보드는 _ready 가 그때 만들어 요소를 아직 모름."""
    rt = VoiceRuntime(sf_cfg, "me@example.invalid", pending=[make_item("", ref="V-1", md=B_MD), make_item("", ref="V-2", board={"view": "kanban"})])
    assert DIAGRAMS_MARK not in _texts(rt)[0]


async def test_session_renewal_list_for_a_board(sf_cfg):
    """무대의 「지금 그림」이 보드 보기면 세션 잇기 요약에 목록을 싣지 않는다(대화 맥락을 풀면 그 change 가 요약에서 빠져야 함 — convctx).
    알림 목록 꼴(diagram_views)은 show_board 결과와 같은 요소."""
    rt, _sent = await started(sf_cfg)
    try:
        rt.diagrams = [{"src": "board:kanban", "title": "칸반", "board": True,
                        "outline": {"kind": "board-kanban", "ids": ["col:검수 대기", "card:notes/login-fix"], "nodes": [], "edges": [],
                                    "groups": [], "messages": []}}]
        assert DIAGRAMS_MARK not in rt.renewal_summary()
        assert rt.diagram_views() == [{"index": 0, "title": "칸반", "kind": "board-kanban", "elements": ["col:검수 대기", "card:notes/login-fix"]}]
    finally:
        await rt.stop()


async def test_no_id_found_is_told_to_the_engine(sf_cfg):
    """한 단계의 요소를 고른 그림에서 하나도 못 찾으면 그 단계는 강조 없이 말하고(focus []), 엔진은 notes 로 안다."""
    rt, sent = await started(sf_cfg)
    try:
        rt.remember_diagram(B_MD, "")
        res = rt._on_explain({"diagram": 0, "steps": [{"say": "터널은 설정을 감싸요.", "focus": ["Tunnel", "RemoteGate"]},
                                                      {"say": "지우기 승인 기억이에요.", "focus": ["S4"]}]})
        assert res["ok"] and any("그림에 없는 요소 Tunnel, RemoteGate" in n for n in res["notes"])
        assert not any("하나도 찾지 못해" in n for n in res["notes"])  # 다른 단계(S4)는 찾음
        assert await wait_for(lambda: rt.explainer.history, 10)
        [plan] = [m for m in sent if m["type"] == "plan"]
        assert [s["focus"] for s in plan["steps"]] == [[], ["S4"]]
        # 계획의 어느 단계도 이 그림에서 짚을 요소가 없음 — 고른 그림이 틀렸을 수 있다고 엔진에 알림
        res2 = rt._on_explain({"diagram": 0, "steps": [{"say": "터널", "focus": ["Tunnel"]}, {"say": "게이트", "focus": ["RemoteGate"]}]})
        assert res2["ok"] and any("diagram 0" in n and "하나도 찾지 못해" in n for n in res2["notes"])
        assert await wait_for(lambda: len(rt.explainer.history) == 2, 10)
    finally:
        await rt.stop()


# ---- 화면(stage.js): 계획은 자기 그림에 묶임 · 못 찾으면 흐리게 하지 않음 ---------------------------------------
@pytest.fixture(scope="module")
def stage_page():
    pw = pytest.importorskip("playwright.sync_api")

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(WEB)))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    p = pw.sync_playwright().start()
    try:
        browser = p.chromium.launch()
    except Exception as e:  # 브라우저가 깔려 있지 않으면 건너뜀(화면 시험 tests/e2e 가 본다)
        p.stop()
        srv.shutdown()
        pytest.skip(f"chromium 없음: {e}")
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html")  # 앞단 없이 정적 화면만(접속 확인은 실패해도 무대는 있음)
    page.wait_for_function("() => window.__stage && window.__voiceUI")
    yield page
    browser.close()
    p.stop()
    srv.shutdown()


A_SRC = 'flowchart LR\n  PWA["PWA 음성 페이지"] --> GW["음성 앞단"]\n  GW --> ENG["엔진"]\n  GW --> TOOLS["공장 도구"]'
LOOK = """() => { const s = window.__stage, svg = document.querySelector('#stage svg');
  return { plan: s.plan ? s.plan.id : null, ended: s.plan ? (s.plan.ended || null) : null, step: s.step, manual: !!s.manual,
           dots: document.querySelectorAll('#stageSteps .stage-dot').length, caption: s.caption.textContent,
           badge: s.caption.dataset.step || '', dim: [...document.querySelectorAll('#stage svg g.node, #stage svg g.cluster, #stage svg g.edgeLabel, #stage svg .edgePath, #stage svg g.message, #stage svg text.messageText')].filter(e => parseFloat(getComputedStyle(e).opacity) < 1).length,  // 흐린(투명도 < 1) 요소 수 — 12-20 이후 항상 0
           spot: !!(svg && svg.classList.contains('vf-spot')),
           on: [...document.querySelectorAll('#stage svg g.node.vf-on')].map(g => g.getAttribute('data-id')),
           explaining: s.root.classList.contains('explaining') }; }"""


def _reset_and_explain_a(page):
    """그림 A 를 2단계까지 설명하고 끝낸 뒤 점 2 로 다시 봄(녹화 앞의 상태)."""
    page.evaluate("""async (A) => { const s = window.__stage; s.reset();
      await s.offer(A, '그림 A', { force: true });
      s.setPlan({ id: 'P-a', title: 'A', src: A + '\\n', steps: [{ say: '하나', focus: ['PWA'] }, { say: 'A 의 둘째 단계', focus: ['GW', 'ENG'] }] });
      if (s.drawing) await s.drawing;
      await s.focus('P-a', 0); await s.focus('P-a', 1); s.endPlan('P-a', 'done');
      document.querySelectorAll('#stageSteps .stage-dot')[1].click(); }""", A_SRC)
    return page.evaluate(LOOK)


def test_new_diagram_drops_previous_plan(stage_page):
    before = _reset_and_explain_a(stage_page)
    assert before["plan"] == "P-a" and before["manual"] and before["badge"] == "2 / 2" and before["dim"] == 0 and before["on"]  # 녹화 앞의 상태 — 강조만, 흐림 없음
    stage_page.evaluate("async (B) => { await window.__stage.offer(B, '그림 B'); if (window.__stage.drawing) await window.__stage.drawing; }", B_SRC)
    after = stage_page.evaluate(LOOK)
    assert after == {**after, "plan": None, "step": -1, "manual": False, "dots": 0, "caption": "", "badge": "", "dim": 0,
                     "spot": False, "on": [], "explaining": False}, after
    # 늦게 온 앞 계획의 단계 · 끝 알림은 버려진다(번호가 다름)
    stage_page.evaluate("async () => { await window.__stage.focus('P-a', 1); window.__stage.endPlan('P-a', 'done'); }")
    assert stage_page.evaluate(LOOK)["dim"] == 0 and stage_page.evaluate(LOOK)["caption"] == ""


def test_running_plan_dropped_when_other_diagram_arrives(stage_page):
    """설명 중(끝나지 않음)에 다른 그림이 오면 — 그린 뒤 앞 단계를 새 그림에 다시 입히지 않는다(옛 draw 의 _explaining 길)."""
    stage_page.evaluate("""async (A) => { const s = window.__stage; s.reset(); await s.offer(A, 'A', { force: true });
      s.setPlan({ id: 'P-r', title: 'A', src: A, steps: [{ say: '하나', focus: ['PWA'] }, { say: '둘', focus: ['GW'] }] });
      if (s.drawing) await s.drawing; await s.focus('P-r', 1); }""", A_SRC)
    assert stage_page.evaluate(LOOK)["explaining"]
    stage_page.evaluate("async (B) => { await window.__stage.offer(B, 'B'); }", B_SRC)
    after = stage_page.evaluate(LOOK)
    assert after["plan"] is None and after["dim"] == 0 and after["dots"] == 0 and not after["explaining"], after


def test_same_diagram_keeps_plan(stage_page):
    """같은 그림을 다시 띄우거나(같은 본문 · 크게 보기) 밤 테마로 다시 그려도 그 계획 · 다시 보던 단계는 그대로."""
    _reset_and_explain_a(stage_page)
    stage_page.evaluate("async (A) => { const s = window.__stage; await s.offer(A, '그림 A', { force: true }); await s.redraw(); }", A_SRC)
    look = stage_page.evaluate(LOOK)
    assert look["plan"] == "P-a" and look["badge"] == "2 / 2" and look["dots"] == 2 and set(look["on"]) == {"GW", "ENG"}, look


def test_step_with_no_found_id_dims_nothing(stage_page):
    """한 단계의 요소를 이 그림에서 하나도 못 찾으면 흐리게 하지 않는다 — 자막은 그 단계, 찾지 못한 id 는 stats 에."""
    stage_page.evaluate("""async (B) => { const s = window.__stage; s.reset(); await s.offer(B, 'B', { force: true });
      s.setPlan({ id: 'P-u', title: 'B', src: B, steps: [{ say: '터널', focus: ['Tunnel', 'RemoteGate'] }, { say: '빈 단계', focus: [] },
                                                           { say: '지우기 승인', focus: ['S4'] }] });
      if (s.drawing) await s.drawing; await s.focus('P-u', 0); }""", B_SRC)
    look = stage_page.evaluate(LOOK)
    assert look["dim"] == 0 and not look["spot"] and look["caption"] == "터널" and look["badge"] == "1 / 3", look
    stats = stage_page.evaluate("() => window.__stage.stats()")
    assert stats["steps"][0]["missing"] == ["Tunnel", "RemoteGate"] or stats["steps"][0]["applied"] is False
    stage_page.evaluate("async () => { await window.__stage.focus('P-u', 1); }")
    assert stage_page.evaluate(LOOK)["dim"] == 0  # 요소 없는 단계(개요)도 흐리게 하지 않음(강조도 없음)
    stage_page.evaluate("async () => { await window.__stage.focus('P-u', 2); }")
    look = stage_page.evaluate(LOOK)
    assert look["on"] == ["S4"] and look["dim"] == 0  # 찾으면 그 요소만 강조 — 나머지는 흐리게 하지 않고 평소 모습


def test_focus_never_dims_others(stage_page):
    """V-1220-no-dim — 짚지 않는 요소는 흐리게 하지 않는다(투명도 1 · vf-dim 클래스 없음), 짚은 요소는 강조(vf-on · 굵은 강조 테두리)."""
    _reset_and_explain_a(stage_page)
    r = stage_page.evaluate("""() => { const svg = document.querySelector('#stage svg');
      const nodes = [...svg.querySelectorAll('g.node')];
      const on = nodes.filter(n => n.classList.contains('vf-on')), off = nodes.filter(n => !n.classList.contains('vf-on'));
      const sw = (n) => parseFloat(getComputedStyle(n.querySelector('rect,polygon,circle,path')).strokeWidth);
      return { spot: svg.classList.contains('vf-spot'), on: on.length, off: off.length, dimClass: svg.querySelectorAll('.vf-dim').length,
               offOpacity: off.map(n => getComputedStyle(n).opacity), onOpacity: on.map(n => getComputedStyle(n).opacity),
               onStroke: on.map(sw), offStroke: off.map(sw) }; }""")
    assert r["spot"] and r["on"] >= 1 and r["off"] >= 1 and r["dimClass"] == 0, r
    assert all(o == "1" for o in r["offOpacity"] + r["onOpacity"]), r
    assert min(r["onStroke"]) > max(r["offStroke"]), r  # 짚은 쪽이 더 굵게 — 흐림 없이도 구분
