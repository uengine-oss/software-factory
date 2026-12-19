"""2단계 「받은 사건」 — accept 상태 기계 · 서브모듈 먼저 병합 · 미커밋 거절 · head 불일치 · CI 실패/시간 초과 ·
멱등 · 보류 · drop · feedback · 원격 없는 저장소 · 코드 없는 change · dry-run · 한 회차 끝까지.

임시 git 저장소(맨 저장소 = GitHub 대신) + PATH 앞의 가짜 gh(PR · 트리 · 비교를 맨 저장소에서 계산) +
가짜 openspec + 가짜 시트로. 실제 openspec CLI 가 있으면 원격 없는 저장소 흐름 하나를 그것으로도 돈다.
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import unittest

import helpers as H
from changeboard import config, events, sheet
from changeboard.actions import Ops
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_CHANGES, TAB_EVENTS, load_json, save_json

TODAY = dt.date.today().isoformat()
REVIEW_REQUEST = os.environ.get("CHANGEBOARD_REVIEW_REQUEST") or os.path.join(config.TOOLS_DIR, "review-request.sh")
T0 = H.NOW


def ev(kind, key, text="", who="po@example.invalid", at="2026-12-05T21:00:00+09:00"):
    return [at, who, key, kind, text, "", ""]


def apply(rows, writes):
    """시트에 결과 쓰기를 흉내(F · G)."""
    for rng, vals in writes:
        r = int(rng.split("!F")[1].split(":")[0])
        rows[r - 2][5], rows[r - 2][6] = vals[0]


class Base(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.saved_bin = config.OPENSPEC_BIN
        config.OPENSPEC_BIN = H.fake_openspec(self.root)
        os.environ["FAKE_OPENSPEC_LOG"] = os.path.join(self.root, "openspec.log")
        self.logs = []
        self.gh = None

    def tearDown(self):
        if self.gh:
            self.gh.__exit__()
        config.OPENSPEC_BIN = self.saved_bin
        os.environ.pop("FAKE_OPENSPEC_LOG", None)
        os.environ.pop("FAKE_OPENSPEC_FAIL", None)
        self.gitsb.__exit__()
        self.env.__exit__()

    def round(self, rows, now, changes=None, repos=None):
        proc = events.Processor(repos or self.repos, changes or self.changes, ops=Ops(log=self.logs.append),
                                now=now, log=self.logs.append)
        writes = proc.run(rows)
        proc.save()
        apply(rows, writes) if rows is not None else None
        return proc, writes

    def action(self, key):
        return (load_json(config.actions_file(), {}) or {}).get("actions", {}).get(key)

    def inbox(self):
        try:
            with open(config.inbox_file()) as f:
                return [json.loads(x) for x in f if x.strip()]
        except OSError:
            return []


# ---- GitHub PR 이 있는 저장소 ----------------------------------------------------------------------

class PrBase(Base):
    def setUp(self):
        super().setUp()
        root = self.root
        self.origin = os.path.join(root, "origin.git")
        H.git(root, "init", "-q", "--bare", self.origin)
        self.clone = os.path.join(root, "clone")
        H.git(root, "clone", "-q", self.origin, self.clone)
        H.write(os.path.join(self.clone, "README.md"), "x\n")
        H.write(os.path.join(self.clone, "openspec", "config.yaml"), "schema: spec-driven\n")
        H.write(os.path.join(self.clone, "openspec", "specs", "old", "spec.md"), "# old\n")
        H.commit_all(self.clone, "main")
        H.git(self.clone, "push", "-q", "origin", "main")
        self.repos = [{"short": "r", "repo": "o/r", "paths": [self.clone]}]
        self.fixture = {"live": {"repos": {"o/r": {"bare": self.origin}},
                                 "prs": {"o/r#5": {"headRefName": "feat/x", "baseRefName": "main", "state": "OPEN",
                                                   "ci": None}}}}

    def make_branch(self, archived=False, worktree=True, extra=None):
        self.wt = os.path.join(self.root, "wt-x")
        H.git(self.clone, "worktree", "add", "-q", "-b", "feat/x", self.wt)
        H.write(os.path.join(self.wt, "app.txt"), "code\n")
        H.write_change(self.wt, "x", "엑스", record="# 기록\n", archive_date="2026-12-04" if archived else None)
        if extra:
            extra(self.wt)
        self.head = H.commit_all(self.wt, "x")
        H.git(self.wt, "push", "-q", "origin", "feat/x")
        if not worktree:
            H.git(self.clone, "worktree", "remove", "--force", self.wt)
            H.git(self.clone, "branch", "-q", "-D", "feat/x")
            self.wt = None
        self.changes = [{"key": "r/x", "stage": "검수 대기", "archivedAt": None,
                         "pr": {"number": 5, "state": "OPEN", "head": self.head},
                         "where": {"worktree": self.wt, "branch": "feat/x"}, "sources": ["worktree", "pr"]}]
        self.gh = H.FakeGh(self.root, self.fixture).__enter__()

    def fx(self, fn):
        with open(self.gh.fixture_path) as f:
            d = json.load(f)
        fn(d)
        self.gh.set(d)

    def origin_tip(self, branch="feat/x"):
        return H.git(self.root, "--git-dir", self.origin, "rev-parse", "refs/heads/" + branch).strip()

    def merges(self):
        return [c for c in self.gh.calls() if c.startswith("pr merge")]


class AcceptPrTest(PrBase):
    def test_state_machine_happy_path(self):
        self.make_branch()
        H.write(os.path.join(self.wt, "openspec/changes/x/record.md"), "# 기록\n\n- 피드백 덧붙임\n")  # change 안 미커밋은 함께
        rows = [ev("accept", "r/x", "head=%s" % self.head[:10])]
        self.round(rows, T0)
        a = self.action("r/x")
        self.assertEqual((a["step"], a["mode"]), ("archive", "pr"))
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")
        self.assertTrue(rows[0][5])                                   # 처리 시각
        self.assertEqual(self.origin_tip(), self.head)                # 확인 걸음은 아무것도 바꾸지 않음

        self.round(rows, T0 + 60)                                     # 둘째 걸음: archive → 커밋 → 푸시
        a = self.action("r/x")
        new = self.origin_tip()
        self.assertNotEqual(new, self.head)
        self.assertEqual(a["step"], "ci")
        self.assertEqual(rows[0][6], "진행 중 — archive 커밋 %s 푸시 · CI 기다림" % new[:7])
        msg = H.git(self.wt, "log", "-1", "--format=%s").strip()
        self.assertEqual(msg, "archive: x")
        files = H.git(self.wt, "show", "--name-only", "--format=", "HEAD").split()
        self.assertTrue(files)
        for f in files:
            self.assertTrue(f.startswith(("openspec/changes/x/", "openspec/changes/archive/%s-x/" % TODAY,
                                          "openspec/specs/")), f)
        self.assertIn("openspec/changes/archive/%s-x/record.md" % TODAY, files)
        self.assertIn("openspec/specs/cap-a/spec.md", files)
        self.assertEqual(H.git(self.wt, "status", "--porcelain"), "")

        self.round(rows, T0 + 70)                                     # 푸시 직후 — 검사가 붙기 전엔 기다림
        self.assertEqual(self.action("r/x")["step"], "ci")
        self.assertEqual(self.merges(), [])

        self.round(rows, T0 + 130)                                    # 검사 없음 → 병합
        a = self.action("r/x")
        self.assertEqual(a["step"], "done")
        self.assertEqual(self.merges(), ["pr merge 5 -R o/r --merge --match-head-commit %s" % new])
        self.assertRegex(rows[0][6], r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/%s-x$" % TODAY)
        kinds = [(x["kind"], x["status"]) for x in self.inbox()]
        self.assertEqual(kinds, [("accept", "진행"), ("accept", "진행"), ("accept", "병합")])   # 걸음이 바뀔 때만

        self.round(rows, T0 + 190)                                    # 끝난 뒤엔 아무것도 안 함
        self.assertEqual(len(self.merges()), 1)

    def test_already_archived_in_pr_merges_without_new_commit(self):
        self.make_branch(archived=True)
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(ci={"*": "SUCCESS"}))
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(self.action("r/x")["step"], "ci")
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · PR 안에서 이미 archive · 병합할 차례")
        self.round(rows, T0 + 60)
        self.assertEqual(self.merges(), ["pr merge 5 -R o/r --merge --match-head-commit %s" % self.head])
        self.assertRegex(rows[0][6], r"^병합됨 [0-9a-f]{7} · archive openspec/changes/archive/2026-12-04-x$")
        self.assertEqual(self.origin_tip(), self.head)

    def test_no_local_worktree_uses_temp_worktree(self):
        self.make_branch(worktree=False)
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        a = self.action("r/x")
        self.assertTrue(a["tmp"])
        self.round(rows, T0 + 60)
        a = self.action("r/x")
        self.assertEqual(a["step"], "ci")
        tmp = a["tmpPath"]
        self.assertTrue(tmp.startswith(config.tmp_worktrees_dir()))
        self.assertNotEqual(self.origin_tip(), self.head)
        self.round(rows, T0 + 120)
        self.assertEqual(self.action("r/x")["step"], "done")
        self.assertFalse(os.path.exists(tmp))                        # 임시 작업 트리는 지움
        self.assertNotIn(tmp, H.git(self.clone, "worktree", "list"))

    def test_uncommitted_outside_change_refuses(self):
        self.make_branch()
        H.write(os.path.join(self.wt, "app.txt"), "고치는 중\n")
        H.write(os.path.join(self.wt, "notes.tmp"), "x\n")
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "작업 트리에 미커밋 — change 밖 2개")
        self.assertEqual(self.action("r/x")["step"], "stopped")
        n = len(self.gh.calls())
        self.round(rows, T0 + 60)                                     # 다시 시도하지 않음
        self.assertEqual(self.origin_tip(), self.head)
        self.assertEqual(len(self.gh.calls()), n)

    def test_head_mismatch_stops(self):
        self.make_branch()
        rows = [ev("accept", "r/x", "head=deadbeef0")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "실패: head 가 바뀜(검수한 것 deadbee · 지금 %s)" % self.head[:7])
        self.assertEqual(self.action("r/x")["step"], "stopped")

    def test_new_push_between_steps_stops(self):
        self.make_branch()
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        H.write(os.path.join(self.wt, "more.txt"), "y\n")
        H.commit_all(self.wt, "더")
        H.git(self.wt, "push", "-q", "origin", "feat/x")
        self.round(rows, T0 + 60)
        self.assertTrue(rows[0][6].startswith("실패: head 가 바뀜(확인한 것 %s" % self.head[:7]), rows[0][6])

    def test_ci_failure_after_archive(self):
        self.make_branch()
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(ci={"*": "SUCCESS"}))
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.round(rows, T0 + 60)
        self.assertEqual(self.action("r/x")["step"], "ci")
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(ci={"*": "FAILURE"}))
        self.round(rows, T0 + 120)
        self.assertEqual(rows[0][6], "실패: CI 실패")
        self.assertEqual(self.merges(), [])
        self.assertEqual(self.inbox()[-1]["status"], "멈춤")

    def test_ci_timeout(self):
        self.make_branch()
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.round(rows, T0 + 60)
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(ci={"*": "PENDING"}))
        self.round(rows, T0 + 600)
        self.assertEqual(rows[0][6], "진행 중 — CI 기다림(%s)" % self.origin_tip()[:7])
        self.round(rows, T0 + 60 + config.ACCEPT_CI_TIMEOUT_SEC + 1)
        self.assertEqual(rows[0][6], "실패: CI 시간 초과(60분)")
        self.assertEqual(self.merges(), [])

    def test_checks_on_old_head_wait_for_new_checks(self):
        self.make_branch()
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(ci={"*": None, self.head: "SUCCESS"}))
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.round(rows, T0 + 60)
        self.round(rows, T0 + 300)                    # 새 head 에 검사가 아직 없음 → 병합하지 않고 기다림
        self.assertEqual(self.action("r/x")["step"], "ci")
        self.assertEqual(self.merges(), [])
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(ci={"*": "SUCCESS"}))
        self.round(rows, T0 + 360)
        self.assertEqual(self.action("r/x")["step"], "done")

    def test_accept_refused_before_review_stage(self):
        """(v1.3) PR 저장소도 같다 — 「구현 중」(초안 PR) · 「병합 실패」면 GitHub 을 부르지도 않는다."""
        self.make_branch()
        for i, stage in enumerate(("구현 중", "병합 실패")):
            self.changes[0]["stage"] = stage
            rows = [ev("accept", "r/x", at="T%d" % i)]
            self.round(rows, T0 + i)
            self.assertEqual(rows[0][6], "거절: 아직 검수 대기가 아님(%s)" % stage)
        self.assertIsNone(self.action("r/x"))
        self.assertFalse(any(c.startswith("pr ") for c in self.gh.calls()))
        self.assertEqual(self.origin_tip(), self.head)

    def test_draft_conflict_and_merge_refused(self):
        self.make_branch()
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(isDraft=True))
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "실패: PR 이 초안")
        self.fx(lambda d: d["live"]["prs"]["o/r#5"].update(isDraft=False, mergeable="CONFLICTING"))
        rows.append(ev("accept", "r/x", at="2026-12-05T21:05:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "실패: 충돌")
        self.fx(lambda d: (d["live"]["prs"]["o/r#5"].update(mergeable="MERGEABLE"), d["live"].update(mergeFail=True)))
        rows.append(ev("accept", "r/x", at="2026-12-05T21:10:00+09:00"))
        for i, t in enumerate((120, 180, 240)):
            self.round(rows, T0 + t)
        self.assertTrue(rows[2][6].startswith("실패: 병합 실패(GraphQL: Base branch policy"), rows[2][6])

    def test_pr_with_another_new_change_stops(self):
        self.make_branch(extra=lambda wt: H.write_change(wt, "y", "와이"))
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "실패: PR #5 에 다른 change 도 있음(r/y) — 한 PR 의 여러 change 는 채팅으로")
        self.assertEqual(self.origin_tip(), self.head)

    def test_pr_archiving_a_change_already_on_main_is_fine(self):
        H.write_change(self.clone, "z", "main 의 제트")
        H.commit_all(self.clone, "z")
        H.git(self.clone, "push", "-q", "origin", "main")
        def archive_z(wt):
            os.makedirs(os.path.join(wt, "openspec/changes/archive"), exist_ok=True)
            H.git(wt, "mv", "openspec/changes/z", "openspec/changes/archive/2026-12-04-z")
        self.make_branch(extra=archive_z)
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")

    def test_change_not_in_pr_own_diff_stops(self):
        # x 는 main 에 이미 있고, PR #5 의 브랜치는 main 에서 갈라져 코드만 고침(main 병합으로 들어온 것은 그 PR 의 것이 아님)
        H.write_change(self.clone, "x", "main 의 엑스")
        H.commit_all(self.clone, "x")
        H.git(self.clone, "push", "-q", "origin", "main")
        self.wt = os.path.join(self.root, "wt-x")
        H.git(self.clone, "worktree", "add", "-q", "-b", "feat/x", self.wt)
        H.write(os.path.join(self.wt, "app.txt"), "code\n")
        self.head = H.commit_all(self.wt, "code")
        H.git(self.wt, "push", "-q", "origin", "feat/x")
        self.changes = [{"key": "r/x", "stage": "검수 대기", "archivedAt": None, "pr": {"number": 5, "state": "OPEN"},
                         "where": {"worktree": self.wt, "branch": "feat/x"}, "sources": ["worktree", "pr", "main"]}]
        self.gh = H.FakeGh(self.root, self.fixture).__enter__()
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "실패: PR #5 의 diff 에 이 change 가 없음")
        self.assertEqual(self.merges(), [])

    def test_openspec_failure_stops_without_commit(self):
        self.make_branch()
        os.environ["FAKE_OPENSPEC_FAIL"] = "1"
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.round(rows, T0 + 60)
        self.assertEqual(rows[0][6], "실패: openspec archive 실패(Validation failed: x)")
        self.assertEqual(self.origin_tip(), self.head)
        self.assertEqual(H.git(self.wt, "log", "-1", "--format=%s").strip(), "x")


class PushRejectAndBugTest(PrBase):
    def test_push_rejected_stops(self):
        self.make_branch()
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        hook = os.path.join(self.origin, "hooks", "pre-receive")
        with open(hook, "w") as f:
            f.write("#!/bin/sh\necho 'protected branch' >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        self.round(rows, T0 + 60)
        self.assertTrue(rows[0][6].startswith("실패: 푸시 거절("), rows[0][6])
        self.assertEqual(self.origin_tip(), self.head)
        self.assertEqual(self.merges(), [])

    def test_unexpected_error_closes_only_that_row(self):
        self.make_branch()
        rows = [ev("accept", "r/x"), ev("hold", "r/x", at="2026-12-05T21:01:00+09:00")]
        from changeboard import actions as A
        orig = A.AcceptMachine._pr_check
        A.AcceptMachine._pr_check = lambda self, a: {}["boom"]
        try:
            self.round(rows, T0)
        finally:
            A.AcceptMachine._pr_check = orig
        self.assertEqual([r[6] for r in rows], ["실패: 처리 오류(KeyError)", "보류함"])
        self.assertEqual(self.action("r/x")["step"], "stopped")
        _, w = self.round(rows, T0 + 60)                               # 다음 회차는 조용함
        self.assertEqual(w, [])


class SubmoduleTest(PrBase):
    def setUp(self):
        super().setUp()
        root = self.root
        self.sub = os.path.join(root, "sub.git")
        H.git(root, "init", "-q", "--bare", self.sub)
        sc = os.path.join(root, "sub-clone")
        H.git(root, "clone", "-q", self.sub, sc)
        H.write(os.path.join(sc, "a.txt"), "1\n")
        self.c1 = H.commit_all(sc, "c1")
        H.git(sc, "push", "-q", "origin", "main")
        H.git(sc, "checkout", "-q", "-b", "feat/s")
        H.write(os.path.join(sc, "a.txt"), "2\n")
        self.c2 = H.commit_all(sc, "c2")
        H.git(sc, "push", "-q", "origin", "feat/s")
        self.sub_clone = sc
        # 상위 저장소 main 에 서브모듈 포인터(c1)
        H.write(os.path.join(self.clone, ".gitmodules"),
                '[submodule "backends/lib"]\n\tpath = backends/lib\n\turl = https://github.com/o/sub.git\n')
        os.makedirs(os.path.join(self.clone, "backends", "lib"))
        H.git(self.clone, "update-index", "--add", "--cacheinfo", "160000,%s,backends/lib" % self.c1)
        H.git(self.clone, "add", ".gitmodules")
        H.git(self.clone, "commit", "-q", "-m", "sub")
        H.git(self.clone, "push", "-q", "origin", "main")
        self.fixture["live"]["repos"]["o/sub"] = {"bare": self.sub}

    def bump(self, wt):
        os.makedirs(os.path.join(wt, "backends", "lib"), exist_ok=True)
        H.git(wt, "update-index", "--cacheinfo", "160000,%s,backends/lib" % self.c2)

    def test_pointer_to_unmerged_commit_blocks(self):
        self.make_branch(extra=self.bump)
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "먼저 병합 필요: o/sub %s" % self.c2[:7])
        self.assertEqual(self.action("r/x")["step"], "stopped")
        self.assertEqual(self.origin_tip(), self.head)
        # 서브모듈 PR 이 병합되면(c2 가 main 에 들어감) 새 accept 는 확인을 지난다
        H.git(self.sub_clone, "checkout", "-q", "main")
        H.git(self.sub_clone, "merge", "-q", "--ff-only", "feat/s")
        H.git(self.sub_clone, "push", "-q", "origin", "main")
        rows.append(ev("accept", "r/x", at="2026-12-05T21:30:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "진행 중 — 확인 끝 · archive 할 차례")

    def test_pointer_unchanged_is_fine(self):
        self.make_branch()
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")

    def test_gitmodules_branch_is_the_target(self):
        def bump_tracking(wt):
            self.bump(wt)
            H.write(os.path.join(wt, ".gitmodules"), '[submodule "backends/lib"]\n\tpath = backends/lib\n'
                                                     '\turl = ../sub.git\n\tbranch = feat/s\n')
        self.make_branch(extra=bump_tracking)
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)                           # c2 는 feat/s(추적 브랜치)에 있음 → 막지 않음
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")


# ---- drop · hold · feedback · 멱등 · 누가 ------------------------------------------------------------

class SimpleEventsTest(PrBase):
    def test_drop_closes_pr_only(self):
        self.make_branch()
        rows = [ev("drop", "r/x")]
        self.round(rows, T0)
        # (v1.8.1) PR 을 닫고 작업 트리 · 로컬 가지 · 원격 가지를 지운다(보관본 14일)
        self.assertEqual(rows[0][6], "버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일")
        self.assertIn("pr close 5 -R o/r", self.gh.calls())
        self.assertFalse(os.path.isdir(self.wt))
        self.assertEqual(H.git(self.root, "--git-dir", self.origin, "branch", "--list", "feat/x"), "")
        self.assertEqual(self.inbox()[-1]["kind"], "drop")
        self.assertEqual(self.inbox()[-1]["result"], rows[0][6])
        rows.append(ev("drop", "r/x", at="2026-12-05T21:01:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "버림 — PR 이 이미 닫힘 · 이미 지움")

    def test_drop_cancels_running_accept(self):
        self.make_branch()
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        rows.append(ev("drop", "r/x", at="2026-12-05T21:01:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(self.action("r/x")["result"], "실패: 버림으로 멈춤")
        self.assertEqual(rows[0][6], "실패: 버림으로 멈춤")
        self.assertTrue(rows[1][6].startswith("버림 — PR 닫음 · 지움("), rows[1][6])
        from changeboard import discard
        backup = load_json(discard.dropped_file(), {})["items"]["r/x"]["backup"]
        self.assertEqual(discard.read_meta(backup)["head"], self.head)   # archive 걸음을 하지 않음(지운 가지 끝 = 처음 head)

    def test_hold_blocks_accept_then_unhold(self):
        self.make_branch()
        rows = [ev("hold", "r/x", "고객 확인 뒤에"), ev("accept", "r/x", at="2026-12-05T21:01:00+09:00")]
        proc, _ = self.round(rows, T0)
        self.assertEqual([r[6] for r in rows], ["보류함", "거절: 보류 중"])
        self.assertIsNone(self.action("r/x"))
        ch = [dict(self.changes[0])]
        proc.annotate(ch)
        self.assertEqual(ch[0]["hold"], {"at": "2026-12-05T21:00:00+09:00"})
        row = dict(zip(HEADERS[TAB_CHANGES], sheet.change_row(dict(ch[0], key="r/x", name="x", stage="검수 대기",
                                                                      docs={}, videos=[]))))
        self.assertEqual(row["보류"], "2026-12-05T21:00:00+09:00")
        self.assertEqual(row["PR head"], self.head)
        rows += [ev("unhold", "r/x", at="2026-12-05T21:02:00+09:00"), ev("unhold", "r/x", at="2026-12-05T21:03:00+09:00"),
                 ev("accept", "r/x", at="2026-12-05T21:04:00+09:00")]
        self.round(rows, T0 + 60)
        self.assertEqual([r[6] for r in rows[2:]], ["보류 풀림", "보류 중이 아님", "진행 중 — 확인 끝 · archive 할 차례"])

    def test_hold_stops_running_accept(self):
        self.make_branch()
        rows = [ev("accept", "r/x")]
        self.round(rows, T0)
        rows.append(ev("hold", "r/x", at="2026-12-05T21:01:00+09:00"))
        proc, _ = self.round(rows, T0 + 60)
        self.assertEqual(rows[0][6], "실패: 보류로 멈춤")
        self.assertEqual(self.origin_tip(), self.head)
        ch = [dict(self.changes[0])]
        proc.annotate(ch)
        self.assertEqual(ch[0]["action"]["step"], "stopped")
        self.assertEqual(sheet.action_text(ch[0]["action"]), "accept: 실패: 보류로 멈춤")

    def test_feedback_appends_to_record_without_commit(self):
        self.make_branch()
        rec = os.path.normpath(os.path.join(self.wt, "openspec/changes/x/record.md"))
        rows = [ev("feedback", "r/x", "버튼 글자가 작아요\n두 번째 줄")]
        self.round(rows, T0)
        rows.append(ev("feedback", "r/x", "하나 더", at="2026-12-05T21:05:00+09:00"))
        self.round(rows, T0 + 60)
        with open(rec, encoding="utf-8") as f:
            body = f.read()
        self.assertEqual(body, "# 기록\n\n## 피드백\n\n- 2026-12-05T21:00:00+09:00 — 버튼 글자가 작아요\n  두 번째 줄\n"
                               "- 2026-12-05T21:05:00+09:00 — 하나 더\n")
        self.assertEqual(rows[0][6], "피드백 받음 — record.md 에 덧붙임")
        self.assertEqual(H.git(self.wt, "rev-parse", "HEAD").strip(), self.head)     # 커밋하지 않음
        self.assertIn("openspec/changes/x/record.md", H.git(self.wt, "status", "--porcelain"))
        fb = [x for x in self.inbox() if x["kind"] == "feedback"]
        self.assertEqual([x["text"] for x in fb], ["버튼 글자가 작아요\n두 번째 줄", "하나 더"])
        self.assertEqual(fb[0]["path"], rec)

    def test_feedback_to_record_archived_in_branch(self):
        self.make_branch(archived=True)
        rows = [ev("feedback", "r/x", "보관된 기록에")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "피드백 받음 — record.md 에 덧붙임")
        with open(os.path.join(self.wt, "openspec/changes/archive/2026-12-04-x/record.md"), encoding="utf-8") as f:
            self.assertTrue(f.read().endswith("## 피드백\n\n- 2026-12-05T21:00:00+09:00 — 보관된 기록에\n"))

    def test_feedback_without_worktree_goes_to_file(self):
        self.make_branch(worktree=False)
        rows = [ev("feedback", "r/x", "글")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "피드백 받음 — 따로 둠(작업 트리 · record.md 없음)")
        with open(os.path.join(config.feedback_dir(), "r__x.md"), encoding="utf-8") as f:
            self.assertIn("- 2026-12-05T21:00:00+09:00 — 글\n", f.read())

    def test_idempotent_by_row_fingerprint(self):
        self.make_branch()
        rec = os.path.normpath(os.path.join(self.wt, "openspec/changes/x/record.md"))
        rows = [ev("feedback", "r/x", "한 번만"), ev("hold", "r/x"), ev("hold", "r/x")]   # 같은 내용 두 줄
        _, w1 = self.round(rows, T0)
        self.assertEqual([r[6] for r in rows], ["피드백 받음 — record.md 에 덧붙임", "보류함", "이미 보류 중"])
        _, w2 = self.round(rows, T0 + 60)                              # 다시 돌아도 아무것도 안 함
        self.assertEqual(w2, [])
        with open(rec, encoding="utf-8") as f:
            self.assertEqual(f.read().count("한 번만"), 1)
        # 시트 쓰기가 실패했다 → 다음 회차는 결과만 다시 쓰고 다시 처리하지 않는다
        for r in rows:
            r[5] = r[6] = ""
        _, w3 = self.round(rows, T0 + 120)
        self.assertEqual(len(w3), 3)
        self.assertEqual(rows[0][6], "피드백 받음 — record.md 에 덧붙임")
        with open(rec, encoding="utf-8") as f:
            self.assertEqual(f.read().count("한 번만"), 1)
        # 이 맥 기록이 없어져도 처리 시각이 찬 줄은 건드리지 않는다
        os.remove(config.events_file())
        _, w4 = self.round(rows, T0 + 180)
        self.assertEqual(w4, [])

    def test_unknown_kind_key_and_owner(self):
        self.make_branch()
        rows = [ev("plan-ok", "r/x"), ev("hold", "zz/x"), ev("hold", "r/")]   # (plan-ok 은 v1.3 초안에서 approve 로 바뀜)
        self.round(rows, T0)
        self.assertEqual([r[6] for r in rows], ["모르는 종류", "모르는 key", "모르는 key"])
        save_json(config.owners_file(), {"owners": ["Boss@Example.invalid"]})
        rows += [ev("hold", "r/x", who="other@example.invalid", at="T2"), ev("hold", "r/x", who="boss@example.invalid", at="T3")]
        self.round(rows, T0 + 60)
        self.assertEqual([r[6] for r in rows[3:]], ["거절: 허용되지 않은 계정", "보류함"])
        self.assertFalse(any("boss@" in m.lower() or "other@" in m for m in self.logs))   # 계정은 로그에 남기지 않음


# ---- 원격 없는 저장소 --------------------------------------------------------------------------------

class LocalRepoTest(Base):
    def setUp(self):
        super().setUp()
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "b", "repo": None, "paths": [self.repo]}]
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()

    def branch_change(self, spec=None):
        self.wt = os.path.join(self.root, "wt-y")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/y", self.wt)
        H.write(os.path.join(self.wt, "code.txt"), "c\n")
        H.write_change(self.wt, "y", "와이", record="# 기록\n")
        if spec:
            H.write(os.path.join(self.wt, "openspec/changes/y/specs/cap-a/spec.md"), spec)
            H.write(os.path.join(self.wt, "openspec/changes/y/proposal.md"),
                    "# 와이\n\n## Why\n\n" + "이유를 충분히 길게 적어 둔다. " * 5 + "\n\n## What Changes\n\n- 가\n")
        self.head = H.commit_all(self.wt, "y")
        self.changes = [{"key": "b/y", "stage": "검수 대기", "archivedAt": None, "pr": None,
                         "where": {"worktree": self.wt, "branch": "feat/y"}, "sources": ["worktree"]}]

    def run_flow(self, day=TODAY):
        rows = [ev("accept", "b/y")]
        self.round(rows, T0)
        self.assertEqual(self.action("b/y")["mode"], "local")
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")
        self.round(rows, T0 + 60)
        sha = H.git(self.wt, "rev-parse", "HEAD").strip()
        self.assertEqual(rows[0][6], "진행 중 — archive 커밋 %s · 병합할 차례" % sha[:7])
        self.assertEqual(H.git(self.repo, "rev-parse", "main").strip() != sha, True)
        self.round(rows, T0 + 120)
        main = H.git(self.repo, "rev-parse", "main").strip()
        self.assertEqual(rows[0][6], "병합됨 %s · archive openspec/changes/archive/%s-y" % (main[:7], day))
        parents = H.git(self.repo, "log", "-1", "--format=%P", "main").split()
        self.assertEqual(len(parents), 2)                             # --no-ff
        self.assertEqual(H.git(self.repo, "log", "-1", "--format=%s", "main").strip(), "Merge branch 'feat/y'")
        self.assertTrue(os.path.isdir(os.path.join(self.repo, "openspec/changes/archive/%s-y" % day)))
        self.assertTrue(os.path.isfile(os.path.join(self.repo, "openspec/specs/cap-a/spec.md")))
        self.assertFalse(os.path.exists(os.path.join(self.repo, "openspec/changes/y")))

    def test_local_merge_no_ff(self):
        self.branch_change()
        self.run_flow()

    @unittest.skipUnless(shutil.which("openspec"), "openspec CLI 없음")
    def test_local_merge_with_real_openspec(self):
        config.OPENSPEC_BIN = None
        self.branch_change(spec="## ADDED Requirements\n\n### Requirement: 가는 나를 한다\n시스템은 가를 해야 한다(SHALL).\n\n"
                                "#### Scenario: 가\n- **WHEN** 가\n- **THEN** 나\n")
        # 실제 CLI 는 archive 폴더 날짜를 UTC 로 붙인다(new Date().toISOString()) — 한국 0~9시에는 하루 앞
        self.run_flow(day=dt.datetime.now(dt.timezone.utc).date().isoformat())
        with open(os.path.join(self.repo, "openspec/specs/cap-a/spec.md"), encoding="utf-8") as f:
            self.assertIn("가는 나를 한다", f.read())

    def test_accept_only_in_review_stage(self):
        """(v1.3) Accept 는 「검수 대기」에서만 — 다른 단계면 결과만 적고 아무것도 하지 않는다(상태 기계도 만들지 않음)."""
        self.branch_change()
        main0 = H.git(self.repo, "rev-parse", "main").strip()
        for i, stage in enumerate(("구현 중", "접수", "proposal 검토", "spec 검토", "design 검토", "병합 실패", "스펙 반영 대기")):
            self.changes[0]["stage"] = stage
            rows = [ev("accept", "b/y", at="T%d" % i)]
            self.round(rows, T0 + i)
            self.assertEqual(rows[0][6], "거절: 아직 검수 대기가 아님(%s)" % stage)
            self.assertIsNone(self.action("b/y"))
        self.assertEqual(H.git(self.repo, "rev-parse", "main").strip(), main0)
        self.assertEqual(H.git(self.wt, "rev-parse", "HEAD").strip(), self.head)
        self.assertEqual(H.git(self.wt, "status", "--porcelain").strip(), "")
        self.assertFalse(os.path.exists(os.environ["FAKE_OPENSPEC_LOG"]))   # openspec 도 부르지 않음
        self.assertEqual(self.inbox(), [])                                  # 오케스트레이터에 알릴 일도 없음
        # 「검수 대기」가 되면 그대로 시작
        self.changes[0]["stage"] = "검수 대기"
        rows = [ev("accept", "b/y", at="T9")]
        self.round(rows, T0 + 10)
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · archive 할 차례")

    def test_accept_dry_run_shows_refusal(self):
        self.branch_change()
        self.changes[0]["stage"] = "구현 중"
        out = []
        proc = events.Processor(self.repos, self.changes, now=T0, log=self.logs.append, dry_run=True, out=out.append)
        rows = [ev("accept", "b/y")]
        proc.run(rows)
        self.assertIn("  → 거절: 아직 검수 대기가 아님(구현 중)", out)
        self.assertIsNone(self.action("b/y"))

    def test_main_checkout_dirty_refuses(self):
        self.branch_change()
        H.write(os.path.join(self.repo, "scratch.txt"), "x\n")
        rows = [ev("accept", "b/y")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "작업 트리에 미커밋 — main 체크아웃 1개")

    def test_codeless_change_on_main_archives_only(self):
        H.write_change(self.repo, "z", "코드 없는 것", record="# 기록\n")
        H.commit_all(self.repo, "z")
        self.changes = [{"key": "b/z", "stage": "검수 대기", "archivedAt": None, "pr": None,
                         "where": {"worktree": self.repo, "branch": "main"}, "sources": ["worktree", "main"]}]
        rows = [ev("accept", "b/z")]
        self.round(rows, T0)
        self.assertEqual(self.action("b/z")["mode"], "main")
        self.round(rows, T0 + 60)
        main = H.git(self.repo, "rev-parse", "main").strip()
        self.assertEqual(rows[0][6], "archive 됨 %s · openspec/changes/archive/%s-z" % (main[:7], TODAY))
        self.assertEqual(H.git(self.repo, "log", "-1", "--format=%s").strip(), "archive: z")
        self.assertEqual(self.inbox()[-1]["status"], "끝")


# ---- 원격 있는 저장소의 코드 없는 change(main 에만) -----------------------------------------------------

NO_DIRECT = "실패: 코드 없는 change 는 채팅으로 — 이 저장소는 main 에 바로 올리지 않음"


class CodelessRemoteTest(PrBase):
    """main 푸시 = 운영 배포인 저장소가 많아서, 원격 main 에 바로 푸시하는 것은 direct_archive 저장소만."""

    def setUp(self):
        super().setUp()
        H.write_change(self.clone, "z", "코드 없는 것", record="# 기록\n")
        self.main0 = H.commit_all(self.clone, "z")
        H.git(self.clone, "push", "-q", "origin", "main")
        self.changes = [{"key": "r/z", "stage": "검수 대기", "archivedAt": None, "pr": None,
                         "where": {"worktree": self.clone, "branch": "main"}, "sources": ["worktree", "main"]}]
        self.gh = H.FakeGh(self.root, self.fixture).__enter__()

    def flagged(self, on=True):
        return [dict(self.repos[0], direct_archive=on)]

    def test_without_flag_stops_and_pushes_nothing(self):
        rows = [ev("accept", "r/z")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], NO_DIRECT)
        self.assertEqual(self.action("r/z")["step"], "stopped")
        self.assertEqual(self.inbox()[-1]["status"], "멈춤")
        self.round(rows, T0 + 60)                                        # 다음 회차도 아무것도 하지 않음
        self.assertEqual(self.origin_tip("main"), self.main0)
        self.assertEqual(H.git(self.clone, "rev-parse", "HEAD").strip(), self.main0)
        self.assertFalse(os.path.exists(os.environ["FAKE_OPENSPEC_LOG"]))   # openspec 도 부르지 않음
        self.assertFalse(os.path.exists(config.tmp_worktrees_dir()))
        self.assertFalse(any("repoinfo" == c or c.startswith("pr ") for c in self.gh.calls()))

    def test_flagged_repo_archives_on_main(self):
        rows = [ev("accept", "r/z")]
        self.round(rows, T0, repos=self.flagged())
        self.assertEqual(rows[0][6], "진행 중 — 확인 끝 · main 에서 archive 할 차례(병합 없음)")
        self.assertEqual(self.origin_tip("main"), self.main0)              # 확인 회차는 아무것도 바꾸지 않음
        self.round(rows, T0 + 60, repos=self.flagged())
        tip = self.origin_tip("main")
        self.assertNotEqual(tip, self.main0)
        self.assertEqual(rows[0][6], "archive 됨 %s · openspec/changes/archive/%s-z" % (tip[:7], TODAY))
        self.assertEqual(H.git(self.root, "--git-dir", self.origin, "log", "-1", "--format=%s", "main").strip(),
                         "archive: z")
        self.assertFalse(os.path.exists(tmp := os.path.join(config.tmp_worktrees_dir(), "r__z")), tmp)

    def test_flag_removed_between_steps_stops_before_push(self):
        rows = [ev("accept", "r/z")]
        self.round(rows, T0, repos=self.flagged())
        self.assertEqual(self.action("r/z")["step"], "archive")
        self.round(rows, T0 + 60, repos=self.flagged(False))             # 플래그 전에 만든 상태도 같은 길
        self.assertEqual(rows[0][6], NO_DIRECT)
        self.assertEqual(self.origin_tip("main"), self.main0)
        self.assertFalse(os.path.exists(os.environ["FAKE_OPENSPEC_LOG"]))

    def test_dry_run_shows_stop_without_flag(self):
        save_json(config.SNAPSHOT_FILE, {"generatedAt": "x", "changes": self.changes})
        out = []
        events.dry_run(self.repos, simulate=("accept", "r/z", ""), out=out.append, now=T0)
        text = "\n".join(out)
        self.assertIn(NO_DIRECT, text)
        self.assertNotIn("refs/heads/main", text)
        out2 = []
        events.dry_run(self.flagged(), simulate=("accept", "r/z", ""), out=out2.append, now=T0)
        self.assertIn("진행 중 — 확인 끝 · main 에서 archive 할 차례(병합 없음)", "\n".join(out2))


class RepoConfigTest(unittest.TestCase):
    def test_direct_archive_is_opt_in(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "repos.json")
            save_json(p, {"repos": [{"short": "a", "repo": "o/a", "paths": ["/x"]},
                                    {"short": "b", "repo": "o/b", "paths": ["/x"], "direct_archive": True},
                                    {"short": "c", "repo": "o/c", "paths": ["/x"], "direct_archive": "yes"}]})
            self.assertEqual([r["direct_archive"] for r in config.load_repos(p)], [False, True, False])

    def test_example_repos_flag_nothing(self):
        """견본 repos.example.json 은 direct_archive 를 켜지 않는다(main 병합이 곧 배포인 저장소에 켜면 PR 없이 배포가 돈다)."""
        path = os.path.join(config.COLLECTOR_DIR, "repos.example.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(sorted(r["short"] for r in data["repos"] if r.get("direct_archive")), [])


# ---- dry-run ------------------------------------------------------------------------------------------

class DryRunTest(PrBase):
    def test_dry_run_prints_plan_and_changes_nothing(self):
        self.make_branch()
        save_json(config.SNAPSHOT_FILE, {"generatedAt": "2026-12-05T21:00:00+09:00", "changes": self.changes})
        out = []
        self.assertEqual(events.dry_run(self.repos, simulate=("accept", "r/x", ""), out=out.append, now=T0), 0)
        text = "\n".join(out)
        self.assertIn("진행 중 — 확인 끝 · archive 할 차례", text)
        self.assertIn("openspec archive x --yes   (%s)" % self.wt, text)
        self.assertIn("git -C %s push origin HEAD:refs/heads/feat/x   (force 없음)" % self.wt, text)
        self.assertIn("gh pr merge 5 -R o/r --merge --match-head-commit <새 head>", text)
        out2 = []
        events.dry_run(self.repos, simulate=("drop", "r/x", ""), out=out2.append, now=T0)
        self.assertIn("gh pr close 5 -R o/r", "\n".join(out2))
        # (v1.8.1) 지울 것도 할 일로만
        self.assertIn("worktree remove --force", "\n".join(out2))
        self.assertIn("버림 — PR 닫음(dry-run: 하지 않음) · 지울 것: 작업 트리 · 가지 · 원격 가지(dry-run: 하지 않음)", "\n".join(out2))
        self.assertTrue(os.path.isdir(self.wt))
        self.assertFalse(os.path.exists(os.path.join(config.STATE_DIR, "discarded")))
        # 아무것도 바뀌지 않음
        self.assertEqual(self.origin_tip(), self.head)
        self.assertEqual(H.git(self.wt, "status", "--porcelain"), "")
        self.assertFalse(os.path.exists(config.actions_file()))
        self.assertFalse(os.path.exists(config.events_file()))
        self.assertFalse(os.path.exists(config.inbox_file()))
        self.assertFalse(any(c.startswith("pr ") for c in self.gh.calls()))
        self.assertFalse(os.path.exists(os.environ["FAKE_OPENSPEC_LOG"]))

    def test_dry_run_reads_sheet_rows(self):
        self.make_branch()
        save_json(config.SNAPSHOT_FILE, {"generatedAt": "x", "changes": self.changes})
        client = H.FakeSheets()
        client.create("change 보드", ["변경", "문서", "받은 사건", "정보"])
        save_json(config.SHEET_FILE, {"spreadsheetId": "sid-1"})
        client.append_event("2026-12-05T21:00:00+09:00", "po@example.invalid", "r/x", "feedback", "글")
        out = []
        events.dry_run(self.repos, out=out.append, client=client, now=T0)
        text = "\n".join(out)
        self.assertIn("「받은 사건」 1줄 · 처리 시각이 빈 줄 1", text)
        self.assertIn("record.md 끝 「## 피드백」에 덧붙임(커밋 안 함)", text)
        self.assertIn("'받은 사건'!F2:G2 ← ", text)
        with open(os.path.join(self.wt, "openspec/changes/x/record.md"), encoding="utf-8") as f:
            self.assertNotIn("글", f.read())
        self.assertEqual(client.calls[-1][0], "create")                # 시트에 쓰지 않음


# ---- 한 회차 끝까지(run_once) -----------------------------------------------------------------------

class RunOnceEventsTest(Base):
    def setUp(self):
        super().setUp()
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.wt = os.path.join(self.root, "wt")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/w", self.wt)
        H.write_change(self.wt, "w", "더블유", record="# 기록\n")
        H.write(os.path.join(self.wt, "app.txt"), "code\n")          # (v1.5) 코드 커밋이 있는 구현 중 브랜치
        H.commit_all(self.wt, "w")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()

    def test_events_round_trip(self):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(self.client.grid(TAB_EVENTS), [HEADERS[TAB_EVENTS]])
        r = self.client.append_event("2026-12-05T21:01:00+09:00", "po@example.invalid", "board/w", "hold", "잠깐")
        self.client.append_event("2026-12-05T21:02:00+09:00", "po@example.invalid", "board/w", "feedback", "좋아요")
        res = run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        self.assertEqual(res["events"]["new"], 2)
        g = self.client.grid(TAB_EVENTS)
        self.assertEqual([x[6] for x in g[1:]], ["보류함", "피드백 받음 — record.md 에 덧붙임"])
        self.assertTrue(g[r - 1][5].endswith("+09:00"))
        snap = load_json(config.SNAPSHOT_FILE, {})
        c = [x for x in snap["changes"] if x["key"] == "board/w"][0]
        self.assertEqual(c["hold"], {"at": "2026-12-05T21:01:00+09:00"})
        rows = dict((row[0], dict(zip(HEADERS[TAB_CHANGES], row))) for row in self.client.grid(TAB_CHANGES)[1:])
        self.assertEqual(rows["board/w"]["보류"], "2026-12-05T21:01:00+09:00")
        with open(os.path.join(self.wt, "openspec/changes/w/record.md"), encoding="utf-8") as f:
            self.assertIn("— 좋아요", f.read())
        # 다음 회차: 같은 줄을 다시 처리하지 않고 결과 칸도 다시 쓰지 않는다
        n = len([c for c in self.client.calls if c[0] == "values_batch_update" and any("받은 사건" in x for x in c[1])])
        res = run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 120)
        self.assertEqual(res["events"]["new"], 0)
        m = len([c for c in self.client.calls if c[0] == "values_batch_update" and any("받은 사건" in x for x in c[1])])
        self.assertEqual(n, m)

    @unittest.skipUnless(os.path.isfile(REVIEW_REQUEST), "review-request.sh 없음")
    def test_accept_waits_for_review_request(self):
        """(v1.3 · 2026-12-06) 원격 없는 저장소: record.md 를 커밋해 둔 구현 중 브랜치에 Accept 가 와도 거절 — 검수 요청 줄
        (review-request.sh)이 생긴 뒤에야 「검수 대기」가 되고 Accept 가 확인을 시작한다."""
        main0 = H.git(self.repo, "rev-parse", "main").strip()
        head0 = H.git(self.wt, "rev-parse", "HEAD").strip()
        stage = lambda: dict((r[0], dict(zip(HEADERS[TAB_CHANGES], r))) for r in self.client.grid(TAB_CHANGES)[1:])["board/w"]["단계"]
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(stage(), "구현 중")                       # record.md 는 있지만 검수 요청 줄이 없음
        self.client.append_event("2026-12-05T21:01:00+09:00", "po@example.invalid", "board/w", "accept", "")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        self.assertEqual(self.client.grid(TAB_EVENTS)[1][6], "거절: 아직 검수 대기가 아님(구현 중)")
        self.assertIsNone(self.action("board/w"))
        self.assertEqual((H.git(self.repo, "rev-parse", "main").strip(), H.git(self.wt, "rev-parse", "HEAD").strip()),
                         (main0, head0))
        # 오케스트레이터: 일을 마침 → 검수 요청
        p = subprocess.run([H.BASH, REVIEW_REQUEST, os.path.join(self.wt, "openspec/changes/w"), "--at", "2026-12-05 21:05"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 120)
        self.assertEqual(stage(), "검수 대기")
        self.client.append_event("2026-12-05T21:06:00+09:00", "po@example.invalid", "board/w", "accept", "")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 180)
        self.assertEqual(self.client.grid(TAB_EVENTS)[2][6], "진행 중 — 확인 끝 · archive 할 차례")
        self.assertEqual(self.action("board/w")["mode"], "local")

    def test_no_sheet_run_does_not_touch_events(self):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.client.append_event("t", "po@example.invalid", "board/w", "drop", "")
        res = run_once(self.repos, sheet_client=self.client, use_sheet=False, log=self.logs.append, now=T0 + 60)
        self.assertIsNone(res["events"])
        self.assertEqual(load_json(config.events_file(), {}).get("processed"), {})   # drop 줄을 처리하지 않음
        snap = load_json(config.SNAPSHOT_FILE, {})
        self.assertTrue(all("hold" in c and "action" in c for c in snap["changes"]))


if __name__ == "__main__":
    unittest.main()
