"""대시보드 예시 자료로 fake 앞단 둘(이 맥 · 외부 접속 모양)을 다른 포트 · 임시 장부 · 임시 기록 폴더로 띄운다. 화면 시험과 시연 녹화가 함께 쓴다.

  voice/.venv/bin/python tests/e2e/dash_server.py [대본.json]   → 주소를 찍고 Enter(또는 종료 신호)까지 떠 있음
"""
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

VOICE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(VOICE), str(VOICE / "tests")]
from fixtures.dash_fixture import write_dash_state  # noqa: E402
from voicefront.fake import DEFAULT_SCRIPT  # noqa: E402

def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


REMOTE_LAUNCH = """
import os, sys, asyncio, hmac
sys.path.insert(0, %(voice)r)
import uvicorn
from fastapi import HTTPException
from voicefront import config as cm
from voicefront.app import Front, create_app
cfg = cm.load(os.environ["VOICE_ENGINE"])
front = Front(cfg)
def ident(request):  # 외부 키 확인 대역(진짜는 tunnel_flow 가 시험) — 접속 키만 맞으면 외부 사용자
    if not hmac.compare_digest(request.headers.get("x-voice-key", "").encode(), cfg.access_key.encode()):
        raise HTTPException(401, "키")
    return "remote-user"
front.tunnel.identify = ident
app = create_app(front)
async def wrapped(scope, receive, send):
    if scope["type"] in ("http", "websocket"):
        scope["voice_remote"] = True
    await app(scope, receive, send)
uvicorn.run(wrapped, host="127.0.0.1", port=%(port)d, log_level="warning")
"""


SCRIPT = {
    "칸반 보여 줘": {"call": "show_board", "args": {"view": "kanban"}},
    "답할 물음 화면으로 띄워 줘": {"call": "show_board", "args": {"view": "asks"}},
    "가치 통계 보여 줘": {"call": "show_board", "args": {"view": "values"}},
    "오프라인 맞추기 작업 지금 어떻게 하고 있어?": {"call": "change_detail", "args": {"key": "notes/offline-sync"}},
    "그 작업 자세히 보여 줘": {"call": "show_board", "args": {"view": "detail", "filter": {"key": "notes/offline-sync"}}},
}


@contextmanager
def launch(script: dict | None = None, remote: bool = True, now_ms: int | None = None, cps: str = "9", setup=None, extra_env: dict | None = None):
    tmp = Path(tempfile.mkdtemp(prefix="voice-dash-"))
    state = tmp / "state"
    repos, snap = write_dash_state(state, tmp / "repo", now_ms)
    if setup:  # 시험마다 장부에 더 넣을 것(주간 보고 큐카드 등) — setup(장부 폴더, 저장소 폴더, 스냅숏, repos.json)
        os.environ["CHANGEBOARD_STATE_DIR"], os.environ["CHANGEBOARD_REPOS"] = str(state), str(repos)
        setup(state, tmp / "repo", snap, repos)
    key = "e2e-key-" + os.urandom(4).hex()
    sc = tmp / "script.json"
    sc.write_text(json.dumps({**DEFAULT_SCRIPT, **SCRIPT, **(script or {})}, ensure_ascii=False), encoding="utf-8")
    port, rport, say_port = free_port(), free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "CHANGEBOARD_ATLAS_HOME": str(tmp / "atlas"), "VOICE_ACCESS_KEY": key, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos), "VOICE_FAKE_CPS": cps, "VOICE_FAKE_SCRIPT": str(sc),
           "VOICE_DEFAULT_MODE": "realtime", "VOICE_LOG_DIR": str(tmp / "voice")}
    for k in ("VOICE_ALLOWED_LOGINS", "VOICE_REMOTE_ACTIONS", "VOICE_LOCAL_ONLY", "VOICE_AVATAR_DIR", "VOICE_PERSONA_TTS_URL"):
        env.pop(k, None)
    env.update(extra_env or {})
    log = open(tmp / "server.log", "w")
    procs = [subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)]
    if remote:
        renv = {**env, "VOICE_PORT": str(rport), "VOICE_SAY_PORT": str(free_port()), "VOICE_LOG_DIR": str(tmp / "voice-remote")}
        procs.append(subprocess.Popen([str(VOICE / ".venv" / "bin" / "python"), "-c", REMOTE_LAUNCH % {"voice": str(VOICE), "port": rport}],
                                      env=renv, stdout=log, stderr=subprocess.STDOUT, cwd=str(VOICE)))
    try:
        for p in (port, rport)[: len(procs)]:
            for _ in range(150):
                try:
                    socket.create_connection(("127.0.0.1", p), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("앞단이 뜨지 않음: " + (tmp / "server.log").read_text()[-1500:])
        def restart():
            """앞단을 같은 자리에 다시 띄운다(기억하던 것이 사라짐)."""
            procs[0].terminate()
            procs[0].wait(timeout=15)
            procs[0] = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
            for _ in range(150):
                try:
                    return socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                except OSError:
                    time.sleep(0.2)
            raise RuntimeError("앞단이 다시 뜨지 않음")

        yield {"restart": restart, "tmp": tmp, "state": state, "snapshot": snap, "key": key, "port": port, "rport": rport, "say_port": say_port, "env": env,
               "url": f"http://127.0.0.1:{port}/#k={key}", "remote": f"http://127.0.0.1:{rport}/#k={key}"}
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    extra = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")) if len(sys.argv) > 1 else None
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    with launch(extra) as s:
        print(json.dumps({k: str(v) for k, v in s.items() if k not in ("snapshot", "env")}), flush=True)
        while True:
            time.sleep(1)
