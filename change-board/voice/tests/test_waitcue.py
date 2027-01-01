"""도구를 찾는 동안의 신호(12-20 voice-front-tool-wait-cue) — 도구를 부른 때 켜고, 답이 시작되면 끈다. 파이프라인 hook + 단위."""
import asyncio
import json

from voicefront.front import VoiceRuntime
from voicefront.waitcue import DEFAULT_LABEL, LABELS, WaitCue, label_for


class Timers:
    def __init__(self):
        self.items = []

    def __call__(self, delay, cb):
        h = type("H", (), {"cancelled": False, "cancel": lambda self: setattr(self, "cancelled", True)})()
        self.items.append((delay, cb, h))
        return h

    def fire(self):
        for _, cb, h in self.items:
            if not h.cancelled:
                cb()


def make(sound=True):
    sent, now, timers = [], [0.0], Timers()
    c = WaitCue(sent.append, lambda: now[0], sound=sound, sound_delay=0.9, schedule=timers)
    c.timers = timers
    return c, sent, now


def plays(sent):
    return [m for m in sent if m.get("on") and m.get("sound")]


# ---- 단위 ----
def test_turn_end_shows_thinking_without_sound_then_tool_relabels_and_sounds_once():
    c, sent, now = make()
    c.turn_end()
    assert [(m["on"], m["label"], m["first"], m["sound"]) for m in sent] == [(True, "생각 중", True, False)]
    now[0] = 0.3
    c.tool_start("status")  # 시간 안에 도구 호출이 먼저 옴 — 그때 효과음
    assert (sent[-1]["label"], sent[-1]["first"], sent[-1]["sound"]) == ("장부 찾는 중", False, True)
    c.tool_start("change_doc")  # 이어 부름 — 이름표만
    assert (sent[-1]["label"], sent[-1]["sound"]) == ("장부 · 문서 찾는 중", False)
    c.timers.fire()  # 타이머는 접혔다
    assert len(plays(sent)) == 1
    c.answer_start("audio")
    assert sent[-1] == {"type": "wait", "on": False, "why": "audio"} and not c.waiting and not c.shown
    c.answer_start("audio")
    assert len([m for m in sent if not m["on"]]) == 1


def test_sound_after_delay_only_when_no_answer_yet():
    c, sent, _ = make()
    c.turn_end()
    assert c.timers.items[0][0] == 0.9
    c.timers.fire()  # 0.9초가 지나도 답이 없음
    assert len(plays(sent)) == 1 and plays(sent)[0]["label"] == "생각 중"
    c.tool_start("status")  # 뒤늦은 도구 호출은 다시 울리지 않음
    assert len(plays(sent)) == 1


def test_quick_answer_never_sounds():
    c, sent, _ = make()
    c.turn_end()
    c.answer_start("audio")  # 시간 안에 답 소리
    c.timers.fire()
    assert plays(sent) == [] and sent[-1]["on"] is False


def test_interrupt_clears_immediately():
    c, sent, _ = make()
    c.turn_end()
    c.answer_start("interrupted")
    assert sent[-1] == {"type": "wait", "on": False, "why": "interrupted"}
    c.timers.fire()
    assert plays(sent) == []


def test_labels_are_plain_and_unknown_tool_has_default():
    assert label_for("show_board") == "그림 준비 중"
    assert label_for("nope") == DEFAULT_LABEL == "찾는 중"
    assert all(v.endswith("중") for v in LABELS.values())


def test_instant_screen_tools_have_no_cue():
    c, sent, _ = make()
    c.tool_start("explain_diagram")
    c.tool_start("stage_view")
    assert sent == [] and not c.waiting


def test_dictation_mode_never_sounds_but_shows():
    c, sent, _ = make(sound=False)
    c.turn_end()
    c.tool_start("status")
    assert sent and plays(sent) == [] and c.timers.items == []


def test_silent_readback_leaves_no_cue_behind():
    """되읽기 뒤에는 소리 답이 없다 — 카드가 뜨면(front._audit) 끄고, 도구 알림이 그 뒤에 늦게 와도 다시 켜지 않는다."""
    c, sent, _ = make()
    c.turn_end()
    c.answer_start("readback")
    c.tool_start("readback")
    c.tool_start("readback", speaking=True)
    c.speaking_stopped()
    c.timers.fire()
    assert sent[-1]["on"] is False and not c.waiting and plays(sent) == []


def test_tool_without_turn_end_sounds_right_away():
    c, sent, _ = make()
    c.tool_start("status")
    assert sent[0]["first"] is True and sent[0]["sound"] is True


def test_stale_wait_after_45s_starts_a_new_one():
    c, sent, now = make()
    c.turn_end()
    now[0] = 50.0
    c.tool_start("asks")
    assert sent[-1]["first"] is True and sent[-1]["sound"] is True


def test_first_on_between_counts_thinking_start_as_signal():
    c, _, now = make()
    now[0] = 3.0
    c.turn_end()
    now[0] = 4.0
    c.answer_start("text")
    now[0] = 6.0
    c.tool_start("asks")
    assert c.first_on_between(2.5, 5.0) == 3.0
    assert c.first_on_between(5.0) == 6.0
    assert c.first_on_between(3.5, 5.0) is None


# ---- 파이프라인 hook(fake 엔진의 진짜 도구 호출 길) ----
SCRIPT = {"지금 뭐 돌고 있어?": {"call": "status"}, "고마워": {"say": "네."}}


async def started(cfg, **kw):
    rt = VoiceRuntime(cfg, "me@example.invalid", **kw)
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt


async def test_pipeline_emits_wait_on_at_tool_call_and_off_at_answer(cfg, tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    rt = await started(cfg, tools_kw={"read_delay_secs": 0.6})
    got = []
    rt.waitcue._emit = got.append
    try:
        n = len(rt.bot_lines)
        await rt.user_says("지금 뭐 돌고 있어?")
        for _ in range(50):
            if got:
                break
            await asyncio.sleep(0.02)
        assert got and got[0]["on"] is True and got[0]["label"] == "생각 중" and got[0]["sound"] is False  # 글을 보낸 순간
        for _ in range(50):
            if len(got) > 1:
                break
            await asyncio.sleep(0.02)
        assert got[1]["tool"] == "status" and got[1]["label"] == "장부 찾는 중" and got[1]["sound"] is True
        assert not rt.bot_lines[n:]  # 아직 답 전 — 도구가 도는 동안 켜져 있다
        await rt.wait_bot(n + 1, 5)
        assert got[-1]["on"] is False and got[-1]["why"] == "text"
        assert [m["on"] for m in got] == [True, True, False]
        on = rt.waitcue.events[0]["t"]
        assert rt.tool_calls[-1]["t"] - on < 0.1  # 도구를 부른 바로 그때
    finally:
        await rt.stop()


async def test_pipeline_interruption_clears_the_cue(cfg, tmp_path):
    from pipecat.frames.frames import InterruptionFrame

    p = tmp_path / "s.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    rt = await started(cfg, tools_kw={"read_delay_secs": 1.5})
    got = []
    rt.waitcue._emit = got.append
    try:
        await rt.user_says("지금 뭐 돌고 있어?")
        await asyncio.sleep(0.3)
        assert got and got[0]["on"]
        await rt.worker.queue_frames([InterruptionFrame()])
        await asyncio.sleep(0.3)
        assert got[-1] == {"type": "wait", "on": False, "why": "interrupted"}
    finally:
        await rt.stop()


async def test_runtime_sound_flag_by_mode(cfg):
    from voicefront.dictation import DICTATION, REALTIME

    for mode, sound in ((REALTIME, True), (DICTATION, False)):
        rt = VoiceRuntime(cfg, "me@example.invalid", mode=mode)
        assert rt.waitcue.sound is sound


async def test_server_vad_events_drive_thinking_and_interrupt(cfg):
    rt = VoiceRuntime(cfg, "me@example.invalid")
    got = []
    rt.waitcue._emit = got.append
    rt._on_engine_event({"dir": "in", "type": "input_audio_buffer.speech_stopped"})
    assert got[-1]["on"] and got[-1]["label"] == "생각 중"
    rt._on_engine_event({"dir": "in", "type": "input_audio_buffer.speech_started"})  # 다시 말하기 시작 — 곧바로 끔
    assert got[-1] == {"type": "wait", "on": False, "why": "interrupted"}
    rt._on_engine_event({"dir": "out", "type": "input_audio_buffer.speech_stopped"})  # 보낸 쪽 사건은 무시
    assert len(got) == 2
