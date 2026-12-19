"""(v1.4) .claude/tools/change/transcribe.py — 음성 요청을 내려받아 whisper 로 받아쓰기.

transcribe.py 는 이 저장소 밖(오케스트레이터의 공용 도구)에 있다. 없으면 건너뛴다(CHANGEBOARD_TRANSCRIBE 로 다른 자리).
진짜 Google 을 부르지 않는다 — 드라이브 · 토큰 갱신은 이 시험이 띄운 가짜 서버(127.0.0.1), 토큰 자리는 임시 폴더.
받아쓰기 시험은 macOS `say -v Yuna` 로 만든 한국어 음성(→ ffmpeg webm/opus)을 쓴다. say · ffmpeg · whisper 가 없으면 건너뛴다.
"""
import http.server
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

import helpers  # noqa: F401  (작업 공간 .env 를 읽지 않게 — config 보다 먼저)
from changeboard import config

SCRIPT = os.environ.get("CHANGEBOARD_TRANSCRIBE") or os.path.join(config.TOOLS_DIR, "transcribe.py")
HAVE_AUDIO = bool(shutil.which("say") and shutil.which("ffmpeg") and importlib.util.find_spec("whisper"))
SPOKEN = "메모 앱에서 음성으로 검색할 수 있게 해 주세요. 그리고 사용 설명서에도 한 쪽 적어 주세요."
FILE_ID = "VOICEfile0001abcdefghijkl"
FILE_NAME = "음성 요청 2026-12-06 13-05.webm"
TOKEN = "fake-access-token"


def load_module():
    spec = importlib.util.spec_from_file_location("transcribe_tool", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def squash(s):
    return "".join(s.split())


class FakeGoogle:
    """가짜 드라이브(files/<id> 메타 · alt=media) + 가짜 토큰 갱신. 받은 요청을 적어 둔다."""

    def __init__(self, files):
        self.files, self.seen = files, []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                outer.seen.append(("GET", self.path, self.headers.get("Authorization")))
                if self.headers.get("Authorization") != "Bearer " + TOKEN:
                    return self._send(401, b'{"error":{"code":401}}')
                path, _, query = self.path.partition("?")
                fid = path.rsplit("/", 1)[-1]
                f = outer.files.get(fid)
                if not path.startswith("/drive/v3/files/") or not f:
                    return self._send(404, b'{"error":{"code":404,"message":"File not found"}}')
                if "alt=media" in query:
                    return self._send(200, f["bytes"], f["mimeType"])
                return self._send(200, json.dumps({"id": fid, "name": f["name"], "mimeType": f["mimeType"],
                                                   "size": str(len(f["bytes"]))}).encode())

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode()
                outer.seen.append(("POST", self.path, body))
                if "refresh_token=r1" in body:
                    return self._send(200, json.dumps({"access_token": TOKEN, "expires_in": 3600}).encode())
                return self._send(400, b'{"error":"invalid_grant"}')

        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), H)
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@unittest.skipUnless(os.path.isfile(SCRIPT), "transcribe.py 없음")
class TranscribeToolTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = os.path.realpath(tempfile.mkdtemp(prefix="cb-transcribe-"))
        cls.webm = None
        if HAVE_AUDIO:
            aiff = os.path.join(cls.tmp, "x.aiff")
            cls.webm = os.path.join(cls.tmp, FILE_NAME)
            subprocess.run(["say", "-v", "Yuna", SPOKEN, "-o", aiff], check=True, timeout=60)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", aiff, "-c:a", "libopus", "-b:a", "32k", cls.webm],
                           check=True, timeout=60)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="case-", dir=self.tmp)
        self.cfg = os.path.join(self.root, "config")
        os.makedirs(self.cfg)
        self.google = None
        self.env = dict(os.environ, CHANGEBOARD_CONFIG_DIR=self.cfg,
                        CHANGEBOARD_SOURCE_CRED_DIR=os.path.join(self.root, "nocred"),
                        CHANGEBOARD_DRIVE_API="http://127.0.0.1:9/drive/v3", CHANGEBOARD_TOKEN_URI="http://127.0.0.1:9/token")
        self.env.pop("CHANGE_TRANSCRIBE_MODEL", None)

    def tearDown(self):
        if self.google:
            self.google.close()

    def serve(self, files):
        self.google = FakeGoogle(files)
        self.env["CHANGEBOARD_DRIVE_API"] = self.google.url + "/drive/v3"
        self.env["CHANGEBOARD_TOKEN_URI"] = self.google.url + "/token"

    def token(self, **kw):
        tok = {"access_token": TOKEN, "expires_at": time.time() + 3600, "refresh_token": "r1",
               "client_id": "cid.apps.googleusercontent.com", "client_secret": "s"}
        tok.update(kw)
        path = os.path.join(self.cfg, "token.json")
        with open(path, "w") as f:
            json.dump(tok, f)
        return path

    def run_tool(self, *args):
        return subprocess.run([sys.executable, SCRIPT] + list(args), env=self.env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, timeout=600)

    def test_file_id_forms(self):
        m = load_module()
        self.assertEqual(m.file_id_of("https://drive.google.com/file/d/%s/view" % FILE_ID), FILE_ID)
        self.assertEqual(m.file_id_of("https://drive.google.com/file/d/%s/view?usp=drive_link" % FILE_ID), FILE_ID)
        self.assertEqual(m.file_id_of("https://drive.google.com/open?id=%s" % FILE_ID), FILE_ID)
        self.assertEqual(m.file_id_of("https://drive.google.com/uc?export=download&id=%s" % FILE_ID), FILE_ID)
        self.assertEqual(m.file_id_of(FILE_ID), FILE_ID)
        self.assertIsNone(m.file_id_of("https://www.figma.com/file/x"))
        self.assertIsNone(m.file_id_of("짧음"))
        self.assertEqual(m.safe_name("../a/음성", "audio/webm"), "음성.webm")
        self.assertEqual(m.safe_name("x", "audio/mp4"), "x.m4a")
        self.assertEqual(m.safe_name("", "audio/mp4"), "voice.m4a")

    def test_bad_source(self):
        p = self.run_tool("그냥 글", "--out", os.path.join(self.root, "o"))
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("드라이브 주소 · 파일 ID · 로컬 파일", p.stderr)

    def test_no_token(self):
        p = self.run_tool("https://drive.google.com/file/d/%s/view" % FILE_ID, "--out", os.path.join(self.root, "o"))
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertIn("드라이브 토큰이 없어요", p.stderr)

    def test_drive_cannot_see_file(self):
        """drive.file 토큰이 대시보드가 올린 파일을 못 보는 경우(404) — 종료 3 과 다른 길(커넥터 · 브라우저)."""
        self.serve({})
        self.token()
        p = self.run_tool("https://drive.google.com/file/d/%s/view" % FILE_ID, "--out", os.path.join(self.root, "o"))
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertIn("HTTP 404", p.stderr)
        self.assertIn("download_file_content", p.stderr)
        self.assertIn(FILE_ID, p.stderr)
        self.assertEqual(self.google.seen[0][2], "Bearer " + TOKEN)

    @unittest.skipUnless(HAVE_AUDIO, "say · ffmpeg · whisper 가운데 없는 것이 있음")
    def test_local_file_medium(self):
        """로컬 파일(say -v Yuna → webm/opus) → whisper medium · ko → 화면 · transcript.txt · 음성 사본."""
        out = os.path.join(self.root, "out")
        p = self.run_tool(self.webm, "--out", out)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("whisper medium · ko", p.stderr)
        text = p.stdout.strip()
        for word in ("음성으로검색", "설명서"):
            self.assertIn(word, squash(text))
        with open(os.path.join(out, "transcript.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), text)
        self.assertTrue(os.path.isfile(os.path.join(out, FILE_NAME)))
        with open(os.path.join(out, "transcript.json"), encoding="utf-8") as f:
            j = json.load(f)
        self.assertEqual((j["model"], j["language"]), ("medium", "ko"))
        self.assertGreater(j["seconds"], 3)
        self.assertTrue(j["segments"])
        self.assertEqual([x for x in os.listdir(out) if x.endswith(".wav")], [])      # 중간 wav 는 지움

    @unittest.skipUnless(HAVE_AUDIO, "say · ffmpeg · whisper 가운데 없는 것이 있음")
    def test_safari_m4a_converts(self):
        """Safari · iOS 녹음(audio/mp4 → .m4a)도 ffmpeg 가 16kHz 모노 wav 로 바꾼다."""
        m = load_module()
        m4a = os.path.join(self.root, "음성 요청 2026-12-06 13-05.m4a")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", self.webm, "-c:a", "aac", "-b:a", "64k", m4a], check=True, timeout=60)
        wav = os.path.join(self.root, "x.wav")
        m.to_wav(m4a, wav)
        self.assertGreater(m.wav_seconds(wav), 3)
        with self.assertRaises(m.Fail) as cm:
            bad = os.path.join(self.root, "bad.webm")
            with open(bad, "wb") as f:
                f.write(b"not audio")
            m.to_wav(bad, os.path.join(self.root, "y.wav"))
        self.assertEqual(cm.exception.code, 5)

    @unittest.skipUnless(HAVE_AUDIO, "say · ffmpeg · whisper 가운데 없는 것이 있음")
    def test_drive_download_with_refresh(self):
        """가짜 드라이브에서 내려받기 — 만료된 토큰은 메모리에서만 갱신하고 토큰 파일은 그대로(읽기만)."""
        with open(self.webm, "rb") as f:
            data = f.read()
        self.serve({FILE_ID: {"name": FILE_NAME, "mimeType": "audio/webm", "bytes": data}})
        tok = self.token(access_token="old", expires_at=time.time() - 10)
        with open(tok, "rb") as f:
            before = f.read()
        out = os.path.join(self.root, "dl")
        p = self.run_tool("https://drive.google.com/file/d/%s/view" % FILE_ID, "--out", out, "--json", "--model", "base")
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertEqual(r["audio"], os.path.join(out, FILE_NAME))
        with open(r["audio"], "rb") as f:
            self.assertEqual(f.read(), data)
        self.assertTrue(r["text"])
        self.assertEqual(r["transcript"], os.path.join(out, "transcript.txt"))
        self.assertEqual(self.google.seen[0][0], "POST")                                  # 갱신 먼저
        self.assertEqual([s[1].split("?")[1] for s in self.google.seen[1:]],
                         ["fields=id,name,mimeType,size&supportsAllDrives=true", "alt=media&supportsAllDrives=true"])
        with open(tok, "rb") as f:
            self.assertEqual(f.read(), before)                                             # 토큰 파일은 읽기만


if __name__ == "__main__":
    unittest.main()
