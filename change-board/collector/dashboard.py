#!/usr/bin/env python3
"""이 컴퓨터의 대시보드 — 구글 시트 · 로그인을 연결하지 않아도 같은 화면에서 요청하고 검수한다. 표준 라이브러리만 쓴다.

  python3 collector/dashboard.py open [--port N] [--no-browser]   꺼져 있으면 띄우고 브라우저로 연다(--no-browser 는 주소만 출력)
  python3 collector/dashboard.py status                           켜져 있는지(꺼져 있으면 종료 코드 1)
  python3 collector/dashboard.py stop                             이 작업 공간의 대시보드만 끈다
  python3 collector/dashboard.py serve [--port N]                 이 창에서 돌린다(Ctrl+C 로 끝냄)

읽는 것은 수집기가 쓴 스냅숏(<상태 폴더>), 쓰는 것은 로컬 사건 길(local-events.jsonl) 하나뿐이다.
이 컴퓨터(127.0.0.1)에서만 받는다. 다른 웹 페이지가 이 화면을 대신 누르지 못하도록 막는 것:
- 주소(Host)가 127.0.0.1 · localhost 의 이 포트가 아니면 거절(이름을 바꿔 들어오는 길)
- 한 번만 쓰는 입장권(10분)으로 들어와 쿠키(HttpOnly · SameSite=Strict)를 받아야 읽을 수 있음. 입장권은 0600 파일의 열쇠를 읽을 수 있는 사람만 받는다
- 보내기는 쿠키에 더해 출처(Origin) · 전용 머리글 · JSON 을 확인
"""
import argparse
import hmac
import http.client
import json
import mimetypes
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from changeboard import VERSION  # noqa: E402
from changeboard import config, localdash, localevents  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402

WEB = os.path.join(os.path.dirname(HERE), "dashboard")
HOST, PORT, PORT_TRIES = "127.0.0.1", 4310, 20
TICKET_SEC, BODY_MAX = 600, 64 * 1024
PARTS = ("atlas", "values", "effort", "pics", "prompts", "constitution", "impact", "specs", "specgraph", "journal", "talk", "tv")
FILES = frozenset(["app.js", "localhost.js"] + [p + e for p in PARTS for e in (".js", ".css")])
CSP = ("default-src 'none'; script-src 'self' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://i.ytimg.com https://drive.google.com https://*.googleusercontent.com; "
       "font-src 'self' data:; connect-src 'self'; media-src 'self' blob:; frame-src https://www.youtube.com https://www.youtube-nocookie.com; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def info_file():
    return os.path.join(config.STATE_DIR, "dashboard.json")


def page():
    with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
        html = f.read()
    if "<!--CB:SOURCE-->" not in html:
        raise RuntimeError("index.html 에 출처 자리가 없어요")
    return html.replace("<!--CB:SOURCE-->", '<script src="localhost.js"></script>')


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def __init__(self, port):
        super().__init__((HOST, port), Handler)
        self.port = self.server_address[1]
        self.key, self.session = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.tickets, self.lock = {}, threading.Lock()
        self.cookie = "cb_local_%d" % self.port      # 쿠키는 포트를 가리지 않으므로 이름에 포트를 넣는다
        self.hosts = {"%s:%d" % (h, self.port) for h in (HOST, "localhost")}

    def new_ticket(self):
        t = secrets.token_urlsafe(24)
        with self.lock:
            self.tickets = {k: v for k, v in self.tickets.items() if v > time.time()}
            self.tickets[t] = time.time() + TICKET_SEC
        return t

    def use_ticket(self, t):
        with self.lock:
            return self.tickets.pop(t, 0) > time.time()


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "change-board", ""
    timeout = 30

    def log_message(self, *a):
        pass

    def out(self, code, body, ctype, extra=()):
        self.send_response(code)
        for k, v in (("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("Content-Security-Policy", CSP),
                     ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Cross-Origin-Resource-Policy", "same-origin")) + tuple(extra):
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, code, obj):
        self.out(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def fail(self, code, msg):
        if urlsplit(self.path).path.startswith("/api/"):
            return self.json(code, {"error": msg})
        self.out(code, msg.encode("utf-8"), "text/plain; charset=utf-8")

    def host_ok(self):
        return self.headers.get("Host", "") in self.server.hosts

    def signed_in(self):
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == self.server.cookie and hmac.compare_digest(v.encode(), self.server.session.encode()):
                return True
        return False

    def key_ok(self):
        return hmac.compare_digest(self.headers.get("X-Dashboard-Key", "").encode(), self.server.key.encode())

    def do_GET(self):
        if not self.host_ok():
            return self.fail(403, "이 컴퓨터의 주소로만 열 수 있어요")
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/open":
            if not self.server.use_ticket(q.get("t", "")):
                return self.fail(403, "한 번 쓴 주소이거나 10분이 지났어요. 터미널에서 python3 change-board/collector/dashboard.py open 을 다시 부르세요.")
            return self.out(303, b"", "text/plain", (("Location", "/"), ("Set-Cookie", "%s=%s; Path=/; HttpOnly; SameSite=Strict" % (self.server.cookie, self.server.session))))
        if u.path == "/favicon.ico":
            return self.out(204, b"", "image/x-icon")
        if not self.signed_in():
            return self.fail(401, "이 화면은 터미널에서 열어요: python3 change-board/collector/dashboard.py open")
        name = u.path[1:]
        try:
            if name in ("", "index.html"):
                return self.out(200, page().encode("utf-8"), "text/html; charset=utf-8")
            if name in FILES:
                with open(os.path.join(WEB, name), "rb") as f:
                    return self.out(200, f.read(), (mimetypes.guess_type(name)[0] or "application/octet-stream") + "; charset=utf-8")
            if name == "api/view":
                return self.json(200, localdash.view())
            if name == "api/docs":
                return self.json(200, {"docs": localdash.docs(q.get("key", ""))})
            if name == "api/atlas":
                return self.json(200, {"doc": localdash.atlas_doc(q.get("repo", ""), q.get("name", ""))})
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            return self.fail(500, "읽지 못했어요 — %s" % type(e).__name__)
        self.fail(404, "없는 주소예요")

    do_HEAD = do_GET

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = -1
        if not self.host_ok() or not 0 <= size <= BODY_MAX:
            self.close_connection = True
            return self.fail(413 if size > BODY_MAX else 403, "받을 수 없는 요청이에요")
        body = self.rfile.read(size)
        if path in ("/api/ticket", "/api/stop"):              # 명령줄에서만 — 0600 파일의 열쇠
            if not self.key_ok():
                return self.fail(403, "열쇠가 맞지 않아요")
            if path == "/api/ticket":
                return self.json(200, {"ticket": self.server.new_ticket(), "version": VERSION})
            self.json(200, {"ok": True})
            return threading.Thread(target=self.server.shutdown, daemon=True).start()
        if path != "/api/events":
            return self.fail(404, "없는 주소예요")
        if not self.signed_in():
            return self.fail(401, "다시 열어 주세요")
        if self.headers.get("Origin", "") not in {"http://" + h for h in self.server.hosts} or self.headers.get("X-Change-Board") != "1" or \
                self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self.fail(403, "이 화면에서 보낸 것이 아니에요")
        try:
            d = json.loads(body.decode("utf-8"))
            key, kind, text = (d.get(k) if isinstance(d.get(k), str) else "" for k in ("key", "kind", "text"))
            if len(text) > localevents.TEXT_MAX:
                return self.fail(400, "글이 너무 길어요(%d자까지)" % localevents.TEXT_MAX)
            row = localevents.row_of(localevents.append(key, kind, text))
        except (ValueError, AttributeError) as e:
            return self.fail(400, str(e) or "읽을 수 없는 요청이에요")
        except OSError as e:
            return self.fail(500, "적지 못했어요 — %s" % type(e).__name__)
        self.json(200, {"row": row})


def call(info, path):
    """켜진 대시보드에 명령줄 요청 하나 → dict. 없거나 다른 프로그램이면 None."""
    try:
        c = http.client.HTTPConnection(HOST, int(info["port"]), timeout=5)
        c.request("POST", path, b"", {"X-Dashboard-Key": str(info["key"]), "Host": "%s:%d" % (HOST, info["port"])})
        r = c.getresponse()
        d = json.loads(r.read().decode("utf-8"))
        return d if r.status == 200 else None
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return None


def make_server(port=None):
    first = port or int(os.environ.get("CHANGEBOARD_DASH_PORT") or PORT)
    for p in ([port] if port else range(first, first + PORT_TRIES)):
        try:
            return Server(p)
        except OSError:
            continue
    raise SystemExit("빈 포트가 없어요(%d부터 %d개) — --port 로 다른 번호를 주세요" % (first, 1 if port else PORT_TRIES))


def serve(port=None):
    srv = make_server(port)
    save_json(info_file(), {"port": srv.port, "pid": os.getpid(), "key": srv.key})
    print("이 컴퓨터의 대시보드: http://%s:%d (여는 법: dashboard.py open)" % (HOST, srv.port), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if (load_json(info_file(), {}) or {}).get("key") == srv.key:
            os.unlink(info_file())
    return 0


def start(port=None, wait=15):
    """뒤에서 띄우고 준비될 때까지 기다린다 → (정보, 입장권 답)."""
    os.makedirs(config.STATE_DIR, exist_ok=True)
    cmd = [sys.executable, os.path.abspath(__file__), "serve"] + (["--port", str(port)] if port else [])
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}   # DETACHED_PROCESS | NEW_PROCESS_GROUP
    with open(os.path.join(config.STATE_DIR, "dashboard.log"), "w", encoding="utf-8") as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **kw)
    end = time.time() + wait
    while time.time() < end and p.poll() is None:
        info = load_json(info_file(), None)
        got = call(info, "/api/ticket") if info else None
        if got:
            return info, got
        time.sleep(0.2)
    with open(os.path.join(config.STATE_DIR, "dashboard.log"), encoding="utf-8", errors="replace") as f:
        raise SystemExit("대시보드를 띄우지 못했어요\n" + f.read()[-500:])


def main(argv=None):
    ap = argparse.ArgumentParser(description="이 컴퓨터의 대시보드(구글 연결 없이)")
    ap.add_argument("cmd", choices=("open", "serve", "status", "stop"), nargs="?", default="open")
    ap.add_argument("--port", type=int)
    ap.add_argument("--no-browser", action="store_true", help="브라우저를 열지 않고 주소만 출력")
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        return serve(a.port)
    info = load_json(info_file(), None)
    if a.cmd == "stop":
        print("껐어요" if info and call(info, "/api/stop") else "켜져 있지 않아요")
        return 0
    got = call(info, "/api/ticket") if info else None
    if a.cmd == "status":
        print("켜져 있어요 — http://%s:%d" % (HOST, info["port"]) if got else "꺼져 있어요 — 여는 법: dashboard.py open")
        return 0 if got else 1
    if got and got.get("version") != VERSION:           # 판을 올린 뒤에는 새 코드로
        call(info, "/api/stop")
        got = None
        time.sleep(0.5)
    if not got:
        info, got = start(a.port)
    url = "http://%s:%d/open?t=%s" % (HOST, info["port"], got["ticket"])
    opened = False if a.no_browser else webbrowser.open(url)
    print("대시보드를 열었어요 — http://%s:%d" % (HOST, info["port"]) if opened else "이 주소를 브라우저에 붙여 넣으세요(한 번 · 10분): " + url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
