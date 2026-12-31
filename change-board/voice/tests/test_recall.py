"""「왜 이렇게 만들었어?」(change design-recall) — 기록 찾기 도구 · 기록에 없을 때 작업 채팅에 묻기 · 근거 자리 없는 답 밝히기."""
import json
import subprocess

import pytest

from voicefront import recall  # 먼저 — 이것이 collector 를 찾는 자리에 넣는다
from changeboard import config as cb_config
from changeboard import recall as cb_recall
from test_say import free_port, run_say
from test_tools_guard import inbox_lines
from voicefront.prompts import BACKEND_INSTRUCTIONS, NO_BASIS_NOTE, basis_note, opening_text
from voicefront.sayq import FileSayQueue, make_item
from voicefront.board import Board
from voicefront.inbox import VoiceInbox
from voicefront.tools import ASK_WHY_SAY, READ_TOOLS, TOOL_SPECS, WHY_TAG, FactoryTools, Session
from voicefront.tunnel import REMOTE_WHO


def make(state, now, who="access-key"):
    s = Session(who)
    return s, FactoryTools(Board(state, now=now), VoiceInbox(state / "voice-inbox.jsonl", now=now), s, reply_wait_secs=0)


@pytest.fixture
def why_repo(tmp_path, monkeypatch):
    root = tmp_path / "r"
    d = root / "openspec/changes/archive/2026-12-02-demo"
    d.mkdir(parents=True)
    (d / "proposal.md").write_text("# 알림을 한 번만 울림\n\n알림이 두 번 울린다.\n")
    cb_recall.save(str(root), "demo", cb_recall.DRAWN, [
        {"id": "d1", "kind": "시도", "text": "화면에서 막았더니 창이 둘일 때 두 번 울렸다", "end": "안 됨", "at": "2026-12-01T01:00:00Z", "quote": "두 번 울립니다", "src": "t/a:3"},
        {"id": "d2", "kind": "방향 바꿈", "text": "알림을 서버에서 막기로 했다. 문의 hong@example.com", "after": ["d1"], "guess": "화면은 여럿이라서", "at": "2026-12-01T02:00:00Z", "quote": "서버에서 막는", "src": "t/a:6"}])
    cb_recall.save(str(root), "demo", cb_recall.META, {"talk": {"t/a": 6}})
    for a in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c"]):
        subprocess.run(["git", "-C", str(root), *a], check=True)
    repos = tmp_path / "why-repos.json"
    repos.write_text(json.dumps({"repos": [{"short": "r", "name": "r", "paths": [str(root)], "recall": True}]}))
    monkeypatch.setattr(cb_config, "REPOS_FILE", str(repos))
    monkeypatch.setenv("RECALL_HOME", str(tmp_path / "ix"))
    monkeypatch.delenv("RECALL_REF", raising=False)


async def test_answer_carries_basis_guess_and_places(state, now, why_repo):
    _, t = make(state, now)
    r = await t.call("design_why", {"question": "알림을 왜 서버에서 막았어?"})
    assert r["ok"] and r["changes"][0]["key"] == "r/demo"
    rows = {x["kind"]: x for x in r["found"] + r["steps"]}
    assert rows["방향 바꿈"]["basis"] == "정리" and rows["방향 바꿈"]["guess"] == "화면은 여럿이라서" and "why" not in rows["방향 바꿈"]
    assert rows["시도"]["end"] == "안 됨"
    assert "drawn.jsonl:2" in r["screen"]["md"] and "hong@" not in json.dumps(r, ensure_ascii=False)
    assert r["source_label"] == "까닭 기록 · r/demo"


async def test_nothing_found_and_broken_index_never_invite_a_guess(state, now, why_repo, monkeypatch):
    _, t = make(state, now)
    r = await t.call("design_why", {"question": "xyzzy plugh"})
    assert r["ok"] is False and "want=why" in r["note"]
    assert (await t.call("design_why", {"question": " "}))["ok"] is False
    monkeypatch.setattr(recall.recall_index, "Index", lambda repos: 1 / 0)
    r = await t.call("design_why", {"question": "알림"})
    assert r["ok"] is False and "짐작해 말하지 않는다" in r["note"]


async def test_outside_connections_are_refused(state, now, why_repo):
    for who in (REMOTE_WHO, REMOTE_WHO + ":읽기:현장", "mcp:x"):
        _, t = make(state, now, who)
        r = await t.call("design_why", {"question": "알림을 왜 서버에서 막았어?"})
        assert r["ok"] is False and r["say"] == recall.LOCAL_ONLY_SAY and "found" not in r


async def test_asking_the_chat_keeps_why_on_the_line(state, now):
    s, t = make(state, now)
    s.note_user("왜 5초야?")
    r = await t.call("ask_orchestrator", {"question": "왜 5초로 정했나요?", "heard": "왜 5초야?", "want": "why"})
    [row] = inbox_lines(state)
    assert r["ok"] and r["say"] == ASK_WHY_SAY
    assert row["want"] == "why" and row["text"].startswith(WHY_TAG) and row["heard"] == "왜 5초야?"
    assert t.inbox.is_why(row["id"]) and not t.inbox.is_why("V-0000-00")


def test_answer_without_a_place_must_say_so():
    assert basis_note({"text": "서버라서요"}, True) == NO_BASIS_NOTE
    assert basis_note({"text": "서버라서요", "basis": ["design.md:12"]}, True) == "" == basis_note({"text": "다 됐어요"}, False)
    op = opening_text([{"text": "가", "ref": "V-1"}, {"text": "나", "ref": "V-2", "basis": ["x"]}], why=lambda ref: True)
    assert op.count(NO_BASIS_NOTE) == 1 and op.index("가") < op.index(NO_BASIS_NOTE) < op.index("나")


def test_say_basis_travels_with_the_line(state):
    r = run_say(["서버에서 막아서예요", "--ref", "V-1217-03", "--basis", "design.md:12", "--basis", "커밋 abc"], state, free_port())
    assert r.returncode == 0, r.stderr
    [item] = FileSayQueue(state / "voice" / "say-queue.jsonl").peek()
    assert item["basis"] == ["design.md:12", "커밋 abc"]
    assert "basis" not in make_item("말") or not make_item("말")["basis"]


def test_tool_is_offered_to_every_engine_path():
    assert "design_why" in READ_TOOLS and set(TOOL_SPECS["design_why"]["properties"]) == {"question", "change", "about"}
    assert "why" in TOOL_SPECS["ask_orchestrator"]["properties"]["want"]["enum"]
    assert "design_why" in BACKEND_INSTRUCTIONS
