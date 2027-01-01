"""say 큐 — bin/say · 파일 큐 · 앞단 HTTP 큐."""
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from voicefront.app import Front, create_say_app
from voicefront.sayq import FileSayQueue, make_item

SAY = Path(__file__).resolve().parents[1] / "bin" / "say"


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def run_say(args, state, port):
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_SAY_PORT": str(port)}
    env.pop("VOICE_LOG_DIR", None)
    # 시스템 python3 로 돈다(앞단 가상 환경 없이)
    return subprocess.run(["/usr/bin/python3", str(SAY), *args], env=env, capture_output=True, text=True, timeout=20)


def test_make_item_validation():
    with pytest.raises(ValueError):
        make_item("   ")
    with pytest.raises(ValueError):
        make_item("말", ref="V 1217")
    it = make_item("가" * 1000, ref="V-1217-01", urgent=True)
    assert len(it["text"]) == 600 and it["urgent"] is True and it["id"].startswith("S-")


def test_say_without_front_goes_to_file_queue(state):
    r = run_say(["밀스톤 영상 두 편 올렸어요", "--ref", "V-1217-03", "--urgent"], state, free_port())
    assert r.returncode == 0, r.stderr
    assert "파일 큐에 쌓음" in r.stdout
    q = state / "voice" / "say-queue.jsonl"
    assert oct(q.stat().st_mode & 0o777) == "0o600"
    [item] = FileSayQueue(q).peek()
    assert item["text"] == "밀스톤 영상 두 편 올렸어요" and item["ref"] == "V-1217-03" and item["urgent"] is True


def test_say_usage_errors(state):
    assert run_say(["  "], state, free_port()).returncode == 2
    assert run_say([], state, free_port()).returncode == 2


def test_drain_moves_to_sent_log(tmp_path):
    q = FileSayQueue(tmp_path / "say-queue.jsonl")
    q.push(make_item("하나"))
    q.push(make_item("둘", ref="V-1217-01"))
    got = q.drain(how="opening")
    assert [g["text"] for g in got] == ["하나", "둘"] and q.peek() == []
    sent = [json.loads(x) for x in q.sent_path.read_text().splitlines()]
    assert [s["how"] for s in sent] == ["opening", "opening"]
    q.sent_path.write_text("x\n" * 2100)
    q._trim_sent()
    assert len(q.sent_path.read_text().splitlines()) == 2000


class FakeRuntime:
    alive = True
    tv = None  # 저널 TV 모드에서 연 대화가 아님

    def __init__(self):
        self.got = []
        self.dispatcher = self

    async def submit(self, item):
        self.got.append(item)


@pytest.fixture
def say_server(cfg):
    front = Front(cfg)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(create_say_app(front), host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.1).close()
            break
        except OSError:
            time.sleep(0.05)
    yield front, port
    server.should_exit = True
    th.join(5)


def test_say_via_front(say_server, cfg):
    front, port = say_server
    r = run_say(["세션 없을 때"], cfg.state_dir, port)
    assert r.returncode == 0 and "다음 접속 때 첫마디" in r.stdout
    assert [i["text"] for i in front.file_queue.peek()] == ["세션 없을 때"]
    front.runtime = FakeRuntime()
    r = run_say(["세션 있을 때", "--ref", "V-1217-02"], cfg.state_dir, port)
    assert r.returncode == 0 and "음성 세션에 보냄" in r.stdout
    assert [(i["text"], i["ref"]) for i in front.runtime.got] == [("세션 있을 때", "V-1217-02")]
    assert len(front.file_queue.peek()) == 1


# ---- (12-20 voice-front-concise-replies) 말투: 앞말 없이 결과만 ----
def test_instructions_state_no_preamble_rule():
    from voicefront.prompts import BACKEND_INSTRUCTIONS, FRONT_INSTRUCTIONS

    assert "앞말 없이 결과만" in FRONT_INSTRUCTIONS
    assert "도구를 부르기 전이나 부르는 동안에는 말하지 않는다" in FRONT_INSTRUCTIONS
    assert "한두 문장" in FRONT_INSTRUCTIONS
    # 말이 곧 결과인 기존 약속은 그대로 남는다
    for kept in ("작업 채팅에 물어볼게요", "그건 화면에서 해 주세요", "접수 번호"):
        assert kept in FRONT_INSTRUCTIONS
    assert "앞말을 하지 않고" in BACKEND_INSTRUCTIONS


def test_tool_descriptions_forbid_preamble_and_have_none():
    from voicefront import tools as T
    from voicefront.prompts import NO_PREAMBLE_NOTE

    for name in T.READ_TOOLS + T.STAGE_TOOLS + T.BOARD_TOOLS:
        assert T.TOOL_SPECS[name]["description"].endswith(NO_PREAMBLE_NOTE), name
    # 설명이 앞말을 권하는 문구(예: 「틀어 드릴게요」처럼 한마디)를 들고 있지 않다
    for name, spec in T.TOOL_SPECS.items():
        d = spec["description"].replace(NO_PREAMBLE_NOTE, "")
        assert "드릴게요」처럼" not in d and "찾아볼게요" not in d, name


def test_result_say_has_no_preamble_tone():
    import inspect
    from voicefront import tools as T

    src = inspect.getsource(T)
    assert "틀어 드릴게요" not in src
