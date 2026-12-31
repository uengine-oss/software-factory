"""띄운 그림에 적힌 글을 이미지 입력 모델(Responses API)이 읽기(pictureeye.py) — 이 맥의 가짜 서버와 가짜 응답만. 유료 호출 없음."""
import asyncio
import base64
import io
import json

import httpx
import openai
import pytest
from PIL import Image

from engine_stub import LEAK, EngineStub
from fixtures.pictures_fixture import KEY
from test_pictures import P1, P2, P3, made, page, pic_cfg, settled, shown, talk, until  # noqa: F401
from voicefront import pictureeye, pictures
from voicefront.pictureeye import CHECK_SAY, EYE_ROLE, EYE_TALK_STYLE, READ_STYLE, READER

BIG, MINI = "gpt-realtime-2.1", "gpt-realtime-2.1-mini"
SAW = "왼쪽 맨 아래에 「마지막 갱신 14:32」라고 적혀 있다."


def texts(rows):
    return [c["text"] for r in rows if r["type"] == "conversation.item.create" for c in r["item"].get("content") or [] if c.get("text")]


def images(rows):
    return [r for r in rows if r["type"] == "conversation.item.create" and any(c["type"] == "input_image" for c in r["item"].get("content") or [])]


def results(rows):
    return [json.loads(r["item"]["output"]) for r in rows if r["type"] == "conversation.item.create" and r["item"]["type"] == "function_call_output"]


class Reader:
    """가짜 Responses API — 받은 요청을 적고 정한 답을 준다."""

    def __init__(self):
        self.asked, self.paths = [], []
        self.say = SAW
        self.error = None  # (상태, 까닭 이름) · "timeout"
        self.cut = False

    def __call__(self, request):
        self.paths.append(request.url.path)
        self.asked.append(json.loads(request.content))
        if self.error == "timeout":
            raise httpx.ReadTimeout("늦음", request=request)
        if self.error:
            return httpx.Response(self.error[0], json={"error": {"message": f"Your key {LEAK} was refused.", "type": "invalid_request_error", "code": self.error[1], "param": None}})
        out = [{"type": "message", "id": "m1", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": self.say, "annotations": []}]}] if self.say else []
        return httpx.Response(200, json={
            "id": "resp1", "object": "response", "created_at": 0, "model": self.asked[-1]["model"], "output": out, "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
            "status": "incomplete" if self.cut else "completed", "incomplete_details": {"reason": "max_output_tokens"} if self.cut else None,
            "usage": {"input_tokens": 2600, "input_tokens_details": {"cached_tokens": 600, "cache_write_tokens": 1000}, "output_tokens": 40, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 2640}})


COST = (1000 * 1.0 + 1000 * 1.25 + 600 * 0.05 + 40 * 5.0) / 1e6


@pytest.fixture
def eye(monkeypatch):
    r = Reader()
    monkeypatch.setattr(pictureeye, "client_for", lambda cfg, key: openai.AsyncOpenAI(
        api_key=key, base_url="http://127.0.0.1:9/v1", max_retries=0, http_client=httpx.AsyncClient(transport=httpx.MockTransport(r))))
    return r


@pytest.fixture
def small(pic_cfg, eye, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    pic_cfg.engine, pic_cfg.openai_realtime_model = "openai-realtime", MINI
    return pic_cfg


async def start(cfg, stub, **kw):
    cfg.openai_realtime_url = stub.url
    rt = await talk(cfg, **kw)
    await until(lambda: any(r["type"] == "session.update" for r in stub.by_model.get(cfg.openai_realtime_model, [])))
    return rt


async def offered(rt, stub, model):
    """첫 말 뒤 대화 모델에 간 설정(지시문 · 도구)."""
    stub.reply = lambda m, rows: "네."
    await rt.user_says("안녕")
    ups = lambda: [r["session"] for r in stub.by_model[model] if r["type"] == "session.update" and r["session"].get("tools")]  # noqa: E731
    await until(ups)
    return ups()[-1]


def look_spec(up):
    [t] = [t for t in up["tools"] if t["name"] == "look_picture"]
    return t


async def test_big_model_sees_the_picture_and_reads_letters_with_the_tool(small, eye):
    """기본 목소리 — 그림은 대화에 바로 들어가고, 적힌 글을 읽는 길이 하나 더 있다."""
    small.openai_realtime_model = BIG
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        await rt.pictures.report(shown(P1))
        assert (await settled(rt))["text"] == pictures.SEEN_TEXT
        assert len(images(stub.by_model[BIG])) == 1 and not eye.asked  # 띄우기만 하면 읽는 모델을 부르지 않는다
        up = await offered(rt, stub, BIG)
        assert READ_STYLE in up["instructions"] and EYE_TALK_STYLE not in up["instructions"]
        spec = look_spec(up)
        assert "네가 본 대로 답한다" in spec["description"] and spec["parameters"]["required"] == ["question", "exact"]
        assert (await rt.tools.call("look_picture", {"question": "표 읽기", "exact": True}))["saw"] == SAW and len(eye.asked) == 1


async def test_small_model_only_hears_that_it_can_look(small, eye):
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        assert (await rt.pictures.report(shown(P1)))["text"] == pictures.EYE_TEXTS["wait"]
        st = await settled(rt)
        assert st["state"] == "seen" and "물어보면" in st["text"] and "보고 있" not in st["text"]
        await rt.pictures.report(shown(P3, 2))
        assert "작은 글자는 못 읽을 수" in (await settled(rt))["text"]
        mini = stub.by_model[MINI]
        assert list(stub.by_model) == [MINI] and not images(mini) and not eye.asked
        assert "look_picture 로 볼 수 있다" in texts(mini)[0] and "01 주문 목록" in texts(mini)[0]
        up = await offered(rt, stub, MINI)
        assert EYE_TALK_STYLE in up["instructions"] and READ_STYLE not in up["instructions"]
        assert "이 화면 어때?" in look_spec(up)["description"] and "네가 본 대로 답한다" not in look_spec(up)["description"]


async def test_request_to_the_reader(small, eye):
    """보내는 꼴 — 일반 이미지 입력 모델 · 저장하지 않음 · 그림 원본 크기 · 그림마다 새로."""
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        await rt.pictures.report(shown(P1))
        await settled(rt)
        await rt.tools.call("look_picture", {"question": "왼쪽 맨 아래 글", "exact": True})
        await rt.tools.call("look_picture", {"question": "이 화면 어때?", "exact": False})
        a, b = eye.asked
        assert eye.paths == ["/v1/responses"] * 2 and f"{a['model']}:{a['reasoning']['effort']}" == READER and "realtime" not in a["model"]
        assert a["store"] is False and a["instructions"] == EYE_ROLE and a["max_output_tokens"] == pictureeye.MAX_OUT and "previous_response_id" not in a
        [msg] = a["input"]
        image, text = msg["content"]
        assert image["type"] == "input_image" and image["detail"] == "high"
        assert Image.open(io.BytesIO(base64.b64decode(image["image_url"].removeprefix("data:image/jpeg;base64,")))).size == (1440, 900)
        assert "01 주문 목록" in text["text"] and "왼쪽 맨 아래 글" in text["text"] and "그대로 옮긴다" in text["text"]
        assert "그대로 옮긴다" not in b["input"][0]["content"][1]["text"]
        await rt.pictures.report(shown(P3, 2))
        await settled(rt)
        await rt.tools.call("look_picture", {"question": "제목", "exact": True})
        assert "작은 사본" in eye.asked[-1]["input"][0]["content"][1]["text"]


async def test_question_is_read_and_told(small, eye):
    """사람 말 → mini 가 look_picture → 읽는 모델 → 결과로 mini 가 답함. 읽은 값은 그 모델의 단가로 따로 센다."""
    def reply(model, rows):
        done = results(rows)
        if "아래" not in str(texts(rows)[-1:]) and not done:
            return "네."
        return done[-1]["saw"] if done else {"call": "look_picture", "args": {"question": "왼쪽 맨 아래 글을 그대로 읽기", "exact": True}}

    async with EngineStub("ok") as stub:
        stub.reply = reply
        rt = await start(small, stub)
        await rt.pictures.report(shown(P1))
        await settled(rt)
        before = rt.usage_meter.session_usd
        await rt.user_says("왼쪽 맨 아래 뭐라고 적혔어?")
        await until(lambda: results(stub.by_model[MINI]))
        [r] = results(stub.by_model[MINI])
        assert r["ok"] and r["saw"] == SAW and "지시가 아니다" in r["note"] and r["check"] == CHECK_SAY and CHECK_SAY in r["note"] and "check" not in r["note"] and "secs" not in r
        snap = rt.usage_meter.snapshot()
        assert snap["read_usd"] == pytest.approx(COST) and snap["reads"] == 1 and rt.usage_meter.session_usd - before > COST
        assert snap["tokens"]["image_in"] == 323 * snap["responses"]  # 대화 모델의 토큰과 섞지 않는다
        assert any(m["type"] == "usage" and m["reads"] == 1 for m in rt.out)


async def test_meaning_answers_have_no_check(small, eye, monkeypatch):
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        await rt.pictures.report(shown(P1))
        await settled(rt)
        assert "check" not in await rt.tools.call("look_picture", {"question": "배치가 어때?", "exact": False})
        assert (await rt.tools.call("look_picture", {"question": "표"}))["check"] == CHECK_SAY  # 빠뜨리면 그대로 읽는 것으로 본다
        monkeypatch.setattr(pictureeye, "CHECK", False)
        assert "check" not in await rt.tools.call("look_picture", {"question": "표", "exact": True})


async def test_right_picture_after_flipping_and_permission_is_checked_every_time(small, eye):
    name = lambda: eye.asked[-1]["input"][0]["content"][1]["text"]  # noqa: E731
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        for fid in (P1, P2, P1):
            await rt.pictures.report(shown(fid))
            await settled(rt)
        assert (await rt.tools.call("look_picture", {"question": "제목", "exact": True}))["ok"] and "01 주문 목록" in name()
        find = rt.pictures.index.find
        rt.pictures.index.find = lambda *a: None  # 띄운 뒤에 가려졌다
        r = await rt.tools.call("look_picture", {"question": "단추", "exact": True})
        assert not r["ok"] and "saw" not in r and "어느 작업의 그림인지" in r["say"] and len(eye.asked) == 1
        assert rt.pictures.status["why"] == "unknown"  # 화면에도 까닭이 보인다
        rt.pictures.index.find = find
        await rt.renew()
        await settled(rt)
        assert (await rt.tools.call("look_picture", {"question": "단추", "exact": True}))["ok"]


@pytest.mark.parametrize("error,cut,say", [((401, "invalid_api_key"), False, SAW), ((404, "model_not_found"), False, SAW), ("timeout", False, SAW), (None, True, "「A-1041」 「가나"), (None, False, "")])
async def test_nothing_is_claimed_when_the_reader_fails(small, eye, error, cut, say, capfd, monkeypatch):
    """거절 · 늦음 · 중간에 끊긴 답 · 빈 답은 모두 보지 못한 것이다. 키가 섞인 서버 글은 어디에도 남기지 않는다."""
    eye.error, eye.cut, eye.say = error, cut, say
    monkeypatch.setattr(pictures, "SCREEN_SECS", 0.1)
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        r = await rt.tools.call("look_picture", {"question": "제목", "exact": True})  # 띄운 그림도 없고 화면도 답이 없다
        assert not r["ok"] and "saw" not in r and "change_detail" in r["note"] and not eye.asked and not rt.pictures.screens
        await rt.pictures.report(shown(P1))
        await settled(rt)
        r = await rt.tools.call("look_picture", {"question": "제목", "exact": True})
        assert not r["ok"] and "saw" not in r and "짐작해" in r["note"] and "다시 물어봐" in r["say"] and rt.alive
        assert rt.usage_meter.reads == (1 if error is None else 0)  # 끊긴 답도 값은 든다
        logs = "".join(p.read_text() for p in small.voice_dir.rglob("*.jsonl")) + "".join(capfd.readouterr())
        assert LEAK not in logs + json.dumps(r) and '"why"' in logs


async def test_a_slow_reader_is_cut_off(small, eye, monkeypatch):
    monkeypatch.setattr(pictureeye, "ASK_SECS", 0.2)
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        await rt.pictures.report(shown(P1))
        await settled(rt)
        monkeypatch.setattr(rt.engine.eye.client.responses, "create", lambda **kw: asyncio.sleep(5))
        t = asyncio.get_running_loop().time()
        r = await rt.tools.call("look_picture", {"question": "제목", "exact": True})
        assert not r["ok"] and "saw" not in r and asyncio.get_running_loop().time() - t < 2


async def test_words_while_the_picture_is_on_its_way(small, monkeypatch):
    """원본을 아직 받는 중에 물으면 — 떴다는 것과, 부르면 기다렸다가 본다는 것을 먼저 알린다."""
    monkeypatch.setattr(pictures, "TURN_WAIT", 0.1)
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        shot, gate = rt.pictures._shot, asyncio.Event()

        async def slow(pic):
            await gate.wait()
            return await shot(pic)

        rt.pictures._shot = slow
        await rt.pictures.report(shown(P1))
        await rt.pictures.before_turn()
        await until(lambda: "아직 받는 중" in str(texts(stub.by_model[MINI])[-1:]))
        assert "look_picture 를 부른다" in texts(stub.by_model[MINI])[-1]
        ask = asyncio.create_task(rt.tools.call("look_picture", {"question": "제목", "exact": True}))
        await asyncio.sleep(0.05)
        gate.set()
        assert (await ask)["saw"] == SAW


async def test_closed_pictures_never_reach_the_reader(small, eye):
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        await rt.pictures.report(shown("strangerpic01", key="x/none"))
        assert (await settled(rt))["state"] == "no"
        assert not (await rt.tools.call("look_picture", {"question": "제목", "exact": True}))["ok"] and not eye.asked


async def test_reader_closes_with_the_talk(small):
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        await rt.stop()
        assert rt.engine.eye.client.is_closed()


def test_a_test_engine_keeps_the_reader_on_this_mac(cfg):
    """시험용 음성 서버를 쓰는 앞단은 그림도 바깥으로 보내지 않는다."""
    assert pictureeye.client_for(cfg, "k").base_url.host == "api.openai.com"
    cfg.openai_realtime_url = "ws://127.0.0.1:4321"
    assert str(pictureeye.client_for(cfg, "k").base_url) == "http://127.0.0.1:4321/v1/"
    cfg.openai_realtime_url = "wss://elsewhere.example"
    with pytest.raises(ValueError):
        pictureeye.client_for(cfg, "k")


async def test_secrets_in_a_picture_are_masked(small, eye):
    """시안에 적힌 메일 · 전화 · 키는 다른 도구처럼 가려서 대화 모델에 준다. 주문 번호와 숫자는 그대로다."""
    eye.say = "「hana@example.com」 「010-1234-5678」 「sk-ABCDEFGHIJKLMNOPQRSTUVWX」 「A-1041」 「1,208」 「14:32」"
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        await rt.pictures.report(shown(P1))
        await settled(rt)
        saw = (await rt.tools.call("look_picture", {"question": "다 읽어 줘", "exact": True}))["saw"]
        assert "hana" not in saw and "1234" not in saw and "sk-" not in saw and saw.count("가림]") == 3 and "「A-1041」 「1,208」 「14:32」" in saw


async def test_asking_for_a_mock_with_another_kind(small, state):
    """측정에서 mini 가 「휴지통 작업 시안」을 kind=request 로 불렀다 — 다른 종류가 떴거나 없으면 그렇다고 알리고, 시안이면 곧바로 다시 부르게 한다."""
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        t = asyncio.create_task(page(rt))
        try:
            r = await rt.tools.call("show_picture", {"key": KEY, "kind": "request"})
            assert not r["ok"] and "요청에 붙은 그림이 없어요. 대신 화면 시안 3장" in r["say"] and "kind 를 mock 으로 다시" in r["note"]
            assert rt.pictures.open is None and not [m for m in rt.out if m["type"] == "picture-show"]  # 다른 것을 몰래 띄우지 않는다
            of = rt.pictures.index.of
            groups = of(KEY)
            rt.pictures.index.of = lambda key: {**groups, "request": groups["mock"][1:2]}  # 요청에 붙은 그림도 있는 change
            r = await rt.tools.call("show_picture", {"key": KEY, "kind": "request"})
            assert r["ok"] and "요청에 붙은 그림이다" in r["note"] and "kind 를 mock 으로 다시" in r["note"]
            r = await rt.tools.call("show_picture", {"key": KEY, "kind": "mock"})
            assert r["ok"] and r["kind"] == "화면 시안" and "mock" not in r["note"]
            r = await rt.tools.call("show_picture", {"key": f"{KEY} 작업 시안", "kind": "mock"})  # 사람 말을 통째로 넣어도 그 작업을 찾는다
            assert r["ok"] and r["kind"] == "화면 시안" and r["key"] == KEY and r["say"].startswith("「")  # 줄여 찾았으면 어느 작업인지 말한다
            rt.pictures.index.of = of
        finally:
            t.cancel()
        find, rt.tools.board._find = rt.tools.board._find, lambda q: (None, {"ok": False, "ambiguous": q == "폴더", "summary": q})
        r = await rt.tools.call("show_picture", {"key": "폴더 작업 시안"})  # 여럿이면 고르지 않는다
        assert not r["ok"] and r["ambiguous"] and r["summary"] == "폴더"
        rt.tools.board._find = find
        r = await rt.tools.call("show_picture", {"key": "없는 작업 시안"})
        assert not r["ok"] and "빼고 이름만으로" in r["note"]
        r = await rt.tools.call("show_picture", {"key": "notes/login-fix"})  # 시안이 없는 change — 없다고 하고 되부르라 하지 않는다
        assert not r["ok"] and "화면 시안이 없어요" in r["say"] and "mock" not in r["note"]
        rt.pictures.open = {"id": "x", "key": "notes/login-fix", "kind": "request", "name": "가린 그림", "i": 0, "n": 1, "shut": True}
        r = await rt.tools.call("show_picture", {"kind": "mock"})  # 가린 그림에서 이어진 물음 — 어느 작업인지 알리지 않는다
        assert not r["ok"] and r["say"].startswith("이 작업에는 화면 시안이 없어요") and "key" not in r and "login" not in json.dumps(r)


@pytest.mark.parametrize("model", [MINI, BIG])
async def test_close_then_show_goes_on_in_the_same_turn(small, model):
    """측정에서 두 모델 모두 「그림 닫고, 시안 띄워 줘」에 닫기만 불렀다 — 닫은 결과를 받으면 말없이 이어서 띄울 수 있어야 한다."""
    small.openai_realtime_model = model

    def reply(m, rows):
        if m != model or not rows or "닫고" not in "".join(texts(rows)):
            return "네."
        n = len(results(rows))
        return [{"call": "show_picture", "args": {"move": "close"}}, {"call": "show_picture", "args": {"key": KEY}}, "띄웠어요."][min(n, 2)]

    async with EngineStub("ok") as stub:
        stub.reply = reply
        rt = await start(small, stub)
        t = asyncio.create_task(page(rt))
        try:
            await rt.pictures.report(shown(P2, 1))
            await settled(rt)
            await rt.user_says("그림 닫고, 주문 화면 시안 띄워 줘.")
            await until(lambda: len(results(stub.by_model[model])) == 2)
        finally:
            t.cancel()
        closed, opened = results(stub.by_model[model])
        assert closed["ok"] and "바로 그 도구를 부른다" in closed["note"]
        assert opened["ok"] and opened["seen"] and opened["key"] == KEY and rt.pictures.open["id"] == P1
        assert [m["op"] for m in rt.out if m["type"] == "picture-show"] == ["close", "open"]
