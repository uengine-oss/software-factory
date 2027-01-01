"""가상 직원 목소리(change persona-avatar-ai-cto) — 가짜 엔진 + 시험용 목소리 서버로 실제 파이프라인을 지난다(키 없음 · 모델 없음)."""
import asyncio
import json
import time

import pytest
import pytest_asyncio
from pipecat.frames.frames import InterruptionFrame

from paced_transport import PacedTransport
from voice_stub import VoiceStub
from voicefront.front import VoiceRuntime

LONG = "지금 열려 있는 일은 여섯 건입니다. 그 가운데 검수를 기다리는 일은 한 건입니다. 나머지 다섯 건은 구현하고 있습니다. 급한 일은 없습니다."
MIXED = "성공률은 97%, 응답은 1,250ms 입니다.\n\n| 이름 | 값 |\n|---|---|\n| 가 | 1 |\n\nPR 387 을 먼저 보세요."
SCRIPT = {
    "짧은 문장": {"say": "지금은 두 건을 만들고 있어요."},
    "길게": {"say": LONG},
    "섞어서": {"say": MIXED},
    "짧게": {"say": "네."},
    "밀스톤 영상 다시 찍어": {"call": "readback", "args": {"text": "밀스톤 change 영상 다시 찍기", "heard": "$heard"}},
    "응": {"call": "delegate", "args": {"token": "$last_token"}},
    "지금 뭐 돌고 있어?": {"call": "status"},
}


@pytest.fixture
def stub():
    s = VoiceStub()
    yield s
    s.close()


@pytest_asyncio.fixture
async def open_rt(cfg, tmp_path, stub):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script, cfg.persona_tts_url = p, stub.url
    cfg.persona_first_wait = cfg.persona_stall_wait = 0.6
    made = []

    async def _open(speed=1.0, local_voice=True, **kw):
        out = PacedTransport(speed)
        rt = VoiceRuntime(cfg, "me@example.invalid", transport=out, local_voice=local_voice, **kw)
        rt.sent = []
        emit = rt.emit

        async def spy(msg):
            rt.sent.append({**msg, "_t": time.monotonic()})
            await emit(msg)

        rt.emit = spy
        made.append(rt)
        rt.start()
        for _ in range(100):
            if rt.alive:
                break
            await asyncio.sleep(0.02)
        await asyncio.sleep(0.2)
        await rt.kickoff()
        await until(idle(rt))
        await asyncio.sleep(0.1)
        rt.out = out
        out.sounds.clear()
        rt.sent.clear()
        stub.said.clear()
        return rt

    yield _open
    for rt in made:
        await rt.stop()


async def until(ok, timeout=8.0):
    t = time.monotonic()
    while not ok():
        if time.monotonic() - t > timeout:
            raise AssertionError("기다리던 일이 일어나지 않음")
        await asyncio.sleep(0.01)


def idle(rt):
    return lambda: not rt.speaking and not (rt.voice and rt.voice.talking)


def kinds(rt, t):
    return [m for m in rt.sent if m["type"] == t]


async def ask(rt, text):
    n = len(rt.bot_lines)
    await rt.user_says(text)
    await until(lambda: len(rt.bot_lines) > n)
    return rt.bot_lines[-1]


async def test_answer_is_spoken_sentence_by_sentence_and_text_comes_first(open_rt, stub):
    rt = await open_rt(speed=6)
    t0 = time.monotonic()
    row = await ask(rt, "길게")
    assert row["text"] == LONG and time.monotonic() - t0 < 0.5  # 글은 소리를 기다리지 않고 한 번에
    await until(lambda: rt.speaking)
    await until(idle(rt))
    assert len(stub.said) == 4 and "여섯 건입니다" in stub.said[0]
    secs = sum(n for _, n in rt.out.sounds) / 2 / 24000
    assert secs == pytest.approx(sum(max(0.5, len(s) / 7) for s in stub.said), abs=1.0)
    assert not kinds(rt, "voice-fallback") and not kinds(rt, "bot-cut")


async def test_connecting_wakes_a_cold_voice_server_and_first_answer_waits_for_it(open_rt, stub):
    """오래 쉰 서버는 첫 소리에 5초를 넘긴다(실제로 겪음) — 깨우는 동안의 첫 답이 「느림」으로 넘어가지 않는다."""
    stub.warm_secs = 1.8  # 첫 소리 한도(0.6초)보다 김
    rt = await open_rt(speed=6)
    row = await ask(rt, "길게")
    assert row["text"] == LONG and stub.warmed == 1 and stub.said == []  # 글은 먼저 보이고 소리는 깰 때까지 기다림
    await until(lambda: rt.speaking)
    await until(idle(rt))
    assert len(stub.said) == 4 and stub.warmed == 1 and not kinds(rt, "voice-fallback")


async def test_table_is_on_screen_only_and_numbers_are_read(open_rt, stub):
    rt = await open_rt(speed=8)
    row = await ask(rt, "섞어서")
    assert "| 가 | 1 |" in row["text"]
    await until(lambda: rt.speaking)
    await until(idle(rt))
    said = " ".join(stub.said)
    assert "|" not in said and "가 1" not in said
    assert "천이백오십" in said and "97%" in said and "PR 387" in said  # 쉼표 든 수만 한글로(나머지는 그대로 잘 읽음 — 재 봄)


async def test_barge_in_drops_everything_and_keeps_only_what_was_heard(open_rt, stub):
    rt = await open_rt(speed=1)
    row = await ask(rt, "길게")
    await until(lambda: rt.voice._live and rt.voice._live[0].heard >= 1)
    await asyncio.sleep(0.6)
    n = len(rt.out.sounds)
    await rt.worker.queue_frames([InterruptionFrame()])  # 화면의 글 보내기 · 사람 목소리와 같은 끼어들기
    await rt.user_says("짧게")
    await until(lambda: rt.bot_lines[-1]["text"] == "네.")
    await until(idle(rt))
    cut = kinds(rt, "bot-cut")
    assert len(cut) == 1 and cut[0]["seq"] == row["seq"]
    heard = cut[0]["heard"]
    assert heard.startswith("지금 열려 있는 일은 여섯 건입니다.") and LONG.startswith(heard) and len(heard) < len(LONG) * 0.7
    assert rt.engine.llm.trimmed == [heard] and row["text"] == heard
    assert "네." in stub.said[-1] and len(rt.out.sounds) > n


async def test_hush_stops_without_a_new_turn(open_rt):
    rt = await open_rt(speed=1)
    await ask(rt, "길게")
    await until(lambda: rt.speaking)
    await asyncio.sleep(0.3)
    assert await rt.hush()
    await until(lambda: not rt.speaking, 1.0)
    assert not rt.voice.talking and kinds(rt, "bot-cut")
    assert not await rt.hush()


async def test_readback_is_not_spoken_and_delegate_result_is(open_rt, stub, cfg):
    rt = await open_rt(speed=8)
    await rt.user_says("밀스톤 영상 다시 찍어")
    await until(lambda: any(c["name"] == "readback" for c in rt.tool_calls))
    await asyncio.sleep(0.4)
    assert stub.said == []  # 가정 A1 — 되읽기는 카드로만
    await ask(rt, "응")
    await until(lambda: stub.said)
    assert "맡겼어요" in stub.said[0]
    assert len(cfg.voice_inbox.read_text().splitlines()) == 1


@pytest.mark.parametrize("mode,reason", [("slow", "slow"), ("stall", "broken"), ("cut", "broken"), ("error", "broken")])
async def test_failing_voice_server_leaves_text_and_moves_to_builtin(open_rt, stub, mode, reason):
    rt = await open_rt(speed=4)
    stub.mode, stub.after = mode, 1  # 첫 문장은 정상, 둘째부터 실패
    row = await ask(rt, "길게")
    await until(lambda: kinds(rt, "voice-fallback"))
    m = kinds(rt, "voice-fallback")
    assert len(m) == 1 and m[0]["reason"] == reason and m[0]["next"] == "builtin" and m[0]["why"]
    await until(idle(rt))
    assert row["text"] == LONG  # 그 답은 글로 온전히 남음
    assert rt.engine.llm.builtin
    said = len(stub.said)
    assert (await ask(rt, "짧게"))["text"] == "네." and len(stub.said) == said  # 다음 답은 이 맥 목소리를 쓰지 않음
    assert len(kinds(rt, "voice-fallback")) == 1


@pytest.mark.parametrize("wake", [0, 3.5])  # 깨우느라 걸린 시간은 모으는 한도에 들지 않는다
async def test_busy_mac_gathers_sound_so_a_sentence_is_not_broken_up(open_rt, stub, cfg, wake):
    stub.warm_secs = wake
    stub.first, stub.speed = 1.1, 0.7  # 첫 조각이 늦고, 말하는 빠르기의 0.7배로 만들어짐
    rt = await open_rt(speed=1)
    rt.voice.client.first_wait, rt.voice.client.stall_wait = 4 if wake else 8, 4
    text = (await ask(rt, "짧은 문장"))["text"]
    await until(idle(rt), 20)
    at = [t for t, _ in rt.out.sounds]
    assert not kinds(rt, "voice-fallback") and text and at
    secs = sum(n for _, n in rt.out.sounds[:-1]) / 2 / 24000
    assert at[-1] - at[0] < secs * 1.4  # 0.4초 조각이 0.57초마다 온다 — 모으지 않으면 1.7배로 늘어진다(바쁜 맥의 시험 흔들림이 1.2배)


async def test_far_too_slow_voice_gives_up_early_instead_of_stuttering(open_rt, stub):
    rt = await open_rt(speed=1)
    rt.voice.client.first_wait, rt.voice.client.stall_wait = 8, 4
    stub.first, stub.speed = 1.1, 0.2
    t0 = time.monotonic()
    row = await ask(rt, "길게")
    await until(lambda: kinds(rt, "voice-fallback"), 8)
    assert kinds(rt, "voice-fallback")[0]["reason"] == "slow" and time.monotonic() - t0 < 6 and not rt.out.sounds
    assert row["text"] == LONG


async def test_voice_that_turns_far_too_slow_after_the_first_sentence_stops_there(open_rt, stub):
    rt = await open_rt(speed=1)
    rt.voice.client.first_wait, rt.voice.client.stall_wait = 8, 4
    stub.mode, stub.after = "busy", 1  # 첫 문장은 빠르고 둘째부터 0.2배
    row = await ask(rt, "길게")
    await until(lambda: kinds(rt, "voice-fallback"), 12)
    said = len(rt.out.sounds)
    await until(idle(rt))
    assert [m["reason"] for m in kinds(rt, "voice-fallback")] == ["slow"] and len(stub.said) == 2
    secs = sum(n for _, n in rt.out.sounds) / 2 / 24000
    assert said and secs == pytest.approx(max(0.5, len(stub.said[0]) / 7), abs=0.5)  # 첫 문장만 온전히 — 둘째를 띄엄띄엄 내지 않음
    assert row["text"] == LONG


async def test_dead_voice_server(open_rt, stub):
    rt = await open_rt(speed=4)
    stub.close()
    rt.waitcue.turn_end()  # 화면에서 글을 보내면 「생각 중」이 켜진다
    row = await ask(rt, "길게")
    await until(lambda: kinds(rt, "voice-fallback"))
    assert not rt.waitcue.shown  # 오지 않을 소리를 기다리는 표시를 남기지 않음
    assert kinds(rt, "voice-fallback")[0]["reason"] == "down" and row["text"] == LONG
    await until(idle(rt))
    assert (await ask(rt, "짧게"))["text"] == "네."


async def test_explain_steps_highlight_follows_the_sound(open_rt, stub):
    rt = await open_rt(speed=2)
    md = "```mermaid\nflowchart LR\n  A[브라우저] --> B[앞단]\n```"
    await rt.dispatcher.submit({"id": "S-1", "text": "그림을 보여 드려요", "md": md, "steps": [
        {"focus": ["A"], "say": "사람이 말하는 곳입니다."}, {"focus": ["B"], "say": "소리를 받는 곳입니다."}]})
    await until(lambda: len(kinds(rt, "focus")) >= 2, 15)
    await until(idle(rt))
    assert any("사람이 말하는 곳" in s for s in stub.said) and any("소리를 받는 곳" in s for s in stub.said)
    f = kinds(rt, "focus")
    assert f[1]["_t"] - f[0]["_t"] > 0.5  # 둘째 강조는 첫 말이 들린 뒤
    assert [m["step"] for m in kinds(rt, "bot") if "plan" in m] == [0, 1]
    before = [t for t, _ in rt.out.sounds if t < f[1]["_t"]]
    assert before


async def test_dictation_reads_short_answer_without_engine(open_rt, stub, cfg):
    rt = await open_rt(speed=6, mode="dictation")
    await rt.dispatcher.submit({"id": "S-1", "text": "두 가지로 정리했어요", "md": "# 긴 본문\n\n읽지 않을 글입니다.", "ref": "V-1"})
    await until(lambda: stub.said)
    await until(idle(rt))
    assert stub.said == ["두 가지로 정리했어요"]
    assert not kinds(rt, "bot") and len(kinds(rt, "notice")) == 1  # 알림 카드에 이미 있는 글을 말풍선으로 또 만들지 않음
    assert type(rt.engine.llm).__name__ == "RelayLLM"  # 유료 엔진이 아예 없음(가정 A2)


async def test_dictation_reads_the_lead_first_then_steps_follow_the_sound(open_rt, stub):
    rt = await open_rt(speed=2, mode="dictation")
    md = "```mermaid\nflowchart LR\n  A[브라우저] --> B[앞단]\n```"
    await rt.dispatcher.submit({"id": "S-1", "text": "그림을 보여 드려요", "md": md, "steps": [
        {"focus": ["A"], "say": "사람이 말하는 곳입니다."}, {"focus": ["B"], "say": "소리를 받는 곳입니다."}]})
    await until(lambda: len(kinds(rt, "focus")) >= 2, 15)
    await until(idle(rt))
    assert stub.said == ["그림을 보여 드려요", "사람이 말하는 곳입니다.", "소리를 받는 곳입니다."]
    f = kinds(rt, "focus")
    assert [t for t, _ in rt.out.sounds if t < f[0]["_t"]]  # 1단계 강조 앞에 앞말이 들림
    assert f[1]["_t"] - f[0]["_t"] > 0.5 and type(rt.engine.llm).__name__ == "RelayLLM"


async def test_piled_up_steps_are_captions_only_when_reading_is_on(open_rt, stub):
    """연결 전에 쌓인 알림은 읽지 않는다(EC-006) — 단계도 기다리지 않고 자막으로만."""
    rt = await open_rt(speed=4, mode="dictation")
    rt.remember_diagram("```mermaid\nflowchart LR\n  A[브라우저] --> B[앞단]\n```", "")
    t = time.monotonic()
    rt.start_explain([{"focus": ["A"], "say": "사람이 말하는 곳입니다."}, {"focus": ["B"], "say": "소리를 받는 곳입니다."}],
                     source="say", after_lead=True, opening=True)
    await until(lambda: len(kinds(rt, "focus")) >= 2)
    assert kinds(rt, "focus")[0]["_t"] - t < 1 and stub.said == [] and rt.out.sounds == []


async def test_clearing_the_talk_while_speaking_leaves_nothing(open_rt, stub, cfg):
    import httpx
    from voicefront.app import Front, create_app
    front = Front(cfg)
    from voicefront.history import ConversationLog
    rt = await open_rt(speed=1)
    who = "access-key"
    rt.who, front.runtime = who, rt
    rt.history = ConversationLog(front.history, who)
    await ask(rt, "길게")
    await until(lambda: rt.speaking)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(front), client=("127.0.0.1", 5)),
                                 base_url=f"http://127.0.0.1:{cfg.port}", headers={"x-voice-key": "k-test"}) as c:
        assert (await c.delete("/api/history")).status_code == 200
    await asyncio.sleep(0.2)
    assert front.history.load(who) == [] and not [p for p in front.history.dir.glob("*.jsonl") if p.stat().st_size]
    front.runtime = None


async def test_next_notice_comes_right_after_stop_reading(open_rt, stub):
    """「그만 읽기」 뒤에 온 답이 앞 말을 기다리지 않는다 — 끊긴 말에는 끝 신호가 없어 「답하는 중」이 남았던 것(화면 시험에서 찾음)."""
    rt = await open_rt(speed=1, mode="dictation")
    await rt.dispatcher.submit({"id": "S-1", "text": "세 가지를 확인했어요. 첫째는 화면이에요. 둘째는 소리예요."})
    await until(lambda: rt.speaking)
    assert await rt.hush()
    await until(idle(rt))
    t = time.monotonic()
    await rt.dispatcher.submit({"id": "S-2", "text": "한 번 더 정리했어요."})
    await until(lambda: "한 번 더 정리했어요." in stub.said)
    assert time.monotonic() - t < 1.5


async def test_urgent_notice_while_reading_stops_it_and_is_read_itself(open_rt, stub):
    rt = await open_rt(speed=1, mode="dictation")
    await rt.dispatcher.submit({"id": "S-1", "text": "세 가지를 확인했어요. 첫째는 화면이에요. 둘째는 소리예요. 셋째는 기록이에요."})
    await until(lambda: rt.speaking)
    await rt.dispatcher.submit({"id": "S-2", "text": "운영 배포가 끝났어요.", "urgent": True})
    await until(lambda: "운영 배포가 끝났어요." in stub.said, 3)
    n = len(rt.out.sounds)
    await until(idle(rt))
    assert len(rt.out.sounds) > n and "셋째는 기록이에요." not in stub.said[stub.said.index("운영 배포가 끝났어요."):]


async def test_steps_wait_for_a_waking_voice_server(open_rt, stub, monkeypatch):
    """깨우는 동안 첫 단계를 자막으로 넘기고, 늦게 깬 목소리가 지난 단계를 읽는 일이 없다."""
    from voicefront import explain
    monkeypatch.setattr(explain, "STEP_START_TIMEOUT", 0.8)
    stub.warm_secs = 3.5
    rt = await open_rt(speed=4, mode="dictation")
    md = "```mermaid\nflowchart LR\n  A[브라우저] --> B[앞단]\n```"
    await rt.dispatcher.submit({"id": "S-1", "text": "", "md": md, "steps": [
        {"focus": ["A"], "say": "사람이 말하는 곳입니다."}, {"focus": ["B"], "say": "소리를 받는 곳입니다."}]})
    await until(lambda: len(kinds(rt, "focus")) >= 2, 15)
    f = kinds(rt, "focus")
    assert [t for t, _ in rt.out.sounds if t < f[1]["_t"]], "소리 없이 다음 단계로 넘어감"
    await until(idle(rt))
    assert stub.said == ["사람이 말하는 곳입니다.", "소리를 받는 곳입니다."]


async def test_dictation_stays_silent_when_voice_fails(open_rt, stub):
    rt = await open_rt(speed=6, mode="dictation")
    stub.mode = "error"
    await rt.dispatcher.submit({"id": "S-1", "text": "두 가지로 정리했어요"})
    await until(lambda: kinds(rt, "voice-fallback"))
    assert kinds(rt, "voice-fallback")[0]["next"] == "text"


async def test_builtin_session_never_touches_the_voice_server(open_rt, stub):
    rt = await open_rt(local_voice=False)
    assert rt.voice is None and (await ask(rt, "길게"))["text"] == LONG
    await asyncio.sleep(0.3)
    assert stub.said == [] and not kinds(rt, "bot-cut")


async def test_local_voice_seconds_are_a_zero_cost_row(open_rt):
    rt = await open_rt(speed=8)
    await ask(rt, "길게")
    await until(lambda: rt.speaking)
    await until(idle(rt))
    rows = [r for r in rt.log.rows if r["kind"] == "voice"]
    assert rows[-1]["secs"] > 5 and rows[-1]["first_ms"] < 1000
