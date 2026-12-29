import contextlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

INSTALL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(INSTALL))
sys.path.insert(0, str(INSTALL.parent / "change-board/collector"))
os.environ["CHANGEBOARD_ENV_FILE"] = os.devnull
import placeholders
import doctor
import preview
from changeboard.privacy import redact


def load_fill():
    spec = importlib.util.spec_from_file_location("fill", INSTALL / "fill-placeholders.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class InstallTests(unittest.TestCase):
    def test_counts_match_replacement_and_doctor(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "CLAUDE.md").write_text("<YOUR_ORG> <YOUR_ORG> <YOUR_DOMAIN>")
            (root / "install").mkdir()
            (root / "install/env.example").write_text("<YOUR_ORG>")
            (root / ".env").write_text("<YOUR_ORG>")
            (root / ".change-board").mkdir()
            (root / ".change-board/token.json").write_text("<YOUR_ORG>")
            try:
                (root / "linked.md").symlink_to(root / ".env")
            except OSError:                     # Windows 에서 심볼릭 링크를 만들 권한이 없으면 그 경우만 빼고 본다
                pass
            (root / "install/values.txt").write_text("<YOUR_ORG>=Example\n")
            fill = load_fill()
            with patch.object(fill, "ROOT", temp), patch.object(sys, "argv", ["fill", str(root / "install/values.txt")]), contextlib.redirect_stdout(io.StringIO()):
                fill.main()
            self.assertEqual(sum(placeholders.counts(temp).values()), 3)
            output = io.StringIO()
            with patch.object(fill, "ROOT", temp), patch.object(sys, "argv", ["fill", str(root / "install/values.txt"), "--write"]), contextlib.redirect_stdout(output):
                fill.main()
            self.assertIn("바꿈: 2개", output.getvalue())
            self.assertIn("실행 전 3개 → 현재 1개", output.getvalue())
            with patch.object(doctor, "ROOT", temp), patch.object(doctor, "AS_JSON", True), patch.object(doctor, "RESULTS", []):
                doctor.check_placeholders()
                result = next(r for r in doctor.RESULTS if r["area"] == "자리표시자")
                self.assertTrue(result["msg"].startswith("1개 남음"))
            self.assertEqual((root / ".env").read_text(), "<YOUR_ORG>")

    def test_python_fallback_is_warning(self):
        # (맥 · 리눅스 판정 — Windows 에서는 python3 가 없는 것이 보통이라 경고하지 않는다)
        with patch.dict(os.environ, {"DOCTOR_PY_FALLBACK": "/usr/bin/python3"}), patch.object(doctor, "WINDOWS", False), patch.object(doctor, "have", return_value=False), patch.object(doctor, "AS_JSON", True), patch.object(doctor, "RESULTS", []):
            doctor.check_prereqs()
            self.assertEqual(next(r["level"] for r in doctor.RESULTS if r["area"] == "파이썬"), "경고")

    def test_resource_urls_hidden_in_logs_and_doctor(self):
        from changeboard.runner import Log
        url = "https://docs.google.com/spreadsheets/d/FAKE_PRIVATE_ID/edit?gid=0"
        text = url + " https://sheets.googleapis.com/v4/spreadsheets/FAKE_PRIVATE_ID/values/A1"
        self.assertNotIn("FAKE_PRIVATE_ID", redact(text))
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()) as output:
            logfile = str(Path(temp) / "collector.log")
            Log(logfile, echo=True)(text)
            self.assertNotIn("FAKE_PRIVATE_ID", Path(logfile).read_text())
            self.assertNotIn("FAKE_PRIVATE_ID", output.getvalue())
        with patch.object(doctor, "AS_JSON", True), patch.object(doctor, "RESULTS", []):
            doctor.say("실패", "시트", text)
            self.assertNotIn("FAKE_PRIVATE_ID", str(doctor.RESULTS))

    def test_collect_print_hides_sheet_address(self):
        import collect
        result = {"changes": [], "took": 0.1, "sheetUrl": "https://docs.google.com/spreadsheets/d/FAKE_PRIVATE_ID/edit"}
        with patch.object(collect.config, "load_repos", return_value=[]), patch.object(collect, "run_once", return_value=result), patch.object(collect, "Log"), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(collect.main(["--print"]), 0)
        self.assertNotIn("FAKE_PRIVATE_ID", output.getvalue())
        self.assertIn("연결됨", output.getvalue())

    def test_launchd_status_hides_sheet_and_old_log_address(self):
        from changeboard import scheduler
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            url = "https://docs.google.com/spreadsheets/d/FAKE_PRIVATE_ID/edit"
            (root / "sheet.json").write_text('{"url": "' + url + '"}', encoding="utf-8")
            (root / "collector.log").write_text("새 시트를 만듦: " + url, encoding="utf-8")
            gone = {"via": "launchd", "where": "", "installed": False, "active": False, "target": "", "lines": []}
            with patch.object(scheduler, "describe", return_value=gone), patch.object(scheduler.config, "SHEET_FILE", str(root / "sheet.json")), patch.object(scheduler.config, "LOG_FILE", str(root / "collector.log")), patch.object(scheduler.config, "SNAPSHOT_FILE", str(root / "absent.json")), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(scheduler.status(), 0)
            self.assertNotIn("FAKE_PRIVATE_ID", output.getvalue())
            self.assertIn("연결됨", output.getvalue())

    def test_preview_remembers_port_and_reuses_server(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(preview, "HOME", Path(temp)), patch.object(preview.subprocess, "run"), patch.object(preview, "probe", return_value=True), patch.object(preview.subprocess, "Popen") as spawn, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(preview.main(["--port", "9123"]), 0)
            self.assertEqual(preview.main([]), 0)
            self.assertEqual((Path(temp) / "port").read_text(), "9123")
            spawn.assert_not_called()

    def test_preview_occupied_port_does_not_change_saved_port(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(preview, "HOME", Path(temp)), patch.object(preview.subprocess, "run"), patch.object(preview, "probe", return_value=False), patch.object(preview.subprocess, "Popen", return_value=Mock(poll=Mock(return_value=1))) as spawn, contextlib.redirect_stderr(io.StringIO()):
            (Path(temp) / "port").write_text("9123")
            self.assertEqual(preview.main([]), 1)
            self.assertEqual((Path(temp) / "port").read_text(), "9123")
            spawn.return_value.terminate.assert_not_called()

    @unittest.skipUnless(shutil.which("node"), "node 가 없음 — 미리 보기판을 실제로 빌드 · 띄우는 시험")
    def test_preview_server_survives_reopen_at_same_address(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "install").mkdir()
            shutil.copyfile(INSTALL / "preview.py", root / "install/preview.py")
            tools = root / "change-board/dashboard/tools"
            tools.mkdir(parents=True)
            (tools / "build.mjs").write_text(
                "import fs from 'node:fs'; fs.mkdirSync(process.argv[2], {recursive:true});"
                "fs.writeFileSync(process.argv[2]+'/index.html', 'example preview');")
            spec = importlib.util.spec_from_file_location("fixture_preview", root / "install/preview.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            children = []
            original_spawn = module.subprocess.Popen

            def spawn(*args, **kwargs):
                child = original_spawn(*args, **kwargs)
                if "--serve" in args[0]:
                    children.append(child)
                return child

            try:
                with patch.object(module.subprocess, "Popen", side_effect=spawn), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(module.main(["--port", str(port)]), 0)
                    self.assertEqual(module.main([]), 0)
                self.assertTrue(module.probe(port))
                self.assertEqual(len(children), 1)
                self.assertIsNone(children[0].poll())
            finally:
                for child in children:
                    child.terminate()
                    child.wait(timeout=5)


class CodeGraphInstallTests(unittest.TestCase):
    """코드 · 스펙 그래프(선택) 설치 절 — 실제 설치는 CI 의 install.py 마른 실행이 따로 본다."""

    def test_doctor_reports_code_graph_as_warning_not_failure(self):
        for rc, level in ((0, "통과"), (3, "경고"), (1, "경고"), (127, "경고")):
            with patch.object(doctor, "run", return_value=(rc, "")), patch.object(doctor, "AS_JSON", True), patch.object(doctor, "RESULTS", []):
                doctor.check_code_graph()
                self.assertEqual([r["level"] for r in doctor.RESULTS if r["area"] == "코드 그래프"], [level], rc)

    def test_doctor_code_graph_optional_when_tool_absent(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(doctor, "ROOT", temp), patch.object(doctor, "AS_JSON", True), patch.object(doctor, "RESULTS", []):
            doctor.check_code_graph()
            self.assertEqual([r["level"] for r in doctor.RESULTS], ["선택"])

    def test_install_scripts_have_the_optional_step(self):
        root = INSTALL.parent
        sh = (root / "install/install.sh").read_text(encoding="utf-8")
        ps = (root / "install/install.ps1").read_text(encoding="utf-8-sig")
        for text, flag in ((sh, "--with-code-graph"), (ps, "-WithCodeGraph")):
            self.assertIn(flag, text)
            self.assertIn("code-graph/install.py" if text is sh else "code-graph\\install.py", text)
        self.assertIn("--no-build", sh)
        self.assertIn("--no-build", ps)
        bash = doctor.bash_exe()                # Windows 의 PATH 에 있는 bash 는 WSL 이라 Git Bash 를 찾는다
        if bash:
            import subprocess
            self.assertEqual(subprocess.run([bash, "-n", str(root / "install/install.sh")], capture_output=True).returncode, 0)

    def test_env_example_lists_code_graph_settings(self):
        text = (INSTALL / "env.example").read_text(encoding="utf-8")
        for name in ("CODE_GRAPH_HOME", "CODE_GRAPH_REPOS", "CODE_GRAPH_IDLE_S", "CODE_GRAPH_PYTHON",
                     "PRO_LLM_BASE_URL", "PRO_LLM_API_KEY", "PRO_LLM_MODEL", "CG_JUDGE_TIMEOUT_S"):
            self.assertRegex(text, r"(?m)^%s=$" % name)

    def test_code_graph_installer_runs_and_uses_the_workspace_repos_file(self):
        import subprocess
        tool = INSTALL.parent / "change-board/tools/code-graph"
        done = subprocess.run([sys.executable, str(tool / "install.py"), "--help"], capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("--no-build", done.stdout)
        sys.path.insert(0, str(tool))
        try:
            from code_graph.paths import find_repos_file
        finally:
            sys.path.remove(str(tool))
        with patch.dict(os.environ, {"CODE_GRAPH_REPOS": "", "CHANGEBOARD_REPOS": ""}):
            found = find_repos_file()
        self.assertTrue(found is None or found.name == "repos.json")


if __name__ == "__main__":
    unittest.main()
