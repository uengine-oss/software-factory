"""대화 이어 붙이기 · 새 그림 그리기 · 끊긴 세션의 설명(V-1219-08 재작업, 12-19 두 번째 녹화).

- 연결이 끊겨도(끊기 · 새로 고침 · 네트워크 · 10분 비활동) 화면은 앞 대화를 다시 그리고(GET /api/history), 엔진은 새 연결 지시문에
  앞 대화 요약을 받는다(세션 잇기와 같은 꼴). 보관은 마지막 말 뒤 VOICE_HISTORY_HOURS, 「대화 지우기」로 바로 지운다.
- 장부 문서에 없는 새 그림은 ask_orchestrator(want=diagram)로 작업 채팅에 넘긴다(그림 + 단계는 say --md --steps 로 옴).
- 끊긴 세션의 그림 설명은 멈춘다(끊긴 뒤에도 단계를 넣고 12초씩 기다렸음).
"""
import asyncio
import json
import os
import stat

from fastapi.testclient import TestClient

from voicefront.app import Front, create_app
from voicefront.front import VoiceRuntime
from voicefront.history import MAX_ITEMS, ConversationLog, ConversationStore, resume_summary
from voicefront.prompts import RESUME_HEAD, STEP_MARK

MD = "## 구조\n\n```mermaid\nflowchart LR\n  A[\"앞단\"] --> B[\"엔진\"]\n```\n"


class Clock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


# ---- 기록 파일 ---------------------------------------------------------------------------------------
def test_store_appends_folds_plan_end_and_keeps_0600(tmp_path):
    clock = Clock()
    st = ConversationStore(tmp_path, hours=12, now=clock)
    log = ConversationLog(st, "me@example.invalid")
    log.user("voice-front 구조 그림으로 설명해 줘", "voice")
    log.record({"type": "doc", "title": "설계 · 구조", "md": MD})
    log.record({"type": "plan", "id": "P-1", "title": "구조", "steps": [{"say": "하나", "focus": ["A"]}], "src": "flowchart LR\n A-->B",
                "diagram_title": "구조", "n": 1})
    log.record({"type": "bot", "text": "하나", "plan": "P-1", "step": 0})  # 단계 말 — 설명 줄에 이미 있음
    log.record({"type": "focus", "plan": "P-1", "step": 0})  # 다시 그릴 것이 아님
    log.record({"type": "focus-end", "plan": "P-1", "reason": "done"})
    log.record({"type": "bot", "text": "더 궁금한 것 있으세요?"})
    log.record({"type": "usage", "session_usd": 1})  # 다시 그릴 것이 아님
    log.record({"type": "receipt", "id": "V-1219-08", "duplicate": False})
    items = st.load("me@example.invalid")
    assert [i["type"] for i in items] == ["user", "doc", "plan", "bot", "receipt"]
    assert items[2]["ended"] == "done" and items[2]["src"].startswith("flowchart") and "n" not in items[2]
    assert items[3]["text"] == "더 궁금한 것 있으세요?" and all(i["at"] == clock.t for i in items)
    f = st.path("me@example.invalid")
    assert stat.S_IMODE(os.stat(f).st_mode) == 0o600 and "me@example" not in f.name  # 파일 이름에 계정이 드러나지 않음
    assert st.load("other@example.invalid") == []  # 사람마다 따로


def test_store_masks_secrets_and_expires_after_hours(tmp_path):
    clock = Clock()
    st = ConversationStore(tmp_path, hours=2, now=clock)
    st.append("me", {"type": "bot", "text": "키는 sk-proj-ABCDEFGHIJKLMNOPQRSTUVWX1234 이에요"})
    [it] = st.load("me")
    assert "sk-proj-ABCDEFGHIJKLMNOPQRSTUVWX1234" not in it["text"]
    clock.t += 2 * 3600 + 1  # 마지막 말 뒤 보관 시간이 지나면 새 대화
    assert st.load("me") == [] and not st.path("me").exists()
    off = ConversationStore(tmp_path, hours=0, now=clock)  # 0 = 남기지 않음
    off.append("me", {"type": "user", "text": "x"})
    assert not off.path("me").exists() and off.load("me") == []


def test_sweep_removes_expired_files_and_everything_when_off(tmp_path):
    clock = Clock()
    st = ConversationStore(tmp_path, hours=2, now=clock)
    st.append("a", {"type": "user", "text": "오래된 것"})
    st.append("b", {"type": "user", "text": "새것"})
    old = clock.t - 3 * 3600
    os.utime(st.path("a"), (old, old))  # a 는 3시간 전에 마지막으로 씀
    assert st.sweep() == 1 and not st.path("a").exists() and st.path("b").exists()
    assert ConversationStore(tmp_path, hours=0, now=clock).sweep() == 1 and not st.path("b").exists()  # 0 = 끔 → 남은 것도
    st.append("c", {"type": "user", "text": "x"})
    Front(type("C", (), {"voice_dir": tmp_path, "history_hours": 0, "say_queue": tmp_path / "q.jsonl"})())  # 띄울 때 쓸어 냄
    assert not st.path("c").exists()


def test_store_keeps_recent_items_and_cut_plans(tmp_path):
    st = ConversationStore(tmp_path, hours=12, now=Clock())
    st.append("me", {"type": "plan", "id": "P-9", "title": "끊긴 설명", "steps": []})  # 끝 알림 없이 끊김
    for i in range(MAX_ITEMS * 2 + 5):
        st.append("me", {"type": "user", "text": f"말 {i}", "via": "voice"})
    items = st.load("me")
    assert len(items) == MAX_ITEMS and items[-1]["text"] == f"말 {MAX_ITEMS * 2 + 4}"
    assert len(st.path("me").read_text().splitlines()) == MAX_ITEMS  # 긴 파일은 접은 것만 남김
    st2 = ConversationStore(tmp_path / "b", hours=12, now=Clock())
    st2.append("me", {"type": "plan", "id": "P-9", "title": "끊긴 설명", "steps": []})
    assert st2.load("me")[0]["ended"] == "cut"


def test_resume_summary_has_recent_turns_docs_and_plans():
    items = [{"type": "user", "text": f"질문 {i}"} for i in range(14)] + [
        {"type": "bot", "text": "답이에요"}, {"type": "doc", "title": "notes/x · design · 구조"},
        {"type": "plan", "id": "P-1", "title": "구조 설명", "diagram_title": "구조", "steps": [{}, {}], "ended": "interrupted"},
        {"type": "notice", "text": "운영 배포가 끝났어요", "ref": "V-1219-09"}]
    s = resume_summary(items, RESUME_HEAD)
    assert s.startswith(RESUME_HEAD) and "- 사람: 질문 13" in s and "질문 3" not in s  # 최근 10차례
    assert "- 앞단: 답이에요" in s and "notes/x · design · 구조" in s and "「구조 설명」(그림 「구조」, 2단계 · interrupted)" in s
    assert "V-1219-09" in s and resume_summary([], RESUME_HEAD) == ""


# ---- 세션(fake 엔진 · 실제 파이프라인) ---------------------------------------------------------------------
async def started(cfg, **kw):
    rt = VoiceRuntime(cfg, "me@example.invalid", **kw)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        rt.history.record(data)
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


async def wait_for(cond, timeout=10.0):
    t = 0.0
    while not cond() and t < timeout:
        await asyncio.sleep(0.05)
        t += 0.05
    return cond()


async def test_new_connection_carries_the_previous_conversation(cfg):
    """앞 연결에서 한 말이 기록에 남고, 다음 연결의 엔진 지시문에 요약으로 들어간다 — 엔진이 「아까」를 안다."""
    store = ConversationStore(cfg.voice_dir, hours=12)
    rt, _ = await started(cfg, history=ConversationLog(store, "me@example.invalid"))
    try:
        await rt.user_says("지금 뭐 돌고 있어?")
        assert await wait_for(lambda: len(rt.bot_lines) >= 1)
    finally:
        await rt.stop()
    items = store.load("me@example.invalid")
    assert [i["type"] for i in items][:2] == ["user", "bot"] and items[0]["text"] == "지금 뭐 돌고 있어?"
    rt2, _ = await started(cfg, history=ConversationLog(store, "me@example.invalid"), resume=items)
    try:
        carried = rt2.engine.llm.carried
        assert carried.startswith(RESUME_HEAD) and "- 사람: 지금 뭐 돌고 있어?" in carried
        await rt2.user_says("아까 뭐 물어봤지?")
        assert await wait_for(lambda: rt2.bot_lines and "지금 뭐 돌고 있어?" in rt2.bot_lines[-1]["text"])
        assert "- 사람: 지금 뭐 돌고 있어?" in rt2.renewal_summary()  # 55분 잇기 요약에도 이어 받은 차례
        log = [json.loads(x) for f in (cfg.voice_dir / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        assert [r for r in log if r["kind"] == "session-resume"][0]["turns"] >= 2
        # 「대화 지우기」 — 이어 받은 차례 · 지시문 요약을 비우고 엔진은 빈 문맥의 새 세션으로
        await rt2.reset_conversation()
        assert rt2.engine.llm.carried == "" and rt2.engine.llm.renewed[-1] == "" and rt2.carried == []
        await rt2.user_says("아까 뭐 물어봤지?")
        assert await wait_for(lambda: rt2.bot_lines and rt2.bot_lines[-1]["text"] == "앞 대화가 없어요.")
    finally:
        await rt2.stop()


async def test_stopping_a_session_stops_its_explanation(cfg):
    """끊긴 세션의 설명은 멈춘다(focus-end session-end) — 끊긴 뒤에 단계를 넣고 기다리지 않는다."""
    cfg.fake_cps = 2.0
    rt, sent = await started(cfg)
    rt.remember_diagram(MD, "구조")
    rt.start_explain([{"say": "앞단이 엔진에 붙어요.", "focus": ["A"]}, {"say": "둘째 단계예요.", "focus": ["B"]}], source="say")
    assert await wait_for(lambda: any(m["type"] == "focus" for m in sent))
    await rt.stop()
    assert await wait_for(lambda: rt.explainer.history)
    assert rt.explainer.history[-1]["reason"] == "session-end" and rt.explainer.history[-1]["spoken"] <= 1


# ---- 새 그림 그리기 ------------------------------------------------------------------------------------
async def test_new_diagram_request_goes_to_the_work_chat(cfg):
    rt, sent = await started(cfg)
    try:
        await rt.user_says("길 안내 흐름을 순서도로 새로 그려 줘")
        assert await wait_for(lambda: any(r["name"] == "ask_orchestrator" for r in rt.tool_results))
        [res] = [r["result"] for r in rt.tool_results if r["name"] == "ask_orchestrator"]
        # (12-20) 질문(그림 요청)이라 말에 「접수」 · 번호가 없고 결과에는 질문 번호(ref)만
        assert res["say"] == "작업 중인 채팅에서 그려 볼게요. 그려지면 화면에 띄워 단계별로 설명할게요." and res["ref"].startswith("V-")
        row = json.loads(cfg.voice_inbox.read_text().splitlines()[-1])
        assert row["kind"] == "question" and row["want"] == "diagram" and row["text"].startswith("[그림 요청] 길 안내 흐름을")
        assert await wait_for(lambda: rt.bot_lines and "그려 볼게요" in rt.bot_lines[-1]["text"])
    finally:
        await rt.stop()
    plain = rt.tools.ask_orchestrator("지금 에이전트들 뭐 해?")
    assert plain["say"] == "작업 채팅에 물어볼게요. 답이 오면 바로 띄울게요." and "want" not in json.loads(cfg.voice_inbox.read_text().splitlines()[-1])


# ---- 화면 API ---------------------------------------------------------------------------------------
def test_history_api_needs_the_key_and_clears(cfg):
    front = Front(cfg)
    front.history.append("access-key", {"type": "user", "text": "앞 대화", "via": "voice"})
    c = TestClient(create_app(front))
    assert c.get("/api/history").status_code == 401 and c.delete("/api/history").status_code == 401
    r = c.get("/api/history", headers={"X-Voice-Key": "k-test"})
    assert r.status_code == 200 and [i["text"] for i in r.json()["items"]] == ["앞 대화"] and r.json()["hours"] == 12
    assert c.delete("/api/history", headers={"X-Voice-Key": "k-test"}).json() == {"ok": True, "cleared": True}
    assert c.get("/api/history", headers={"X-Voice-Key": "k-test"}).json()["items"] == []
    assert STEP_MARK  # 단계 글 표식은 기록에 들지 않음(설명 줄이 단계를 가짐)
