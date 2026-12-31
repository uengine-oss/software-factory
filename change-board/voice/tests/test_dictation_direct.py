"""음성 입력 = 리얼타임 엔진 없이 원문 그대로 오케스트레이터로(direct-to-orchestrator · 12-20 V-1220-08).

- 보내기(POST /api/dictation/send)는 voice-inbox 에 「음성 질문」(kind=question) 꼴 + raw=true 한 줄을 쓰고 엔진을 부르지 않는다.
- 음성 입력 방식에서는 OpenAI Realtime 세션을 열지 않는다(키도 읽지 않음). 방식을 바꾸면 세션을 닫고 연다.
- 비용 칩: 음성 입력은 엔진 차례 0 · 0원, 받아쓰기는 N회 0원.
"""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from voicefront.app import Front, create_app
from voicefront.dictation import DICTATION, RAW_TAG, REALTIME, raw_handoff
from voicefront.front import VoiceRuntime

from test_dictation import FakeTranscriber, started, wav_bytes  # noqa: F401  (같은 틀)
from test_dictation import dcfg  # noqa: F401

K = {"X-Voice-Key": "k-test"}


def lines(cfg):
    p = cfg.voice_inbox
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def front_of(cfg):
    f = Front(cfg)
    f.dictation.tr = FakeTranscriber()
    return f


def test_send_writes_a_raw_question_line_and_calls_no_engine(cfg):
    cfg.fake_fail_in_dictation = True  # 엔진이 불리면 실패
    f = front_of(cfg)
    c = TestClient(create_app(f))
    assert c.post("/api/dictation/send", json={"text": "x"}).status_code == 401
    r = c.post("/api/dictation/send", headers=K, json={"text": "  지금 뭐 돌고  있어?  ", "heard": "지금 뭐 돌고 있어", "via": "voice", "sid": "s1"})
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True and d["id"].startswith("V-") and d["duplicate"] is False and d["context"] is None
    [row] = lines(cfg)
    # 필드 여섯 개 + kind=question + raw · via — 「음성 질문」 꼴
    assert set(row) == {"at", "who", "text", "heard", "id", "fp", "kind", "raw", "via"}
    assert row["kind"] == "question" and row["raw"] is True and row["via"] == "voice" and row["who"] == "access-key"
    assert row["text"] == f"{RAW_TAG} 지금 뭐 돌고 있어?" and row["heard"] == "지금 뭐 돌고 있어" and row["id"] == d["id"]
    # 같은 보내기(sid)를 다시 보내면 같은 접수 · 새 줄 없음, sid 가 다르면 새 줄
    again = c.post("/api/dictation/send", headers=K, json={"text": "지금 뭐 돌고 있어?", "heard": "지금 뭐 돌고 있어", "via": "voice", "sid": "s1"}).json()
    assert again["duplicate"] is True and again["id"] == d["id"] and len(lines(cfg)) == 1
    c.post("/api/dictation/send", headers=K, json={"text": "지금 뭐 돌고 있어?", "heard": "지금 뭐 돌고 있어", "via": "voice", "sid": "s2"})
    assert len(lines(cfg)) == 2
    # 쓴 글: heard 는 글 그대로, via=text
    typed = c.post("/api/dictation/send", headers=K, json={"text": "이 change 검수해 줘", "via": "text", "sid": "t"}).json()
    row2 = [x for x in lines(cfg) if x["id"] == typed["id"]][0]
    assert row2["via"] == "text" and row2["heard"] == "이 change 검수해 줘"
    # 사람 말로 대화 기록에 남고(나 · 글) 「넘겼어요」 접수도 남는다 — 새로 고쳐도 다시 그림
    kinds = [it["type"] for it in f.history.load("access-key")]
    assert kinds.count("user") == 3 and kinds.count("handoff") == 3
    # 사용량 장부에 엔진 차례가 없다(받아쓰기 줄도 없음)
    assert not list(cfg.voice_dir.glob("usage-*.jsonl"))


def test_send_refuses_empty_too_long_and_realtime_mode(cfg):
    c = TestClient(create_app(front_of(cfg)))
    assert c.post("/api/dictation/send", headers=K, json={"text": "   "}).status_code == 400
    assert c.post("/api/dictation/send", headers=K, json={"text": "가" * 4001}).status_code == 413
    assert c.post("/api/mode", headers=K, json={"mode": REALTIME}).status_code == 200
    r = c.post("/api/dictation/send", headers=K, json={"text": "안녕"})
    assert r.status_code == 409 and "실시간 대화" in r.json()["detail"] and lines(cfg) == []
    c.post("/api/mode", headers=K, json={"mode": DICTATION})
    assert c.post("/api/dictation/send", headers=K, json={"text": "안녕"}).status_code == 200


def test_send_follows_the_remote_delegate_off_setting_and_reports_write_failure(cfg, monkeypatch):
    f = front_of(cfg)
    c = TestClient(create_app(f))
    monkeypatch.setattr(f.tunnel, "tools_kw", lambda who: {"allow_delegate": False})  # 외부 접속 + VOICE_REMOTE_ALLOW_DELEGATE=0
    r = c.post("/api/dictation/send", headers=K, json={"text": "이 change 버려"})
    assert r.status_code == 403 and "꺼 두었어요" in r.json()["detail"] and lines(cfg) == []
    monkeypatch.setattr(f.tunnel, "tools_kw", lambda who: None)
    import voicefront.inbox as inbox

    def boom(self, **kw):
        raise OSError("disk full")

    monkeypatch.setattr(inbox.VoiceInbox, "append", boom)
    r = c.post("/api/dictation/send", headers=K, json={"text": "안녕"})
    assert r.status_code == 500 and "접수 파일에 쓰지 못했어요" in r.json()["detail"]


def test_send_carries_the_selected_board_context_from_history(cfg):
    f = front_of(cfg)
    f.history.append("access-key", {"type": "context", "key": "board/voice-front", "title": "음성 앞단", "stage": "구현 중"})
    c = TestClient(create_app(f))
    d = c.post("/api/dictation/send", headers=K, json={"text": "이거 어디까지 됐어?", "via": "text"}).json()
    assert d["context"] == "board/voice-front"
    [row] = lines(cfg)
    assert row["text"] == f"[맥락 board/voice-front] {RAW_TAG} 이거 어디까지 됐어?" and row["context"] == "board/voice-front"
    # 맥락을 풀면(기록의 마지막 맥락이 key 없음) 붙이지 않는다
    f.history.append("access-key", {"type": "context", "key": None})
    c.post("/api/dictation/send", headers=K, json={"text": "전체에서 물어요", "via": "text"})
    assert "context" not in lines(cfg)[-1] and lines(cfg)[-1]["text"] == f"{RAW_TAG} 전체에서 물어요"


async def test_live_session_records_the_person_line_and_never_calls_engine(dcfg):
    dcfg.fake_fail_in_dictation = True
    f = Front(dcfg)
    rt = await started(dcfg, DICTATION)
    f.runtime = rt
    try:
        rt.convctx.current = {"key": "voice-front", "title": "음성 앞단", "stage": "구현 중"}
        res = await raw_handoff(f, "access-key", "그림으로 설명해 줘", "그림으로 설명해줘", "voice", "a")
        assert res["context"] == "voice-front"
        [row] = lines(dcfg)
        assert row["text"].startswith("[맥락 voice-front] " + RAW_TAG)
        assert [u["text"] for u in rt.user_lines] == ["그림으로 설명해 줘"] and rt.user_lines[0]["via"] == "voice"
        await asyncio.sleep(0.2)
        assert rt.engine.llm.calls == [] and rt.bot_lines == [] and rt.usage_meter.snapshot()["responses"] == 0
        assert any(r["kind"] == "handoff" for r in rt.log.rows)
    finally:
        await rt.stop()


def test_dictation_opens_no_realtime_session_and_switching_swaps_it(cfg, monkeypatch):
    """OpenAI 키가 없어도(엔진을 만들지 않음) 음성 입력 세션이 만들어진다 — 실시간 대화는 키가 필요해 만들 수 없다."""
    from voicefront.engines import EngineConfigError

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg.engine = "openai-realtime"
    rt = VoiceRuntime(cfg, "access-key", mode=DICTATION)
    assert rt.engine.name == "relay" and rt.relay and rt.cfg.engine == "openai-realtime"
    with pytest.raises(EngineConfigError):
        VoiceRuntime(cfg, "access-key", mode=REALTIME)


def test_mode_switch_closes_session_and_the_page_gets_a_reconnect(cfg):
    f = front_of(cfg)

    class Live:
        alive, who, mode, stopped = True, "access-key", DICTATION, False

        async def stop(self):
            self.stopped = True

    live = Live()
    f.runtime = live
    c = TestClient(create_app(f))
    r = c.post("/api/mode", headers=K, json={"mode": REALTIME}).json()
    assert r["reconnect"] is True and live.stopped and f.runtime is None and r["dictation"]["engine"] is None
    live2 = Live()
    live2.mode = REALTIME
    f.runtime = live2
    r = c.post("/api/mode", headers=K, json={"mode": DICTATION}).json()
    assert r["reconnect"] is True and live2.stopped and r["mode"] == DICTATION


def test_cost_chip_in_dictation_shows_zero_engine_and_stt_count(cfg):
    from voicefront.usage import UsageMeter

    m = UsageMeter(cfg.voice_dir, cfg.openai_realtime_model, mode=DICTATION)
    m.add({"kind": "local-stt", "seconds": 1.2, "model": "x"})
    m.add({"kind": "local-stt", "seconds": 2.0, "model": "x"})
    snap = m.snapshot()
    assert snap["mode"] == DICTATION and snap["session_usd"] == 0 and snap["responses"] == 0 and snap["local_stt"]["session"] == 2
    assert snap["by_mode"]["dictation"]["today_stt"] == 2 and snap["by_mode"]["dictation"]["today_usd"] == 0
    js = TestClient(create_app(front_of(cfg))).get("/media.js").text
    assert "엔진(리얼타임)" in js and "쓰지 않음" in js and "받아쓰기" in js


def test_page_explains_the_relay_mode(cfg):
    c = TestClient(create_app(front_of(cfg)))
    js = c.get("/dictation.js").text
    for needle in ("리얼타임 해석 없음 — 작업 채팅으로 바로 넘겨요(비용 0)", "작업 채팅에 넘겼어요 — 답이 오면 여기 보여요",
                   "리얼타임보다 오래 걸려요", "api/dictation/send"):
        assert needle in js
