"""등급 0 읽기 도구 — 장부를 읽기만 하고, 짧은 summary 를 주고, 비밀값 꼴은 가린다."""
import hashlib
import json
import os
import time

from voicefront.board import Board
from voicefront.inbox import VoiceInbox
from voicefront.tools import TOOL_SPECS


def digest(folder):
    out = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(folder))] = hashlib.sha1(p.read_bytes()).hexdigest()
    return out


def test_status_counts_open_changes_and_waiting_asks(state, now):
    r = Board(state, now=now).status()
    assert r["ok"] is True
    assert r["open"] == 6  # 종료 · 버림 제외
    assert r["by_stage"] == {"구현 중": 2, "검수 대기": 1, "판단 보류": 1, "스펙 반영 대기": 1, "proposal 검토": 1}
    assert len(r["review_waiting"]) == 1  # PO 가 미룬 것은 기다리는 검수로 세지 않는다
    assert r["asks_waiting"] == 2 and r["questions_open"] == 1
    assert r["summary"].startswith("열린 change 6건")
    assert "30분 전 기준" in r["summary"]


def test_asks_of_held_change_are_hidden_until_resume(state, now):
    """보류한 change(또는 그 change 의 질문 Q-)에 걸려 답을 기다리는 요청은 세지도 보이지도 않는다 — 지우지 않으므로 보류가 풀리면 그대로."""
    snap, asks, qa = (json.loads((state / f).read_text()) for f in ("snapshot.json", "asks.json", "qa.json"))
    key = "notes/milestone-trip-reminders"
    first = asks["items"]["A-1217-01"]
    asks["items"]["A-1217-08"] = {**first, "id": "A-1217-08", "change": key}
    asks["items"]["A-1217-09"] = {**first, "id": "A-1217-09", "change": "", "qa": "Q-1217-31"}
    qa["items"]["Q-1217-31"] = {"id": "Q-1217-31", "class": "질문", "text": "x", "status": "확인함", "change": key}
    (state / "asks.json").write_text(json.dumps(asks, ensure_ascii=False))
    (state / "qa.json").write_text(json.dumps(qa, ensure_ascii=False))
    b = Board(state, now=now)
    assert b.status()["asks_waiting"] == 4 and len(b.asks()["asks"]) == 4
    next(c for c in snap["changes"] if c["key"] == key)["hold"] = {"at": "2026-12-17T10:00:00+09:00"}
    (state / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    r = b.asks()
    assert b.status()["asks_waiting"] == 2 and {a["id"] for a in r["asks"]} == {"A-1217-01", "A-1217-02"}
    assert "숨긴 승인 요청이 2건" in r["summary"]
    assert "한동안 움직임이 없어요" not in b.change_detail(key)["summary"]


def test_list_changes_by_stage_newest_first(state, now):
    r = Board(state, now=now).list_changes(stage="검수 대기")
    assert [i["key"] for i in r["items"]] == ["notes/login-fix"]
    assert [i["key"] for i in Board(state, now=now).list_changes(stage="판단 보류")["items"]] == ["notes/folder-trash"]  # (v1.41) 검수 대기 + 보류
    assert "검수 대기" in r["stages"]
    r2 = Board(state, now=now).list_changes(repo="notes")
    assert all(i["key"].startswith("notes/") for i in r2["items"]) and r2["total"] == 3


def test_change_detail_exact_ambiguous_missing(state, now):
    b = Board(state, now=now)
    d = b.change_detail("notes/login-fix")
    assert d["ok"] and d["stage"] == "검수 대기" and d["videos"] == 2
    assert "검수 대기" in d["summary"]
    assert b.change_detail("folder-trash")["key"] == "notes/folder-trash"  # 이름만으로
    amb = b.change_detail("milestone")
    assert amb["ok"] is False and amb["ambiguous"] and len(amb["candidates"]) == 2
    miss = b.change_detail("없는거")
    assert miss["ok"] is False and "찾지 못했어요" in miss["summary"]


def test_secret_like_text_is_masked(state, now):
    d = Board(state, now=now).change_detail("notes/dropped-thing")
    assert "sk-ABCDEFGHIJ" not in json.dumps(d, ensure_ascii=False)
    assert "[비밀값 가림]" in d["request"]  # 수집기 textutil.mask 를 그대로 씀


def test_mail_and_phone_are_masked_too(state, now):
    snap = json.loads((state / "snapshot.json").read_text())
    snap["changes"][0]["title"] = "owner@example.invalid 에게 010-1234-5678 로 연락"
    (state / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    r = Board(state, now=now).list_changes(stage="구현 중")
    blob = json.dumps(r, ensure_ascii=False)
    assert "owner@example.invalid" not in blob and "010-1234-5678" not in blob
    assert "[메일 가림]" in blob and "[전화 가림]" in blob


def test_asks_pending_states(state, now):
    r = Board(state, now=now).asks()
    states = {a["id"]: a["state"] for a in r["asks"]}
    assert states == {"A-1217-01": "답 기다림", "A-1217-02": "답함 · 처리 대기"}
    assert [q["id"] for q in r["questions"]] == ["Q-1217-01"]
    assert "화면에서" in r["summary"]
    assert len(Board(state, now=now).asks(include_done=True)["asks"]) == 3


def test_recent_events_merges_voice_inbox(state, now):
    VoiceInbox(state / "voice-inbox.jsonl", now=now).append(who="me", text="영상 다시 찍기", heard="영상 다시 찍어", nonce="n1")
    r = Board(state, now=now).recent_events(limit=5)
    kinds = [e["kind"] for e in r["events"]]
    assert kinds[-1] == "음성" and r["events"][-1]["key"] == "V-1217-01"
    assert "feedback" in kinds


def test_running_agents_reports_unknown_honestly(state, now):
    fresh = state / "agent-progress" / "login-fix.log"
    os.utime(fresh, (time.time(), time.time()))
    stale = state / "agent-progress" / "old-job.log"
    stale.write_text("옛 일\n")
    os.utime(stale, (time.time() - 3 * 3600, time.time() - 3 * 3600))
    (state / "agent-progress" / "x.codex.log").write_text("무거운 기록\n")
    r = Board(state, now=now).running_agents()
    assert [x["name"] for x in r["progress_recent"]] == ["login-fix"]
    # 진행 기록은 마지막 한 줄까지(가림 · 160자) — 무거운 codex 기록 · 오래된 기록은 아님
    assert r["progress_recent"][0]["last"] == "10:05 시험 통과"
    assert "무거운 기록" not in json.dumps(r, ensure_ascii=False) and "옛 일" not in json.dumps(r, ensure_ascii=False)
    # (12-20 실제 엔진 A4) 요약은 장부의 사실만 — 「장부에 없어요」를 요약(말하는 글)에 두면 엔진이 따라 읽었다.
    # 작업 채팅의 에이전트 수는 엔진에게만 주는 note 로(물었으면 곧바로 ask_orchestrator · 그 say 만)
    assert r["chat_subagents"] is None and "장부에 없" not in r["summary"] and "확인할 수 없어요" not in r["summary"]
    assert "ask_orchestrator" in r["note"] and "장부에 없어서" in r["note"] and "chat_subagents_note" not in r
    assert "모름" not in json.dumps(r, ensure_ascii=False)  # 엔진이 「모름이에요」라고 그대로 읽지 않게(12-19 실측 S07 · S10)
    assert r["implementing_changes"] == 2


def test_missing_snapshot_says_so(tmp_path, now):
    r = Board(tmp_path, now=now).status()
    assert r["ok"] is False and "스냅숏" in r["summary"]


def test_read_tools_never_write_the_ledger(state, now):
    before = digest(state)
    b = Board(state, now=now)
    b.status(); b.list_changes(); b.change_detail("login"); b.asks(); b.recent_events(); b.running_agents()
    assert digest(state) == before


def test_no_tool_takes_a_path():
    for name, spec in TOOL_SPECS.items():
        for prop in spec["properties"]:
            assert prop not in ("path", "file", "dir", "filename"), (name, prop)


def test_recent_events_says_voice_count_today(state, now):
    r = Board(state, now=now).recent_events()
    assert "오늘 음성으로 맡긴 일은 0건이에요." in r["summary"] and r["voice_today"] == 0
    VoiceInbox(state / "voice-inbox.jsonl", now=now).append(who="me", text="영상", heard="영상", nonce="n")
    assert "오늘 음성으로 맡긴 일은 1건이에요." in Board(state, now=now).recent_events()["summary"]


def test_glossary_has_base_terms_and_change_title_words(state, now):
    g = Board(state, now=now).glossary()
    assert {"Gemini", "change", "Accept", "proposal"} <= set(g)
    assert "milestone" in g or "trip" in g  # 열린 change 키 · 제목의 로마자 낱말
    assert "dropped" not in g  # 버린 change 는 빼
