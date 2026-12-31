"""엔진 연결이 다시 이어질 수 없는 까닭으로 닫힘(12-30 키 만료: 닫힌 연결에 소리를 계속 보내 오류 3,770줄이 화면에 쏟아졌음).
까닭마다 안내는 한 번, 닫힌 뒤 보내기는 0번, 키 일부도 화면 · 기록에 없음, 「음성 입력」으로 이어 쓸 수 있음. 유료 호출 없음."""
import asyncio
import json
import time

import pytest
import pytest_asyncio
from pipecat.frames.frames import ErrorFrame, InputAudioRawFrame

from engine_stub import LEAK, EngineStub
from paced_transport import PacedTransport
from voicefront import engine_end
from voicefront.front import VoiceRuntime

MADE: list = []


@pytest_asyncio.fixture(autouse=True)
async def made():
    """시험이 실패해도 세션을 끝낸다 — 남은 세션이 있으면 pytest 가 끝나지 않는다."""
    rows = MADE
    rows.clear()
    yield rows
    for rt in rows:
        await rt.stop()


async def until(ok, timeout=8.0):
    t = time.monotonic()
    while not ok():
        assert time.monotonic() - t < timeout, "기다리던 일이 일어나지 않음"
        await asyncio.sleep(0.01)


async def talk(cfg, monkeypatch, stub, ready=True, **kw):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    cfg.engine, cfg.openai_realtime_url = "openai-realtime", stub.url
    rt = VoiceRuntime(cfg, "me", transport=PacedTransport(6), rtvi=False, **kw)
    MADE.append(rt)
    rt.sent, rt.tries = [], 0
    emit = rt.emit

    async def spy(msg):
        rt.sent.append(msg)
        await emit(msg)

    raw = rt.engine.llm._ws_send

    async def counted(msg):
        if rt.engine.llm.ended:
            rt.tries += 1
        await raw(msg)

    rt.emit = spy
    rt._emit_soon = lambda d: rt.sent.append(d)
    rt.engine.llm._ws_send = counted
    rt.start()
    return rt


async def speak(rt, n=60):
    """마이크 소리를 계속 넣는다 — 닫힌 뒤에도."""
    for _ in range(n):
        if not rt.alive:
            return
        await rt.worker.queue_frames([InputAudioRawFrame(audio=b"\1\0" * 320, sample_rate=16000, num_channels=1)])
        await asyncio.sleep(0.005)


def kinds(rt, t):
    return [m for m in rt.sent if m["type"] == t]


def written(cfg):
    return "".join(p.read_text(encoding="utf-8") for p in cfg.voice_dir.rglob("*.jsonl"))


WHY = [
    ("expired_secret_key", "invalid_request_error", 401, "key-expired", "만료"),
    ("invalid_api_key", "invalid_request_error", 401, "key-invalid", "맞지 않아"),
    ("insufficient_quota", "insufficient_quota", 429, "quota", "잔액"),
    ("model_not_found", "invalid_request_error", 403, "denied", "권한"),
]


@pytest.mark.parametrize("how", ["refuse", "first", "later"])
@pytest.mark.parametrize("code,etype,status,kind,word", WHY)
async def test_final_close_ends_the_talk_once(cfg, monkeypatch, how, code, etype, status, kind, word):
    from loguru import logger
    lines = []
    sink = logger.add(lambda m: lines.append(str(m)), level="INFO")
    try:
        async with EngineStub(how, code, etype, status) as stub:
            rt = await talk(cfg, monkeypatch, stub)
            await until(lambda: rt.alive)
            mic = asyncio.create_task(speak(rt, 400))
            if how == "later":
                await until(lambda: "input_audio_buffer.append" in stub.got)
                stub.go.set()
            await until(lambda: kinds(rt, "engine-end"))
            await until(lambda: not rt.alive)
            await mic
            assert stub.opened <= 1  # 저절로 다시 잇지 않음
    finally:
        logger.remove(sink)
    end = kinds(rt, "engine-end")
    assert len(end) == 1 and end[0]["reason"] == kind and word in end[0]["text"] and end[0]["dictation"]
    assert rt.tries == 0 and not kinds(rt, "engine-error")
    errors = [x for x in lines if "| ERROR" in x or "| WARNING" in x]
    assert len(errors) <= 2, errors
    seen = written(cfg) + "".join(lines) + json.dumps(rt.sent, ensure_ascii=False)
    assert not [x for x in ("ABCD", "WXYZ", LEAK, "sk-test") if x in seen]


async def test_dropped_connection_ends_too(cfg, monkeypatch):
    async with EngineStub("drop") as stub:
        rt = await talk(cfg, monkeypatch, stub)
        await until(lambda: "session.update" in stub.got)
        stub.go.set()
        await until(lambda: not rt.alive)
    assert [m["reason"] for m in kinds(rt, "engine-end")] == ["lost"]


async def test_stopping_by_ourselves_is_not_an_engine_end(cfg, monkeypatch):
    async with EngineStub("ok") as stub:
        rt = await talk(cfg, monkeypatch, stub)
        await until(lambda: "session.update" in stub.got)
        await rt.renew()  # 세션 잇기 — 우리가 닫고 다시 엶
        await until(lambda: stub.opened == 2)
        await asyncio.sleep(0.2)
        assert rt.alive and not kinds(rt, "engine-end")
        await rt.stop()
    assert not kinds(rt, "engine-end")


async def test_renewal_that_cannot_connect_is_tried_again_not_ended(cfg, monkeypatch):
    async with EngineStub("ok") as stub:
        rt = await talk(cfg, monkeypatch, stub)
        await until(lambda: "session.update" in stub.got)
        good, rt.engine.llm.base_url = rt.engine.llm.base_url, "ws://127.0.0.1:9"  # 받는 곳이 없음
        with pytest.raises(ConnectionError):
            await rt.renew()
        assert rt.alive and not kinds(rt, "engine-end")
        rt.engine.llm.base_url = good
        await rt.renew()
        await until(lambda: stub.opened == 2)
        rt.engine.llm.base_url = "ws://127.0.0.1:9"
        await rt.reset_conversation()  # 지우기는 되고, 엔진이 없으니 까닭을 알리고 끝낸다
        await until(lambda: not rt.alive)
    assert [m["reason"] for m in kinds(rt, "engine-end")] == ["lost"]


async def test_failed_answers_are_one_line_and_the_talk_goes_on(cfg, monkeypatch):
    async with EngineStub("answer", "rate_limit_exceeded", "requests") as stub:
        rt = await talk(cfg, monkeypatch, stub)
        await until(lambda: "session.update" in stub.got)
        for i in range(4):
            await rt.user_says(f"질문 {i}")
            await until(lambda: rt.errors.rows and next(iter(rt.errors.rows.values()))["n"] > i)
        assert rt.alive and len(rt.errors.rows) == 1
        said = kinds(rt, "engine-error")
        assert len(said) == 1 and "몰려" in said[0]["text"]
        await rt.stop()
    log = written(cfg)
    assert log.count('"kind": "engine-error"') == 1 and '"errors_repeated"' in log


async def test_one_refused_request_does_not_end_the_talk(cfg, monkeypatch):
    """목소리 바꾸기(session.update)가 거절돼도 대화는 이어지고(D6), 답 요청이 거절되면 알린다."""
    async with EngineStub("refuse-one", "invalid_value") as stub:
        rt = await talk(cfg, monkeypatch, stub)
        await until(lambda: "session.update" in stub.got)
        await asyncio.sleep(0.1)
        stub.refuses = "session.update"
        n = len(stub.got)
        await rt.engine.llm.use_builtin_voice("marin")
        await until(lambda: "session.update" in stub.got[n:])
        await asyncio.sleep(0.2)
        assert rt.alive and not rt.engine.llm.ended and not kinds(rt, "engine-end") and not kinds(rt, "engine-error")
        stub.refuses = "response.create"
        await rt.user_says("질문")
        await until(lambda: kinds(rt, "engine-error"))
        assert rt.alive and not kinds(rt, "engine-end")
        stub.go.set()  # 그 뒤 까닭 없이 닫히면 앞의 거절을 까닭으로 삼지 않는다
        stub.how = "drop"
        await until(lambda: not rt.alive)
    assert [m["reason"] for m in kinds(rt, "engine-end")] == ["lost"]


async def test_quota_in_an_answer_ends_the_talk(cfg, monkeypatch):
    async with EngineStub("answer", "insufficient_quota", "insufficient_quota") as stub:
        rt = await talk(cfg, monkeypatch, stub)
        await until(lambda: "session.update" in stub.got)
        await rt.user_says("질문")
        await until(lambda: not rt.alive)
    assert [m["reason"] for m in kinds(rt, "engine-end")] == ["quota"] and not kinds(rt, "engine-error")


async def test_errors_from_other_parts_are_merged(cfg):
    rt = VoiceRuntime(cfg, "me", transport=PacedTransport(6), rtvi=False)
    MADE.append(rt)
    rt.sent = []
    rt._emit_soon = lambda d: rt.sent.append(d)
    rt.start()
    await until(lambda: rt.alive)
    up = []
    rt.worker.set_reached_upstream_filter((ErrorFrame,))
    rt.worker.add_event_handler("on_frame_reached_upstream", lambda w, f: up.append(f))
    for _ in range(50):
        await rt.engine.llm.push_error(f"broken {LEAK}")
    await until(lambda: rt.errors.rows and next(iter(rt.errors.rows.values()))["n"] == 50)
    await rt.stop()
    assert len(kinds(rt, "engine-error")) == 1 and up == [] and "ABCD" not in written(cfg)


async def test_dictation_opens_after_the_key_expired(cfg, monkeypatch):
    async with EngineStub("first") as stub:
        rt = await talk(cfg, monkeypatch, stub)
        await until(lambda: kinds(rt, "engine-end"))
        await until(lambda: not rt.alive)
        opened = stub.opened
        rt2 = VoiceRuntime(cfg, "me", transport=PacedTransport(6), rtvi=False, mode="dictation")
        MADE.append(rt2)
        rt2.start()
        await until(lambda: rt2.alive)
        await rt2.kickoff()
        await rt2.dispatcher.submit({"id": "S-1", "text": "두 가지로 정리했어요"})
        await until(lambda: rt2.dispatcher.delivered)
        assert stub.opened == opened  # 엔진을 부르지 않음
        await rt2.stop()


def test_reason_is_told_by_code_not_by_words():
    assert engine_end.kind_of("expired_secret_key", "x", 3000) == "key-expired"
    assert engine_end.kind_of("", "", 3000) == engine_end.kind_of(status=401) == "key-invalid"
    assert engine_end.kind_of("something_new", "server_error", 1011) == "lost"
    assert engine_end.scrub("Incorrect API key provided: sk-proj-ab***yz.") == "Incorrect API key provided: [비밀값 가림]"


def test_quiet_log_keeps_one_of_the_same():
    now = [0.0]
    q = engine_end.QuietLog(lambda: now[0])
    row = lambda m: {"message": m, "name": "a", "line": 1, "level": type("L", (), {"no": 40})}  # noqa: E731
    assert [q(row("x")) for _ in range(4)] == [True, False, False, False] and q(row("y"))
    now[0] = 61
    last = row("x")
    assert q(last) and "3번 더" in last["message"]
