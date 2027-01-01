"""실제 로컬 받아쓰기 모델로 한국어 짧은 말(macOS `say -v Yuna`) — 앞단 경로(POST /api/dictation)를 그대로 지난다.

이 맥(Apple Silicon)에 이미 받아 둔 모델이 있어야 하고 GPU 를 잠깐 쓰므로 기본으로는 건너뛴다:
  VOICE_LOCAL_STT_TEST=1 .claude/tools/reclock.sh run stt-test -- .venv/bin/python -m pytest -q tests/test_dictation_local.py
모델은 HF 캐시에서만 읽는다(새로 받지 않음). 소리 파일은 pytest 임시 폴더에만 만든다.
"""
import io
import os
import shutil
import subprocess
import wave

import pytest
from fastapi.testclient import TestClient

from voicefront.app import Front, create_app
from voicefront.dictation import cer

pytestmark = pytest.mark.skipif(os.environ.get("VOICE_LOCAL_STT_TEST") != "1" or not shutil.which("say"),
                                reason="실제 로컬 받아쓰기 시험은 VOICE_LOCAL_STT_TEST=1 일 때만(이 맥 · 모델 캐시 필요)")

K = {"X-Voice-Key": "k-test", "Content-Type": "audio/wav"}
# 음성 입력 모드에서 사람이 하는 짧은 말(측정 틀 script_ko.json 에서 — 한국어만인 말 · 영어 낱말이 든 말)
SAID = [
    ("지금 뭐 돌고 있어?", 0.10),
    ("검수 기다리는 거 있어?", 0.10),
    ("최근에 뭐 들어왔어?", 0.10),
    ("공유 폴더 휴지통 시험 다시 돌려 봐.", 0.15),
]


def say_wav(text: str, tmp_path, rate=16000) -> bytes:
    aiff = tmp_path / "x.aiff"
    out = tmp_path / "x.wav"
    subprocess.run(["say", "-v", "Yuna", "-o", str(aiff), text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{rate}", "-c", "1", str(aiff), str(out)], check=True)
    return out.read_bytes()


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from voicefront.config import Config

    tmp = tmp_path_factory.mktemp("stt")
    cfg = Config(state_dir=tmp / "state", voice_dir=tmp / "voice", engine="fake", access_key="k-test")
    front = Front(cfg)
    st = front.dictation.status()
    if not st["available"]:
        pytest.skip(st["why"])
    return TestClient(create_app(front))


def test_korean_short_utterances(client, tmp_path):
    got = []
    for text, limit in SAID:
        r = client.post("/api/dictation", headers=K, content=say_wav(text, tmp_path))
        assert r.status_code == 200, r.text
        d = r.json()
        got.append((text, d["text"], d["ms"]))
        assert d["model"] == "Whisper large-v3-turbo" and d["quiet"] is False
        assert cer(text, d["text"]) <= limit, (text, d["text"])
    print("\n".join(f"{t} → {h} ({ms}ms)" for t, h, ms in got))


def test_48k_upload_is_resampled(client, tmp_path):
    r = client.post("/api/dictation", headers=K, content=say_wav("물을 것 있어?", tmp_path, rate=48000)).json()
    assert cer("물을 것 있어?", r["text"]) <= 0.4 and r["audio_s"] > 0.5  # 「꺾」으로 듣는 일이 있음(12-19 측정)


def test_silence_is_not_transcribed(client):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 16000 * 2)
    d = client.post("/api/dictation", headers=K, content=buf.getvalue()).json()
    assert d["text"] == "" and d["quiet"] is True  # 무음에서 지어낸 글(「시청해 주셔서 …」)이 나오지 않게
