#!/usr/bin/env python3
"""tech-spike 스크립트 단위 시험 — 가짜 Chrome · 가짜 Gemini API · 가짜 codex 로 인자와 파일 꼴을 본다.

  python3 -m unittest discover -s .claude/skills/tech-spike/tests -v      (작업 공간 루트에서)

진짜 공용 Chrome · 진짜 codex · 네트워크는 쓰지 않는다(진짜 실행에서 알게 된 것은 SKILL.md 「알게 된 것」).
작업 공간의 .env · 환경 변수(CHROME_DEBUG_PORT · GEMINI_AUTHUSER · TECH_SPIKE_FORBIDDEN_PORTS)에 기대지 않는다.
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
GDR = os.path.join(SCRIPTS, "gemini_deep_research.py")
CODEX = os.path.join(SCRIPTS, "codex_opinion.sh")
NEW = os.path.join(SCRIPTS, "new_spike.sh")
FINISH = os.path.join(SCRIPTS, "finish_spike.sh")
REC = os.path.join(SCRIPTS, "spike_record.py")
WORKSPACE = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))   # tests → tech-spike → skills → .claude → 작업 공간
GEMINI_ENVS = ("GEMINI_API_KEY", "CHROME_DEBUG_PORT", "GEMINI_AUTHUSER", "TECH_SPIKE_FORBIDDEN_PORTS")


def rd(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def wr(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def load_gdr():
    spec = importlib.util.spec_from_file_location("gdr_under_test", GDR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Server:
    """작은 HTTP 서버(스레드) — handler(method, path, headers, body) → (상태, dict|str)."""

    def __init__(self, handler):
        outer = self
        self.calls = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _do(self, method):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode() if n else ""
                outer.calls.append((method, self.path, dict(self.headers), body))
                code, out = handler(method, self.path, self.headers, body)
                data = (json.dumps(out) if isinstance(out, (dict, list)) else str(out)).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self._do("GET")

            def do_PUT(self):
                self._do("PUT")

            def do_POST(self):
                self._do("POST")

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def fake_chrome():
    def h(method, path, headers, body):
        if path == "/json/version":
            return 200, {"Browser": "FakeChrome/1.0"}
        if path.startswith("/json/new"):
            if method != "PUT":
                return 405, "use PUT"
            return 200, {"id": "MINE-1", "webSocketDebuggerUrl": "ws://127.0.0.1/devtools/page/MINE-1"}
        if path.startswith("/json/close/"):
            return 200, "Target is closing"
        return 404, {"error": "unexpected " + path}
    return Server(h)


class FakePage:
    """탭 웹소켓 대역 — JSLIB 함수 이름별로 정해 둔 답을 준다."""

    def __init__(self, sc):
        self.sc = sc
        self.inserted = []
        self.calls = []
        self.selected = False
        self.sent = False
        self.polls = 0

    def call(self, method, **p):
        self.calls.append(method)
        return {}

    def navigate(self, url):
        self.calls.append("navigate " + url)

    def insert_text(self, text):
        self.inserted.append(text)

    def close(self):
        self.calls.append("ws-close")

    def try_js(self, name, **a):
        if self.sc.get("flaky") and name == "progress" and self.polls < 2 and not getattr(self, "_flaked", 0) > 1:
            self._flaked = getattr(self, "_flaked", 0) + 1
            return None                                  # 페이지가 잠깐 응답하지 않음
        return self.js(name, **a)

    def js(self, name, **a):
        self.calls.append("js:" + name)
        sc = self.sc
        if name == "state":
            if not sc.get("logged_in", True):
                return {"href": "https://accounts.google.com/v3/signin", "host": "accounts.google.com",
                        "loggedIn": False, "editor": False, "signIn": True}
            return {"href": "https://gemini.google.com/u/0/app", "host": "gemini.google.com",
                    "loggedIn": True, "editor": True, "signIn": False}
        if name == "toolSelected":
            return self.selected
        if name == "clickLabel":
            return True
        if name == "clickMenu":
            if "Deep Research" in a["labels"] and sc.get("dr_available", True):
                self.selected = True
                return True
            return "도구 더보기" in a["labels"]
        if name in ("closeMenus", "focusEditor"):
            return True
        if name == "editorText":
            return "".join(self.inserted)
        if name == "clickSend":
            self.sent = True
            return True
        if name == "clickStart":
            return "연구 시작" if self.sent else None
        if name == "progress":
            self.polls += 1
            if sc.get("never_finish") or self.polls <= sc.get("report_after", 3):
                return {"stop": True, "export": False, "panel": False, "mdLen": 900, "key": "plan", "status": "조사 중",
                        "href": "https://gemini.google.com/u/0/app/abc"}
            return {"stop": False, "export": True, "panel": True, "mdLen": 3000, "key": "report",
                    "status": "완료", "href": "https://gemini.google.com/u/0/app/abc"}
        if name == "extract":
            body = "## 요약\n\n부분" if sc.get("never_finish") else "# 제목\n\nFTS5 는 …[1]\n\n```\n# 코드 주석\n```\n\n| 엔진 | 시간 |\n| --- | --- |\n| FTS5 | 1분 |"
            self.extract_args = a
            return {"markdown": body, "title": "FTS5 대 Tantivy", "footnotes": 1, "maxFootnote": 1,
                    "sources": [{"url": "https://example.org/bench", "title": "벤치 글 — example.org"},
                                {"url": "https://example.com/tantivy", "title": "새 창에서 열기"}],
                    "unused": [{"url": "https://example.net/x", "title": "안 쓴 글"}],
                    "href": "https://gemini.google.com/u/0/app/abc"}
        if name == "snapshot":
            return {"href": "x", "tags": {}, "buttons": [], "menu": []}
        raise AssertionError("모르는 js " + name)


class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "out", "gemini.md")
        self.mod = load_gdr()
        self.mod.WORKSPACE_ENV = os.path.join(self.tmp, "workspace.env")     # 작업 공간의 진짜 .env 를 읽지 않게(없는 파일)
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        for k in GEMINI_ENVS:
            os.environ.pop(k, None)

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_main(self, *argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = self.mod.main(list(argv))
        return rc, err.getvalue()

    def base_args(self, port):
        return ["--question", "SQLite FTS5 와 Tantivy 색인 속도", "--out", self.out, "--port", str(port),
                "--env-file", os.path.join(self.tmp, "none.env"), "--speed", "0.001", "--poll-sec", "1",
                "--debug-dir", os.path.join(self.tmp, "dbg")]

    # ---- 인자 ----
    def test_args(self):
        self.assertEqual(self.run_main("--out", self.out)[0], 2)                       # 질문 없음
        with mock.patch.dict(os.environ, {"TECH_SPIKE_FORBIDDEN_PORTS": "9100, 9101"}):
            self.assertEqual(self.run_main("--question", "q", "--out", self.out, "--port", "9101")[0], 2)   # 거절한 포트
        with mock.patch.dict(os.environ, {"TECH_SPIKE_FORBIDDEN_PORTS": "9100,x"}):
            self.assertEqual(self.run_main("--question", "q", "--out", self.out, "--port", "9200")[0], 2)   # 목록이 잘못됨
        with mock.patch.dict(os.environ, {"CHROME_DEBUG_PORT": "abc"}):
            self.assertEqual(self.run_main("--question", "q", "--out", self.out)[0], 2)                      # 포트가 숫자가 아님
        self.assertEqual(self.run_main("--question-file", "/nope.md", "--out", self.out)[0], 2)
        self.assertEqual(self.run_main("--question", "설계: ‹채움: 결정›", "--out", self.out)[0], 2)   # 덜 찬 brief
        self.assertEqual(self.run_main("--question", "q", "--out", self.out, "--mode", "api",
                                       "--env-file", "/nope.env")[0], 3)                # api 인데 키 없음

    def test_no_route(self):
        rc, err = self.run_main("--question", "q", "--out", self.out, "--port", "1", "--env-file", "/nope.env")
        self.assertEqual(rc, 3)
        self.assertIn("Chrome 을 띄우지 않는다", err)

    def test_no_port_configured(self):
        rc, err = self.run_main("--question", "q", "--out", self.out, "--env-file", "/nope.env")
        self.assertEqual(rc, 3)                                                 # 키도 포트도 없으면 쓸 길이 없음
        self.assertIn("CHROME_DEBUG_PORT 가 없음", err)
        envf = os.path.join(self.tmp, "ph.env")
        wr(envf, "CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT>\n")                     # 아직 자리표시자면 없는 것
        rc, err = self.run_main("--question", "q", "--out", self.out, "--env-file", envf)
        self.assertEqual(rc, 3)
        self.assertIn("CHROME_DEBUG_PORT 가 없음", err)

    # ---- API 길 ----
    def test_api_path(self):
        seen = {"get": 0}

        def h(method, path, headers, body):
            if method == "POST" and path == "/v1beta/interactions":
                return 200, {"id": "itr-1", "status": "in_progress"}
            if method == "GET" and path == "/v1beta/interactions/itr-1":
                seen["get"] += 1
                if seen["get"] < 2:
                    return 200, {"id": "itr-1", "status": "in_progress"}
                return 200, {"id": "itr-1", "status": "completed", "steps": [
                    {"type": "thought", "content": [{"type": "text", "text": "생각"}]},
                    {"type": "model_output", "content": [{"type": "text", "text": "# 보고서\n\n본문 [1]",
                                                          "annotations": [{"type": "url_citation", "url": "https://a.example/x",
                                                                           "title": "A", "start_index": 0, "end_index": 3},
                                                                          {"type": "url_citation", "url": "https://a.example/x", "title": "A"}]}]}]}
            return 404, {}
        srv = Server(h)
        try:
            self.mod.API_BASE = "http://127.0.0.1:%d" % srv.port
            envf = os.path.join(self.tmp, ".env")
            with open(envf, "w") as fh:
                fh.write('OTHER=1\nexport GEMINI_API_KEY="sekret-123"\n')
            rc, err = self.run_main("--question", "질문", "--out", self.out, "--env-file", envf,
                                    "--speed", "0.001", "--poll-sec", "0.01")
            self.assertEqual(rc, 0, err)
            post = srv.calls[0]
            self.assertEqual(post[0], "POST")
            hdr = {k.lower(): v for k, v in post[2].items()}
            self.assertEqual(hdr["x-goog-api-key"], "sekret-123")
            self.assertEqual(hdr["api-revision"], self.mod.API_REVISION)
            body = json.loads(post[3])
            self.assertEqual(body["agent"], self.mod.API_AGENT)
            self.assertIs(body["background"], True)
            self.assertTrue(body["input"].startswith("질문"))
            text = rd(self.out)
            self.assertIn("- 길: api · deep-research-preview-04-2026", text)
            self.assertIn("본문 [1]", text)
            self.assertNotIn("생각", text)                                     # thought 단계는 빼고
            self.assertEqual(text.count("https://a.example/x"), 1)             # 출처 중복 없앰
            self.assertNotIn("sekret-123", err + text + rd(self.out + ".log"))
        finally:
            srv.close()

    def test_api_failed_status(self):
        def h(method, path, headers, body):
            if method == "POST":
                return 200, {"id": "itr-2", "status": "failed", "errors": [{"message": "quota"}]}
            return 404, {}
        srv = Server(h)
        try:
            self.mod.API_BASE = "http://127.0.0.1:%d" % srv.port
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
                rc, err = self.run_main("--question", "q", "--out", self.out, "--speed", "0.001")
            self.assertEqual(rc, 7)
            self.assertFalse(os.path.exists(self.out))
        finally:
            srv.close()

    # ---- 웹 길(가짜 Chrome) ----
    def web(self, sc, *extra):
        chrome = fake_chrome()
        pages = []

        def factory(ws):
            self.assertEqual(ws, "ws://127.0.0.1/devtools/page/MINE-1")         # 내 탭의 웹소켓에만 붙는다
            p = FakePage(sc)
            pages.append(p)
            return p
        self.mod.Page = factory
        try:
            rc, err = self.run_main(*(self.base_args(chrome.port) + list(extra)))
        finally:
            chrome.close()
        paths = [(m, p) for m, p, _, _ in chrome.calls]
        return rc, err, paths, pages

    def assert_only_my_tab(self, paths):
        news = [p for m, p in paths if p.startswith("/json/new")]
        closes = [p for m, p in paths if p.startswith("/json/close/")]
        self.assertEqual(len(news), 1, paths)
        self.assertEqual(closes, ["/json/close/MINE-1"], paths)
        self.assertFalse([p for m, p in paths if p.startswith("/json/list") or p.startswith("/json/activate")], paths)

    def test_web_happy(self):
        rc, err, paths, pages = self.web({"report_after": 3})
        self.assertEqual(rc, 0, err)
        self.assert_only_my_tab(paths)
        page = pages[0]
        self.assertEqual(len(page.inserted), 1)
        self.assertTrue(page.inserted[0].startswith("SQLite FTS5 와 Tantivy 색인 속도"))
        self.assertIn("한국어로", page.inserted[0])                            # 기본 부탁 글
        self.assertIn("navigate https://gemini.google.com/u/0/app", page.calls)     # 기본 계정 번호 0
        text = rd(self.out)
        self.assertTrue(text.startswith("# Gemini 딥리서치 — FTS5 대 Tantivy"))
        for want in ("- 길: web · gemini.google.com Deep Research(u/0)", "- 참조: https://gemini.google.com/u/0/app/abc",
                     "## 질문", "> SQLite FTS5 와 Tantivy 색인 속도", "## 보고서", "| FTS5 | 1분 |",
                     "## 출처 — 보고서에서 사용된 소스 (본문 [n] = n번)", "1. [벤치 글 — example.org](https://example.org/bench)",
                     "2. [https://example.com/tantivy](https://example.com/tantivy)",      # 화면 숨김 글은 제목으로 안 씀
                     "## 찾았지만 보고서에 쓰지 않은 소스", "- [안 쓴 글](https://example.net/x)",
                     "### 제목", "FTS5 는 …[1]", "# 코드 주석", "걸린 시간:"):
            self.assertIn(want, text)
        self.assertNotIn("한국어로 써 주세요", text.split("## 보고서")[0])     # 파일의 질문은 원문 그대로
        self.assertNotIn("\n# 제목", text)                                      # 본문 제목은 두 단계 내림
        self.assertIn("찾았지만 사용되지 않은 소스", page.extract_args["unused"])

    def test_web_survives_flaky_progress(self):
        rc, err, paths, pages = self.web({"report_after": 2, "flaky": True})
        self.assertEqual(rc, 0, err)
        self.assert_only_my_tab(paths)

    def test_web_no_suffix_and_authuser(self):
        rc, err, paths, pages = self.web({}, "--no-suffix", "--authuser", "2")
        self.assertEqual(rc, 0, err)
        self.assertEqual(pages[0].inserted, ["SQLite FTS5 와 Tantivy 색인 속도"])
        self.assertIn("navigate https://gemini.google.com/u/2/app", pages[0].calls)

    def test_web_port_and_authuser_from_env(self):
        chrome = fake_chrome()
        pages = []

        def factory(ws):
            p = FakePage({})
            pages.append(p)
            return p
        self.mod.Page = factory
        envf = os.path.join(self.tmp, "ws.env")
        wr(envf, "CHROME_DEBUG_PORT=%d\nGEMINI_AUTHUSER=4\n" % chrome.port)
        try:
            with mock.patch.dict(os.environ, {"GEMINI_AUTHUSER": "3"}):       # 환경 변수가 .env 보다 앞
                rc, err = self.run_main("--question", "q", "--out", self.out, "--env-file", envf,
                                        "--speed", "0.001", "--poll-sec", "1")
            self.assertEqual(rc, 0, err)
            self.assertIn("navigate https://gemini.google.com/u/3/app", pages[0].calls)
            wr(envf, "CHROME_DEBUG_PORT=%d\nTECH_SPIKE_FORBIDDEN_PORTS=%d\n" % (chrome.port, chrome.port))
            rc, err = self.run_main("--question", "q", "--out", self.out, "--env-file", envf)
            self.assertEqual(rc, 2)                                              # .env 의 거절 목록도 읽음
        finally:
            chrome.close()
        self.assertEqual([p for m, p, _, _ in chrome.calls if p.startswith("/json/new")], ["/json/new?about:blank"])

    def test_web_login_missing(self):
        rc, err, paths, pages = self.web({"logged_in": False})
        self.assertEqual(rc, 4)
        self.assertIn("로그인하지 않고 멈춤", err)
        self.assert_only_my_tab(paths)
        self.assertEqual(pages[0].inserted, [])

    def test_web_tool_missing(self):
        rc, err, paths, pages = self.web({"dr_available": False})
        self.assertEqual(rc, 5)
        self.assert_only_my_tab(paths)
        self.assertTrue(os.listdir(os.path.join(self.tmp, "dbg")))         # 화면 요약을 남김
        self.assertEqual(pages[0].inserted, [])

    def test_web_timeout_writes_partial(self):
        rc, err, paths, pages = self.web({"never_finish": True}, "--timeout-min", "0.00001")
        self.assertEqual(rc, 6)
        self.assert_only_my_tab(paths)
        self.assertIn("--resume-url https://gemini.google.com/u/0/app/abc", err)
        text = rd(self.out)
        self.assertIn("(중간까지만)", text)

    def test_web_resume_skips_sending(self):
        rc, err, paths, pages = self.web({"report_after": 0}, "--resume-url", "https://gemini.google.com/u/0/app/abc")
        self.assertEqual(rc, 0, err)
        self.assertEqual(pages[0].inserted, [])
        self.assertNotIn("js:clickSend", pages[0].calls)

    def test_jslib_parses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node 없음")
        r = subprocess.run([node, "-e", "new Function('return ' + require('fs').readFileSync(0, 'utf8'))"],
                           input=self.mod.JSLIB, text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)


FAKE_CODEX = r'''#!/usr/bin/env python3
import json, os, sys, time
a = sys.argv[1:]
st0, dn = os.fstat(0), os.stat("/dev/null")
rec = {"argv": a, "stdin_devnull": st0.st_rdev == dn.st_rdev and st0.st_ino == dn.st_ino}
with open(os.environ["FAKE_CODEX_REC"], "w") as fh: json.dump(rec, fh, ensure_ascii=False)
mode = os.environ.get("FAKE_CODEX_MODE", "ok")
if mode == "sleep": time.sleep(30)
if mode == "fail": print("boom", file=sys.stderr); sys.exit(1)
out = a[a.index("-o") + 1]
with open(out, "w") as fh: fh.write("## 한 줄 판정\n조건부 가능 — 가짜\n\n## 반대 의견\n- 하나\n")
print("done")
'''


class CodexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        p = os.path.join(self.bin, "codex")
        with open(p, "w") as fh:
            fh.write(FAKE_CODEX)
        os.chmod(p, 0o755)
        self.ctx = os.path.join(self.tmp, "ctx.md")
        with open(self.ctx, "w") as fh:
            fh.write("# 우려: 1백만 건 색인\n\n- Q1 색인 10분 안?\n")
        self.out = os.path.join(self.tmp, "o", "codex.md")
        self.rec = os.path.join(self.tmp, "rec.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_sh(self, *args, mode="ok", path=None, extra_env=None):
        env = dict(os.environ, FAKE_CODEX_REC=self.rec, FAKE_CODEX_MODE=mode,
                   PATH=path or (self.bin + os.pathsep + "/usr/bin:/bin"))
        env.pop("TECH_SPIKE_CODEX_MODEL", None)
        env.update(extra_env or {})
        t = time.time()
        r = subprocess.run(["/bin/bash", CODEX] + list(args), env=env, capture_output=True, text=True, timeout=60)
        return r, time.time() - t

    def test_ok_args_and_file(self):
        r, _ = self.run_sh(self.ctx, self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads(rd(self.rec))
        a = rec["argv"]
        self.assertEqual(a[0], "exec")
        self.assertEqual(a[a.index("-m") + 1], "gpt-6-astra")
        self.assertEqual(a[a.index("-s") + 1], "read-only")
        self.assertIn("--skip-git-repo-check", a)
        self.assertIn('model_reasoning_effort="high"', a)
        self.assertIn("tech-spike-codex.", a[a.index("-C") + 1])    # 빈 임시 폴더(끝나면 지움) — 제품 저장소를 뒤지지 않게
        self.assertIn("1백만 건 색인", a[-1])                    # 맥락이 지시 글에 들어감
        self.assertIn("## 반대 의견", a[-1])
        self.assertTrue(rec["stdin_devnull"], "stdin 이 /dev/null 이어야 함")
        text = rd(self.out)
        self.assertTrue(text.startswith("# codex 독립 의견 — 우려: 1백만 건 색인"))
        self.assertIn("- 모델: gpt-6-astra · 추론 high · 읽기 전용(-s read-only)", text)
        self.assertIn("- 맥락 파일: /", text)                     # 절대 경로
        self.assertIn("조건부 가능 — 가짜", text)
        self.assertTrue(os.path.exists(self.out + ".log"))
        self.assertEqual(r.stdout.strip(), self.out)

    def test_model_env_cd_effort(self):
        r, _ = self.run_sh(self.ctx, self.out, "--cd", self.tmp, "--effort", "medium",
                           extra_env={"TECH_SPIKE_CODEX_MODEL": "gpt-x"})
        self.assertEqual(r.returncode, 0, r.stderr)
        a = json.loads(rd(self.rec))["argv"]
        self.assertEqual(a[a.index("-m") + 1], "gpt-x")
        self.assertEqual(a[a.index("-C") + 1], self.tmp)
        self.assertIn('model_reasoning_effort="medium"', a)

    def test_fail_and_timeout_and_missing(self):
        r, _ = self.run_sh(self.ctx, self.out, mode="fail")
        self.assertEqual(r.returncode, 4)
        self.assertFalse(os.path.exists(self.out))
        r, took = self.run_sh(self.ctx, self.out, "--timeout", "1", mode="sleep")
        self.assertEqual(r.returncode, 5)
        self.assertLess(took, 15)
        r, _ = self.run_sh(self.ctx, self.out, path="/usr/bin:/bin")
        self.assertEqual(r.returncode, 3)

    def test_bad_args(self):
        half = os.path.join(self.tmp, "half.md")
        wr(half, "# 우려\n\n‹채움: 설계 발췌›\n")
        for args in ([half, self.out], [], [self.ctx], ["/nope.md", self.out], [self.ctx, self.out, "--timeout", "x"],
                     [self.ctx, self.out, "--effort", "max"], [self.ctx, self.out, "--cd", "/nope"], [self.ctx, self.out, "--zzz"]):
            r, _ = self.run_sh(*args)
            self.assertEqual(r.returncode, 2, args)


class SpikeTests(unittest.TestCase):
    APPROVED = "# 기록 — demo\n\n## 한 일\n\n- 설계를 씀\n\n## 승인\n\n- 2026-12-06T10:01:00+09:00 · proposal · PO · 하윤\n- 2026-12-06T10:03:00+09:00 · design · 아키텍트 · 도현\n"
    REJECTED = "# 기록 — demo\n\n## 승인\n\n- 2026-12-06T10:01:00+09:00 · proposal · PO · 하윤\n- 2026-12-06T10:02:00+09:00 · design · 거절 · 아키텍트 · 도현 · 까닭: 느릴 것 같음\n"

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.ch = os.path.join(self.tmp, "repo", "openspec", "changes", "demo")
        os.makedirs(self.ch)
        wr(os.path.join(self.ch, "proposal.md"), "# 데모\n")
        wr(os.path.join(self.ch, "design.md"), "# 설계\n\n## 결정\n\n- FTS5 를 쓴다\n")
        self.root = os.path.join(self.tmp, "spikes")
        self.q = os.path.join(self.tmp, "q.md")
        wr(self.q, "- Q1. 1백만 건 색인이 10분 안인가? 가설: 그렇다.\n")
        self.c = os.path.join(self.tmp, "c.md")
        wr(self.c, "1백만 건이면 느리지 않나요?\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sh(self, script, *args, root=None):
        env = dict(os.environ, TECH_SPIKE_ROOT=root or self.root, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run(["/bin/bash", script] + list(args), env=env, capture_output=True, text=True, timeout=60)

    def new(self, *extra):
        return self.sh(NEW, self.ch, "fts-bench", "--date", "20261207", "--at", "2026-12-07 10:00",
                       "--questions", self.q, "--concern", self.c, *extra)

    def test_new_spike_creates_all(self):
        wr(os.path.join(self.ch, "record.md"), self.APPROVED)
        r = self.new()
        self.assertEqual(r.returncode, 0, r.stderr)
        spike = os.path.join(self.root, "demo-fts-bench")
        self.assertTrue(os.path.isdir(os.path.join(spike, ".git")))
        self.assertEqual(subprocess.run(["git", "-C", spike, "remote"], capture_output=True, text=True).stdout.strip(), "")
        self.assertEqual(subprocess.run(["git", "-C", spike, "rev-list", "--count", "HEAD"], capture_output=True, text=True).stdout.strip(), "1")
        self.assertEqual(subprocess.run(["git", "-C", spike, "status", "--porcelain"], capture_output=True, text=True).stdout, "")
        readme = rd(os.path.join(spike, "README.md"))
        self.assertIn("> 1백만 건이면 느리지 않나요?", readme)
        self.assertIn("- Q1. 1백만 건 색인이 10분 안인가?", readme)
        self.assertTrue(os.access(os.path.join(spike, "bench", "env.sh"), os.X_OK))
        report = os.path.join(self.ch, "research", "20261207-fts-bench.md")
        text = rd(report)
        self.assertNotIn("{{", text)
        self.assertIn("# 기술 검증 — fts-bench", text)
        self.assertIn("`%s`" % spike, text)
        self.assertIn("design.md: 승인됨(2026-12-06T10:03:00+09:00 · 아키텍트)", text)
        rec = rd(os.path.join(self.ch, "record.md"))
        self.assertIn("## 연구\n\n- 연구 · 2026-12-07 10:00 · fts-bench · 진행 중 · research/20261207-fts-bench.md\n", rec)
        self.assertTrue(rec.startswith(self.APPROVED.rstrip("\n")))          # 승인 절은 그대로
        self.assertIn("승인된 본문은 고치지 않는다", r.stdout)
        self.assertIn("「## 연구 결과(2026-12-07) — 다시 승인이 필요할 수 있음」", r.stdout)
        # change-board 수집기(작업 공간의 change-board/collector)가 같은 record.md 에서 승인을 그대로 읽는지(있을 때만)
        tu = os.path.join(WORKSPACE, "change-board", "collector")
        if os.path.isfile(os.path.join(tu, "changeboard", "textutil.py")):
            sys.path.insert(0, tu)
            try:
                from changeboard import textutil
                self.assertEqual(set(textutil.parse_approvals(rec)), {"proposal", "design"})
            finally:
                sys.path.remove(tu)
        # 같은 이름 다시 → 3
        self.assertEqual(self.new().returncode, 3)

    def test_root_default_and_tilde(self):
        home = os.path.join(self.tmp, "home")
        os.makedirs(home)
        env = dict(os.environ, HOME=home, GIT_CONFIG_NOSYSTEM="1")
        env.pop("TECH_SPIKE_ROOT", None)
        r = subprocess.run(["/bin/bash", NEW, self.ch, "dflt", "--date", "20261207"], env=env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isdir(os.path.join(home, "spikes", "demo-dflt", ".git")))   # 기본 = ~/spikes
        env["TECH_SPIKE_ROOT"] = "~/sp"                                          # .env 에 ~ 로 적어도
        r = subprocess.run(["/bin/bash", NEW, self.ch, "tld", "--date", "20261207"], env=env, cwd=self.tmp,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isdir(os.path.join(home, "sp", "demo-tld", ".git")))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "~")))          # 글자 그대로의 「~」 폴더를 만들지 않음

    def test_design_states(self):
        r = self.new()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("design.md: 승인 전", r.stdout)
        self.assertTrue(rd(os.path.join(self.ch, "record.md")).startswith("# 기록 — demo\n\n## 연구\n"))
        wr(os.path.join(self.ch, "record.md"), self.REJECTED)
        out = subprocess.run([sys.executable, REC, "design-state", self.ch], capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "승인 전")                               # 거절 줄은 승인이 아님
        os.remove(os.path.join(self.ch, "design.md"))
        out = subprocess.run([sys.executable, REC, "design-state", self.ch], capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "design.md 없음")

    def test_second_spike_appends_to_section(self):
        wr(os.path.join(self.ch, "record.md"), self.APPROVED)
        self.assertEqual(self.new().returncode, 0)
        r = self.sh(NEW, self.ch, "latency", "--date", "20261208", "--at", "2026-12-08 09:00")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = rd(os.path.join(self.ch, "record.md"))
        sec = rec.split("## 연구\n")[1]
        self.assertEqual([l for l in sec.splitlines() if l.startswith("- 연구")],
                         ["- 연구 · 2026-12-07 10:00 · fts-bench · 진행 중 · research/20261207-fts-bench.md",
                          "- 연구 · 2026-12-08 09:00 · latency · 진행 중 · research/20261208-latency.md"])
        self.assertIn("‹채움: 검토자가 적은 우려", rd(os.path.join(self.ch, "research", "20261208-latency.md")))

    def test_refusals(self):
        self.assertEqual(self.sh(NEW, self.ch, "Bad_Name").returncode, 2)
        self.assertEqual(self.sh(NEW, self.ch).returncode, 2)
        arch = os.path.join(self.tmp, "repo", "openspec", "changes", "archive", "2026-12-01-old")
        os.makedirs(arch)
        wr(os.path.join(arch, "proposal.md"), "# 옛\n")
        self.assertEqual(self.sh(NEW, arch, "x").returncode, 2)
        self.assertEqual(self.sh(NEW, self.tmp, "x").returncode, 2)          # change 폴더가 아님
        inrepo = os.path.join(self.tmp, "product")
        os.makedirs(inrepo)
        subprocess.run(["git", "init", "-q", inrepo], check=True)
        r = self.sh(NEW, self.ch, "x", root=os.path.join(inrepo, "spikes"))
        self.assertEqual(r.returncode, 4, r.stderr)                          # 제품 저장소 안에는 만들지 않음

    def test_finish(self):
        self.assertEqual(self.new().returncode, 0)
        report = os.path.join(self.ch, "research", "20261207-fts-bench.md")
        r = self.sh(FINISH, self.ch, "fts-bench", "조건부 가능", "--at", "2026-12-07 12:00")
        self.assertEqual(r.returncode, 4)                                    # 덜 참
        self.assertIn("채우지 않은 자리", r.stderr)
        self.assertEqual(self.sh(FINISH, self.ch, "fts-bench", "아마도").returncode, 2)
        text = rd(report)
        import re
        text = re.sub(r"‹채움[^›]*›", "채움", text)
        text = text.replace("- 결론: 채움 — 채움", "- 결론: 조건부 가능 — 한국어는 trigram 필요")
        wr(report, text)
        spike = os.path.join(self.root, "demo-fts-bench")
        wr(os.path.join(spike, "proto", "a.py"), "print(1)\n")
        r = self.sh(FINISH, self.ch, "fts-bench", "조건부 가능")
        self.assertEqual(r.returncode, 4)                                    # 스파이크에 커밋 안 한 변경
        subprocess.run(["git", "-C", spike, "add", "-A"], check=True)
        subprocess.run(["git", "-C", spike, "-c", "user.name=t", "-c", "user.email=t@l", "commit", "-qm", "proto"], check=True)
        r = self.sh(FINISH, self.ch, "fts-bench", "조건부 가능", "--at", "2026-12-07 12:00")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("record.md(바꿈)", r.stdout)
        rec = rd(os.path.join(self.ch, "record.md"))
        lines = [l for l in rec.splitlines() if l.startswith("- 연구")]
        self.assertEqual(lines, ["- 연구 · 2026-12-07 12:00 · fts-bench · 조건부 가능 · research/20261207-fts-bench.md"])

    def test_finish_stopped_allows_unfilled(self):
        self.assertEqual(self.new().returncode, 0)
        report = os.path.join(self.ch, "research", "20261207-fts-bench.md")
        text = rd(report).replace("- 결론: ‹채움: 가능 | 조건부 가능 | 불가 | 중단›", "- 결론: 중단")
        wr(report, text)
        r = self.sh(FINISH, self.ch, "fts-bench", "중단", "--at", "2026-12-07 11:00")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("- 연구 · 2026-12-07 11:00 · fts-bench · 중단 · research/20261207-fts-bench.md",
                      rd(os.path.join(self.ch, "record.md")))


if __name__ == "__main__":
    unittest.main()
