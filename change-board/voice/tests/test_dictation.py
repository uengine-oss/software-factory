"""음성 입력 모드(local-dictation · 12-19) — 두 방식 전환 · 사람마다 기억 · 로컬 받아쓰기 경로 · 글로만 답하는 세션 · 자막 설명 · 방식별 비용.

- 로컬 받아쓰기 모델은 가짜(FakeTranscriber)로 바꿔 경로만 본다. 실제 모델 시험은 test_dictation_local.py(VOICE_LOCAL_STT_TEST=1).
- 엔진은 fake(대본) — 실제 Pipecat 파이프라인(문맥 집계 · 도구 호출)을 지난다.
"""
import asyncio
import io
import json
import struct
import sys
import wave
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from voicefront import dictation
from voicefront.app import Front, create_app
from voicefront.dictation import (
    DICTATION,
    REALTIME,
    AudioError,
    ModePrefs,
    cer,
    modes_for,
    read_wav,
    resolve_mode,
)
from voicefront.front import VoiceRuntime
from voicefront.prompts import STEP_MARK
from voicefront.usage import UsageMeter

K = {"X-Voice-Key": "k-test"}


def wav_bytes(secs=1.0, rate=16000, ch=1, freq=220.0, amp=0.3) -> bytes:
    t = np.arange(int(secs * rate)) / rate
    a = (np.sin(2 * np.pi * freq * t) * amp * 32767).astype("<i2")
    if ch > 1:
        a = np.repeat(a[:, None], ch, axis=1).reshape(-1)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(a.tobytes())
    return buf.getvalue()


class FakeTranscriber:
    """로컬 모델 대신 — 받은 소리 길이를 보고 정해 둔 글을 돌려준다(경로 시험용)."""

    def __init__(self, text="지금 뭐 돌고 있어?"):
        self.text = text
        self.calls = 0
        self.model = object()
        self.load_secs = 0.0
        self.repo = "fake/stt"
        self.label = "가짜 받아쓰기"

    def why_unavailable(self):
        return ""

    def load(self):
        pass

    def transcribe(self, audio, hotwords=None):
        self.calls += 1
        quiet = dictation.rms(audio) < dictation.QUIET_RMS
        return {"text": "" if quiet else self.text, "ms": 12, "audio_s": round(len(audio) / 16000, 2), "quiet": quiet}


def front_with_fake(cfg, text="지금 뭐 돌고 있어?"):
    f = Front(cfg)
    f.dictation.tr = FakeTranscriber(text)
    return f


# ---- 방식 · 기억 ------------------------------------------------------------------------------
def test_modes_by_engine_and_default(cfg):
    assert modes_for("openai-realtime") == (DICTATION, REALTIME) and modes_for("fake") == (DICTATION, REALTIME)
    assert modes_for("gemini-live") == (REALTIME,) and modes_for("gpt-live") == (REALTIME,)
    assert cfg.default_mode == DICTATION  # 값싼 방식이 기본
    assert resolve_mode(cfg, None) == DICTATION and resolve_mode(cfg, REALTIME) == REALTIME and resolve_mode(cfg, "x") == DICTATION
    cfg.engine = "gemini-live"
    assert resolve_mode(cfg, DICTATION) == REALTIME  # 비교 엔진은 실시간 대화만


def test_mode_prefs_per_person_file(tmp_path):
    p = ModePrefs(tmp_path)
    assert p.get("a") is None
    p.set("a", REALTIME)
    p.set("b", DICTATION)
    again = ModePrefs(tmp_path)
    assert again.get("a") == REALTIME and again.get("b") == DICTATION
    f = tmp_path / "modes.json"
    assert oct(f.stat().st_mode & 0o777) == "0o600"
    assert set(json.loads(f.read_text())) == {"a", "b"}  # 신원 글자만 — 키는 남기지 않음
    with pytest.raises(ValueError):
        p.set("a", "loud")


def test_mode_api_remembers_per_person(cfg):
    c = TestClient(create_app(front_with_fake(cfg)))
    assert c.get("/api/mode").status_code == 401
    d = c.get("/api/mode", headers=K).json()
    assert d["mode"] == DICTATION and d["modes"] == [DICTATION, REALTIME] and d["default"] == DICTATION
    assert d["dictation"]["stt"]["available"] is True and d["dictation"]["send_delay_ms"] == 1500
    r = c.post("/api/mode", headers=K, json={"mode": REALTIME}).json()
    assert r["mode"] == REALTIME and r["reconnect"] is False  # 세션 없음
    assert c.get("/api/mode", headers=K).json()["mode"] == REALTIME
    # 다른 사람(tailnet 신원)은 따로
    other = {**K, "Tailscale-User-Login": "two@example.invalid"}
    assert c.get("/api/mode", headers=other).json()["mode"] == DICTATION
    assert c.post("/api/mode", headers=K, json={"mode": "loud"}).status_code == 400
    assert "k-test" not in (cfg.voice_dir / "modes.json").read_text()


def test_comparison_engine_has_realtime_only(cfg):
    cfg.engine = "gemini-live"
    f = Front(cfg)
    assert f.dictation is None
    c = TestClient(create_app(f))
    d = c.get("/api/mode", headers=K).json()
    assert d["mode"] == REALTIME and d["modes"] == [REALTIME]
    assert c.post("/api/mode", headers=K, json={"mode": DICTATION}).status_code == 400
    assert c.post("/api/dictation", headers=K, content=wav_bytes()).status_code == 409


# ---- 소리 · 받아쓰기 경로 -------------------------------------------------------------------------
def test_read_wav_resamples_and_mixes():
    a, secs = read_wav(wav_bytes(1.0, rate=48000, ch=2))
    assert secs == pytest.approx(1.0, abs=0.01) and len(a) == 16000 and a.dtype == np.float32
    assert 0.15 < dictation.rms(a) < 0.25  # 사인 0.3 → rms 0.21
    with pytest.raises(AudioError):
        read_wav(b"not a wav")
    with pytest.raises(AudioError):
        read_wav(wav_bytes(dictation.MAX_AUDIO_SECS + 2))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:  # 8비트는 받지 않음
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(16000)
        w.writeframes(b"\x80" * 1600)
    with pytest.raises(AudioError):
        read_wav(buf.getvalue())


def test_cer_ignores_spacing_and_punctuation():
    assert cer("지금 뭐 돌고 있어?", "지금 뭐 돌고있어") == 0.0
    assert cer("세 개예요", "세계에요") == pytest.approx(0.5)  # 12-17 조사의 Nemotron 오류 — 4글자 중 2글자
    assert cer("", "") == 0.0


def test_dictation_api_transcribes_and_counts_zero_cost(cfg):
    f = front_with_fake(cfg)
    c = TestClient(create_app(f))
    assert c.post("/api/dictation", content=wav_bytes()).status_code == 401
    r = c.post("/api/dictation", headers={**K, "Content-Type": "audio/wav"}, content=wav_bytes(1.2))
    assert r.status_code == 200
    d = r.json()
    assert d["text"] == "지금 뭐 돌고 있어?" and d["audio_s"] == pytest.approx(1.2) and d["quiet"] is False
    assert d["model"] == "가짜 받아쓰기"
    # 무음은 받아쓰지 않는다(지어낸 글 막기)
    q = c.post("/api/dictation", headers=K, content=wav_bytes(1.0, amp=0.0)).json()
    assert q["text"] == "" and q["quiet"] is True
    assert c.post("/api/dictation", headers=K, content=b"").status_code == 400
    assert c.post("/api/dictation", headers=K, content=b"RIFFxxxx").status_code == 400
    # 세션이 없어도 오늘 받아쓰기 횟수에 0원으로 센다(방식 칸 dictation)
    rows = [json.loads(x) for x in next(cfg.voice_dir.glob("usage-*.jsonl")).read_text().splitlines()]
    assert [(r["kind"], r["mode"], r["usd"]) for r in rows] == [("local-stt", DICTATION, 0.0)] * 2
    assert all("text" not in r for r in rows)


def test_dictation_unavailable_is_503(cfg):
    f = Front(cfg)

    class Missing(FakeTranscriber):
        def why_unavailable(self):
            return "받아쓰기 모델이 이 맥에 없어요(x) — 새로 받지 않습니다"

    f.dictation.tr = Missing()
    c = TestClient(create_app(f))
    st = c.get("/api/mode", headers=K).json()["dictation"]["stt"]
    assert st["available"] is False and "새로 받지 않습니다" in st["why"]
    r = c.post("/api/dictation", headers=K, content=wav_bytes())
    assert r.status_code == 503 and "새로 받지 않습니다" in r.json()["detail"]


def test_transcriber_reports_missing_model_without_downloading(monkeypatch):
    """받아쓰기 도구는 있고 모델만 없을 때 — 받는 법을 알려 주고, 이 확인으로 내려받지는 않는다."""
    asked = []

    def nothing_here(repo, **kw):
        asked.append(kw.get("local_files_only"))
        raise OSError("없음")

    for name in ("mlx_audio", "mlx_audio.stt"):  # 애플 실리콘 맥에만 깔리는 도구라 어디서나 있는 것처럼
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=nothing_here))
    tr = dictation.LocalTranscriber("mlx-community/no-such-model-for-test")
    assert tr.available() is False and "install/ai_cto.py stt" in tr.why_unavailable() and set(asked) == {True}


def test_transcriber_says_so_where_it_cannot_run(monkeypatch):
    """애플 실리콘 맥이 아니면 모델을 받으라고 하지 않는다 — 받아도 쓸 수 없다."""
    monkeypatch.setitem(sys.modules, "mlx_audio", None)
    tr = dictation.LocalTranscriber("whisper-turbo")
    assert tr.available() is False and "이 기기에서 쓸 수 없어요" in tr.why_unavailable() and "ai_cto.py stt" not in tr.why_unavailable()


def test_transcriber_names():
    assert dictation.LocalTranscriber("whisper-turbo").processor == "openai/whisper-large-v3-turbo"


# ---- 글로만 답하는 세션 ---------------------------------------------------------------------------
SCRIPT = {
    "지금 뭐 돌고 있어?": {"call": "status"},
    "구조 그림으로 설명해 줘": {
        "call": "change_doc", "args": {"key": "voice-front", "doc": "design", "section": "구조"},
        "then": {"call": "explain_diagram", "args": {"title": "음성 앞단 구조", "steps": [
            {"say": "PWA 가 음성 앞단에 붙어요.", "focus": ["PWA", "GW"]},
            {"say": "앞단은 엔진과 말해요.", "focus": ["GW", "ENG"]},
        ]}},
    },
}


@pytest.fixture
def dcfg(cfg, tmp_path):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    cfg.fake_usage = {"input_tokens": 1500, "output_tokens": 180,
                      "input_token_details": {"text_tokens": 1200, "audio_tokens": 300, "cached_tokens": 800,
                                              "cached_tokens_details": {"text_tokens": 800, "audio_tokens": 0}},
                      "output_token_details": {"text_tokens": 40, "audio_tokens": 140}}
    cfg.caption_cps = 40.0  # 시험은 빨리
    return cfg


async def started(cfg, mode, **kw) -> VoiceRuntime:
    rt = VoiceRuntime(cfg, "access-key", mode=mode, **kw)
    sent = []
    rt.emit_log = sent

    async def emit(data):
        sent.append(data)
        rt.history.record(data)

    rt.emit = emit
    rt.rtvi_on = True  # 화면 알림을 sent 에 모은다(전송 없이)
    rt._emit_soon = lambda d: asyncio.get_running_loop().create_task(emit(d))
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt


async def test_dictation_session_has_no_engine_and_costs_zero(dcfg):
    """음성 입력 세션 = 엔진 없는 세션 — 리얼타임 엔진을 만들지 않고, 비용은 로컬 받아쓰기(0원)뿐이다."""
    dcfg.fake_greets = True  # 실시간 대화 흉내의 첫 인사도 음성 입력에서는 하지 않는다
    rt = await started(dcfg, DICTATION)
    try:
        assert rt.mode == DICTATION and rt.relay and rt.engine.name == "relay" and rt.explainer.captions is True
        await asyncio.sleep(0.3)
        assert rt.bot_lines == [] and not rt.context.get_messages()  # 첫 인사 없음 · 첫 문맥도 보내지 않음
        snap = rt.usage_meter.snapshot()
        assert snap["mode"] == DICTATION and snap["responses"] == 0 and snap["session_usd"] == 0
        assert snap["tokens"]["audio_in"] == snap["tokens"]["text_in"] == snap["tokens"]["text_out"] == 0
        # 받아쓰기(이 맥) — 0원 줄 · 칩 갱신
        rt.note_local_stt({"kind": "local-stt", "seconds": 1.4, "model": "fake/stt", "mode": DICTATION}, {"ms": 300, "text": "x"})
        await asyncio.sleep(0.05)
        snap2 = rt.usage_meter.snapshot()
        assert snap2["session_usd"] == 0 and snap2["responses"] == 0 and snap2["local_stt"]["session"] == 1
        assert snap2["by_mode"]["dictation"]["today_stt"] == 1 and snap2["by_mode"]["dictation"]["today_usd"] == 0
        assert [d for d in rt.emit_log if d.get("type") == "usage"][-1]["local_stt"]["session"] == 1
    finally:
        await rt.stop()


async def test_dictation_mode_never_calls_an_engine_and_realtime_does(dcfg):
    """엔진이 불리면 실패하게 해 둔(fake_fail_in_dictation) 음성 입력 세션 — 글을 보내도 엔진 프레임이 가지 않고, 실시간 대화는 엔진을 만든다."""
    dcfg.fake_fail_in_dictation = True
    rt = await started(dcfg, DICTATION)
    try:
        llm = rt.engine.llm
        assert rt.engine.name == "relay" and llm.strict and not hasattr(llm, "on_usage") and rt.engine.renew is None
        assert rt.usage_meter is not None and rt.usage_meter.mode == DICTATION
        await rt.user_says("지금 뭐 돌고 있어?")  # 옛 길(엔진 문맥에 글) — 지킴이가 막는다: 답도 없고 비용도 없음
        await asyncio.sleep(0.4)
        assert rt.bot_lines == [] and rt.usage_meter.snapshot()["responses"] == 0
    finally:
        await rt.stop()
    realtime = VoiceRuntime(dcfg, "access-key", mode=REALTIME)  # 실시간 대화는 그대로 엔진을 만든다
    assert realtime.engine.name == "fake" and hasattr(realtime.engine.llm, "on_usage")


async def test_dictation_answer_path_shows_notice_md_and_caption_steps_without_engine(dcfg):
    """엔진이 없어도 오케스트레이터의 답(say --md --steps)이 화면에 글 · 본문 · 그림 · 자막으로 온다(소리 · 엔진 글 없음)."""
    from voicefront.sayq import make_item

    rt = await started(dcfg, DICTATION)
    try:
        md = "# 구조\n\n```mermaid\nflowchart LR\n  PWA --> GW\n  GW --> ENG\n```\n"
        steps = [{"say": "PWA 가 음성 앞단에 붙어요.", "focus": ["PWA", "GW"]}, {"say": "앞단은 작업 채팅과 말해요.", "focus": ["GW", "ENG"]}]
        item = make_item("구조를 그림으로 설명할게요", "V-1220-01", md=md, steps=steps)
        await rt.dispatcher.submit(item)
        for _ in range(200):
            if rt.explainer.history:
                break
            await asyncio.sleep(0.05)
        [h] = rt.explainer.history
        assert h["reason"] == "done" and h["spoken"] == 2 and h["mismatch"] == 0  # 앞말을 엔진이 말하길 기다리지 않음
        notice = [d for d in rt.emit_log if d.get("type") == "notice"]
        assert notice and notice[0]["md"] == md.strip("\n") and notice[0]["ref"] == "V-1220-01"
        assert [d["step"] for d in rt.emit_log if d.get("type") == "focus"] == [0, 1]
        assert [d for d in rt.emit_log if d.get("type") == "focus-end"][-1]["reason"] == "done"
        assert rt.bot_lines == []  # 엔진 말은 없다 — 오케스트레이터의 글만
    finally:
        await rt.stop()


async def test_realtime_mode_unchanged_by_default(dcfg):
    rt = await started(dcfg, None)  # 방식을 주지 않으면 실시간 대화(시험 · 측정 틀은 지금 그대로)
    try:
        assert rt.mode == REALTIME and rt.explainer.captions is False
        await rt.user_says("지금 뭐 돌고 있어?")
        await rt.wait_bot(1, 8)
        snap = rt.usage_meter.snapshot()
        assert snap["mode"] == REALTIME and snap["tokens"]["audio_out"] > 0
        assert snap["by_mode"]["realtime"]["today_usd"] == pytest.approx(snap["session_usd"])
    finally:
        await rt.stop()


def test_usage_meter_splits_modes_across_restarts(tmp_path):
    from datetime import datetime, timedelta, timezone

    day = datetime(2026, 12, 19, 10, 0, tzinfo=timezone(timedelta(hours=9)))
    row = {"kind": "response", "in_text": 1000, "out_text": 50}
    m = UsageMeter(tmp_path, "gpt-realtime-2.1", mode=DICTATION, now=lambda: day)
    usd = m.add(dict(row))
    m.add({"kind": "local-stt", "seconds": 2.0, "model": "x"})
    r = UsageMeter(tmp_path, "gpt-realtime-2.1", mode=REALTIME, now=lambda: day)
    usd_rt = r.add({"kind": "response", "in_audio": 500, "out_audio": 300})
    again = UsageMeter(tmp_path, "gpt-realtime-2.1", now=lambda: day).snapshot()["by_mode"]
    assert again["dictation"]["today_usd"] == pytest.approx(usd) and again["dictation"]["today_stt"] == 1
    assert again["dictation"]["today_stt_secs"] == 2.0
    assert again["realtime"]["today_usd"] == pytest.approx(usd_rt) and usd_rt > usd * 5
    # 방식 칸이 없는 앞 줄(이 change 전)은 실시간 대화로 센다
    f = next(tmp_path.glob("usage-*.jsonl"))
    f.write_text(f.read_text() + json.dumps({"day": "2026-12-19", "kind": "response", "usd": 1.0}) + "\n")
    old = UsageMeter(tmp_path, "gpt-realtime-2.1", now=lambda: day).snapshot()["by_mode"]
    assert old["realtime"]["today_usd"] == pytest.approx(usd_rt + 1.0)
    # 다음 날 — 방식별 오늘은 0, 이번 달은 이어짐
    nxt = UsageMeter(tmp_path, "gpt-realtime-2.1", now=lambda: day + timedelta(days=1)).snapshot()["by_mode"]
    assert nxt["dictation"]["today_usd"] == 0 and nxt["dictation"]["month_usd"] == pytest.approx(usd)


def test_config_env(monkeypatch, tmp_path):
    from voicefront import config

    monkeypatch.setenv("CHANGEBOARD_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("VOICE_DEFAULT_MODE", "realtime")
    monkeypatch.setenv("VOICE_DICTATION_STT", "qwen3-asr")
    monkeypatch.setenv("VOICE_FAKE_FAIL_IN_DICTATION", "1")
    monkeypatch.setenv("VOICE_DICTATION_SEND_DELAY_MS", "0")
    monkeypatch.setenv("VOICE_CAPTION_CPS", "9")
    c = config.load("fake")
    assert (c.default_mode, c.dictation_stt, c.dictation_send_delay_ms, c.caption_cps, c.fake_fail_in_dictation) == \
        ("realtime", "qwen3-asr", 0, 9.0, True)


def test_page_has_mode_switch_and_dictation_button(cfg):
    c = TestClient(create_app(Front(cfg)))
    html = c.get("/").text
    for needle in ('id="modeSwitch"', 'data-mode="dictation"', 'data-mode="realtime"', 'id="dictBtn"', 'id="dictHint"',
                   'href="dictation.css"', 'id="modeInfo"', 'id="relayNote"', 'id="modeNote"',
                   "리얼타임 해석 없음 — 작업 채팅으로 바로 넘겨요(비용 0)"):
        assert needle in html
    assert c.get("/dictation.js").status_code == 200 and c.get("/dictation.css").status_code == 200
    js = c.get("/app.js").text
    assert "new Dictation(" in js and "enableMic: !tvTalk.on && !dictation.textOnly()" in js and "dictation.sendRaw(text)" in js


def test_length_limit_counts_header_rate_and_channels():
    a, secs = read_wav(wav_bytes(30.0, rate=48000, ch=2, amp=0.1))  # 48kHz 2채널 30초도 받음(바이트로 자르지 않음)
    assert secs == pytest.approx(30.0, abs=0.01) and len(a) == 30 * 16000
    with pytest.raises(AudioError):
        read_wav(wav_bytes(61.0, rate=16000))


def test_big_upload_refused_before_reading(cfg):
    c = TestClient(create_app(front_with_fake(cfg)))
    r = c.post("/api/dictation", headers={**K, "Content-Length": str(dictation.MAX_BODY_BYTES + 1)}, content=b"x")
    assert r.status_code in (413, 400)


def test_mode_change_closes_the_same_persons_live_session(cfg):
    f = front_with_fake(cfg)

    class Live:
        alive, who, mode, stopped = True, "access-key", DICTATION, False

        async def stop(self):
            self.stopped = True

    live = Live()
    f.runtime = live
    c = TestClient(create_app(f))
    r = c.post("/api/mode", headers=K, json={"mode": REALTIME}).json()
    assert r["reconnect"] is True and live.stopped is True and f.runtime is None
    # 다른 사람의 세션은 건드리지 않는다
    other = Live()
    other.who = "two@example.invalid"
    f.runtime = other
    r = c.post("/api/mode", headers=K, json={"mode": DICTATION}).json()
    assert r["reconnect"] is False and other.stopped is False and f.runtime is other


def test_fake_script_file_is_reread_when_changed(tmp_path):
    import os as _os

    from voicefront.fake import ScriptedBrain, load_script

    p = tmp_path / "s.json"
    p.write_text(json.dumps({"가": {"say": "하나"}}, ensure_ascii=False))
    b = ScriptedBrain(load_script(p), path=p)
    assert b.decide([{"role": "user", "content": "가"}]) == {"say": "하나"}
    p.write_text(json.dumps({"가": {"say": "둘"}, "나": {"say": "셋"}}, ensure_ascii=False))
    st = p.stat()
    _os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    assert b.decide([{"role": "user", "content": "나"}]) == {"say": "셋"}


def test_mode_prefs_shared_by_two_fronts(tmp_path):
    """앞단 둘이 같은 VOICE_LOG_DIR — 한쪽이 쓴 것을 다른 쪽이 곧바로 보고, 서로 덮어쓰지 않는다."""
    a, b = ModePrefs(tmp_path), ModePrefs(tmp_path)
    assert a.get("x") is None
    a.set("x", REALTIME)
    assert b.get("x") == REALTIME
    b.set("y", REALTIME)
    a.set("z", DICTATION)
    assert (b.get("x"), b.get("y"), a.get("y"), b.get("z")) == (REALTIME, REALTIME, REALTIME, DICTATION)
