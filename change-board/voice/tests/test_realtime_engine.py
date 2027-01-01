"""openai-realtime 엔진 — 키 없이(가짜 WebSocket) 소리 형식 · 서버 사건 기록 · 수신 고리 오류를 본다. 유료 호출 없음."""
import base64
import json
import math
import struct

import pytest

from voicefront.board import Board
from voicefront.engines import build_engine
from voicefront.inbox import VoiceInbox
from voicefront.tools import FactoryTools, Session


class FakeWS:
    def __init__(self, incoming=()):
        self.sent = []
        self._incoming = list(incoming)

    async def send(self, data):
        self.sent.append(json.loads(data))

    async def close(self):
        pass

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for m in self._incoming:
            yield m


@pytest.fixture
def engine(cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    tools = FactoryTools(Board(cfg.state_dir), VoiceInbox(cfg.voice_inbox), Session("me"))
    return build_engine(cfg, tools, has_opening=False)


def tone(secs: float, rate: int) -> bytes:
    n = int(secs * rate)
    return b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / rate))) for i in range(n))


async def test_user_audio_is_sent_as_pcm16_24k(engine):
    """앞단이 넣는 16kHz 20ms 조각이 엔진에서 24kHz PCM16 으로 바뀌어 input_audio_buffer.append 로 나간다."""
    from pipecat.frames.frames import InputAudioRawFrame

    llm = engine.llm
    llm._websocket = FakeWS()
    pcm = tone(1.0, 16000)
    for i in range(0, len(pcm), 640):
        await llm._send_user_audio(InputAudioRawFrame(audio=pcm[i:i + 640], sample_rate=16000, num_channels=1))
    appends = [e for e in llm._websocket.sent if e["type"] == "input_audio_buffer.append"]
    total = sum(len(base64.b64decode(e["audio"])) for e in appends)
    assert len(appends) >= 45
    assert abs(total - 48000) <= 48000 * 0.05, total  # 1초 · 24kHz · 2바이트


async def test_server_events_are_logged_errors_with_content(engine):
    llm = engine.llm
    rows = []
    llm.event_sink = rows.append
    for m in [
        {"type": "session.created", "session": {"id": "sess_1"}},
        {"type": "input_audio_buffer.speech_started", "audio_start_ms": 10, "item_id": "i1"},
        {"type": "conversation.item.input_audio_transcription.completed", "item_id": "i1", "transcript": "지금 뭐 돌고 있어?"},
        {"type": "response.created", "response": {"id": "r1"}},
        {"type": "response.output_audio.delta", "response_id": "r1", "delta": "AAAA"},
        {"type": "response.output_audio.delta", "response_id": "r1", "delta": "AAAA"},
        {"type": "response.done", "response": {"id": "r1", "status": "failed",
                                               "status_details": {"error": {"code": "insufficient_quota"}}}},
        {"type": "error", "error": {"type": "invalid_request_error", "code": "unknown_parameter",
                                    "message": "Unknown parameter: 'session.audio.input.turn_detection.x' sk-ABCDEFGHIJKLMNOPQRSTUVWX",
                                    "param": "session.audio.input.turn_detection.x"}},
        {"type": "rate_limits.updated", "rate_limits": []},
    ]:
        llm._on_server_message(json.dumps(m, ensure_ascii=False))
    types = [r["type"] for r in rows]
    assert types == ["session.created", "input_audio_buffer.speech_started",
                     "conversation.item.input_audio_transcription.completed", "response.created",
                     "response.output_audio.delta(첫 조각)", "response.done", "error"]
    done = rows[5]
    assert done["status"] == "failed" and "insufficient_quota" in done["status_details"]
    err = rows[6]["error"]
    assert "unknown_parameter" in err and "sk-ABCDEFGHIJ" not in err and "[비밀값 가림]" in err
    # 받아쓴 글 · 엔진 말 본문은 사건 기록에 넣지 않음(시각만)
    assert "지금 뭐" not in json.dumps(rows, ensure_ascii=False)
    assert all("t" in r for r in rows) and list(llm.events)[-1]["type"] == "error"


async def test_session_update_summary_is_logged(engine):
    llm = engine.llm
    llm._websocket = FakeWS()
    rows = []
    llm.event_sink = rows.append
    await llm._send_session_update()
    [row] = [r for r in rows if r["type"] == "session.update"]
    assert row["dir"] == "out" and row["model"] == "gpt-realtime-2.1" and row["voice"] == "marin"
    assert row["turn_detection"]["type"] == "semantic_vad" and row["transcription"]["language"] == "ko"
    assert row["instructions_chars"] > 100 and "instructions" not in row
    sent = [e for e in llm._websocket.sent if e["type"] == "session.update"]
    assert sent and "dummy-not-used" not in json.dumps(sent)


async def test_unreadable_server_event_is_recorded_and_skipped(engine):
    """Pipecat 이 읽지 못하는 서버 사건(꼴이 바뀐 것)은 남기고 건너뛴다 — 수신 고리는 계속 돈다."""
    llm = engine.llm
    rows = []
    llm.event_sink = rows.append
    llm._websocket = FakeWS(incoming=[
        json.dumps({"type": "session.updated", "event_id": "e1", "session": {"audio": {"input": {"turn_detection": {"type": "semantic_vad", "eagerness": 7}}}}}),
        json.dumps({"type": "input_audio_buffer.speech_started", "event_id": "e2", "audio_start_ms": 5, "item_id": "i1"}),
    ])
    await llm._receive_task_handler()
    kinds = [r["type"] for r in rows]
    assert kinds[:2] == ["session.updated", "(읽지 못한 서버 사건)"]
    assert rows[1]["event"] == "session.updated" and rows[1]["error"]
    assert "input_audio_buffer.speech_started" in kinds  # 그 뒤 사건도 받음
    assert kinds.count("(읽지 못한 서버 사건)") == 1
    assert kinds[-2:] == ["(수신 고리 끝남)", "(연결 끝)"]


async def test_receive_loop_error_is_recorded(engine):
    llm = engine.llm
    rows = []
    llm.event_sink = rows.append
    ended = []
    llm.on_end = lambda *a: ended.append(a)

    async def boom(evt):
        raise RuntimeError("처리 중 오류 sk-ABCDEFGHIJKLMNOPQRSTUVWX")

    llm._handle_evt_speech_started = boom
    llm._websocket = FakeWS(incoming=[json.dumps({"type": "input_audio_buffer.speech_started", "event_id": "e2", "audio_start_ms": 5, "item_id": "i1"})])
    await llm._receive_task_handler()
    assert rows[-2]["type"] == "(수신 고리 오류)" and "sk-ABCDEFGHIJ" not in rows[-2]["error"]
    assert ended == [("lost", "RuntimeError")]  # 듣지 못하는 연결을 이어 두지 않고 끝낸다


async def test_runtime_wires_engine_events_to_voice_log(cfg, monkeypatch):
    from voicefront.front import VoiceRuntime

    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    rt = VoiceRuntime(cfg, "me")
    rt.engine.llm._on_server_message(json.dumps({"type": "input_audio_buffer.speech_stopped", "audio_end_ms": 900}))
    assert any(r["kind"] == "engine-event" and r["type"] == "input_audio_buffer.speech_stopped" for r in rt.log.rows)


async def test_transcript_is_timed_by_speech_start(cfg, monkeypatch):
    """openai-realtime: 받아쓴 글을 item_id 로 말 감지 시각에 이어, 되읽기 전에 시작한 말은 확인 답으로 세지 않는다."""
    import time as _time
    from types import SimpleNamespace

    from pipecat.frames.frames import TranscriptionFrame

    from voicefront.front import VoiceRuntime

    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    rt = VoiceRuntime(cfg, "me", tools_kw={"reply_wait_secs": 0})
    llm = rt.engine.llm
    llm._on_server_message(json.dumps({"type": "input_audio_buffer.speech_started", "event_id": "e1", "item_id": "item_cmd"}))
    _time.sleep(0.05)
    rb = rt.tools.readback("밀스톤 change 영상 다시 찍기", "밀스톤 영상 다시 찍어")
    _time.sleep(0.05)
    late = TranscriptionFrame("밀스톤 영상 다시 찍어", "", "t", result=SimpleNamespace(item_id="item_cmd"))
    rt.note_transcript(late)
    assert rt.user_lines[-1]["spoken_t"] < rt.user_lines[-1]["t"]
    assert (await rt.tools.delegate(rb["token"]))["code"] == "no-reply"
    llm._on_server_message(json.dumps({"type": "input_audio_buffer.speech_started", "event_id": "e2", "item_id": "item_yes"}))
    rt.note_transcript(TranscriptionFrame("응", "", "t", result=SimpleNamespace(item_id="item_yes")))
    r = await rt.tools.delegate(rb["token"])
    assert r["ok"] and r["receipt"]
    assert [e.get("item_id") for e in llm.events if e["type"] == "input_audio_buffer.speech_started"] == ["item_cmd", "item_yes"]


# ---- 2026-12-19 실측: 확인 답 「응」(약 0.3초)을 실시간 받아쓰기가 빈칸으로 돌려줘 맡기기 4/10 -----------------

def _speech(llm, item, kind):
    llm._on_server_message(json.dumps({"type": f"input_audio_buffer.speech_{kind}", "event_id": f"e-{item}-{kind}", "item_id": item}))


def _feed_audio(rt, secs, rate=16000, loud=True):
    import time as _time
    n = int(rate * 0.02)
    chunk = (struct.pack("<h", 6000) * n) if loud else b"\x00" * (2 * n)
    base = _time.monotonic()
    for i in range(int(secs / 0.02)):
        rt.audio_raw.append((base + i * 0.02, chunk, rate, 1))


async def _realtime_rt(cfg, monkeypatch, retranscribe):
    from voicefront.front import VoiceRuntime

    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    rt = VoiceRuntime(cfg, "me", tools_kw={"reply_wait_secs": 1.5})
    rt.engine.retranscribe = retranscribe
    rt.engine.llm.on_empty_transcript = rt._on_empty_transcript
    return rt


async def test_empty_transcript_of_short_reply_is_retranscribed(cfg, monkeypatch):
    import asyncio
    import time as _time

    calls = []

    async def fake_retranscribe(pcm, rate):
        calls.append((len(pcm) / 2 / rate, rate))
        return "응"

    rt = await _realtime_rt(cfg, monkeypatch, fake_retranscribe)
    llm = rt.engine.llm
    rb = rt.tools.readback("밀스톤 change 영상 다시 찍기", "밀스톤 영상 다시 찍어")
    _time.sleep(0.02)
    _speech(llm, "item_yes", "started")
    _feed_audio(rt, 0.3)
    _speech(llm, "item_yes", "stopped")
    # 엔진이 「응」을 소리로 알아듣고 곧바로 delegate 를 부름 — 그 사이 실시간 받아쓰기는 빈칸
    delegate_task = asyncio.create_task(rt.tools.delegate(rb["token"]))
    await asyncio.sleep(0.1)
    llm._on_server_message(json.dumps({"type": "conversation.item.input_audio_transcription.completed",
                                       "event_id": "e9", "item_id": "item_yes", "content_index": 0, "transcript": ""}))
    r = await delegate_task
    assert r["ok"] and r["receipt"]  # 다시 받아쓴 사람 말로 확인됨
    assert calls and 0.25 <= calls[0][0] <= 1.3 and calls[0][1] == 16000  # 그 말의 소리만(앞뒤 여유 포함)
    assert rt.user_lines[-1]["via"] == "voice-retry" and rt.user_lines[-1]["text"] == "응"
    assert any(e.get("empty") for e in llm.events if e["type"].endswith("transcription.completed"))
    assert any(r.get("type") == "(다시 받아쓰기)" and r.get("ok") for r in rt.log.rows)


async def test_retranscribe_still_empty_or_failing_does_not_confirm(cfg, monkeypatch):
    import asyncio

    for behaviour in ("empty", "error"):
        async def fake_retranscribe(pcm, rate, behaviour=behaviour):
            if behaviour == "error":
                raise RuntimeError("upstream 500 sk-ABCDEFGHIJKLMNOPQRSTUVWX")
            return ""

        rt = await _realtime_rt(cfg, monkeypatch, fake_retranscribe)
        llm = rt.engine.llm
        rb = rt.tools.readback("영상 다시 찍기", "영상 다시 찍어")
        await asyncio.sleep(0.02)
        _speech(llm, "item_x", "started")
        _feed_audio(rt, 0.3)
        _speech(llm, "item_x", "stopped")
        llm._on_server_message(json.dumps({"type": "conversation.item.input_audio_transcription.completed",
                                           "event_id": "e9", "item_id": "item_x", "content_index": 0, "transcript": " "}))
        r = await rt.tools.delegate(rb["token"])
        assert r["ok"] is False and r["code"] == "no-reply"  # 사람 말의 받아쓰기 없이는 맡기지 않음
        row = [x for x in rt.log.rows if x.get("type") == "(다시 받아쓰기)"][-1]
        assert row["ok"] is False
        if behaviour == "error":
            assert "sk-ABCDEFGHIJ" not in row["error"]


def test_transcription_config_and_glossary(cfg, monkeypatch):
    from voicefront.engines import build_engine
    from voicefront.inbox import VoiceInbox as VI
    from voicefront.retranscribe import OpenAIRetranscriber

    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    tools = FactoryTools(Board(cfg.state_dir), VI(cfg.voice_inbox), Session("me"))
    eng = build_engine(cfg, tools, has_opening=False)
    tr = eng.llm._settings.session_properties.audio.input.transcription
    assert tr.model == "gpt-realtime-whisper" and tr.language == "ko"
    assert "Gemini" in eng.llm._settings.system_instruction and "자주 나오는 낱말" in eng.llm._settings.system_instruction
    assert isinstance(eng.retranscribe, OpenAIRetranscriber) and eng.retranscribe.model == "gpt-transcribe"
    assert "Gemini" in eng.retranscribe.prompt and "응" not in eng.retranscribe.prompt  # 대답 예시로 몰지 않음
    cfg.openai_transcribe_model = "gpt-transcribe"
    tr = build_engine(cfg, tools, has_opening=False).llm._settings.session_properties.audio.input.transcription
    assert tr.model == "gpt-transcribe" and "Gemini" in tr.keywords and tr.languages == ["ko", "en"]
    cfg.openai_retranscribe_model = ""
    assert build_engine(cfg, tools, has_opening=False).retranscribe is None


async def test_openai_retranscriber_sends_wav_with_terms(monkeypatch):
    import io
    import wave

    import openai

    from voicefront.retranscribe import OpenAIRetranscriber

    seen = {}

    class FakeClient:
        def __init__(self, api_key):
            seen["key_set"] = bool(api_key)
            self.audio = self
            self.transcriptions = self

        async def create(self, **kw):
            seen.update(kw)
            return SimpleNamespaceText("응")

    class SimpleNamespaceText:
        def __init__(self, text):
            self.text = text

    monkeypatch.setattr(openai, "AsyncOpenAI", FakeClient)
    r = OpenAIRetranscriber("dummy-not-used", "gpt-transcribe", "ko", ["Gemini", "change"])
    text = await r(b"\x00\x10" * 8000, 16000)
    assert text == "응" and seen["model"] == "gpt-transcribe" and seen["language"] == "ko"
    assert seen["prompt"] == "용어: Gemini, change"
    name, wav, mime = seen["file"]
    with wave.open(io.BytesIO(wav)) as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1 and w.getnframes() == 8000


async def test_text_sent_during_a_running_response_is_answered_after_it(engine):
    """연결 첫마디 인사를 만드는 중에 글로 보낸 질문 — 인사 응답에는 들지 않으므로 인사가 끝나면 그 질문에 답한다
    (V-1219-08 실제 엔진 시험: Pipecat 1.18 이 response.created 에서 「답할 것」을 지워 질문이 버려졌음)."""
    from types import SimpleNamespace

    llm = engine.llm
    sent = []

    async def capture(evt):
        sent.append(evt.type)

    llm.send_client_event = capture
    llm._api_session_ready = True
    llm._response_active = True  # 인사 응답을 보낸 뒤(response.create)
    llm._response_create_owed = True  # 사람 글이 와서 응답을 하나 더 청함(미뤄 둠)
    await llm._send_message_item("voice-front 그림 절 설명해 줘", role="user")
    llm._results_awaiting_response = True
    await llm._handle_evt_response_created(SimpleNamespace(type="response.created"))  # 인사 응답이 만들어짐
    assert llm._results_awaiting_response is True  # 인사 응답은 이 질문을 담지 않음
    created_calls = []

    async def fake_create():
        created_calls.append(1)

    llm._create_response = fake_create
    if llm._response_create_owed:  # response.done 이 하는 일(미뤄 둔 응답)
        llm._response_create_owed = False
        if llm._results_awaiting_response:
            await llm._create_response()
    assert created_calls == [1] and "conversation.item.create" in sent
    # 응답 중이 아닐 때 넣은 항목은 표시하지 않음(다음 응답이 담음)
    llm._response_active = False
    await llm._send_message_item("x", role="user")
    assert llm._vf_late_item is False


# ---- 되읽기의 앞말(12-27 실제 엔진: 되읽기 3번 가운데 2번이 도구를 부르기 전에 말함) ----------------
def _created(rid):
    return {"type": "response.created", "event_id": "e", "response": {"id": rid, "object": "realtime.response", "status": "in_progress",
                                                                      "status_details": None, "output": [], "usage": None}}


def _done(rid, status="completed"):
    return {"type": "response.done", "event_id": "e", "response": {"id": rid, "object": "realtime.response", "status": status,
                                                                   "status_details": None, "output": [], "usage": None}}


def _words(rid, item, text, secs=0.5):
    """엔진의 말 — 글 조각 하나와 소리 조각 하나(24kHz PCM16)."""
    base = {"event_id": "e", "response_id": rid, "item_id": item, "output_index": 0, "content_index": 0}
    return [{"type": "response.output_audio_transcript.delta", **base, "delta": text},
            {"type": "response.output_audio.delta", **base, "delta": base64.b64encode(bytes(int(secs * 48000))).decode()}]


def _call(rid, name, args="{}"):
    return [{"type": "conversation.item.added", "event_id": "e", "previous_item_id": None,
             "item": {"id": "fc_" + rid, "type": "function_call", "name": name, "call_id": "call_" + rid, "arguments": ""}},
            {"type": "response.function_call_arguments.done", "event_id": "e", "response_id": rid, "item_id": "fc_" + rid,
             "output_index": 1, "call_id": "call_" + rid, "arguments": args}]


COMMITTED = {"type": "input_audio_buffer.committed", "event_id": "e", "previous_item_id": None, "item_id": "u1"}


async def _play(engine, monkeypatch, events):
    """가짜 서버 사건을 흘리고 (나간 말 · 소리 바이트 · 부른 도구 · 서버로 보낸 사건)을 돌려준다."""
    from pipecat.frames.frames import TTSAudioRawFrame, TTSTextFrame

    llm = engine.llm
    said, audio, tools = [], [], []

    async def push(frame, *a, **k):
        if isinstance(frame, TTSTextFrame):
            said.append(frame.text)
        elif isinstance(frame, TTSAudioRawFrame):
            audio.append(len(frame.audio))

    async def run(calls):
        tools.extend(c.function_name for c in calls)

    async def nothing(*a, **k):
        pass

    monkeypatch.setattr(llm, "push_frame", push)
    monkeypatch.setattr(llm, "broadcast_frame", nothing)
    monkeypatch.setattr(llm, "run_function_calls", run)
    for m in ("start_ttfb_metrics", "stop_ttfb_metrics", "start_processing_metrics", "stop_processing_metrics"):
        monkeypatch.setattr(llm, m, nothing)
    llm._websocket = ws = FakeWS([json.dumps(e, ensure_ascii=False) for e in events])
    await llm._receive_task_handler()
    return said, audio, tools, ws.sent


async def test_words_before_readback_are_never_heard(engine, monkeypatch):
    rows = []
    engine.llm.event_sink = rows.append
    said, audio, tools, sent = await _play(engine, monkeypatch, [
        COMMITTED, _created("r1"), *_words("r1", "m1", "정리해서 진행할게요."), *_call("r1", "readback"),
        *_words("r1", "m2", "맞나요?"), _done("r1")])
    assert said == [] and audio == [] and tools == ["readback"]
    # 사람이 듣지 못한 말은 엔진 대화에서도 지움
    assert [e["item_id"] for e in sent if e["type"] == "conversation.item.delete"] == ["m1", "m2"]
    assert engine.llm.preambles_dropped == 1 and any(r["type"] == "(되읽기 앞말 막음)" for r in rows)


async def test_answer_without_tool_is_spoken_whole_and_in_order(engine, monkeypatch):
    said, audio, _, sent = await _play(engine, monkeypatch, [
        COMMITTED, _created("r1"), *_words("r1", "m1", "네, "), *_words("r1", "m1", "듣고 있어요."), _done("r1"),
        # 되읽기를 막은 다음 응답도 멀쩡히 말한다
        COMMITTED, _created("r2"), *_words("r2", "m2", "앞말"), *_call("r2", "readback"), _done("r2"),
        COMMITTED, _created("r3"), *_words("r3", "m3", "다음 답"), _done("r3")])
    assert said == ["네, ", "듣고 있어요.", "다음 답"] and len(audio) == 3
    assert [e["item_id"] for e in sent if e["type"] == "conversation.item.delete"] == ["m2"]


async def test_other_tools_do_not_mute_the_answer(engine, monkeypatch):
    said, _, tools, sent = await _play(engine, monkeypatch, [
        COMMITTED, _created("r1"), *_words("r1", "m1", "그 방법이 나아요."), *_call("r1", "discussion_notes"), _done("r1")])
    assert said == ["그 방법이 나아요."] and tools == ["discussion_notes"]
    assert not [e for e in sent if e["type"] == "conversation.item.delete"]


async def test_reply_after_tool_result_is_not_delayed(engine, monkeypatch):
    """도구 결과 뒤의 답(접수 말 · 상황 답)은 붙들지 않는다 — 응답이 끝나기 전에 이미 나간다."""
    said, audio, _, _ = await _play(engine, monkeypatch, [
        COMMITTED, _created("r1"), *_call("r1", "delegate"), _done("r1"),
        _created("r2"), *_words("r2", "m2", "맡겼어요")])  # response.done 이 아직 오지 않음
    assert said == ["맡겼어요"] and len(audio) == 1


async def test_long_answer_starts_streaming_at_the_limit(engine, monkeypatch):
    from voicefront.realtime_engine import HOLD_AUDIO_SECS

    first = _words("r1", "m1", "긴 답", HOLD_AUDIO_SECS / 2)
    said, audio, _, _ = await _play(engine, monkeypatch, [COMMITTED, _created("r1"), *first, *first])
    assert said == [] and audio == []  # 한도까지는 붙듦
    said, audio, _, _ = await _play(engine, monkeypatch, [COMMITTED, _created("r2"), *first, *first, *_words("r2", "m1", "이어서", 0.2)])
    assert said == ["긴 답", "긴 답", "이어서"] and len(audio) == 3  # 응답이 끝나기 전에 흘러나옴


async def test_unheard_answer_is_dropped_when_person_speaks_over_it(engine, monkeypatch):
    started = {"type": "input_audio_buffer.speech_started", "event_id": "e", "audio_start_ms": 10, "item_id": "u2"}
    said, audio, _, sent = await _play(engine, monkeypatch, [
        COMMITTED, _created("r1"), *_words("r1", "m1", "옛 답"), started, *_words("r1", "m1", "더"), _done("r1", "cancelled")])
    assert said == [] and audio == []
    said, _, _, _ = await _play(engine, monkeypatch, [COMMITTED, _created("r2"), *_words("r2", "m2", "옛 답"), _done("r2", "cancelled")])
    assert said == []


async def test_typed_words_are_guarded_too(engine, monkeypatch):
    engine.llm.note_user_turn()
    said, _, tools, _ = await _play(engine, monkeypatch, [
        _created("r1"), *_words("r1", "m1", "정리할게요."), *_call("r1", "readback"), _done("r1")])
    assert said == [] and tools == ["readback"]


async def test_failed_delete_does_not_end_the_session(engine, monkeypatch):
    from voicefront.realtime_engine import DELETE_EVENT_PREFIX

    said, _, _, _ = await _play(engine, monkeypatch, [
        {"type": "error", "event_id": "e", "error": {"type": "invalid_request_error", "code": "item_delete_invalid_item_id",
                                                     "message": "no item", "param": None, "event_id": DELETE_EVENT_PREFIX + "m1"}},
        _created("r1"), *_words("r1", "m1", "계속 말함"), _done("r1")])
    assert said == ["계속 말함"]
