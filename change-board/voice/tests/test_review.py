"""영상 검토(voice-front-video-review · 12-19) — 검토 묶음 · 장면 사진 · 합성 그림 · 클립 · 맡기기 첨부 · 화면 HTTP.

시험 대역: 유튜브에서 받는 대신 ffmpeg 로 만든 짧은 영상(앞 3초 빨강 · 뒤 3초 파랑)을 모든 영상으로 쓴다(VOICE_REVIEW_VIDEO_FILE).
실제 받기(yt-dlp) 실측은 bench/review_capture.py.
"""
import asyncio
import base64
import io
import json
import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from voicefront import review
from voicefront.board import Board
from voicefront.inbox import VoiceInbox
from voicefront.tools import FactoryTools, Session

FFMPEG = shutil.which("ffmpeg")
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="ffmpeg 가 없으면 영상에서 사진을 뽑거나 녹화를 만들지 못한다 — 없을 때의 동작은 test_without_ffmpeg_… 가 본다")


@pytest.fixture(scope="module")
def video_file(tmp_path_factory) -> Path:
    p = tmp_path_factory.mktemp("vid") / "red-blue.mp4"
    subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=red:s=1280x720:d=3:r=30",
                    "-f", "lavfi", "-i", "color=c=blue:s=1280x720:d=3:r=30",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p)], check=True)
    return p


def ink_png(box=(500, 250, 780, 470), color=(48, 209, 88, 255)) -> str:
    im = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse(box, outline=color, width=10)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


STROKES = [{"tool": "circle", "color": "#30d158", "a": [0.39, 0.35], "b": [0.61, 0.65]},
           {"tool": "arrow", "color": "#ff3b30", "a": [0.62, 0.5], "b": [0.85, 0.5]},
           {"tool": "text", "color": "#ffcc00", "a": [0.7, 0.2], "text": "크게"}]


def mode(p: Path) -> int:
    return stat.S_IMODE(os.stat(p).st_mode)


async def settle(desk, secs=8.0):
    for _ in range(int(secs / 0.05)):
        if not desk.tasks:
            return
        await asyncio.sleep(0.05)


def pixel(path: Path, xy):
    return Image.open(path).convert("RGB").getpixel(xy)


@needs_ffmpeg
async def test_moment_frame_composite_clip_and_modes(tmp_path, video_file):
    desk = review.ReviewDesk(tmp_path / "voice", video_file=video_file)
    b = desk.start({"type": "video", "id": "x1", "key": "notes/login-fix", "label": "데모", "title": "로그인"})
    assert b is not None and review.RID.match(b.rid)
    assert desk.start({"type": "video", "id": "x1", "key": "notes/login-fix"}) is b  # 같은 영상이면 같은 묶음
    m = desk.open_moment(b.rid, 1.2, "ink", True)
    assert m.id == "M1"
    desk.on_audio(b"\x10\x00" * 16000, 16000, 1)  # 1초 사람 소리(그 장면이 열려 있는 동안만 담음)
    desk.set_ink(b.rid, m.id, STROKES, ink_png())
    await settle(desk)
    assert m.frame is True and (m.dir / "frame.jpg").exists()
    r, g, bl = pixel(m.dir / "frame.jpg", (100, 100))
    assert r > 200 and bl < 60  # 1.2초 = 빨강 구간의 장면
    comp = m.dir / "composite.png"
    assert comp.exists()
    assert pixel(comp, (640, 250))[1] > 150 and pixel(comp, (100, 100))[0] > 200  # 판서(초록) + 장면(빨강)
    desk.close_moment(b.rid, m.id)
    await settle(desk, 30)
    assert m.clip == "ok" and (m.dir / "clip.mp4").exists() and (m.dir / "voice.wav").exists()
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json",
                            str(m.dir / "clip.mp4")], capture_output=True, text=True)
    info = json.loads(probe.stdout)
    assert {s["codec_type"] for s in info["streams"]} == {"video", "audio"}
    assert 3.5 < float(info["format"]["duration"]) < 6.5  # 앞 1.2초 영상 + 멈춘 장면 3초 이상
    # 보관: 폴더 0700 · 파일 0600
    assert mode(desk.root) == 0o700 and mode(b.dir) == 0o700 and mode(m.dir) == 0o700
    for f in ("bundle.json", "M1/ink.json", "M1/ink.png", "M1/frame.jpg", "M1/composite.png", "M1/voice.wav", "M1/clip.mp4"):
        assert mode(b.dir / f) == 0o600, f
    data = json.loads((b.dir / "bundle.json").read_text())
    [row] = data["moments"]
    assert row["at"] == "0:01" and row["link"] == "https://youtu.be/x1?t=1" and row["clip"] == "clip.mp4"
    assert [x["tool"] for x in row["ink"]] == ["동그라미", "화살표", "글자"] and row["ink"][0]["box"] == [39, 35, 61, 65]


@needs_ffmpeg
async def test_speech_moment_while_playing_makes_running_clip(tmp_path, video_file):
    desk = review.ReviewDesk(tmp_path / "voice", video_file=video_file)
    b = desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"})
    m = desk.open_moment(b.rid, 2.5, "speech", paused=False)
    desk.on_audio(b"\x20\x00" * 32000, 16000, 1)  # 2초
    desk.close_moment(b.rid, m.id)
    await settle(desk, 30)
    assert m.clip == "ok"
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(m.dir / "clip.mp4")],
                         capture_output=True, text=True).stdout
    assert 2.5 < float(out) < 4.0  # 1초 앞부터 말 2초 동안 흘러가는 영상


async def test_said_attaches_by_time_and_frame_missing_is_ink_only(tmp_path):
    clock = [100.0]
    desk = review.ReviewDesk(tmp_path / "voice", video_file=tmp_path / "없음.mp4", clock=lambda: clock[0])
    b = desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"})
    assert desk.note_user("영상 밖에서 한 말", "voice", 99.0) is None  # 열린 장면이 없음
    m = desk.open_moment(b.rid, 83.4, "ink")
    clock[0] = 101.0
    assert desk.note_user("이 단추를 오른쪽으로", "voice", spoken_at=99.2) is m  # 장면이 열리기 조금 전에 시작한 말
    desk.note_user("글자도 크게", "text")
    clock[0] = 105.0
    desk.close_moment(b.rid, m.id)
    clock[0] = 110.0
    assert desk.note_user("고마워", "voice", 109.0) is None  # 닫힌 뒤의 말
    assert [x["text"] for x in m.texts] == ["이 단추를 오른쪽으로", "글자도 크게"]
    await settle(desk)
    assert m.frame is False
    assert (m.dir / "composite.png").exists()  # 장면 사진이 없어도 판서만으로 합성(어두운 바탕)
    att = desk.attachment([m.id], before=101.5)
    assert att["change"] == "notes/login-fix" and att["moments"][0]["at"] == "1:23"
    assert att["moments"][0]["link"] == "https://youtu.be/x1?t=83"
    assert att["moments"][0]["heard"] == "이 단추를 오른쪽으로 / 글자도 크게"


def test_clean_strokes_takes_shape_only():
    out = review.clean_strokes([
        {"tool": "pen", "color": "#FF3B30", "pts": [[0.1, 0.1], [0.2, "x"], [9, -9]]},
        {"tool": "laser", "color": "#ff3b30", "pts": [[0, 0]]},
        {"tool": "circle", "color": "red", "a": [0, 0], "b": [1, 1]},
        {"tool": "text", "color": "#ffffff", "a": [0.5, 0.5], "text": "  가 \n 나 " + "다" * 200},
        {"tool": "arrow", "color": "#0a84ff", "a": [0.1, 0.1]},
    ])
    assert [s["tool"] for s in out] == ["pen", "text"]
    assert out[0]["color"] == "#ff3b30" and out[0]["pts"] == [[0.1, 0.1], [1.5, -0.5]]
    assert out[1]["text"].startswith("가 나 다") and len(out[1]["text"]) == review.MAX_TEXT
    # 펜 압력은 셋째 값(0~1)으로 남기고, 형광에서는 뺀다
    pr = review.clean_strokes([{"tool": "pen", "color": "#ff3b30", "pts": [[0.1, 0.1, 0.73], [0.2, 0.2, 2], [0.3, 0.3, "x"]]},
                               {"tool": "hl", "color": "#ffcc00", "pts": [[0.1, 0.5, 0.4], [0.4, 0.5, 0.6]]}])
    assert pr[0]["pts"] == [[0.1, 0.1, 0.73], [0.2, 0.2, 1.0], [0.3, 0.3]] and pr[1]["pts"] == [[0.1, 0.5], [0.4, 0.5]]
    d = review.describe_ink(pr)
    assert d[0]["tool"] == "펜" and d[0]["path"] == [[10, 10], [20, 20], [30, 30]] and "path" not in d[1]
    with pytest.raises(ValueError):
        review.clean_strokes([{"tool": "pen"}] * (review.MAX_STROKES + 1))
    with pytest.raises(ValueError):
        review.clean_strokes("nope")


async def test_ids_and_rid_come_from_server_only(tmp_path):
    desk = review.ReviewDesk(tmp_path / "voice", video_file=tmp_path / "없음.mp4")
    assert desk.start({"id": "../../etc", "key": "x"}) is None  # 유튜브 ID 꼴이 아니면 묶음 없음(받지도 않음)
    b = desk.start({"id": "x1", "key": "notes/login-fix"})
    with pytest.raises(KeyError):
        desk.open_moment("20261219-000000-other", 1, "ink")
    m = desk.open_moment(b.rid, 1, "ink")
    with pytest.raises(KeyError):
        desk.set_ink(b.rid, "M99", [], None)
    with pytest.raises(ValueError):
        desk.set_ink(b.rid, m.id, [], base64.b64encode(b"GIF89a....").decode())
    desk.close_moment(b.rid, m.id)
    with pytest.raises(LookupError):
        desk.set_ink(b.rid, m.id, [], None)


def test_old_bundles_and_cache_are_pruned(tmp_path):
    old = tmp_path / "voice" / "review" / "20200101-000000-old"
    old.mkdir(parents=True)
    (old / "bundle.json").write_text("{}")
    cache = tmp_path / "voice" / "review-cache"
    cache.mkdir(parents=True)
    (cache / "x1.mp4").write_bytes(b"0")
    desk = review.ReviewDesk(tmp_path / "voice", log_days=30)
    assert not old.exists() and not (cache / "x1.mp4").exists()
    desk.frames.used["x1"] = time.monotonic() - desk.frames.idle_secs - 1  # 한참 안 씀(켠 지 얼마 안 된 컴퓨터는 monotonic 이 작아 0 으로는 안 된다)
    (cache / "x1.mp4").write_bytes(b"0")
    desk.frames.sweep()
    assert not (cache / "x1.mp4").exists()


async def test_readback_review_then_delegate_attaches_bundle(state, now, repos_file, tmp_path):
    desk = review.ReviewDesk(tmp_path / "voice", video_file=tmp_path / "없음.mp4")
    b = desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"})
    m = desk.open_moment(b.rid, 83.4, "ink")
    sess = Session("me@example.invalid")
    desk.clock = sess.clock
    t = FactoryTools(Board(state, repos_file=repos_file), VoiceInbox(state / "voice-inbox.jsonl", now=now), sess,
                     reply_wait_secs=0)
    t.on_review_check = desk.known
    t.on_review_attach = desk.attachment
    desk.note_user("이 단추를 오른쪽으로", "voice", sess.clock())
    rb = t.readback("notes/login-fix 데모 1:23 — 동그라미 친 단추를 오른쪽으로", "이 단추를 오른쪽으로", ["M1", "M404"])
    assert rb["review"] == ["M1"] and rb["review_missing"] == ["M404"]
    await asyncio.sleep(0.01)
    sess.note_user("응")
    desk.note_user("응", "voice", sess.clock())  # 확인 답은 장면의 받아쓴 말로 넘기지 않음(되읽기 뒤)
    out = await t.delegate(rb["token"])
    assert out["ok"] and "검토 장면 1개" in out["say"]
    [line] = [json.loads(x) for x in (state / "voice-inbox.jsonl").read_text().splitlines()]
    rv = line["review"]
    assert rv["change"] == "notes/login-fix" and rv["video"] == "x1" and rv["bundle"] == str(b.dir)
    [mm] = rv["moments"]
    assert mm["id"] == "M1" and mm["link"] == "https://youtu.be/x1?t=83" and mm["heard"] == "이 단추를 오른쪽으로"
    assert m.receipts == [line["id"]]
    # 넘긴 장면의 그림은 더 그리거나 지워도 바뀌지 않는다 — 이어 그린 것은 새 장면으로 다음에 넘어간다
    for strokes, png in ((STROKES, ink_png()), ([], None)):
        with pytest.raises(LookupError):
            desk.set_ink(b.rid, m.id, strokes, png)
    m2 = desk.open_moment(b.rid, 83.4, "ink")
    desk.set_ink(b.rid, m2.id, STROKES, ink_png())
    assert desk.targets(None) == [m2]
    # 같은 되읽기로 다시 불러도 줄은 하나(지문)
    assert (await t.delegate(rb["token"]))["receipt"] == line["id"]
    assert len((state / "voice-inbox.jsonl").read_text().splitlines()) == 1


async def test_review_notes_without_voice_session(state, now, repos_file):
    t = FactoryTools(Board(state, repos_file=repos_file), VoiceInbox(state / "voice-inbox.jsonl", now=now), Session("mcp:x"))
    assert (await t.call("review_notes", {}))["ok"] is False
    rb = await t.call("readback", {"text": "무언가", "heard": "무언가", "review": ["M1"]})
    assert rb["ok"] and "review" not in rb  # MCP 에는 장면이 없음 — 첨부 없이 보통 되읽기


async def _other_async(desk):
    return desk.start({"id": "y2", "key": "notes/other", "label": "데모"}, who="someone-else")


def test_http_moment_ink_close_file(tmp_path, cfg):
    from fastapi.testclient import TestClient

    from voicefront.app import Front, create_app

    cfg.voice_dir = tmp_path / "voice-http"
    cfg.review_video_file = tmp_path / "없음.mp4"
    front = Front(cfg)
    c = TestClient(create_app(front))
    H = {"X-Voice-Key": "k-test"}
    assert c.post("/api/review/moment", json={"rid": "x", "t": 1}).status_code == 401  # 접속 키 없음
    desk = review.desk_for(cfg)

    async def mk():
        return desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"}, who="access-key")

    # 묶음은 이벤트 고리 안에서 만든다(받기 작업을 띄움) — TestClient 의 고리에서
    with c:
        r = c.post("/api/review/moment", json={"rid": "20261219-000000-nope", "t": 1}, headers=H)
        assert r.status_code == 404
        c.portal.call(mk)
        b = desk.bundles[desk.last_rid]
        r = c.post("/api/review/moment", json={"rid": b.rid, "t": 12.34, "reason": "ink"}, headers=H)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["mid"].startswith("M") and d["at"] == "0:12" and d["link"] == "https://youtu.be/x1?t=12"
        r = c.post("/api/review/ink", json={"rid": b.rid, "mid": d["mid"], "strokes": STROKES, "png": ink_png()}, headers=H)
        assert r.status_code == 200 and r.json()["ink"] == 3
        assert c.post("/api/review/ink", json={"rid": b.rid, "mid": d["mid"], "strokes": "x"}, headers=H).status_code == 400
        for _ in range(100):
            if (desk.moments[d["mid"]].dir / "composite.png").exists():
                break
            c.portal.call(asyncio.sleep, 0.05)
        f = c.get(f"/api/review/file?rid={b.rid}&mid={d['mid']}&what=composite", headers=H)
        assert f.status_code == 200 and f.headers["content-type"] == "image/png"
        assert c.get(f"/api/review/file?rid={b.rid}&mid={d['mid']}&what=../../x", headers=H).status_code == 400
        assert c.get(f"/api/review/file?rid=..%2F..&mid={d['mid']}", headers=H).status_code == 400
        assert c.get(f"/api/review/file?rid={b.rid}&mid={d['mid']}", headers={}).status_code == 401
        # 다른 사람이 연 묶음은 없는 것과 같다(같은 접속 키라도 묶음의 사람이 다르면)
        other = c.portal.call(_other_async, desk)
        assert c.post("/api/review/moment", json={"rid": other.rid, "t": 1}, headers=H).status_code == 404
        assert c.get(f"/api/review/file?rid={other.rid}&mid=M1", headers=H).status_code == 404
        r = c.post("/api/review/close", json={"rid": b.rid, "mid": d["mid"]}, headers=H)
        assert r.status_code == 200 and r.json()["closed"] is True
        assert c.post("/api/review/ink", json={"rid": b.rid, "mid": d["mid"], "strokes": []}, headers=H).status_code == 409


def test_http_video_from_a_board_card_opens_a_bundle(tmp_path, cfg, state):
    """음성 엔진 없이 카드에서 연 영상도 검토 묶음을 받아 판서할 수 있다 — 그 change 의 장부에 있는 영상만."""
    from fastapi.testclient import TestClient

    from voicefront.app import Front, create_app

    cfg.voice_dir = tmp_path / "voice-video"
    cfg.review_video_file = tmp_path / "없음.mp4"
    H = {"X-Voice-Key": "k-test"}
    with TestClient(create_app(Front(cfg))) as c:
        ask = lambda body, h=H: c.post("/api/review/video", json=body, headers=h)  # noqa: E731
        assert ask({"key": "notes/login-fix", "id": "x1"}, {}).status_code == 401
        r = ask({"key": "notes/login-fix", "id": "x1"})
        assert r.status_code == 200, r.text
        rid = r.json()["review"]["rid"]
        b = review.desk_for(cfg).bundles[rid]
        assert (b.key, b.video, b.label, b.who) == ("notes/login-fix", "x1", "데모", "access-key")
        assert ask({"key": "notes/login-fix", "id": "x1"}).json()["review"]["rid"] == rid  # 다시 열면 같은 묶음
        d = c.post("/api/review/moment", json={"rid": rid, "t": 3, "reason": "ink"}, headers=H).json()
        assert d["link"] == "https://youtu.be/x1?t=3"
        for bad in ({"key": "notes/login-fix", "id": "aaaaaaaaaaa"}, {"key": "notes/없는-것", "id": "x1"}, {"id": "x1"}):
            assert ask(bad).status_code == 404


# ---- 실제 Pipecat 파이프라인(fake 엔진 · 기본 대본) ------------------------------------------
async def _started(cfg):
    from voicefront.front import VoiceRuntime

    rt = VoiceRuntime(cfg, "me@example.invalid", rtvi=False)
    events = []
    rt.rtvi_on = True  # 화면 알림을 모아 본다(전송 없이)

    async def emit(d):
        events.append(d)

    rt.emit = emit
    rt.start()
    for _ in range(50):
        if rt.alive:
            break
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.2)
    await rt.kickoff()
    return rt, events


async def _say(rt, text, n_more=1, timeout=8):
    n = len(rt.bot_lines)
    await rt.user_says(text)
    await rt.wait_bot(n + n_more, timeout)
    return [b["text"] for b in rt.bot_lines[n:]]


@needs_ffmpeg
async def test_fake_flow_video_moment_readback_delegate(cfg, tmp_path, video_file):
    cfg.voice_dir = tmp_path / "voice-flow"
    cfg.review_video_file = video_file
    rt, events = await _started(cfg)
    try:
        await _say(rt, "로그인 수정 데모 영상 보여 줘")
        [ev] = [e for e in events if e.get("type") == "video"]
        rid = ev["review"]["rid"]
        desk = review.desk_for(cfg)
        m = desk.open_moment(rid, 4.2, "ink")  # 화면: 판서 시작(멈춤) — 앞단은 엔진에 장면 메모(대답 없음)
        desk.set_ink(rid, m.id, STROKES, ink_png())
        await asyncio.sleep(0.3)
        notes = [r for r in rt.log.rows if r["kind"] == "review-note"]
        assert notes and notes[0]["text"].startswith("[검토 장면 M1 · notes/login-fix 데모 0:04")
        assert all(not u["text"].startswith("[검토 장면") for u in rt.user_lines)  # 메모는 사람 말이 아님
        assert await _say(rt, "이 단추를 오른쪽으로 옮기고 글자를 크게 해 줘", timeout=3) == []  # 소리로 되읽지 않고 카드로
        [card] = [e for e in events if e.get("type") == "readback"]
        assert card["text"] == "notes/login-fix 데모 0:04 — 동그라미 친 단추를 오른쪽으로 · 글자를 크게"
        assert [c["name"] for c in rt.tool_calls][-2:] == ["review_notes", "readback"]
        assert [x["text"] for x in m.texts] == ["이 단추를 오른쪽으로 옮기고 글자를 크게 해 줘"]  # 그 장면의 말
        res = [r for r in rt.tool_results if r["name"] == "review_notes"][-1]["result"]
        assert res["moments"][0]["ink"][0] == {"tool": "동그라미", "color": "초록", "box": [39, 35, 61, 65]}
        assert res["moments"][0]["picture"] == "scene"
        # 확인 전에 앞단 메모가 또 와도(다음 장면) 사람 답으로 세지 않는다 — 「응」 없이 맡길 수 없음
        rt.review.note("[검토 장면 M9 · 시험 — 사람이 한 말이 아님]")
        await asyncio.sleep(0.2)
        out = await _say(rt, "응")
        assert out[0].startswith("맡겼어요. 접수 V-") and "검토 장면 1개" in out[0]
        [line] = [json.loads(x) for x in cfg.voice_inbox.read_text().splitlines()]
        rv = line["review"]
        assert rv["moments"][0]["id"] == "M1" and rv["moments"][0]["link"] == "https://youtu.be/x1?t=4"
        assert rv["moments"][0]["heard"] == "이 단추를 오른쪽으로 옮기고 글자를 크게 해 줘"
        assert Path(rv["moments"][0]["composite"]).exists()
        cards = [e for e in events if e.get("type") == "review-moment" and e.get("receipts")]
        assert cards and cards[-1]["receipts"] == [line["id"]]
        # 새 세션으로 이을 때 넘기는 요약에 검토 장면
        assert any("영상 검토 중: notes/login-fix" in x for x in rt.renewal_summary().splitlines())
    finally:
        await rt.stop()
    await settle(review.desk_for(cfg), 30)
    assert desk.moments["M1"].clip == "ok"  # 세션이 끝나면 열린 장면을 닫고 클립


async def test_review_note_does_not_confirm_a_readback(cfg, tmp_path):
    """되읽기 뒤에 앞단의 검토 메모만 왔으면 delegate 는 거절한다(메모는 사람 말이 아님 — InTap)."""
    cfg.voice_dir = tmp_path / "voice-guard"
    rt, _events = await _started(cfg)
    rt.tools.reply_wait_secs = 0.3
    try:
        rb = rt.tools.readback("시험 일", "시험 일")
        rt.review.note("[검토 장면 M1 · 시험 — 사람이 한 말이 아님]")
        await asyncio.sleep(0.3)
        out = await rt.tools.delegate(rb["token"])
        assert out["ok"] is False and out["code"] == "no-reply"
    finally:
        await rt.stop()


def test_review_feedback_cli_uses_the_dashboard_feedback_function(state, repos_file, tmp_path):
    """오케스트레이터가 검토 줄을 그 change 의 피드백으로 — 대시보드 feedback 과 같은 함수(collector feedback.py).
    열린 change(작업 트리에 record.md)면 「## 피드백」 끝에, 없으면 따로 둠 · 같은 접수 번호는 한 번만 · 이 맥의 경로는 쓰지 않음."""
    import sys as _sys

    wt = tmp_path / "wt"
    rec = wt / "openspec" / "changes" / "login-fix" / "record.md"
    rec.parent.mkdir(parents=True)
    rec.write_text("# 기록 — login-fix\n\n## 시험\n- 통과\n", encoding="utf-8")
    snap = json.loads((state / "snapshot.json").read_text())
    for c in snap["changes"]:
        if c["key"] == "notes/login-fix":
            c["where"]["worktree"] = str(wt)
    (state / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    comp = tmp_path / "b" / "M1" / "composite.png"
    row = {"at": "2026-12-19T21:00:00+09:00", "who": "me", "text": "notes/login-fix 데모 1:23 — 동그라미 친 저장 단추를 오른쪽으로",
           "heard": "이 단추를 오른쪽으로", "id": "V-1219-07", "fp": "f",
           "review": {"bundle": str(tmp_path / "b"), "change": "notes/login-fix", "video": "x1", "label": "데모",
                      "moments": [{"id": "M1", "at": "1:23", "t": 83.4, "link": "https://youtu.be/x1?t=83", "heard": "이 단추를 오른쪽으로",
                                   "composite": str(comp), "clip": str(tmp_path / "b" / "M1" / "clip.mp4")}]}}
    (state / "voice-inbox.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n")
    drive = json.dumps({"files": [{"path": str(comp), "url": "https://drive.google.com/file/d/AAA/view"}]})
    cli = [_sys.executable, str(Path(__file__).resolve().parents[1] / "bin" / "review-feedback"), "V-1219-07", "--state", str(state),
           "--repos", str(repos_file), "--drive", drive]
    r = subprocess.run(cli, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["path"] == str(rec) and out["apart"] is False and out["result"].startswith("피드백 받음 — record.md")
    # 대시보드 「피드백」처럼 검수 대기 카드를 구현 중으로 돌린다 — 단계는 수집기의 returns 가 다음 회차부터 같은 기록으로 셈
    assert out["returned"] is True and out["stage"] == "구현 중"
    back = json.loads((state / "events.json").read_text(encoding="utf-8"))["returned"]["notes/login-fix"]
    assert [(e["by"], e["fp"], e["at"]) for e in back] == [("음성 검토", "V-1219-07", "2026-12-19T21:00:00+09:00")]
    body = rec.read_text(encoding="utf-8")
    assert body.endswith("## 피드백\n\n- 2026-12-19T21:00:00+09:00 — (음성 검토 · V-1219-07) notes/login-fix 데모 1:23 — 동그라미 친 저장 단추를 오른쪽으로\n"
                         "  장면 M1 1:23 https://youtu.be/x1?t=83 · 받아쓴 말: 「이 단추를 오른쪽으로」 · 판서 그림: https://drive.google.com/file/d/AAA/view\n")
    assert str(tmp_path) not in body  # 이 맥의 경로는 쓰지 않음
    r2 = subprocess.run(cli, capture_output=True, text=True)
    assert json.loads(r2.stdout.strip().splitlines()[-1])["result"] == "이미 덧붙임" and rec.read_text(encoding="utf-8") == body
    assert len(json.loads((state / "events.json").read_text(encoding="utf-8"))["returned"]["notes/login-fix"]) == 1
    # 작업 트리가 없으면(끝난 change) 대시보드와 같이 따로 둠
    for c in snap["changes"]:
        if c["key"] == "notes/login-fix":
            c["where"]["worktree"] = str(tmp_path / "없음")
    (state / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    r3 = subprocess.run(cli, capture_output=True, text=True)
    o3 = json.loads(r3.stdout.strip().splitlines()[-1])
    assert o3["apart"] is True and o3["path"] == str(state / "feedback" / "notes__login-fix.md")
    assert (state / "feedback" / "notes__login-fix.md").read_text(encoding="utf-8").startswith("# 피드백 — notes/login-fix\n\n## 피드백\n\n- ")
    # 끝난 change(종료 · 버림)는 작업 트리가 남아 있어도 record.md 에 쓰지 않고 따로 둠(대시보드 v1.19 와 같음)
    for c in snap["changes"]:
        if c["key"] == "notes/login-fix":
            c["where"]["worktree"], c["stage"] = str(wt), "종료"
    (state / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    row["id"] = "V-1219-08"
    (state / "voice-inbox.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n")
    r4 = subprocess.run(cli[:2] + ["V-1219-08"] + cli[3:], capture_output=True, text=True)
    o4 = json.loads(r4.stdout.strip().splitlines()[-1])
    assert o4["returned"] is False  # 끝난 change 는 돌아갈 단계가 없다
    assert o4["ended"] is True and o4["apart"] is True and o4["result"].startswith("피드백 받음 — 끝난 change(종료)")
    assert rec.read_text(encoding="utf-8") == body  # 남은 작업 트리의 record.md 는 그대로


# ---- 우리 채널 영상만 받기 ---------------------------------
FAKE_YTDLP = r'''#!/usr/bin/env python3
"""시험용 yt-dlp 대역 — 영상 ID 로 채널을 정하고(ours* 우리 채널 · other* 남의 채널 · fail* 확인 실패), 받기는 시험 영상을 베낌."""
import os, shutil, sys
args = sys.argv[1:]
vid = args[-1].rsplit("v=", 1)[-1]
with open(os.environ["FAKE_YTDLP_LOG"], "a") as f:
    f.write(("print " if "--print" in args else "download ") + vid + "\n")
if vid.startswith("fail"):
    sys.exit(1)
if "--print" in args:
    print("UCourChannelExample00001" if vid.startswith("ours") else "UCabcdefghijklmnopqrstuv")
    sys.exit(0)
out = args[args.index("-o") + 1].replace("%(id)s", vid).replace("%(ext)s", "mp4")
shutil.copy(os.environ["FAKE_YTDLP_SRC"], out)
'''


@pytest.fixture
def fake_ytdlp(tmp_path, monkeypatch, video_file):
    exe = tmp_path / "bin" / "yt-dlp"
    exe.parent.mkdir()
    exe.write_text(FAKE_YTDLP)
    exe.chmod(0o755)
    log = tmp_path / "ytdlp.log"
    monkeypatch.setenv("FAKE_YTDLP_LOG", str(log))
    monkeypatch.setenv("FAKE_YTDLP_SRC", str(video_file))
    return exe, log


@needs_ffmpeg
async def test_only_our_channel_is_downloaded(tmp_path, fake_ytdlp):
    exe, log = fake_ytdlp
    desk = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=["UCourChannelExample00001"])
    ours = desk.start({"id": "ours1", "key": "notes/login-fix", "label": "데모"})
    m1 = desk.open_moment(ours.rid, 1.0, "ink")
    other = desk.start({"id": "other1", "key": "notes/other", "label": "데모"})
    m2 = desk.open_moment(other.rid, 1.0, "ink")
    desk.set_ink(other.rid, m2.id, STROKES, ink_png())
    fail = desk.start({"id": "fail1", "key": "notes/fail", "label": "데모"})
    m3 = desk.open_moment(fail.rid, 1.0, "ink")
    await settle(desk, 20)
    calls = log.read_text().splitlines()
    # 우리 채널: 채널 확인 → 받음 → 장면 사진
    assert "print ours1" in calls and "download ours1" in calls and m1.frame is True
    assert desk.frames.timing["ours1"]["channel"] == "UCourChannelExample00001"
    # 남의 채널: 확인만 하고 받지 않음 → 판서만(어두운 바탕 + 판서 · 이름표)
    assert "print other1" in calls and "download other1" not in calls and m2.frame is False
    assert desk.frames.timing["other1"]["skipped"] == "우리 채널 영상이 아님"
    assert (m2.dir / "composite.png").exists() and not (m2.dir / "frame.jpg").exists()
    assert pixel(m2.dir / "composite.png", (640, 250))[1] > 150  # 판서(초록)는 남음
    assert json.loads((other.dir / "bundle.json").read_text())["video_source"]["skipped"] == "우리 채널 영상이 아님"
    # 확인 실패(네트워크 · 비공개 등): 받지 않음
    assert "download fail1" not in calls and m3.frame is False
    assert desk.frames.timing["fail1"]["skipped"] == "채널을 확인하지 못함"
    # 확인 결과는 캐시(파일 0600) — 실패는 남기지 않음, 다시 띄워도 다시 묻지 않음
    cache = tmp_path / "voice" / "review-channels.json"
    assert json.loads(cache.read_text()) == {"ours1": "UCourChannelExample00001", "other1": "UCabcdefghijklmnopqrstuv"}
    assert mode(cache) == 0o600
    desk2 = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=["UCourChannelExample00001"])
    n = len(log.read_text().splitlines())
    assert await desk2.frames.channel("ours1") == "UCourChannelExample00001"
    assert len(log.read_text().splitlines()) == n


def test_channels_setting(tmp_path, monkeypatch):
    from voicefront import config as config_mod

    monkeypatch.setenv("VOICE_REVIEW_CHANNELS", "UCabcdefghijklmnopqrstuv, UCourChannelExample00001 ,")
    assert config_mod.load("fake").review_channels == ["UCabcdefghijklmnopqrstuv", "UCourChannelExample00001"]
    monkeypatch.delenv("VOICE_REVIEW_CHANNELS")
    assert config_mod.load("fake").review_channels == []  # 기본: 없음 — 우리 채널을 적어야 장면 사진을 받는다
    assert review.FrameSource(tmp_path / "cache", channels=["UCabcdefghijklmnopqrstuv", "엉터리"]).channels == ("UCabcdefghijklmnopqrstuv",)  # 채널 ID 꼴만


@needs_ffmpeg
async def test_only_the_channels_in_the_setting_are_downloaded(tmp_path, fake_ytdlp):
    fs = review.FrameSource(tmp_path / "cache", ytdlp=str(fake_ytdlp[0]), channels=["UCabcdefghijklmnopqrstuv"])
    assert await fs._download("other2") is not None  # 설정에 넣은 채널이면 받음
    assert await fs._download("ours2") is None


async def test_tool_path_only_sees_own_bundles(tmp_path):
    """도구 길(review_notes · readback 장면 확인 · 맡기기 첨부 · 말 붙이기 · 요약)도 그 세션의 사람이 연 묶음의 장면만(spec-check A1-2)."""
    desk = review.ReviewDesk(tmp_path / "voice", video_file=tmp_path / "없음.mp4")
    a = desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"}, who="me")
    ma = desk.open_moment(a.rid, 5, "ink")
    desk.close_moment(a.rid, ma.id)
    b = desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"}, who="other")  # 같은 영상이라도 사람마다 묶음
    assert b is not a
    mb = desk.open_moment(b.rid, 9, "ink")
    assert desk.note_user("남의 장면에 붙으면 안 됨", "voice", who="me") is not mb and mb.texts == []  # (방금 닫은 내 장면에는 붙을 수 있음)
    assert desk.note_user("내 말", "voice", who="other") is mb
    desk.on_audio(b"\x10\x00" * 160, 16000, 1, who="me")
    assert mb.voice_secs == 0  # 남의 열린 장면에 내 소리를 담지 않음
    assert desk.known([ma.id, mb.id], who="me") == [ma.id]
    res = await desk.notes(None, wait=0, who="me")
    assert [r["id"] for r in res["moments"]] == [ma.id]  # 지정이 없으면 그 사람의 마지막 묶음
    res2 = await desk.notes([mb.id], wait=0, who="me")
    assert res2["ok"] is False  # 남의 장면 id 는 없는 것과 같음
    assert desk.attachment([mb.id], who="me") is None and mb.receipts == []
    att = desk.attachment([ma.id, mb.id], receipt="V-1219-09", who="me")
    assert [x["id"] for x in att["moments"]] == [ma.id] and mb.receipts == []
    assert desk.summary_lines(who="other")[0].startswith("영상 검토 중: notes/login-fix") and mb.id in desk.summary_lines(who="other")[0]
    assert mb.id not in "".join(desk.summary_lines(who="me"))
