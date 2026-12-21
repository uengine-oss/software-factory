#!/usr/bin/env python3
"""로컬 미리 보기. 포트를 저장하고 같은 작업 공간의 서버만 재사용한다.

    python3 install/preview.py [--port 8791]
"""
import argparse
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request
if sys.platform == "win32":  # Windows: 파이프 출력이 cp1252 · cp949 여도 한국어가 죽지 않게(changeboard/textio.py 와 같은 뜻)
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / ".change-board" / "preview"
SITE = HOME / "site"
IDENTITY = hashlib.sha256(str(ROOT).encode()).hexdigest()


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/__ax_preview__":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(IDENTITY.encode())
        else:
            super().do_GET()

    def log_message(self, *args):
        pass  # 문서 주소·요청을 로그로 남기지 않는다


def probe(port):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/__ax_preview__", timeout=1) as res:
            return res.read(256).decode() == IDENTITY
    except (OSError, ValueError, urllib.error.URLError):
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int)
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    HOME.mkdir(parents=True, exist_ok=True)
    port_file = HOME / "port"
    port = args.port if args.port is not None else int(port_file.read_text()) if port_file.exists() else 8791
    if not 1 <= port <= 65535:
        parser.error("포트는 1~65535 범위여야 합니다")
    if args.serve:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(SITE)))
        server.serve_forever()
        return 0
    sys.path.insert(0, str(ROOT / "change-board" / "collector"))
    from changeboard import config
    subprocess.run(["node", str(ROOT / "change-board/dashboard/tools/build.mjs"), str(SITE),
                    "--preview", config.SNAPSHOT_FILE], check=True, stdout=subprocess.DEVNULL)
    if not probe(port):
        with open(HOME / "server.log", "a") as log:
            child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--serve", "--port", str(port)],
                                     stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        for _ in range(30):
            if child.poll() is not None:
                print("미리 보기 포트를 사용할 수 없어요. 다른 서버는 건드리지 않았습니다. --port <다른 포트>로 지정하세요.", file=sys.stderr)
                return 1
            if probe(port):
                break
            time.sleep(0.1)
        else:
            child.terminate()  # 이 명령이 시작한 서버만
            child.wait(timeout=3)
            print("미리 보기 서버를 시작하지 못했어요.", file=sys.stderr)
            return 1
    port_file.write_text(str(port))
    print(f"미리 보기: http://127.0.0.1:{port}/ (다시 열어도 같은 주소)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
