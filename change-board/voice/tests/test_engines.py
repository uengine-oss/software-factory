"""엔진 고르기 — 키 없이 만들 수만 있는지(연결 · 유료 호출 없음), 도구가 엔진에 맞게 붙는지."""
import pytest

from voicefront.board import Board
from voicefront.engines import EngineConfigError, build_engine, check_keys, tools_schema
from voicefront.inbox import VoiceInbox
from voicefront.tools import READ_TOOLS, TOOL_SPECS, FactoryTools, Session


def tools(cfg):
    return FactoryTools(Board(cfg.state_dir), VoiceInbox(cfg.voice_inbox), Session("me"))


def test_default_engine_is_openai_realtime(monkeypatch):
    from voicefront import config

    monkeypatch.delenv("VOICE_ENGINE", raising=False)
    c = config.load()
    assert c.engine == "openai-realtime" and c.model_name == "gpt-realtime-2.1" and c.voice_name == "marin"
    assert c.renew_secs == 3300


def test_missing_keys_are_reported_not_fatal(cfg, monkeypatch):
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    for engine in ("openai-realtime", "gemini-live", "gpt-live"):
        cfg.engine = engine
        with pytest.raises(EngineConfigError):
            check_keys(cfg)
        with pytest.raises(EngineConfigError):
            build_engine(cfg, tools(cfg), has_opening=False)


def test_gemini_live_marks_sync_tools_blocking(cfg, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-not-used")
    cfg.engine = "gemini-live"
    eng = build_engine(cfg, tools(cfg), has_opening=False)
    llm = eng.llm
    assert llm._settings.model == "models/gemini-live-1" and llm._settings.language == "ko-KR"
    assert llm._settings.voice == "Kore"
    decls = [{"function_declarations": [{"name": n} for n in TOOL_SPECS]}]
    llm._tag_tool_behaviors(decls)
    beh = {d["name"]: d.get("behavior") for d in decls[0]["function_declarations"]}
    assert all(beh[n] == "NON_BLOCKING" for n in READ_TOOLS)  # 읽기는 대화를 막지 않음
    assert beh["readback"] == "BLOCKING" and beh["delegate"] == "BLOCKING"  # 결과를 받은 뒤에 말함
    assert eng.opening_messages("[오케스트레이터 알림] x")[0]["role"] == "user"


async def test_gpt_live_uses_responses_delegation_and_commentary(cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "gpt-live"
    eng = build_engine(cfg, tools(cfg), has_opening=True)
    llm = eng.llm
    assert llm._settings.model == "gpt-live-1.1" and llm._settings.voice == "noeul"
    assert llm._delegation.settings.model == "gpt-5.4-mini"
    sent = []

    async def fake_send(ev):
        sent.append(ev)

    llm.send_client_event = fake_send
    await eng.inject(None, "[오케스트레이터 알림] 영상 올렸어요")
    assert sent[0].type == "session.commentary.append" and sent[0].delegation_id is None
    # 접속 전에 쌓인 알림은 맨 뒤 developer 메시지 → 세션 시작 때 먼저 말함
    assert eng.opening_messages("x") == [{"role": "developer", "content": "x"}]


def test_tools_schema_has_all_tools():
    names = [t.name for t in tools_schema().standard_tools]
    assert names == list(TOOL_SPECS)


def test_openai_realtime_settings_and_tools(cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    eng = build_engine(cfg, tools(cfg), has_opening=False)
    llm = eng.llm
    assert eng.name == "openai-realtime" and eng.renew is not None
    assert llm._settings.model == "gpt-realtime-2.1"
    assert llm.base_url.startswith("wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1")  # 맥 서버의 WebSocket
    sp = llm._settings.session_properties
    assert sp.audio.output.voice == "marin"
    assert sp.audio.input.turn_detection.type == "semantic_vad" and sp.audio.input.turn_detection.eagerness == "auto"
    assert sp.audio.input.transcription.language == "ko"
    funcs = llm._functions
    assert all(funcs[n].cancel_on_interruption is False for n in READ_TOOLS)  # 읽기 = 비동기
    assert funcs["readback"].cancel_on_interruption is True and funcs["delegate"].cancel_on_interruption is True  # 동기
    # 쌓인 알림이 없으면 정해 둔 짧은 인사가 첫 문맥
    [first] = eng.opening_messages(None)
    assert first["role"] == "user" and "네, 듣고 있어요" in first["content"]
    assert eng.opening_messages("[오케스트레이터 알림] x")[0]["content"] == "[오케스트레이터 알림] x"


def test_retired_realtime_models_are_refused(cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    for old in ("gpt-realtime", "gpt-realtime-mini"):
        cfg.openai_realtime_model = old
        with pytest.raises(EngineConfigError, match="2027-01-20"):
            check_keys(cfg)


async def test_openai_realtime_renew_session_reconnects_with_summary(cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    eng = build_engine(cfg, tools(cfg), has_opening=False)
    llm = eng.llm
    calls = []

    async def fake_disconnect():
        calls.append("disconnect")

    async def fake_connect():
        calls.append("connect")
        llm._websocket = object()

    llm._disconnect = fake_disconnect
    llm._connect = fake_connect
    llm._llm_needs_conversation_setup = True
    await eng.renew("[이전 세션 요약 — …]\n- 사람: 지금 뭐 돌고 있어?")
    assert calls == ["disconnect", "connect"]
    assert llm._settings.system_instruction.endswith("- 사람: 지금 뭐 돌고 있어?")
    assert llm._settings.session_properties.instructions == llm._settings.system_instruction
    assert llm._llm_needs_conversation_setup is False  # 요약은 지시문으로 — 다시 보낼 대화 없음, 먼저 답하지 않음
