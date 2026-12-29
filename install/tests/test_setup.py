"""초기 설정 안내(setup.py) — 단계 판정 · 연습 저장소 · 저장소 등록 · 나중에 해도 되는 것. 실제 수집기 · 작업 공간은 건드리지 않는다."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

INSTALL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(INSTALL))
sys.path.insert(0, str(INSTALL.parent / "change-board/collector"))
os.environ["CHANGEBOARD_ENV_FILE"] = os.devnull
import setup  # noqa: E402


def fake_skeleton(path):
    made = not os.path.isdir(os.path.join(path, "openspec"))
    os.makedirs(os.path.join(path, "openspec", "specs"), exist_ok=True)
    Path(path, "openspec", "specs", ".gitkeep").write_text("")
    return made


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp()))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for p in (patch.object(setup, "ROOT", str(self.tmp)), patch.object(setup.config, "REPOS_FILE", str(self.tmp / "repos.json")),
                  patch.object(setup, "openspec_skeleton", fake_skeleton)):
            p.start()
            self.addCleanup(p.stop)

    def repo(self, name, remote=None):
        path = self.tmp / name
        subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
        if remote:
            subprocess.run(["git", "-C", str(path), "remote", "add", "origin", remote], check=True)
        return path

    def rows(self):
        return json.loads((self.tmp / "repos.json").read_text(encoding="utf-8"))["repos"]

    def quiet(self, fn, *a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            r = fn(*a)
        return r, out.getvalue()

    def test_practice_makes_a_committed_local_repo_once(self):
        self.quiet(setup.practice)
        self.quiet(setup.practice)
        path = self.tmp / ".change-board" / "practice"
        log = subprocess.run(["git", "-C", str(path), "log", "--oneline"], capture_output=True, text=True).stdout.splitlines()
        self.assertEqual(len(log), 1)
        self.assertEqual([(r["short"], r["repo"]) for r in self.rows()], [("practice", None)])
        self.assertEqual(subprocess.run([sys.executable, "-X", "utf8", "-m", "unittest", "-q"], cwd=path, capture_output=True).returncode, 0)

    def test_repo_reads_remote_and_drops_placeholder_rows(self):
        (self.tmp / "repos.json").write_text(json.dumps({"repos": [{"short": "app", "repo": "<YOUR_ORG>/app", "paths": ["/x/<YOUR_APP>"]}]}), encoding="utf-8")
        self.quiet(setup.add_repo, str(self.repo("My Shop", "git@github.com:example/my-shop.git")))
        self.quiet(setup.add_repo, str(self.repo("other", "https://gitlab.example.com/a/b.git")))
        self.assertEqual([(r["short"], r["repo"]) for r in self.rows()], [("my-shop", "example/my-shop"), ("other", None)])

    def test_repo_refuses_what_it_cannot_use(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        for args in ((str(plain),), (str(self.tmp / "none"),), (str(self.repo("a")), "auto"), (str(self.repo("b")), "Bad Name")):
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                setup.add_repo(*args)
        self.assertFalse((self.tmp / "repos.json").exists())

    def test_first_request_steps_follow_the_card(self):
        def at(stage=None, events=(), step=None, watch=True):
            ch = [{"key": "practice/x", "title": "인사", "stage": stage, "action": {"step": step} if step else None}] if stage else []
            with patch.object(setup.localdash, "view", return_value={"snapshot": {"changes": ch}, "events": list(events)}), patch.object(setup, "watching", return_value=watch):
                return setup.practice_state()
        self.assertEqual(at()[:2], (False, "아직 보내지 않음"))
        sent = [["", "", "practice", "propose", "", "", ""]]
        self.assertEqual(at(events=sent)[2]["who"], "Claude")
        self.assertEqual(at(events=sent, watch=None)[2]["who"], "Claude")
        off = at(events=sent, watch=False)                                      # Claude 창을 닫음 — 사람이 다시 켠다
        self.assertEqual(off[2]["who"], "사람")
        self.assertIn("소프트웨어 공장 실행해", off[2]["do"])
        self.assertIn("소프트웨어 공장 실행해", at("구현 중")[2]["fail"])
        self.assertEqual(at("구현 중")[2]["who"], "Claude")
        self.assertEqual(at("검수 대기")[2]["who"], "사람")
        self.assertEqual(at("검수 대기", step="merge")[2]["who"], "수집기")        # Accept 뒤 병합하는 동안
        self.assertEqual(at("검수 대기", step="stopped")[2]["who"], "사람")
        self.assertTrue(at("종료")[0])
        self.assertFalse(at("버림")[0])

    @unittest.skipIf(os.name == "nt", "Windows 에서는 감시의 번호를 볼 수 없다")
    def test_watching_reads_the_marker_of_this_workspace(self):
        mark = self.tmp / ".watch-pid"
        with patch.object(setup.config, "STATE_DIR", str(self.tmp)):
            self.assertIs(setup.watching(), False)
            mark.write_text("%d\n" % os.getpid())
            self.assertIs(setup.watching(), True)
            p = subprocess.Popen([sys.executable, "-c", ""])
            p.wait()
            mark.write_text(str(p.pid))
            self.assertIs(setup.watching(), False)

    def test_show_points_at_the_first_open_step(self):
        steps = [{"n": i, "id": "x", "name": "단계%d" % i, "ok": i != 2, "now": "", "why": "까닭", "who": "사람", "do": "일", "check": "본다", "fail": "고친다"} for i in (1, 2, 3)]
        with patch.object(setup, "later_on", return_value=None):
            rc, out = self.quiet(setup.show, steps)
        self.assertEqual(rc, 1)
        self.assertIn("지금 할 일: 2. 단계2 (사람)", out)
        for word in ("까닭", "일", "본다", "고친다"):
            self.assertIn(word, out)

    def test_every_step_says_why_how_check_and_fallback(self):
        for s in setup.STEPS:
            self.assertTrue(all(isinstance(x, str) and x.strip() for x in s[:7]), s[0])
        for x in setup.LATER:
            self.assertTrue(all(isinstance(x[i], str) and x[i].strip() for i in (0, 1, 2, 3, 5)), x[0])
            doc = x[5].split(" 의 ")[0]
            self.assertTrue((INSTALL.parent / doc).is_file(), doc)

    def test_later_rejects_unknown_number(self):
        with patch.object(setup, "later_on", return_value=None):
            self.assertEqual(self.quiet(setup.later, "99")[0], 2)
            self.assertEqual(self.quiet(setup.later, "1")[0], 0)


if __name__ == "__main__":
    unittest.main()
