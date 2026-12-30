"""(2026-12-19) .gitignore 가 openspec/* 를 무시하는 저장소의 accept archive — web #266 · #270 이 「git add 실패」로 멈춘 일.

web 는 openspec/* · openspec/specs/* 를 무시하고 허용 목록(스펙 몇 개)만 추적한다. change 폴더 · e2e 결과는 강제로
추가돼 추적된다. archive 뒤 새 archive 폴더 · 새 스펙은 무시돼 `git status` 에 안 나오고, 맨 `git add -A` 는 무시 경로라
실패했다(실패 안 했으면 change 폴더 지우기만 커밋돼 내용을 잃었다). 고친 뒤:
1. 원격 없는 저장소 · PR 저장소 모두 archive 커밋에 archive 폴더(옮기기 전 change 폴더와 같은 파일) · 새 스펙 · 바뀐
   스펙이 들어가고, 이번 archive 와 상관없는 무시 파일(로컬에만 있는 스펙 · node_modules · change 폴더의 무시된 새 파일)은
   들어가지 않는다.
2. archive 가 파일을 잃으면 커밋 전 검사에서 멈추고 커밋하지 않는다(올려 둔 것도 내림).
3. 커밋 뒤 검사가 어긋나면 푸시하지 않는다.
4. git 실패 까닭에 끝의 「hint:」 줄 대신 그 앞 줄을 싣는다.
"""
import datetime as dt
import os
import shutil
import tempfile
import unittest

import helpers as H
from changeboard import config
from changeboard.actions import AcceptMachine, Ops, Stop
from test_events import T0, TODAY, Base, PrBase, ev

# web .gitignore 의 openspec 줄과 같은 꼴(허용 목록만 추적)
GITIGNORE = """\
node_modules/
openspec/
!openspec/
openspec/*
!openspec/config.yaml
!openspec/specs/
openspec/specs/*
!openspec/specs/old/
!openspec/specs/old/spec.md
"""

OLD_SPEC = ("# old\n\n## Purpose\n\n옛 스펙. 실제 openspec 검증을 지나도록 목적을 조금 길게 적어 둔다.\n\n## Requirements\n\n"
            "### Requirement: 옛것은 남는다\n시스템은 옛것을 남겨야 한다(SHALL).\n\n#### Scenario: 옛\n- **WHEN** 옛\n- **THEN** 남음\n")
REAL_DELTA = ("## ADDED Requirements\n\n### Requirement: %s는 나를 한다\n시스템은 가를 해야 한다(SHALL).\n\n"
              "#### Scenario: 가\n- **WHEN** 가\n- **THEN** 나\n")


def ignored(wt, path):
    """git check-ignore --no-index — 추적 여부와 상관없이 .gitignore 가 그 경로를 무시하는지."""
    try:
        H.git(wt, "check-ignore", "-q", "--no-index", path)
        return True
    except RuntimeError:
        return False


def commit_files(wt, ref="HEAD"):
    """그 커밋이 바꾼 파일 → {경로: A · D · M}(이름 바뀜을 따로 셈)."""
    out = H.git(wt, "show", "--no-renames", "--name-status", "--format=", ref)
    return {line.split("\t", 1)[1]: line.split("\t", 1)[0] for line in out.splitlines() if "\t" in line}


def ignored_untracked(wt):
    return set(x for x in H.git(wt, "ls-files", "-o", "-i", "--exclude-standard").splitlines() if x)


class IgnoredFixture:
    """change 브랜치: change 폴더 · e2e 를 강제로 추가해 커밋 + 커밋 뒤 로컬에만 있는 무시 파일 셋."""
    CHANGE_FILES = (".openspec.yaml", "proposal.md", "record.md", "specs/cap-a/spec.md", "specs/old/spec.md")

    def ignored_change(self, wt, name):
        cdir = os.path.join(wt, "openspec", "changes", name)
        H.write(os.path.join(cdir, "specs/old/spec.md"), H.VALID_DELTA.replace("가", "옛"))
        H.write(os.path.join(wt, "openspec/specs/cap-a/e2e/shot.txt"), "그림\n")     # web 처럼 e2e 결과는 강제 추적
        H.git(wt, "add", "-f", "openspec/changes/%s" % name, "openspec/specs/cap-a/e2e/shot.txt")

    def local_junk(self, wt, name):
        H.write(os.path.join(wt, "openspec/specs/local-only/spec.md"), "# 로컬에만\n")
        H.write(os.path.join(wt, "openspec/changes/%s/scratch.log" % name), "로그\n")
        H.write(os.path.join(wt, "node_modules/x/index.js"), "x\n")
        # 이 저장소에서 「맨 git add 가 실패하던」 조건이 맞는지 — change 폴더 · 새 스펙 · archive 폴더가 모두 무시 대상
        for p in ("openspec/changes/%s/proposal.md" % name, "openspec/specs/cap-a/spec.md",
                  "openspec/changes/archive/%s-%s/proposal.md" % (TODAY, name)):
            self.assertTrue(ignored(wt, p), p)
        self.assertFalse(ignored(wt, "openspec/specs/old/spec.md"))

    def assert_archive_commit(self, wt, name, ref="HEAD", day=TODAY):
        files = commit_files(wt, ref)
        dated = "openspec/changes/archive/%s-%s" % (day, name)
        want = {"openspec/changes/%s/%s" % (name, f): "D" for f in self.CHANGE_FILES}
        want.update({"%s/%s" % (dated, f): "A" for f in self.CHANGE_FILES})
        want.update({"openspec/specs/cap-a/spec.md": "A", "openspec/specs/old/spec.md": "M"})
        self.assertEqual(files, want)
        self.assertEqual(H.git(wt, "log", "-1", "--format=%s", ref).strip(), "archive: %s" % name)
        # archive 폴더 내용 = 검수한 change 폴더 내용(옮겼을 뿐)
        for f in self.CHANGE_FILES:
            self.assertEqual(H.git(wt, "rev-parse", "%s^:openspec/changes/%s/%s" % (ref, name, f)),
                             H.git(wt, "rev-parse", "%s:%s/%s" % (ref, dated, f)))
        self.assertIn("옛", H.git(wt, "show", "%s:openspec/specs/old/spec.md" % ref))
        # 이번 archive 와 상관없는 무시 파일은 그대로 남음(커밋에 없음) · 무시 안 된 미커밋 없음
        self.assertEqual(H.git(wt, "status", "--porcelain"), "")
        self.assertEqual(ignored_untracked(wt), {"openspec/specs/local-only/spec.md", "%s/scratch.log" % dated,
                                                 "node_modules/x/index.js"})


class IgnoredLocalRepoTest(IgnoredFixture, Base):
    """원격 없는 저장소 — archive 커밋 → main 병합(--no-ff)."""

    def setUp(self):
        super().setUp()
        self.repo = H.make_repo(self.root, "board")
        H.write(os.path.join(self.repo, ".gitignore"), GITIGNORE)
        H.write(os.path.join(self.repo, "openspec/specs/old/spec.md"), OLD_SPEC)
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "b", "repo": None, "paths": [self.repo]}]
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        self.wt = os.path.join(self.root, "wt-y")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/y", self.wt)
        H.write(os.path.join(self.wt, "code.txt"), "c\n")
        H.write_change(self.wt, "y", "와이", record="# 기록\n")
        self.ignored_change(self.wt, "y")
        self.head = H.commit_all(self.wt, "y")
        self.local_junk(self.wt, "y")
        self.changes = [{"key": "b/y", "stage": "검수 대기", "archivedAt": None, "pr": None,
                         "where": {"worktree": self.wt, "branch": "feat/y"}, "sources": ["worktree"]}]

    def tearDown(self):
        os.environ.pop("FAKE_OPENSPEC_DROP", None)
        super().tearDown()

    def test_archive_commits_moved_folder_and_new_spec_then_merges(self):
        rows = [ev("accept", "b/y")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")
        self.round(rows, T0 + 60)
        sha = H.git(self.wt, "rev-parse", "HEAD").strip()
        self.assertEqual(rows[0][6], "진행 중 — archive 커밋 %s · 병합할 차례" % sha[:7])
        self.assertEqual(H.git(self.wt, "rev-parse", "HEAD^").strip(), self.head)
        self.assert_archive_commit(self.wt, "y")
        self.round(rows, T0 + 120)
        main = H.git(self.repo, "rev-parse", "main").strip()
        self.assertEqual(rows[0][6], "병합됨 %s · archive openspec/changes/archive/%s-y" % (main[:7], TODAY))
        tree = set(H.git(self.repo, "ls-tree", "-r", "--name-only", "main", "--", "openspec").split())
        self.assertIn("openspec/changes/archive/%s-y/proposal.md" % TODAY, tree)
        self.assertIn("openspec/specs/cap-a/spec.md", tree)
        self.assertFalse([p for p in tree if p.startswith("openspec/changes/y/")])
        self.assertFalse([p for p in tree if "local-only" in p or "scratch.log" in p])

    @unittest.skipUnless(shutil.which("openspec"), "openspec CLI 없음")
    def test_real_openspec(self):
        """실제 openspec CLI(web 와 같은 것) — 새 스펙(cap-a) · 있던 스펙(old) 모두 archive 커밋에."""
        config.OPENSPEC_BIN = None
        cdir = os.path.join(self.wt, "openspec/changes/y")
        H.write(os.path.join(cdir, "proposal.md"),
                "# 와이\n\n## Why\n\n" + "이유를 충분히 길게 적어 둔다. " * 5 + "\n\n## What Changes\n\n- 가\n")
        H.write(os.path.join(cdir, "specs/cap-a/spec.md"), REAL_DELTA % "가")
        H.write(os.path.join(cdir, "specs/old/spec.md"), REAL_DELTA % "옛")
        H.git(self.wt, "commit", "-q", "-a", "-m", "실제 openspec 이 받는 문서")
        self.head = H.git(self.wt, "rev-parse", "HEAD").strip()
        day = dt.datetime.now(dt.timezone.utc).date().isoformat()     # 실제 CLI 는 archive 날짜를 UTC 로
        rows = [ev("accept", "b/y")]
        self.round(rows, T0)
        self.round(rows, T0 + 60)
        self.assertTrue(rows[0][6].startswith("진행 중 — archive 커밋 "), rows[0][6])
        self.assert_archive_commit(self.wt, "y", day=day)
        self.assertIn("가는 나를 한다", H.git(self.wt, "show", "HEAD:openspec/specs/cap-a/spec.md"))
        self.round(rows, T0 + 120)
        self.assertTrue(rows[0][6].startswith("병합됨 "), rows[0][6])

    def test_lost_file_stops_before_commit(self):
        """archive 가 파일을 잃으면(archive 폴더 4개 · change 폴더 5개) 커밋하지 않고 멈춤 — 올려 둔 것도 내림."""
        os.environ["FAKE_OPENSPEC_DROP"] = "record.md"
        main0 = H.git(self.repo, "rev-parse", "main").strip()
        rows = [ev("accept", "b/y")]
        self.round(rows, T0)
        self.round(rows, T0 + 60)
        self.assertEqual(rows[0][6], "실패: archive 커밋 검사 — archive 폴더 4개 · 옮기기 전 change 폴더 5개 — 커밋하지 않음")
        self.assertEqual(self.action("b/y")["step"], "stopped")
        self.assertEqual(H.git(self.wt, "rev-parse", "HEAD").strip(), self.head)      # archive 커밋 없음
        self.assertEqual(H.git(self.wt, "diff", "--cached", "--name-only"), "")        # 올려 둔 것 없음
        self.round(rows, T0 + 120)                                                     # 다시 시도하지 않음
        self.assertEqual(H.git(self.repo, "rev-parse", "main").strip(), main0)


class IgnoredPrRepoTest(IgnoredFixture, PrBase):
    """PR 저장소(web 와 같은 길) — archive 커밋 → 푸시 → 병합."""

    def setUp(self):
        super().setUp()
        H.write(os.path.join(self.clone, ".gitignore"), GITIGNORE)
        H.commit_all(self.clone, "gitignore")
        H.git(self.clone, "push", "-q", "origin", "main")
        self.make_branch(extra=lambda wt: self.ignored_change(wt, "x"))
        self.local_junk(self.wt, "x")

    def test_archive_commit_pushed_with_moved_folder_and_new_spec(self):
        rows = [ev("accept", "r/x", "head=%s" % self.head[:10])]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")
        self.round(rows, T0 + 60)
        new = self.origin_tip()
        self.assertNotEqual(new, self.head)
        self.assertEqual(rows[0][6], "진행 중 — archive 커밋 %s 푸시 · CI 기다림" % new[:7])
        self.assertEqual(H.git(self.wt, "rev-parse", "HEAD").strip(), new)
        self.assert_archive_commit(self.wt, "x")
        self.round(rows, T0 + 130)
        self.assertEqual(self.action("r/x")["step"], "done")
        self.assertEqual(self.merges(), ["pr merge 5 -R o/r --merge --match-head-commit %s" % new])

    def test_mismatch_after_commit_does_not_push(self):
        """커밋 뒤 검사가 어긋나면(여기선 가짜로) 푸시 · 병합하지 않고 멈춤."""
        real = AcceptMachine._archive_mismatch
        AcceptMachine._archive_mismatch = lambda self_, wt, ref, *a: "가짜 어긋남" if ref else real(self_, wt, ref, *a)
        try:
            rows = [ev("accept", "r/x")]
            self.round(rows, T0)
            self.round(rows, T0 + 60)
        finally:
            AcceptMachine._archive_mismatch = real
        sha = H.git(self.wt, "rev-parse", "HEAD").strip()
        self.assertNotEqual(sha, self.head)
        self.assertEqual(rows[0][6], "실패: archive 커밋 검사 — 가짜 어긋남 — 커밋 %s 는 푸시 · 병합하지 않음" % sha[:7])
        self.assertEqual(self.action("r/x")["step"], "stopped")
        self.assertEqual(self.origin_tip(), self.head)
        self.assertEqual(self.merges(), [])


class GitFailureReasonTest(unittest.TestCase):
    """git 실패 까닭 — 끝의 「hint:」 안내 대신 그 앞 줄(무시 경로 이름)."""

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-ign-"))
        self.gitsb = H.GitSandbox(self.root).__enter__()

    def tearDown(self):
        self.gitsb.__exit__()
        shutil.rmtree(self.root, ignore_errors=True)

    def test_hint_lines_are_skipped(self):
        repo = H.make_repo(self.root)
        H.write(os.path.join(repo, ".gitignore"), GITIGNORE)
        H.commit_all(repo)
        H.write(os.path.join(repo, "openspec/changes/y/proposal.md"), "# y\n")
        with self.assertRaises(Stop) as cm:
            Ops(gh=object()).mut_git(["add", "-A", "--", "openspec/changes/y/proposal.md"], repo, "git add")
        self.assertNotIn("hint:", str(cm.exception))
        self.assertEqual(str(cm.exception), "실패: git add 실패(openspec/changes)")


if __name__ == "__main__":
    unittest.main()
