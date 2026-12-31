"""고른 맥락이 엔진 세션이 시작될 때마다 엔진에 전해지는가(12-20 녹화: 맥락 표시줄엔 있는데 엔진은 「맥락 알림이 없다」고 답함).

원인: Pipecat 이 도구 등록 때마다 지시문을 「처음 지시문」으로 다시 짜서, carry_over 가 붙인 요약 · 화면 맥락 줄이 두 번째 session.update 에서 사라졌다.
- 실제 엔진 클래스(FactoryOpenAIRealtime)를 가짜 WebSocket 에 물려 session.update 의 지시문을 본다(유료 호출 없음).
- fake 엔진 · 대본으로 「지금 맥락이 뭐야?」에 맥락 key 로 답하는지 본다(앞단 다시 띄움 · 다시 연결 · 모드 전환 · 세션 잇기).
"""
import asyncio
import json

import pytest

from fixtures.board_fixture import augment
from voicefront.dictation import DICTATION, REALTIME
from voicefront.front import VoiceRuntime
from voicefront.history import ConversationLog, ConversationStore

WHO = "me@example.invalid"
KEY = "board/voice-front-phase1"
CTX = {"type": "context", "key": KEY, "title": "음성 1단계", "stage": "구현 중"}


class WS:
    """OpenAI Realtime 흉내 — 접속하면 session.created, session.update 마다 session.updated."""

    def __init__(self):
        self.sent = []
        self.q = asyncio.Queue()
        sess = {"id": "s", "object": "realtime.session", "model": "m", "type": "realtime"}
        self.q.put_nowait(json.dumps({"type": "session.created", "event_id": "e1", "session": sess}))
        self._sess = sess

    async def send(self, data):
        e = json.loads(data)
        self.sent.append(e)
        if e["type"] == "session.update":
            self.q.put_nowait(json.dumps({"type": "session.updated", "event_id": "e2", "session": self._sess}))

    async def close(self):
        pass

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        while True:
            yield await self.q.get()


@pytest.fixture
def rt_cfg(cfg, state, tmp_path, monkeypatch):
    import pipecat.services.openai.realtime.llm as L

    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    cfg.sockets = []

    async def connect(uri=None, additional_headers=None):
        w = WS()
        cfg.sockets.append(w)
        return w

    monkeypatch.setattr(L, "websocket_connect", connect)
    return cfg


def make_store(tmp_path, with_context=True):
    store = ConversationStore(tmp_path / "hist", 12)
    store.append(WHO, {"type": "user", "text": "안녕"})
    store.append(WHO, {"type": "bot", "text": "네"})
    if with_context:
        store.append(WHO, CTX)
    return store


async def run_rt(cfg, store, mode):
    rt = VoiceRuntime(cfg, WHO, history=ConversationLog(store, WHO), resume=store.load(WHO), mode=mode)
    rt.start()
    for _ in range(100):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.3)
    await rt.kickoff()
    await asyncio.sleep(0.8)
    return rt


def updates(ws):
    return [e["session"].get("instructions") or "" for e in ws.sent if e["type"] == "session.update"]


@pytest.mark.parametrize("mode", [REALTIME])  # 음성 입력은 엔진이 없어(direct-to-orchestrator) 엔진에 맥락을 전할 일이 없음
async def test_every_session_update_carries_context_after_restart_or_mode_switch(rt_cfg, tmp_path, mode):
    """앞단 다시 띄움 · 다시 연결 · 모드 전환은 모두 「기록 → 새 런타임」 — 새 엔진 세션의 session.update 마다(도구가 붙은 두 번째 것까지) 맥락 key 가 있다."""
    store = make_store(tmp_path)
    rt = await run_rt(rt_cfg, store, mode)
    try:
        ups = updates(rt_cfg.sockets[0])
        assert ups, "session.update 가 나가야 한다"
        assert all(KEY in u for u in ups), [len(u) for u in ups]
        assert all("앞 연결 요약" in u for u in ups)
        if mode == REALTIME:  # 실시간 대화는 첫 문맥에 맥락 알림 항목도(음성 입력은 첫 인사 없이 글을 기다리므로 지시문 길로만)
            items = [e for e in rt_cfg.sockets[0].sent if e["type"] == "conversation.item.create"]
            assert any(KEY in json.dumps(e, ensure_ascii=False) for e in items)
    finally:
        await rt.stop()


async def test_no_context_means_no_context_line(rt_cfg, tmp_path):
    rt = await run_rt(rt_cfg, make_store(tmp_path, with_context=False), REALTIME)
    try:
        assert all("화면에서 고른 change):" not in u for u in updates(rt_cfg.sockets[0]))
    finally:
        await rt.stop()


async def test_session_renewal_keeps_context_in_instructions(rt_cfg, tmp_path):
    """55분 세션 잇기 — 새 연결의 session.update 지시문에도 맥락(렌더 요약 끝 줄)."""
    store = make_store(tmp_path, with_context=False)
    rt = await run_rt(rt_cfg, store, REALTIME)
    try:
        await rt.convctx.set({"key": KEY, "title": "음성 1단계", "stage": "구현 중"})
        n = len(rt_cfg.sockets)
        await rt.renew()
        await asyncio.sleep(0.8)
        assert len(rt_cfg.sockets) == n + 1
        ups = updates(rt_cfg.sockets[-1])
        assert ups and all(KEY in u for u in ups), [len(u) for u in ups]
    finally:
        await rt.stop()


# ---- fake 엔진 — 「지금 맥락이 뭐야?」에 맥락 key 로 답한다 ------------------------------------

@pytest.fixture
def fake_cfg(cfg, state, tmp_path):
    augment(state)
    return cfg


async def ask_context(cfg, store, mode, renew=False):
    rt = VoiceRuntime(cfg, WHO, history=ConversationLog(store, WHO), resume=store.load(WHO), mode=mode)
    rt.start()
    for _ in range(100):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    await asyncio.sleep(0.5)
    try:
        if renew:
            await rt.renew()
        n = len(rt.bot_lines)
        await rt.user_says("지금 맥락이 뭐야?")
        for _ in range(100):
            if len(rt.bot_lines) > n:
                break
            await asyncio.sleep(0.05)
        return rt.bot_lines[-1]["text"], [m for m in rt.context.get_messages() if isinstance(m, dict) and m.get("role") == "system"]
    finally:
        await rt.stop()


@pytest.mark.parametrize("mode", [REALTIME])  # 음성 입력은 엔진이 없어(direct-to-orchestrator) 엔진에 맥락을 전할 일이 없음
async def test_engine_answers_selected_context_after_reconnect(fake_cfg, tmp_path, mode):
    said, _ = await ask_context(fake_cfg, make_store(tmp_path), mode)
    assert KEY in said, said


async def test_engine_receives_context_item_on_session_start(fake_cfg, tmp_path):
    from voicefront.convctx import CTX_MARK

    _, system = await ask_context(fake_cfg, make_store(tmp_path), REALTIME)
    assert any(str(m.get("content", "")).startswith(CTX_MARK) and KEY in m["content"] for m in system)


async def test_engine_answers_context_after_session_renewal(fake_cfg, tmp_path):
    said, _ = await ask_context(fake_cfg, make_store(tmp_path), REALTIME, renew=True)
    assert KEY in said, said


async def test_engine_says_none_when_no_context(fake_cfg, tmp_path):
    said, _ = await ask_context(fake_cfg, make_store(tmp_path, with_context=False), REALTIME)
    assert KEY not in said and "없" in said


async def test_released_context_is_not_resumed(fake_cfg, tmp_path):
    store = make_store(tmp_path)
    store.append(WHO, {"type": "context"})  # 「전체」로 풂 — 기록의 마지막이 풀기
    said, _ = await ask_context(fake_cfg, store, REALTIME)
    assert KEY not in said
