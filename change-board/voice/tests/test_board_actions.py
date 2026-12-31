"""보드 카드 결정 단추(boardactions.py) — 단계별 단추 · 로컬 사건 파일에 한 줄 · 서버가 권한을 다시 막음 · 수집기 결과 읽기.

합성 장부(fixtures/state 사본)만 쓴다 — 진짜 <상태 폴더> 와 진짜 수집기는 건드리지 않는다.
수집기 쪽 처리(줄 → 시트 줄과 같은 처리기)는 collector/tests/test_localevents.py.
"""
import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from fixtures.board_fixture import augment
from voicefront import boardactions as ba
from voicefront.boardview import _blocked
from voicefront.app import Front, create_app

H = {"X-Voice-Key": "k-test"}
NOW = datetime.now().astimezone().isoformat(timespec="seconds")  # 지난 사건은 며칠 뒤 목록에서 빠진다 — 날짜를 박아 두지 않는다
HEAD = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"


@pytest.fixture
def st(state, cfg):
    augment(state)
    p = state / "snapshot.json"
    snap = json.loads(p.read_text())
    for c in snap["changes"]:
        if c["key"] == "shop/form-autosave":
            c["pr"]["head"] = HEAD
    p.write_text(json.dumps(snap, ensure_ascii=False))
    return state


@pytest.fixture
def client(st, cfg):
    return TestClient(create_app(Front(cfg)), client=("127.0.0.1", 50000))


def local_lines(state):
    p = state / "local-events.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def kinds(res):
    return [b["kind"] for b in res["buttons"]]


def test_buttons_by_stage(client):
    g = lambda k: client.get("/api/board/actions", params={"key": k}, headers=H).json()  # noqa: E731
    assert kinds(g("shop/form-autosave")) == ["accept", "feedback", "qa-ask", "hold", "drop"]   # 검수 대기 — 영상이 있어 영상 만들기 없음
    assert kinds(g("notes/folder-share-badge")) == ["feedback", "qa-ask", "hold", "drop", "video"]  # 구현 중 — Accept 없음 · 영상 없음
    assert kinds(g("notes/onboarding-tour")) == ["feedback", "qa-ask", "unhold", "drop", "video"]  # 보류 중 → 보류 풀기
    assert kinds(g("notes/old-search")) == ["feedback", "qa-ask"]  # 끝난 change — 피드백(후속 change) · 질문(답만)
    assert kinds(g("erp/invoice-export")) == ["feedback", "qa-ask", "hold", "drop", "video"]  # 스펙 반영 대기
    r = g("shop/form-autosave")
    acc = r["buttons"][0]
    assert acc["enabled"] and acc["label"] == "Accept" and acc["confirm"]["ok"] == "Accept 보내기"
    assert "PR #88" in acc["confirm"]["body"] and HEAD[:7] in acc["confirm"]["body"]
    assert r["mode"] == "local"
    drop = next(b for b in r["buttons"] if b["kind"] == "drop")
    assert drop["confirm"]["danger"] and "작업 트리" in drop["confirm"]["warn"]


def test_accept_disabled_with_dashboard_reasons(client, st):
    r = client.get("/api/board/actions", params={"key": "board/stats-weekly-chart"}, headers=H).json()   # PR 없는 검수 대기
    assert r["buttons"][0]["kind"] == "accept" and r["buttons"][0]["enabled"]
    assert "PR 이 없는 change" in r["buttons"][0]["confirm"]["body"]
    r = client.get("/api/board/actions", params={"key": "notes/calendar-sync"}, headers=H).json()   # 병합 실패 — head 모름
    acc = r["buttons"][0]
    assert acc["kind"] == "accept" and not acc["enabled"] and "head" in acc["why"]


def test_unknown_and_fuzzy_key(client):
    assert client.get("/api/board/actions", params={"key": "form-autosave"}, headers=H).status_code == 404   # 비슷한 이름으로는 안 찾음
    assert client.post("/api/board/action", json={"key": "form-autosave", "kind": "hold"}, headers=H).status_code == 404
    assert client.get("/api/board/actions", params={"key": "shop/form-autosave"}).status_code == 401


def test_accept_writes_local_event_with_server_head(client, st):
    r = client.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "accept", "text": "head=deadbeef"}, headers=H)
    assert r.status_code == 200 and r.json()["ok"]
    (line,) = local_lines(st)
    assert (line["key"], line["kind"], line["text"]) == ("shop/form-autosave", "accept", "head=" + HEAD)   # 화면이 보낸 머리는 쓰지 않음
    # 처리 전에는 처리 중 — 다시 누르면 막힘
    s = r.json()["state"]
    assert s["events"][-1]["status"] == "pending"
    assert not next(b for b in s["buttons"] if b["kind"] == "accept")["enabled"]
    again = client.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "accept"}, headers=H)
    assert again.status_code == 409 and len(local_lines(st)) == 1


def test_result_shown_after_collector_handles(client, st):
    e = client.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "accept"}, headers=H).json()
    # 수집기가 한 회차를 돌린 것을 흉내 — events.json 의 local:<id> 기록 · actions.json 의 Accept 진행
    (st / "events.json").write_text(json.dumps({"version": 1, "processed": {"local:" + e["id"]: {
        "kind": "accept", "key": "shop/form-autosave", "at": NOW, "result": "진행 중 — CI 기다림", "local": True}}}))
    (st / "actions.json").write_text(json.dumps({"version": 1, "actions": {"shop/form-autosave": {"step": "check", "result": "진행 중 — CI 기다림"}}}))
    s = client.get("/api/board/actions", params={"key": "shop/form-autosave"}, headers=H).json()
    ev = s["events"][-1]
    assert ev["status"] == "progress" and ev["result"] == "진행 중 — CI 기다림" and ev["text"].startswith("커밋 ")
    assert s["progress"] == "진행 중 — CI 기다림"
    assert not next(b for b in s["buttons"] if b["kind"] == "accept")["enabled"]   # 진행 중에는 다시 못 보냄
    (st / "events.json").write_text(json.dumps({"version": 1, "processed": {"local:" + e["id"]: {"kind": "accept", "key": "shop/form-autosave", "at": NOW,
                                                                                              "result": "실패: head 가 바뀜(검수한 것 a1b2c3d · 지금 9999999)", "local": True}}}))
    (st / "actions.json").write_text(json.dumps({"version": 1, "actions": {"shop/form-autosave": {"step": "stopped", "result": "실패: head 가 바뀜"}}}))
    s = client.get("/api/board/actions", params={"key": "shop/form-autosave"}, headers=H).json()
    assert s["events"][-1]["status"] == "bad"
    assert next(b for b in s["buttons"] if b["kind"] == "accept")["enabled"]       # 멈췄으면 다시 보낼 수 있음


def test_feedback_hold_unhold_drop_video_lines(client, st):
    post = lambda k, kind, text="": client.post("/api/board/action", json={"key": k, "kind": kind, "text": text}, headers=H)  # noqa: E731
    assert post("notes/folder-share-badge", "feedback", "").status_code == 400   # 빈 피드백은 안 받음
    assert post("notes/folder-share-badge", "feedback", "배지 색을 더 진하게").status_code == 200
    assert post("notes/folder-share-badge", "hold", "고객 확인 뒤에").status_code == 200
    assert post("notes/onboarding-tour", "unhold").status_code == 200
    assert post("notes/folder-share-badge", "video", "휴대폰 화면도").status_code == 200
    assert post("notes/folder-share-badge", "drop", "필요 없어짐").status_code == 200
    assert [(x["kind"], x["text"]) for x in local_lines(st)] == [
        ("feedback", "배지 색을 더 진하게"), ("hold", "고객 확인 뒤에"), ("unhold", ""), ("video", "휴대폰 화면도"), ("drop", "필요 없어짐")]
    assert all(x["who"] == "owner@this-computer.local" for x in local_lines(st))
    # 단계가 맞지 않는 단추는 서버도 막는다
    assert post("notes/folder-share-badge", "accept").status_code == 409
    assert post("notes/old-search", "hold").status_code == 409
    assert post("notes/old-search", "feedback", "후속으로").status_code == 200
    assert post("notes/old-search", "approve", "doc=proposal").status_code == 400   # 이 길로 받지 않는 종류


def test_remote_hides_and_server_refuses_accept_and_drop(st, cfg):
    front = Front(cfg)
    front.tunnel.identify = lambda request: "remote-user"   # 외부 키 확인은 tunnel_flow 가 따로 시험 — 여기서는 외부 요청의 표시만
    rc = TestClient(remote_app_of(create_app(front)))
    r = rc.get("/api/board/actions", params={"key": "shop/form-autosave"}, headers=H).json()
    assert r["mode"] == "remote" and kinds(r) == ["feedback", "qa-ask", "hold"]
    assert set(r["hidden_kinds"]) == {"accept", "drop"}
    for kind in ("accept", "drop"):
        x = rc.post("/api/board/action", json={"key": "shop/form-autosave", "kind": kind}, headers=H)
        assert x.status_code == 403 and x.json()["code"] == "remote-forbidden"
    assert local_lines(st) == []   # 거부된 것은 파일에 남지 않음
    assert rc.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "feedback", "text": "밖에서 한마디"}, headers=H).status_code == 200
    assert rc.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "hold"}, headers=H).status_code == 200
    assert [x["kind"] for x in local_lines(st)] == ["feedback", "hold"]


def remote_app_of(app):
    async def wrapped(scope, receive, send):
        if scope["type"] == "http":
            scope["voice_remote"] = True
        await app(scope, receive, send)
    return wrapped


def test_remote_switch_opens_accept_and_drop(st, cfg):
    cfg.remote_actions = ["accept", "drop"]
    front = Front(cfg)
    front.tunnel.identify = lambda request: "remote-user"
    rc = TestClient(remote_app_of(create_app(front)))
    r = rc.get("/api/board/actions", params={"key": "shop/form-autosave"}, headers=H).json()
    assert r["mode"] == "remote" and kinds(r) == ["accept", "feedback", "qa-ask", "hold", "drop"] and r["hidden_kinds"] == []
    assert rc.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "accept"}, headers=H).status_code == 200
    # 설정 이름 밖의 값은 무시(video · feedback 은 원래 열려 있고, 다른 낱말로 새 종류를 열 수 없음)
    assert ba.allowed_kinds(False, ["approve", "accept"]) == {"feedback", "qa-ask", "hold", "unhold", "video", "accept"}


def test_tailnet_header_counts_as_remote(client):
    r = client.get("/api/board/actions", params={"key": "shop/form-autosave"}, headers={**H, "Tailscale-User-Login": "x@example.invalid"}).json()
    assert r["mode"] == "remote" and "accept" not in kinds(r)


def test_config_env(monkeypatch):
    from voicefront import config as c
    monkeypatch.setenv("VOICE_REMOTE_ACTIONS", "Accept, drop")
    assert c.load("fake").remote_actions == ["accept", "drop"]
    monkeypatch.delenv("VOICE_REMOTE_ACTIONS")
    assert c.load("fake").remote_actions == []


def test_result_status_prefixes():
    assert ba.result_status("", False) == "pending"
    assert ba.result_status("진행 중 — 확인", True) == "progress"
    assert ba.result_status("거절: 보류 중", True) == "bad"
    assert ba.result_status("보류함", True) == "ok"


def test_held_review_can_be_accepted():
    """(v1.41) 판단 보류(검수 대기 + 보류)는 Accept · 반려 · 보류 풀기를 받는다 — 보류는 수집기가 푼다. 다른 단계의 보류는 먼저 풀어야."""
    c = {"key": "notes/a", "stage": "검수 대기", "hold": {"at": NOW}, "pr": {"number": 1, "state": "OPEN", "head": HEAD}}
    btn = {b["kind"]: b for b in ba.actions_for(c, [], None, True)}
    assert btn["accept"]["enabled"] and btn["feedback"]["label"] == "반려" and btn["unhold"]["enabled"]
    c["stage"] = "병합 실패"
    btn = {b["kind"]: b for b in ba.actions_for(c, [], None, True)}
    assert btn["accept"]["why"] == "보류 중이에요 — 먼저 보류를 풀어 주세요" and btn["feedback"]["label"] == "피드백 보내기"


def test_stopped_impl_is_resumed_not_accepted():
    """구현 중의 보류는 「멈춤」 · 「재생」이라 부르고(사건은 hold · unhold) Accept 는 없다."""
    c = {"key": "notes/a", "stage": "구현 중"}
    btn = {b["kind"]: b for b in ba.actions_for(c, [], None, True)}
    assert btn["hold"]["label"] == "멈춤" and "accept" not in btn
    btn = {b["kind"]: b for b in ba.actions_for({**c, "hold": {"at": NOW}}, [], None, True)}
    assert btn["unhold"]["label"] == "재생" and "accept" not in btn and "hold" not in btn


def test_returned_by_feedback_explains_accept():
    """피드백을 받아 구현 중으로 돌아간 change — Accept 단추는 없고, 까닭을 물으면 다시 검수를 요청해야 열린다고 답한다."""
    c = {"key": "notes/a", "stage": "구현 중", "returned": {"at": NOW}, "pr": {"number": 1, "state": "OPEN", "head": HEAD}}
    btn = {b["kind"]: b for b in ba.actions_for(c, [], None, True)}
    assert "accept" not in btn and btn["feedback"]["enabled"]
    assert ba.accept_why(c, [], None) == "피드백을 받아 고치는 중이에요 — 작업자가 고친 뒤 다시 검수를 요청하면 Accept 를 누를 수 있어요"


def test_accept_waits_for_ahead_change():
    """(약속 v1.30) 앞 change 를 기다리면 Accept 를 까닭과 함께 막는다 — 알리기만 하는 영향은 막지 않는다."""
    c = {"stage": "검수 대기", "pr": {"number": 1, "state": "OPEN", "head": HEAD}, "waits": [{"mode": "notify", "on": "notes/a", "until": "merge", "why": "x"}]}
    assert ba.accept_why(c, [], None) == ""
    c["waits"].append({"mode": "wait", "on": "notes/b", "until": "design", "why": "저장 꼴이 바뀜"})
    assert ba.accept_why(c, [], None).startswith("대기 중이에요 — notes/b 의 설계 승인을 기다림(까닭: 저장 꼴이 바뀜)")
    assert _blocked(c) == ["앞 작업 기다림"]


def test_texts_match_dashboard():
    """대시보드 글을 Python 으로 한 벌 더 옮긴 것(위임 판단 — design 5절)이 어긋나지 않게: 같은 글이 dashboard/app.js 에 그대로 있는지."""
    from pathlib import Path
    js = (Path(__file__).resolve().parents[2] / "dashboard" / "app.js").read_text(encoding="utf-8")
    for text in (ba.DROP_WARN, ba.FB_PLACEHOLDER, ba.FB_PLACEHOLDER_END, "PR 이 초안이에요", "보류 중이에요 — 먼저 보류를 풀어 주세요", "대기 중이에요 — ",
                 "보낸 Accept 를 처리하는 중이에요", "피드백을 받아 고치는 중이에요", "작업자가 고친 뒤 다시 검수를 요청하면 Accept 를 누를 수 있어요", "PR 이 충돌해요", "열린 PR 이 없어요", "Accept — 검수 통과 · 운영 반영", "Accept · 운영 반영 보내기",
                 "Accept 보내기", "버림 — 병합하지 않음", "버리고 지우기", "까닭(선택 — 작업자에게 전해져요)", "영상 만들기 보내기",
                 "덧붙일 말(선택 — 보여 줄 장면 · 휴대폰 화면 등)", "검수 통과 → 병합 · archive", "병합을 멈춰 둠", "다시 병합할 수 있게", "작업을 멈추고 판단 보류로 옮김", "구현 중으로 돌려 이어서 함", "판단 보류로 옮겨 둠", "검수 대기로 되돌림", "고칠 것을 작업자에게 글로",
                 "병합 안 함 · PR 닫고 지움", "PR 의 지금 커밋(head)을 아직 몰라요", "deploy.json 꼴이 틀려요"):
        assert text in js, text
    for k, v in ba.DEPLOY_KIND_KO.items():
        assert f"{k}: '{v}'" in js, (k, v)


def test_remote_delegate_off_closes_all_buttons(st, cfg):
    """VOICE_REMOTE_ALLOW_DELEGATE=0(읽기 · 묻기만)이면 외부 접속의 결정 단추도 모두 닫힌다 — 보이지도 않고 서버도 403."""
    front = Front(cfg)
    front.tunnel.identify = lambda request: "remote-user"
    front.tunnel.settings.allow_delegate = False
    rc = TestClient(remote_app_of(create_app(front)))
    r = rc.get("/api/board/actions", params={"key": "shop/form-autosave"}, headers=H).json()
    assert r["buttons"] == [] and r["remote_off"] and "feedback" in r["hidden_kinds"]
    x = rc.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "feedback", "text": "밖에서"}, headers=H)
    assert x.status_code == 403 and local_lines(st) == []


def test_qa_ask_line_not_feedback_and_questions_shown(client, st):
    """(v1.25) 질문하기 — 로컬 사건 파일에 qa-ask 한 줄(피드백이 아님) · 빈 글은 거절 · 이 change 의 질문 · 답을 카드에 보임."""
    key = "shop/form-autosave"
    assert client.post("/api/board/action", json={"key": key, "kind": "qa-ask", "text": "  "}, headers=H).status_code == 400
    assert local_lines(st) == []
    r = client.post("/api/board/action", json={"key": key, "kind": "qa-ask", "text": "뭐하고있니??"}, headers=H)
    assert r.status_code == 200 and r.json()["ok"] and "질문하기" in r.json()["summary"]
    (line,) = local_lines(st)
    assert (line["key"], line["kind"], line["text"]) == (key, "qa-ask", "뭐하고있니??")
    # 처리 중이면 한 번 더는 막힘
    assert client.post("/api/board/action", json={"key": key, "kind": "qa-ask", "text": "또"}, headers=H).status_code == 409
    # 끝난 change 에도 묻는다
    assert client.post("/api/board/action", json={"key": "notes/old-search", "kind": "qa-ask", "text": "왜 끝났죠"}, headers=H).status_code == 200
    # 질문 큐(qa.json)의 이 change 항목이 카드에 — 답 기다림 · 답함
    (st / "qa.json").write_text(json.dumps({"items": {
        "Q-1220-01": {"id": "Q-1220-01", "class": "질문", "change": key, "status": "접수", "text": "뭐하고있니??", "answer": "", "at": "2026-12-20T20:00:00+09:00"},
        "Q-1220-02": {"id": "Q-1220-02", "class": "질문", "change": key, "status": "답함", "text": "남은 일은?", "answer": "시험만 남았어요.", "at": "2026-12-20T19:00:00+09:00"},
        "Q-1220-03": {"id": "Q-1220-03", "class": "마케팅", "change": key, "status": "접수", "text": "홍보", "at": "2026-12-20T18:00:00+09:00"},
        "Q-1220-04": {"id": "Q-1220-04", "class": "질문", "change": "notes/old-search", "status": "접수", "text": "다른 change", "at": "2026-12-20T18:00:00+09:00"},
    }}, ensure_ascii=False))
    g = client.get("/api/board/actions", params={"key": key}, headers=H).json()
    assert [(q["id"], q["wait"]) for q in g["questions"]] == [("Q-1220-01", True), ("Q-1220-02", False)]
    assert g["questions"][1]["answer"] == "시험만 남았어요."


def test_named_field_key_has_no_decision_buttons_and_server_refuses(st, cfg):
    """(CS) 이름 붙은 현장 접속 키(remote-key:<등급>:<이름>)는 일 맡기기가 켜져 있어도 공장 change 결정 단추가 없고 서버가 403."""
    front = Front(cfg)
    front.tunnel.identify = lambda request: "remote-key:접수:김작업"
    assert front.tunnel.settings.allow_delegate is not False
    rc = TestClient(remote_app_of(create_app(front)))
    r = rc.get("/api/board/actions", params={"key": "shop/form-autosave"}, headers=H).json()
    assert r["buttons"] == [] and r["remote_off"]
    x = rc.post("/api/board/action", json={"key": "shop/form-autosave", "kind": "feedback", "text": "현장이"}, headers=H)
    assert x.status_code == 403 and local_lines(st) == []
