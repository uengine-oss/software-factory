"""영상 팝업 · 새 탭 열기 · 비용 칩(stage-ui · 12-19).

- 영상: 장부(스냅숏 videos — 수집기가 record.md 「## 영상」에서 뽑은 {id, label})의 것만 · 종류(데모 · 설명) · 여럿이면 되묻기.
- 주소: 장부 · change 문서(PR · 영상 · record.md 링크)와 이 세션의 도구 결과 · 알림에 나온 주소만. 지어낸 주소는 거절.
- 비용: 응답 · 받아쓰기 usage → bench/prices.json 단가(bench/cost.py 계산 그대로) → 세션 · 오늘 · 이번 달, 달 파일에 숫자만 · 다시 띄워도 이어짐.
"""
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from voicefront import media
from voicefront.board import Board
from voicefront.front import VoiceRuntime
from voicefront.inbox import VoiceInbox
from voicefront.tools import FactoryTools, Session
from voicefront.usage import UsageMeter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import cost as cost_mod  # noqa: E402

KST = timezone(timedelta(hours=9))


def tools_for(state, now, repos_file):
    t = FactoryTools(Board(state, now=now, repos_file=repos_file), VoiceInbox(state / "voice-inbox.jsonl", now=now),
                     Session("me@example.invalid"), reply_wait_secs=0.1)
    sent = []
    t.on_event = sent.append
    return t, sent


# ---- 주소 · 영상 꼴 ---------------------------------------------------------------------------------
def test_url_helpers():
    assert media.clean_url("https://github.com/o/r/pull/12).") == "https://github.com/o/r/pull/12)"  # 괄호는 URL_RE 가 끊음
    assert media.clean_url("javascript:alert(1)") is None and media.clean_url("file:///etc/passwd") is None
    assert media.clean_url("https://a.example/" + "x" * 3000) is None
    assert media.urls_in({"md": "PR https://github.com/o/r/pull/12 · [영상](https://youtu.be/AbCdEfGhIjK).", "n": 3}) == [
        "https://github.com/o/r/pull/12", "https://youtu.be/AbCdEfGhIjK"]
    assert media.youtube_id({"id": "dEmoAAA-0_1", "label": "데모"}) == "dEmoAAA-0_1"
    assert media.youtube_id({"id": "bad id!", "url": "https://www.youtube.com/watch?v=AbCdEfGhIjK&t=3"}) == "AbCdEfGhIjK"
    assert media.youtube_id({"id": "<script>"}) is None


# ---- 영상 ----------------------------------------------------------------------------------------
async def test_show_video_picks_from_ledger_and_asks_when_many(state, now, repos_file):
    t, sent = tools_for(state, now, repos_file)
    r = await t.call("show_video", {"key": "login-fix", "kind": "demo"})
    assert r["ok"] and r["video"] == "x1" and r["say"] == "데모 틀었어요."
    assert sent[-1] == {"type": "video", "id": "x1", "key": "notes/login-fix", "label": "데모", "title": sent[-1]["title"]}
    r = await t.call("show_video", {"key": "login-fix"})  # 데모 · 설명 둘 — 되묻기
    assert r["ok"] is False and "2편" in r["say"] and "어느 걸 틀까요" in r["say"] and len(sent) == 1
    r = await t.call("show_video", {"key": "login-fix", "index": 2})
    assert r["ok"] and r["video"] == "x2"
    r = await t.call("show_video", {"key": "mobile-tabs", "kind": "explain"})  # 이름표 없는 영상 하나
    assert r["ok"] is False and "설명 영상이 없어요" in r["say"]
    r = await t.call("show_video", {"key": "milestone-trip"})
    assert r["ok"] is False and "아직 영상이 없어요" in r["say"]
    t.on_event = None  # MCP 등 화면이 없는 곳
    assert (await t.call("show_video", {"key": "login-fix", "kind": "demo"}))["ok"] is False


# ---- 주소 열기 ----------------------------------------------------------------------------------
async def test_open_link_only_ledger_or_seen_urls(state, now, repos_file):
    t, sent = tools_for(state, now, repos_file)
    r = await t.call("open_link", {"key": "mobile-tabs", "which": "pr"})
    assert r["ok"] and sent[-1] == {"type": "open", "url": "https://example.invalid/pr/261", "label": "PR #261"}
    # 엔진이 지어낸 주소 · 문서 글에 섞인 아무 주소 — 이 세션에 나온 적 없음 → 거절
    r = await t.call("open_link", {"url": "https://evil.example/steal"})
    assert r["ok"] is False and r["code"] == "not-allowed" and len(sent) == 1
    assert (await t.call("open_link", {"url": "javascript:alert(1)"}))["ok"] is False
    # 도구 결과에 나온 주소는 열 수 있다(change_detail 의 PR · 영상)
    d = await t.call("change_detail", {"key": "mobile-tabs"})
    assert d["pr_url"] == "https://example.invalid/pr/261"
    r = await t.call("open_link", {"url": "https://example.invalid/v/x9"})
    assert r["ok"] and sent[-1]["url"] == "https://example.invalid/v/x9"
    # 오케스트레이터 알림에 나온 주소도
    t.note_urls({"md": "튜토리얼: https://docs.example.invalid/tutorial/3"}, "say")
    assert (await t.call("open_link", {"url": "https://docs.example.invalid/tutorial/3"}))["ok"]
    # 여럿이면 되묻기 · 없는 종류
    r = await t.call("open_link", {"key": "login-fix"})
    assert r["ok"] is False and "어느 걸 열까요" in r["say"] and len(r["choices"]) == 2
    r = await t.call("open_link", {"key": "login-fix", "which": "pr"})
    assert r["ok"] is False and "PR가 없어요" in r["say"]


# ---- 비용 ----------------------------------------------------------------------------------------
ROW = {"kind": "response", "in_text": 1200, "in_audio": 300, "in_cached_text": 800, "in_cached_audio": 0, "out_text": 40, "out_audio": 140}


def test_meter_uses_bench_prices_and_keeps_today_and_month(tmp_path):
    day1 = datetime(2026, 12, 19, 10, 0, tzinfo=KST)
    m = UsageMeter(tmp_path, "gpt-realtime-2.1", "gpt-realtime-whisper", "gpt-transcribe", now=lambda: day1)
    usd = m.add(dict(ROW))
    want = cost_mod.estimate([ROW], "gpt-realtime-2.1", 1.0)["parts"]
    assert usd == pytest.approx(sum(v for k, v in want.items() if k not in ("transcribe", "retranscribe")))
    m.add({"kind": "transcribe", "seconds_est": 30.0, "model": "gpt-realtime-whisper"})  # 말 감지 길이로 분당 단가
    m.add({"kind": "retranscribe", "seconds": 6.0, "model": "gpt-transcribe"})
    snap = m.snapshot()
    assert snap["session_usd"] == pytest.approx(usd + 0.5 * 0.017 + 0.1 * 0.0045, abs=1e-6)
    assert snap["today_usd"] == snap["month_usd"] == snap["session_usd"]
    assert snap["tokens"] == {"audio_in": 300, "audio_out": 140, "text_in": 1200, "text_out": 40, "image_in": 0, "cached_in": 800}
    assert snap["price_checked"] == "2026-12-19" and snap["estimate"] is True and snap["transcribe_min"] == pytest.approx(0.6)
    f = tmp_path / "usage-2026-12.jsonl"
    rows = [json.loads(x) for x in f.read_text().splitlines()]
    assert len(rows) == 3 and oct(f.stat().st_mode & 0o777) == "0o600"
    assert all(set(r) <= {"at", "day", "kind", "mode", "model", "usd", "seconds", *ROW} for r in rows)  # 숫자만(글 없음)
    assert {r["mode"] for r in rows} == {"realtime"}  # 방식 칸(음성 입력 · 실시간 대화 — local-dictation)
    # 다시 띄움 — 오늘 · 이번 달은 이어지고 이번 대화는 0 부터
    m2 = UsageMeter(tmp_path, "gpt-realtime-2.1", now=lambda: day1)
    assert m2.session_usd == 0 and m2.today_usd == pytest.approx(snap["today_usd"]) and m2.month_usd == pytest.approx(snap["month_usd"])
    # 다음 날 — 오늘은 0, 이번 달은 이어짐
    m3 = UsageMeter(tmp_path, "gpt-realtime-2.1", now=lambda: day1 + timedelta(days=1))
    assert m3.today_usd == 0 and m3.month_usd == pytest.approx(snap["month_usd"])
    # 단가 없는 모델 — 0 으로 셈하고 그렇다고 알림
    assert UsageMeter(tmp_path / "x", "no-such").snapshot()["priced"] is False


def test_picture_reading_is_counted_apart(tmp_path):
    """띄운 그림에 적힌 글을 읽은 값 — 읽은 모델의 단가로, 대화 모델의 토큰 · 응답 수와 섞지 않는다."""
    now = lambda: datetime(2026, 12, 30, 10, 0, tzinfo=KST)  # noqa: E731
    m = UsageMeter(tmp_path, "gpt-realtime-2.1-mini", now=now)
    usd = m.add({"kind": "picture-read", "model": "gpt-6.1-terra", "in_text": 2600, "in_cached_text": 600, "in_written_text": 1000, "out_text": 40})
    assert usd == pytest.approx((1000 * 1.0 + 600 * 0.05 + 1000 * 1.25 + 40 * 5.0) / 1e6)
    snap = m.snapshot()
    assert (snap["read_usd"], snap["reads"], snap["responses"], snap["image_usd"], snap["tokens"]["text_in"]) == (usd, 1, 0, 0.0, 0)
    assert snap["session_usd"] == snap["month_usd"] == usd == UsageMeter(tmp_path, "x", now=now).month_usd
    [row] = [json.loads(x) for x in (tmp_path / "usage-2026-12.jsonl").read_text().splitlines()]
    assert row["model"] == "gpt-6.1-terra" and row["kind"] == "picture-read" and "seconds" not in row


def test_realtime_transcribe_usage_without_seconds_gets_speech_length(state, tmp_path):
    from voicefront import realtime_engine
    from voicefront.config import Config

    llm = realtime_engine.build(Config(state_dir=state, voice_dir=tmp_path / "v", engine="openai-realtime"), "sk-test", [])
    got = []
    llm.on_usage = got.append
    llm.speech_started_at["i9"], llm.speech_stopped_at["i9"] = 100.0, 102.5
    llm._on_server_message(json.dumps({"type": "conversation.item.input_audio_transcription.completed", "item_id": "i9",
                                       "transcript": "응", "usage": {"type": "tokens", "input_tokens": 20, "output_tokens": 3}}))
    assert got[-1]["kind"] == "transcribe" and got[-1]["seconds_est"] == 2.5 and "seconds" not in got[-1]


@pytest.fixture
def usage_cfg(cfg):
    from voicefront.config import FAKE_USAGE_SAMPLE

    cfg.fake_usage = dict(FAKE_USAGE_SAMPLE)
    return cfg


async def started(cfg):
    rt = VoiceRuntime(cfg, "me@example.invalid")
    sent = []
    rt.rtvi_on = True

    async def capture(data):
        sent.append(data)

    rt.emit = capture
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt, sent


async def test_fake_usage_accumulates_on_chip_and_survives_restart(usage_cfg):
    from voicefront.realtime_engine import usage_row

    one = UsageMeter(usage_cfg.voice_dir / "probe", "gpt-realtime-2.1").row_cost({"kind": "response", **usage_row(usage_cfg.fake_usage)})
    rt, sent = await started(usage_cfg)
    try:
        await asyncio.sleep(0.1)
        assert [m for m in sent if m["type"] == "usage"][0]["session_usd"] == 0  # 연결하자마자 칩(오늘 · 이번 달)
        n = len(rt.bot_lines)
        await rt.user_says("지금 뭐 돌고 있어?")
        await rt.wait_bot(n + 1, 8)
        await asyncio.sleep(0.2)
        u = [m for m in sent if m["type"] == "usage"][-1]
        resp = rt.usage_meter.responses
        assert resp >= 1 and u["session_usd"] == pytest.approx(one * resp) and u["today_usd"] == pytest.approx(one * resp)
        assert u["tokens"]["audio_out"] == 140 * resp and u["model"] == "gpt-realtime-2.1"
        first_total = u["today_usd"]
    finally:
        await rt.stop()
    rt2, sent2 = await started(usage_cfg)  # 앞단을 다시 띄움(같은 기록 폴더)
    try:
        await asyncio.sleep(0.1)
        u2 = [m for m in sent2 if m["type"] == "usage"][0]
        assert u2["session_usd"] == 0 and u2["today_usd"] == pytest.approx(first_total) and u2["month_usd"] == pytest.approx(first_total)
    finally:
        await rt2.stop()


async def test_video_and_link_in_fake_flow(cfg):
    rt, sent = await started(cfg)
    try:
        n = len(rt.bot_lines)
        await rt.user_says("로그인 수정 데모 영상 보여 줘")
        await rt.wait_bot(n + 1, 8)
        await asyncio.sleep(0.1)
        [v] = [m for m in sent if m["type"] == "video"]
        assert v["id"] == "x1" and rt.bot_lines[-1]["text"] == "데모 틀었어요."
        await rt.user_says("모바일 탭 PR 열어 줘")
        await rt.wait_bot(n + 2, 8)
        await rt.user_says("(시험) 지어낸 주소 열어 줘")
        await rt.wait_bot(n + 3, 8)
        await asyncio.sleep(0.1)
        opens = [m for m in sent if m["type"] == "open"]
        assert [o["url"] for o in opens] == ["https://example.invalid/pr/261"]
        assert "열지 않았어요" in rt.bot_lines[-1]["text"]
    finally:
        await rt.stop()


def test_meter_rolls_today_and_month_while_running(tmp_path):
    t = [datetime(2026, 12, 31, 23, 59, tzinfo=KST)]
    m = UsageMeter(tmp_path, "gpt-realtime-2.1", now=lambda: t[0])
    a = m.add(dict(ROW))
    t[0] = datetime(2027, 1, 1, 0, 1, tzinfo=KST)  # 띄워 둔 채 자정 · 새 달
    snap = m.snapshot()
    assert snap["today_usd"] == 0 and snap["month_usd"] == 0 and snap["session_usd"] == pytest.approx(a)
    b = m.add(dict(ROW))
    assert m.today_usd == pytest.approx(b) and m.month_usd == pytest.approx(b) and (tmp_path / "usage-2027-01.jsonl").exists()
    # 13달 넘은 달 파일은 지움
    (tmp_path / "usage-2025-11.jsonl").write_text("{}\n")
    UsageMeter(tmp_path, "gpt-realtime-2.1", now=lambda: t[0])
    assert not (tmp_path / "usage-2025-11.jsonl").exists() and (tmp_path / "usage-2026-12.jsonl").exists()


async def test_research_urls_are_not_openable(state, now, repos_file):
    """조사(바깥에서 모은 글)에 나온 주소는 「이 대화에 나온 주소」로 세지 않는다."""
    import json as _j

    p = state / "scout.json"
    d = _j.loads(p.read_text(encoding="utf-8"))
    next(iter(d["items"].values()))["summary"] += " 자세히: https://outside.example/inject"
    p.write_text(_j.dumps(d, ensure_ascii=False), encoding="utf-8")
    t, sent = tools_for(state, now, repos_file)
    r = await t.call("research_items", {})
    assert "https://outside.example/inject" in _j.dumps(r, ensure_ascii=False)
    r = await t.call("open_link", {"url": "https://outside.example/inject"})
    assert r["ok"] is False and r["code"] == "not-allowed" and not sent
