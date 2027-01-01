"""등급 1 넘기기 — 되읽기 표 · 사람의 확인 답 · 접수 번호가 있어야만 「맡겼어요」."""
import asyncio
import json
import os

import pytest

from voicefront.board import Board
from voicefront.inbox import VoiceInbox
from voicefront.prompts import BACKEND_INSTRUCTIONS, FRONT_INSTRUCTIONS
from voicefront.tools import READ_TOOLS, TOOL_SPECS, FactoryTools, Session


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(state, now, wait=0.2, clock=None):
    s = Session("me@example.invalid", clock=clock) if clock else Session("me@example.invalid")
    t = FactoryTools(Board(state, now=now), VoiceInbox(state / "voice-inbox.jsonl", now=now), s, reply_wait_secs=wait)
    return s, t


def inbox_lines(state):
    p = state / "voice-inbox.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


async def test_readback_only_asks_and_writes_nothing(state, now):
    _, t = make(state, now)
    r = await t.call("readback", {"text": "밀스톤 change 영상 다시 찍기", "heard": "밀스톤 영상 다시 찍어"})
    assert r["ok"] and r["token"].startswith("rb-")
    assert r["say"] == "「밀스톤 change 영상 다시 찍기」라고 맡길까요?"
    assert inbox_lines(state) == []


async def test_delegate_without_readback_is_refused(state, now):
    _, t = make(state, now)
    r = await t.call("delegate", {"token": "rb-made-up"})
    assert r["ok"] is False and r["receipt"] is None and r["code"] == "no-readback"
    assert r["say"].startswith("아직 맡기지 않았어요") and "맡겼어요" not in r["say"]
    assert inbox_lines(state) == []


async def test_delegate_needs_a_person_reply_after_readback(state, now):
    s, t = make(state, now, wait=0.2)
    s.note_user("밀스톤 영상 다시 찍어")  # 되읽기 전 말은 확인 답이 아님
    rb = t.readback("밀스톤 change 영상 다시 찍기", "밀스톤 영상 다시 찍어")
    r = await t.delegate(rb["token"])
    assert r["ok"] is False and r["code"] == "no-reply" and "맡겼어요" not in r["say"]
    assert inbox_lines(state) == []
    s.note_user("응")
    r = await t.delegate(rb["token"])
    assert r["ok"] is True and r["receipt"] == "V-1217-01"
    assert r["say"] == "맡겼어요. 접수 V-1217-01."
    [line] = inbox_lines(state)
    assert line["id"] == "V-1217-01" and line["who"] == "me@example.invalid"
    assert line["text"] == "밀스톤 change 영상 다시 찍기" and line["heard"] == "밀스톤 영상 다시 찍어"


async def test_reply_arriving_while_waiting_is_enough(state, now):
    s, t = make(state, now, wait=2.0)
    rb = t.readback("로그인 change 보류", "로그인 거 보류해")

    async def later():
        await asyncio.sleep(0.2)
        s.note_user("응 그래")

    asyncio.create_task(later())
    r = await t.delegate(rb["token"])
    assert r["ok"] and r["receipt"]


async def test_same_token_twice_returns_same_receipt(state, now):
    s, t = make(state, now)
    rb = t.readback("영상 다시", "영상 다시")
    s.note_user("응")
    a = await t.delegate(rb["token"])
    b = await t.delegate(rb["token"])
    assert a["receipt"] == b["receipt"] and b["duplicate"] is True
    assert len(inbox_lines(state)) == 1


async def test_no_then_corrected_readback(state, now):
    """「아니」 → 엔진이 고친 말로 다시 되읽음 → 「응」: 고친 글만 넘어간다."""
    s, t = make(state, now)
    first = t.readback("로그인 change 보류", "로그인 거 보류해")
    s.note_user("아니, 폴더 휴지통 거")
    second = t.readback("공유 폴더 휴지통 change 보류", "아니, 폴더 휴지통 거")
    s.note_user("응")
    r = await t.delegate(second["token"])
    assert r["ok"]
    [line] = inbox_lines(state)
    assert line["text"] == "공유 폴더 휴지통 change 보류"
    assert first["token"] != second["token"]


async def test_changed_text_needs_new_readback(state, now):
    s, t = make(state, now)
    rb = t.readback("영상 다시 찍기", "영상 다시 찍어")
    s.note_user("응")
    r = await t.delegate(rb["token"], text="영상 지우기")
    assert r["ok"] is False and r["code"] == "text-changed"


async def test_old_readback_expires(state, now):
    clock = Clock()
    s, t = make(state, now, clock=clock)
    rb = t.readback("영상 다시 찍기", "영상 다시 찍어")
    clock.t += 5
    s.note_user("응")
    clock.t += 700
    r = await t.delegate(rb["token"])
    assert r["ok"] is False and r["code"] == "expired"


async def test_mcp_style_reply_must_not_be_empty(state, now):
    _, t = make(state, now, wait=0)
    rb = t.readback("영상 다시 찍기", "영상 다시 찍어")
    assert (await t.delegate(rb["token"], user_reply=""))["ok"] is False
    assert (await t.delegate(rb["token"], user_reply="응"))["ok"] is True


async def test_write_failure_is_not_delegated(state, now, tmp_path):
    s = Session("me")
    blocked = tmp_path / "ro"
    blocked.mkdir()
    os.chmod(blocked, 0o500)
    try:
        t = FactoryTools(Board(state, now=now), VoiceInbox(blocked / "sub" / "voice-inbox.jsonl", now=now), s, reply_wait_secs=0)
        rb = t.readback("영상 다시 찍기", "영상 다시 찍어")
        s.note_user("응")
        r = await t.delegate(rb["token"])
        assert r["ok"] is False and r["code"] == "write-failed" and "맡겼어요" not in r["say"]
    finally:
        os.chmod(blocked, 0o700)


async def test_no_tool_returns_env_or_dotenv_secrets(state, now, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-never-appear-123456789")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaShouldNeverAppear_123456789012")
    (state / ".env").write_text("OPENAI_API_KEY=sk-dotenv-secret-abcdefghijkl\n")
    s, t = make(state, now)
    outs = [await t.call(n, {"key": "login"} if n == "change_detail" else {}) for n in READ_TOOLS]
    rb = t.readback("영상", "영상")
    s.note_user("응")
    outs += [rb, await t.delegate(rb["token"])]
    blob = json.dumps(outs, ensure_ascii=False)
    for secret in ("sk-should-never", "AIzaShouldNever", "sk-dotenv-secret"):
        assert secret not in blob


def test_instructions_fix_the_delegation_wording():
    for text in (FRONT_INSTRUCTIONS, BACKEND_INSTRUCTIONS):
        assert "readback" in text and "delegate" in text and "receipt" in text
        assert "화면에서" in text
    assert "「맡겼어요」" in FRONT_INSTRUCTIONS and "아직 맡기지 않았어요" in FRONT_INSTRUCTIONS
    assert "ok 가 false" in TOOL_SPECS["delegate"]["description"]
    assert "맡긴 것이 아니다" in TOOL_SPECS["readback"]["description"]


async def test_late_transcript_of_the_command_is_not_a_reply(state, now):
    """받아쓴 글이 늦게 오는 엔진: 되읽기 전에 시작한 명령의 받아쓴 글이 되읽기 뒤에 도착해도 확인 답이 아니다."""
    clock = Clock()
    s, t = make(state, now, wait=0, clock=clock)
    command_started = clock.t  # 사람이 명령을 말하기 시작
    clock.t += 2.0
    rb = t.readback("밀스톤 change 영상 다시 찍기", "밀스톤 영상 다시 찍어")  # 엔진이 소리만 듣고 되읽음
    clock.t += 0.8
    s.note_user("밀스톤 영상 다시 찍어", spoken_at=command_started)  # 명령의 받아쓴 글이 늦게 도착
    r = await t.delegate(rb["token"])
    assert r["ok"] is False and r["code"] == "no-reply"
    clock.t += 1.0
    s.note_user("응", spoken_at=clock.t - 0.4)  # 되읽기 뒤에 시작한 말 = 확인 답
    r = await t.delegate(rb["token"])
    assert r["ok"] is True and r["receipt"]


def test_instructions_wording_from_real_run():
    """12-19 실측: 「모름이에요」를 그대로 읽음(S07 · S10) · 등급 2 앞에 「정리해서 확인할게요」 앞말(R02)."""
    assert "「모름」이라고 말한다" not in FRONT_INSTRUCTIONS
    # (12-20 ask-orchestrator-when-unknown) 장부에 없는 사실은 「확인할 수 없어요」 대신 곧바로 작업 채팅에 묻는다
    assert "「그건 여기서는 확인할 수 없어요」처럼 자연스럽게 모른다고 말한다" not in FRONT_INSTRUCTIONS
    assert "그 차례 안에서 곧바로" in FRONT_INSTRUCTIONS and "ask_orchestrator" in TOOL_SPECS["running_agents"]["description"]
    assert "앞말을 하지 말고 곧바로" in FRONT_INSTRUCTIONS
    assert "모름" not in TOOL_SPECS["running_agents"]["description"].replace("「모름」", "")
