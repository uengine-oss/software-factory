"""왼편에 띄운 것 위의 판서(marks.py · review.py) — 겹친 요소 · 가림 · 엔진에 알리기 · 묶음 · 다시 만든 녹화. 지어낸 장부와 가짜 엔진만."""
import asyncio
import base64
import io
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw

from engine_stub import EngineStub
from fixtures.pictures_fixture import KEY
from test_pictureeye import MINI, eye, images, small, start, texts  # noqa: F401
from test_pictures import P1, made, pic_cfg, talk, until  # noqa: F401
from test_review import needs_ffmpeg
from voicefront import dictation, marks, review
from voicefront.history import ConversationStore
from voicefront.said import subject

LOGIN = "notes/login-fix"
CARD = {"k": "card", "n": "로그인 화면 오류 고치기", "c": LOGIN, "id": "", "x": .1, "y": .1, "w": .3, "h": .3}
BTN = {"k": "button", "n": "검수", "c": LOGIN, "id": "", "x": .12, "y": .3, "w": .1, "h": .05}
OTHER = {"k": "card", "n": "휴대폰 칸반 다듬기", "c": "web/mobile-kanban", "id": "", "x": .6, "y": .1, "w": .3, "h": .3}
PIC = {"k": "pic", "n": "01 주문 목록", "c": KEY, "id": P1, "x": .1, "y": .6, "w": .3, "h": .3}


def ring(it, pad=.01, **kw):
    return {"tool": "circle", "color": "#ff3b30", "a": [it["x"] - pad, it["y"] - pad], "b": [it["x"] + it["w"] + pad, it["y"] + it["h"] + pad], "w": .005, **kw}


def arrow(x, y, **kw):
    return {"tool": "arrow", "color": "#0a84ff", "a": [x - .1, y + .1], "b": [x, y], "w": .005, **kw}


def pen(*pts):
    return {"tool": "pen", "color": "#ff3b30", "pts": [list(p) for p in pts], "w": .005}


def names(strokes, items):
    return [[it["n"] for it in row] for row in marks.hits(strokes, items)]


def jpg(color="white", size=(800, 500)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "JPEG", quality=95)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def ink(size=(800, 500), box=(100, 100, 200, 160)):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse(box, outline=(255, 59, 48, 255), width=6)
    b = io.BytesIO()
    im.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


async def stage(desk, strokes, items=(CARD, BTN, OTHER), target=None, who="access-key", **kw):
    t = target or {"kind": "board", "view": "보드"}
    m = desk.open_stage(t, who, **{k: kw.pop(k) for k in ("local", "change") if k in kw})
    await desk.set_still({"rid": m.rid, "mid": m.id, "jpg": jpg(), "target": t, "items": list(items), **kw}, who=who)
    if strokes:
        desk.set_ink(m.rid, m.id, strokes, ink(), who=who)
        await until(lambda: m.composite_rev == m.ink_rev)
    return m


def near(im, x, y, want, tol=14):
    got = im.convert("RGB").getpixel((round(x * im.width), round(y * im.height)))
    return all(abs(a - b) <= tol for a, b in zip(got, want))


GRAY = (142, 142, 147)


# ---- 무엇 위에 ----------------------------------------------------------------------------------------
def test_what_the_strokes_are_on():
    items = [CARD, BTN, OTHER, PIC]
    assert names([ring(CARD), ring(BTN, .005), arrow(.17, .32), arrow(.75, .2)], items) == [[CARD["n"]], ["검수"], ["검수"], [OTHER["n"]]]
    # 카드 둘을 두르면 둘 다 · 카드 안의 것은 따로 세지 않는다
    assert sorted(names([ring({"x": .1, "y": .1, "w": .8, "h": .3})], items)[0]) == sorted([CARD["n"], OTHER["n"]])
    # 펜으로 두른 것 = 동그라미, 그은 것 = 지나간 것
    loop = pen((.05, .05), (.45, .05), (.45, .45), (.05, .45), (.05, .06))
    assert names([loop, pen((.61, .2), (.7, .21), (.85, .2))], items) == [[CARD["n"]], [OTHER["n"]]]
    # 화살표 끝이 조금 빗나감 · 빈 곳 · 글자는 시작한 자리
    assert names([arrow(.61, .42), arrow(.5, .55), {"tool": "text", "color": "#ff3b30", "a": [.2, .7], "text": "여기"}], items) == [[OTHER["n"]], [], ["01 주문 목록"]]
    assert marks.name_of(BTN, items) == "카드 「로그인 화면 오류 고치기」의 단추 「검수」"


def test_place_and_section():
    head = [{"k": "head", "n": n, "c": "", "id": "", "x": .1, "y": y, "w": .3, "h": .04} for n, y in (("요청", .1), ("까닭", .5))]
    para = {"k": "text", "n": "연결이 끊기면", "c": "", "id": "", "x": .1, "y": .6, "w": .5, "h": .04}
    t = marks.clean_target({"kind": "doc", "change": LOGIN, "title": "로그인", "doc": "proposal", "section": "요청", "x": 1})
    assert marks.place({**t, "section": marks.section_of(t, head + [para], [[para]])}) == "카드 「로그인」 proposal 「까닭」"
    assert marks.section_of(t, head, [[]]) == "요청"
    assert marks.place(marks.clean_target({"kind": "picture", "title": "01 주문", "i": 1, "n": 3})) == "그림 「01 주문」 2/3"
    assert marks.place(marks.clean_target({"kind": "이상함", "view": "보드"})) == "보드"
    assert marks.changes_of({}, [[CARD], [BTN]]) == [LOGIN] and marks.changes_of({}, [[CARD], [OTHER]]) == [LOGIN, OTHER["c"]] and marks.changes_of({"change": KEY}, [[CARD]]) == [KEY]


def test_shapes_from_the_screen_are_checked():
    assert marks.clean_items([{"k": "card", "x": .9, "y": .9, "w": .5, "h": .5}, {"k": "script", "x": 0, "y": 0, "w": 1, "h": 1}, {"k": "card", "x": "a"}, 3]) == [
        {"k": "card", "n": "", "c": "", "id": "", "x": .9, "y": .9, "w": .1, "h": .1}]
    assert len(marks.clean_items([CARD] * 900)) == marks.MAX_ITEMS
    nan = float("nan")
    assert marks.clean_holes([{"id": P1, "x": nan, "y": 0, "w": 1, "h": 1, "v": {"x": 0, "y": 0, "w": 1, "h": 1}}, {"id": P1, "x": 0, "y": 0, "w": 1, "h": 1}]) == []
    [s] = review.clean_strokes([ring(CARD, t=[1.234, 2.5]), {"tool": "circle", "a": [0, 0], "b": [1, 1], "t": [3, 1]}])[:1]
    assert s["t"] == [1.23, 2.5]


def test_pictures_fill_only_what_was_visible():
    b = io.BytesIO()
    Image.new("RGB", (400, 200), (0, 0, 255)).save(b, "PNG")
    holes = [{"id": P1, "fit": "contain", "x": 0, "y": 0, "w": .5, "h": 1, "v": {"x": 0, "y": .4, "w": .5, "h": .6}}, {"id": "없음", "fit": "fill", "x": .5, "y": 0, "w": .5, "h": .5, "v": {"x": .5, "y": 0, "w": .5, "h": .5}}]
    im = marks.fill(Image.new("RGB", (400, 400), "white"), holes, {P1: b.getvalue()})
    assert near(im, .25, .5, (0, 0, 255)) and near(im, .25, .39, (255, 255, 255)) and near(im, .25, .9, (255, 255, 255)) and near(im, .75, .25, (200, 200, 204))


# ---- 엔진에 ---------------------------------------------------------------------------------------------
async def test_marks_go_with_the_words(pic_cfg):  # noqa: F811
    """그리기만 하면 보내지 않고, 말할 때 「무엇 위에」와 그림이 말보다 먼저 간다. 같은 판은 한 번만."""
    rt = await talk(pic_cfg)
    desk = rt.review.desk
    m = await stage(desk, [ring(CARD)])
    assert not rt.engine.llm.pictures and m.eye == ""
    await rt.user_says("여기 어때?")
    await until(lambda: rt.engine.llm.pictures and any("여기 어때?" in str(x.get("content")) for x in rt.context.get_messages()))
    [p] = rt.engine.llm.pictures
    assert p["text"].startswith(f"[검토 장면 {m.id} 그림 · {LOGIN} 보드") and "빨강 동그라미 → 카드 「로그인 화면 오류 고치기」" in p["text"] and (p["w"], p["h"]) == (800, 500)
    msgs = [str(x.get("content")) for x in rt.context.get_messages()]
    assert next(i for i, t in enumerate(msgs) if t.startswith("[검토 장면")) < next(i for i, t in enumerate(msgs) if "여기 어때?" in t)
    assert m.eye == "seen" and not await rt.review.tell(m)
    # 말하는 동안 더 그리면 이어서
    rt.review.speaking(True)
    desk.set_ink(m.rid, m.id, [ring(CARD), arrow(.75, .2)], ink(), who="access-key")
    await until(lambda: len(rt.engine.llm.pictures) == 2)
    assert "파랑 화살표 → 카드 「휴대폰 칸반 다듬기」" in rt.engine.llm.pictures[-1]["text"]
    rt.review.renewed()  # 새 엔진 대화 — 다시 보낸다
    assert await rt.review.tell(m)


async def test_private_things_are_covered(pic_cfg, repos_file):  # noqa: F811
    """비공개 저장소의 카드 · 그 제목이 적힌 줄 · 어느 작업의 것인지 모르는 요청은 엔진에 가는 그림에서 덮고 이름도 가린다."""
    repos = json.loads(repos_file.read_text())
    next(r for r in repos["repos"] if r["short"] == "web")["customer_private"] = True
    repos_file.write_text(json.dumps(repos, ensure_ascii=False))
    rt = await talk(pic_cfg)
    desk = rt.review.desk
    req = {"k": "card", "n": "새 요청", "c": "", "id": "", "x": .1, "y": .6, "w": .2, "h": .2}
    toast = {"n": "새 승인 요청 1건 — 휴대폰 칸반 다듬기", "x": .5, "y": .9, "w": .4, "h": .05}
    m = await stage(desk, [ring(OTHER), ring(CARD)], items=[CARD, OTHER, req], lines=[toast, {"n": "보드", "x": 0, "y": 0, "w": .05, "h": .05}])
    assert await rt.review.tell(m)
    [p] = rt.engine.llm.pictures
    assert "비공개 카드" in p["text"] and "칸반 다듬기" not in p["text"] and "로그인 화면" in p["text"] and m.eye == "veiled"
    im = marks.picture(m.dir, m.covers(True))
    assert near(im, .75, .3, GRAY) and near(im, .2, .75, GRAY) and near(im, .7, .92, GRAY) and near(im, .3, .3, (255, 255, 255))
    comp = Image.open(m.dir / "composite.png")  # 이 맥의 묶음 — 다른 비공개 작업의 것은 덮고, 모르는 것은 둔다
    assert near(comp, .75, .3, GRAY) and near(comp, .2, .75, (255, 255, 255))
    # 비공개 카드에만 표시 — 묶음에는 그 카드가 보이고 change 도 남지만, 엔진은 어느 작업인지 모른다
    m = await stage(desk, [ring(OTHER)], items=[CARD, OTHER])
    assert m.change == "web/mobile-kanban" and near(Image.open(m.dir / "composite.png"), .75, .3, (255, 255, 255))
    assert await rt.review.tell(m)
    assert "web" not in rt.engine.llm.pictures[-1]["text"] and near(marks.picture(m.dir, m.covers(True)), .75, .3, GRAY)
    notes = await rt.review.tool_notes({})
    assert "web" not in json.dumps(notes, ensure_ascii=False) and "칸반" not in json.dumps(notes, ensure_ascii=False)
    # 비공개 작업의 자세히 — 그림도 이름도 보내지 않는다
    m = await stage(desk, [ring(CARD)], items=[], target={"kind": "card", "change": "web/mobile-kanban", "title": "휴대폰 칸반 다듬기"})
    n = len(rt.engine.llm.pictures)
    assert not await rt.review.tell(m) and len(rt.engine.llm.pictures) == n and m.eye == "private"
    last = str(rt.context.get_messages()[-1]["content"])
    assert "비공개 작업의 화면" in last and "칸반" not in last and "받지 못했다" in last


@pytest.mark.parametrize("why,kw", [("unknown", {"cut": True}), ("remote", {"local": False})])
async def test_not_sent_when_it_cannot_be_judged_or_outside(pic_cfg, why, kw):  # noqa: F811
    rt = await talk(pic_cfg)
    m = await stage(rt.review.desk, [ring(CARD)], **kw)
    assert not await rt.review.tell(m) and m.eye == why and not rt.engine.llm.pictures
    assert ("로그인" in json.dumps(await rt.review.tool_notes({}), ensure_ascii=False)) == (why == "remote")
    assert ("로그인" in str(rt.context.get_messages()[-1]["content"])) == (why == "remote")


@pytest.mark.parametrize("closed", [False, True])
async def test_private_ask_leaves_only_its_number(pic_cfg, repos_file, closed):  # noqa: F811
    """카드 자세히에서 비공개 물음에 표시 — 그 change 의 기록에도 제목은 남기지 않는다. 저장소까지 막혀 있어도 같다."""
    if closed:
        repos = json.loads(repos_file.read_text())
        next(r for r in repos["repos"] if r["short"] == "notes")["customer_private"] = True
        repos_file.write_text(json.dumps(repos, ensure_ascii=False))
    f = pic_cfg.state_dir / "asks.json"
    asks = json.loads(f.read_text())
    asks.setdefault("items", {})["A-9001-01"] = {"id": "A-9001-01", "change": LOGIN, "private": True, "title": "열쇠가 새는 자리", "body": ""}
    f.write_text(json.dumps(asks, ensure_ascii=False))
    rt = await talk(pic_cfg)
    ask = {"k": "card", "n": "열쇠가 새는 자리", "c": LOGIN, "id": "A-9001-01", "x": .1, "y": .1, "w": .3, "h": .3}
    btn = {**BTN, "n": "답하기"}
    body = {**btn, "k": "text", "n": "열쇠 본문", "y": .2}
    m = await stage(rt.review.desk, [ring(ask), ring(btn), ring(body)], items=[ask, btn, body], target={"kind": "card", "change": LOGIN, "title": "로그인"})
    att = rt.review.desk.attachment([m.id], receipt="V-1230-08", who="access-key")
    assert "비공개 물음 A-9001-01" in att["moments"][0]["on"] and "열쇠" not in json.dumps(att, ensure_ascii=False), att
    # 문서가 보이는 자세히 — 바로 위 제목이 비공개 물음의 것이면 절로 적지 않는다
    head, word = {**btn, "k": "head", "n": "열쇠가 새는 자리", "y": .12}, {**btn, "k": "text", "n": "본문", "y": .25}
    for extra in ({}, {"section": "열쇠가 새는 자리"}):
        d = await stage(rt.review.desk, [ring(word)], items=[ask, head, word], target={"kind": "doc", "change": LOGIN, "title": "로그인", "doc": "design", **extra})
        row = rt.review.desk.attachment([d.id], receipt="V-1230-04", who="access-key")["moments"][0]
        assert "열쇠" not in json.dumps([row, rt.review.desk.head(rt.review.desk.bundles[d.rid], d, engine=True)], ensure_ascii=False), row
    att["moments"][0]["heard"] = "열쇠가 새는 자리 글을 짧게"
    pic_cfg.voice_inbox.write_text(json.dumps({"at": "2026-12-30T21:00:00+09:00", "text": "열쇠가 새는 자리 — 짧게", "id": "V-1230-08", "review": att}, ensure_ascii=False) + "\n")
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "bin" / "review-feedback"), "V-1230-08", "--state", str(pic_cfg.state_dir), "--repos", str(repos_file), "--dry-run"], capture_output=True, text=True)
    assert r.returncode == 0 and "비공개 물음 A-9001-01" in r.stderr and "열쇠" not in r.stderr, r.stderr


async def test_ask_cards_follow_the_change_they_belong_to(pic_cfg, repos_file):  # noqa: F811
    """「승인 요청」 화면의 물음 카드는 번호만 온다 — 비공개 작업에 걸린 물음은 비공개로 올리지 않았어도 덮는다."""
    repos = json.loads(repos_file.read_text())
    next(r for r in repos["repos"] if r["short"] == "web")["customer_private"] = True
    repos_file.write_text(json.dumps(repos, ensure_ascii=False))
    f = pic_cfg.state_dir / "asks.json"
    asks = json.loads(f.read_text())
    asks.setdefault("items", {}).update({"A-9001-01": {"id": "A-9001-01", "change": "web/mobile-kanban", "title": "납품 날짜를 정해 주세요", "body": ""},
                                         "A-9001-02": {"id": "A-9001-02", "change": LOGIN, "title": "단추 색을 정해 주세요", "body": ""},
                                         "A-9001-03": {"id": "A-9001-03", "change": "", "qa": "Q-9001-01", "title": "계약 금액을 정해 주세요", "body": ""},
                                         "A-9001-04": {"id": "A-9001-04", "change": "", "title": "어디에도 안 걸린 물음", "body": ""}})
    f.write_text(json.dumps(asks, ensure_ascii=False))
    (pic_cfg.state_dir / "qa.json").write_text(json.dumps({"items": {"Q-9001-01": {"id": "Q-9001-01", "change": "web/mobile-kanban"}}}))
    rt = await talk(pic_cfg)
    shut = {"k": "card", "n": "납품 날짜를 정해 주세요", "c": "", "id": "A-9001-01", "x": .1, "y": .1, "w": .3, "h": .3}
    word = {**BTN, "k": "text", "n": "다음 주 금요일", "c": "", "y": .2}
    free = {**shut, "n": "단추 색을 정해 주세요", "id": "A-9001-02", "x": .6}
    m = await stage(rt.review.desk, [ring(word), ring(free)], items=[shut, word, free], target={"kind": "board", "view": "승인 요청"})
    assert await rt.review.tell(m)
    im, text = marks.picture(m.dir, m.covers(True)), rt.engine.llm.pictures[-1]["text"]
    assert near(im, .3, .3, GRAY) and near(im, .8, .35, (255, 255, 255)) and "금요일" not in text and "단추 색" in text, text
    assert m.changes == ["web/mobile-kanban", LOGIN]
    # 질문을 거쳐 걸린 물음 · 어디에도 걸리지 않은 물음 · 막힌 물음의 제목이 뜬 줄
    via, lone = {**shut, "n": "계약 금액을 정해 주세요", "id": "A-9001-03"}, {**free, "n": "어디에도 안 걸린 물음", "id": "A-9001-04"}
    m = await stage(rt.review.desk, [ring(via), ring(lone)], items=[via, lone], lines=[{"n": "새 승인 요청 — 계약 금액을 정해 주세요", "x": .5, "y": .8, "w": .4, "h": .05}], target={"kind": "board", "view": "승인 요청"})
    im = marks.picture(m.dir, m.covers(True))
    assert near(im, .3, .3, GRAY) and near(im, .8, .3, GRAY) and near(im, .7, .82, GRAY) and m.changes == ["web/mobile-kanban"]


async def test_cut_titles_under_a_card(pic_cfg, repos_file):  # noqa: F811
    """카드 아래 줄에 뒤가 잘려 적힌 비공개 작업의 제목 — 엔진에는 덮고, 접수 줄에는 다른 작업의 것이라고 남는다."""
    repos = json.loads(repos_file.read_text())
    next(r for r in repos["repos"] if r["short"] == "web")["customer_private"] = True
    repos_file.write_text(json.dumps(repos, ensure_ascii=False))
    f = pic_cfg.state_dir / "asks.json"
    asks = json.loads(f.read_text())
    asks.setdefault("items", {}).update({"A-9001-01": {"id": "A-9001-01", "change": "web/mobile-kanban", "title": "납품 날짜를 언제로 할지 정해 주세요", "body": ""},
                                         "A-9001-02": {"id": "A-9001-02", "change": LOGIN, "private": True, "title": "열쇠가 새는 자리를 언제 막을지 정해 주세요", "body": ""}})
    f.write_text(json.dumps(asks, ensure_ascii=False))
    rt = await talk(pic_cfg)
    wait = {**BTN, "n": "대기 중 — 납품 날짜를 언제로 할지…의 결과를 기다림", "c": "", "y": .5}
    mine = {**BTN, "n": "답하기 — 열쇠가 새는 자리를 언제 막…", "c": "", "y": .7}
    m = await stage(rt.review.desk, [ring(wait), ring(mine)], items=[wait, mine], lines=[{**wait, "h": .02}, {**mine, "h": .02}, {**wait, "n": "기다림", "y": .52, "h": .02}])  # 두 줄로 접힘
    im = marks.picture(m.dir, m.covers(True))
    assert near(im, .17, .505, GRAY) and near(im, .17, .54, GRAY) and near(im, .17, .74, GRAY)
    told = json.dumps([await rt.review.tool_notes({}), rt.review.about(m)], ensure_ascii=False)
    assert "납품" not in told and "열쇠" not in told, told
    # 긴 문단 안에서 두 줄에 걸친 제목 — 걸친 두 줄만 덮는다
    para = ["이 일은 앞의 여러 일과 이어져 있고 납품", "날짜를 언제로 할지 정해 주세요 라는 물음을 먼저 풀어야", "다음으로 넘어간다"]
    p = await stage(rt.review.desk, [], items=[], lines=[{"n": t, "x": .1, "y": .1 + .1 * i, "w": .5, "h": .06} for i, t in enumerate(para)])
    im = marks.picture(p.dir, p.covers(True))
    assert near(im, .3, .13, GRAY) and near(im, .3, .23, GRAY) and near(im, .3, .33, (255, 255, 255))
    x = rt.review.desk.attachment([m.id], receipt="V-1230-03", who="access-key")["moments"][0]
    assert dict(zip(x["on"], x["onOf"]))[f"단추 「{wait['n'][:50]}」"] == "web/mobile-kanban" and "비공개 물음 A-9001-02" in x["on"] and "열쇠" not in json.dumps(x, ensure_ascii=False), x


async def test_closed_picture_shown_large_leaves_no_name(pic_cfg):  # noqa: F811
    """비공개 물음의 그림을 크게 띄워 표시 — 접수 줄에 이름도 파일 번호도 없다."""
    for name, v in (("effort.json", {"changes": {LOGIN: {"mock": {"ask": "A-9001-01", "pics": [{"id": "hiddenpicture1", "name": "가린 시안"}]}}}}),
                    ("asks.json", {"items": {"A-9001-01": {"id": "A-9001-01", "change": LOGIN, "private": True, "title": "새는 자리", "body": ""}}})):
        f = pic_cfg.state_dir / name
        d = json.loads(f.read_text())
        for k, x in v.items():
            d.setdefault(k, {}).update(x)
        f.write_text(json.dumps(d, ensure_ascii=False))
    rt = await talk(pic_cfg)
    pic = {"k": "pic", "n": "가린 시안", "c": LOGIN, "id": "hiddenpicture1", "x": 0, "y": 0, "w": 1, "h": 1}
    top = {"k": "text", "n": "가린 시안 · 1/2", "c": "", "id": "", "x": .2, "y": .0, "w": .4, "h": .04}
    m = await stage(rt.review.desk, [ring({**pic, "x": .3, "y": .3, "w": .2, "h": .2}), ring(top)], items=[{**pic, "y": .1, "h": .9}, top],
                    target={"kind": "picture", "change": LOGIN, "title": "가린 시안", "pic": "hiddenpicture1", "i": 0, "n": 2})
    assert not await rt.review.tell(m) and m.eye == "hidden"
    assert "가린 시안" not in json.dumps(await rt.review.tool_notes({}), ensure_ascii=False)
    x = rt.review.desk.attachment([m.id], receipt="V-1230-07", who="access-key")["moments"][0]
    assert x["at"] == "그림 「비공개 그림」 1/2" and x["on"] == ["비공개 그림"] and x["change"] == LOGIN, x
    assert "가린 시안" not in json.dumps(x, ensure_ascii=False) and "hiddenpicture1" not in json.dumps(x)
    # 카드 안의 가린 그림 — 옆에 적힌 그 이름에 표시해도
    m = await stage(rt.review.desk, [ring({**top, "y": .02})], items=[{**pic, "y": .1, "h": .3}, {**top, "y": .02}], target={"kind": "card", "change": LOGIN, "title": "로그인"})
    row = {**top, "n": "요청 그림 가린 시안 다른 그림", "y": .05, "h": .5, "w": 1, "x": 0}  # 그림 줄 전체를 두름 — 보이는 이름에는 확장자가 없다
    n = await stage(rt.review.desk, [ring(row)], items=[{**pic, "n": "가린 시안.png", "x": .1, "y": .1, "w": .2, "h": .3}, row],
                    lines=[{"n": "가린 시안", "x": .1, "y": .42, "w": .2, "h": .04}], target={"kind": "card", "change": LOGIN, "title": "로그인"})
    assert near(marks.picture(n.dir, n.covers(True)), .2, .44, GRAY)  # 그림 옆에 적힌 이름도 엔진에 가는 그림에서 덮는다
    y = rt.review.desk.attachment([n.id], receipt="V-1230-05", who="access-key")["moments"][0]
    assert y["on"] and "가린 시안" not in json.dumps([y, rt.review.desk.on_names(n, engine=True)], ensure_ascii=False), y
    x = rt.review.desk.attachment([m.id], receipt="V-1230-06", who="access-key")["moments"][0]
    assert x["on"] and "가린 시안" not in json.dumps([x, rt.review.desk.on_names(m, engine=True)], ensure_ascii=False), x


async def test_video_scene_goes_out_even_outside(pic_cfg, repos_file):  # noqa: F811
    """앞단이 직접 뜬 데모 영상의 장면은 밖에서 접속해도 보낸다 — 비공개 작업의 것은 보내지 않는다."""
    repos = json.loads(repos_file.read_text())
    next(r for r in repos["repos"] if r["short"] == "web")["customer_private"] = True
    repos_file.write_text(json.dumps(repos, ensure_ascii=False))
    rt = await talk(pic_cfg)
    rt.tools.local = False
    for key, why in ((LOGIN, ""), ("web/mobile-kanban", "private")):
        rt.review.desk.bundles["v"] = SimpleNamespace(key=key)
        assert rt.review.block(SimpleNamespace(kind="video", rid="v")) == why
    del rt.review.desk.bundles["v"]


async def test_weekly_briefing_scenes(pic_cfg):  # noqa: F811
    """주간 보고의 장면에 판서 — 공개 일이면 함께 보고, 특정 고객의 일이라 가려 둔 일이면 이름도 그림도 보내지 않는다."""
    rt = await talk(pic_cfg)
    row = {**CARD, "n": "로그인 화면이 덜 흔들려요"}
    at = {"kind": "brief", "change": KEY, "title": "그림 함께 보기", "view": "자세히"}
    m = await stage(rt.review.desk, [ring(row)], items=[row], target=at)
    assert await rt.review.tell(m) and "주간 보고 「그림 함께 보기」 자세히" in rt.engine.llm.pictures[-1]["text"] and m.changes == [KEY]
    n = len(rt.engine.llm.pictures)
    d = pic_cfg.state_dir / "briefing"
    d.mkdir(exist_ok=True)
    (d / "hushed.json").write_text(json.dumps([LOGIN]))
    m = await stage(rt.review.desk, [ring(row)], items=[row], target={**at, "change": LOGIN, "title": "로그인"})
    assert not await rt.review.tell(m) and m.eye == "private" and len(rt.engine.llm.pictures) == n
    m = await stage(rt.review.desk, [ring(row)], items=[row], target={"kind": "brief", "title": "지난 7일 보고"})  # 여러 일이 함께 뜬 장면 — 그 줄만 덮는다
    assert near(marks.picture(m.dir, m.covers(True)), .25, .3, GRAY) and m.change == LOGIN
    (d / "hushed.json").write_text("{깨짐")
    assert rt.review.desk.index.fresh().closed(KEY) == "private"  # 무엇을 가렸는지 모르면 모두 가린다


async def test_small_model_looks_with_the_reader(small, eye):  # noqa: F811
    """가상 직원 목소리 — 판서 그림도 대화 모델에 붙이지 않고, 물을 때 읽는 모델이 본다."""
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        m = await stage(rt.review.desk, [ring(CARD)])
        await rt.review.tell(m)
        await until(lambda: any(f"moment={m.id}" in t for t in texts(stub.by_model[MINI])))
        assert not images(stub.by_model[MINI]) and m.eye == "ask" and not eye.asked
        out = await rt.tools.call("look_picture", {"question": "동그라미 친 카드의 제목", "exact": True})
        assert out["ok"] and "카드 「로그인 화면 오류 고치기」" in eye.asked[0]["input"][0]["content"][1]["text"]
        rt.review.desk.close_moment(m.rid, m.id)
        assert (await rt.tools.call("look_picture", {"question": "제목", "exact": True, "moment": m.id}))["ok"]
        notes = await rt.review.tool_notes({})
        assert notes["pictures_sent"] == 0 and notes["moments"][0]["ink"][0]["on"] == ["카드 「로그인 화면 오류 고치기」"]


# ---- 묶음 -------------------------------------------------------------------------------------------------
async def look(rt, body, question="이 화면에 무엇이 보이는지"):
    """물음 → 화면에 청함 → 화면이 찍어 보냄(web/marks.js peek) → 결과."""
    n = sum(m["type"] == "screen-look" for m in rt.out)
    job = asyncio.create_task(rt.tools.call("look_picture", {"question": question, "exact": False}))
    await until(lambda: sum(m["type"] == "screen-look" for m in rt.out) > n)
    req = [m["req"] for m in rt.out if m["type"] == "screen-look"][-1]
    assert not rt.pictures.screen_taken("남의것", body) and rt.pictures.screen_taken(req, body)
    return await job


async def test_asks_about_the_screen_without_marks(small, eye, repos_file):  # noqa: F811
    """「이 내용 보이세요?」 — 크게 띄운 그림도 판서도 없으면 지금 화면을 한 번 본다. 비공개 카드는 덮고, 묶음에는 남기지 않는다."""
    repos = json.loads(repos_file.read_text())
    next(r for r in repos["repos"] if r["short"] == "web")["customer_private"] = True
    repos_file.write_text(json.dumps(repos, ensure_ascii=False))
    async with EngineStub("ok") as stub:
        rt = await start(small, stub)
        t = {"kind": "card", "change": KEY, "title": "목록"}
        out = await look(rt, {"jpg": jpg(), "target": t, "items": [CARD, OTHER], "lines": []})
        assert out["ok"] and out["saw"] and KEY in out["picture"] and "회색" in out["note"] and "change_detail" in out["note"]
        im = Image.open(io.BytesIO(base64.b64decode(eye.asked[0]["input"][0]["content"][0]["image_url"].split(",", 1)[1])))
        assert near(im, OTHER["x"] + OTHER["w"] / 2, OTHER["y"] + OTHER["h"] / 2, GRAY) and near(im, CARD["x"] + CARD["w"] / 2, CARD["y"] + CARD["h"] / 2, (255, 255, 255))
        assert not images(stub.by_model[MINI]) and not rt.review.desk.moments and not list(rt.review.desk.root.glob("*"))
        for body, why in (({"jpg": jpg(), "target": t, "items": [], "cut": True}, "공개해도 되는지"), ({"jpg": jpg(), "target": {"kind": "card", "change": "web/mobile-kanban"}, "items": []}, ""), ({"none": True}, "띄워 둔 것이 없"), ({"video": True}, "영상"), ({"jpg": "x"}, "")):
            got = await look(rt, body)
            assert not got["ok"] and why in got["say"] and "web" not in str(got)
        assert len(eye.asked) == 1
        rt.screenctx.current = lambda picture=True: {"change": KEY, "label": KEY}  # 휴대폰의 대화 탭 — 보던 작업은 앎
        got = await look(rt, {"none": True})
        assert not got["ok"] and "가려져" in got["say"] and "change_detail" in got["note"] and len(eye.asked) == 1
        del rt.screenctx.current
        rt.tools.local = False
        got = await rt.tools.call("look_picture", {"question": "보여?", "exact": False})
        assert not got["ok"] and "밖에서" in got["say"] and "change_detail" in got["note"] and len(eye.asked) == 1


async def test_several_places_are_one_bundle(pic_cfg):  # noqa: F811
    rt = await talk(pic_cfg)
    desk = rt.review.desk
    a = await stage(desk, [ring(CARD)])
    b = await stage(desk, [ring(PIC)], items=[PIC], target={"kind": "card", "change": KEY, "title": "음성", "doc": "결과"})
    empty = await stage(desk, [])
    assert not a.open and b.id in desk.moments
    d = empty.dir
    desk.close_moment(empty.rid, empty.id)
    assert empty.id not in desk.moments and not d.exists()  # 그리지도 말하지도 않은 장면은 남기지 않는다
    assert [m.id for m in desk.targets(None, "access-key")] == [a.id, b.id] == desk.pending("access-key") and desk.pending("다른 사람") == []
    c = await stage(desk, [ring(CARD)])
    att = desk.attachment([a.id, b.id, c.id], receipt="V-1", who="access-key")
    assert att["changes"] == [LOGIN, KEY] and att["change"] == LOGIN and att["video"] == ""
    x = att["moments"][1]
    assert (x["kind"], x["at"], x["link"], x["change"], x["on"]) == ("stage", "카드 「음성」 결과", "", KEY, ["그림 「01 주문 목록」"]) and Path(x["composite"]).exists()
    assert not c.open and rt.out[-1]["type"] == "review-moment"  # 넘기면 화면의 판서가 걷힌다
    assert any(e.get("mid") == c.id and e.get("closed") and e.get("receipts") == ["V-1"] for e in rt.out) or c.receipts == ["V-1"]
    assert desk.pending("access-key") == []
    saved = json.loads((desk.bundles[a.rid].dir / "bundle.json").read_text())
    assert saved["kind"] == "stage" and [m["id"] for m in saved["moments"]] == [a.id, b.id, c.id]


async def test_two_works_in_one_scene(pic_cfg, repos_file, tmp_path):  # noqa: F811
    """판서를 끝내지 않고 두 작업의 카드에 표시 — 둘 다 남고, 한쪽의 기록에 다른 쪽(비공개일 수 있다)의 이름을 적지 않는다."""
    repos = json.loads(repos_file.read_text())
    next(r for r in repos["repos"] if r["short"] == "web")["customer_private"] = True
    repos_file.write_text(json.dumps(repos, ensure_ascii=False))
    rt = await talk(pic_cfg)
    desk = rt.review.desk
    req = {"k": "card", "n": "새 요청", "c": "", "id": "", "x": .1, "y": .6, "w": .2, "h": .2}
    m = await stage(desk, [ring(CARD), ring(OTHER), ring(req)], items=[CARD, OTHER, req])
    assert m.change == "" and m.changes == [LOGIN, "web/mobile-kanban"]
    att = desk.attachment([m.id], receipt="V-1230-09", who="access-key")
    x = att["moments"][0]
    assert att["change"] == LOGIN and att["changes"] == x["changes"] == m.changes and x["onOf"] == [LOGIN, "web/mobile-kanban", "?"]
    # 줄 머리는 고른 카드 · 띄운 그림보다 표시한 곳을 따른다
    shown = [{"name": "시안", "change": KEY, "id": "p1"}]
    assert subject({"review": att, "pictures": shown}, KEY) == LOGIN and subject({"pictures": shown}, LOGIN) == KEY and subject({"review": {"change": ""}}, KEY) == KEY
    pic_cfg.voice_inbox.write_text(json.dumps({"at": "2026-12-30T21:00:00+09:00", "text": f"[맥락 {LOGIN}] {LOGIN} 로그인 화면 오류 고치기 — 두 곳 고치기. web/mobile-kanban 휴대폰 칸반 다듬기 — 줄이기", "id": "V-1230-09", "review": att}, ensure_ascii=False) + "\n")
    cli = [sys.executable, str(Path(__file__).resolve().parents[1] / "bin" / "review-feedback"), "V-1230-09", "--state", str(pic_cfg.state_dir), "--repos", str(repos_file), "--dry-run"]
    run = lambda *a: subprocess.run(cli + list(a), capture_output=True, text=True)  # noqa: E731
    assert "여러 change" in run().stderr
    one, two = run("--change", LOGIN).stderr, run("--change", "web/mobile-kanban").stderr
    assert "표시한 것: 카드 「로그인 화면 오류 고치기」, 다른 작업의 카드" in one and "칸반" not in one and "web" not in one and "새 요청" not in one, one
    assert "휴대폰 칸반 다듬기" in two and "로그인" not in two and LOGIN not in two and "[맥락 web/mobile-kanban] 다른 작업 다른 작업 — 두 곳 고치기. web/mobile-kanban 휴대폰 칸반 다듬기 — 줄이기" in two, two
    # 비공개 작업에만 표시하고 다른 작업의 그림을 띄워 말한 줄 — 고르게 하고, 그림 쪽 기록에 표시한 쪽을 적지 않는다
    mark = {**x, "change": "web/mobile-kanban", "changes": None, "on": x["on"][1:2], "onOf": x["onOf"][1:2], "at": "보드 칸반", "heard": "휴대폰 칸반 다듬기를 줄여"}
    mark.update(on=mark["on"] + ["단추 「줄이고」"], onOf=mark["onOf"] + ["web/mobile-kanban"])  # 단추 이름은 흔한 낱말 — 글에서 바꾸지 않는다
    row = {"at": "2026-12-30T21:00:00+09:00", "text": "[맥락 web/mobile-kanban] 휴대폰 칸반 다듬기 줄이고 시안 단추 크게", "id": "V-1230-09",
           "review": {"bundle": att["bundle"], "change": "web/mobile-kanban", "moments": [mark]}, "pictures": [{"name": "로그인 시안", "change": LOGIN, "kind": "화면 시안", "at": 1, "of": 1}],
           "said": [{"at": "20:59:50", "text": "시안 단추 크게", "pic": "로그인 시안"}]}
    pic_cfg.voice_inbox.write_text(json.dumps(row, ensure_ascii=False) + "\n")
    assert "여러 change" in run().stderr
    one, two = run("--change", LOGIN).stderr, run("--change", "web/mobile-kanban").stderr
    assert "그림 「로그인 시안」" in one and "칸반" not in one and "web" not in one and "장면" not in one and "다른 작업 줄이고" in one and "받아쓴 말 20:59:50 (그림 「로그인 시안」): 「시안 단추 크게」" in one, one
    assert "휴대폰 칸반 다듬기를 줄여" in two and "로그인 시안" not in two and LOGIN not in two, two


@pytest.mark.parametrize("ffmpeg", [pytest.param(True, marks=needs_ffmpeg), False])
async def test_dictation_hands_the_marks_over(pic_cfg, ffmpeg):  # noqa: F811
    """음성 입력 — 엔진 없이 원문과 함께. 녹음은 말한 때에 맞춰 놓인다. ffmpeg 가 없으면 녹화만 빠지고 나머지는 그대로 넘어간다."""
    class Front:
        cfg, runtime, history = pic_cfg, None, ConversationStore(pic_cfg.voice_dir)

    desk = review.desk_for(pic_cfg)
    if not ffmpeg:
        desk.frames.ffmpeg = None
    m = await stage(desk, [ring(CARD, t=[.2, .6])])
    m.opened -= 3.0
    desk.on_recording(np.full(16000, .2, dtype="float32"), m.opened + 1.5, "다른 사람")
    assert not m.voice
    desk.on_recording(np.full(16000, .2, dtype="float32"), m.opened + 1.5, "access-key")
    assert abs(m.voice_secs - 2.5) < .05 and not any(m.voice[:32000]) and any(m.voice[-32000:])
    out = await dictation.raw_handoff(Front, "access-key", "이 제목을 짧게", "이 제목을 짧게", "voice", "s1")
    row = json.loads(pic_cfg.voice_inbox.read_text().splitlines()[-1])
    assert out["reviewed"] == [m.id] and out["context"] == LOGIN and row["text"].startswith(f"[맥락 {LOGIN}]") and row["raw"]
    assert row["review"]["moments"][0]["heard"] == "이 제목을 짧게" and not m.open and m.receipts == [row["id"]]
    await until(lambda: m.clip in ("ok", "failed"), 30)
    assert m.clip == ("ok" if ffmpeg else "failed") and (m.dir / "clip.mp4").exists() == ffmpeg


async def test_recording_shows_strokes_when_they_were_drawn(tmp_path):
    desk = review.ReviewDesk(tmp_path)
    m = await stage(desk, [ring(CARD, t=[1.0, 2.0]), arrow(.75, .2, t=[3.0, 3.5])])
    im = Image.new("RGBA", (800, 500), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((72, 45, 328, 205), outline=(255, 0, 0, 255), width=5)
    d.line((520, 150, 600, 100), fill=(0, 0, 255, 255), width=5)
    im.save(m.dir / "ink.png")
    total = marks.secs_of(m.strokes, 0)
    shots = [Image.open(io.BytesIO(x)).convert("RGB") for x in marks.frames(m.dir, [], m.strokes, total)]
    assert total == 5.0 and len(shots) == 5 * marks.FPS
    red = lambda im: near(im, .25, .095, (255, 0, 0), 90)  # 동그라미의 맨 위(그리기 시작한 곳)  # noqa: E731
    low = lambda im: near(im, .25, .405, (255, 0, 0), 90)  # 맨 아래(반쯤 그렸을 때)  # noqa: E731
    blue = lambda im: near(im, .7, .25, (0, 0, 255), 90)  # noqa: E731
    at = lambda s: shots[int(s * marks.FPS)]  # noqa: E731
    assert not red(at(.5)) and red(at(1.3)) and not low(at(1.3)) and low(at(2.1)) and not blue(at(2.5)) and blue(at(3.6))


def test_feedback_takes_the_marks_of_the_chosen_change(state, repos_file, tmp_path):
    mk = lambda i, key, at, on: {"id": i, "t": 0, "kind": "stage", "at": at, "link": "", "change": key, "on": on, "heard": "더 짧게", "composite": str(tmp_path / i / "composite.png"), "clip": str(tmp_path / i / "clip.mp4")}  # noqa: E731
    row = {"at": "2026-12-30T21:00:00+09:00", "who": "me", "text": "[글 그대로] 더 짧게", "id": "V-1230-01", "kind": "question", "raw": True, "fp": "f",
           "review": {"bundle": str(tmp_path), "change": LOGIN, "changes": [LOGIN, KEY], "video": "", "label": "화면 판서", "moments": [mk("M1", LOGIN, "보드", ["카드 「로그인」"]), mk("M2", KEY, "카드 「음성」 결과", ["그림 「01 주문 목록」"])]}}
    (state / "voice-inbox.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n")
    drive = json.dumps({"files": [{"path": str(tmp_path / "M2" / "clip.mp4"), "url": "https://drive.google.com/file/d/CCC/view"}]})
    cli = [sys.executable, str(Path(__file__).resolve().parents[1] / "bin" / "review-feedback"), "V-1230-01", "--state", str(state), "--repos", str(repos_file), "--drive", drive, "--dry-run"]
    run = lambda *a: subprocess.run(cli + list(a), capture_output=True, text=True)  # noqa: E731
    assert "--take" in run().stderr and "띄운 그림이 여러 change" in run("--take").stderr
    r = run("--take", "--change", KEY)
    assert r.returncode == 0, r.stderr
    assert "장면 M2 카드 「음성」 결과 · 표시한 것: 그림 「01 주문 목록」 · 받아쓴 말: 「더 짧게」" in r.stderr and "녹화: https://drive.google.com/file/d/CCC/view" in r.stderr
    assert "장면 M1" not in r.stderr and str(tmp_path) not in r.stderr and json.loads(r.stdout.splitlines()[-1])["key"] == KEY
