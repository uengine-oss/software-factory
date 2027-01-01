import io
import json
from pathlib import Path

import av
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from voicefront.app import Front, create_app
from voicefront.inbox import VoiceInbox


def picture():
    b = io.BytesIO()
    Image.new("RGB", (48, 48), "blue").save(b, format="PNG")
    return b.getvalue()


def movie():
    b = io.BytesIO()
    with av.open(b, "w", format="mp4") as video:
        track = video.add_stream("mpeg4", rate=5)
        track.codec_context.width = track.codec_context.height = 48
        frame = av.VideoFrame.from_image(Image.new("RGB", (48, 48), "red"))
        for packet in track.encode(frame):
            video.mux(packet)
        for packet in track.encode(None):
            video.mux(packet)
    return b.getvalue()


def post(cfg, files, **kwargs):
    c = TestClient(create_app(Front(cfg)), base_url="http://127.0.0.1:7860", client=("127.0.0.1", 4000))
    return c.post("/api/question/media", files=[("media", f) for f in files],
                  headers={"X-Voice-Local":"1","X-Voice-Key":"k-test"}, data=kwargs)


def test_media(cfg):
    cfg.local_only=True
    files=[("../../test.png",picture()), ("sample.mov",movie())]
    r=post(cfg,files,text="무슨 색이야?",sid="same",via="voice",heard="무슨 색")
    assert r.status_code==200, r.text
    row=VoiceInbox(cfg.voice_inbox).find(r.json()["id"])
    assert VoiceInbox(cfg.voice_inbox).is_question(row["id"])
    assert row["kind"]=="question" and row["via"]=="voice" and row["heard"]=="무슨 색"
    assert row["text"].endswith("무슨 색이야?")
    assert [f["kind"] for f in row["attachments"]]==["image","video"]
    for i,item in enumerate(row["attachments"]):
        p=Path(item["path"])
        assert p.parent==cfg.voice_dir/"question-media"
        assert p.read_bytes()==files[i][1] and p.stat().st_mode & 0o777==0o600
    retry=post(cfg,files,text="무슨 색이야?",sid="same",via="voice",heard="무슨 색")
    assert retry.json()["duplicate"] and r.json()["id"]==retry.json()["id"]
    assert len(cfg.voice_inbox.read_text().splitlines())==1


def test_local_only(cfg):
    assert post(cfg,[("p.png",picture())]).status_code==403


def test_default(cfg):
    cfg.local_only=True
    assert post(cfg,[("p.png",picture())]).status_code==200
    assert "첨부 자료" in json.loads(cfg.voice_inbox.read_text())["text"]


def test_a_scene_that_cannot_be_read_counts_as_private(cfg):
    """첨부와 함께 온 주간 보고의 장면을 읽지 못하면 비공개로 친다 — 실시간 대화에 넣지 않는다."""
    cfg.local_only=True
    r=post(cfg,[("p.png",picture())],text="이건 누가 써?",brief="{깨짐")
    assert r.status_code==200 and VoiceInbox(cfg.voice_inbox).is_hushed(r.json()["id"])
    r=post(cfg,[("p.png",picture())],text="이건 언제 써?")
    assert not VoiceInbox(cfg.voice_inbox).is_hushed(r.json()["id"])


@pytest.mark.parametrize("files",[[("x.png",b"bad")],[("v.mp4",b"bad")],[("x.png",b"")],[("x.png",picture())]*6])
def test_invalid(cfg,files):
    cfg.local_only=True
    assert post(cfg,files).status_code==400
    assert not cfg.voice_inbox.exists()
