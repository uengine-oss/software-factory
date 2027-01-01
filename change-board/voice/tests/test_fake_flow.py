"""fake 엔진 통합 시험 — 실제 Pipecat 파이프라인(문맥 집계 · 함수 호출 · 비동기 도구 결과)을 지난다.

상태 질문 → 읽기 답, 지시 → 되읽기 → 「응」 → delegate → 접수 → say 로 결과 알림,
오래 걸리는 도구 중에도 대화가 이어짐, 끼어들어도 읽기 도구가 취소되지 않음, 쌓인 알림은 첫마디.
"""
import asyncio
import json

import pytest
from pipecat.frames.frames import InterruptionFrame

from voicefront.front import VoiceRuntime

SCRIPT = {
    "지금 뭐 돌고 있어?": {"call": "status"},
    "검수 기다리는 거 있어?": {"call": "list_changes", "args": {"stage": "검수 대기"}},
    "밀스톤 영상 다시 찍어": {"call": "readback", "args": {"text": "밀스톤 change 영상 다시 찍기", "heard": "$heard"}},
    "응": {"call": "delegate", "args": {"token": "$last_token"}},
    "바로 맡겨": {"call": "delegate", "args": {"token": "rb-none"}},
    "고마워": {"say": "네."},
}


@pytest.fixture
def script_cfg(cfg, tmp_path):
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


async def say_and_wait(rt, text, n_more=1, timeout=8):
    n = len(rt.bot_lines)
    await rt.user_says(text)
    await rt.wait_bot(n + n_more, timeout)
    return [b["text"] for b in rt.bot_lines[n:]]


def inbox(cfg):
    p = cfg.voice_inbox
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


async def test_status_question_is_answered_from_the_ledger(script_cfg):
    rt = await started(script_cfg)
    try:
        assert (await say_and_wait(rt, "지금 뭐 돌고 있어?"))[0].startswith("열린 change 6건")
        assert (await say_and_wait(rt, "검수 기다리는 거 있어?"))[0].startswith("「검수 대기」 단계 change 1건")  # 하나는 판단 보류(v1.41)
        assert [c["name"] for c in rt.tool_calls] == ["status", "list_changes"]
    finally:
        await rt.stop()


async def test_delegate_flow_then_orchestrator_says(script_cfg):
    rt = await started(script_cfg)
    try:
        assert await say_and_wait(rt, "밀스톤 영상 다시 찍어", timeout=1.5) == []  # 소리로 되읽지 않음(화면 카드 — test_grounded)
        assert [c["name"] for c in rt.tool_calls] == ["readback"]
        assert inbox(script_cfg) == []  # 되읽기만으로는 아무것도 넘기지 않음
        out = await say_and_wait(rt, "응")
        [line] = inbox(script_cfg)
        assert out == [f"맡겼어요. 접수 {line['id']}."]
        assert line["text"] == "밀스톤 change 영상 다시 찍기" and line["heard"] == "밀스톤 영상 다시 찍어"
        assert line["who"] == "me@example.invalid"
        # 오케스트레이터가 say 로 결과를 알림 → 대화에 들어가 말함
        n = len(rt.bot_lines)
        await rt.dispatcher.submit({"id": "S-1", "text": "밀스톤 영상 두 편 올렸어요", "ref": line["id"], "urgent": False})
        await rt.wait_bot(n + 1, 5)
        assert rt.bot_lines[-1]["text"] == "밀스톤 영상 두 편 올렸어요"
        assert any(r["kind"] == "say" and r["ref"] == line["id"] for r in rt.log.rows)
    finally:
        await rt.stop()


async def test_unconfirmed_delegate_is_not_spoken_as_done(script_cfg):
    rt = await started(script_cfg)
    try:
        out = await say_and_wait(rt, "바로 맡겨")
        assert out[0].startswith("아직 맡기지 않았어요") and "맡겼어요" not in out[0]
        assert inbox(script_cfg) == []
    finally:
        await rt.stop()


async def test_orchestrator_notice_is_not_a_person_reply(script_cfg):
    rt = await started(script_cfg)
    try:
        await say_and_wait(rt, "밀스톤 영상 다시 찍어")
        turns = len(rt.session.user_turns)
        n = len(rt.bot_lines)
        await rt.dispatcher.submit({"id": "S-2", "text": "응", "ref": "", "urgent": True})
        await rt.wait_bot(n + 1, 5)
        assert len(rt.session.user_turns) == turns  # 알림은 사람의 「응」으로 세지 않음
    finally:
        await rt.stop()


async def test_long_tool_does_not_block_the_conversation(script_cfg):
    rt = await started(script_cfg, tools_kw={"read_delay_secs": 1.5})
    try:
        await rt.user_says("지금 뭐 돌고 있어?")
        await asyncio.sleep(0.2)
        # 상태 도구가 도는 동안 다른 말을 하고, 끼어들기 신호도 보낸다
        await rt.worker.queue_frames([InterruptionFrame()])
        await rt.user_says("고마워")
        await rt.wait_bot(1, 3)
        assert rt.bot_lines[0]["text"] == "네."  # 느린 도구를 기다리지 않고 먼저 답함
        await rt.wait_bot(2, 5)
        assert rt.bot_lines[1]["text"].startswith("열린 change 6건")  # 늦게 온 결과도 말함(취소되지 않음)
        assert rt.bot_lines[1]["t"] - rt.bot_lines[0]["t"] > 0.8
    finally:
        await rt.stop()


async def test_pending_say_becomes_first_words(script_cfg):
    pending = [{"id": "S-9", "text": "어제 맡긴 로그인 수정은 검수 요청까지 올렸어요", "ref": "V-1216-02", "urgent": False}]
    rt = await started(script_cfg, pending=pending)
    try:
        await rt.wait_bot(1, 5)
        assert rt.bot_lines[0]["text"] == "(접수 V-1216-02) 어제 맡긴 로그인 수정은 검수 요청까지 올렸어요"
    finally:
        await rt.stop()


async def test_say_waits_while_speaking_but_urgent_does_not(script_cfg):
    rt = await started(script_cfg)
    try:
        rt.speaking = True
        await rt.dispatcher.submit({"id": "S-3", "text": "보통 알림", "ref": "", "urgent": False})
        await rt.dispatcher.submit({"id": "S-4", "text": "급한 알림", "ref": "", "urgent": True})
        await rt.wait_bot(1, 3)
        await asyncio.sleep(0.5)
        assert [b["text"] for b in rt.bot_lines] == ["급한 알림"]
        rt.speaking = False
        await rt.wait_bot(2, 3)
        assert [b["text"] for b in rt.bot_lines] == ["급한 알림", "보통 알림"]
    finally:
        await rt.stop()


async def test_transcript_log_is_private(script_cfg):
    rt = await started(script_cfg)
    try:
        await say_and_wait(rt, "지금 뭐 돌고 있어?")
    finally:
        await rt.stop()
    logdir = script_cfg.voice_dir / "log"
    assert oct(logdir.stat().st_mode & 0o777) == "0o700"
    files = list(logdir.glob("*.jsonl"))
    assert files and all(oct(f.stat().st_mode & 0o777) == "0o600" for f in files)


async def test_session_closes_when_idle(script_cfg, monkeypatch):
    import voicefront.front as front

    monkeypatch.setattr(front, "IDLE_SESSION_SECS", 1.0)
    rt = await started(script_cfg)
    try:
        await say_and_wait(rt, "지금 뭐 돌고 있어?")
        for _ in range(60):
            if not rt.alive:
                break
            await asyncio.sleep(0.1)
        assert rt.alive is False  # 아무 말이 없으면 닫힘
    finally:
        await rt.stop()


async def test_long_session_renews_with_recent_summary(script_cfg):
    """세션 길이 제한 — 정한 시간이 지나고 쉬는 틈에 새 세션으로 잇고, 최근 대화 요약 · 확인을 기다리는 되읽기를 넘긴다."""
    script_cfg.renew_secs = 1
    rt = await started(script_cfg)
    try:
        await say_and_wait(rt, "지금 뭐 돌고 있어?")
        await say_and_wait(rt, "밀스톤 영상 다시 찍어")
        before = rt.renewals
        for _ in range(60):
            if rt.renewals > before:
                break
            await asyncio.sleep(0.1)
        assert rt.renewals > before
        summary = rt.engine.llm.renewed[-1]  # 되읽기 뒤에 이은 세션의 요약
        assert summary.startswith("[이전 세션 요약")
        assert "사람: 지금 뭐 돌고 있어?" in summary and "앞단: 열린 change 6건" in summary
        token = next(iter(rt.session.readbacks))
        assert f"「밀스톤 change 영상 다시 찍기」(token {token})" in summary
        assert rt.context.get_messages() == [] or len(rt.context.get_messages()) < 4  # 긴 기록은 다시 보내지 않음
        # 새 세션에서도 대화가 이어진다
        out = await say_and_wait(rt, "검수 기다리는 거 있어?")
        assert out[0].startswith("「검수 대기」 단계 change 1건")  # 하나는 판단 보류(v1.41)
        assert any(r["kind"] == "session-renew" for r in rt.log.rows)
    finally:
        await rt.stop()


async def test_renew_waits_while_tool_runs(script_cfg):
    script_cfg.renew_secs = 1
    rt = await started(script_cfg, tools_kw={"read_delay_secs": 2.0})
    try:
        await rt.user_says("지금 뭐 돌고 있어?")
        await asyncio.sleep(1.3)
        assert rt.tools_in_flight and rt.renewals == 0  # 도구가 도는 동안은 잇지 않음
        await rt.wait_bot(1, 4)
        for _ in range(40):
            if rt.renewals:
                break
            await asyncio.sleep(0.1)
        assert rt.renewals >= 1 and not rt.tools_in_flight
    finally:
        await rt.stop()


async def test_upstream_transcription_counts_as_person_once(script_cfg):
    """OpenAI Realtime 처럼 받아쓴 말이 위쪽으로 와도 사람 말로 한 번만 센다(되읽기 뒤 「응」 확인)."""
    from pipecat.frames.frames import TranscriptionFrame
    from pipecat.processors.frame_processor import FrameDirection

    rt = await started(script_cfg)
    try:
        await say_and_wait(rt, "밀스톤 영상 다시 찍어")
        before = len(rt.session.user_turns)
        await rt.engine.llm.push_frame(TranscriptionFrame("응", "", "2026-12-18T00:00:00Z"), FrameDirection.UPSTREAM)
        await asyncio.sleep(0.3)
        assert len(rt.session.user_turns) == before + 1
        assert rt.user_lines[-1]["text"] == "응" and rt.user_lines[-1]["via"] == "voice"
        token = next(iter(rt.session.readbacks))
        r = await rt.tools.delegate(token)
        assert r["ok"] and r["receipt"]
    finally:
        await rt.stop()


async def test_renew_failure_is_logged_and_retried(script_cfg):
    script_cfg.renew_secs = 1
    rt = await started(script_cfg)
    calls = []

    async def broken(summary):
        calls.append(summary)
        raise ConnectionError("끊김")

    rt.engine.renew = broken
    try:
        for _ in range(40):
            if calls:
                break
            await asyncio.sleep(0.1)
        await asyncio.sleep(0.2)
        assert calls and rt.alive and rt.renewals == 0  # 세션은 닫히지 않음
        assert any(r["kind"] == "session-renew-failed" for r in rt.log.rows)
        assert rt.errors.rows["session-renew-failed"]["n"] == 1  # 그동안의 말이 전해지지 않는다고 화면에 알림
    finally:
        await rt.stop()
