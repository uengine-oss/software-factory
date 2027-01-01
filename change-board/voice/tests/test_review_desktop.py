"""영상 검토 — 데스크톱 앱 길(voice-front-electron-shell-spike · 12-19).

화면이 데스크톱 앱이면(POST /api/review/client {capture: desktop}) 그 사람의 묶음은 영상을 받지 않고(yt-dlp 없음), 장면 사진은 앱이
그 순간 화면을 찍어 올린 것(POST /api/review/frame)을 쓴다. 안 오면 판서만. 브라우저 · 휴대폰(server)은 지금 길 그대로.
"""
import asyncio
import base64
import io
import json

from PIL import Image

from voicefront import review

from test_review import ink_png, needs_ffmpeg, settle  # 같은 시험 도구


def jpeg(color=(200, 40, 40), size=(1280, 720)) -> str:
    im = Image.new("RGB", size, color)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode()


OURS = "UCourChannelExample00001"
OTHER = "UCzzzzzzzzzzzzzzzzzzzzzz"


def gate_ytdlp(tmp_path, channel=OURS, fail_check=False):
    """채널 확인(--skip-download --print)에는 그 채널을 답하고, 받기는 기록만 하고 실패하는 가짜 yt-dlp."""
    exe = tmp_path / "yt-dlp"
    log = tmp_path / "calls.log"
    check = "exit 1" if fail_check else f"echo {channel}; exit 0"
    exe.write_text(f"#!/bin/sh\ncase \"$*\" in *--skip-download*) echo \"CHECK $*\" >> '{log}'; {check};; esac\n"
                   f"echo \"DOWNLOAD $*\" >> '{log}'\nexit 1\n")
    exe.chmod(0o755)
    return exe, log


def calls(log):
    return log.read_text().splitlines() if log.exists() else []


async def test_desktop_client_skips_download_and_uses_the_apps_frame(tmp_path):
    exe, log = gate_ytdlp(tmp_path)
    desk = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=[OURS])
    assert desk.set_client("access-key", "desktop") == "desktop"
    b = desk.start({"id": "QB8Qb0YXIkc", "key": "notes/login-fix", "label": "데모"}, who="access-key")
    assert b.capture == "desktop"
    m = desk.open_moment(b.rid, 47.2, "ink", True, who="access-key")
    desk.set_ink(b.rid, m.id, [{"tool": "circle", "color": "#30d158", "a": [0.39, 0.35], "b": [0.61, 0.65]}], ink_png(), who="access-key")
    desk.set_frame(b.rid, m.id, jpeg(), {"pause": 120, "capture": 35.4, "encode": 20, "total": 190, "x": "no"}, who="access-key")
    await settle(desk)
    assert m.frame is True and m.frame_src == "desktop" and m.frame_ms == {"pause": 120.0, "capture": 35.4, "encode": 20.0, "total": 190.0}
    comp = Image.open(m.dir / "composite.png").convert("RGB")
    assert comp.getpixel((100, 100))[0] > 150  # 앱이 찍은 장면(빨강) 위에
    assert comp.getpixel((640, 250))[1] > 150  # 판서(초록 동그라미 위쪽)
    bj = json.loads((b.dir / "bundle.json").read_text())
    assert bj["capture"] == "desktop"
    assert bj["moments"][0]["frame_source"] == "desktop"
    assert bj["video_source"] == {"source": "desktop", "channel": OURS}  # 우리 채널 — 찍은 장면을 남김
    desk.close_moment(b.rid, m.id, who="access-key")
    await settle(desk, 15)
    got = calls(log)
    assert len(got) == 1 and got[0].startswith("CHECK"), got  # 채널 확인(메타만) 한 번 · 받기 없음
    assert not (tmp_path / "voice" / "review-cache").exists() or not any((tmp_path / "voice" / "review-cache").iterdir())
    assert m.clip in ("ok", "failed")  # 클립은 합성 그림(정지 화면) + 목소리만 — 영상 구간 없음


async def test_desktop_frame_missing_is_ink_only_and_late_frame_redraws(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "CLIENT_FRAME_WAIT", 0.3)
    desk = review.ReviewDesk(tmp_path / "voice", video_file=tmp_path / "없음.mp4")
    b = desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"}, who="w")
    m = desk.open_moment(b.rid, 3, "ink", True, who="w", capture="desktop")
    assert b.capture == "desktop"
    desk.set_ink(b.rid, m.id, [{"tool": "circle", "color": "#30d158", "a": [0.39, 0.35], "b": [0.61, 0.65]}], ink_png(), who="w")
    await settle(desk)
    assert m.frame is False  # 앱이 찍어 올리지 않음 → 판서만(어두운 바탕)
    dark = Image.open(m.dir / "composite.png").convert("RGB").getpixel((100, 100))
    assert max(dark) < 60
    desk.set_frame(b.rid, m.id, jpeg((30, 60, 220)), who="w")  # 늦게 온 장면 사진 → 다시 합성
    await settle(desk)
    assert m.frame is True and Image.open(m.dir / "composite.png").convert("RGB").getpixel((100, 100))[2] > 150


def test_set_frame_checks_input_and_owner(tmp_path):
    async def run():
        desk = review.ReviewDesk(tmp_path / "voice", video_file=tmp_path / "없음.mp4")
        b = desk.start({"id": "x1", "key": "k", "label": "데모"}, who="w")
        m = desk.open_moment(b.rid, 1, "ink", True, who="w", capture="desktop")
        bad = [base64.b64encode(b"\x89PNG....").decode(), "not base64 !!", "", base64.b64encode(b"\xff\xd8garbage").decode()]
        for x in bad:
            try:
                desk.set_frame(b.rid, m.id, x, who="w")
                raise AssertionError("받으면 안 됨")
            except ValueError:
                pass
        try:
            desk.set_frame(b.rid, m.id, jpeg(), who="other")
            raise AssertionError("남의 묶음")
        except KeyError:
            pass
        desk.set_frame(b.rid, m.id, jpeg(size=(640, 360)), who="w")  # 다른 크기 → 영상 크기로
        await settle(desk)
        assert Image.open(m.dir / "frame.jpg").size == (1280, 720)
        try:
            desk.set_client("w", "phone")
            raise AssertionError("모르는 길")
        except ValueError:
            pass
        await settle(desk)

    asyncio.run(run())


async def test_browser_client_keeps_the_download_path(tmp_path):
    exe = tmp_path / "yt-dlp"
    log = tmp_path / "calls.log"
    exe.write_text(f"#!/bin/sh\necho \"$@\" >> '{log}'\nexit 1\n")
    exe.chmod(0o755)
    desk = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=[OURS])
    desk.set_client("phone", "server")
    b = desk.start({"id": "QB8Qb0YXIkc", "key": "k", "label": "데모"}, who="phone")
    assert b.capture == "server"
    task = desk.frames._tasks.get("QB8Qb0YXIkc")
    assert task is not None  # 받기 작업이 떴다
    await asyncio.wait_for(task, 60)
    assert log.exists()  # 브라우저 · 휴대폰은 지금 길(채널 확인 → 받기)


def test_http_client_and_frame(tmp_path, cfg):
    from fastapi.testclient import TestClient

    from voicefront.app import Front, create_app

    cfg.voice_dir = tmp_path / "voice-http"
    cfg.review_video_file = tmp_path / "없음.mp4"
    front = Front(cfg)
    c = TestClient(create_app(front))
    H = {"X-Voice-Key": "k-test"}
    assert c.post("/api/review/client", json={"capture": "desktop"}).status_code == 401
    desk = review.desk_for(cfg)
    with c:
        assert c.post("/api/review/client", json={"capture": "x"}, headers=H).status_code == 400
        r = c.post("/api/review/client", json={"capture": "desktop"}, headers=H)
        assert r.status_code == 200 and r.json()["capture"] == "desktop"

        async def mk():
            return desk.start({"id": "x1", "key": "notes/login-fix", "label": "데모"}, who="access-key")

        b = c.portal.call(mk)
        assert b.capture == "desktop"
        d = c.post("/api/review/moment", json={"rid": b.rid, "t": 2.5, "reason": "ink", "capture": "desktop"}, headers=H).json()
        assert c.post("/api/review/frame", json={"rid": b.rid, "mid": d["mid"], "jpg": "xx"}, headers=H).status_code == 400
        assert c.post("/api/review/frame", json={"rid": b.rid, "mid": "M999", "jpg": jpeg()}, headers=H).status_code == 404
        r = c.post("/api/review/frame", json={"rid": b.rid, "mid": d["mid"], "jpg": jpeg()}, headers=H)
        assert r.status_code == 200 and r.json()["frame"] is True
        for _ in range(100):
            if (desk.moments[d["mid"]].dir / "composite.png").exists():
                break
            c.portal.call(asyncio.sleep, 0.05)
        f = c.get(f"/api/review/file?rid={b.rid}&mid={d['mid']}&what=frame", headers=H)
        assert f.status_code == 200 and f.headers["content-type"] == "image/jpeg"


async def still_moment(tmp_path, ffmpeg=True):
    desk = review.ReviewDesk(tmp_path / "voice", video_file=tmp_path / "없음.mp4")
    if not ffmpeg:
        desk.frames.ffmpeg = None
    desk.set_client("w", "desktop")
    b = desk.start({"id": "x1", "key": "k", "label": "데모"}, who="w")
    m = desk.open_moment(b.rid, 5, "text", False, who="w")
    desk.set_frame(b.rid, m.id, jpeg((20, 160, 90)), who="w")
    await settle(desk)
    desk.close_moment(b.rid, m.id, who="w")
    await settle(desk, 20)
    return m


@needs_ffmpeg
async def test_desktop_moment_while_playing_still_gets_a_clip(tmp_path):
    """보면서 글 · 말한 장면(멈추지 않음)도 받은 영상이 없으면 그 순간 그림 + 목소리 클립."""
    m = await still_moment(tmp_path)
    assert m.clip == "ok" and (m.dir / "clip.mp4").exists()


async def test_without_ffmpeg_the_picture_stays_and_only_the_clip_is_missing(tmp_path):
    m = await still_moment(tmp_path, ffmpeg=False)
    assert m.clip == "failed" and not (m.dir / "clip.mp4").exists() and (m.dir / "composite.png").exists()


async def test_last_connected_screen_decides_the_path(tmp_path):
    """같은 사람이 데스크톱 앱 다음에 브라우저로 붙으면(한 번에 한 연결) 다시 지금 길(server) — 받기를 한다."""
    exe = tmp_path / "yt-dlp"
    log = tmp_path / "calls.log"
    exe.write_text(f"#!/bin/sh\necho \"$@\" >> '{log}'\nexit 1\n")
    exe.chmod(0o755)
    desk = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=[OURS])
    desk.set_client("access-key", "desktop")
    b = desk.start({"id": "QB8Qb0YXIkc", "key": "k", "label": "데모"}, who="access-key")
    assert b.capture == "desktop" and "QB8Qb0YXIkc" not in desk.frames._tasks
    desk.set_client("access-key", "server")  # 브라우저 연결
    assert b.capture == "server"
    b2 = desk.start({"id": "QB8Qb0YXIkc", "key": "k", "label": "데모"}, who="access-key")
    assert b2 is b and b.capture == "server"
    await asyncio.wait_for(desk.frames._tasks["QB8Qb0YXIkc"], 60)
    assert log.exists()


async def test_desktop_frame_of_other_channel_is_not_kept(tmp_path):
    """「우리 채널 영상만」을 데스크톱에도 — 남의 채널 영상은 앱이 찍어 올려도 남기지 않고 판서만."""
    exe, log = gate_ytdlp(tmp_path, channel=OTHER)
    desk = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=[OURS])
    desk.set_client("w", "desktop")
    b = desk.start({"id": "othervid01", "key": "k", "label": "데모"}, who="w")
    m = desk.open_moment(b.rid, 4, "ink", True, who="w")
    desk.set_ink(b.rid, m.id, [{"tool": "circle", "color": "#30d158", "a": [0.39, 0.35], "b": [0.61, 0.65]}], ink_png(), who="w")
    desk.set_frame(b.rid, m.id, jpeg(), who="w")
    await settle(desk)
    assert m.frame is False and not (m.dir / "frame.jpg").exists() and m.client_jpg is None  # 저장도 메모리에도 없음
    assert max(Image.open(m.dir / "composite.png").convert("RGB").getpixel((100, 100))) < 60  # 판서만(어두운 바탕)
    bj = json.loads((b.dir / "bundle.json").read_text())
    assert bj["video_source"] == {"source": "desktop", "channel": OTHER, "skipped": "우리 채널 영상이 아님"}
    assert desk.card(b, m)["frame"] is False and desk.card(b, m)["link"].startswith("https://youtu.be/othervid01?t=4")
    assert all(c.startswith("CHECK") for c in calls(log))  # 받지 않음


async def test_desktop_channel_check_failure_keeps_ink_only_and_is_not_cached(tmp_path):
    exe, log = gate_ytdlp(tmp_path, fail_check=True)
    desk = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=[OURS])
    desk.set_client("w", "desktop")
    b = desk.start({"id": "QB8Qb0YXIkc", "key": "k", "label": "데모"}, who="w")
    m = desk.open_moment(b.rid, 1, "ink", True, who="w")
    desk.set_frame(b.rid, m.id, jpeg(), who="w")
    await settle(desk)
    assert m.frame is False and not (m.dir / "frame.jpg").exists()
    assert b.gate == {"channel": None, "skipped": "채널을 확인하지 못함"}
    m2 = desk.open_moment(b.rid, 2, "text", False, who="w")  # 다음 장면은 다시 확인한다(실패는 남기지 않음)
    desk.set_frame(b.rid, m2.id, jpeg(), who="w")
    await settle(desk)
    assert len([c for c in calls(log) if c.startswith("CHECK")]) == 2


async def test_desktop_channel_is_checked_once_and_cached(tmp_path):
    exe, log = gate_ytdlp(tmp_path)
    desk = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=[OURS])
    desk.set_client("w", "desktop")
    b = desk.start({"id": "QB8Qb0YXIkc", "key": "k", "label": "데모"}, who="w")
    for t in (1, 2, 3):
        m = desk.open_moment(b.rid, t, "text", False, who="w")
        desk.set_frame(b.rid, m.id, jpeg(), who="w")
        await settle(desk)
        assert m.frame is True
    desk2 = review.ReviewDesk(tmp_path / "voice", ytdlp=str(exe), channels=[OURS])  # 앞단을 다시 띄워도(review-channels.json)
    desk2.set_client("w", "desktop")
    b2 = desk2.start({"id": "QB8Qb0YXIkc", "key": "k2", "label": "데모"}, who="w")
    m = desk2.open_moment(b2.rid, 1, "ink", True, who="w")
    desk2.set_frame(b2.rid, m.id, jpeg(), who="w")
    await settle(desk2)
    assert m.frame is True and len(calls(log)) == 1
