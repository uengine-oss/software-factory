"""띄운 그림을 함께 보기(change aicto-sees-open-picture).

2026-12-30 녹화의 꼴을 본으로 삼는다: 시안을 그림 보기로 띄우고 「내가 띄운 게 보이냐」고 물었는데 못 본다고 답했다.
가짜 엔진 · 가짜 Realtime 서버만 쓴다. 유료 호출 · 드라이브 호출 없음.
"""
import asyncio
import io
import json
import os
import time
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from PIL import Image

from engine_stub import EngineStub
from fixtures.board_fixture import augment
from fixtures.pictures_fixture import KEY, MOCKS, write_pictures
from voicefront import picfind, pictures
from voicefront.app import Front, create_app
from voicefront.dictation import DICTATION
from voicefront.front import VoiceRuntime
from voicefront.picfind import NoPicture, Pic, PictureIndex, PictureStore, Source, for_engine
from voicefront.prompts import FRONT_INSTRUCTIONS, NOTICE_MARK, PICTURE_MARK
from voicefront.realtime_engine import usage_row
from voicefront.said import SaidLog, row_extra, subject

P1, P2, P3 = (i for i, _ in MOCKS)
SCRIPT = {
    "내가 띄운 거 보여?": {"look": True},
    "시안 보여 줘": {"call": "show_picture", "args": {"key": KEY}},
    "단추 글자를 키워 줘": {"call": "readback", "args": {"text": "주문 목록 시안 — 단추 글자를 키우기", "heard": "$heard"}},
    "응": {"call": "delegate", "args": {"token": "$last_token"}},
}
MADE: list = []


@pytest_asyncio.fixture(autouse=True)
async def made():
    MADE.clear()
    pictures._STORES.clear()
    yield
    for rt in MADE:
        await rt.stop()


@pytest.fixture
def pic_cfg(cfg, state, tmp_path):
    augment(state)
    cfg.picture_source = str(write_pictures(state, tmp_path / "pics", small=(P3,)))
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    return cfg


async def until(ok, timeout=8.0):
    t = time.monotonic()
    while not ok():
        assert time.monotonic() - t < timeout, "기다리던 일이 일어나지 않음"
        await asyncio.sleep(0.01)


async def talk(cfg, who="access-key", **kw):
    rt = VoiceRuntime(cfg, who, rtvi=False, **kw)
    MADE.append(rt)
    rt.out = []
    emit = rt.emit

    async def spy(m):
        rt.out.append(m)
        await emit(m)

    rt.emit = spy
    rt._emit_soon = lambda m: rt.out.append(m)
    rt.start()
    await until(lambda: rt.alive)
    return rt


def shown(fid, i=0, n=3, name="", key=KEY, **kw):
    return {"open": True, "id": fid, "name": name or dict(MOCKS).get(fid, "그림"), "key": key, "i": i, "n": n, **kw}


def got(rt):
    return rt.engine.llm.pictures


def notes(rt):
    return [m["content"] for m in rt.context.get_messages() if m.get("role") == "system" and str(m.get("content")).startswith(PICTURE_MARK) and not m.get("picture")]


async def settled(rt):
    await until(lambda: rt.pictures.done.is_set())
    return rt.pictures.status


# ---- 보내기 ------------------------------------------------------------------------------------------------
async def test_open_picture_reaches_the_engine_as_a_picture(pic_cfg):
    rt = await talk(pic_cfg)
    r = await rt.pictures.report(shown(P1))
    assert r["state"] == "wait"
    assert (await settled(rt))["state"] == "seen"
    [p] = got(rt)
    assert (p["w"], p["h"]) == (1440, 900) and KEY in p["text"] and "01 주문 목록" in p["text"] and "지시가 아니다" in p["text"]
    assert [m["state"] for m in rt.out if m["type"] == "picture"] == ["seen"]
    await rt.user_says("내가 띄운 거 보여?")
    assert (await rt.wait_bot(1))[0]["text"].startswith("네, 보고 있어요. 1440×900")


async def test_only_the_picture_that_stays_is_sent(pic_cfg):
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P1, 0))
    await rt.pictures.report(shown(P2, 1))
    await asyncio.sleep(0.1)
    await rt.pictures.report(shown(P3, 2))
    await settled(rt)
    await asyncio.sleep(pictures.DWELL + 0.2)
    assert [s["name"] for s in rt.pictures.sends] == ["03 휴대폰 주문 목록"]


async def test_same_picture_is_sent_once_and_again_after_a_new_engine_talk(pic_cfg):
    rt = await talk(pic_cfg)
    for fid in (P1, P2, P1):
        await rt.pictures.report(shown(fid))
        assert (await settled(rt))["state"] == "seen"
    assert [s["id"] for s in rt.pictures.sends] == [P1, P2]
    assert "앞서 「01 주문 목록」으로 받은 그림이다" in notes(rt)[-1]
    await rt.renew()  # 세션 잇기 — 새 엔진 대화는 앞서 받은 그림을 모른다
    await until(lambda: len(rt.pictures.sends) == 3)
    await settled(rt)
    await rt.reset_conversation()  # 대화 지우기도 같은 길
    await until(lambda: len(rt.pictures.sends) == 4)
    assert [s["id"] for s in rt.pictures.sends] == [P1, P2, P1, P1]
    await asyncio.sleep(0.3)
    assert len(rt.pictures.sends) == 4


async def test_typed_words_wait_for_the_picture(pic_cfg, monkeypatch):
    """띄우자마자 물어도 그림이 먼저 간다 — 머무는 시간을 기다리지 않는다."""
    monkeypatch.setattr(pictures, "DWELL", 30)
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P1))
    await rt.user_says("내가 띄운 거 보여?")
    assert (await rt.wait_bot(1))[0]["text"].startswith("네, 보고 있어요")


async def test_speaking_sends_without_waiting(pic_cfg, monkeypatch):
    monkeypatch.setattr(pictures, "DWELL", 30)
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P1))
    rt._on_engine_event({"dir": "in", "type": "input_audio_buffer.speech_started"})
    assert (await settled(rt))["state"] == "seen"


async def test_slow_picture_is_not_claimed_as_seen(pic_cfg, monkeypatch):
    monkeypatch.setattr(pictures, "TURN_WAIT", 0.1)
    rt = await talk(pic_cfg)
    go = asyncio.Event()
    inner = rt.pictures.store.get

    async def slow(pic, far=True):
        await go.wait()
        return await inner(pic, far)

    monkeypatch.setattr(rt.pictures.store, "get", slow)
    await rt.pictures.report(shown(P1))
    await rt.user_says("내가 띄운 거 보여?")
    await until(lambda: any("아직 받는 중" in n for n in notes(rt)))
    assert "네, 보고" not in (await rt.wait_bot(1))[0]["text"] and not got(rt)
    go.set()
    assert (await settled(rt))["state"] == "seen" and len(got(rt)) == 1


async def test_closing_is_told_and_flipping_is_not(pic_cfg):
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P1))
    await settled(rt)
    await rt.pictures.report({"open": False})  # 넘기는 화면이 닫고 곧바로 다시 여는 때
    await rt.pictures.report(shown(P2, 1))
    await settled(rt)
    assert not any("닫았다" in n for n in notes(rt))
    await rt.pictures.report({"open": False})
    await until(lambda: any("닫았다" in n for n in notes(rt)))
    assert rt.pictures.status["state"] == "none" and rt.session.screen() is None or "pic" not in (rt.session.screen() or {})


async def test_late_report_does_not_undo_a_newer_one(pic_cfg):
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P2, 1, at=200))
    await rt.pictures.report(shown(P1, 0, at=100))
    assert rt.pictures.open["id"] == P2


# ---- 못 봄 -------------------------------------------------------------------------------------------------
async def test_refused_picture_is_told_to_both(pic_cfg):
    rt = await talk(pic_cfg)
    rt.engine.llm.picture_refuse = "invalid_image"
    await rt.pictures.report(shown(P1))
    st = await settled(rt)
    assert st["state"] == "no" and st["why"] == "refused" and st["text"]
    assert "받지 못했다" in notes(rt)[-1]
    await rt.user_says("내가 띄운 거 보여?")
    assert "못 봤어요" in (await rt.wait_bot(1))[0]["text"]


async def test_missing_original_and_small_copy(pic_cfg, tmp_path):
    os.unlink(tmp_path / "pics" / f"{P1}.png")
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P1))
    assert (await settled(rt))["why"] == "missing"
    await rt.pictures.report(shown(P3, 2))  # 시트의 작은 사본만 있음
    st = await settled(rt)
    assert st["state"] == "seen" and st["small"] and "작은 사본" in got(rt)[-1]["text"]


async def test_words_right_after_closing_know_it_is_closed(pic_cfg):
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P1))
    await settled(rt)
    await rt.pictures.report({"open": False})
    await rt.pictures.before_turn()  # 0.3초를 기다리지 않고 말함
    assert sum("닫았다" in n for n in notes(rt)) == 1


async def test_closed_pictures_never_leave(pic_cfg, state, tmp_path):
    """고객 비공개 저장소 · 비공개 물음 · 장부에 없는 그림은 원본을 찾지도 않는다."""
    repos = json.loads(pic_cfg.repos_file.read_text())
    for r in repos["repos"]:
        if r["short"] == "erp":
            r["customer_private"] = True
    pic_cfg.repos_file.write_text(json.dumps(repos))
    eff = json.loads((state / "effort.json").read_text())
    eff["changes"]["erp/milestone-report"] = {"mock": {"pics": [{"id": "secretpicture1", "name": "비공개"}]}}
    eff["changes"]["notes/login-fix"] = {"mock": {"ask": "A-9001-01", "pics": [{"id": "hiddenpicture1", "name": "가린 시안"}]}}
    (state / "effort.json").write_text(json.dumps(eff))
    asks = json.loads((state / "asks.json").read_text())
    asks.setdefault("items", {})["A-9001-01"] = {"id": "A-9001-01", "change": "notes/login-fix", "private": True, "body": ""}
    (state / "asks.json").write_text(json.dumps(asks))
    rt = await talk(pic_cfg)
    asked = []
    inner = rt.pictures.store.get

    async def spy(pic, far=True):
        asked.append(pic.id)
        return await inner(pic, far)

    rt.pictures.store.get = spy
    for fid, key, why in (("secretpicture1", "erp/milestone-report", "private"), ("hiddenpicture1", "notes/login-fix", "hidden"),
                          ("strangerpic01", KEY, "unknown"), ("strangerpic01", "", "unknown"), ("", KEY, "device")):
        await rt.pictures.report(shown(fid, key=key, name="x"))
        st = await settled(rt)
        assert (st["state"], st["why"]) == ("no", why)
        if fid:  # 이름 · 주소도 엔진과 접수 줄에 가지 않는다
            pic = rt.screenctx.current()["pic"]
            assert pic["name"] in ("비공개 그림", "확인되지 않은 그림") and "id" not in pic and "url" not in pic
            assert not any(w in n for n in notes(rt) for w in ("가린 시안", fid))
            assert not key or not any(key in n for n in notes(rt) if "그림 보기로" in n)
    # 사람이 연 가린 그림에서 「다음 장」 — 결과에도 작업 이름이 없다
    await rt.pictures.report(shown("secretpicture1", key="erp/milestone-report", name="x"))
    t = asyncio.create_task(rt.tools.call("show_picture", {"move": "next"}))
    await until(lambda: any(m["type"] == "picture-show" for m in rt.out))
    req = next(m["req"] for m in rt.out if m["type"] == "picture-show")
    await rt.pictures.report(shown("secretpicture1", 1, key="erp/milestone-report", name="x", req=req))
    r = await t
    assert r["ok"] and not r["seen"] and "erp/milestone-report" not in json.dumps(r, ensure_ascii=False), r
    assert not asked and not got(rt)


def test_unreadable_asks_close_everything(pic_cfg, state, repos_file):
    docs = lambda c: [{"doc": "design", "body": "https://drive.google.com/file/d/docpicture001/view"}]  # noqa: E731
    index = PictureIndex(state, repos_file, docs=docs)
    assert not index.find(P1, KEY).why and not index.find("docpicture001", KEY).why
    (state / "asks.json").write_text("{ 깨짐")
    assert index.find(P1, KEY).why == index.find("docpicture001", KEY).why == "unknown"


def test_last_seen_picture_survives_the_cut():
    log = SaidLog()
    for i in [*range(14), 0]:
        log.add(f"말 {i}", screen={"pic": {"name": f"그림 {i}", "id": f"p{i}", "change": f"x/c{i}"}})
    extra, _ = row_extra(log, float("-inf"), float("inf"))
    assert len(extra["pictures"]) == 12 and subject(extra, "x/card") == "x/c0"


async def test_outside_screen_sends_nothing(pic_cfg):
    rt = await talk(pic_cfg, who="ngrok:access-key", tools_kw={"local": False})
    await rt.pictures.report(shown(P1))
    assert (await settled(rt))["why"] == "remote" and not got(rt)
    assert (await rt.tools.call("show_picture", {"key": KEY}))["ok"] is False


async def test_dictation_passes_only_the_name(pic_cfg):
    rt = await talk(pic_cfg, mode=DICTATION)
    await rt.pictures.report(shown(P1))
    st = await settled(rt)
    assert st["why"] == "dictation" and not rt.pictures.sends and not notes(rt)
    assert rt.session.screen()["pic"]["name"] == "01 주문 목록"


async def test_engine_without_pictures(pic_cfg, monkeypatch):
    from voicefront.fake import FakeLLMService

    monkeypatch.delattr(FakeLLMService, "add_picture")
    rt = await talk(pic_cfg)
    await rt.pictures.report(shown(P1))
    assert (await settled(rt))["why"] == "engine"


def test_every_reason_has_words():
    for code, (screen, engine) in pictures.WHY.items():
        assert screen and engine and "null" not in screen, code
    assert PICTURE_MARK.startswith(NOTICE_MARK) and PICTURE_MARK in FRONT_INSTRUCTIONS and "show_picture" in FRONT_INSTRUCTIONS


# ---- 말로 띄우기 ---------------------------------------------------------------------------------------------
async def page(rt, refuse=False):
    """화면 흉내 — picture-show 를 받으면 그림을 열고 알린다."""
    seen, items = 0, []
    while True:
        for m in rt.out[seen:]:
            if m["type"] == "picture-show" and not refuse:
                if m["op"] == "open":
                    items = m["items"]
                if m["op"] == "close":
                    await rt.pictures.report({"open": False})
                else:
                    x = items[m["i"]]
                    await rt.pictures.report(shown(x["id"], m["i"], len(items), x["name"], req=m["req"]))
        seen = len(rt.out)
        await asyncio.sleep(0.01)


async def test_mock_is_shown_and_turned_by_the_tool(pic_cfg):
    rt = await talk(pic_cfg)
    t = asyncio.create_task(page(rt))
    try:
        r = await rt.tools.call("show_picture", {"key": KEY})
        assert r["ok"] and r["seen"] and (r["index"], r["total"], r["kind"]) == (1, 3, "화면 시안") and "01 주문 목록" in r["say"]
        r = await rt.tools.call("show_picture", {"move": "next"})
        assert r["seen"] and r["index"] == 2 and "주문 자세히" in r["say"]
        r = await rt.tools.call("show_picture", {"index": 3})
        assert r["seen"] and r["index"] == 3 and r["small"]
        r = await rt.tools.call("show_picture", {"move": "next"})
        assert not r["ok"] and "마지막" in r["say"] and len(got(rt)) == 3
        r = await rt.tools.call("show_picture", {"move": "close"})
        assert r["ok"]
        await until(lambda: rt.pictures.open is None)
        assert not (await rt.tools.call("show_picture", {"move": "next"}))["ok"]
    finally:
        t.cancel()


async def test_no_mock_is_said_and_nothing_else_is_shown(pic_cfg):
    """녹화의 꼴: 시안을 찾는데 구조 그림을 띄웠다."""
    rt = await talk(pic_cfg)
    r = await rt.tools.call("show_picture", {"key": "notes/login-fix"})
    assert not r["ok"] and "화면 시안이 없어요" in r["say"] and "대신하지 않는다" in r["note"]
    assert not [m for m in rt.out if m["type"] in ("picture-show", "doc", "plan")]
    assert not (await rt.tools.call("show_picture", {"key": "없는 이름"}))["ok"]


async def test_closed_screen_is_not_claimed(pic_cfg, monkeypatch):
    monkeypatch.setattr(pictures, "OPEN_SECS", 0.2)
    rt = await talk(pic_cfg)
    r = await rt.tools.call("show_picture", {"key": KEY})
    assert not r["ok"] and not r["seen"] and "띄우지 못했어요" in r["say"]


async def test_shown_but_not_seen_says_why(pic_cfg):
    rt = await talk(pic_cfg)
    rt.engine.llm.picture_refuse = "x"
    t = asyncio.create_task(page(rt))
    try:
        r = await rt.tools.call("show_picture", {"key": KEY})
    finally:
        t.cancel()
    assert r["ok"] and not r["seen"] and r["why"] and "보지 못했어요" in r["say"] and "짐작해" in r["note"]


# ---- 이야기한 것 남기기 ------------------------------------------------------------------------------------------
async def test_request_line_names_the_picture(pic_cfg, state):
    rt = await talk(pic_cfg)
    await rt.convctx.set({"key": "notes/login-fix", "title": "로그인", "stage": "구현 중"})  # 다른 카드를 고른 채
    await rt.pictures.report(shown(P1))
    await settled(rt)
    await rt.user_says("단추 글자를 키워 줘")
    await until(lambda: any(m["type"] == "readback" for m in rt.out))
    [card] = [m for m in rt.out if m["type"] == "readback"]
    assert [p["name"] for p in card["pictures"]] == ["01 주문 목록"]
    await rt.pictures.report(shown(P2, 1))  # 확인하기 전에 다른 그림으로 넘김 — 말한 때의 그림이 남는다
    await rt.user_says("응")
    await until(lambda: (state / "voice-inbox.jsonl").exists())
    row = json.loads((state / "voice-inbox.jsonl").read_text().splitlines()[-1])
    [p] = row["pictures"]
    assert (p["name"], p["change"], p["at"], p["of"], p["id"]) == ("01 주문 목록", KEY, 1, 3, P1) and P1 in p["url"]
    assert row["text"].startswith(f"[맥락 {KEY}] "), "줄 머리는 고른 카드가 아니라 보며 말한 그림의 change"
    assert row["said"][0]["pic"] == "01 주문 목록" and row["screen"]["change"] == KEY and "그림 보기" in row["screen"]["label"]


def test_line_head_follows_the_last_words():
    a, b = {"name": "가", "id": "1", "change": "x/a"}, {"name": "가", "id": "2", "change": "x/b"}  # 이름이 같아도 번호로 가린다
    assert subject({}, "x/card") == "x/card" and subject({}, "") == ""
    assert subject({"pictures": [a, b], "said": [{"picId": "2"}, {"picId": "1"}]}, "x/card") == "x/a"
    assert subject({"pictures": [a], "said": [{"picId": "1"}, {"text": "그림을 닫고 한 말"}]}, "x/card") == "x/card"
    assert subject({"pictures": [a], "said": [{"picId": "1"}, {"text": "그만둔 말", "dropped": True}]}, "x/card") == "x/a"
    assert subject({"pictures": [b], "said": [{"text": "말한 뒤 띄움"}]}, "x/card") == "x/card"
    assert subject({"pictures": [b]}, "x/card") == "x/b"  # 음성 입력처럼 마디가 없으면 떠 있는 그림
    assert subject({"pictures": [{"name": "모르는 그림", "change": ""}]}, "x/card") == "x/card"


def test_pictures_of_words():
    a, b = ({"pic": {"name": n, "id": n, "change": KEY}} for n in ("가", "나"))
    log = SaidLog(clock=iter(range(100)).__next__)
    log.rows.clear()
    for t, s in (("하나", None), ("둘", a), ("셋", a), ("넷", b)):
        log.add(t, screen=s)
    extra, _ = row_extra(log, float("-inf"), float("inf"), screen={"label": "x"})
    assert [p["name"] for p in extra["pictures"]] == ["가", "나"]
    log2 = SaidLog()
    log2.add("하나")
    assert [p["name"] for p in row_extra(log2, float("-inf"), float("inf"), screen=a)[0]["pictures"]] == ["가"]
    assert "pictures" not in row_extra(log2, float("-inf"), float("inf"))[0]


async def test_open_picture_names_the_change_over_the_picked_card(pic_cfg):
    rt = await talk(pic_cfg)
    rt.convctx.current = {"key": "notes/login-fix", "title": "x", "stage": "y"}
    assert rt.convctx.fill("change_detail", {})["key"] == "notes/login-fix"
    await rt.pictures.report(shown(P1))
    assert rt.convctx.fill("change_detail", {})["key"] == KEY
    assert rt.screenctx.current(picture=False) is None or "pic" not in rt.screenctx.current(picture=False)


# ---- 실제 엔진의 길(가짜 서버) ---------------------------------------------------------------------------------------
async def test_openai_item_is_an_image_and_waits_for_the_server(pic_cfg, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    async with EngineStub("ok") as stub:
        pic_cfg.engine, pic_cfg.openai_realtime_url = "openai-realtime", stub.url
        rt = await talk(pic_cfg)
        await until(lambda: "session.update" in stub.got)
        stub.adds = False
        monkeypatch.setattr(pictures, "CONFIRM_SECS", 0.3)
        await rt.pictures.report(shown(P1))
        st = await settled(rt)
        assert st["why"] == "refused"  # 서버가 답하지 않으면 본 것이 아니다
        stub.adds = True
        await rt.pictures.report(shown(P2, 1))
        assert (await settled(rt))["state"] == "seen"
        item = [r["item"] for r in stub.rows if r["type"] == "conversation.item.create" and r["item"]["role"] == "user"][-1]
        text, image = item["content"]
        assert text["type"] == "input_text" and PICTURE_MARK in text["text"]
        assert image["type"] == "input_image" and image["image_url"].startswith("data:image/jpeg;base64,") and image["detail"] == "high"
        assert "response.create" not in stub.got  # 그림을 넣는 것만으로 말하지 않는다
        stub.refuses, stub.how = "conversation.item.create", "refuse-one"
        await rt.pictures.report(shown(P3, 2))
        assert (await settled(rt))["why"] == "refused" and rt.alive
        assert not [m for m in rt.out if m["type"] == "engine-error"]


def test_picture_tokens_are_priced_apart():
    from voicefront.usage import COST

    row = usage_row({"input_tokens": 2100, "output_tokens": 10, "input_token_details": {
        "text_tokens": 500, "audio_tokens": 100, "image_tokens": 1500, "cached_tokens": 1000, "cached_tokens_details": {"text_tokens": 0, "audio_tokens": 0, "image_tokens": 1000}}})
    assert (row["in_text"], row["in_image"], row["in_cached_image"]) == (500, 1500, 1000)
    full = json.loads((Path(COST.__file__).parent / "prices.json").read_text())["realtime_per_1m_tokens"]["gpt-realtime-2.1"]
    parts = COST.response_cost({k: row.get(k, 0) for k in COST.KEYS}, full)
    assert parts["image_in"] == pytest.approx(500 * 5 / 1e6) and parts["image_cached_in"] == pytest.approx(1000 * 0.5 / 1e6)


# ---- 찾기 · 크기 ---------------------------------------------------------------------------------------------
async def test_local_original_first(tmp_path, monkeypatch):
    p = tmp_path / "a.png"
    Image.new("RGB", (40, 30), "red").save(p)
    st = os.stat(p)
    from changeboard import progress

    pic = Pic("localpicture1", "a", KEY, "mock", path=str(p), sig=list(progress._sig(str(p))))
    store = PictureStore("off")
    assert not (await store.get(pic)).small and st.st_size
    for size, at in (((400, 300), st.st_mtime), ((40, 30), st.st_mtime + 2)):  # 올린 뒤 바뀐 파일은 그 그림이 아니다 — 지문은 크기(바이트)와 고친 때(초)
        Image.new("RGB", size, "blue").save(p)
        os.utime(p, (at, at))
        with pytest.raises(NoPicture):
            await PictureStore("off").get(pic)


async def test_two_askers_fetch_once(monkeypatch):
    b = io.BytesIO()
    Image.new("RGB", (8, 8)).save(b, "PNG")
    calls = []

    async def far(fid, out):
        calls.append(fid)
        await asyncio.sleep(0.05)
        return b.getvalue(), "drive"

    monkeypatch.setattr(picfind, "fetch_far", far)
    store = PictureStore()
    pic = Pic("farpicture001", "a", KEY, "mock")
    await asyncio.gather(store.get(pic), store.get(pic))
    await store.get(pic)
    assert calls == ["farpicture001"]
    with pytest.raises(NoPicture):
        await store.get(Pic("farpicture002", "a", KEY, "mock"), far=False)


async def test_originals_leave_memory_after_a_while(tmp_path):
    folder, now = tmp_path / "p", [0.0]
    folder.mkdir()
    Image.new("RGB", (8, 8)).save(folder / "oldpicture001.png")
    store = PictureStore(str(folder), clock=lambda: now[0])
    pic = Pic("oldpicture001", "a", KEY, "mock")
    await store.get(pic)
    now[0] = picfind.KEEP_SECS + 1
    (folder / "oldpicture001.png").unlink()
    with pytest.raises(NoPicture):  # 때가 지난 것은 돌려주지 않고 다시 찾는다
        await store.get(pic)
    assert not store.kept


def png(w, h, mode="RGB"):
    b = io.BytesIO()
    Image.new(mode, (w, h)).save(b, "PNG")
    return Source(b.getvalue(), "image/png", False)


def test_size_for_the_engine():
    s = for_engine(png(1440, 900))
    assert (s.w, s.h, s.small) == (1440, 900, False)
    s = for_engine(png(2880, 1800))  # 두 배 해상도로 찍은 화면
    assert s.w * s.h <= picfind.MAX_AREA * 1.01 and not s.small
    s = for_engine(png(1280, 9000))  # 긴 화면 — 많이 줄어 작은 글자를 못 읽는다
    assert max(s.w, s.h) <= picfind.MAX_LONG and s.small
    assert for_engine(png(100, 50, "RGBA")).jpeg[:2] == b"\xff\xd8"
    with pytest.raises(NoPicture):
        for_engine(Source(b"<html>", "image/png", False))


def test_picture_written_in_a_document(state, repos_file):
    augment(state)
    docs = lambda c: [{"doc": "design", "body": "- 화면: https://drive.google.com/file/d/docpicture001/view 참고"}]
    index = PictureIndex(state, repos_file, docs=docs)
    assert index.find("docpicture001", KEY).kind == "doc" and index.find("docpicture002", KEY) is None and index.find("docpicture001") is None


# ---- 화면이 부르는 길 ------------------------------------------------------------------------------------------
def test_routes(pic_cfg):
    c = TestClient(create_app(Front(pic_cfg)), client=("127.0.0.1", 5000), base_url="http://127.0.0.1:7999")
    h = {"X-Voice-Key": "k-test"}
    assert c.post("/api/picture", json=shown(P1)).status_code == 401
    r = c.post("/api/picture", json=shown(P1), headers=h).json()
    assert r["state"] == "no" and r["why"] == "idle"  # 대화 전에는 본다고 하지 않는다
    assert c.post("/api/picture", json={"open": False}, headers=h).json()["state"] == "none"
    assert c.post("/api/picture", content=b"[1]", headers=h).status_code == 400
    r = c.get(f"/api/picture/file?id={P1}&key={KEY}", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.headers["cache-control"] == "no-store"
    assert c.get(f"/api/picture/file?id={P1}", headers=h | {"X-Forwarded-For": "8.8.8.8", "Host": "x.ngrok.app"}).status_code in (401, 403)
    assert c.get("/api/picture/file?id=strangerpic01", headers=h).json()["why"] == "unknown"
    assert c.get(f"/api/picture/file?id={P2}&far=0", headers=h).status_code == 404


def test_signed_in_outsider_gets_no_file(pic_cfg, monkeypatch):
    """누구인지 확인된 사람이라도 외부 입구(ngrok · 고정 주소)가 「외부」 표시를 붙인 요청이면 그림 원본을 주지 않는다."""
    front = Front(pic_cfg)
    monkeypatch.setattr(front, "identify", lambda request: "google:someone")
    app = create_app(front)

    async def gate(scope, receive, send):
        await app({**scope, "voice_remote": True} if scope["type"] == "http" else scope, receive, send)

    url = f"/api/picture/file?id={P1}&key={KEY}"
    inside, outside = (TestClient(x, client=("127.0.0.1", 5000), base_url="http://127.0.0.1:7999") for x in (app, gate))
    assert inside.get(url).status_code == 200
    r = outside.get(url)
    assert r.status_code == 403 and r.json() == {"ok": False, "why": "remote"}


# ---- 그 change 의 피드백으로 -------------------------------------------------------------------------------------
def test_picture_talk_becomes_feedback(state, repos_file):
    import subprocess
    import sys

    pic = {"name": "01 주문 목록", "change": "notes/login-fix", "kind": "화면 시안", "at": 1, "of": 3, "id": P1, "url": f"https://drive.google.com/file/d/{P1}/view"}
    base = {"at": "2026-12-30T15:20:00+09:00", "who": "me", "fp": "f", "heard": "x"}
    rows = [
        {**base, "id": "V-1230-01", "text": "주문 목록 시안 — 단추를 크게", "pictures": [pic], "said": [{"at": "15:19:58", "text": "단추를 크게", "pic": "01 주문 목록"}, {"at": "15:19:50", "text": "아니다", "dropped": True}]},
        {**base, "id": "V-1230-02", "text": "이게 뭐야", "kind": "question", "pictures": [pic]},
        {**base, "id": "V-1230-03", "text": "[글 그대로] 제목을 왼쪽으로", "kind": "question", "raw": True, "pictures": [pic]},
        {**base, "id": "V-1230-04", "text": "[맥락 notes/login-fix] notes/login-fix 01 주문 목록 — 둘 다 크게", "pictures": [{**pic, "id": P2, "name": "02 주문 자세히", "change": KEY, "url": f"https://drive.google.com/file/d/{P2}/view"}, pic],
         "said": [{"at": "15:19:40", "text": "이것도", "pic": "02 주문 자세히", "picId": P2}, {"at": "15:19:58", "text": "01 주문 목록도 둘 다 크게", "pic": "01 주문 목록", "picId": P1}]},
        {**base, "id": "V-1230-05", "text": "그림 없는 말"},
    ]
    (state / "voice-inbox.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

    def run(*a):
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "bin" / "review-feedback"), *a, "--state", str(state), "--repos", str(repos_file)], capture_output=True, text=True)
        return r.returncode, json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else r.stderr

    code, out = run("V-1230-01")
    assert code == 0, out
    body = Path(out["path"]).read_text(encoding="utf-8")
    assert out["key"] == "notes/login-fix" and "그림 「01 주문 목록」(화면 시안 1/3) · https://drive.google.com/file/d/" + P1 in body
    assert "받아쓴 말 15:19:58 (그림 「01 주문 목록」): 「단추를 크게」" in body and "아니다" not in body
    assert run("V-1230-02")[0] == 1 and run("V-1230-02", "--take")[0] == 1  # 실시간 대화의 물음은 피드백이 아니다
    assert run("V-1230-03")[0] == 1 and run("V-1230-03", "--take")[0] == 0
    assert run("V-1230-04")[0] == 1
    code, out = run("V-1230-04", "--change", KEY)
    body = Path(out["path"]).read_text(encoding="utf-8")  # 다른 작업의 change · 그림 이름 · 주소는 적지 않는다(비공개일 수 있다)
    assert out["key"] == KEY and f"[맥락 {KEY}] 다른 작업 다른 작업 — 둘 다 크게" in body and "그림 「02 주문 자세히」" in body and "다른 작업의 그림 1장" in body and "(다른 작업의 그림): 「다른 작업도 둘 다 크게」" in body
    assert "login-fix" not in body and "01 주문 목록" not in body and P1 not in body, body
    assert run("V-1230-05")[0] == 1


def test_unreadable_mock_ledger_hides_everything(pic_cfg, state):
    """시안 장부가 깨졌으면 비공개 물음의 시안을 가릴 수 없다 — 다른 곳에서 찾은 그림도 보내지 않는다."""
    (state / "effort.json").write_text("{깨짐", encoding="utf-8")
    ix = PictureIndex(state, pic_cfg.repos_file).fresh()
    assert ix.unsure == "unknown" and all(p.why for p in ix.by_id.values())
