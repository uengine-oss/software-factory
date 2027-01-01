"""가상 직원 목소리의 엔진 쪽(글로 답하기) · 고르는 자리(이 맥에서만) · 읽는 글 · 기록. 가짜 WebSocket — 유료 호출 없음."""
import json
from types import SimpleNamespace

import httpx
import pytest

from test_realtime_engine import COMMITTED, FakeWS, _call, _created, _done, _play
from voicefront.app import Front, create_app
from voicefront.board import Board
from voicefront.engines import build_engine
from voicefront.history import ConversationLog, ConversationStore
from voicefront.inbox import VoiceInbox
from voicefront.localvoice import ITEM
from voicefront.speakable import Sentences, spoken
from voicefront.tools import FactoryTools, Session


@pytest.fixture
def engine(cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    tools = FactoryTools(Board(cfg.state_dir), VoiceInbox(cfg.voice_inbox), Session("me"))
    return build_engine(cfg, tools, has_opening=False, local_voice=True)


def _text(rid, item, text):
    return {"type": "response.output_text.delta", "event_id": "e", "response_id": rid, "item_id": item, "output_index": 0,
            "content_index": 0, "delta": text}


@pytest.fixture
def words(engine, monkeypatch):
    """엔진이 내보낸 글 프레임 [(글, 항목 번호)]."""
    from pipecat.frames.frames import LLMTextFrame
    out = []

    async def play(events):
        await _play(engine, monkeypatch, [])  # 가짜 통로를 놓고

        async def push(frame, *a, **k):
            if isinstance(frame, LLMTextFrame):
                out.append((frame.text, frame.metadata.get(ITEM)))

        monkeypatch.setattr(engine.llm, "push_frame", push)
        engine.llm.ended = False  # 가짜 통로가 다하면 연결의 끝이 된다 — 이어서 쓰려고 되돌림
        engine.llm._websocket = ws = FakeWS([json.dumps(e, ensure_ascii=False) for e in events])
        await engine.llm._receive_task_handler()
        return out, ws.sent

    return play


async def test_session_asks_for_text_and_uses_the_small_model(engine, cfg):
    llm = engine.llm
    llm._websocket = FakeWS()
    await llm._send_session_update()
    s = llm._websocket.sent[0]["session"]
    assert s["output_modalities"] == ["text"] and "output" not in {k for k, v in s["audio"].items() if v}
    assert "가상 직원 목소리로 소리 내어 읽는다" in s["instructions"]
    assert s["audio"]["input"]["turn_detection"]["type"] == "semantic_vad"  # 듣기는 전과 같음
    assert llm._settings.model == cfg.persona_model == "gpt-realtime-2.1-mini"


async def test_builtin_session_is_unchanged(cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-not-used")
    cfg.engine = "openai-realtime"
    e = build_engine(cfg, FactoryTools(Board(cfg.state_dir), VoiceInbox(cfg.voice_inbox), Session("me")), has_opening=False)
    e.llm._websocket = FakeWS()
    await e.llm._send_session_update()
    s = e.llm._websocket.sent[0]["session"]
    assert not s.get("output_modalities") and s["audio"]["output"]["voice"] == "marin" and "가상 직원" not in s["instructions"]
    assert e.llm._settings.model == "gpt-realtime-2.1"


async def test_text_before_readback_never_reaches_the_voice(engine, words):
    held, dropped = [], []
    engine.llm.on_held, engine.llm.on_held_drop = held.append, lambda: dropped.append(1)
    out, sent = await words([COMMITTED, _created("r1"), _text("r1", "m1", "정리해서 진행할게요."), *_call("r1", "readback"),
                                 _text("r1", "m2", "맞나요?"), _done("r1")])
    assert out == [] and dropped == [1] and held == ["정리해서 진행할게요."]
    assert [e["item_id"] for e in sent if e["type"] == "conversation.item.delete"] == ["m1", "m2"]


async def test_answer_keeps_order_and_long_answer_is_not_held_to_the_end(engine, words):
    long = "지금 열려 있는 일은 여섯 건이고 그 가운데 검수를 기다리는 일이 한 건 있어서 그것부터 보시면 좋아요. "
    out, _ = await words([COMMITTED, _created("r1"), _text("r1", "m1", long), _text("r1", "m1", "나머지는 구현 중이에요.")])  # response.done 전
    assert out == [(long, "m1"), ("나머지는 구현 중이에요.", "m1")]


async def test_cut_answer_becomes_what_was_heard_in_the_engine(engine):
    llm = engine.llm
    llm._websocket = FakeWS()
    await llm.trim_items(["m1"], "들은 데까지")
    create, delete = llm._websocket.sent
    assert create["type"] == "conversation.item.create" and create["previous_item_id"] == "m1"
    assert create["item"]["role"] == "assistant" and create["item"]["content"][0]["text"] == "들은 데까지"
    assert delete["type"] == "conversation.item.delete" and delete["item_id"] == "m1"
    llm._websocket = FakeWS()
    await llm.trim_items(["m2"], "")
    assert [e["type"] for e in llm._websocket.sent] == ["conversation.item.delete"]


async def test_cut_while_still_writing_waits_for_the_response_to_end(engine, words):
    llm = engine.llm
    await words([_created("r1"), _text("r1", "m1", "첫 문장이에요. ")])
    llm._response_active = True
    llm._websocket = FakeWS()
    await llm.trim_items(["m1"], "첫 문장")
    assert llm._websocket.sent == []
    llm.ended = False
    llm._websocket = ws = FakeWS([json.dumps(_done("r1", "cancelled"))])
    await llm._receive_task_handler()
    assert [e["type"] for e in ws.sent][:2] == ["conversation.item.create", "conversation.item.delete"]


async def test_trim_error_does_not_end_the_session(engine):
    err = SimpleNamespace(error=SimpleNamespace(event_id="vf_heard_m1", code="item_not_found"))
    assert await engine.llm._maybe_handle_evt_retrieve_conversation_item_error(err)


async def test_back_to_builtin_voice_in_the_same_connection(engine):
    llm = engine.llm
    llm._websocket = FakeWS()
    await llm.use_builtin_voice("marin")
    s = [e for e in llm._websocket.sent if e["type"] == "session.update"][-1]["session"]
    assert s["output_modalities"] == ["audio"] and s["audio"]["output"]["voice"] == "marin"
    assert "가상 직원 목소리로 소리 내어 읽는다" not in s["instructions"] and s["audio"]["input"]["turn_detection"]


# ---- 읽는 글 --------------------------------------------------------------------------------------------
def test_spoken_text():
    assert spoken("**V-1230-02** 는 $0.42 예요") == "브이 일이삼공 공이 는 영 점 사이 달러 예요"
    assert spoken("| 가 | 나 |") and spoken("---") == "" and spoken("🙂") == ""
    assert spoken("[설계](https://example.com/a) 를 보세요") == "설계 를 보세요"


def test_long_sentence_is_cut_by_length_even_when_it_has_an_ending():
    """그림 단계는 300자까지 온다 — 한 문장이라도 목소리 서버의 한도를 넘겨 뒤가 잘리면 안 된다."""
    text = "이 화살표는 브라우저에서 앞단으로 가는 소리이고, " * 9 + "여기서 끝나요. 다음 문장이에요."
    for size in (1, 50, 1000):
        s = Sentences()
        got = [x for i in range(0, len(text), size) for x in s.feed(text[i:i + size])] + s.close()
        assert all(len(x.spoken) <= 180 for x in got) and got[-1].spoken == "다음 문장이에요." and got[-1].end == len(text), size
        assert "".join(x.spoken for x in got).replace(" ", "") == text.replace(" ", ""), size


def test_sentences_skip_tables_and_code_even_when_split_into_pieces():
    text = "첫 문장이에요. 성공률은 97.5% 예요.\n\n| 이름 | 값 |\n|---|---|\n| 가 | 1 |\n\n```py\nprint(1)\n```\n마지막이에요"
    for size in (1, 3, 7, 1000):
        s = Sentences()
        got = [x for i in range(0, len(text), size) for x in s.feed(text[i:i + size])] + s.close()
        assert [x.spoken for x in got] == ["첫 문장이에요.", "성공률은 97.5% 예요.", "마지막이에요"], size
        assert got[-1].end == len(text)


# ---- 기록 -----------------------------------------------------------------------------------------------
def test_history_keeps_only_what_was_heard(tmp_path):
    log = ConversationLog(ConversationStore(tmp_path, hours=12), "me")
    log.user("상태 알려 줘", "voice")
    log.record({"type": "bot", "text": "여섯 건이에요. 한 건은 검수예요."})
    log.record({"type": "bot-cut", "seq": 3, "heard": "여섯 건이에요."})
    log.user("그만", "voice")
    log.record({"type": "bot", "text": "네, 멈췄어요."})
    log.record({"type": "bot-cut", "seq": 5, "heard": ""})
    items = log.store.load("me")
    assert [(i["type"], i["text"]) for i in items] == [("user", "상태 알려 줘"), ("bot", "여섯 건이에요."), ("user", "그만")]


def test_cut_shortens_the_answer_it_belongs_to(tmp_path):
    """답 둘이 겹친 채 끊김 — 둘째는 한마디도 못 들었고 첫째는 한 문장만 들음."""
    log = ConversationLog(ConversationStore(tmp_path, hours=12), "me")
    log.record({"type": "bot", "seq": 3, "text": "여섯 건이에요. 한 건은 검수예요."})
    log.record({"type": "bot", "seq": 4, "text": "하나 더 있어요."})
    log.record({"type": "bot-cut", "seq": 4, "heard": ""})
    log.record({"type": "bot-cut", "seq": 3, "heard": "여섯 건이에요."})
    assert [i["text"] for i in log.store.load("me")] == ["여섯 건이에요."]


# ---- 고르는 자리 — 이 맥에서만 ---------------------------------------------------------------------------
KEY = {"x-voice-key": "k-test"}


def client(app, host="127.0.0.1", remote=False):
    async def wrapped(scope, receive, send):
        if remote:
            scope["voice_remote"] = True
        await app(scope, receive, send)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=wrapped, client=(host, 50000)), base_url="http://127.0.0.1:7860", headers=KEY)


@pytest.fixture
def face(cfg, tmp_path):
    from voicefront.persona import FACE_FILES
    d = tmp_path / "face"
    d.mkdir()
    for n in FACE_FILES:
        (d / n).write_bytes(b"x")
    (tmp_path / "secret.json").write_text("x")
    (d / "other.json").write_text("x")
    cfg.avatar_dir = d
    return d


async def test_choice_is_remembered_and_checked(cfg, face):
    cfg.persona_tts_url = "http://127.0.0.1:9"  # 닫힌 자리
    async with client(create_app(Front(cfg))) as c:
        d = (await c.get("/api/persona")).json()
        assert d["pref"] == {"voice": "builtin", "read": False} and d["face"]["ok"] and d["voice"]["set"]
        assert not d["voice"]["ok"] and d["voice"]["why"] == "down"
        r = await c.post("/api/persona", json={"voice": "persona"})
        assert r.json()["pref"]["voice"] == "persona" and r.json()["reconnect"] is False
        for bad in ({"voice": "x"}, {"read": "네"}, {}, []):
            assert (await c.post("/api/persona", json=bad)).status_code == 400
    assert Front(cfg).persona.get("access-key") == {"voice": "persona", "read": False}


async def test_face_files_only_by_name(cfg, face):
    async with client(create_app(Front(cfg))) as c:
        assert (await c.get("/api/persona/face/scene.json")).status_code == 200
        for bad in ("other.json", "..%2Fsecret.json", "scene.json%2F..%2Fother.json"):
            assert (await c.get("/api/persona/face/" + bad)).status_code == 404
        (face / "head.bin").unlink()
        d = (await c.get("/api/persona")).json()["face"]
        assert d["set"] and not d["ok"] and d["why"] == "missing"


async def test_unreadable_choices_are_not_overwritten(cfg):
    front = Front(cfg)
    front.persona.set("a", voice="persona")
    front.persona.path.write_text("{깨짐")
    with pytest.raises(OSError):
        front.persona.set("b", read=True)
    assert front.persona.path.read_text() == "{깨짐" and front.persona.get("a")["voice"] == "builtin"


async def test_nothing_configured_means_nothing_shown(cfg):
    async with client(create_app(Front(cfg))) as c:
        assert "persona" not in (await c.get("/api/whoami")).json()
        d = (await c.get("/api/persona")).json()
        assert not d["face"]["set"] and not d["voice"]["set"]


async def test_connection_info_shows_the_model_and_voice_of_the_live_talk(cfg):
    front = Front(cfg)
    async with client(create_app(front)) as c:
        async def shown():
            d = (await c.get("/api/whoami")).json()
            return d["model"], d["voice"]

        base = await shown()
        front.runtime = SimpleNamespace(alive=True, who="access-key", relay=False, voice_on=True, model_name="gpt-realtime-2.1-mini")
        assert await shown() == ("gpt-realtime-2.1-mini", "가상 직원(이 맥)")
        front.runtime.voice_on = False  # 도중에 목소리가 멈춤 — 모델은 그대로, 목소리는 기존 것
        assert await shown() == ("gpt-realtime-2.1-mini", base[1])
        front.runtime.who = "remote-key"  # 남의 대화는 알려 주지 않음
        assert await shown() == base
        front.runtime = None


@pytest.mark.parametrize("how", ["tunnel", "lan", "proxy", "no-key"])
async def test_outside_this_mac_is_refused(cfg, face, how):
    cfg.persona_tts_url = "http://127.0.0.1:9"
    front = Front(cfg)
    if how == "tunnel":
        front.tunnel.identify = lambda request: "remote-user"
    app = create_app(front)
    async with client(app, host="192.0.2.7" if how == "lan" else "127.0.0.1", remote=how == "tunnel") as c:
        if how == "proxy":
            c.headers["x-forwarded-for"] = "203.0.113.5"
        if how == "no-key":
            c.headers["x-voice-key"] = "wrong"
        who = await c.get("/api/whoami")
        assert who.status_code != 200 or "persona" not in who.json()
        for m, p in (("GET", "/api/persona"), ("POST", "/api/persona"), ("POST", "/api/persona/hush"), ("GET", "/api/persona/face/scene.json")):
            assert (await c.request(m, p, json={"voice": "persona"} if m == "POST" else None)).status_code in (401, 403), (how, p)
    assert front.persona.get("remote-user")["voice"] == "builtin"
