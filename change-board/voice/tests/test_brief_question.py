"""주간 보고를 보다가 묻는 말 — 새로 여는 실시간 대화가 인사 없이 그 물음에 바로 답하고, 여는 동안 온 물음이 사라지지 않는다(12-30 실제 엔진 시험: 물었는데 「네, 듣고 있어요.」만 들림).

이 맥 안의 가짜 OpenAI 서버(engine_stub.py) — 세션이 늦게 열리게 한다. 유료 호출 없음.
"""
import asyncio

import pytest
import pytest_asyncio

from engine_stub import EngineStub
from paced_transport import PacedTransport
from test_engine_end import kinds, talk, until
from voicefront.app import Front
from voicefront.dictation import DICTATION, REALTIME

ASK, ANSWER = "링크는 언제까지 열려 있어?", "끄기 전까지는 계속 열려 있습니다."
CUE = "더 보여 주고 싶지 않으면 한 번 눌러 링크를 끄면 됩니다."
BRIEF = {"title": "링크 하나로 노트를 보여 주기", "change": "notes/share-links", "level": "요약", "n": 2, "of": 8, "cue": f"요약: {CUE}", "at": ["line/-/-/wait"]}
SCREEN = {"stage": {"open": True, "src": "brief:{}", "title": "", "brief": BRIEF}, "panel": {}}


class Wire(PacedTransport):
    def event_handler(self, _name):
        return lambda f: f


@pytest_asyncio.fixture
async def opened(cfg, monkeypatch):
    """opened(slow=…, …) → (대역, 세션). 끝나면 닫는다."""
    rows = []

    async def go(slow=0.0, **kw):
        stub = await EngineStub("talk").__aenter__()
        stub.slow, stub.says = slow, {ASK: ANSWER, "이건 누가 써?": "받은 사람이 씁니다."}
        cfg.openai_retranscribe_model = ""
        rt = await talk(cfg, monkeypatch, stub, **kw)
        rows.append((stub, rt))
        return stub, rt

    yield go
    for stub, rt in rows:
        await rt.stop()
        await stub.__aexit__()


def said(rt):
    return [m["text"] for m in kinds(rt, "bot")]


async def test_question_brought_along_is_answered_without_a_greeting(opened):
    stub, rt = await opened(slow=0.4, quiet=True)
    rt.screenctx.report(SCREEN)
    assert await rt.screenctx.tell_now()                     # 세션이 열리기를 기다렸다가 큐카드를 먼저 넣는다
    await rt.user_says(ASK)
    await until(lambda: said(rt))
    assert said(rt) == [ANSWER]
    assert [r for r, _ in stub.items] == ["system", "user", "답"] and CUE in stub.items[0][1] and stub.items[1][1] == ASK, stub.items


@pytest.mark.parametrize("quiet", [True, False])
@pytest.mark.parametrize("after", [0.0, 0.5, 1.0])
async def test_question_asked_while_the_talk_is_opening_is_not_lost(opened, quiet, after):
    """열리는 어느 때에 물어도(접속 전 · 설정 중 · 인사하는 중) 그 물음의 답은 꼭 한 번."""
    stub, rt = await opened(slow=0.4, quiet=quiet)
    await rt.kickoff()
    await asyncio.sleep(after)
    await rt.user_says(ASK)
    await until(lambda: ANSWER in said(rt))
    await asyncio.sleep(0.3)
    assert said(rt).count(ANSWER) == 1 and sum(ASK in t for r, t in stub.items if r == "user") == 1, stub.items
    if quiet:
        assert said(rt) == [ANSWER]


async def test_question_between_opening_and_the_first_context_is_not_lost(opened, monkeypatch):
    """말은 엔진에 닿았는데 답을 청하는 문맥이 세션이 열린 뒤에 옴(사람 소리가 이어지면 늦게 온다) — 그 사이에 설정을 끝내 버리면 답이 만들어지지 않는다."""
    _stub, rt = await opened(slow=0.4, quiet=True)
    llm = rt.engine.llm
    handle = llm._handle_context

    async def late(context, direction):
        await llm.wait_open()
        await asyncio.sleep(0.1)
        await handle(context, direction)

    monkeypatch.setattr(llm, "_handle_context", late)
    await rt.user_says(ASK)
    await until(lambda: said(rt))
    assert said(rt) == [ANSWER]


async def test_two_questions_while_opening_are_both_heard(opened):
    stub, rt = await opened(slow=0.4, quiet=True)
    await rt.user_says("이건 누가 써?")
    await rt.user_says(ASK)
    await until(lambda: said(rt))
    heard = " ".join(t for r, t in stub.items if r == "user")
    assert ASK in heard and "이건 누가 써?" in heard, stub.items


async def test_talk_opened_by_the_button_waits_for_the_person(opened):
    stub, rt = await opened(quiet=True)
    assert await rt.engine.llm.wait_open()
    await asyncio.sleep(0.4)
    assert "response.create" not in stub.got and not said(rt)
    await rt.user_says(ASK)
    await until(lambda: said(rt))
    assert said(rt) == [ANSWER]


async def test_screen_note_is_not_reported_as_told_when_the_engine_never_opens(opened, monkeypatch):
    _stub, rt = await opened(slow=2, quiet=True)
    wait = rt.engine.llm.wait_open
    monkeypatch.setattr(rt.engine.llm, "wait_open", lambda: wait(0.2))
    rt.screenctx.report(SCREEN)
    assert await rt.screenctx.tell_now() is False            # 화면은 이것을 보고 물음을 작업 채팅으로 넘긴다
    assert not rt.screenctx.tells


async def test_waiting_notices_stay_for_the_next_talk(cfg):
    """빌린 연결은 물음에만 답한다 — 쌓인 알림은 지우지도 전하지도 않고 다음 연결에 둔다."""
    front = Front(cfg)
    front.file_queue.push({"id": "S-1", "text": "맡긴 일이 끝났어요."})
    front.modes.set("me", DICTATION)
    front.modes.borrow("me", REALTIME)
    await front.open_session(None, "me", transport=Wire(6))
    rt = front.runtime
    await until(lambda: rt.alive)
    await asyncio.sleep(0.3)
    try:
        assert rt.quiet and rt.mode == REALTIME and not rt.pending and not rt.context.messages
        await rt.on_ready()
        assert [x["id"] for x in front.file_queue.peek()] == ["S-1"]
    finally:
        await rt.stop()
    front.modes.give_back("me")
    await front.open_session(None, "me", transport=Wire(6))
    await until(lambda: front.runtime.alive)
    await asyncio.sleep(0.3)
    try:
        assert not front.runtime.quiet and [x["id"] for x in front.runtime.pending] == ["S-1"]
    finally:
        await front.runtime.stop()
