"""가상 직원 목소리 서버(persona_tts.py) — 모델 없이 가짜 소리로: 조각 전송 · 끊으면 멈춤 · 만들다 실패 · 만드는 중에도 상태 답 · 다른 페이지 막기."""
import asyncio
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest

from voicefront.persona_tts import Gone, Speaker, serve
from voicefront.localvoice import VoiceClient, VoiceError, probe

STEP = b"\x01\x00" * 4800


@pytest.fixture
def server():
    made = []

    def say(text, gone):
        if text == "느리게":  # 바쁜 맥 — 첫 조각이 오기 전에 한참
            for _ in range(200):
                time.sleep(0.02)
                if gone():
                    made.append("그만둠")
                    raise Gone
            yield STEP
        if text == "실패":
            yield STEP
            raise RuntimeError("시험")
        for _ in range(3 if text != "길게" else 100):
            made.append(text)
            time.sleep(0.02)
            yield STEP

    sp = Speaker(lambda: say)
    assert sp.ready.wait(3) and sp.error is None
    made.clear()
    s = serve(sp, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}", made
    s.shutdown()
    s.server_close()


async def test_streams_whole_sound(server):
    url, _ = server
    got = b"".join([p async for p in VoiceClient(url).say("안녕하세요")])
    assert got == STEP * 3


async def test_stops_making_when_listener_leaves_and_health_answers_meanwhile(server):
    url, made = server
    g = VoiceClient(url).say("길게")
    await anext(g)
    assert await probe(url) == ""
    await g.aclose()
    time.sleep(0.5)
    n = len(made)
    assert n < 60
    assert b"".join([p async for p in VoiceClient(url).say("다음")]) == STEP * 3  # 다음 요청이 막히지 않음


async def test_leaving_before_the_first_sound_frees_the_line_at_once(server):
    """바쁜 맥에서는 첫 조각까지 몇 초가 걸린다 — 끼어들면 그것을 기다리지 않고 다음 문장으로(12-30 실제 키 시험: 버린 인사가 3.8초를 막아 「느림」으로 넘어감)."""
    url, made = server
    t = asyncio.create_task(anext(VoiceClient(url).say("느리게")))
    await asyncio.sleep(0.3)
    t.cancel()
    await asyncio.gather(t, return_exceptions=True)
    t0 = time.monotonic()
    assert b"".join([p async for p in VoiceClient(url).say("다음")]) == STEP * 3
    assert time.monotonic() - t0 < 1.0 and "그만둠" in made


async def test_waking_a_voice_that_is_already_awake_makes_nothing(server):
    url, made = server
    await VoiceClient(url).warm()
    assert made == []


async def test_failure_midway_is_not_taken_for_the_end(server):
    url, _ = server
    with pytest.raises(VoiceError) as e:
        async for _ in VoiceClient(url).say("실패"):
            pass
    assert e.value.kind == "broken"


def test_other_pages_and_bad_requests_are_refused(server):
    url, made = server
    assert httpx.post(url + "/say", content="안녕", headers={"Origin": "https://example.com"}).status_code == 403
    assert httpx.post(url + "/say", content="").status_code == 400
    assert httpx.post(url + "/other", content="안녕").status_code == 404
    assert made == []


def test_refuses_to_start_without_reference(tmp_path):
    import os
    env = {k: v for k, v in os.environ.items() if not k.startswith("VOICE_PERSONA")}
    r = subprocess.run([sys.executable, "-m", "voicefront.persona_tts"], cwd=Path(__file__).parents[1], env=env, capture_output=True, text=True)
    assert r.returncode == 2 and "VOICE_PERSONA_REF" in r.stderr


def test_private_face_and_voice_files_are_not_in_the_repository():
    """얼굴 자료 · 기준 녹음은 사내용 — 저장소(와 거기서 뽑는 공장 공개판)에 섞이지 않게."""
    from voicefront.persona import FACE_FILES

    root = Path(__file__).resolve().parents[2]
    names = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.splitlines()
    assert names
    base = [n.rsplit("/", 1)[-1] for n in names]
    assert not [n for n in base if n in FACE_FILES or n.startswith("persona-ref")]
