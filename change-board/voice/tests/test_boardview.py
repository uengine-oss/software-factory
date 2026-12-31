"""보드 보기(V-1219-12) — 장부 데이터를 무대에 직접 그리기: 보기 약속 · 보기 데이터 · 읽기 API · 엔진 도구 show_board ·
설명 계획(보드 요소 id) · say --board · 대화 기록.

- 합성 장부(fixtures/state) 사본 + board_fixture(지어낸 change · 처리 현황 · 요청)만 쓴다. 진짜 <상태 폴더> 는 건드리지 않는다.
- 엔진은 fake(대본 = 시험이 정한 모델의 판단). 정규식 · 낱말 규칙으로 보기를 고르지 않는다 — 대본이 show_board(view, filter)를 부른다.
"""
import asyncio
import json
import os
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from fixtures.board_fixture import augment
from voicefront import boardspec as bs
from voicefront.app import Front, create_app, create_say_app
from voicefront.board import Board
from voicefront.boardview import BoardViews, check_say_steps, engine_elements
from voicefront.diagram import check_focus, validate_steps
from voicefront.history import ConversationLog, ConversationStore, resume_summary
from voicefront.prompts import FRONT_INSTRUCTIONS, spoken_of
from voicefront.sayq import FileSayQueue, make_item
from voicefront.tools import TOOL_SPECS, FactoryTools, Session
from voicefront.inbox import VoiceInbox

SAY = Path(__file__).resolve().parents[1] / "bin" / "say"


@pytest.fixture
def bstate(state):
    return augment(state)


@pytest.fixture
def views(bstate, now, repos_file):
    return BoardViews(Board(bstate, now=now, repos_file=repos_file))


# ---- 약속(boardspec) ------------------------------------------------------------------
def test_spec_check_and_src_round_trip():
    spec, notes = bs.check("kanban", {"stage": "검수대기, 병합 실패", "repo": "notes", "nope": 1, "unit": "day"})
    assert spec == {"view": "kanban", "filter": {"stage": ["검수 대기", "병합 실패"], "repo": "notes"}}  # 띄어쓰기 무시 · 모르는 칸은 뺌
    assert any("nope" in n for n in notes) and any("unit" in n for n in notes)
    src = bs.board_src(spec["view"], spec["filter"])
    assert src == 'board:{"filter":{"repo":"notes","stage":["검수 대기","병합 실패"]},"view":"kanban"}'  # 키 정렬 · 한글 그대로(화면 boardSrc 와 같은 글)
    assert bs.parse_src(src) == spec and bs.is_board_src(src) and not bs.is_board_src("flowchart LR")
    assert bs.check("throughput", {"scope": "this_week", "unit": "week"})[0]["filter"] == {"scope": "this_week", "unit": "day"}
    assert bs.check("list", {"type": "문서·영상"})[0]["filter"] == {"type": "문서 · 영상"}
    with pytest.raises(ValueError):
        bs.check("dashboard")
    with pytest.raises(ValueError):
        bs.check("detail", {})  # key 필요
    with pytest.raises(ValueError):
        bs.parse_src("board:{not json")


def test_focus_ids_checked_against_board_outline():
    ol = bs.board_outline(["col:검수 대기", "card:notes/login-fix", "bar:2026-12-17"], "kanban")
    assert check_focus(ol, ["col:검수 대기", "card:notes/x", "bar:2026-12-17"]) == (["col:검수 대기", "bar:2026-12-17"], ["card:notes/x"])
    steps, notes = validate_steps([{"say": "검수 대기 칸이에요", "focus": ["col:검수 대기", "card:nope/x"]}], ol)
    assert steps == [{"say": "검수 대기 칸이에요", "focus": ["col:검수 대기"]}] and any("보드에 없는 요소 card:nope/x" in n for n in notes)


# ---- 보기 데이터 ------------------------------------------------------------------------
def test_kanban_columns_cards_and_ids(views):
    b = views.build("kanban")
    assert b["ok"] and b["view"] == "kanban" and b["src"].startswith("board:")
    cols = {c["stage"]: c for c in b["data"]["columns"]}
    assert list(cols)[:9] == list(bs.STAGES[:9])  # 열린 칸 아홉(흐름 순서 · v1.41 판단 보류) — 끝난 칸은 숨기고 수만
    assert "종료" not in cols and b["data"]["hidden"] == {"종료": 4, "버림": 1}
    review = {cd["key"]: cd for cd in cols["검수 대기"]["cards"]}
    assert set(review) == {"shop/form-autosave", "board/stats-weekly-chart", "notes/login-fix"}
    fa = review["shop/form-autosave"]
    assert fa["type"] == "결함 수정" and fa["pr"] == {"n": 88, "state": "OPEN", "draft": False, "ci": "SUCCESS", "conflict": False}
    assert fa["tasks"] == [6, 6] and fa["videos"] == 2 and fa["blocked"] == []
    fails = {cd["key"]: cd["blocked"] for cd in cols["병합 실패"]["cards"]}
    assert fails == {"web/kanban-drag-fix": ["충돌"], "notes/calendar-sync": ["CI 실패"]}
    impl = {cd["key"]: cd["blocked"] for cd in cols["구현 중"]["cards"]}
    assert "notes/onboarding-tour" not in impl and impl["shop/approval-reject-reason"] == ["거절 · spec"]
    held = {cd["key"]: cd["blocked"] for cd in cols["판단 보류"]["cards"]}
    assert held == {"notes/folder-trash": [], "notes/onboarding-tour": []}  # 미룬 검수 대기 · 멈춘 구현 중
    assert "col:검수 대기" in b["ids"] and "card:shop/form-autosave" in b["ids"]
    assert "검수 대기 3 · 판단 보류 2" in b["summary"] and "막힌 카드 3장" in b["summary"]  # 거절 · 충돌 · CI 실패 — 판단 보류는 세지 않음
    els = engine_elements(b)
    assert "col:검수 대기=검수 대기 3건" in els and any(e.startswith("card:web/kanban-drag-fix=") for e in els)
    # 비밀 · 경로가 나가지 않음
    blob = json.dumps(b, ensure_ascii=False)
    assert "/tmp/wt" not in blob and "worktree" not in blob and "feat/" not in blob


def test_held_card_is_its_own_column(bstate, now, repos_file):
    """(v1.41) PO 가 미룬 검수 대기 · 멈춘 구현 중은 「판단 보류」 칸 — 막힌 카드로 세지 않는다. 보류가 없으면 제 칸으로, 다른 단계의 보류는 제 칸에."""
    keys = lambda b: {c["stage"]: [cd["key"] for cd in c["cards"]] for c in b["data"]["columns"]}  # noqa: E731
    views = BoardViews(Board(bstate, now=now, repos_file=repos_file))
    cols = keys(views.build("kanban"))
    assert sorted(cols["판단 보류"]) == ["notes/folder-trash", "notes/onboarding-tour"] and "notes/onboarding-tour" not in cols["구현 중"]
    assert list(keys(views.build("kanban", {"stage": ["판단보류"]}))) == ["판단 보류"]
    p = bstate / "snapshot.json"
    snap = json.loads(p.read_text())
    by = {c["key"]: c for c in snap["changes"]}
    by["notes/folder-trash"]["hold"] = by["notes/onboarding-tour"]["hold"] = None
    by["notes/calendar-sync"]["hold"] = {"at": "2026-12-17T10:00:00+09:00"}  # 병합 실패
    p.write_text(json.dumps(snap, ensure_ascii=False))
    cols = keys(BoardViews(Board(bstate, now=now, repos_file=repos_file)).build("kanban"))
    assert cols["판단 보류"] == [] and "notes/folder-trash" in cols["검수 대기"] and "notes/onboarding-tour" in cols["구현 중"] and "notes/calendar-sync" in cols["병합 실패"]


def _more_asks(state: Path):
    """장부 asks.json 에 걸린 change 가 다른 요청을 더한다 — 기다림 · 답 받아 처리 대기 · 처리함 · 취소 · 걸린 change 없음."""
    p = Path(state) / "asks.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    base = {"at": "2026-12-17T12:00:00+09:00", "from": "오케스트레이터", "kind": "push", "body": "…", "answerText": "", "answeredAt": "",
            "answeredBy": "", "handledAt": "", "result": "", "role": "po", "via": ""}
    rows = [
        {"id": "A-1217-11", "change": "notes/login-fix", "title": "두 번째 기다림", "answer": "기다림", "handled": "대기"},
        {"id": "A-1217-12", "change": "shop/form-autosave", "title": "답 받아 처리 중", "answer": "승인", "handled": "대기"},
        {"id": "A-1217-13", "change": "notes/folder-share-badge", "title": "처리까지 끝남", "answer": "승인", "handled": "처리함"},
        {"id": "A-1217-14", "change": "notes/mail-reply-draft", "title": "작업자가 취소", "answer": "취소", "handled": "—"},
        {"id": "A-1217-15", "change": "", "title": "걸린 change 없는 요청", "answer": "기다림", "handled": "대기"},
    ]
    for r in rows:
        d["items"][r["id"]] = {**base, **r}
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def test_cards_carry_open_asks_read_only(views, bstate):
    """승인 요청이 걸린 change 의 카드 · 목록 행 · 자세히에 asks(기다림 · 처리 중) — 끝남 · 취소 · 걸린 change 없음은 없다."""
    _more_asks(bstate)
    b = views.build("kanban")
    cards = {cd["key"]: cd for col in b["data"]["columns"] for cd in col["cards"]}
    login = cards["notes/login-fix"]["asks"]
    assert [a["id"] for a in login["wait"]] == ["A-1217-01", "A-1217-11"] and login["busy"] == []
    assert login["wait"][0] == {"id": "A-1217-01", "title": "로그인 수정 운영 반영", "kind": "deploy"}
    assert cards["shop/form-autosave"]["asks"] == {"wait": [], "busy": [{"id": "A-1217-12", "title": "답 받아 처리 중", "kind": "push"}]}
    assert cards["notes/folder-share-badge"]["asks"] is None  # 처리함 — 사라짐
    assert cards["notes/mail-reply-draft"]["asks"] is None  # 취소
    assert sorted([k for k, cd in cards.items() if cd["asks"]]) == ["notes/login-fix", "shop/form-autosave"]  # 걸린 change 없는 요청(A-1217-02 · -15)은 카드에 안 붙음
    assert "승인 요청을 기다리는 카드 1장" in b["summary"]
    assert b["data"]["asks_url"] == "https://www.example.com/factory/?space=asks"
    # 같은 원천이 목록 · 자세히에도(읽기만 — 답하는 칸은 없음)
    rows = {cd["key"]: cd for cd in views.build("list")["data"]["rows"]}
    assert rows["notes/login-fix"]["asks"]["wait"][1]["id"] == "A-1217-11"
    d = views.build("detail", {"key": "notes/login-fix"})
    assert d["data"]["card"]["asks"]["wait"][0]["id"] == "A-1217-01" and "field:승인 요청" in d["ids"] and "답을 기다리는 승인 요청 2건" in d["summary"]
    assert "field:승인 요청" not in views.build("detail", {"key": "notes/folder-share-badge"})["ids"]


def test_asks_state_table_matches_real_ledger_and_dashboard(state, now):
    """판정표(answer × handled) — 대시보드 askBellState 와 같다. 장부의 기다림은 answer=="기다림"(옛 줄은 빈 글)."""
    p = Path(state) / "asks.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["items"] = {}
    rows = [("A-1217-21", "기다림", "대기", "답 기다림"), ("A-1217-22", "", "", "답 기다림"), ("A-1217-23", "승인", "대기", "답함 · 처리 대기"),
            ("A-1217-24", "거절", "", "답함 · 처리 대기"), ("A-1217-25", "승인", "처리함", "끝남"), ("A-1217-26", "의견", "못 함", "끝남"),
            ("A-1217-27", "취소", "—", "끝남")]
    for i, ans, hand, _ in rows:
        d["items"][i] = {"id": i, "change": "notes/login-fix", "title": i, "kind": "push", "answer": ans, "handled": hand}
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    got = {a["id"]: a["state"] for a in Board(state, now=now).asks(include_done=True)["asks"]}
    assert got == {i: st for i, _a, _h, st in rows}
    assert Board(state, now=now).status()["asks_waiting"] == 4  # 기다림 2 + 처리 대기 2(끝남은 뺌)


def test_dashboard_url_from_env(monkeypatch):
    from voicefront.boardview import dashboard_asks_url
    monkeypatch.delenv("CHANGEBOARD_DASHBOARD_URL", raising=False)
    assert dashboard_asks_url() == "https://www.example.com/factory/?space=asks"
    monkeypatch.setenv("CHANGEBOARD_DASHBOARD_URL", "https://board.example.invalid/cb/?space=qa#x")
    assert dashboard_asks_url() == "https://board.example.invalid/cb/?space=asks"


def test_asks_missing_ledger_leaves_cards_without_asks(state, now, repos_file, bstate):
    (Path(bstate) / "asks.json").unlink()
    v = BoardViews(Board(bstate, now=now, repos_file=repos_file))
    b = v.build("kanban")
    assert b["ok"] and all(cd["asks"] is None for col in b["data"]["columns"] for cd in col["cards"])


def test_asks_masked_and_over_read_api(cfg, bstate):
    _more_asks(bstate)
    p = Path(bstate) / "asks.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["items"]["A-1217-11"]["title"] = "토큰 sk-abcdefghijklmnopqrstuv1234 확인"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    client = TestClient(create_app(Front(cfg)))
    r = client.get("/api/board?view=kanban&stage=검수 대기", headers={"X-Voice-Key": "k-test"}).json()
    card = next(cd for cd in r["data"]["columns"][0]["cards"] if cd["key"] == "notes/login-fix")
    assert len(card["asks"]["wait"]) == 2 and "sk-abcdefghijklmnopqrstuv1234" not in json.dumps(r, ensure_ascii=False)


def test_kanban_filters(views):
    one = views.build("kanban", {"stage": ["검수 대기"]})
    assert [c["stage"] for c in one["data"]["columns"]] == ["검수 대기"] and one["title"] == "칸반 — 검수 대기"
    notes = views.build("kanban", {"repo": "notes", "type": "결함 수정"})
    assert all(cd["repo"] == "notes" and cd["type"] == "결함 수정" for c in notes["data"]["columns"] for cd in c["cards"])
    closed = views.build("kanban", {"include_closed": True})
    assert [c["stage"] for c in closed["data"]["columns"]][-2:] == ["종료", "버림"] and closed["data"]["hidden"] == {}


def test_list_detail_requests(views, bstate):
    lst = views.build("list", {"repo": "notes"})
    keys = [r["key"] for r in lst["data"]["rows"]]
    assert keys[0] == "notes/push-quiet-hours"  # 바뀐 때 최근 순
    assert all(k.startswith("notes/") for k in keys) and "notes/old-search" not in keys
    facets = {f["name"]: f["n"] for f in lst["data"]["facets"]["repo"]}
    assert facets["shop"] == 2 and facets["notes"] >= 6  # 저장소 칸은 저장소 거르기를 뺀 수
    det = views.build("detail", {"key": "form-autosave"})
    d = det["data"]
    assert det["ok"] and d["card"]["key"] == "shop/form-autosave" and det["title"] == "shop/form-autosave 자세히"
    assert [v["label"] for v in d["videos"]] == ["데모", "설명"] and d["links"][0] == {"url": "https://example.invalid/pr/88", "which": "pr", "label": "PR #88"}
    assert "field:영상" in det["ids"] and "field:PR" in det["ids"] and "card:shop/form-autosave" in det["ids"]
    amb = views.build("detail", {"key": "notes"})
    assert amb["ok"] is False and amb["ambiguous"] and amb["candidates"]
    req = views.build("requests")
    rows = req["data"]["rows"]
    assert [r["id"] for r in rows][:3] == ["V-1217-04", "C-1217-02", "#3"]
    assert [c["key"] for c in rows[2]["changes"]] == ["shop/form-autosave", "shop/approval-reject-reason"]
    assert rows[2]["changes"][0]["stage"] == "검수 대기" and "req:V-1217-04" in req["ids"] and "card:notes/push-quiet-hours" in req["ids"]
    voice = views.build("requests", {"via": "음성"})
    assert [r["no"] for r in voice["data"]["rows"]] == ["V-1217-04", "V-1216-02"]


def test_throughput_day_week_scope_and_refilter(views, bstate):
    tp = views.build("throughput")
    d = tp["data"]
    assert tp["ok"] and d["unit"] == "day" and len(d["periods"]) == 14 and d["periods"][-1]["from"] == "2026-12-17"  # 오래된 것부터
    assert d["periods"][-1]["today"] and "bar:2026-12-17" in tp["ids"] and "kind:검수" in tp["ids"]
    assert d["periods"][0]["counts"]["재검수"] is None  # 단계 기록 전 — 모름(0 아님)
    week = views.build("throughput", {"scope": "this_week"})
    assert [p["from"] for p in week["data"]["periods"]] == ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"]
    assert week["title"] == "처리 현황 — 이번 주 일별"
    last = views.build("throughput", {"scope": "last_week"})
    assert [p["from"] for p in last["data"]["periods"]][0] == "2026-12-07" and len(last["data"]["periods"]) == 7  # 월 ~ 일
    wk = views.build("throughput", {"unit": "week"})
    assert len(wk["data"]["periods"]) == 8 and wk["data"]["periods"][-1]["from"] == "2026-12-14"
    # 저장소로 좁히면 사건 줄로 다시 셈 — 저장소마다 합이 전체와 같음
    snap = json.loads((bstate / "snapshot.json").read_text())
    total = sum(p["counts"]["검수"] or 0 for p in snap["throughput"]["periods"] if p["unit"] == "일")
    parts = sum(views.build("throughput", {"repo": r})["data"]["totals"]["검수"] for r in ("notes", "shop", "board", "web"))
    assert parts == total and views.build("throughput", {"repo": "notes"})["data"]["refiltered"]


def test_board_without_new_ledger_fields(state, now, repos_file):
    v = BoardViews(Board(state, now=now, repos_file=repos_file))  # 옛 스냅숏(throughput · requests 없음)
    assert v.build("throughput")["ok"] is False and "처리 현황" in v.build("throughput")["summary"]
    assert v.build("requests")["ok"] is False
    assert v.build("kanban")["ok"] is True
    (state / "snapshot.json").unlink()
    assert v.build("kanban")["ok"] is False


def test_masking_secret_in_title(views, bstate):
    p = bstate / "snapshot.json"
    snap = json.loads(p.read_text())
    snap["changes"][0]["title"] = "키 sk-proj-abcdefghijklmnopqrstuvwx1234 를 넣은 제목 · 메일 someone@example.com"
    p.write_text(json.dumps(snap, ensure_ascii=False))
    blob = json.dumps(views.build("list"), ensure_ascii=False)
    assert "sk-proj-abcdefghijklmnop" not in blob and "someone@example.com" not in blob


# ---- 읽기 API ----------------------------------------------------------------------------
def test_read_api_needs_key_and_returns_views(cfg, bstate):
    client = TestClient(create_app(Front(cfg)))
    assert client.get("/api/board?view=kanban").status_code == 401
    h = {"X-Voice-Key": "k-test"}
    r = client.get("/api/board?view=kanban&stage=검수 대기", headers=h)
    assert r.status_code == 200 and r.json()["data"]["columns"][0]["stage"] == "검수 대기" and r.headers["cache-control"] == "no-store"
    src = bs.board_src("throughput", {"scope": "this_week"})
    r = client.get("/api/board", params={"spec": src[len("board:"):]}, headers=h)
    assert r.json()["view"] == "throughput" and r.json()["src"] == bs.board_src("throughput", {"scope": "this_week", "unit": "day"})  # 이번 주 = 날마다
    assert client.get("/api/board?view=nope", headers=h).status_code == 400
    doc = client.get("/api/board/doc", params={"key": "voice-front", "doc": "design"}, headers=h).json()
    assert doc["ok"] and "```mermaid" in doc["md"]
    assert client.get("/api/board/doc", headers=h).status_code == 400


# ---- 엔진 도구 · 설명 계획 ----------------------------------------------------------------------
def test_tool_spec_and_instructions():
    spec = TOOL_SPECS["show_board"]
    assert spec["required"] == ["view"] and spec["properties"]["view"]["enum"] == list(bs.VIEWS)
    assert {"stage", "repo", "type", "key", "unit", "scope", "via"} <= set(spec["properties"]["filter"]["properties"])
    assert "show_board" in FRONT_INSTRUCTIONS and "col:<단계>" in FRONT_INSTRUCTIONS
    assert spoken_of({"board": {"view": "kanban"}}) == "화면에 정리해 뒀어요."


async def test_show_board_outside_voice_session(bstate, tmp_path):
    t = FactoryTools(Board(bstate), VoiceInbox(tmp_path / "vi.jsonl"), Session("x"))
    r = await t.call("show_board", {"view": "kanban"})
    assert r["ok"] is False and "음성 화면" in r["say"]


SCRIPT = {
    "칸반 보여 줘": {"call": "show_board", "args": {"view": "kanban"}},
    "검수 대기만 보여 줘": {"call": "show_board", "args": {"view": "kanban", "filter": {"stage": ["검수 대기"]}}},
    "검수 대기 짚으면서 설명해 줘": {
        "call": "show_board", "args": {"view": "kanban", "filter": {"stage": ["검수 대기"]}},
        "then": {"call": "explain_diagram", "args": {"diagram": 0, "title": "검수 대기", "steps": [
            {"say": "검수 대기 칸에 네 장이 있어요.", "focus": ["col:검수 대기"]},
            {"say": "입력 자동 저장 고침은 시험을 다 통과했어요.", "focus": ["card:shop/form-autosave", "card:없는/카드"]},
            {"say": "통계 주별 막대는 한 번 다시 고쳤어요.", "focus": ["card:board/stats-weekly-chart"]},
        ]}},
    },
    "이번 주 처리 현황 보여 줘": {"call": "show_board", "args": {"view": "throughput", "filter": {"scope": "this_week"}}},
    "요청 목록 보여 줘": {"call": "show_board", "args": {"view": "requests"}},
    "엉뚱한 보기": {"call": "show_board", "args": {"view": "dashboard"}},
}


@pytest.fixture
def board_cfg(cfg, bstate, tmp_path):
    p = tmp_path / "script.json"
    p.write_text(json.dumps(SCRIPT, ensure_ascii=False))
    cfg.fake_script = p
    cfg.fake_cps = 60.0
    return cfg


async def started(cfg, **kw):
    from voicefront.front import VoiceRuntime

    rt = VoiceRuntime(cfg, "me@example.invalid", **kw)
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        sent.append(data)
        rt.history.record(data)

    rt.emit = capture
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt, sent


async def wait_for(cond, timeout=15.0):
    t = 0.0
    while not cond() and t < timeout:
        await asyncio.sleep(0.05)
        t += 0.05
    return cond()


async def test_engine_shows_board_and_explains_with_board_ids(board_cfg):
    rt, sent = await started(board_cfg)
    try:
        await rt.user_says("칸반 보여 줘")
        assert await wait_for(lambda: any(m["type"] == "board" for m in sent), 20)
        [b] = [m for m in sent if m["type"] == "board"]
        assert b["view"] == "kanban" and b["src"] == bs.board_src("kanban", {}) and "열린 change" in b["summary"]
        assert await wait_for(lambda: any(r["name"] == "show_board" for r in rt.tool_results))  # 화면 알림이 도구 결과보다 조금 먼저 간다
        [res] = [r["result"] for r in rt.tool_results if r["name"] == "show_board"]
        assert res["ok"] and res["diagrams"][0]["kind"] == "board-kanban" and res["diagrams"][0]["index"] == 0
        assert any(e.startswith("col:검수 대기=") for e in res["diagrams"][0]["elements"])
        assert rt.stage_diagram["src"] == b["src"] and rt.diagrams[0]["outline"]["kind"] == "board-kanban"
        assert await wait_for(lambda: any(x["text"].startswith("열린 change") for x in rt.bot_lines), 15)  # 엔진은 summary 로 말함(fake)
        # 짚으며 설명 — 계획의 그림 원문이 보드 원문(무대가 그 보드로 바뀜) · 없는 id 는 뺌
        await rt.user_says("검수 대기 짚으면서 설명해 줘")
        assert await wait_for(lambda: rt.explainer.history, 40)
        [plan] = [m for m in sent if m["type"] == "plan"]
        assert plan["src"] == bs.board_src("kanban", {"stage": ["검수 대기"]}) and plan["n"] == 3
        assert plan["steps"][1]["focus"] == ["card:shop/form-autosave"]
        [ex] = [r["result"] for r in rt.tool_results if r["name"] == "explain_diagram"]
        assert any("보드에 없는 요소 card:없는/카드" in n for n in ex["notes"])
        assert [m["step"] for m in sent if m["type"] == "focus"] == [0, 1, 2]
        assert rt.explainer.history[-1]["mismatch"] == 0
        # 다른 보기 · 틀린 보기
        await rt.user_says("이번 주 처리 현황 보여 줘")
        assert await wait_for(lambda: sum(1 for m in sent if m["type"] == "board") == 3, 20)
        assert [m for m in sent if m["type"] == "board"][-1]["view"] == "throughput"
        await rt.user_says("엉뚱한 보기")
        assert await wait_for(lambda: any(r["name"] == "show_board" and r["result"]["ok"] is False for r in rt.tool_results), 20)
        assert sum(1 for m in sent if m["type"] == "board") == 3
        log = [json.loads(x) for f in (board_cfg.voice_dir / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        assert [r["view"] for r in log if r["kind"] == "board"] == ["kanban", "kanban", "throughput"]
    finally:
        await rt.stop()


async def test_board_replays_from_history(board_cfg, tmp_path):
    store = ConversationStore(tmp_path / "hist", 12)
    rt, sent = await started(board_cfg, history=ConversationLog(store, "me@example.invalid"))
    try:
        await rt.user_says("요청 목록 보여 줘")
        assert await wait_for(lambda: any(m["type"] == "board" for m in sent), 10)
    finally:
        await rt.stop()
    items = store.load("me@example.invalid")
    [b] = [it for it in items if it["type"] == "board"]
    assert b["src"] == bs.board_src("requests", {}) and b["title"] == "요청 목록" and "data" not in b  # 원문만 — 다시 열면 장부를 새로 읽음
    assert "요청 목록" in resume_summary(items, "[요약]")


# ---- say --board --------------------------------------------------------------------------
def test_make_item_board(bstate, now, repos_file):
    item = make_item("", board={"view": "kanban", "filter": {"stage": "검수 대기"}},
                     steps=[{"say": "검수 대기예요", "focus": ["col:검수 대기", "card:없는/것"]}])
    assert item["board"] == {"view": "kanban", "filter": {"stage": ["검수 대기"]}} and item["steps"][0]["focus"] == ["col:검수 대기", "card:없는/것"]
    notes = check_say_steps(Board(bstate, now=now, repos_file=repos_file), item)  # 앞단이 장부로 확인
    assert item["steps"][0]["focus"] == ["col:검수 대기"] and any("card:없는/것" in n for n in notes)
    assert make_item("", board={"view": "requests"})["board"] == {"view": "requests", "filter": {}}  # 보드만 → 「화면에 정리해 뒀어요」
    with pytest.raises(ValueError):
        make_item("x", board={"view": "nope"})
    with pytest.raises(ValueError):
        make_item("x", board="kanban")
    q = FileSayQueue(bstate / "q.jsonl")
    q.push(make_item("", board={"view": "kanban"}))
    assert q.peek()[0]["board"]["view"] == "kanban"


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def run_say(args, state, port):
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_SAY_PORT": str(port)}
    env.pop("VOICE_LOG_DIR", None)
    return subprocess.run(["/usr/bin/python3", str(SAY), *args], env=env, capture_output=True, text=True, timeout=20)


def test_bin_say_board_to_file_queue_and_errors(bstate):
    port = free_port()  # 아무도 없는 포트 — 떠 있는 앞단(7861)에는 보내지 않는다
    r = run_say(["--board", "kanban", "--filter", '{"stage":["검수 대기"]}'], bstate, port)
    assert r.returncode == 0, r.stderr
    [item] = FileSayQueue(bstate / "voice" / "say-queue.jsonl").peek()
    assert item["board"] == {"view": "kanban", "filter": {"stage": ["검수 대기"]}} and item["text"] == ""
    assert run_say(["x", "--board", "dashboard"], bstate, port).returncode == 2
    assert run_say(["x", "--filter", "{}"], bstate, port).returncode == 2
    assert run_say(["x", "--board", "kanban", "--filter", "[1]"], bstate, port).returncode == 2


def test_say_server_checks_board_ids(cfg, bstate):
    front = Front(cfg)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(create_say_app(front), host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.05)
        steps = json.dumps([{"say": "검수 대기 칸이에요", "focus": ["col:검수 대기", "card:없는/것"]}], ensure_ascii=False)
        r = run_say(["검수 대기를 짚어 볼게요", "--board", "kanban", "--filter", '{"stage":["검수 대기"]}', "--steps", steps], bstate, port)
        assert r.returncode == 0, r.stderr
        assert "보드에 없는 요소 card:없는/것" in r.stderr  # 앞단이 장부로 확인한 것을 표준 오류에
        [item] = front.file_queue.peek()  # 세션이 없어 쌓임
        assert item["board"]["filter"] == {"stage": ["검수 대기"]} and item["steps"][0]["focus"] == ["col:검수 대기"]
        bad = run_say(["x", "--board", "kanban", "--steps", json.dumps([{"say": "a", "focus": ["card:없는/것"]}])], bstate, port)
        assert bad.returncode == 0  # 말은 남김(강조만 없음)
    finally:
        server.should_exit = True
        th.join(timeout=5)


async def test_say_board_steps_in_session(board_cfg):
    rt, sent = await started(board_cfg)
    try:
        await asyncio.sleep(0.6)  # 첫 문맥(kickoff) 응답이 다 돈 뒤 — 그 응답이 단계 사이에 끼면 「끼어든 응답」으로 셈(시험 틀의 경합)
        item = make_item("검수 대기를 짚어 볼게요", board={"view": "kanban", "filter": {"stage": ["검수 대기"]}},
                         steps=[{"say": "네 장이 검수를 기다려요.", "focus": ["col:검수 대기"]},
                                {"say": "이건 다시 고친 거예요.", "focus": ["card:board/stats-weekly-chart"]}])
        await rt.dispatcher.submit({**item, "urgent": True})
        assert await wait_for(lambda: rt.explainer.history, 20)
        kinds = [m["type"] for m in sent]
        assert kinds.index("notice") < kinds.index("board") < kinds.index("plan")  # 알림 카드 뒤에 보드(무대에 보드가 남게) → 단계
        [plan] = [m for m in sent if m["type"] == "plan"]
        assert plan["src"] == bs.board_src("kanban", {"stage": ["검수 대기"]}) and plan["steps"][1]["focus"] == ["card:board/stats-weekly-chart"]
        assert rt.explainer.history[-1]["reason"] == "done" and rt.explainer.history[-1]["mismatch"] == 0
    finally:
        await rt.stop()


def test_qa_by_change_badges():
    """(v1.24) change 카드의 질문하기 — 분류 질문 · change 칸 · 답 기다림 · 답 옴만(확인함 · 옮김 · 마케팅 제외)."""
    from voicefront.boardview import qa_by_change
    items = [{"class": "질문", "change": "a/x", "status": "접수"}, {"class": "질문", "change": "a/x", "status": "답하는 중"},
             {"class": "질문", "change": "a/x", "status": "답함"}, {"class": "질문", "change": "a/x", "status": "확인함"},
             {"class": "질문", "change": "a/x", "status": "change 로 옮김"}, {"class": "마케팅", "change": "a/x", "status": "접수"},
             {"class": "질문", "change": "", "status": "접수"}]
    assert qa_by_change(items) == {"a/x": {"wait": 2, "answered": 1}}
