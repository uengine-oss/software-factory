"""저널 TV 모드에서 묻기(voicefront/tv.py) — 여럿이 보는 화면의 대화는 물은 일 하나만 안다.

비공개 일 거절 · 다른 일과 다른 도구에 닿지 않음 · 앞 대화와 고른 카드가 섞이지 않음(실제 엔진 클래스 + 가짜 WebSocket, 유료 호출 없음) ·
답이 끝난 것을 알림 · 엔진을 쓸 수 없으면 작업 채팅에 질문으로.
"""
import asyncio
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from test_context_session_start import WHO, make_store, rt_cfg, updates  # noqa: F401
from test_brief_question import Wire
from test_dictation_direct import K, front_of, lines
from test_engine_end import until

from voicefront import tv
from voicefront.app import create_app
from voicefront.dictation import DICTATION, REALTIME, raw_handoff
from voicefront.front import VoiceRuntime
from voicefront.history import ConversationLog
from voicefront.inbox import VoiceInbox
from voicefront.tools import FactoryTools, Session

KEY, OTHER, SECRET = "notes/milestone-trip-reminders", "notes/folder-trash", "web/mobile-tabs"
NEWS = {"items": [{"at": "2026-12-17T15:00:00+09:00", "kind": "단계", "stage": "반영됨"}, {"at": "2026-12-17T14:00:00+09:00", "kind": "결과물", "ref": "영상:yt:x", "name": "데모 영상"}]}


def put_news(state, **by):
    p = state / "snapshot.json"
    snap = json.loads(p.read_text(encoding="utf-8"))
    for c in snap["changes"]:
        c["news"] = by.get(c["key"], NEWS if c["key"] in (KEY, OTHER) else {"private": True, "items": []})
        if c["key"] == by.get("bare"):
            del c["news"]
    p.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")


def board_of(cfg, key=KEY):
    return tv.OpenBoard(cfg.state_dir, repos_file=cfg.repos_file, key=key)


def ticket(cfg, question="무엇이 좋아지나요?"):
    return {"key": KEY, "question": question, "item": board_of(cfg).item()}


async def run_tv(cfg, **kw):
    rt = VoiceRuntime(cfg, WHO, tv=ticket(cfg), **kw)
    rt.start()
    for _ in range(100):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.3)
    return rt


def test_ask_takes_only_news_on_the_journal(cfg, state):
    put_news(state, bare=OTHER)
    f = front_of(cfg)
    c = TestClient(create_app(f))
    ask = lambda **b: c.post("/api/tv/ask", headers=K, json={"question": "무엇이 좋아지나요?", **b})  # noqa: E731
    assert c.post("/api/tv/ask", json={"key": KEY, "question": "x"}).status_code == 401
    assert ask(key=KEY).json() == {"ok": True, "how": "talk"}
    # 비공개 · 소식 칸이 없음 · 없는 일 · 이름만 비슷한 것 — 같은 말로 거절(있는지도 알려 주지 않음)
    said = {(r.status_code, r.json()["detail"]) for r in (ask(key=SECRET), ask(key=OTHER), ask(key="notes/none"), ask(key="milestone"), ask(key=""))}
    assert said == {(404, "이 소식은 여기서 물어볼 수 없어요.")}
    assert ask(key=KEY, question=" ").status_code == 400 and ask(key=KEY, question="가" * 301).status_code == 400
    assert lines(cfg) == []
    # 표는 그 사람의 그 화면에만
    assert f.tv.take("other") is None and f.tv.take("access-key", "b") is None
    assert f.tv.take("access-key") == {"key": KEY, "question": "무엇이 좋아지나요?"}


async def test_a_connection_without_its_question_is_refused(cfg, state, monkeypatch):
    """묻기 연결이 맞는 물음을 찾지 못하면 보통 대화로 열리지 않는다 — 여럿 앞에서 앞 대화와 쌓인 알림이 읽히지 않게."""
    put_news(state)
    f = front_of(cfg)
    f.file_queue.push({"id": "S-9", "text": "비공개 일이 끝났어요", "ref": "", "urgent": False})
    opened = []

    async def open_session(*a, **kw):
        opened.append(kw.get("tv"))

    monkeypatch.setattr(f, "open_session", open_session)
    c = TestClient(create_app(f))
    offer = lambda q="?tv=a": c.post("/api/offer" + q, headers=K, json={"sdp": "x", "type": "offer"}).status_code  # noqa: E731
    ask = lambda screen="a": c.post("/api/tv/ask", headers=K, json={"key": KEY, "question": "q", "screen": screen}).json()["how"]  # noqa: E731
    assert offer() == 409  # 물은 것이 없음
    assert ask() == "talk" and offer("?tv=b") == 409  # 다른 화면이 물은 것
    got = await tv.claim(f, "access-key", "a")
    assert got["question"] == "q" and got["item"]["key"] == KEY and await tv.claim(f, "access-key", "a")  # WebRTC 다음에 WebSocket 으로 한 번 더
    assert ask("b") == "talk"  # 첫 화면의 물음은 이미 연결했다
    assert ask("b") == "talk"
    put_news(state, **{KEY: {"private": True, "items": []}})  # 묻고 연결하는 사이 비공개가 됨
    assert offer("?tv=b") == 409
    put_news(state)
    assert ask("b") == "talk"
    f.runtime = SimpleNamespace(alive=True, who="someone-else", tv=None)  # 그 사이 다른 사람이 이야기를 시작함
    assert offer("?tv=b") == 409
    f.runtime = None
    t = c.post("/api/ws-ticket", headers=K).json()["ticket"]
    with pytest.raises(WebSocketDisconnect) as e, c.websocket_connect(f"/api/ws?t={t}&tv=c", headers={"origin": "http://testserver"}):
        pass
    assert e.value.code == 4409
    now = tv.time.monotonic()
    monkeypatch.setattr(tv.time, "monotonic", lambda: now + tv.TICKET_SECS + 1)
    assert offer("?tv=b") == 409  # 60초가 지남
    assert opened == [] and [x["id"] for x in f.file_queue.peek()] == ["S-9"]


def test_two_screens_and_a_busy_line_do_not_mix(cfg, state):
    put_news(state)
    f = front_of(cfg)
    c = TestClient(create_app(f))
    ask = lambda q, screen, turn="1", **b: c.post("/api/tv/ask", headers=K, json={"key": KEY, "question": q, "screen": screen, "turn": turn, **b}).json()  # noqa: E731
    assert ask("첫 화면", "a")["how"] == "talk"
    assert ask("둘째 화면", "b")["how"] == "chat"  # 첫 화면이 아직 연결을 열지 않았다 — 그 물음을 덮지 않는다
    assert ask("첫 화면 다시", "a", "2")["how"] == "talk" and f.tv.take("access-key", "a")["question"] == "첫 화면 다시"
    # 다른 사람이 AI CTO 와 이야기하는 중이면 끊지 않는다
    f.runtime = SimpleNamespace(alive=True, who="someone-else", tv=None)
    assert ask("이야기 중", "a", "3")["how"] == "chat"
    f.runtime = SimpleNamespace(alive=True, who="access-key", tv=None)
    assert ask("내 대화", "a", "4")["how"] == "talk"
    # 같은 물음을 두 번 보내도 작업 채팅에는 한 줄
    n = len(lines(cfg))
    assert ask("두 번", "a", "5", to="chat")["id"] == ask("두 번", "a", "5", to="chat")["id"] and len(lines(cfg)) == n + 1
    assert ask("두 번", "a", "6", to="chat")["how"] == "chat" and len(lines(cfg)) == n + 2  # 다시 물은 것은 다른 물음
    f.runtime = None


def test_ticket_expires(monkeypatch):
    t = tv.Tickets()
    t.put("a", KEY, "q")
    now = tv.time.monotonic()
    monkeypatch.setattr(tv.time, "monotonic", lambda: now + tv.TICKET_SECS + 1)
    assert t.take("a") is None


def test_without_engine_the_question_goes_to_the_work_chat(cfg, state):
    put_news(state)
    f = front_of(cfg)
    f.history.append("access-key", {"type": "context", "key": SECRET, "title": "비공개 일", "stage": "구현 중"})  # 뒤에서 골라 둔 비공개 카드
    c = TestClient(create_app(f))
    r = c.post("/api/tv/ask", headers=K, json={"key": KEY, "question": "언제부터 쓸 수 있나요?", "to": "chat"}).json()
    [row] = lines(cfg)
    assert r["how"] == "chat" and row["id"] == r["id"] and row["kind"] == "question" and row["context"] == KEY and row["tv"] is True
    assert row["text"] == f"[맥락 {KEY}] [저널 TV] 언제부터 쓸 수 있나요?" and SECRET not in json.dumps(row, ensure_ascii=False)
    assert [it["type"] for it in f.history.load("access-key")][-2:] == ["user", "handoff"]  # 답이 오면 AI CTO 대화에서 이어짐
    cfg.codex_only = True  # 엔진을 쓰지 않는 앞단은 곧바로 작업 채팅으로
    assert c.post("/api/tv/ask", headers=K, json={"key": KEY, "question": "다시"}).json()["how"] == "chat"


async def test_tools_reach_only_that_one_item(cfg, state):
    put_news(state)
    b = board_of(cfg)
    seen = []
    t = FactoryTools(b, None, Session(WHO), audit=seen.append, only=tv.TOOLS)
    d = await t.call("change_detail", {"key": OTHER})  # 엔진이 다른 key 를 넣어도 물은 일
    assert d["ok"] and d["title"] == b.item()["title"]
    assert not {"requester", "branch", "pr", "pr_url", "record_recent", "waits", "value", "screen", "key"} & set(d)
    doc = await t.call("change_doc", {"key": OTHER, "doc": "proposal"})
    assert "screen" not in doc and "source" not in doc and (not doc["ok"] or doc["title"] == b.item()["title"])
    for name in ("record", "verify", "research"):  # 사람 이름이 섞이는 기록은 읽지 않음
        assert (await t.call("change_doc", {"doc": name}))["ok"] is False
    for name in ("status", "search_changes", "delegate", "readback", "ask_orchestrator", "show_board", "recall", "values", "route_ask"):
        assert (await t.call(name, {"query": "x"}))["ok"] is False, name
    assert {r["code"] for r in seen if r["kind"] == "tool-refused"} == {"not-here"}
    put_news(state, **{KEY: {"private": True, "items": []}})  # 묻는 사이 비공개가 되면 그때부터 아무것도
    assert (await t.call("change_detail", {}))["ok"] is False and (await t.call("change_doc", {}))["ok"] is False and b.item() is None


async def test_engine_gets_that_item_only(rt_cfg, state, tmp_path):  # noqa: F811
    """실제 엔진 클래스에 나가는 지시문 · 도구 · 첫 말 — 앞 대화 · 고른 카드 · 다른 일의 제목이 없다."""
    put_news(state)
    store = make_store(tmp_path)
    rt = await run_tv(rt_cfg, history=ConversationLog(None, WHO))
    try:
        await rt.kickoff()
        await asyncio.sleep(0.8)
        sent = json.dumps(rt_cfg.sockets[0].sent, ensure_ascii=False)
        titles = [c["title"] for c in json.loads((state / "snapshot.json").read_text(encoding="utf-8"))["changes"]]
        mine = board_of(rt_cfg).item()["title"]
        ups = updates(rt_cfg.sockets[0])
        assert ups and all(mine in u and "무엇이 좋아지는지" in u and "데모 영상" in u for u in ups)
        assert not [t for t in titles if t != mine and t in sent] and KEY not in " ".join(ups) and "앞 연결 요약" not in sent and "채팅" not in " ".join(ups).split("[화면에 나온")[1]
        tools = {t["name"] for e in rt_cfg.sockets[0].sent if e["type"] == "session.update" for t in e["session"].get("tools") or []}
        assert tools == set(tv.TOOLS)
        items = [e for e in rt_cfg.sockets[0].sent if e["type"] == "conversation.item.create"]
        assert "무엇이 좋아지나요?" in json.dumps(items, ensure_ascii=False)
        assert store.load(WHO)  # (앞 대화는 그대로 있음 — 이 대화에 싣지 않았을 뿐)
    finally:
        await rt.stop()


async def test_answer_done_and_follow_up(cfg, state, tmp_path, monkeypatch):
    put_news(state)
    p = tmp_path / "script.json"
    p.write_text(json.dumps({"무엇이 좋아지나요?": {"say": "출장 준비를 잊지 않습니다."}, "어떻게 만들었나요?": {"call": "change_doc", "args": {"doc": "proposal"}}}, ensure_ascii=False))
    cfg.fake_script = p
    rt = await run_tv(cfg)
    out = []
    monkeypatch.setattr(rt, "emit", lambda d: out.append(d) or asyncio.sleep(0))
    task = asyncio.create_task(tv.watch(rt))
    try:
        await rt.kickoff()
        await rt.wait_bot(1, 5)
        assert rt.bot_lines[0]["text"] == "출장 준비를 잊지 않습니다."
        await asyncio.sleep(1.5)
        assert [d["type"] for d in out].count("tv-done") == 1
        await rt.user_says("어떻게 만들었나요?")
        await rt.wait_bot(2, 5)
        await asyncio.sleep(1.5)
        assert [d["type"] for d in out].count("tv-done") == 2, "답마다 한 번"
        assert rt.tool_calls[0]["name"] == "change_doc"
    finally:
        await rt.stop()
        await asyncio.wait_for(task, 3)


async def test_a_report_question_in_progress_does_not_reach_the_tv_talk(cfg, state):
    """주간 보고를 보다가 물은 채 TV 모드에서 묻는다 — 빌린 방식 · 고객 비공개 장면의 물음과 답 · 쌓인 알림이 방송 화면의 대화에 실리지 않고 그대로 남는다."""
    put_news(state)
    f, me = front_of(cfg), "access-key"
    veiled = (await raw_handoff(f, me, "금고 앱은 누가 써?", "", "text", "s1", brief={"veil": True}))["id"]
    assert VoiceInbox(cfg.voice_inbox).is_hushed(veiled)
    for it in ({"type": "notice", "text": "금고는 지점장이 써요.", "ref": veiled, "md": "```mermaid\nflowchart LR\n  a[금고 열쇠] --> b[지점]\n```"},
               {"type": "bot", "text": "링크는 끄기 전까지 열려 있어요."}):
        f.history.append(me, it)
    for x in ({"id": "S-1", "text": "금고 답이 더 왔어요.", "ref": veiled}, {"id": "S-2", "text": "로그인 수정이 끝났어요.", "ref": ""}):
        f.file_queue.push(x)
    before = f.history.load(me)
    f.modes.borrow(me, REALTIME)
    await f.open_session(None, me, transport=Wire(6), tv=ticket(cfg))
    rt = f.runtime
    await until(lambda: rt.alive)
    try:
        assert rt.tv and not rt.quiet and not rt.relay and not rt.pending and not rt.carried and not rt.resume_text
        await rt.kickoff()
        await until(lambda: rt.bot_lines)
        for word in ("금고", "로그인 수정", "링크는"):
            assert word not in json.dumps(rt.context.messages, ensure_ascii=False) and not any(word in x["text"] for x in rt.bot_lines), word
        assert not rt.diagram_views() and rt.screenctx.current() is None
        assert await f.say({"id": "S-3", "text": "금고 답이 하나 더 왔어요.", "ref": veiled}) == "queued"
    finally:
        await rt.stop()
    assert [x["id"] for x in f.file_queue.peek()] == ["S-1", "S-2", "S-3"] and f.history.load(me) == before
    f.modes.give_back(me)
    f.modes.set(me, DICTATION)
    await f.open_session(None, me, transport=Wire(6))  # TV 모드를 끝내고 하던 방식으로 — 앞 대화와 알림이 그대로 이어진다
    await until(lambda: f.runtime.alive)
    try:
        assert f.runtime.relay and not f.runtime.tv and [x["id"] for x in f.runtime.pending] == ["S-1", "S-2", "S-3"] and any("금고" in (x.get("text") or "") for x in f.runtime.carried)
    finally:
        await f.runtime.stop()


async def test_say_waits_for_the_next_connection(cfg, state):
    """방송 화면에서 작업 채팅의 알림을 읽지 않는다."""
    put_news(state)
    f = front_of(cfg)
    f.runtime = rt = await run_tv(cfg)
    try:
        assert await f.say({"id": "S-1", "text": "비공개 일이 끝났어요", "ref": "", "urgent": False}) == "queued"
        assert [x["id"] for x in f.file_queue.peek()] == ["S-1"] and not rt.bot_lines
        c = TestClient(create_app(f))
        rt.who = "access-key"
        assert c.post("/api/screen", headers=K, json={"stage": {"kind": "board", "change": SECRET}}).json()["ok"] is False
        assert rt.screenctx.current() is None
        c.post("/api/context", headers=K, json={"key": SECRET})
        assert rt.convctx.current is None
    finally:
        await rt.stop()


@pytest.mark.parametrize("name", tv.TOOLS)
def test_tool_names_exist(name):
    from voicefront.tools import TOOL_SPECS

    assert name in TOOL_SPECS


JS = """
import assert from 'node:assert/strict'
import { TvTalk } from './tvtalk.js'
globalThis.document = { documentElement: { classList: { toggle() {} } } }
const made = (o = {}) => {
  const log = [], told = []
  let live = false
  const t = new TvTalk({ headers: () => ({}), postJson: async (u, b) => { log.push(b.to || 'talk'); return b.to === 'chat' ? (o.chat || { ok: true, how: 'chat' }) : (o.talk || { ok: true, how: 'talk' }) },
    connect: async () => { log.push('connect'); live = !o.refused }, hangUp: async () => { if (live) log.push('hangup'); live = false }, connected: () => live, sendText: (x) => log.push('send ' + x), rest: (was) => o.report?.push('rest ' + was), note: (x) => log.push('note ' + x), cover: () => { o.report?.push('cover'); return !!o.lent } })
  t.frame({ el: { classList: { toggle() {} } } }, true)
  return { t, log, told, ask: (k, q) => t.ask(k, q, (d) => told.push(d.state)), off: () => t.frame({ el: { classList: { toggle() {} } } }, false) }
}
const tick = () => new Promise((r) => setTimeout(r, 5))
// 묻고 답을 듣고 돌아간다 — 한 번 더 물으면 같은 연결
let m = made(); m.ask('a', 'q1'); await tick()
m.t.message({ type: 'bot', text: '연결 앞의 말' }); m.t.message({ type: 'tv-on' }); m.t.message({ type: 'bot', seq: 1, text: '답', sources: ['요청 문서'] }); m.t.message({ type: 'tv-done' })
assert.deepEqual(m.told, ['opening', 'answer', 'done'])
m.ask('a', 'q2'); await tick(); assert.deepEqual(m.log, ['talk', 'connect', 'send q2']); m.t.end(); assert.equal(m.log.at(-1), 'hangup')
// 서버가 묻기 연결을 거절 → 작업 채팅에 한 번
m = made({ refused: true }); m.ask('a', 'q'); await tick(); assert.deepEqual(m.log, ['talk', 'connect', 'chat']); assert.deepEqual(m.told, ['opening', 'handed'])
// 그새 비공개가 됨 → 남기지도 못함
m = made({ refused: true, chat: { ok: false, detail: '이 소식은 여기서 물어볼 수 없어요.' } }); m.ask('a', 'q'); await tick(); assert.equal(m.told.at(-1), 'failed')
// 키 만료 — 방송 화면에는 까닭을 띄우지 않고, 끝낸 뒤 대화 화면에 한 번
m = made(); m.ask('a', 'q'); await tick(); m.t.message({ type: 'tv-on' })
assert.equal(m.t.message({ type: 'engine-end', text: '키가 만료됐어요' }), true); m.t.message({ type: 'engine-error', text: '키가 만료됐어요' }); await tick()
assert.equal(m.told.at(-1), 'handed'); assert.ok(!m.log.some((x) => x.startsWith('note')))
m.off(); assert.deepEqual(m.log.filter((x) => x.startsWith('note')), ['note 키가 만료됐어요'])
// 켜면 뒤에서 읽던 주간 보고를 덮고, 물음 때문에 빌린 대화를 돌려줬으면 끝낸 뒤 하던 방식의 연결을 다시 연다
for (const lent of [true, false]) { const report = []; m = made({ lent, report }); assert.deepEqual(report, ['cover']); m.off(); assert.deepEqual(report, ['cover', 'rest ' + lent]) }
// 답을 기다리다 돌아가면 뒤늦은 답은 버린다
m = made(); const cut = m.ask('a', 'q'); await tick(); m.t.message({ type: 'tv-on' }); cut(); m.t.end(); m.t.message({ type: 'bot', seq: 1, text: '늦은 답' }); assert.deepEqual(m.told, ['opening'])
"""


def test_page_side_of_asking(tmp_path):
    """화면 쪽 묻기(tvtalk.js) — 같은 연결로 이어 묻기 · 거절되면 작업 채팅 · 끊긴 까닭은 TV 모드를 끝낸 뒤 · 뒤늦은 답은 버림."""
    web = Path(__file__).resolve().parents[1] / "web"
    for n in ("tvtalk.js", "dictation.js"):
        shutil.copy(web / n, tmp_path / n)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "t.js").write_text(JS, encoding="utf-8")
    r = subprocess.run(["node", "t.js"], cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-2000:]
