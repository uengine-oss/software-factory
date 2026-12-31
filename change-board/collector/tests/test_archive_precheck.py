"""archive 미리 보기(change archive-precheck · 2026-12-07) — openspec archive 가 종료 코드 0 으로 멈춰도 실패로 본다.

1. 수집기 accept: 출력의 멈춤 신호(「Aborted」 · 「Validation errors」)로 멈추고, 까닭에 스펙 이름 · ✗ 줄을 싣는다.
   가짜 openspec(종료 0 + Aborted 출력)으로, 실제 openspec 이 있으면 본 스펙이 깨진 원격 없는 저장소로도.
2. review-request.sh 새 판: 임시 사본에서 archive 를 미리 돌려 실패하면 종료 2 · 검수 요청 줄을 쓰지 않는다. 고치면 통과.
   새 판 경로는 CHANGEBOARD_REVIEW_REQUEST(기본 .claude/tools/change/review-request.sh). 실제 openspec CLI 가 필요하다.
"""
import datetime as dt
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers as H
from changeboard import actions, config
from changeboard.actions import Ops, Stop, archive_abort_reason
from test_events import T0, Base, ev

REVIEW_SCRIPT = os.environ.get("CHANGEBOARD_REVIEW_REQUEST") or os.path.join(config.TOOLS_DIR, "review-request.sh")
SHALL_ERR = "Requirement must contain SHALL or MUST keyword"

# openspec 1.3.1 이 실제 제품 저장소의 openspec/ 사본에서 찍은 출력 — 종료 코드 0
LITE_ABORT = """Proposal warnings in proposal.md (non-blocking):
  ⚠ Consider splitting changes with more than 10 deltas
Task status: 40/45 tasks
Warning: 5 incomplete task(s) found. Continuing due to --yes flag.

Specs to update:
  chat-artifacts: update
  project-room: update
  variation-seats: update

Validation errors in rebuilt spec for chat-artifacts (will not write changes):
  ✗ Requirement must contain SHALL or MUST keyword
Aborted. No files were changed.
"""

DELTA_ABORT = """
Validation errors in change delta specs:
  ✗ ADDED "가" must contain SHALL or MUST
  ✗ ADDED "가" must include at least one scenario
  ✗ ADDED "가" must contain SHALL or MUST

Validation failed. Please fix the errors before archiving.
To skip validation (not recommended), use --no-validate flag.
"""

MERGE_ABORT = """Task status: No tasks

Specs to update:
  cap-a: update
cap-a MODIFIED failed for header "### Requirement: 없는 것" - not found
Aborted. No files were changed.
"""

ARCHIVED = """Task status: No tasks

Specs to update:
  cap-a: create
Totals: + 1, ~ 0, - 0, → 0
Specs updated successfully.
Change 'x' archived as '2026-12-07-x'.
"""

# 출력만 찍고 종료 코드는 ABORT_RC(기본 0) — change 폴더는 옮기지 않는다(openspec 이 멈춘 것처럼)
ABORT_OPENSPEC = r"""#!/usr/bin/env python3
import os, sys
log = os.environ.get("FAKE_OPENSPEC_LOG")
if log:
    with open(log, "a") as f:
        f.write(os.getcwd() + " " + " ".join(sys.argv[1:]) + "\n")
sys.stdout.write(open(os.environ["ABORT_OUTPUT"], encoding="utf-8").read())
sys.exit(int(os.environ.get("ABORT_RC", "0")))
"""


def abort_openspec(root, output, rc=0):
    """가짜 openspec — 실행 파일 경로를 준다(출력 · 종료 코드는 환경 변수로)."""
    out = os.path.join(root, "abort-output.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write(output)
    os.environ["ABORT_OUTPUT"], os.environ["ABORT_RC"] = out, str(rc)
    return H.write_exe(os.path.join(root, "bin-abort", "openspec"), ABORT_OPENSPEC)


class AbortReasonTest(unittest.TestCase):
    """출력 → 까닭(사람 말이 아니라 도구 출력의 고정 문구)."""

    def test_rebuilt_spec(self):
        self.assertEqual(archive_abort_reason(LITE_ABORT), "chat-artifacts: " + SHALL_ERR)

    def test_delta_specs_dedupes_errors(self):
        self.assertEqual(archive_abort_reason(DELTA_ABORT),
                         'ADDED "가" must contain SHALL or MUST · ADDED "가" must include at least one scenario')

    def test_merge_failure_without_cross_lines(self):
        self.assertEqual(archive_abort_reason(MERGE_ABORT),
                         'cap-a MODIFIED failed for header "### Requirement: 없는 것" - not found')

    def test_success_and_empty_are_not_aborts(self):
        self.assertIsNone(archive_abort_reason(ARCHIVED))
        self.assertIsNone(archive_abort_reason(""))
        self.assertIsNone(archive_abort_reason(None))

    def test_length_follows_reason_rule(self):
        long = LITE_ABORT.replace(SHALL_ERR, "x" * 400)
        why = archive_abort_reason(long)
        self.assertEqual(len(why), 160)
        self.assertTrue(why.startswith("chat-artifacts: xxx"))


class MutArchiveTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-abort-"))
        self.saved = config.OPENSPEC_BIN

    def tearDown(self):
        config.OPENSPEC_BIN = self.saved
        for k in ("ABORT_OUTPUT", "ABORT_RC"):
            os.environ.pop(k, None)
        shutil.rmtree(self.root, ignore_errors=True)

    def stop_of(self, output, rc=0):
        config.OPENSPEC_BIN = abort_openspec(self.root, output, rc)
        with self.assertRaises(Stop) as cm:
            Ops(gh=object()).mut_openspec_archive("x", self.root)
        return str(cm.exception)

    def test_exit_zero_abort_is_a_failure(self):
        self.assertEqual(self.stop_of(LITE_ABORT), "실패: archive 검증 — chat-artifacts: " + SHALL_ERR)

    def test_nonzero_exit_with_abort_shows_the_check(self):
        self.assertEqual(self.stop_of(DELTA_ABORT, rc=1),
                         '실패: archive 검증 — ADDED "가" must contain SHALL or MUST · '
                         'ADDED "가" must include at least one scenario')

    def test_other_failure_keeps_old_reason(self):
        self.assertEqual(self.stop_of("Error: Change 'x' not found.\n", rc=1),
                         "실패: openspec archive 실패(Error: Change 'x' not found.)")

    def test_success_returns_output(self):
        config.OPENSPEC_BIN = abort_openspec(self.root, ARCHIVED, 0)
        self.assertEqual(Ops(gh=object()).mut_openspec_archive("x", self.root), ARCHIVED)


class AcceptAbortTest(Base):
    """accept 의 archive 걸음 — 종료 코드 0 인 멈춤을 그대로 까닭으로 남기고 커밋하지 않는다."""

    def setUp(self):
        super().setUp()
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "b", "repo": None, "paths": [self.repo]}]
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()

    def tearDown(self):
        for k in ("ABORT_OUTPUT", "ABORT_RC"):
            os.environ.pop(k, None)
        super().tearDown()

    def branch_change(self):
        self.wt = os.path.join(self.root, "wt-y")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/y", self.wt)
        H.write(os.path.join(self.wt, "code.txt"), "c\n")
        H.write_change(self.wt, "y", "와이", record="# 기록\n")
        self.head = H.commit_all(self.wt, "y")
        self.changes = [{"key": "b/y", "stage": "검수 대기", "archivedAt": None, "pr": None,
                         "where": {"worktree": self.wt, "branch": "feat/y"}, "sources": ["worktree"]}]

    def accept(self):
        main0 = H.git(self.repo, "rev-parse", "main").strip()
        rows = [ev("accept", "b/y")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")
        self.round(rows, T0 + 60)
        self.assertEqual(self.action("b/y")["step"], "stopped")
        self.assertEqual(H.git(self.wt, "rev-parse", "HEAD").strip(), self.head)        # archive 커밋 없음
        self.assertEqual(H.git(self.repo, "rev-parse", "main").strip(), main0)           # 병합 없음
        self.assertTrue(os.path.isdir(os.path.join(self.wt, "openspec/changes/y")))
        stops = [x for x in self.inbox() if x.get("status") == "멈춤"]
        self.assertEqual([x["result"] for x in stops], [rows[0][6]])
        return rows[0][6]

    def test_fake_openspec_exit_zero_abort(self):
        self.branch_change()
        config.OPENSPEC_BIN = abort_openspec(self.root, LITE_ABORT, 0)
        self.assertEqual(self.accept(), "실패: archive 검증 — chat-artifacts: " + SHALL_ERR)

    @unittest.skipUnless(shutil.which("openspec"), "openspec CLI 없음")
    def test_real_openspec_broken_main_spec(self):
        """main 의 본 스펙 cap-a 에 SHALL 없는 요구사항(배경 문단으로 시작) — change 의 delta 는 맞아도 합친 스펙이 걸린다."""
        H.write(os.path.join(self.repo, "openspec/specs/cap-a/spec.md"), BROKEN_MAIN)
        H.commit_all(self.repo, "broken main spec")
        self.branch_change()
        config.OPENSPEC_BIN = None
        p = subprocess.run(["openspec", "validate", "y"], cwd=self.wt, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(p.returncode, 0, p.stdout)                 # change 만 검증하면 통과 — 그래서 검수 전에 몰랐다
        self.assertEqual(self.accept(), "실패: archive 검증 — cap-a: " + SHALL_ERR)


BROKEN_MAIN = """# cap-a

## Purpose

가 · 나를 다루는 기능의 약속을 적어 둔 스펙이다. 요구사항마다 시나리오가 있다.

## Requirements

### Requirement: 나는 다를 한다
시스템은 나를 하면 다를 해야 한다(SHALL).

#### Scenario: 나
- **WHEN** 나
- **THEN** 다

### Requirement: 라는 겹치지 않는다
2026-11-24 운영 화면에서 사용자가 보고했다. 라와 마가 겹쳐 보였다.

시스템은 라와 마가 겹치지 않게 해야 한다(SHALL).

#### Scenario: 라
- **WHEN** 라
- **THEN** 마
"""

FIXED_MAIN = BROKEN_MAIN.replace("### Requirement: 라는 겹치지 않는다\n",
                                 "### Requirement: 라는 겹치지 않는다\n시스템은 라와 마가 겹치지 않게 해야 한다(SHALL).\n\n")


@unittest.skipUnless(os.path.isfile(REVIEW_SCRIPT) and shutil.which("openspec") and H.BASH, "review-request.sh · openspec CLI · bash 가운데 없는 것이 있음")
class ReviewRequestPrecheckTest(unittest.TestCase):
    """review-request.sh 새 판 — 검수 요청 전에 임시 사본에서 archive 를 미리 돌린다(실제 openspec)."""

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-precheck-"))
        self.repo = os.path.join(self.root, "repo")
        H.write(os.path.join(self.repo, "openspec/config.yaml"), "schema: spec-driven\n")
        H.write(os.path.join(self.repo, "openspec/specs/cap-a/spec.md"), BROKEN_MAIN)
        H.write(os.path.join(self.repo, "openspec/specs/cap-a/shots/big.png"), "그림 대신\n")
        H.write_change(self.repo, "x", "엑스")
        H.write_change(self.repo, "other", "다른 것")
        H.write(os.path.join(self.repo, "openspec/changes/archive/2026-12-01-old/proposal.md"), "# 옛것\n")
        self.ch = os.path.join(self.repo, "openspec/changes/x")
        H.write_verify(self.ch)          # 검수 요청 관문(verify.md 통과) — 여기서 보는 것은 그 뒤의 archive 미리 보기
        self.rec = os.path.join(self.ch, "record.md")
        self.tmp = os.path.join(self.root, "tmp")
        os.makedirs(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_script(self, *args, **env):
        e = dict(os.environ, TMPDIR=self.tmp, CHANGEBOARD_ROOT=os.path.join(self.root, "없는-보드"))   # 다른 관문은 건너뜀(test_common_tools 가 본다)
        e.pop("CHANGEBOARD_OPENSPEC", None)
        e.update(env)
        return subprocess.run([H.BASH, REVIEW_SCRIPT] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, text=True, timeout=300, env=e)

    def tree(self):
        out = {}
        for d, _, files in os.walk(self.repo):
            for f in files:
                p = os.path.join(d, f)
                with open(p, "rb") as fh:
                    out[os.path.relpath(p, self.repo)] = fh.read()
        return out

    def assert_refused(self, p, before):
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("검수 요청 거절 — archive 미리 보기 실패", p.stderr)
        self.assertFalse(os.path.exists(self.rec))                  # 줄을 쓰지 않음
        self.assertEqual(self.tree(), before)                       # 실제 파일은 그대로
        self.assertEqual(os.listdir(self.tmp), [])                  # 임시 폴더는 지움

    def test_broken_main_spec_refuses_then_fixed_passes(self):
        before = self.tree()
        p = self.run_script(self.ch, "--at", "2026-12-07 10:00")
        self.assert_refused(p, before)
        self.assertIn("openspec 이 멈춤 — 종료 코드 0", p.stderr)
        self.assertIn("  스펙: cap-a", p.stderr)
        self.assertIn("  ✗ " + SHALL_ERR, p.stderr)
        self.assertIn("본 스펙 openspec/specs/cap-a/spec.md", p.stderr)
        self.assertIn("2번째 「라는 겹치지 않는다」: " + SHALL_ERR, p.stderr)       # 고칠 요구사항
        self.assertIn("openspec/changes/x/specs/cap-a/spec.md", p.stderr)
        # 고치면 통과 — 줄을 쓰고, 그 밖의 실제 파일은 그대로
        H.write(os.path.join(self.repo, "openspec/specs/cap-a/spec.md"), FIXED_MAIN)
        before = self.tree()
        p = self.run_script(self.ch, "--at", "2026-12-07 10:05")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("archive 미리 보기 통과", p.stdout)
        with open(self.rec, encoding="utf-8") as f:
            self.assertEqual(f.read(), "# 기록 — x\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-07 10:05\n")
        after = self.tree()
        after.pop(os.path.relpath(self.rec, self.repo))
        self.assertEqual(after, before)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_broken_delta_refuses(self):
        H.write(os.path.join(self.repo, "openspec/specs/cap-a/spec.md"), FIXED_MAIN)
        H.write(os.path.join(self.ch, "specs/cap-a/spec.md"), "## ADDED Requirements\n\n### Requirement: 바\n바를 한다.\n\n"
                                                             "#### Scenario: 바\n- **WHEN** 바\n- **THEN** 사\n")
        H.write_verify(self.ch)          # delta 를 바꿨으니 다시 검증(실제 흐름: spec-check → review-request)
        before = self.tree()
        p = self.run_script(self.ch)
        self.assert_refused(p, before)
        self.assertIn('  ✗ ADDED "바" must contain SHALL or MUST', p.stderr)
        self.assertIn("openspec/changes/x/specs/<스펙>/spec.md", p.stderr)

    def test_folder_left_without_signal_refuses(self):
        """마지막 방어선 — 멈춤 신호 없이 종료 코드 0 인데 change 폴더가 남았다(가짜 openspec)."""
        fake = abort_openspec(self.root, "Task status: No tasks\n", 0)
        try:
            before = self.tree()
            p = self.run_script(self.ch, CHANGEBOARD_OPENSPEC=fake)
            self.assert_refused(p, before)
            self.assertIn("archive 뒤에도 change 폴더가 남음", p.stderr)
        finally:
            os.environ.pop("ABORT_OUTPUT", None)
            os.environ.pop("ABORT_RC", None)

    def test_without_openspec_cli_writes_as_before(self):
        p = self.run_script(self.ch, "--at", "2026-12-07 11:00", CHANGEBOARD_OPENSPEC=os.path.join(self.root, "없음"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("openspec CLI 를 찾지 못함 — archive 미리 보기를 건너뜀", p.stderr)
        with open(self.rec, encoding="utf-8") as f:
            self.assertIn("- 검수 요청 · 2026-12-07 11:00", f.read())

    def test_clear_does_not_check(self):
        with open(self.rec, "w", encoding="utf-8") as f:
            f.write("# 기록 — x\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-07 09:00\n")
        p = self.run_script(self.ch, "--clear")                     # 본 스펙이 깨져 있어도 지우기는 된다
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(self.rec, encoding="utf-8") as f:
            self.assertEqual(f.read(), "# 기록 — x\n")

    def test_abort_marks_are_the_same(self):
        with open(REVIEW_SCRIPT, encoding="utf-8") as f:
            line = [x for x in f if x.startswith("OPENSPEC_ABORT_MARKS=")][0]
        self.assertEqual(line.strip(), "OPENSPEC_ABORT_MARKS='%s'" % "|".join(actions.OPENSPEC_ABORT_MARKS))


if __name__ == "__main__":
    unittest.main()
