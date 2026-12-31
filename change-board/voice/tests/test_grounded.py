"""사실에만 근거해 답하기 · 원래 말 그대로 넘기기(change voice-front-grounded-and-verbatim).

2026-12-27 오전에 있었던 일의 꼴(여러 마디에 나눠 한 요청 · 앞 질문에 이은 한 마디 · 화면을 보며 한 말)을 본으로 삼는다.
글은 모두 지어낸 것이다 — 실제 대화는 옮기지 않는다.
"""
import asyncio
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fixtures.atlas_fixture import write_atlas
from fixtures.board_fixture import augment
from voicefront import atlasread, discussions
from voicefront.app import Front, create_app
from voicefront.board import Board
from voicefront.history import ConversationLog, ConversationStore
from voicefront.inbox import VoiceInbox
from voicefront.prompts import BACKEND_INSTRUCTIONS, FRONT_INSTRUCTIONS
from voicefront.said import Said, clip
from voicefront.screenctx import SCREEN_MARK
from voicefront.sources import Sources
from voicefront.tools import TOOL_SPECS, FactoryTools, Session

KEY = "board/voice-front-phase1"


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(state, now, who="access-key"):
    clock = Clock()
    s = Session(who, clock=clock)
    t = FactoryTools(Board(state, now=now), VoiceInbox(state / "voice-inbox.jsonl", now=now), s, reply_wait_secs=0)

    def say(text, secs=3.0):
        clock.t += secs
        s.note_user(text)

    return s, t, say, clock


def rows(state):
    p = Path(state) / "voice-inbox.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


# ---- 원래 말 --------------------------------------------------------------------------------------------------
async def test_request_spread_over_turns_is_handed_over_whole(state, now):
    """(본: 12-27 셋째 맡기기) 네 마디에 걸친 요청 — 엔진은 마지막 마디만 heard 에 넣었다."""
    s, t, say, clock = make(state, now)
    parts = ["달력 화면을 바꾸고 싶어", "주간 보기를 먼저 띄우고", "지난 일정은 흐리게 하고", "인쇄 단추도 넣어 줘"]
    for p in parts:
        say(p)
    clock.t += 1
    rb = t.readback("달력 화면 바꾸기", heard=parts[-1])
    say("응, 그리고 색은 그대로 둬")
    assert (await t.delegate(rb["token"]))["ok"]
    [row] = rows(state)
    assert [x["text"] for x in row["said"]] == parts  # 처음부터 모두 · 확인 답은 빠짐
    assert row["heard"] == " ".join(parts) and row["confirm"] == ["응, 그리고 색은 그대로 둬"]
    assert [x["at"] for x in row["said"]] == sorted(x["at"] for x in row["said"])


async def test_correction_keeps_the_first_words(state, now):
    """(본: 둘째 맡기기) 되읽기를 세 번 고친 뒤 확인 — 고치기 전에 한 말도 함께 간다."""
    s, t, say, clock = make(state, now)
    say("보고서에 표를 하나 더 넣어")
    t.readback("보고서에 표 넣기", "보고서에 표를 하나 더 넣어")
    say("아니 표가 아니라 그림")
    t.readback("보고서에 그림 넣기", "아니 표가 아니라 그림")
    say("그림 밑에 설명도 같이")
    rb = t.readback("보고서에 그림과 설명 넣기", "그림 밑에 설명도 같이")
    say("그렇게 해")
    assert (await t.delegate(rb["token"]))["ok"]
    [row] = rows(state)
    assert [x["text"] for x in row["said"]] == ["보고서에 표를 하나 더 넣어", "아니 표가 아니라 그림", "그림 밑에 설명도 같이"]


async def test_question_carries_words_since_the_last_handover(state, now):
    """(본: 첫째 묻기) 앞 질문에 이은 한 마디만 가도 앞줄 번호로 이어 읽을 수 있다."""
    s, t, say, _ = make(state, now)
    say("창고 화면 시험은 누가 하고 있지")
    say("언제 끝나는지도")
    a = await t.call("ask_orchestrator", {"question": "창고 화면 시험 담당과 끝나는 때?", "heard": "언제 끝나는지도"})
    say("그것도 확인해야 돼")
    b = await t.call("ask_orchestrator", {"question": "확인이 필요한가요?", "heard": "확인해야 돼"})
    q1, q2 = rows(state)
    assert [x["text"] for x in q1["said"]] == ["창고 화면 시험은 누가 하고 있지", "언제 끝나는지도"] and "prev" not in q1
    assert [x["text"] for x in q2["said"]] == ["그것도 확인해야 돼"] and q2["prev"] == a["ref"] != b["ref"]


async def test_same_question_twice_is_one_line(state, now):
    s, t, say, _ = make(state, now)
    say("시트 주소가 뭐야")
    a = await t.call("ask_orchestrator", {"question": "시트 주소?", "heard": "시트 주소가 뭐야"})
    say("응?")
    b = await t.call("ask_orchestrator", {"question": "시트 주소?", "heard": "시트 주소가 뭐야"})
    assert a["ref"] == b["ref"] and len(rows(state)) == 1
    say("다른 일도 있어")
    await t.call("ask_orchestrator", {"question": "다른 일?", "heard": "x"})
    assert [x["text"] for x in rows(state)[1]["said"]] == ["응?", "다른 일도 있어"]  # 넘기지 못한 말은 다음 줄에


async def test_words_started_while_delegating_go_to_the_next_line(state, now):
    s, t, say, clock = make(state, now)
    say("첫 일")
    rb = t.readback("첫 일", "첫 일")
    say("응")
    clock.t += 1
    started = clock.t
    clock.t += 1
    await t.delegate(rb["token"])
    clock.t += 2
    s.note_user("둘째 일도 해 줘", spoken_at=started)  # 넘기는 동안 말하기 시작 — 받아쓴 글은 나중에
    rb = t.readback("둘째 일", "x")
    say("응")
    await t.delegate(rb["token"])
    assert [x["text"] for x in rows(state)[1]["said"]] == ["둘째 일도 해 줘"] and rows(state)[1]["prev"] == rows(state)[0]["id"]


async def test_late_transcript_is_waited_for(state, now):
    s, t, say, clock = make(state, now)
    say("앞의 말")
    waiting = [True]
    s.unheard = lambda: waiting[0]

    async def later():
        await asyncio.sleep(0.2)
        s.note_user("늦게 받아쓴 말", spoken_at=clock.t)
        waiting[0] = False

    asyncio.create_task(later())
    await t.call("ask_orchestrator", {"question": "무엇?", "heard": ""})
    assert [x["text"] for x in rows(state)[0]["said"]] == ["앞의 말", "늦게 받아쓴 말"]


async def test_readback_waits_for_the_last_words(state, now):
    """카드가 유일한 되읽기다 — 늦게 온 받아쓴 글도 카드에 보인다(EC-002)."""
    s, t, say, clock = make(state, now)
    say("보고서를 고쳐 줘")
    waiting, seen = [True], []
    s.unheard, t.audit = (lambda: waiting[0]), seen.append
    clock.t += 2
    started = clock.t
    clock.t += 1

    async def later():
        await asyncio.sleep(0.2)
        s.note_user("표도 넣고", spoken_at=started)
        waiting[0] = False

    asyncio.create_task(later())
    rb = await t.call("readback", {"text": "보고서 고치기", "heard": ""})
    assert rb["ok"] and [x["text"] for x in seen[-1]["said"]] == ["보고서를 고쳐 줘", "표도 넣고"]


async def test_cancelled_request_is_marked_not_demanded(state, now):
    s, t, say, _ = make(state, now)
    say("보고서를 지워 줘")
    rb = await t.call("readback", {"text": "보고서 지우기", "heard": ""})
    say("됐어, 하지 마")
    assert (await t.call("readback", {"text": "보고서 지우기", "heard": "", "cancel": True}))["cancelled"] == 1
    assert (await t.delegate(rb["token"]))["code"] == "no-readback" and rows(state) == []
    say("대신 표를 넣어")
    rb = await t.call("readback", {"text": "표 넣기", "heard": ""})
    say("응")
    await t.delegate(rb["token"])
    assert [(x["text"], x.get("dropped", False)) for x in rows(state)[0]["said"]] == [
        ("보고서를 지워 줘", True), ("됐어, 하지 마", False), ("대신 표를 넣어", False)]


def test_too_long_drops_the_oldest_and_says_so():
    said = [Said(i, 1.7e9 + i, "가" * 100) for i in range(10)]
    kept, cut = clip(said, 350)
    assert len(kept) == 3 and cut == {"turns": 7, "chars": 700} and kept[-1]["at"] == said[-1].clock
    kept, cut = clip([Said(0, 1.7e9, "나" * 500)], 200)
    assert len(kept[0]["text"]) == 200 and kept[0]["cut"] and cut == {"turns": 0, "chars": 300}


async def test_secrets_are_masked_in_said(state, now):
    s, t, say, _ = make(state, now)
    say("someone@example.com 으로 보내 줘")
    await t.call("ask_orchestrator", {"question": "보낼까요?"})
    assert "someone@example.com" not in json.dumps(rows(state), ensure_ascii=False)


async def test_own_interpretation_is_kept_apart(state, now):
    """(본: 되읽기가 「고려사항을 더해 줘」를 AI CTO 자신의 앞선 답으로 바꿔 쓴 일) 덧붙인 것은 제 칸으로."""
    s, t, say, _ = make(state, now)
    say("설계에 고려할 점을 더해 줘")
    seen = []
    t.audit = seen.append
    rb = t.readback("설계에 고려할 점을 더하기", "설계에 고려할 점을 더해 줘", added="백업 단계가 빠져 있다는 제 답도 반영")
    assert seen[-1]["added"].startswith("백업") and seen[-1]["said"][0]["text"] == "설계에 고려할 점을 더해 줘"
    say("응")
    await t.delegate(rb["token"])
    [row] = rows(state)
    assert row["added"].startswith("백업") and "백업" not in row["text"] and "백업" not in row["heard"]
    assert "added" in TOOL_SPECS["readback"]["properties"] and "사람의 요구처럼 섞지 않는다" in FRONT_INSTRUCTIONS


def test_instructions_ground_answers():
    for text in (FRONT_INSTRUCTIONS, BACKEND_INSTRUCTIONS):
        assert "이번 대화에서 도구" in text and "사실에만 근거" in text
    assert "찾기 → 작업 채팅에 묻기" in FRONT_INSTRUCTIONS and "출처는 앞단이 답 아래 화면에 보인다" in FRONT_INSTRUCTIONS
    assert "결과의 say(「…라고 맡길까요?」)를 그대로 읽은 뒤" not in FRONT_INSTRUCTIONS


# ---- 출처 ---------------------------------------------------------------------------------------------------
def test_sources_go_to_the_answer_after_the_result():
    s = Sources()
    s.found(["change 장부"], seq=3)
    assert s.take(3) == []  # 도구를 부른 응답의 앞말
    assert s.take(4) == ["change 장부"] and s.take(5) == []
    s.found(["옛 출처"], seq=5)
    s.user_spoke()
    assert s.take(6) == []  # 쓰이지 않은 출처는 다른 답에 붙지 않는다


# ---- 아키텍처 자료 ---------------------------------------------------------------------------------------------
@pytest.fixture
def atlas(tmp_path, monkeypatch):
    monkeypatch.setenv("CHANGEBOARD_ATLAS_HOME", str(tmp_path / "atlas"))
    return write_atlas(tmp_path / "atlas")


def test_architecture_tells_written_from_ai(atlas):
    r = atlasread.call({"repo": "notes", "what": "tables"})
    got = {x["name"]: x for x in r["items"]}
    assert got["notes"]["says"] == "노트 본문" and got["notes"]["source"] == "written"
    assert got["sync_queue"]["source"] == "ai" and got["share_links"]["source"] == "none"
    assert "AI 가 쓴 설명 포함" in r["source_label"] and "| AI |" in r["screen"]["md"] and r["commit"] == "abcdef1234"
    one = atlasread.call({"repo": "notes", "what": "tables", "name": "notes"})["item"]
    assert [c.get("source") for c in one["columns"][:2]] == ["ai", "written"] and one["used_in"] == ["server/sync.js"]
    assert {x["name"]: x["source"] for x in atlasread.call({"repo": "notes", "what": "components"})["items"]} == {"server": "written", "src": "ai"}
    assert "다시 연결되면" in atlasread.call({"repo": "notes", "what": "specs", "name": "sync"})["item"]["text"]


def test_architecture_misses_give_names_not_dead_ends(atlas):
    r = atlasread.call({"repo": "notes", "what": "tables", "query": "없는말"})
    assert not r["ok"] and set(r["names"]) == {"notes", "sync_queue", "share_links"}
    assert atlasread.call({"what": "tables"})["repos"] == ["notes"]
    assert not atlasread.call({"repo": "../notes", "what": "tables"})["ok"] and atlasread.load("notes", "../notes/core") is None


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음")
def test_says_the_same_as_the_dashboard(atlas):
    """설명을 고르는 차례가 화면(dashboard/atlas.js)과 같다 — 같은 견본을 두 쪽에 준다."""
    erd = json.loads((atlas / "erd.json").read_text())  # 견본에 「파일 머리글만 있는 테이블」 둘(AI 설명 있음 · 없음)을 더한다
    erd["sets"][0]["tables"] += [{**erd["sets"][0]["tables"][0], "id": f"public.{n}", "name": n, "desc": "파일 머리글", "from": "file"} for n in ("head_ai", "head_only")]
    (atlas / "erd.json").write_text(json.dumps(erd))
    notes = json.loads((atlas / "notes.json").read_text())
    notes["t"]["0:public.head_ai"] = {"d": "AI 설명"}
    notes["d"]["server"] = {"d": "README 가 있어 쓰이지 않음"}
    (atlas / "notes.json").write_text(json.dumps(notes))
    js = (Path(__file__).resolve().parents[2] / "dashboard" / "atlas.js").read_text().splitlines()
    fns = [next(x for x in js if x.strip().startswith(f"const {n} = ")) for n in ("ai", "said", "dirSays", "tableNote", "tableSays")]
    code = "\n".join(fns) + """
      const fs = require('fs'), rd = (n) => JSON.parse(fs.readFileSync(process.argv[1] + '/' + n + '.json')), N = rd('notes'), core = rd('core'), s = (x) => (x ? [x.d, x.from === 'ai' ? 'ai' : 'written'] : ['', 'none'])
      console.log(JSON.stringify({ tables: Object.fromEntries(rd('erd').sets[0].tables.map((t) => [t.name, s(tableSays(N, 0, t))])), components: Object.fromEntries(core.modules.map((m) => [m.path, s(dirSays({ core, notes: N }, m))])) }))"""
    r = subprocess.run(["node", "-e", code, str(atlas)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    screen = json.loads(r.stdout)
    for what in ("tables", "components"):
        got = {x["name"]: [x["says"] or "", x["source"]] for x in atlasread.call({"repo": "notes", "what": what})["items"]}
        assert got == screen[what]


async def test_architecture_only_on_this_mac(state, now, atlas):
    _, t, _, _ = make(state, now)
    assert (await t.call("architecture", {"repo": "notes", "what": "tables"}))["ok"]
    for who in ("remote-key", "me@example.invalid"):
        _, t, _, _ = make(state, now, who=who)
        assert await t.call("architecture", {"repo": "notes", "what": "tables"}) == {"ok": False, "say": atlasread.LOCAL_ONLY_SAY}


# ---- 흐름(fake 엔진) -------------------------------------------------------------------------------------------
SCRIPT = {
    "설계 보여 줘": {"call": "change_doc", "args": {"key": KEY, "doc": "design"}},
    "지금 화면 상태": {"call": "change_detail", "args": {"key": ""}},
    "백업도 생각해야 해": {"say": "네."},
    "복구 시간은 얼마나 걸려?": {"say": "찾아볼게요."},
    "이거 고쳐 줘": {"call": "readback", "args": {"text": "설계 고치기", "heard": "$heard"}},
    "응": {"call": "delegate", "args": {"token": "$last_token"}},
    "기록해 둬": {"call": "discussion_notes", "args": {}, "then": {"call": "discussion_record", "args": {
        "token": "$last_dn", "title": "백업과 복구", "asked": True,
        "consider": [{"text": "백업 단계를 설계에 더하기", "said": [1]}, {"text": "제 생각에는 이중화", "said": []}],
        "open": [{"text": "복구에 걸리는 시간", "said": [2]}, {"text": "없는 번호", "said": [99]}]}}},
    "이제 다른 얘기": {"call": "discussion_notes", "args": {}},
}


@pytest.fixture
def flow_cfg(cfg, state, tmp_path):
    augment(state)
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    return cfg


async def started(cfg, who="access-key", **kw):
    from voicefront.front import VoiceRuntime

    rt = VoiceRuntime(cfg, who, **kw)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        rt.screenctx.on_emit(data)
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
    await asyncio.sleep(0.5)
    return rt, sent


async def until(cond, timeout=8.0):
    end = time.time() + timeout
    while not cond() and time.time() < end:
        await asyncio.sleep(0.05)
    assert cond()


async def say(rt, text, tool=None):
    n = len([1 for r in rt.tool_results if r["name"] == tool]) if tool else len(rt.bot_lines)
    await rt.user_says(text)
    await until(lambda: (len([1 for r in rt.tool_results if r["name"] == tool]) if tool else len(rt.bot_lines)) > n)


async def test_readback_is_silent_and_card_carries_everything(flow_cfg):
    rt, sent = await started(flow_cfg)
    try:
        await say(rt, "설계 보여 줘", "change_doc")
        await until(lambda: any(m.get("sources") for m in sent if m["type"] == "bot"))
        assert [m for m in sent if m["type"] == "bot"][-1]["sources"] == [f"문서 · {KEY} · design"]
        await until(lambda: rt.screenctx.tells)
        assert KEY in rt.screenctx.tells[-1] and rt.screenctx.current()["doc"] == "design"
        msgs = [m for m in rt.context.get_messages() if isinstance(m, dict) and str(m.get("content", "")).startswith(SCREEN_MARK)]
        assert msgs and msgs[-1]["role"] == "system"  # 사람 말이 아님
        spoken = len(rt.bot_lines)
        await say(rt, "이거 고쳐 줘", "readback")
        await asyncio.sleep(0.5)
        assert len(rt.bot_lines) == spoken  # 소리로 되읽지 않는다
        card = [m for m in sent if m["type"] == "readback"][-1]
        assert card["text"] == "설계 고치기" and card["said"][-1]["text"] == "이거 고쳐 줘" and KEY in card["screen"]
        assert "token" not in card and not any(str(v).startswith("rb-") for v in card.values())
        assert [m for m in sent if m["type"] == "wait"][-1]["on"] is False  # 「생각 중」이 남지 않는다
        await say(rt, "응", "delegate")
        [row] = rows(flow_cfg.state_dir)
        assert row["screen"]["change"] == KEY and row["screen"]["doc"] == "design"
        assert [m for m in sent if m["type"] == "receipt"][-1]["rb"] == card["id"]
        assert KEY in rt.renewal_summary()  # 세션 잇기에도
    finally:
        await rt.stop()


async def test_blank_key_uses_the_screen(flow_cfg):
    rt, _ = await started(flow_cfg)
    try:
        await say(rt, "설계 보여 줘", "change_doc")
        await until(lambda: rt.screenctx.current())
        await say(rt, "지금 화면 상태", "change_detail")
        assert [r for r in rt.tool_results if r["name"] == "change_detail"][-1]["result"]["key"] == KEY
        # 설계 그림을 무대에 둔 채 다른 자료를 띄움 — 그 change 를 잊지 않는다(데모 녹화에서 찾은 결함)
        rt.screenctx.sources["g"] = {"change": KEY, "doc": "design"}
        rt.screenctx.report({"stage": {"open": True, "src": "g"}, "panel": {}})
        rt.screenctx.on_emit({"type": "doc", "title": "아키텍처", "md": "", "ref": {"view": "아키텍처", "repo": "notes", "section": "sync_queue"}})
        assert rt.screenctx.current()["change"] == KEY and "sync_queue" in rt.screenctx.current()["label"]
        rt.screenctx.report({"stage": {"open": False}, "panel": {}})
        assert "change" not in rt.screenctx.current()
        rt.screenctx.reported = {}
        await say(rt, "설계 보여 줘", "change_doc")
        await until(lambda: (rt.screenctx.current() or {}).get("change") == KEY)
        # 화면의 보고 — 사람이 무대에서 다른 카드를 열었다가 무대를 닫음
        rt.screenctx.report({"stage": {"open": False}, "panel": {"where": {"space": "changes", "view": "board", "open": ""}}})
        assert rt.screenctx.current()["change"] == KEY  # 처음 보고의 옆 보드는 띄운 문서보다 새것이 아님
        rt.screenctx.report({"stage": {"open": False}, "panel": {"where": {"space": "atlas", "atlas": {"repo": "notes", "doc": "erd", "at": "public.rooms"}}}})
        assert rt.screenctx.current()["label"] == "아키텍처 · notes · ERD · 「public.rooms」 절"
        rt.screenctx.report({"stage": {"open": True, "src": 'board:{"filter":{},"view":"kanban"}', "where": {"space": "changes", "view": "board", "open": "notes/login-fix"}},
                             "panel": rt.screenctx.reported["panel"]})
        assert rt.screenctx.current()["change"] == "notes/login-fix"
    finally:
        await rt.stop()


async def test_discussion_is_recorded_once_and_can_be_removed(flow_cfg, tmp_path):
    store = ConversationStore(tmp_path / "hist", 12)
    rt, sent = await started(flow_cfg, history=ConversationLog(store, "access-key"))
    try:
        await say(rt, "설계 보여 줘", "change_doc")
        await until(lambda: rt.screenctx.current())
        await say(rt, "백업도 생각해야 해")
        await say(rt, "복구 시간은 얼마나 걸려?")
        await say(rt, "기록해 둬", "discussion_record")
        r = rt.tool_results[-1]["result"]
        assert r["ok"] and "맡겼어요" not in r["say"] and "V-" not in r["say"]
        [row] = rows(flow_cfg.state_dir)
        d = row["discussion"]
        assert row["kind"] == "discussion" and d["change"] == KEY and d["turns"] == 3 and d["docs"] == ["design"]
        md = Path(d["file"]).read_text()
        assert oct(Path(d["file"]).stat().st_mode)[-3:] == "600" and row["id"] in md
        assert "「백업도 생각해야 해」" in md and "설계 보여 줘" not in md  # 화면에 뜨기 전 말은 이 change 를 보며 한 말이 아님
        own = md.index("AI CTO 가 덧붙인 생각")
        assert md.index("백업 단계를 설계에 더하기") < md.index("복구에 걸리는 시간") < own < md.index("이중화") and own < md.index("없는 번호")
        assert not (Path(flow_cfg.state_dir) / "record.md").exists()
        # 같은 논의를 다시 넘기지 않는다 — 이 세션에서도, 다시 이은 세션에서도
        again = await rt.tools.call("discussion_notes", {"key": KEY})
        assert again["code"] == "nothing-new" and "say" not in again
        assert Board(flow_cfg.state_dir).recent_events()["events"][-1]["kind"] == "논의 기록"
    finally:
        await rt.stop()
    rt2, _ = await started(flow_cfg, history=ConversationLog(store, "access-key"), resume=store.load("access-key"))
    try:
        assert (await rt2.tools.call("discussion_notes", {"key": KEY}))["code"] == "nothing-new"
        assert rt2.screenctx.current()["change"] == KEY  # 다시 이어도 화면에 있던 것을 안다
    finally:
        await rt2.stop()
    # 지우기 — 이 맥에서만, 오케스트레이터에게 알림
    front = Front(flow_cfg)
    h = {"X-Voice-Key": "k-test"}
    app = create_app(front)
    assert TestClient(app).post("/api/discussion/remove", json={"id": row["id"]}, headers=h).status_code == 403  # 이 맥이 아닌 상대
    c = TestClient(app, client=("127.0.0.1", 5000))
    assert c.post("/api/discussion/remove", json={"id": row["id"]}).status_code == 401
    assert c.post("/api/discussion/remove", json={"id": "V-0000-01"}, headers=h).status_code == 404
    assert c.post("/api/discussion/remove", json={"id": row["id"]}, headers=h).json()["ok"]
    assert not Path(d["file"]).exists() and rows(flow_cfg.state_dir)[-1]["kind"] == "discussion-removed"


async def test_discussion_survives_a_failed_second_write(flow_cfg, monkeypatch):
    """줄이 나간 뒤 번호를 적는 쓰기가 실패해도 줄이 가리키는 글이 남고, 두 번 넘어가지 않는다(EC-009)."""
    rt, _ = await started(flow_cfg)
    try:
        await say(rt, "설계 보여 줘", "change_doc")
        await until(lambda: rt.screenctx.current())
        await say(rt, "백업도 생각해야 해")
        d = rt.discussions if hasattr(rt, "discussions") else rt.tools.on_discussion.__self__
        real, n = d._write, []

        def flaky(path, md):
            n.append(1)
            if len(n) in broken:
                raise OSError("full")
            real(path, md)

        monkeypatch.setattr(d, "_write", flaky)
        broken = (1,)  # 첫 쓰기 실패 — 줄도 파일도 남지 않고 다시 넘길 수 있다
        notes = await rt.tools.call("discussion_notes", {"key": KEY})
        assert (await rt.tools.call("discussion_record", {"token": notes["token"], "title": "백업"}))["code"] == "write-failed"
        assert rows(flow_cfg.state_dir) == []
        broken = (3,)
        r = await rt.tools.call("discussion_record", {"token": notes["token"], "title": "백업"})
        assert r["ok"] and len(n) == 3
        [row] = rows(flow_cfg.state_dir)
        assert "「백업도 생각해야 해」" in Path(row["discussion"]["file"]).read_text()
        assert (await rt.tools.call("discussion_record", {"token": notes["token"]}))["duplicate"] and len(rows(flow_cfg.state_dir)) == 1
    finally:
        await rt.stop()


def test_old_discussion_files_go_when_the_front_starts(cfg):
    d = Path(cfg.voice_dir) / "discussions"
    d.mkdir(parents=True)
    for name, days in (("old.md", 31), ("new.md", 29)):
        (d / name).write_text("x")
        os.utime(d / name, (time.time() - days * 86400,) * 2)
    Front(cfg)
    assert [p.name for p in d.iterdir()] == ["new.md"] and discussions.KEEP_DAYS == 30


async def test_discussion_refused_away_from_this_mac(flow_cfg):
    rt, _ = await started(flow_cfg, who="me@example.invalid")
    try:
        assert not (await rt.tools.call("discussion_notes", {"key": KEY}))["ok"]
    finally:
        await rt.stop()


async def test_words_before_a_reconnect_are_not_lost(flow_cfg, tmp_path):
    store = ConversationStore(tmp_path / "hist", 12)
    rt, _ = await started(flow_cfg, history=ConversationLog(store, "access-key"))
    await say(rt, "백업도 생각해야 해")
    await rt.stop()
    rt2, _ = await started(flow_cfg, history=ConversationLog(store, "access-key"), resume=store.load("access-key"))
    try:
        await say(rt2, "이거 고쳐 줘", "readback")
        await say(rt2, "응", "delegate")
        [row] = rows(flow_cfg.state_dir)
        assert [x["text"] for x in row["said"]] == ["백업도 생각해야 해", "이거 고쳐 줘"]
        await rt2.reset_conversation()  # 「이 대화 지우기」 — 지운 말은 다음 줄에 싣지 않는다
        assert rt2.session.said.rows == [] and rt2.screenctx.current() is None
    finally:
        await rt2.stop()


async def test_cancelled_words_stay_marked_after_a_reconnect(flow_cfg, tmp_path):
    """그만둠 → 다시 연결 → 맡기기: 그만둔 일이라는 표시가 남는다. 늦게 받아쓴 말은 말한 때로 되살린다."""
    store = ConversationStore(tmp_path / "hist", 12)
    rt, sent = await started(flow_cfg, history=ConversationLog(store, "access-key"))
    await say(rt, "이거 고쳐 줘", "readback")
    await rt.tools.call("readback", {"text": "설계 고치기", "heard": "", "cancel": True})
    await until(lambda: any(m["type"] == "readback-cancelled" for m in sent))
    rt.note_user("늦게 받아쓴 말", via="voice", spoken_at=time.monotonic() - 5)
    late = next(r.epoch for r in rt.session.said.rows if r.text == "늦게 받아쓴 말")
    await rt.stop()
    items = store.load("access-key")
    assert "readback-cancelled" not in {x["type"] for x in items}  # 화면이 다시 그릴 줄이 아님
    rt2, _ = await started(flow_cfg, history=ConversationLog(store, "access-key"), resume=items)
    try:
        assert next(r.epoch for r in rt2.session.said.rows if r.text == "늦게 받아쓴 말") == late
        rb = await rt2.tools.call("readback", {"text": "다른 일", "heard": ""})
        await say(rt2, "백업도 생각해야 해")
        assert (await rt2.tools.call("delegate", {"token": rb["token"]}))["ok"]
        [row] = rows(flow_cfg.state_dir)
        assert {x["text"]: x.get("dropped", False) for x in row["said"]} == {"이거 고쳐 줘": True, "늦게 받아쓴 말": False}
    finally:
        await rt2.stop()


async def test_words_sent_elsewhere_are_not_resent_after_a_reconnect(flow_cfg, tmp_path):
    """CS · 영업 큐로 보낸 질문의 자리도 대화 기록에 남아, 다시 이은 뒤 공장 줄에 섞이지 않는다."""
    store = ConversationStore(tmp_path / "hist", 12)
    log = ConversationLog(store, "access-key")
    log.user("다른 곳에 물은 말", "voice", said_at=round(time.time() - 1, 3))
    log.record({"type": "handed", "id": "Q-1"})
    rt, _ = await started(flow_cfg, history=log, resume=store.load("access-key"))
    try:
        await say(rt, "이거 고쳐 줘", "readback")
        await say(rt, "응", "delegate")
        [row] = rows(flow_cfg.state_dir)
        assert [x["text"] for x in row["said"]] == ["이거 고쳐 줘"] and row["prev"] == "Q-1"
    finally:
        await rt.stop()


async def test_words_without_a_change_go_to_one_record_only(flow_cfg):
    rt, _ = await started(flow_cfg)
    try:
        await say(rt, "백업도 생각해야 해")  # 어느 change 도 보지 않고 한 말
        n = await rt.tools.call("discussion_notes", {"key": KEY})
        assert (await rt.tools.call("discussion_record", {"token": n["token"], "title": "백업"}))["ok"]
        assert (await rt.tools.call("discussion_notes", {"key": "notes/login-fix"}))["code"] == "nothing-new"
    finally:
        await rt.stop()


def test_screen_report_needs_key_and_session(cfg):
    c = TestClient(create_app(Front(cfg)))
    assert c.post("/api/screen", json={}).status_code == 401
    assert c.post("/api/screen", json={}, headers={"X-Voice-Key": "k-test"}).json()["ok"] is False


# ---- 받는 쪽 감시(.claude/tools/change/watch.sh) — 음성 줄을 오케스트레이터가 읽는 꼴로 ------------------------------------------
def test_watch_shows_voice_lines(tmp_path):
    text = (Path(__file__).resolve().parents[3] / ".claude" / "tools" / "change" / "watch.sh").read_text(encoding="utf-8")
    body = text[text.index("vfmt() {"): text.index("errs() {")]
    lines = [
        {"id": "V-1217-01", "who": "access-key", "text": "달력 바꾸기", "heard": "x", "said": [{"at": "10:00:01", "text": "달력을 바꾸고"}, {"at": "10:00:09", "text": "인쇄도", "dropped": True}],
         "added": "제 생각", "prev": "V-1217-00", "screen": {"label": "notes/cal · design"}},
        {"id": "V-1217-02", "who": "access-key", "text": "긴 것", "heard": "x", "said": [{"at": "10:00:01", "text": "가" * 5000}], "saidCut": {"turns": 3, "chars": 420}},
        {"id": "V-1217-03", "who": "access-key", "kind": "discussion", "text": "t", "discussion": {"change": "notes/cal", "title": "백업", "turns": 4, "from": "10:00", "to": "10:09", "file": "/x/a.md"}},
        {"id": "V-1217-04", "who": "access-key", "kind": "discussion-removed", "text": "t", "discussion": {"change": "notes/cal", "ref": "V-1217-03"}},
        {"id": "V-1217-05", "who": "w", "text": "옛 줄", "heard": "옛 말"}]
    box = tmp_path / "voice-inbox.jsonl"
    box.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines))
    out = subprocess.run(["bash", "-c", f'STATE="{tmp_path}"\n{body}\nvfmt < "{box}"'], capture_output=True, text=True).stdout.splitlines()
    assert out[0] == "음성: V-1217-01 — 원래 말(2마디): [10:00:01] 달력을 바꾸고 / [10:00:09 · 그만둔 일] 인쇄도 · AI CTO 정리: 달력 바꾸기 · AI CTO 가 덧붙임(사람 말 아님): 제 생각 · 누가: access-key · 화면: notes/cal · design · 앞줄: V-1217-00"
    assert len(out[1]) < 2200 and "앞의 3마디 · 420자 빠짐" in out[1]
    cmd = out[1].split("전체 읽기: ")[1]
    assert "가" * 5000 in subprocess.run(["bash", "-c", cmd], capture_output=True, text=True).stdout
    assert out[2].startswith("음성 논의 기록: V-1217-03 — notes/cal — 백업 · 4마디(10:00~10:09) · 파일 /x/a.md")
    assert out[3].startswith("음성 논의 기록 지움: V-1217-04 — V-1217-03(notes/cal)")
    assert out[4] == "음성: V-1217-05 — 옛 줄 · 받아쓴 말: 「옛 말」 · 누가: w"
