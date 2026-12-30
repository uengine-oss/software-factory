"""(v1.26) 작업 진행 훅 설치 · 제거 — 임시 설정 파일로만(진짜 ~/.claude/settings.json 은 건드리지 않는다)."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import progress_install as _pi  # noqa: E402


def setUpModule():
    if os.name == "nt":
        raise unittest.SkipTest("훅은 POSIX 셸 한 줄이라 Windows 에는 설치하지 않는다(progress_install.py)")


class _Quiet:
    """설치 도구의 안내 글은 시험 출력에 섞지 않는다."""

    def __getattr__(self, k):
        return getattr(_pi, k)

    @staticmethod
    def main(argv):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return _pi.main(argv)


pi = _Quiet()

EXISTING = {
    "env": {"X": "1"},
    "model": "opus",
    "hooks": {
        "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "rtk hook claude"}]}],
        "PostToolUse": [
            {"matcher": "*", "hooks": [{"type": "command", "command": "/bin/sh /x/orca-hook.sh", "timeout": 10}]},
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 \"$HOME/board.py\" hook bash", "timeout": 5}]},
        ],
        "Stop": [{"hooks": [{"type": "command", "command": "python3 board.py hook stop"}]}],
    },
}


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-install-"))
        self.path = os.path.join(self.root, "settings.json")
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(EXISTING, f, ensure_ascii=False, indent=2)
        os.chmod(self.path, 0o640)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def read(self):
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def backups(self):
        return sorted(x for x in os.listdir(self.root) if ".bak-progress-hook-" in x)

    def test_install_keeps_other_hooks_backs_up_and_is_idempotent(self):
        self.assertEqual(pi.main(["install", "--settings", self.path, "--python", "/usr/bin/python3"]), 0)
        got = self.read()
        # 다른 설정 · 훅은 글자 그대로
        self.assertEqual(got["env"], EXISTING["env"])
        self.assertEqual(got["hooks"]["PreToolUse"], EXISTING["hooks"]["PreToolUse"])
        self.assertEqual(got["hooks"]["Stop"], EXISTING["hooks"]["Stop"])
        self.assertEqual(got["hooks"]["PostToolUse"][:2], EXISTING["hooks"]["PostToolUse"])
        for ev in ("PostToolUse", "PostToolUseFailure"):
            mine = [g for g in got["hooks"][ev] if pi._ours(g)]
            self.assertEqual(len(mine), 1, ev)
            h = mine[0]["hooks"][0]
            self.assertEqual((mine[0]["matcher"], h["type"], h["async"], h["timeout"]), ("*", "command", True, 5))
            self.assertIn(os.path.realpath(pi.DEFAULT_SCRIPT), h["command"])
        self.assertEqual(len(self.backups()), 1)
        with open(os.path.join(self.root, self.backups()[0]), encoding="utf-8") as f:
            self.assertEqual(json.load(f), EXISTING, "복사본은 고치기 전 그대로")
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o640, "권한 그대로")
        # 다시 해도 같음(복사본도 더 만들지 않음)
        before = self.read()
        self.assertEqual(pi.main(["install", "--settings", self.path, "--python", "/usr/bin/python3"]), 0)
        self.assertEqual(self.read(), before)
        self.assertEqual(len(self.backups()), 1)

    def test_install_replaces_only_our_entry_when_path_changes(self):
        other = os.path.join(self.root, "opt", "bin", "python3")   # 심볼릭 링크 이름 그대로 남는지(풀지 않음)
        os.makedirs(os.path.dirname(other))
        os.symlink(sys.executable, other)
        pi.main(["install", "--settings", self.path, "--python", "/usr/bin/python3"])
        self.assertEqual(pi.main(["install", "--settings", self.path, "--python", other]), 0)
        got = self.read()
        mine = [g for g in got["hooks"]["PostToolUse"] if pi._ours(g)]
        self.assertEqual(len(mine), 1)
        self.assertIn("p='%s'" % other, mine[0]["hooks"][0]["command"])
        self.assertEqual(len(got["hooks"]["PostToolUse"]), 3)

    def test_uninstall_removes_only_ours(self):
        pi.main(["install", "--settings", self.path, "--python", "/usr/bin/python3"])
        self.assertEqual(pi.main(["uninstall", "--settings", self.path]), 0)
        got = self.read()
        self.assertEqual(got, EXISTING, "제거하면 처음 그대로(빈 PostToolUseFailure 도 지움)")
        n = len(self.backups())
        self.assertEqual(pi.main(["uninstall", "--settings", self.path]), 0)
        self.assertEqual(len(self.backups()), n, "없으면 쓰지 않음")

    def test_missing_settings_file_is_created(self):
        p = os.path.join(self.root, "new", "settings.json")
        self.assertEqual(pi.main(["install", "--settings", p, "--python", "/usr/bin/python3"]), 0)
        with open(p, encoding="utf-8") as f:
            got = json.load(f)
        self.assertEqual(sorted(got["hooks"]), ["PostToolUse", "PostToolUseFailure"])

    def test_broken_settings_left_alone(self):
        with open(self.path, "w") as f:
            f.write("{ not json")
        self.assertEqual(pi.main(["install", "--settings", self.path]), 2)
        with open(self.path) as f:
            self.assertEqual(f.read(), "{ not json")
        self.assertEqual(self.backups(), [])
        bad = copy.deepcopy(EXISTING)
        bad["hooks"]["PostToolUse"] = {"oops": 1}
        with open(self.path, "w") as f:
            json.dump(bad, f)
        self.assertEqual(pi.main(["install", "--settings", self.path]), 2)

    def test_dry_run_writes_nothing(self):
        self.assertEqual(pi.main(["install", "--settings", self.path, "--dry-run"]), 0)
        self.assertEqual(self.read(), EXISTING)
        self.assertEqual(self.backups(), [])

    def test_status(self):
        pi.main(["install", "--settings", self.path, "--python", "/usr/bin/python3"])
        st = pi.status(self.read())
        self.assertTrue(all(st[ev] for ev in pi.EVENTS))

    def test_command_runs_hook_and_survives_missing_script(self):
        script = os.path.join(self.root, "progress_hook.py")
        with open(script, "w") as f:
            f.write("import sys; sys.stdin.read(); open(%r, 'w').write('ran')\n" % os.path.join(self.root, "ran.txt"))
        cmd = pi.hook_command(script, sys.executable)
        r = subprocess.run(["/bin/sh", "-c", cmd], input=b"{}", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((r.returncode, r.stdout), (0, b""))
        self.assertTrue(os.path.exists(os.path.join(self.root, "ran.txt")))
        os.remove(script)
        r = subprocess.run(["/bin/sh", "-c", cmd], input=b"{}" * 10000, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""), "훅 파일이 없어도 조용히 0")
        # 파이썬이 없어져도(brew 판 바꿈) 조용히 0
        with open(script, "w") as f:
            f.write("print('should not run')\n")
        r = subprocess.run(["/bin/sh", "-c", pi.hook_command(script, os.path.join(self.root, "no-such-python"))], input=b"{}", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""), "파이썬이 없어도 조용히 0")
        self.assertEqual(pi.main(["install", "--settings", self.path, "--python", os.path.join(self.root, "no-such-python")]), 2)
        weird = os.path.join(self.root, "it's here", "progress_hook.py")
        self.assertIn("'\"'\"'", pi.hook_command(weird, sys.executable), "따옴표가 든 경로도 셸에 안전하게")


if __name__ == "__main__":
    unittest.main()
