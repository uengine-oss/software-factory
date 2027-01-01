"""첨삭(판서)이 음성 키 · 구글 드라이브 · 정한 채널 없이도 도는가(aicto-github-editions)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_question_media import picture, post
from voicefront import config as config_mod
from voicefront import review
from voicefront.dictation import DICTATION, REALTIME, modes_for, resolve_mode
from voicefront.engines import check_keys
from voicefront.inbox import VoiceInbox

KEY = "notes/login-fix"
CLI = Path(__file__).resolve().parents[1] / "bin" / "review-feedback"


def test_no_engine_opens_text_and_marks_only(cfg, monkeypatch):
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("VOICE_ENGINE", "none")
    got = config_mod.load()
    check_keys(got)  # 키를 찾지 않는다
    assert modes_for("none") == (DICTATION,)
    cfg.engine = "none"
    for default in (DICTATION, REALTIME):  # 기본 방식을 실시간 대화로 적어 두어도 열 수 없는 방식으로 가지 않는다
        cfg.default_mode = default
        assert resolve_mode(cfg, REALTIME) == DICTATION and resolve_mode(cfg, None) == DICTATION
    assert cfg.model_name == "" and cfg.voice_name == "-"


async def test_no_channel_never_asks_outside(tmp_path, monkeypatch):
    monkeypatch.setenv("VOICE_REVIEW_CHANNELS", "none")
    assert config_mod.load("fake").review_channels == []
    called = []

    async def run(*a, **k):
        called.append(a)
        return 0, b""

    fs = review.FrameSource(tmp_path / "cache", ytdlp="/bin/echo", channels=[])
    monkeypatch.setattr(fs, "_run", run)
    assert await fs.allowed("abc") == (False, None, review.NO_CHANNEL)
    assert await fs._download("abc") is None and fs.timing["abc"]["skipped"] == review.NO_CHANNEL
    assert not called  # 채널도 묻지 않고 받지도 않는다


def test_no_channel_reaches_the_desk(cfg):
    cfg.review_channels = []
    assert review.desk_for(cfg).frames.channels == ()  # 빈 목록이 회사 기본값으로 되돌아가지 않는다


@pytest.mark.parametrize("raw,on", [("", True), ("1", True), ("0", False), ("off", False)])
def test_drive_setting(monkeypatch, raw, on):
    monkeypatch.setenv("VOICE_REVIEW_DRIVE", raw) if raw else monkeypatch.delenv("VOICE_REVIEW_DRIVE", raising=False)
    assert config_mod.load("fake").review_drive is on


def test_marked_pictures_are_told_apart(cfg):
    cfg.local_only = True
    r = post(cfg, [("a.png", picture()), ("b-판서.png", picture())], text="여기를 고쳐 줘", marked="[1, 7, true, \"0\"]")
    row = VoiceInbox(cfg.voice_inbox).find(r.json()["id"])
    assert [a.get("marked") for a in row["attachments"]] == [None, True]
    r = post(cfg, [("a.png", picture())], text="다른 말", marked="{깨짐")
    assert r.status_code == 200  # 어느 것에 표시했는지 읽지 못해도 물은 말과 그림은 넘어간다


def feedback(state, repos_file, row, *args):
    (state / "voice-inbox.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n")
    r = subprocess.run([sys.executable, str(CLI), row["id"], "--state", str(state), "--repos", str(repos_file), *args], capture_output=True, text=True)
    return r, (json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else None)


@pytest.fixture
def files(tmp_path):
    m = tmp_path / "bundle" / "M3"
    m.mkdir(parents=True)
    for n in ("composite.png", "clip.mp4"):
        (m / n).write_bytes(n.encode())
    (tmp_path / "ab12.png").write_bytes(b"shot")
    return tmp_path


def test_feedback_keeps_marks_on_this_computer_without_drive(state, repos_file, files):
    m = files / "bundle" / "M3"
    row = {"at": "2026-12-31T09:00:00+09:00", "who": "me", "text": f"{KEY} 카드 — 제목을 짧게", "id": "V-1231-01", "fp": "f",
           "review": {"bundle": str(m.parent), "change": KEY, "video": "", "label": "화면 판서", "moments": [
               {"id": "M3", "kind": "stage", "at": "보드", "link": "", "change": KEY, "on": ["카드 「로그인」"], "heard": "짧게",
                "composite": str(m / "composite.png"), "clip": str(m / "clip.mp4")}]}}
    dry, _ = feedback(state, repos_file, row, "--here", "--dry-run")
    assert not (state / "feedback-files").exists() and "feedback-files/V-1231-01/M3-composite.png" in dry.stderr
    r, out = feedback(state, repos_file, row, "--here")
    body = Path(out["path"]).read_text(encoding="utf-8")
    assert "판서 그림: 이 컴퓨터의 <장부>/feedback-files/V-1231-01/M3-composite.png" in body and "녹화: 이 컴퓨터의" in body
    assert str(files) not in body and str(state) not in body
    kept = state / "feedback-files" / "V-1231-01"
    assert (kept / "M3-composite.png").read_bytes() == b"composite.png" and (kept / "M3-clip.mp4").stat().st_mode & 0o777 == 0o600


def test_feedback_takes_a_marked_attachment(state, repos_file, files):
    row = {"at": "2026-12-31T09:00:00+09:00", "who": "me", "text": f"[맥락 {KEY}] [글 그대로] 이 단추를 왼쪽으로", "id": "V-1231-02", "fp": "f",
           "kind": "question", "raw": True, "context": KEY,
           "attachments": [{"name": "화면-판서.png", "kind": "image", "path": str(files / "ab12.png"), "size": 4, "marked": True}]}
    r, _ = feedback(state, repos_file, row, "--here")
    assert r.returncode == 1 and "--take" in r.stderr  # 물은 말일 수 있어 부르는 쪽이 정한다
    r, out = feedback(state, repos_file, row, "--here", "--take")
    body = Path(out["path"]).read_text(encoding="utf-8")
    assert out["key"] == KEY and "이 단추를 왼쪽으로" in body
    assert "붙인 그림 「화면-판서.png」 (판서함) · 이 컴퓨터의 <장부>/feedback-files/V-1231-02/ab12.png" in body
    row.pop("context")
    r, _ = feedback(state, repos_file, row, "--here", "--take")
    assert r.returncode == 1 and "--change" in r.stderr
