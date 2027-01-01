"""정보 질문 흐름.

- 오케스트레이터에게 묻기: voice-inbox.jsonl 에 kind=question 줄 · 접수 번호 · 같은 분 같은 질문은 한 줄.
- 화면 본문: 도구 결과의 screen(마크다운 원문)은 엔진을 거치지 않고 화면으로, 엔진에는 screen_shown 표시만.
- say --md: 말할 글 없이 화면 본문만 · 파일 큐에 md 그대로 · 다음 접속 첫마디 「화면에 정리해 뒀어요」.
"""
import asyncio
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from voicefront.board import Board
from voicefront.front import VoiceRuntime
from voicefront.inbox import VoiceInbox
from voicefront.prompts import FRONT_INSTRUCTIONS, opening_text
from voicefront.sayq import FileSayQueue, make_item
from voicefront.tools import TOOL_SPECS, FactoryTools, Session

SAY = Path(__file__).resolve().parents[1] / "bin" / "say"


def inbox_lines(p: Path):
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def tools_for(state, now):
    inbox = VoiceInbox(state / "voice-inbox.jsonl", now=now)
    return FactoryTools(Board(state, now=now), inbox, Session("me@example.invalid"), reply_wait_secs=0.1)


async def test_ask_orchestrator_writes_a_question_line(state, now):
    t = tools_for(state, now)
    r = await t.call("ask_orchestrator", {"question": "지금 에이전트들이 뭐 하는지", "heard": "지금 에이전트들 뭐 해"})
    # (12-20) 질문은 일 맡기기가 아니다 — 질문 번호(ref)만, receipt 없음, 말에 「접수」 · 번호 없음
    assert r["ok"] and r["ref"] == "V-1217-01" and "receipt" not in r
    assert r["say"] == "작업 채팅에 물어볼게요. 답이 오면 바로 띄울게요."
    assert "접수" not in r["say"] and "V-" not in r["say"]
    [line] = inbox_lines(state / "voice-inbox.jsonl")
    assert line["kind"] == "question" and line["text"] == "지금 에이전트들이 뭐 하는지" and line["heard"] == "지금 에이전트들 뭐 해"
    assert oct((state / "voice-inbox.jsonl").stat().st_mode & 0o777) == "0o600"
    # 같은 분에 같은 질문을 두 번 불러도 한 줄 · 같은 질문 번호
    again = await t.call("ask_orchestrator", {"question": "지금 에이전트들이 뭐 하는지", "heard": "지금 에이전트들 뭐 해"})
    assert again["ref"] == "V-1217-01" and len(inbox_lines(state / "voice-inbox.jsonl")) == 1
    assert t.inbox.is_question("V-1217-01") and not t.inbox.is_question("V-1217-99")
    assert (await t.call("ask_orchestrator", {"question": "  "}))["ok"] is False


async def test_question_and_delegate_lines_share_numbering_but_differ_in_kind(state, now):
    t = tools_for(state, now)
    await t.call("ask_orchestrator", {"question": "채팅에서 기다리는 결정 있어?"})
    t.session.note_user("영상 다시 찍어")
    rb = t.readback("영상 다시 찍기", "영상 다시 찍어")
    t.session.note_user("응")
    d = await t.delegate(rb["token"])
    q, dl = inbox_lines(state / "voice-inbox.jsonl")
    assert q["id"] == "V-1217-01" and dl["id"] == d["receipt"] == "V-1217-02"
    assert t.inbox.is_question("V-1217-01") and not t.inbox.is_question("V-1217-02")  # 질문 번호 · 접수 번호를 줄의 kind 로 가름
    assert d["say"] == "맡겼어요. 접수 V-1217-02."  # 맡기기는 그대로 「접수」
    old = {"at", "who", "text", "heard", "id", "fp"}
    assert "kind" not in dl and set(dl) == old | {"said", "prev", "confirm"}  # 예전 6칸은 그대로 + 새 칸(voice-front-grounded-and-verbatim)
    assert dl["prev"] == "V-1217-01" and [x["text"] for x in dl["said"]] == ["영상 다시 찍어"] and dl["confirm"] == ["응"]
    ev = Board(state, now=now).recent_events()
    kinds = [(e["kind"], e["result"]) for e in ev["events"] if str(e["key"]).startswith("V-")]
    assert kinds == [("음성 질문", "물음"), ("음성", "맡김")]
    assert "오늘 음성으로 맡긴 일은 1건" in ev["summary"]  # 묻기는 맡긴 일로 세지 않음


def test_instructions_say_ask_only_when_ledger_cannot_answer():
    assert "ask_orchestrator" in FRONT_INSTRUCTIONS and "장부" in TOOL_SPECS["ask_orchestrator"]["description"]
    # (12-19 V-1219-06) AI CTO 는 오케스트레이터 자신 — 남을 부르지 않고 「작업 중인 채팅에서 확인」, 답 중간 자기소개 없음, 두 원천
    assert "오케스트레이터는 남이 아니라 너다" in FRONT_INSTRUCTIONS and "작업 중인 채팅" in FRONT_INSTRUCTIONS
    assert "자기소개를 끼워 넣지 않는다" in FRONT_INSTRUCTIONS and "두 원천이 있다" in FRONT_INSTRUCTIONS
    assert "채팅에서 확인해 보니" in FRONT_INSTRUCTIONS
    assert "오케스트레이터에게" not in TOOL_SPECS["ask_orchestrator"]["description"]
    assert "AI CTO" in FRONT_INSTRUCTIONS
    assert "screen_shown" in FRONT_INSTRUCTIONS


# ---- 화면 본문(fake 엔진 · 실제 Pipecat 파이프라인) ----------------------------------------------------
SCRIPT = {
    "voice-front 아키텍처 어떻게 됐어?": {"call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "구조"}},
    "최근에 끝난 거 뭐 있어?": {"call": "recent_done", "args": {"days": 7}},
    "지금 에이전트들 뭐 하는지 물어봐 줘": {"call": "ask_orchestrator", "args": {"question": "지금 에이전트들이 뭐 하는지", "heard": "$heard"}},
    "(시험) 받아쓰기 조각": {"transcribe": {"deltas": ["최근에", " 완료한", " 건들이", "?"], "final": "최근에 완료한 건들이?"}},
    "(시험) 빈 받아쓰기": {"transcribe": {"deltas": [], "final": ""}},
}


@pytest.fixture
def info_cfg(cfg, tmp_path):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    return cfg


async def started(cfg, **kw) -> VoiceRuntime:
    rt = VoiceRuntime(cfg, "me@example.invalid", **kw)
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt


async def test_tool_markdown_goes_to_screen_not_through_engine(info_cfg):
    rt = await started(info_cfg)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        sent.append(data)

    rt.emit = capture
    try:
        n = len(rt.bot_lines)
        await rt.user_says("voice-front 아키텍처 어떻게 됐어?")
        await rt.wait_bot(n + 1, 8)
        await asyncio.sleep(0.1)
        [doc] = [m for m in sent if m.get("type") == "doc"]
        assert doc["title"].startswith("board/voice-front-phase1 · design · 1. 구조")
        assert "```mermaid" in doc["md"] and "flowchart LR" in doc["md"] and "| 부품 | 하는 일 |" in doc["md"]
        [res] = [r["result"] for r in rt.tool_results if r["name"] == "change_doc"]
        assert "screen" not in res and res["screen_shown"] == doc["title"]  # 엔진은 그림 코드를 다시 쓰지 않음
        assert rt.bot_lines[-1]["text"].endswith("을 화면에 띄웠어요.")
        assert rt.screens[0]["chars"] == len(doc["md"])
        # 끝난 것 — 표(예시 장부의 날짜에 맞춰 본다)
        rt.tools.board._now = lambda: datetime.fromisoformat("2026-12-17T12:00:00+09:00")
        await rt.user_says("최근에 끝난 거 뭐 있어?")
        await rt.wait_bot(n + 2, 8)
        await asyncio.sleep(0.1)
        docs = [m for m in sent if m.get("type") == "doc"]
        assert len(docs) == 2 and "| 2026-12-16 | `notes/old-thing` |" in docs[1]["md"]
    finally:
        await rt.stop()


async def test_ask_orchestrator_in_flow(info_cfg):
    rt = await started(info_cfg)
    try:
        n = len(rt.bot_lines)
        await rt.user_says("지금 에이전트들 뭐 하는지 물어봐 줘")
        await rt.wait_bot(n + 1, 8)
        [line] = inbox_lines(info_cfg.voice_inbox)
        assert line["kind"] == "question" and line["heard"] == "지금 에이전트들 뭐 하는지 물어봐 줘"
        assert rt.bot_lines[-1]["text"] == "작업 채팅에 물어볼게요. 답이 오면 바로 띄울게요."
        assert "접수" not in rt.bot_lines[-1]["text"]
        # 오케스트레이터가 say --ref --md 로 답함 → 말은 짧게, 화면에 본문
        sent = []
        rt.rtvi_on = True

        async def capture(data):
            sent.append(data)

        rt.emit = capture
        injected = []
        real_inject = rt.engine.inject

        async def spy(worker, text):
            injected.append(text)
            await real_inject(worker, text)

        rt.engine.inject = spy
        await rt.dispatcher.submit({"id": "S-7", "text": "에이전트 두 개가 돌고 있어요", "ref": line["id"], "urgent": False,
                                    "md": "| 에이전트 | 하는 일 |\n|---|---|\n| a | 시험 |"})
        await rt.wait_bot(n + 2, 5)
        assert rt.bot_lines[-1]["text"] == "에이전트 두 개가 돌고 있어요"
        [notice] = [m for m in sent if m.get("type") == "notice"]
        assert notice["ref"] == line["id"] and notice["md"].startswith("| 에이전트 |") and notice["asked"] is True
        # (12-20) 엔진이 받는 알림 머리에도 「접수 V-…」가 없다(물어본 것의 답) — 엔진이 따라 읽지 않게
        assert injected and injected[0].startswith("[오케스트레이터 알림 · 물어본 것의 답]") and "접수" not in injected[0]
        assert line["id"] not in injected[0]
    finally:
        await rt.stop()


# ---- say --md ---------------------------------------------------------------------------------------
def run_say(args, state, stdin=None):
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_SAY_PORT": "9"}  # 앞단 없음 → 파일 큐
    env.pop("VOICE_LOG_DIR", None)
    return subprocess.run(["/usr/bin/python3", str(SAY), *args], env=env, input=stdin, capture_output=True, text=True, timeout=20)


def test_say_md_from_file_and_stdin_goes_to_file_queue(state, tmp_path):
    f = tmp_path / "a.md"
    f.write_text("## 구조\n\n```mermaid\nflowchart LR\n  A --> B\n```\n", encoding="utf-8")
    r = run_say(["--md", str(f), "--ref", "V-1217-04"], state)  # 말할 글 없이 본문만
    assert r.returncode == 0, r.stderr
    r = run_say(["표 보냈어요", "--md", "-"], state, stdin="| a | b |\n|---|---|\n| 1 | 2 |\n")
    assert r.returncode == 0, r.stderr
    q = FileSayQueue(state / "voice" / "say-queue.jsonl")
    a, b = q.peek()
    assert a["text"] == "" and a["md"].startswith("## 구조") and "flowchart LR" in a["md"] and a["ref"] == "V-1217-04"
    assert b["text"] == "표 보냈어요" and b["md"].startswith("| a | b |")
    # 다음 접속 첫마디 — 본문만 있는 것은 「화면에 정리해 뒀어요」
    op = opening_text([a, b])
    assert "(접수 V-1217-04) 화면에 정리해 뒀어요." in op and "표 보냈어요" in op
    # (12-20) 그 번호가 질문 번호면 첫마디에 「접수」 없이
    op = opening_text([a, b], asked=lambda ref: ref == "V-1217-04")
    assert "(물어본 것의 답) 화면에 정리해 뒀어요." in op and "접수" not in op


def test_say_md_errors(state, tmp_path):
    assert run_say([], state).returncode == 2  # 글도 본문도 없음
    assert run_say(["--md", str(tmp_path / "없는.md")], state).returncode == 2
    assert run_say(["--md", "-"], state, stdin="   \n").returncode == 2
    with pytest.raises(ValueError):
        make_item("", md="  ")
    long = make_item("", md="가" * 200000)["md"]
    assert len(long) <= 100000 and long.endswith("…(본문이 길어 줄였어요)")


async def test_pending_md_only_item_is_spoken_short_and_shown(info_cfg):
    pending = [make_item("", ref="V-1216-03", md="### 결과\n\n- 하나\n- 둘\n")]
    rt = await started(info_cfg, pending=pending)
    try:
        await rt.wait_bot(1, 5)
        assert rt.bot_lines[0]["text"] == "(접수 V-1216-03) 화면에 정리해 뒀어요."
    finally:
        await rt.stop()


async def test_transcript_pieces_count_once_and_empty_final_not_at_all(info_cfg):
    """받아쓰기 조각(끝 아님)은 사람 말로 세지 않고, 끝 받아쓰기만 한 번 센다. 빈 끝 받아쓰기는 세지 않는다(화면 말풍선도 같은 규칙)."""
    rt = await started(info_cfg)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        sent.append(data)

    rt.emit = capture
    try:
        await rt.user_says("(시험) 받아쓰기 조각")
        for _ in range(60):
            if any(u["text"] == "최근에 완료한 건들이?" for u in rt.user_lines):
                break
            await asyncio.sleep(0.05)
        texts = [u["text"] for u in rt.user_lines]
        assert texts.count("최근에 완료한 건들이?") == 1 and "최근에" not in texts
        n = len(rt.user_lines)
        await rt.user_says("(시험) 빈 받아쓰기")
        await asyncio.sleep(0.5)
        assert [u["text"] for u in rt.user_lines[n:]] == ["(시험) 빈 받아쓰기"]  # 글로 보낸 말 하나뿐
        # 빈 받아쓰기 뒤에도 대화가 이어진다(사람 차례가 열린 채 남지 않음)
        b = len(rt.bot_lines)
        t0 = rt.now()
        await rt.user_says("voice-front 아키텍처 어떻게 됐어?")
        await rt.wait_bot(b + 1, 8)
        assert rt.bot_lines[-1]["text"].endswith("을 화면에 띄웠어요.")
        assert rt.bot_lines[-1]["t"] - t0 < 2.0, rt.bot_lines[-1]["t"] - t0  # 사람 차례가 열린 채 기다리지 않음
    finally:
        await rt.stop()
