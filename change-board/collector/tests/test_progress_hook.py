"""(v1.26) 작업 진행 훅 — progress_hook.py · changeboard/progress_event.py.

보는 것: 작업 트리 안 · 밖 · 사진/영상 표시 · 전체 명령을 남기지 않음(첫 낱말 · 끝 코드만) · cd 로 옮겨 간 곳 · 시험 실행기 ·
커밋 제목(HEAD 기록) · push · 서브 에이전트 · 줄 수 상한 · 50ms 안 · 어떤 입력에도 끝 코드 0 · 출력 없음.
입력 모양은 2026-12-25 실측(design.md 「훅 입력 실측」)과 같다.
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from changeboard import progress_event as pe  # noqa: E402
from helpers import git  # noqa: E402

HOOK = os.path.join(os.path.dirname(HERE), "progress_hook.py")
SECRET = "sk-proj-Abc123Def456Ghi789"


def post(tool, tool_input, cwd, response=None, **extra):
    d = {"session_id": "s1", "transcript_path": "/x/t.jsonl", "cwd": cwd, "permission_mode": "acceptEdits",
         "hook_event_name": "PostToolUse", "tool_name": tool, "tool_input": tool_input, "tool_use_id": "toolu_1",
         "tool_response": response if response is not None else {}, "duration_ms": 12}
    d.update(extra)
    return d


def fail(tool, tool_input, cwd, error, interrupt=False, **extra):
    d = {"session_id": "s1", "cwd": cwd, "hook_event_name": "PostToolUseFailure", "tool_name": tool, "tool_input": tool_input,
         "tool_use_id": "toolu_2", "error": error, "is_interrupt": interrupt}
    d.update(extra)
    return d


def setUpModule():
    if os.name == "nt":
        raise unittest.SkipTest("훅은 POSIX 셸 한 줄이라 Windows 에는 설치하지 않는다(progress_install.py)")


class HookBase(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-hook-"))
        self.home = os.path.join(self.root, "home")
        self.pdir = os.path.join(self.root, "progress")
        self.wt = os.path.join(self.root, "repo-wt")
        self.other = os.path.join(self.root, "customer")       # 고객 일 — 등록 저장소 밖
        for d in (self.home, self.pdir, self.wt, self.other, os.path.join(self.wt, "openspec", "changes", "my-change")):
            os.makedirs(d, exist_ok=True)
        # CLAUDE_PROJECT_DIR = 세션이 시작된 폴더(Claude Code 가 훅에 줌). 여기서는 작업 트리에서 켠 세션
        self.env = {"CHANGEBOARD_PROGRESS_DIR": self.pdir, "HOME": self.home, "CLAUDE_PROJECT_DIR": self.wt}
        self.write_index()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def write_index(self, worktrees=None):
        wts = worktrees if worktrees is not None else [{
            "path": self.wt, "changes": [{"key": "board/my-change", "file": "board__my-change.jsonl", "dir": "openspec/changes/my-change"},
                                         {"key": "board/side-change", "file": "board__side-change.jsonl", "dir": "openspec/changes/side-change"}],
            "tests": ["node dashboard/tools/test.mjs", "node dashboard/tools/test-all.mjs"]}]
        with open(os.path.join(self.pdir, pe.INDEX), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "worktrees": wts}, f)

    def run_hook(self, payload, now=None):
        raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        return pe.run(raw, env=self.env, now=now)

    def lines(self, name="board__my-change.jsonl"):
        p = os.path.join(self.pdir, name)
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]

    def raw_lines(self, name="board__my-change.jsonl"):
        p = os.path.join(self.pdir, name)
        if not os.path.exists(p):
            return ""
        with open(p, encoding="utf-8") as f:
            return f.read()


class BorrowedCwdTest(HookBase):
    """(2026-12-26 녹화) 다른 일을 하던 워크플로 서브 에이전트의 기록이 이 change 의 카드에 섞였다. 실제 입력의 꼴 그대로:
    오케스트레이터 세션은 상위 폴더에서 켰고(CLAUDE_PROJECT_DIR), 잠깐 `cd <작업 트리>` 한 뒤에 띄운 서브 에이전트들의 cwd 가 끝까지 그 작업 트리였다."""

    def setUp(self):
        super().setUp()
        self.env["CLAUDE_PROJECT_DIR"] = self.root
        self.who = {"agent_type": "workflow-subagent", "agent_id": "a1"}

    def bash(self, cmd, **kw):
        return self.run_hook(post("Bash", {"command": cmd, "description": "다른 일"}, self.wt, {"stdout": ""}, **dict(self.who, **kw)))

    def test_other_work_in_inherited_cwd_is_not_recorded(self):
        for cmd in ('H="%s"; cd "$H" && sed -n 1,20p a.md' % self.other,            # 변수에 담아 옮겨 감 — 예전엔 cwd 로 되돌아갔다
                    'cat "%s/a.md"' % self.other, "sleep 280", "docker ps",          # 어디인지 말하지 않음
                    'cd "$SOMEWHERE" && ls', "export H=%s; cd ${H}/sub; ls" % self.other,
                    "mkdir -p /tmp/x; cd /tmp/x && ls", 'D=$(cd %s && pwd); ls "$D"' % self.other):
            self.assertIsNone(self.bash(cmd), cmd)
        for tool in ("StructuredOutput", "Skill", "ToolSearch"):
            self.assertIsNone(self.run_hook(post(tool, {}, self.wt, **self.who)), tool)
        # 본 세션도 같다 — 옮겨 온 폴더에 머문 채 하는 다른 일(감시 · 다른 에이전트 띄우기)
        self.assertIsNone(self.run_hook(post("Monitor", {"description": "보드 감시"}, self.wt)))
        self.assertIsNone(self.run_hook(post("Agent", {"subagent_type": "general-purpose", "description": "다른 change"}, self.wt)))
        self.assertEqual(self.lines(), [])

    def test_work_that_names_the_worktree_is_still_recorded(self):
        for cmd in ("cd %s && git status" % self.wt, 'W="%s"; cd "$W" && ls' % self.wt, "set -e; cd %s; ls" % self.wt,
                    "git -C %s log" % self.wt, "python3 -m unittest %s/collector/tests/test_x.py" % self.wt, "cd openspec && ls"):
            self.assertIsNotNone(self.bash(cmd), cmd)
        self.assertIsNotNone(self.run_hook(post("Edit", {"file_path": self.wt + "/a.py"}, self.other, **self.who)))

    def test_unknown_session_start_is_not_guessed(self):
        del self.env["CLAUDE_PROJECT_DIR"]
        self.assertIsNone(self.bash("ls"))
        self.assertIsNotNone(self.bash("cd %s && ls" % self.wt))

    def test_private_repo_never_shows_on_another_card(self):
        self.env["CLAUDE_PROJECT_DIR"] = self.wt
        priv, pwt = os.path.join(self.root, "secret-repo"), os.path.join(self.root, "secret-repo-job")
        wts = [{"path": self.wt, "changes": [{"key": "board/my-change", "file": "board__my-change.jsonl", "dir": "openspec/changes/my-change"}]},
               {"path": pwt, "private": True, "changes": [{"key": "java/job", "file": "sfj__job.jsonl", "dir": "openspec/changes/job"}]}]
        with open(os.path.join(self.pdir, pe.INDEX), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "worktrees": wts, "private": [priv]}, f)
        for cmd in ("cd %s && cat %s/README.md" % (self.wt, priv), "diff a.py %s/a.py" % pwt, "ls %s" % priv):
            self.assertIsNone(self.bash(cmd), cmd)
        self.assertIsNotNone(self.bash("ls %s-notes" % priv), "이름이 앞부분만 같은 다른 폴더")
        self.bash("cd %s && ls" % pwt)
        self.assertEqual((len(self.lines()), len(self.lines("sfj__job.jsonl"))), (1, 1), "비공개 저장소의 일은 제 카드에만")


class InOutTest(HookBase):
    def test_edit_inside_worktree_records_relative_path(self):
        ev = self.run_hook(post("Edit", {"file_path": os.path.join(self.wt, "collector", "x.py"), "old_string": "a", "new_string": SECRET},
                                self.wt))
        self.assertEqual(ev["what"], "collector/x.py")
        got = self.lines()
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["tool"], "Edit")
        self.assertNotIn("media", got[0])
        self.assertNotIn(SECRET, self.raw_lines(), "파일 내용(old/new_string)은 남기지 않음")
        self.assertNotIn(self.root, self.raw_lines(), "절대 경로는 남기지 않음")

    def test_outside_worktree_records_nothing(self):
        self.assertIsNone(self.run_hook(post("Write", {"file_path": os.path.join(self.other, "secret.md"), "content": "x"}, self.other)))
        self.assertIsNone(self.run_hook(post("Bash", {"command": "ls"}, self.other, {"stdout": "", "interrupted": False})))
        self.assertIsNone(self.run_hook(post("WebSearch", {"query": "q"}, self.other)))
        self.assertEqual(os.listdir(self.pdir), [pe.INDEX], "작업 트리 밖 호출은 파일도 만들지 않음")

    def test_file_outside_wins_over_cwd_inside(self):
        # 작업 트리에 선 채로 바깥(고객) 파일을 고침 → 기록하지 않음(파일이 있는 곳이 정함)
        self.assertIsNone(self.run_hook(post("Edit", {"file_path": os.path.join(self.other, "a.py")}, self.wt)))
        self.assertEqual(self.lines(), [])

    def test_bash_cd_into_worktree_from_outside_cwd(self):
        # 서브 에이전트는 세션 cwd 그대로 `cd <작업 트리> && …` 로 돈다(실측) — cd 한 곳으로 정함
        ev = self.run_hook(post("Bash", {"command": "cd %s && git status" % self.wt}, self.other, {"stdout": "", "interrupted": False}))
        self.assertEqual(ev["what"], "git")
        self.assertEqual(ev["exit"], 0)
        # 반대로 작업 트리 cwd 에서 바깥으로 cd → 기록하지 않음
        self.assertIsNone(self.run_hook(post("Bash", {"command": "cd %s && make" % self.other}, self.wt, {"stdout": ""})))

    def test_bash_cd_home_relative_into_worktree(self):
        # `cd ~/…` · `cd $HOME/…` — 입력 글에 절대 경로가 없어도 찾는다(빠른 거르기가 놓치지 않게)
        hwt = os.path.join(self.home, "work", "repo-wt2")
        os.makedirs(hwt)
        self.write_index([{"path": hwt, "changes": [{"key": "board/h", "file": "board__h.jsonl", "dir": "openspec/changes/h"}]}])
        for cmd in ("cd ~/work/repo-wt2 && git status", "cd $HOME/work/repo-wt2 && ls", "cd \"${HOME}/work/repo-wt2\" && ls"):
            ev = self.run_hook(post("Bash", {"command": cmd}, self.other, {"stdout": ""}))
            self.assertIsNotNone(ev, cmd)
        self.assertEqual(len(self.lines("board__h.jsonl")), 3)

    def test_bash_cd_relative_into_worktree(self):
        # 작업 트리 밖 자리에서 `cd ../<작업 트리>` — 끝 이름이 입력에 있으면 거르기를 지나고 build 가 자리를 정한다
        ev = self.run_hook(post("Bash", {"command": "cd ../repo-wt && git status"}, self.other, {"stdout": ""}))
        self.assertEqual(ev["what"], "git")
        self.assertIsNone(self.run_hook(post("Bash", {"command": "cd ../customer && ls"}, self.other, {"stdout": ""})))

    def test_cwd_inside_tool_without_path(self):
        ev = self.run_hook(post("TodoWrite", {"todos": []}, os.path.join(self.wt, "collector")))
        self.assertEqual(ev["tool"], "TodoWrite")
        self.assertNotIn("what", ev)

    def test_change_folder_of_other_change_in_same_worktree(self):
        p = os.path.join(self.wt, "openspec", "changes", "side-change", "design.md")
        ev = self.run_hook(post("Write", {"file_path": p, "content": "x"}, self.wt))
        self.assertEqual(ev["what"], "openspec/changes/side-change/design.md")
        self.assertEqual(len(self.lines("board__side-change.jsonl")), 1)
        self.assertEqual(self.lines(), [])

    def test_realpath_variant_matches(self):
        # 색인은 /tmp 꼴, 입력은 /private/tmp 꼴처럼 서로 다른 이름 — 링크를 풀어 같은 곳이면 같은 작업 트리
        link = os.path.join(self.root, "link-to-wt")
        os.symlink(self.wt, link)
        self.write_index([{"path": link, "real": self.wt, "changes": [{"key": "board/my-change", "file": "board__my-change.jsonl", "dir": ""}]}])
        ev = self.run_hook(post("Edit", {"file_path": os.path.join(self.wt, "a.txt")}, self.wt))
        self.assertEqual(ev["what"], "a.txt")

    def test_no_index_no_record(self):
        os.remove(os.path.join(self.pdir, pe.INDEX))
        self.assertIsNone(self.run_hook(post("Edit", {"file_path": os.path.join(self.wt, "a.py")}, self.wt)))


class MediaTest(HookBase):
    def test_image_and_video_flagged(self):
        for name in ("e2e/shot.png", "e2e/a.JPG", "b.jpeg", "c.webp", "d.gif", "out/demo.mp4", "out/rec.mov"):
            ev = self.run_hook(post("Read", {"file_path": os.path.join(self.wt, name)}, self.wt,
                                    {"type": "image", "file": {"base64": "iVBOR" + "A" * 2000, "type": "image/png"}}))
            self.assertTrue(ev.get("media"), name)
            self.assertEqual(ev["what"], name)
        self.assertNotIn("iVBOR", self.raw_lines(), "그림 바이트(응답)는 남기지 않음")
        ev = self.run_hook(post("Write", {"file_path": os.path.join(self.wt, "notes.md"), "content": "x"}, self.wt))
        self.assertNotIn("media", ev)


class CommandTest(HookBase):
    def test_only_first_word_never_full_command(self):
        cmd = "OPENAI_API_KEY=%s /Users/someone/private/run-secret.py --token %s --password hunter2 | tee /tmp/log" % (SECRET, SECRET)
        ev = self.run_hook(post("Bash", {"command": cmd, "description": "로그 남기며 시험 돌리기"}, self.wt, {"stdout": SECRET, "stderr": "", "interrupted": False}))
        self.assertEqual(ev["what"], "run-secret.py")
        self.assertEqual(ev["desc"], "로그 남기며 시험 돌리기", "(v1.27) 짧은 설명 글만 남긴다")
        raw = self.raw_lines()
        for bad in (SECRET, "OPENAI_API_KEY", "--token", "hunter2", "/Users/someone", "/tmp/log", "tee"):
            self.assertNotIn(bad, raw)

    def test_wrappers_and_rtk_rewrite_skipped(self):
        # rtk 훅이 PreToolUse 에서 `git status` → `rtk git status` 로 바꾼 입력이 PostToolUse 에 온다(실측)
        self.assertEqual(self.run_hook(post("Bash", {"command": "rtk git status"}, self.wt, {"stdout": ""}))["what"], "git")
        self.assertEqual(self.run_hook(post("Bash", {"command": "rtk proxy grep -n x y"}, self.wt, {"stdout": ""}))["what"], "grep")
        self.assertEqual(self.run_hook(post("Bash", {"command": "env -u ANTHROPIC_API_KEY FOO=1 timeout 60 node a.js"}, self.wt,
                                            {"stdout": ""}))["what"], "node")
        self.assertEqual(self.run_hook(post("Bash", {"command": "$(echo rm) -rf x"}, self.wt, {"stdout": ""}))["what"], "명령")

    def test_exit_status_from_payload(self):
        ev = self.run_hook(fail("Bash", {"command": "ls /nope"}, self.wt, "Exit code 1\nls: /nope: No such file or directory"))
        self.assertEqual((ev["exit"], ev.get("fail")), (1, True))
        self.assertNotIn("No such file", self.raw_lines(), "오류 글은 남기지 않음")
        ev = self.run_hook(fail("Bash", {"command": "sleep 99"}, self.wt, "Interrupted", interrupt=True))
        self.assertTrue(ev["int"])
        self.assertNotIn("exit", ev)
        ev = self.run_hook(post("Bash", {"command": "sleep 99"}, self.wt, {"stdout": "", "interrupted": True}))
        self.assertTrue(ev["int"])
        ev = self.run_hook(post("Bash", {"command": "npm run dev", "run_in_background": True}, self.wt, {"backgroundTaskId": "b1"}))
        self.assertTrue(ev["bg"])
        self.assertNotIn("exit", ev)
        ev = self.run_hook(fail("Bash", {"command": "x"}, self.wt, "Command timed out after 2m"))
        self.assertTrue(ev["fail"])
        self.assertNotIn("exit", ev)

    def test_test_runners_known_and_registered(self):
        cases = [
            ("cd %s/collector/tests && python3 -m unittest discover -p 'test_*.py' 2>&1 | tail -3" % self.wt, "python3 -m unittest"),
            ("node --test dashboard/x.test.mjs", "node --test"),
            ("npx playwright test e2e/a.spec.js", "npx playwright test"),
            (".venv/bin/python -m pytest -q", "python3 -m pytest"),
            ("pytest -q tools/tests", "pytest"),
            ("npm install && node ./dashboard/tools/test.mjs --shots /tmp/s", "node dashboard/tools/test.mjs"),   # repos.json 등록 명령
            ("~/.claude/tools/notes/reclock.sh run t -- npx playwright test", "npx playwright test"),
            ("RECLOCK_LOCK=test RECLOCK_BV=16 ~/.claude/tools/notes/reclock.sh run t -- node dashboard/tools/test-all.mjs", "node dashboard/tools/test-all.mjs"),
        ]
        for cmd, label in cases:
            ev = self.run_hook(fail("Bash", {"command": cmd}, self.wt, "Exit code 1"))
            self.assertEqual(ev.get("test"), label, cmd)
            self.assertEqual(ev["exit"], 1)
        self.assertNotIn("test", self.run_hook(post("Bash", {"command": "node server.js"}, self.wt, {"stdout": ""})))
        self.assertNotIn("test", self.run_hook(post("Bash", {"command": "echo pytest"}, self.wt, {"stdout": ""})))
        # 시험이 아닌 Playwright 명령(브라우저 설치 · 사진 찍기)은 시험으로 세지 않는다 — 앞의 실패한 시험을 「통과」로 덮지 않게
        for cmd in ("npx playwright install chromium", "npx playwright screenshot http://localhost:5173 a.png", "npx playwright --version",
                    "pytest --version", "python3 -m pytest --collect-only -q", "npx playwright test --list", "node --test --help"):
            self.assertNotIn("test", self.run_hook(post("Bash", {"command": cmd}, self.wt, {"stdout": ""})), cmd)

    def test_test_exit_only_when_shell_rules_tell_it(self):
        """시험 조각의 끝 코드(texit)는 셸 규칙으로 알 수 있을 때만 — `| tail` · `;` · `||` 뒤 명령이 끝 코드를 정하면 없음."""
        os.makedirs(os.path.join(self.wt, "collector", "tests"), exist_ok=True)
        known = [   # (명령, 호출 끝 코드, 시험 끝 코드)
            ("pytest -q", 1, 1),
            ("pytest -q", 0, 0),
            ("cd collector/tests && python3 -m unittest", 1, 1),          # 시험이 마지막
            ("pytest -q && git commit -m x", 0, 0),                        # && 로만 이어져 0 → 시험도 0
            ("set -o pipefail; pytest -q | tail -3", 0, 0),               # pipefail 이면 | 도 같음
            ("npm install && pytest -q", 0, 0),                            # 앞이 && 여도 0 이면 모두 돌고 통과
            ("npm install; pytest -q", 1, 1),                              # ; 앞 조각은 끝 코드에 끼지 않음
            ("cd %s/openspec && pytest -q" % self.wt, 1, 1),                # 있는 폴더로 가는 cd 는 실패하지 않음
            ("set -e; pytest -q", 1, 1),                                   # set 조각은 실패하지 않음
            ("npm install && \\\n  pytest -q", 0, 0),                     # 이어 쓴 줄(역슬래시 + 줄바꿈)
            ("cd %s/openspec &&\n  pytest -q" % self.wt, 1, 1),
            ("W=$(pwd); pytest -q", 1, 1),                                 # 명령 치환 뒤의 시험은 바깥
            ("echo $(date) && pytest -q", 0, 0),
        ]
        unknown = [
            ("python3 -m unittest discover 2>&1 | tail -3", 0),          # tail 의 끝 코드
            ("python3 -m unittest discover 2>&1 | tail -3", 1),
            ("pytest -q; echo done", 0),
            ("pytest -q || true", 0),
            ("pytest -q && git commit -m x", 1),                           # 어느 쪽이 실패했는지 모름
            ("set -o pipefail; pytest -q | tail -3", 1),
            ("pytest -q | tail -3; set -o pipefail", 0),                  # pipefail 이 시험 뒤면 소용없음
            ("set +o pipefail; pytest -q | tail -3", 0),
            ("npm install && node dashboard/tools/test.mjs", 1),            # 설치가 실패했으면 시험은 돌지 않았을 수 있음
            ("test -f x || pytest -q", 0),                                 # 앞이 성공했으면 시험은 돌지 않았음
            ("test -f x || pytest -q", 1),
            ("cd %s/nope && pytest -q" % self.wt, 1),                      # 없는 폴더로 가는 cd 는 실패할 수 있음
            ("npm install && \\\n  pytest -q", 1),                         # 여러 줄로 써도 앞의 && 를 잃지 않음
            ("npm install &&\n  pytest -q", 1),
            ("test -f x || \\\n  pytest -q", 0),
            ("set -euo pipefail\nnpm install\npytest -q", 1),              # set -e 면 앞 줄의 실패로도 끝남
            ("echo $(pytest -q)", 0),                                       # 명령 치환 안 — 바깥 echo 의 끝 코드
            ("out=$(pytest -q 2>&1)", 0),
            ("set -o pipefail; echo $(pytest -q)", 0),
        ]
        for cmd, code, tx in known:
            p = post("Bash", {"command": cmd}, self.wt, {"stdout": ""}) if code == 0 else fail("Bash", {"command": cmd}, self.wt, "Exit code %d" % code)
            ev = self.run_hook(p)
            self.assertEqual(ev.get("texit"), tx, cmd)
        for cmd, code in unknown:
            p = post("Bash", {"command": cmd}, self.wt, {"stdout": ""}) if code == 0 else fail("Bash", {"command": cmd}, self.wt, "Exit code %d" % code)
            ev = self.run_hook(p)
            self.assertTrue(ev.get("test"), cmd)
            self.assertNotIn("texit", ev, cmd)
        ev = self.run_hook(post("Bash", {"command": "pytest -q", "run_in_background": True}, self.wt, {"stdout": "", "backgroundTaskId": "b1"}))
        self.assertNotIn("texit", ev, "배경 실행은 끝 코드 모름")
        ev = self.run_hook(post("Bash", {"command": "pytest -q"}, self.wt, {"stdout": "", "backgroundTaskId": "b2"}))
        self.assertTrue(ev.get("bg"), "요청 칸 없이 도중에 배경으로 넘어가도 배경")
        self.assertNotIn("texit", ev)

    def test_heredoc_body_is_not_read_as_commands(self):
        ev = self.run_hook(post("Bash", {"command": "cat > notes.txt <<'EOF'\ngit push origin main\npytest\nEOF"}, self.wt, {"stdout": ""}))
        self.assertEqual(ev["what"], "cat")
        self.assertNotIn("push", ev)
        self.assertNotIn("test", ev)

    def test_commit_subject_from_head_log_and_push_flag(self):
        git(self.wt, "init", "-q")
        with open(os.path.join(self.wt, "a.txt"), "w") as f:
            f.write("a")
        git(self.wt, "add", "a.txt")
        git(self.wt, "commit", "-q", "-m", "진행 훅 · 첫 커밋\n\n본문은 남기지 않음 %s" % SECRET)
        cmd = "git add -A && git commit -q -m \"$(cat <<'EOF'\n진행 훅 · 첫 커밋\n\nbody\nEOF\n)\" && git push origin feat/x"
        ev = self.run_hook(post("Bash", {"command": cmd}, self.wt, {"stdout": ""}), now=time.time())
        self.assertEqual(ev["commit"], "진행 훅 · 첫 커밋")
        git(self.wt, "commit", "-q", "--allow-empty", "-m", "시험 계정 password=hunter2 와 someone@example.com 정리")
        ev2 = self.run_hook(post("Bash", {"command": "git commit --allow-empty -m x"}, self.wt, {"stdout": ""}), now=time.time())
        self.assertNotIn("hunter2", ev2["commit"])
        self.assertNotIn("someone@example.com", ev2["commit"])
        self.assertIn("정리", ev2["commit"])
        self.assertTrue(ev["push"])
        raw = self.raw_lines()
        self.assertNotIn(SECRET, raw)
        self.assertNotIn("t@example.invalid", raw, "HEAD 기록의 메일은 읽지 않음")
        # 오래된 커밋(10분 넘게 전)은 제목을 붙이지 않음 · 실패한 커밋도
        ev = self.run_hook(post("Bash", {"command": "git commit -m x"}, self.wt, {"stdout": ""}), now=time.time() + 3600)
        self.assertNotIn("commit", ev)
        ev = self.run_hook(fail("Bash", {"command": "git commit -m x"}, self.wt, "Exit code 1"), now=time.time())
        self.assertNotIn("commit", ev)

    def test_spec_example_assignment_rtk_unittest_failure(self):
        """스펙 시나리오 그대로 — 대입 · rtk proxy · 시험 실패(PostToolUseFailure)."""
        ev = self.run_hook(fail("Bash", {"command": "TOKEN=abc rtk proxy python3 -m unittest discover -p 'test_*.py'"}, self.wt, "Exit code 1\nFAILED (failures=2)"))
        self.assertEqual({k: ev.get(k) for k in ("what", "exit", "test", "fail", "texit")}, {"what": "python3", "exit": 1, "test": "python3 -m unittest", "fail": True, "texit": 1})
        raw = self.raw_lines()
        for bad in ("TOKEN", "abc", "discover", "test_*.py", "FAILED"):
            self.assertNotIn(bad, raw)

    def test_git_dash_c_points_at_worktree(self):
        ev = self.run_hook(post("Bash", {"command": "git -C %s status" % self.wt}, self.other, {"stdout": ""}))
        self.assertEqual(ev["what"], "git")


class AgentTest(HookBase):
    def test_subagent_fields(self):
        ev = self.run_hook(post("Bash", {"command": "pwd"}, self.wt, {"stdout": ""}, agent_id="ac020d0df72a6a873", agent_type="general-purpose"))
        self.assertEqual((ev["agent"], ev["aid"]), ("general-purpose", "ac020d0df72a6a873"))
        ev = self.run_hook(post("Bash", {"command": "pwd"}, self.wt, {"stdout": ""}))
        self.assertNotIn("agent", ev)
        # 서브 에이전트의 cwd 는 본 세션 자리(실측) — 명령 앞 cd 로 작업 트리를 안다
        ev = self.run_hook(post("Bash", {"command": "cd %s && npx playwright test e2e/a.spec.js" % self.wt}, self.other, {"stdout": ""},
                                agent_id="ac020d0df72a6a873", agent_type="general-purpose"))
        self.assertEqual((ev["agent"], ev["test"], ev["exit"]), ("general-purpose", "npx playwright test", 0))
        ev = self.run_hook(post("Agent", {"description": "모델이 쓴 설명", "prompt": "긴 지시 " + SECRET, "subagent_type": "general-purpose"},
                                self.wt, {"status": "completed"}))
        self.assertEqual(ev["what"], "general-purpose")
        self.assertNotIn(SECRET, self.raw_lines())
        self.assertEqual(ev["desc"], "모델이 쓴 설명")
        self.assertNotIn("긴 지시", self.raw_lines(), "지시 전체는 남기지 않음")


class SayTest(HookBase):
    """(v1.27) 도구 입력의 짧은 설명 글 — 한 줄 · 상한 · 가림."""

    def say(self, text, tool="Bash", **ti):
        return self.run_hook(post(tool, dict({"command": "ls", "description": text}, **ti), self.wt, {"stdout": ""}))

    def test_masks_before_it_reaches_the_disk(self):
        cases = {
            "키 %s 로 불러 보기" % SECRET: [SECRET],
            "password: hunter2 로 로그인": ["hunter2"],
            "비밀번호=abc123 확인": ["abc123"],
            "API_KEY=short1 넣고 돌리기": ["short1"],
            'curl 에 {"token": "abcd99"} 넣기': ["abcd99"],
            "Authorization: Bearer abcdefgh12345 로 부르기": ["abcdefgh12345"],
            "Authorization: Basic YWJjZGVmZ2g= 로 부르기": ["YWJjZGVmZ2g"],
            "hong@example.com 에게 보낼 글 확인": ["hong@example.com"],
            "010-1234-5678 로 시험": ["010-1234-5678"],
            "값 aB3dE5fG7hI9jK1lM3nO 확인": ["aB3dE5fG7hI9jK1lM3nO"],
            "해시 " + "0123456789abcdef" * 4 + " 확인": ["0123456789abcdef"],
            "열쇠 -----BEGIN RSA PRIVATE KEY----- MIIabc 줄이 잘린 열쇠": ["MIIabc"],
            "%s/secret/plan.md 읽기" % self.home: [self.home, "secret/"],
            "/Users/someone/work/a.py 고치기": ["someone", "/work"],
            "~/private/b.py 와 $HOME/x/c.py 보기": ["private", "$HOME"],
        }
        for text, bads in cases.items():
            ev = self.say(text)
            self.assertTrue(ev["desc"], text)
            for bad in bads:
                self.assertNotIn(bad, self.raw_lines(), text)

    def test_ordinary_text_is_kept(self):
        for text in ("카드 글이 두 줄로 보이는지 시험", "Run the full collector test suite", "Run basic validation", "progress.py 와 docs/CONTRACT.md 견주기",
                     "2026-12-25-agent-progress-hook 설계 읽기", "토큰 셈 12건 고치기", "비밀번호 바꾸는 화면 고치기", "dashboard/tools/progress.test.mjs 고치기"):
            self.assertEqual(self.say(text)["desc"], text)
        self.assertEqual(self.say("/Users/someone/work/a.py 고치기")["desc"], "a.py 고치기")

    def test_one_line_cap_and_mask_before_cut(self):
        ev = self.say("첫 줄\n둘째\t줄\x1b[31m " + "가" * 500)
        self.assertNotIn("\n", ev["desc"])
        self.assertNotIn("\x1b", ev["desc"])
        self.assertEqual(len(ev["desc"]), pe.DESC_MAX)
        self.assertTrue(ev["desc"].endswith("…"))
        # 상한 자리에 걸친 비밀값 — 먼저 자르면 꼴을 잃는다
        self.say("가" * (pe.DESC_MAX - 12) + " " + SECRET)
        self.assertNotIn(SECRET[:9], self.raw_lines())

    def test_fast_path_only_for_text_no_rule_can_touch(self):
        for t in ("카드 글이 두 줄로 보이는지 시험", "Run the full collector test suite", "읽기, 고치기 (둘 다)"):
            self.assertFalse(pe._maybe_secret(t), t)
        for t in ("a@b.co", "pw=x", "토큰: abcd", "Bearer abcdefghij", "~/x", "$HOME/x", "/Users/a/b", "sk-abcdefghijklmnopqrstuvwx",
                  "-----BEGIN X", "010-1234-5678", "ghp_abcdefghijklmnopqrstuv"):
            self.assertTrue(pe._maybe_secret(t), t)

    def test_missing_blank_or_odd_values(self):
        for v in ("", "  \n ", None, 3, ["x"], {"a": 1}):
            self.assertNotIn("desc", self.say(v))
        self.assertNotIn("desc", self.run_hook(post("Bash", {"command": "ls"}, self.wt, {"stdout": ""})))
        # 설명 글로 정한 도구만(다른 도구의 description 은 뜻이 다를 수 있음)
        self.assertNotIn("desc", self.run_hook(post("Artifact", {"description": "x"}, self.wt)))
        self.assertEqual(self.say("시험이 끝나길 기다리기", tool="Monitor")["desc"], "시험이 끝나길 기다리기")

    def test_todo_current_item(self):
        todos = [{"content": "읽기", "status": "completed", "activeForm": "읽는 중"},
                 {"content": "카드 고치기", "status": "in_progress", "activeForm": "카드 고치는 중 password=hunter2"},
                 {"content": "나중 일", "status": "pending", "activeForm": "나중"}]
        ev = self.run_hook(post("TodoWrite", {"todos": todos}, self.wt))
        self.assertEqual(ev["todo"], "카드 고치는 중 password=[비밀값 가림]")
        self.assertEqual(ev["items"], [[2, "읽기"], [1, "카드 고치기"], [0, "나중 일"]], "(v1.28) 목록 전체 — 상태와 글")
        self.assertNotIn("hunter2", self.raw_lines())
        for bad in (None, "x", [1, None], [{"status": "in_progress"}], [{"status": "completed", "content": "끝"}]):
            self.assertNotIn("todo", self.run_hook(post("TodoWrite", {"todos": bad}, self.wt)))

    def test_plan_mode_first_line(self):
        ev = self.run_hook(post("ExitPlanMode", {"plan": "\n## 카드 고치기 hong@example.com\n\n1. 비밀 본문", "planFilePath": "/x/p.md"}, self.wt))
        self.assertEqual(ev["plan"], "카드 고치기 [메일 가림]")
        self.assertNotIn("비밀 본문", self.raw_lines())
        self.assertNotIn("plan", self.run_hook(post("ExitPlanMode", {"plan": None}, self.wt)))
        self.assertNotIn("plan", self.run_hook(fail("ExitPlanMode", {"plan": "거절된 계획"}, self.wt, "x")))


class CapTest(HookBase):
    def test_trim_at_about_2000_lines(self):
        p = os.path.join(self.pdir, "board__my-change.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            for i in range(2400):
                f.write(json.dumps({"t": "x", "ts": 1000.0 + i, "tool": "Read", "what": "pad/" + "x" * 80}) + "\n")
                if i == 10:         # (v1.28) 오래된 계획 줄 — 글에 표지 꼴이 든 다른 줄은 계획 줄이 아님
                    f.flush()
                    pe.append(p, {"ts": 1010.5, "tool": "report", "kind": "plan", "text": "처음 계획"})
                    pe.append(p, {"ts": 1010.6, "tool": "Bash", "desc": '"tool":"report"'})
                    f.seek(0, os.SEEK_END)
        self.run_hook(post("Edit", {"file_path": os.path.join(self.wt, "last.py")}, self.wt))
        got = self.lines()
        self.assertEqual(len(got), pe.KEEP_LINES + 2)
        self.assertEqual(got[-1]["what"], "last.py")
        self.assertEqual((got[0]["ts"], got[1].get("text")), (1000.0, "처음 계획"), "시작한 때와 계획 줄은 오래됐어도 남는다")
        self.assertEqual(got[2]["ts"], 1000.0 + 2400 - pe.KEEP_LINES + 1)

    def test_trim_keeps_the_first_move_when_a_doc_line_came_first(self):
        p = os.path.join(self.pdir, "board__my-change.jsonl")
        pe.append(p, {"ts": 1.0, "tool": "doc", "base": True, "items": []})
        with open(p, "a", encoding="utf-8") as f:
            for i in range(2400):
                f.write(json.dumps({"t": "x", "ts": 1000.0 + i, "tool": "Read", "what": "pad/" + "x" * 80}) + "\n")
        self.run_hook(post("Edit", {"file_path": os.path.join(self.wt, "last.py")}, self.wt))
        self.assertEqual([g["ts"] for g in self.lines()][:3], [1.0, 1000.0, 1000.0 + 2400 - pe.KEEP_LINES + 1])

    def test_reader_waits_while_the_file_is_being_trimmed(self):
        import fcntl
        import threading
        from changeboard import progress
        p = os.path.join(self.pdir, "board__my-change.jsonl")
        line = json.dumps({"t": "x", "ts": 1.0, "tool": "Read", "what": "a"}) + "\n"
        got = []
        with open(p, "w", encoding="utf-8") as f:       # 줄이는 도중: 잠근 채 비어 있음
            fcntl.flock(f, fcntl.LOCK_EX)
            th = threading.Thread(target=lambda: got.append(progress.read_events(p)))
            th.start()
            th.join(0.3)
            self.assertTrue(th.is_alive(), "빈 파일을 읽지 않고 기다린다")
            f.write(line)
            f.flush()
            fcntl.flock(f, fcntl.LOCK_UN)
            th.join(5)
        self.assertEqual([e["ts"] for e in got[0]], [1.0])

    def test_parallel_appends_do_not_interleave(self):
        procs = []
        payload = json.dumps(post("Edit", {"file_path": os.path.join(self.wt, "p.py")}, self.wt)).encode()
        env = dict(os.environ, **self.env)
        for _ in range(12):
            procs.append(subprocess.Popen([sys.executable, HOOK], stdin=subprocess.PIPE, env=env))
        for p in procs:
            p.communicate(payload)
        got = self.lines()
        self.assertEqual(len(got), 12)
        self.assertTrue(all(g["what"] == "p.py" for g in got))


class NeverFailsTest(HookBase):
    def call(self, data, env=None):
        e = dict(os.environ, **(env or self.env))
        return subprocess.run([sys.executable, HOOK], input=data, env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)

    def test_garbage_inputs_exit_zero_silently(self):
        inputs = [b"", b"not json", b"\xff\xfe\x00garbage", b"[]", b"null", b'{"tool_name": 5}',
                  json.dumps({"tool_name": "Bash", "cwd": self.wt, "tool_input": {"command": "'unterminated"}}).encode(),
                  json.dumps({"tool_name": "Edit", "cwd": self.wt, "tool_input": {"file_path": ["x"]}}).encode(),
                  (self.wt + "{{{").encode()]
        for data in inputs:
            r = self.call(data)
            self.assertEqual(r.returncode, 0, data[:40])
            self.assertEqual(r.stdout, b"", "표준 출력은 늘 비어 있음(Claude Code 가 지시로 읽음)")
            self.assertEqual(r.stderr, b"")

    def test_unwritable_progress_dir_and_broken_index(self):
        payload = json.dumps(post("Edit", {"file_path": os.path.join(self.wt, "a.py")}, self.wt)).encode()
        with open(os.path.join(self.pdir, pe.INDEX), "w") as f:
            f.write("{broken")
        r = self.call(payload)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
        self.write_index()
        os.chmod(self.pdir, 0o500)
        try:
            r = self.call(payload)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
        finally:
            os.chmod(self.pdir, 0o700)

    def test_missing_module_still_exit_zero(self):
        tmp = os.path.join(self.root, "lonely")
        os.makedirs(tmp)
        shutil.copy(HOOK, os.path.join(tmp, "progress_hook.py"))      # changeboard 가 없는 곳에 훅만
        r = subprocess.run([sys.executable, os.path.join(tmp, "progress_hook.py")], input=b"{}", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))


class SpeedTest(HookBase):
    """50ms 안 — 인터프리터를 띄우는 것까지 잰 벽시계 시간(가운데 값). 몸(run)만은 몇 ms."""

    BUDGET_MS = float(os.environ.get("CB_HOOK_BUDGET_MS", "50"))

    def wall(self, payload, n=9, python=None):
        env = dict(os.environ, **self.env)
        data = json.dumps(payload).encode()
        times = []
        for _ in range(n):
            t0 = time.perf_counter()
            subprocess.run([python or sys.executable, "-S", "-E", HOOK], input=data, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            times.append((time.perf_counter() - t0) * 1000)
        return statistics.median(times)

    def test_body_is_fast(self):
        big = post("Read", {"file_path": os.path.join(self.wt, "e2e", "big.png")}, self.wt,
                   {"type": "image", "file": {"base64": "A" * 3_000_000, "type": "image/png"}})
        raws = [json.dumps(p).encode() for p in (
            post("Edit", {"file_path": os.path.join(self.wt, "a.py"), "old_string": "x" * 50000, "new_string": "y"}, self.wt),
            post("Bash", {"command": "cd %s && python3 -m unittest discover" % self.wt}, self.other, {"stdout": "ok" * 10000}),
            post("Read", {"file_path": os.path.join(self.other, "c.py")}, self.other, {"type": "text", "file": {"content": "z" * 200000}}),
            big)]
        for raw in raws:
            t0 = time.perf_counter()
            for _ in range(20):
                pe.run(raw, env=self.env)
            per = (time.perf_counter() - t0) * 1000 / 20
            self.assertLess(per, 25, "몸만 %.1fms" % per)

    @staticmethod
    def candidates():
        """훅을 돌릴 만한 파이썬 — CB_HOOK_PYTHON · brew · 지금 이 파이썬(있는 것만)."""
        out = []
        for p in (os.environ.get("CB_HOOK_PYTHON"), "/opt/homebrew/bin/python3", "/usr/local/bin/python3", sys.executable):
            if p and os.access(p, os.X_OK) and p not in out:
                out.append(p)
        return out

    def bare(self, python, n=9, code="pass"):
        times = []
        for _ in range(n):
            t0 = time.perf_counter()
            subprocess.run([python, "-S", "-E", "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            times.append((time.perf_counter() - t0) * 1000)
        return statistics.median(times)

    def test_wall_time_under_budget(self):
        """설치에 쓸 빠른 파이썬(가장 빨리 뜨는 후보)으로 훅 한 번이 50ms 안 — 인터프리터 띄우기까지 잰 벽시계 가운데 값."""
        fast = min(self.candidates(), key=self.bare)
        inside = self.wall(post("Edit", {"file_path": os.path.join(self.wt, "a.py")}, self.wt), python=fast)
        outside = self.wall(post("Bash", {"command": "ls"}, self.other, {"stdout": "x" * 5000}), python=fast)
        print("\n  훅 벽시계(가운데 값, %s): 작업 트리 안 %.1fms · 밖 %.1fms" % (fast, inside, outside))
        self.assertLess(inside, self.BUDGET_MS)
        self.assertLess(outside, self.BUDGET_MS)

    def test_own_cost_over_interpreter_is_small(self):
        """어느 파이썬이든 훅이 더하는 몫(json 을 읽는 인터프리터 대비)은 작다 — 기계가 바빠도 흔들리지 않게 차이로 잰다."""
        py = sys.executable
        base = self.bare(py, code="import json, os, time")
        inside = self.wall(post("Edit", {"file_path": os.path.join(self.wt, "a.py")}, self.wt), python=py)
        print("\n  훅 몫(%s): json 을 읽는 인터프리터 %.1fms · 훅 %.1fms · 차이 %.1fms" % (os.path.basename(py), base, inside, inside - base))
        self.assertLess(inside - base, 15)


if __name__ == "__main__":
    unittest.main()
