"""AI CTO 켜기 · 끄기(install/ai_cto.py)와 설정 읽기(voicefront/wsenv.py) — 앞단을 실제로 띄우지 않는다(uv · 네트워크 없음)."""
import contextlib
import http.server
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

INSTALL = Path(__file__).resolve().parents[1]
ROOT = INSTALL.parent
VOICE = ROOT / "change-board" / "voice"
for p in (INSTALL, ROOT / "change-board" / "collector", VOICE):
    sys.path.insert(0, str(p))
os.environ["CHANGEBOARD_ENV_FILE"] = os.devnull
import ai_cto
from voicefront import wsenv


class Health(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = b'{"ok": true, "engine": "none"}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def env_with(text, temp):
    p = Path(temp) / ".env"
    p.write_text(text, encoding="utf-8")
    return {"CHANGEBOARD_ENV_FILE": str(p)}


def without(*names):
    return {k: v for k, v in os.environ.items() if not k.startswith(("VOICE_", "OPENAI_", "GEMINI_")) and k not in names}


class Settings(unittest.TestCase):
    def test_defaults_stay_on_this_computer_and_cost_nothing(self):
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ, {**without(), **env_with("", t)}, clear=True):
            self.assertEqual([wsenv.value(n) for n in ("VOICE_ENGINE", "VOICE_LOCAL_ONLY", "VOICE_REVIEW_DRIVE", "VOICE_REVIEW_CHANNELS")], ["none", "1", "0", ""])

    def test_env_file_fills_only_voice_lines_and_tools_never_get_secrets(self):
        text = 'VOICE_PORT=7900\nVOICE_ENGINE="openai-realtime"\nVOICE_ACCESS_KEY=s1\nOPENAI_API_KEY=s2\nOTHER=x\nVOICE_REVIEW_CHANNELS=<YOUR_CHANNEL>\nVOICE_LOG_DAYS=\n'
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ, {**without(), **env_with(text, t)}, clear=True):
            wsenv.apply()
            self.assertEqual((os.environ["VOICE_PORT"], os.environ["VOICE_ENGINE"]), ("7900", "openai-realtime"))
            for name in ("VOICE_ACCESS_KEY", "OPENAI_API_KEY", "OTHER", "VOICE_REVIEW_CHANNELS", "VOICE_LOG_DAYS"):
                self.assertNotIn(name, os.environ)
            wsenv.apply(secrets=True)
            self.assertEqual((os.environ["VOICE_ACCESS_KEY"], os.environ["OPENAI_API_KEY"]), ("s1", "s2"))

    def test_environment_wins_over_the_file(self):
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ, {**without(), **env_with("VOICE_PORT=7900\n", t), "VOICE_PORT": "8000"}, clear=True):
            wsenv.apply()
            self.assertEqual(os.environ["VOICE_PORT"], "8000")

    def test_tools_talk_only_to_the_front_this_workspace_started(self):
        """앞단이 꺼져 있으면 기본 포트로 보내지 않는다 — 한 컴퓨터의 다른 작업 공간이 띄운 AI CTO 로 답이 가지 않게."""
        with tempfile.TemporaryDirectory() as t:
            run = Path(t) / "run.json"
            with patch.object(wsenv, "run_file", lambda: run):
                with patch.dict(os.environ, {**without(), **env_with("", t)}, clear=True):
                    wsenv.apply()
                    self.assertEqual(os.environ["VOICE_SAY_PORT"], "0")
                run.write_text(json.dumps({"pid": 1, "port": 7900, "say_port": 7901}))
                with patch.dict(os.environ, {**without(), **env_with("", t)}, clear=True):
                    wsenv.apply()
                    self.assertEqual(os.environ["VOICE_SAY_PORT"], "7901")


class OnOff(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.run_file = os.path.join(self.t.name, "run.json")
        p = patch.object(ai_cto, "run_file", lambda: self.run_file)
        p.start()
        self.addCleanup(p.stop)

    def save(self, **kw):
        with open(self.run_file, "w", encoding="utf-8") as f:
            json.dump(kw, f)

    def test_not_running_without_a_record_or_with_a_dead_one(self):
        self.assertIsNone(ai_cto.running())
        self.save(pid=os.getpid(), port=1, say_port=2)
        self.assertIsNone(ai_cto.running())

    def test_running_needs_both_the_answer_and_the_process(self):
        srv = http.server.HTTPServer(("127.0.0.1", 0), Health)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.save(pid=os.getpid(), port=srv.server_port - 1, say_port=srv.server_port)
        self.assertEqual(ai_cto.running()["engine"], "none")
        gone = subprocess.Popen([sys.executable, "-c", ""])      # 이미 끝난 프로세스 — 같은 번호에서 다른 프로그램이 답해도 우리 것이 아니다
        gone.wait()
        self.save(pid=gone.pid, port=srv.server_port - 1, say_port=srv.server_port)
        self.assertIsNone(ai_cto.running())

    def test_busy_port_is_left_alone(self):
        with patch.object(ai_cto, "free", lambda p: p not in (7860, 7863)):
            self.assertEqual(ai_cto.pick(7860, False), 7864)      # 7860 은 쓰는 중, 7862 는 다음 번호를 쓰는 중
            with self.assertRaises(SystemExit):
                ai_cto.pick(7860, True)

    def test_windows_says_no_before_downloading_anything(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(ai_cto, "WINDOWS", True), patch.object(ai_cto, "prepare", side_effect=AssertionError("받지 않아야 함")):
            self.assertEqual(ai_cto.main(["on"]), 1)
        self.assertIn("Windows 에서 쓸 수 없어요", out.getvalue())

    def test_off_when_nothing_runs_touches_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(ai_cto.os, "kill", side_effect=AssertionError("끄지 않아야 함")):
            self.assertEqual(ai_cto.main(["off"]), 0)
        self.assertIn("켜져 있지 않아요", out.getvalue())


class Optional(unittest.TestCase):
    def test_setup_lists_ai_cto_as_optional_only(self):
        import setup
        self.assertIn("AI CTO", [row[0] for row in setup.LATER])

    def test_docs_say_the_same_about_windows(self):
        for p in ("README.md", "docs/windows.md", "docs/tutorial/14-ai-cto.md", "change-board/voice/README.md", ".claude/skills/software-factory/SKILL.md", "install/setup.py"):
            text = (ROOT / p).read_text(encoding="utf-8").replace("Windows 에서", "Windows에서")
            self.assertRegex(text, "Windows에서는 (아직 )?쓸 수 없", p)

    def test_docs_and_tools_are_there(self):
        for p in ("docs/tutorial/14-ai-cto.md", "change-board/voice/README.md", ".claude/skills/change-board/references/ai-cto-lines.md"):
            self.assertTrue((ROOT / p).is_file(), p)


if __name__ == "__main__":
    unittest.main()
