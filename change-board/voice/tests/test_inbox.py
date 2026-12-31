"""voice-inbox.jsonl 줄 꼴 · 접수 번호 · 중복 막기 · 동시 덧붙이기."""
import json
import multiprocessing as mp
from datetime import datetime

from voicefront.inbox import FIELDS, VoiceInbox
from conftest import KST


def lines(p):
    return [json.loads(x) for x in p.read_text().splitlines()]


def test_line_has_exactly_six_fields_and_daily_ids(state, now):
    p = state / "voice-inbox.jsonl"
    ib = VoiceInbox(p, now=now)
    a, new_a = ib.append(who="me@example.invalid", text="  밀스톤 영상   다시 찍기 ", heard="밀스톤 영상 다시 찍어", nonce="t1")
    b, new_b = ib.append(who="me@example.invalid", text="로그인 change 보류", heard="로그인 거 보류해", nonce="t2")
    assert new_a and new_b
    assert (a["id"], b["id"]) == ("V-1217-01", "V-1217-02")
    rows = lines(p)
    assert [tuple(r.keys()) for r in rows] == [FIELDS, FIELDS]
    assert rows[0]["text"] == "밀스톤 영상 다시 찍기" and rows[0]["heard"] == "밀스톤 영상 다시 찍어"
    assert rows[0]["at"] == "2026-12-17T19:40:00+09:00" and len(rows[0]["fp"]) == 40
    nxt = VoiceInbox(p, now=lambda: datetime(2026, 12, 18, 0, 1, tzinfo=KST))
    assert nxt.append(who="me", text="다음 날", heard="다음 날", nonce="t3")[0]["id"] == "V-1218-01"


def test_file_is_private_and_year_does_not_continue(state, now):
    p = state / "voice-inbox.jsonl"
    VoiceInbox(p, now=now).append(who="me", text="올해", heard="올해", nonce="y1")
    assert oct(p.stat().st_mode & 0o777) == "0o600"
    next_year = VoiceInbox(p, now=lambda: datetime(2027, 12, 17, 9, 0, tzinfo=KST))
    assert next_year.append(who="me", text="내년", heard="내년", nonce="y2")[0]["id"] == "V-1217-01"


def test_same_readback_twice_is_one_line(state, now):
    p = state / "voice-inbox.jsonl"
    ib = VoiceInbox(p, now=now)
    a, _ = ib.append(who="me", text="영상 다시", heard="영상 다시", nonce="same")
    b, new = ib.append(who="me", text="영상 다시", heard="영상 다시", nonce="same")
    assert not new and b["id"] == a["id"] and len(lines(p)) == 1
    c, new = ib.append(who="me", text="영상 다시", heard="영상 다시", nonce="other")
    assert new and c["id"] == "V-1217-02"


def _worker(path, i):
    VoiceInbox(path, now=lambda: datetime(2026, 12, 17, 20, 0, tzinfo=KST)).append(
        who="me", text=f"일 {i}", heard=f"일 {i}", nonce=f"n{i}")


def test_concurrent_appends_get_distinct_ids(state):
    p = state / "voice-inbox.jsonl"
    ctx = mp.get_context("spawn")
    procs = [ctx.Process(target=_worker, args=(p, i)) for i in range(8)]
    for pr in procs:
        pr.start()
    for pr in procs:
        pr.join(30)
    ids = sorted(r["id"] for r in lines(p))
    assert ids == [f"V-1217-{n:02d}" for n in range(1, 9)]
