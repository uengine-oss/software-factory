#!/usr/bin/env python3
"""AI CTO 켜기 · 끄기 — 보드 옆에서 말이나 글로 묻고, 영상 · 그림에 표시해 고칠 점을 남기는 화면(change-board/voice/). 쓰고 싶을 때만 켠다.

    python3 install/ai_cto.py on [--port 7860] [--no-browser]   처음이면 필요한 것을 받고(약 1GB), 띄우고, 브라우저로 연다
    python3 install/ai_cto.py status [--json]                   켜져 있나 · 주소 · 받아쓰기를 쓸 수 있나
    python3 install/ai_cto.py open                              켜져 있는 화면을 브라우저로
    python3 install/ai_cto.py off                               끈다(남긴 기록은 그대로)
    python3 install/ai_cto.py stt                               로컬 받아쓰기 모델 받기(약 1.6GB · 애플 실리콘 맥)

- 기본값: 이 컴퓨터에서만(127.0.0.1) 열리고, 유료 음성 엔진을 쓰지 않고, 바깥에 아무것도 올리지 않는다. 바꾸는 법은 change-board/voice/README.md 「설정」.
- 맥과 리눅스에서 켜진다. Windows 에서는 아직 쓸 수 없다.
- 켜지 않아도 공장의 나머지는 전과 같다. 컴퓨터를 다시 켜면 꺼져 있으니 on 을 다시 부른다.
- 이 작업 공간이 띄운 것만 끈다. 포트를 다른 프로그램이 쓰고 있으면 건드리지 않고 다음 빈 번호로 연다.
"""
import argparse
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "change-board", "collector"))
from changeboard import config, scheduler  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402

VOICE = os.path.join(ROOT, "change-board", "voice")
sys.path.insert(0, VOICE)
from voicefront import wsenv  # noqa: E402
WINDOWS = os.name == "nt"
PY = os.path.join(VOICE, ".venv", "Scripts" if WINDOWS else "bin", "python.exe" if WINDOWS else "python")
HOST, PORT, TRIES = "127.0.0.1", 7860, 40
ME = "%s install/ai_cto.py" % scheduler.py_cmd()
NO_WINDOWS = "AI CTO 는 아직 Windows 에서 쓸 수 없어요. 맥과 리눅스에서 켜져요. 공장의 나머지는 그대로 쓸 수 있어요"
UV_HELP = "uv 를 설치해요 — 맥: brew install uv · 그 밖: https://docs.astral.sh/uv/getting-started/installation/ → 새 터미널에서 다시 %s on" % ME


def run_file():
    return os.path.join(config.STATE_DIR, "voice", "run.json")


def log_file():
    return os.path.join(config.STATE_DIR, "voice", "front.log")


def ready():
    """가상 환경이 있고 앞단을 불러올 수 있나(값싼 확인 — 실제 불러오기는 띄울 때)."""
    return os.path.isfile(PY)


def health(port, timeout=2):
    try:
        c = http.client.HTTPConnection(HOST, port, timeout=timeout)
        c.request("GET", "/health")
        d = json.loads(c.getresponse().read().decode("utf-8"))
        return d if isinstance(d, dict) and d.get("ok") else None
    except (OSError, ValueError, http.client.HTTPException):
        return None


def running():
    """이 작업 공간이 띄운 앞단 → {pid, port, say_port, engine} | None. 번호만 같은 다른 프로그램은 세지 않는다(기록한 pid 도 살아 있어야 한다)."""
    r = load_json(run_file(), None)
    if not isinstance(r, dict) or not isinstance(r.get("port"), int) or not isinstance(r.get("say_port"), int) or not isinstance(r.get("pid"), int):
        return None
    h = health(r["say_port"])
    return dict(r, engine=h.get("engine")) if h and alive(r["pid"]) else None


def alive(pid):
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"], capture_output=True, text=True, errors="replace").stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def url(r):
    return "http://%s:%d/" % (HOST, r["port"])


def free(port):
    with socket.socket() as s:
        if not WINDOWS:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((HOST, port))
            return True
        except OSError:
            return False


def pick(first, exact):
    """화면 · say 두 자리가 모두 빈 번호. 번호를 정해 주었으면 그 번호만."""
    for p in ([first] if exact else range(first, first + TRIES, 2)):
        if free(p) and free(p + 1):
            return p
    raise SystemExit("빈 포트가 없어요(%d부터) — --port 로 다른 번호를 주세요. 두 자리(번호와 다음 번호)를 써요" % first)


def prepare():
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("AI CTO 에는 uv 가 필요해요. " + UV_HELP)
    print("필요한 것을 받는 중 — 처음에는 몇 분 걸리고 디스크를 약 1GB 써요", flush=True)
    if subprocess.run([uv, "sync", "--frozen", "--no-dev"], cwd=VOICE).returncode or not ready():
        raise SystemExit("받기가 끝나지 않았어요. 위 오류를 고친 뒤 다시 %s on" % ME)


def on(port=None, browser=True, wait=60):
    if WINDOWS:          # 앞단이 POSIX 파일 잠금(fcntl)을 쓴다 — 1GB 를 받은 뒤에 죽지 않게 먼저 알린다
        print(NO_WINDOWS)
        return 1
    r = running()
    if r:
        print("이미 켜져 있어요 — " + url(r))
        return show(r, browser)
    prepare()
    p = pick(port or int(wsenv.value("VOICE_PORT") or PORT), bool(port))
    os.makedirs(os.path.dirname(run_file()), mode=0o700, exist_ok=True)
    env = dict(os.environ, VOICE_PORT=str(p), VOICE_SAY_PORT=str(p + 1), CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_REPOS=config.REPOS_FILE)
    kw = {"creationflags": 0x00000008 | 0x00000200} if WINDOWS else {"start_new_session": True}
    fd = os.open(log_file(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as log:
        proc = subprocess.Popen([PY, "-m", "voicefront.app"], cwd=VOICE, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **kw)
    end = time.time() + wait
    while time.time() < end and proc.poll() is None:
        h = health(p + 1)
        if h:
            r = {"pid": proc.pid, "port": p, "say_port": p + 1, "at": int(time.time())}
            save_json(run_file(), r)
            print("AI CTO 를 켰어요 — %s (이 컴퓨터에서만 · 엔진 %s)" % (url(r), "없음" if h.get("engine") == "none" else h.get("engine")))
            return show(r, browser)
        time.sleep(0.3)
    if proc.poll() is None:
        proc.terminate()
    with open(log_file(), encoding="utf-8", errors="replace") as f:
        raise SystemExit("AI CTO 를 띄우지 못했어요\n" + f.read()[-1200:])


def show(r, browser=True):
    if browser:
        webbrowser.open(url(r))
    return 0


def off(wait=15):
    r = running()
    if not r:
        print("켜져 있지 않아요")
        return 0
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(r["pid"]), "/T", "/F"], capture_output=True)
    else:
        os.kill(r["pid"], 15)
    end = time.time() + wait
    while time.time() < end and health(r["say_port"], 1):
        time.sleep(0.2)
    if health(r["say_port"], 1):
        print("끄지 못했어요 — 프로세스 %d" % r["pid"])
        return 1
    try:
        os.unlink(run_file())
    except OSError:
        pass
    print("껐어요. 남긴 기록은 %s 에 그대로 있어요" % os.path.dirname(run_file()))
    return 0


def stt_state():
    """로컬 받아쓰기 → (쓸 수 있나, 까닭)."""
    import platform
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return False, "애플 실리콘 맥에서만 돼요. 글로 쓰는 것은 어디서든 돼요"
    if not ready():
        return False, "먼저 %s on" % ME
    code = "from voicefront import wsenv, config; wsenv.apply(); from voicefront.dictation import LocalTranscriber as L; print(L(config.load().dictation_stt).why_unavailable())"
    p = subprocess.run([PY, "-c", code], cwd=VOICE, capture_output=True, text=True, errors="replace")
    if p.returncode:
        return False, "확인하지 못함"
    why = p.stdout.strip()
    return not why, why and "모델이 없어요 — %s stt" % ME


def stt():
    ok, why = stt_state()
    if ok:
        print("이미 받아 두었어요")
        return 0
    if not ready() or "stt" not in why:
        print(why)
        return 1
    print("받아쓰기 모델을 받는 중 — 약 1.6GB", flush=True)
    code = ("from voicefront import wsenv, config; wsenv.apply(); from voicefront.dictation import LocalTranscriber as L; from huggingface_hub import snapshot_download as d;"
            "t = L(config.load().dictation_stt); d(t.repo); t.processor and d(t.processor, allow_patterns=['*.json', '*.txt'])")
    if subprocess.run([PY, "-c", code], cwd=VOICE).returncode:
        return 1
    ok, why = stt_state()
    print("받아쓰기를 쓸 수 있어요" if ok else why)
    return 0 if ok else 1


def status(as_json=False):
    r = running()
    ok, why = stt_state() if ready() else (False, "")
    d = {"on": bool(r), "installed": ready(), "url": url(r) if r else "", "engine": (r or {}).get("engine", ""), "dictation": ok, "dictationWhy": why}
    if as_json:
        print(json.dumps(d, ensure_ascii=False))
    else:
        print(("켜져 있어요 — %s (엔진 %s)" % (d["url"], "없음 · 글과 받아쓰기" if d["engine"] == "none" else d["engine"])) if r
              else "꺼져 있어요 — 켜는 법: %s on" % ME)
        if ready():
            print("로컬 받아쓰기: " + ("쓸 수 있음" if ok else why))
    return 0 if r else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("on", "off", "status", "open", "stt"), nargs="?", default="status")
    ap.add_argument("--port", type=int)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "on":
        return on(a.port, not a.no_browser)
    if a.cmd == "off":
        return off()
    if a.cmd == "stt":
        return stt()
    if a.cmd == "open":
        r = running()
        return show(r) if r else status()
    return status(a.json)


if __name__ == "__main__":
    sys.exit(main())
