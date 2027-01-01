"""(v1.8.1) 버림이면 작업 트리 · 가지를 지운다 — 보관본(14일) · 안전 확인 · 흔적 카드 · 되살리기 · 한꺼번에 정리 ·
끝난 작업 트리는 저장소마다 최근 5개만.

임시 git 저장소(맨 저장소 origin = GitHub 대신) · 임시 상태 폴더 · 가짜 프로세스 목록(helpers.FakeProcs)으로만 돈다.
진짜 작업 트리 · 원격 · ~/.claude 는 건드리지 않는다.
"""
import json
import os
import subprocess
import sys
import tarfile
import types
import unittest

import helpers as H
from changeboard import config, core, discard, events, roles, sheet
from changeboard.core import iso
from changeboard.sheet import HEADERS, TAB_CHANGES
from test_events import PrBase
from test_requests import PEOPLE, ProcessorBase, docs, ev, proposal_with_plan

T0 = H.NOW
DAY = 86400
TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools")
DROPPED = "지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일"


class Base(unittest.TestCase):
    """origin(맨 저장소) + clone + 작업 트리들. 저장소 「r」(원격 있음)."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.saved_repos_file = config.REPOS_FILE
        config.REPOS_FILE = os.path.join(self.root, "repos.json")
        with open(config.REPOS_FILE, "w") as f:
            json.dump({"repos": []}, f)
        self.origin, self.clone = self.make_origin("r")
        self.repos = [{"short": "r", "repo": "o/r", "paths": [self.clone]}]
        self.logs = []

    def tearDown(self):
        config.REPOS_FILE = self.saved_repos_file
        self.gitsb.__exit__()
        self.env.__exit__()

    def make_origin(self, short):
        origin = os.path.join(self.root, short + "-origin.git")
        H.git(self.root, "init", "-q", "--bare", origin)
        clone = os.path.join(self.root, short + "-clone")
        H.git(self.root, "clone", "-q", origin, clone)
        H.write(os.path.join(clone, "README.md"), "x\n")
        H.write(os.path.join(clone, "openspec", "config.yaml"), "schema: spec-driven\n")
        H.commit_all(clone, "main")
        H.git(clone, "push", "-q", "origin", "main")
        return origin, clone

    def make_wt(self, name, clone=None, branch=None, push=True, dirty=True, untracked=True):
        clone = clone or self.clone
        branch = branch or "feat/" + name
        wt = os.path.join(self.root, "wt-" + name)
        H.git(clone, "worktree", "add", "-q", "-b", branch, wt)
        H.write_change(wt, name, "제목 " + name, record="# 기록\n")
        H.write(os.path.join(wt, "app.txt"), "v1\n")
        H.commit_all(wt, name)
        if push:
            H.git(wt, "push", "-q", "origin", branch)
        if dirty:
            H.write(os.path.join(wt, "app.txt"), "v2 커밋 안 함\n")
        if untracked:
            H.write(os.path.join(wt, "notes", "new.txt"), "새 파일\n")
            H.write(os.path.join(wt, "node_modules", "pkg", "index.js"), "module.exports = 1\n")
            H.write(os.path.join(wt, "clip.mp4"), "가짜 영상\n")
        return wt

    def change(self, name, wt, short="r", branch=None, stage="구현 중", pr=None, updated="2026-12-05T20:00:00+09:00"):
        return {"key": "%s/%s" % (short, name), "repo": "o/" + short, "repoShort": short, "name": name, "title": "제목 " + name,
                "stage": stage, "createdAt": "2026-12-01", "updatedAt": updated, "request": "요청",
                "where": {"worktree": wt, "branch": branch or "feat/" + name, "dirty": 1, "dirtyAll": 2, "ahead": 0},
                "pr": pr, "docs": docs(), "videos": [], "archivedAt": None, "sources": ["worktree"]}

    def remote_branches(self, origin=None):
        return H.git(self.root, "--git-dir", origin or self.origin, "branch", "--list").split()

    def local_branches(self, clone=None):
        return H.git(clone or self.clone, "branch", "--list", "--format=%(refname:short)").split()

    def drop(self, c, changes=None, kind="drop", reason=None, now=T0, dry_run=False):
        return discard.discard_change(discard.World(self.repos), c, changes or [c], now, kind, reason=reason,
                                      dry_run=dry_run, log=self.logs.append)


# ---- 버림 → 보관본 → 지움 → 흔적 ------------------------------------------------------------------------

class DropTest(Base):
    def test_drop_backs_up_then_deletes_everything(self):
        wt = self.make_wt("x")
        head = H.git(wt, "rev-parse", "HEAD").strip()
        c = self.change("x", wt)
        res = self.drop(c, reason="범위 밖\n메일 po@example.invalid 로 물어봄")
        self.assertEqual(res.text, DROPPED)
        self.assertFalse(os.path.isdir(wt))
        self.assertNotIn("feat/x", self.local_branches())
        self.assertNotIn("feat/x", self.remote_branches())
        # 보관본: bundle · 패치 · 추적 안 된 파일 목록 · 묶음(node_modules · 영상 뺌) · 뺀 목록 · meta
        b = res.backup
        self.assertTrue(b.startswith(os.path.join(config.STATE_DIR, "discarded", "r-x-")))
        self.assertEqual(sorted(os.listdir(b)), ["branch.bundle", "changes.patch", "excluded.txt", "meta.json",
                                                 "untracked.tar.gz", "untracked.txt"])
        out = H.git(self.clone, "bundle", "list-heads", os.path.join(b, "branch.bundle"))
        self.assertIn("%s refs/heads/feat/x" % head, out)
        with open(os.path.join(b, "changes.patch"), encoding="utf-8") as f:
            self.assertIn("+v2 커밋 안 함", f.read())
        with tarfile.open(os.path.join(b, "untracked.tar.gz")) as tf:
            self.assertEqual(tf.getnames(), ["notes/new.txt"])
        with open(os.path.join(b, "untracked.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read().split(), ["clip.mp4", "node_modules/pkg/index.js", "notes/new.txt"])
        with open(os.path.join(b, "excluded.txt"), encoding="utf-8") as f:
            ex = f.read()
        self.assertIn("node_modules/pkg/index.js\t큰 폴더(node_modules)", ex)
        self.assertIn("clip.mp4\t영상 · 소리", ex)
        meta = discard.read_meta(b)
        self.assertEqual((meta["key"], meta["branch"], meta["head"], meta["removed"]), ("r/x", "feat/x", head,
                                                                                      ["작업 트리", "가지", "원격 가지"]))
        self.assertTrue(meta["removedAt"] and meta["restore"].endswith("restore-dropped.py %s" % b))
        self.assertNotIn("까닭", json.dumps(meta, ensure_ascii=False))
        self.assertNotIn("example.invalid", json.dumps(meta))             # 까닭 · 메일은 meta 에 쓰지 않음
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(oct(os.stat(b).st_mode & 0o777), "0o700")
        # 흔적: dropped.json(까닭은 가림) · 카드 「지움 · 보관본 14일」
        item = discard.load_json(discard.dropped_file(), {})["items"]["r/x"]
        self.assertEqual((item["state"], item["kind"], item["removed"]), ("removed", "drop", ["작업 트리", "가지", "원격 가지"]))
        self.assertEqual(item["reason"], "범위 밖 / 메일 [메일 가림] 로 물어봄")
        self.assertEqual((c["stage"], c["where"]["worktree"], c["cleanup"]["text"]), ("버림", None, "지움 · 보관본 14일"))
        self.assertTrue(any("버림 r/x: " + DROPPED in x for x in self.logs))

    def test_trace_card_stays_30_days(self):
        wt = self.make_wt("x")
        c = self.change("x", wt)
        self.drop(c)
        # 다음 회차: 작업 트리가 없어 collect 에 안 나옴 → 흔적으로 「버림」 카드를 만든다(문서 행도)
        changes, docs_by_key = [self.change("y", None)], {}
        changes[0]["where"]["worktree"] = None
        discard.merge(changes, docs_by_key, T0 + 60)
        card = next(x for x in changes if x["key"] == "r/x")
        self.assertEqual((card["stage"], card["where"]["worktree"], card["sources"]), ("버림", None, ["dropped"]))
        self.assertEqual(card["cleanup"]["text"], "지움 · 보관본 14일")
        self.assertIn("proposal", [r[1] for r in docs_by_key["r/x"]])
        row = dict(zip(HEADERS[TAB_CHANGES], sheet.change_row(card)))
        self.assertEqual((row["단계"], row["정리"]), ("버림", "지움 · 보관본 14일"))
        # 14일 뒤 보관본이 지워지면 「보관본 지남」, 30일 뒤에는 카드도 사라짐
        self.assertEqual(discard.expire_backups(T0 + 13 * DAY), [])
        self.assertEqual(len(discard.expire_backups(T0 + 15 * DAY, log=self.logs.append)), 1)
        self.assertFalse(os.listdir(discard.discarded_dir()))
        changes = []
        discard.merge(changes, {}, T0 + 16 * DAY)
        self.assertEqual(changes[0]["cleanup"]["text"], "지움 · 보관본 지남")
        changes = []
        discard.merge(changes, {}, T0 + 31 * DAY)
        self.assertEqual(changes, [])
        self.assertEqual(discard.load_json(discard.dropped_file(), {})["items"], {})

    def test_remote_branch_missing_is_skipped(self):
        wt = self.make_wt("x", push=False)
        res = self.drop(self.change("x", wt))
        self.assertEqual(res.text, "지움(작업 트리 · 가지) · 보관본 14일")
        self.assertEqual(res.notes, ["원격 가지 없음"])

    def test_repo_without_remote(self):
        self.repos = [{"short": "r", "repo": None, "paths": [self.clone]}]
        wt = self.make_wt("x", push=False)
        res = self.drop(self.change("x", wt))
        self.assertEqual(res.text, "지움(작업 트리 · 가지) · 보관본 14일")

    def test_change_only_in_main_is_left_alone(self):
        c = self.change("m", None, branch="main", stage="스펙 반영 대기")
        res = self.drop(c)
        self.assertEqual((res.state, res.text), ("none", "지울 작업 트리 없음"))
        self.assertIn("main", self.local_branches())
        self.assertFalse(os.path.exists(discard.discarded_dir()))

    def test_dry_run_only_prints_plan(self):
        wt = self.make_wt("x")
        c = self.change("x", wt)
        res = self.drop(c, dry_run=True)
        self.assertEqual(res.text, "지울 것: 작업 트리 · 가지 · 원격 가지(dry-run: 하지 않음)")
        plan = "\n".join(res.plan)
        self.assertIn("worktree remove --force", plan)
        self.assertIn("push origin --delete feat/x", plan)
        self.assertIn("안전 확인: 통과", plan)
        self.assertTrue(os.path.isdir(wt))
        self.assertIn("feat/x", self.remote_branches())
        self.assertFalse(os.path.exists(discard.discarded_dir()))
        self.assertFalse(os.path.exists(discard.dropped_file()))
        self.assertEqual(c["stage"], "구현 중")


# ---- 안전 확인 — 하나라도 걸리면 지우지 않음 -------------------------------------------------------------

class SafetyTest(Base):
    def assertKept(self, res, wt, why):
        self.assertEqual(res.state, "kept", res.text)
        self.assertIn(why, res.text)
        self.assertTrue(res.text.startswith("정리 남음("))
        if wt:
            self.assertTrue(os.path.isdir(wt))
        item = discard.load_json(discard.dropped_file(), {})["items"]
        self.assertTrue(all(it["state"] == "kept" for it in item.values()))
        self.assertEqual(os.listdir(discard.discarded_dir()) if os.path.isdir(discard.discarded_dir()) else [], [])

    def test_process_using_tree(self):
        wt = self.make_wt("x")
        H.FakeProcs.users = {os.path.join(wt, "app.txt"): ["node(4242, 열린 파일)"]}
        res = self.drop(self.change("x", wt))
        self.assertKept(res, wt, "쓰는 프로세스: node(4242, 열린 파일)")
        self.assertIn("feat/x", self.remote_branches())

    def test_lsof_failure_is_unsafe(self):
        wt = self.make_wt("x")
        H.FakeProcs.ok = False
        res = self.drop(self.change("x", wt))
        self.assertKept(res, wt, "프로세스를 확인하지 못함")

    def test_lending_link(self):
        wt = self.make_wt("x")
        other = self.make_wt("y", dirty=False, untracked=False)
        os.symlink(os.path.join(wt, "node_modules"), os.path.join(other, "node_modules"))
        res = self.drop(self.change("x", wt), changes=[self.change("x", wt), self.change("y", other)])
        self.assertKept(res, wt, "빌려 주는 링크: ")

    def test_nested_worktree(self):
        wt = self.make_wt("x")
        H.git(self.clone, "worktree", "add", "-q", "-b", "feat/inner", os.path.join(wt, "inner"))
        res = self.drop(self.change("x", wt))
        self.assertKept(res, wt, "안에 다른 작업 트리 · 저장소: ")

    def test_nested_repo(self):
        wt = self.make_wt("x", untracked=False)
        H.git(self.root, "init", "-q", os.path.join(wt, "vendor", "lib"))
        res = self.drop(self.change("x", wt))
        self.assertKept(res, wt, "vendor/lib")

    def test_main_checkout(self):
        H.git(self.clone, "checkout", "-q", "-b", "feat/m")
        res = self.drop(self.change("m", self.clone))
        self.assertKept(res, self.clone, "주 체크아웃")

    def test_default_branch(self):
        wt = self.make_wt("develop", branch="develop", push=False)
        res = self.drop(self.change("develop", wt, branch="develop"))
        self.assertKept(res, wt, "기본 가지(develop)")

    def test_remote_branch_used_by_other_change(self):
        wt = self.make_wt("x")
        other = self.change("y", None, stage="검수 대기", pr={"number": 9, "state": "OPEN", "branch": "feat/x"})
        other["where"] = {"worktree": None, "branch": "feat/x"}
        res = self.drop(self.change("x", wt), changes=[self.change("x", wt), other])
        self.assertKept(res, wt, "다른 change 가 씀(r/y)")
        self.assertIn("feat/x", self.remote_branches())

    def test_branch_name_must_match_change(self):
        wt = self.make_wt("x", branch="feat/something-else")
        res = self.drop(self.change("x", wt, branch="feat/something-else"))
        self.assertKept(res, wt, "가지 이름이 change 이름과 다름(feat/something-else)")

    def test_untracked_change_in_other_branch_moves_only_its_folder(self):
        # 주 체크아웃(다른 기능 가지)에 커밋된 적 없이 남은 옛 change — 그 폴더만 보관본으로 옮기고 나머지는 그대로
        H.git(self.clone, "checkout", "-q", "-b", "feat/other-work")
        H.write(os.path.join(self.clone, "work.txt"), "다른 기능의 커밋 안 한 변경\n")
        H.write_change(self.clone, "old", "제목 old")
        cdir = os.path.join(self.clone, "openspec", "changes", "old")
        c = self.change("old", self.clone, branch="feat/other-work")
        plan = self.drop(c, dry_run=True)
        self.assertEqual(plan.state, "plan")
        self.assertTrue(os.path.isdir(cdir))
        res = self.drop(c)
        self.assertEqual(res.state, "removed", res.text)
        self.assertIn("change 폴더만 보관본으로 옮김", res.text)
        self.assertFalse(os.path.exists(cdir))
        self.assertTrue(os.path.isfile(os.path.join(self.clone, "work.txt")))
        self.assertEqual(H.git(self.clone, "branch", "--show-current").strip(), "feat/other-work")
        self.assertTrue(os.path.isfile(os.path.join(res.backup, "old", "proposal.md")))
        meta = discard.read_meta(res.backup)
        self.assertEqual((meta["folderOnly"], os.path.normpath(meta["folder"]), meta["removed"]), (True, cdir, ["change 폴더"]))
        item = discard.load_json(discard.dropped_file(), {})["items"]["r/old"]
        self.assertEqual(item["state"], "removed")
        # 되살리기 = 도로 옮김
        self.assertEqual(discard.restore(res.backup, out=lambda *a: None), 0)
        self.assertTrue(os.path.isfile(os.path.join(cdir, "proposal.md")))
        self.assertFalse(os.path.exists(res.backup))

    def test_committed_change_in_other_branch_is_kept(self):
        wt = self.make_wt("x", branch="feat/something-else", dirty=False, untracked=False)
        res = self.drop(self.change("x", wt, branch="feat/something-else"))
        self.assertKept(res, wt, "가지 이름이 change 이름과 다름(feat/something-else)")
        self.assertTrue(os.path.isdir(os.path.join(wt, "openspec", "changes", "x")))

    def test_partly_tracked_change_in_other_branch_is_kept(self):
        H.git(self.clone, "checkout", "-q", "-b", "feat/other-work")
        H.write_change(self.clone, "half", "제목 half")
        H.git(self.clone, "add", "openspec/changes/half/proposal.md")
        res = self.drop(self.change("half", self.clone, branch="feat/other-work"))
        self.assertKept(res, self.clone, "가지 이름이 change 이름과 다름(feat/other-work)")

    def test_kept_drop_still_shows_as_dropped(self):
        wt = self.make_wt("x")
        H.FakeProcs.users = {wt: ["vite(77, cwd)"]}
        self.drop(self.change("x", wt))
        changes = [self.change("x", wt, stage="구현 중")]       # 다음 수집: PR 없는 change 는 단계가 그대로 나옴
        discard.merge(changes, {}, T0 + 60)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"]), ("버림", "정리 남음(쓰는 프로세스: vite(77, cwd))"))
        # (2026-12-19) 버린 뒤 남은 작업 트리가 바뀌어도(쓰는 프로세스가 계속 일함) 버림 결정은 그대로 — 되살리는 것은
        # 되살리기 도구 · 다시 연 PR 뿐(KeptDropStageTest)
        changes = [self.change("x", wt, stage="구현 중", updated="2026-12-05T22:00:00+09:00")]
        discard.merge(changes, {}, T0 + 3600)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["state"]), ("버림", "kept"))


# ---- 받은 사건(drop · proposal 거절) 길 -------------------------------------------------------------------

class ProposalRejectNoRemoteTest(ProcessorBase):
    """원격 없는 저장소의 proposal 거절도 같은 길 — 거절 줄을 쓴 뒤 지운다(거절 줄은 보관본 패치에)."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write(os.path.join(self.wt, "openspec/changes/p/proposal.md"), proposal_with_plan())
        H.commit_all(self.wt, "p")
        self.changes = [{"key": "board/p", "repoShort": "board", "name": "p", "title": "계획 먼저", "stage": "proposal 검토",
                         "where": {"worktree": self.wt, "branch": "feat/p"}, "docs": docs(), "planReview": True,
                         "approvals": {}, "updatedAt": "2026-12-05T20:00:00+09:00"}]
        self.gate = roles.Gate(PEOPLE, set())

    def test_reject_proposal_deletes(self):
        rows = [ev("reject", "board/p", "doc=proposal\n이번 분기 범위 밖", at="2026-12-06T10:05:00+09:00")]
        self.round(rows)
        want = "거절 — proposal(PO) · 버림 — 닫을 PR 없음 · 지움(작업 트리 · 가지) · 보관본 14일"
        self.assertEqual(rows[0][6], want)
        self.assertFalse(os.path.isdir(self.wt))
        self.assertNotIn("feat/p", H.git(self.repo, "branch", "--list"))
        line = self.inbox()[-1]
        self.assertEqual((line["kind"], line["status"], line["result"]), ("reject", "버림", want))
        item = discard.load_json(discard.dropped_file(), {})["items"]["board/p"]
        self.assertEqual((item["kind"], item["reason"]), ("reject", "이번 분기 범위 밖"))
        self.assertEqual(item["card"]["rejections"]["proposal"]["reason"], "이번 분기 범위 밖")
        with tarfile.open(os.path.join(item["backup"], "untracked.tar.gz")) as tf:   # 새로 쓴 record.md(추적 안 됨)
            rec = tf.extractfile("openspec/changes/p/record.md").read().decode("utf-8")
        self.assertIn("· proposal · 거절 · PO · 하윤 · 까닭: 이번 분기 범위 밖", rec)

    def test_drop_without_pr_deletes_and_dry_run(self):
        out = []
        proc = events.Processor(self.repos, self.changes, now=T0, log=self.logs.append, gate=self.gate, dry_run=True,
                                out=out.append)
        rows = [ev("drop", "board/p", "필요 없어짐")]
        proc.run(rows)
        self.assertEqual(proc.events["processed"][next(iter(proc.events["processed"]))]["result"],
                         "버림 — 닫을 PR 없음 · 지울 것: 작업 트리 · 가지(dry-run: 하지 않음)")
        self.assertIn("    - 안전 확인: 통과", "\n".join(out))
        self.assertTrue(os.path.isdir(self.wt))
        rows = [ev("drop", "board/p", "필요 없어짐")]
        self.round(rows)
        self.assertEqual(rows[0][6], "버림 — 닫을 PR 없음 · 지움(작업 트리 · 가지) · 보관본 14일")
        self.assertEqual(self.changes[0]["stage"], "버림")


# ---- 되살리기 · 한꺼번에 정리(도구) ---------------------------------------------------------------------

class RestoreTest(Base):
    def test_restore_commits_uncommitted_and_untracked(self):
        wt = self.make_wt("x")
        head = H.git(wt, "rev-parse", "HEAD").strip()
        res = self.drop(self.change("x", wt))
        out = []
        self.assertEqual(discard.restore("r/x", now=T0 + 60, out=out.append), 0)
        self.assertEqual(H.git(wt, "rev-parse", "HEAD").strip(), head)
        self.assertEqual(H.git(wt, "rev-parse", "--abbrev-ref", "HEAD").strip(), "feat/x")
        with open(os.path.join(wt, "app.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "v2 커밋 안 함\n")
        with open(os.path.join(wt, "notes", "new.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "새 파일\n")
        self.assertFalse(os.path.exists(os.path.join(wt, "node_modules")))     # 뺀 것은 되살리지 않음(excluded.txt)
        self.assertNotIn("feat/x", self.remote_branches())                        # 원격 가지는 사람이 push
        self.assertIn("원격 가지는 되살리지 않음", "\n".join(out))
        item = discard.load_json(discard.dropped_file(), {})["items"]["r/x"]
        self.assertEqual(item["state"], "restored")
        self.assertIn(wt, discard.load_json(discard.cleanup_file(), {})["pins"])
        changes = [self.change("x", wt)]
        discard.merge(changes, {}, T0 + 120)
        self.assertEqual(changes[0]["stage"], "구현 중")                           # 되살린 것은 버림으로 덮지 않음
        # 자리가 차 있으면 하지 않음 · 보관본 폴더로도 찾음
        self.assertEqual(discard.restore(res.backup, out=out.append), 3)

    def test_list_and_cli(self):
        wt = self.make_wt("x")
        self.drop(self.change("x", wt))
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR,
                   HOME=self.root)
        p = subprocess.run([sys.executable, os.path.join(TOOLS, "restore-dropped.py"), "--list"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("보관본 1개", p.stdout)
        self.assertIn("r/x · 가지 feat/x · 버림", p.stdout)
        p = subprocess.run([sys.executable, os.path.join(TOOLS, "restore-dropped.py"), "r/x", "--dry-run"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("worktree add", p.stdout)
        self.assertIn("(dry-run — 하지 않음)", p.stdout)
        self.assertFalse(os.path.isdir(wt))


class SweepTest(Base):
    def test_sweep_lists_then_applies(self):
        a, b = self.make_wt("a"), self.make_wt("b")
        changes = [self.change("a", a, stage="버림"), self.change("b", b, stage="버림"), self.change("c", None, stage="버림")]
        H.FakeProcs.users = {b: ["next-server(9, cwd)"]}
        out = []
        rows = discard.sweep(self.repos, changes, T0, out=out.append)
        self.assertEqual([(r["key"], r["ok"], r["verdict"]) for r in rows],
                         [("r/a", True, "지울 수 있음"), ("r/b", False, "정리 남음(쓰는 프로세스: next-server(9, cwd))")])
        self.assertTrue(all(r["size"] for r in rows))
        self.assertIn("(목록만 — 지우려면 --apply)", out[0])
        self.assertTrue(os.path.isdir(a) and os.path.isdir(b))
        self.assertFalse(os.path.exists(discard.dropped_file()))
        rows = discard.sweep(self.repos, changes, T0, apply=True, out=out.append, sizes=False)
        self.assertEqual([r["result"] for r in rows], [DROPPED, None])
        self.assertFalse(os.path.isdir(a))
        self.assertTrue(os.path.isdir(b))
        self.assertEqual(discard.load_json(discard.dropped_file(), {})["items"]["r/a"]["kind"], "sweep")

    @unittest.skipIf(os.name == "nt", "Windows 에는 쓰는 중인 프로세스를 볼 ps · lsof · /proc 이 없어 지우지 않는다(설계 — docs/windows.md)")
    def test_cli_lists_from_snapshot(self):
        a = self.make_wt("a")
        sheet.save_json(config.SNAPSHOT_FILE, {"generatedAt": "x", "changes": [self.change("a", a, stage="버림")]})
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR,
                   CHANGEBOARD_REPOS=os.path.join(self.root, "cli-repos.json"), HOME=self.root)
        with open(env["CHANGEBOARD_REPOS"], "w") as f:
            json.dump({"repos": self.repos}, f)
        p = subprocess.run([sys.executable, os.path.join(TOOLS, "sweep-dropped.py"), "--no-size"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("버림 change 의 작업 트리 1곳 (목록만 — 지우려면 --apply)", p.stdout)
        self.assertIn("- r/a · ~/wt-a · - · 지울 수 있음", p.stdout)
        self.assertTrue(os.path.isdir(a))


# ---- 끝난 작업 트리: 저장소마다 최근 5개만 -------------------------------------------------------------------

class DoneBase(Base):
    def done(self, n, short="r", clone=None, dirty=False):
        """끝난 change n개(1이 가장 오래됨 — 병합 시각 n일 전 … 1일 전)."""
        out = []
        for i in range(1, n + 1):
            name = "%s-done%d" % (short, i)
            wt = self.make_wt(name, clone=clone, dirty=dirty, untracked=dirty)
            c = self.change(name, None, short=short, stage="종료",
                            pr={"number": i, "state": "MERGED", "mergedAt": H.iso_ago(n + 1 - i)})
            c["where"] = {"worktree": None, "branch": "main"}
            out.append((c, wt))
        return out

    def prune(self, changes, now=T0, **kw):
        return discard.prune_done(discard.World(self.repos), changes, now, log=self.logs.append, **kw)


class DoneWorktreeTest(DoneBase):
    def test_keep_newest_five(self):
        items = self.done(7)
        changes = [c for c, _ in items]
        plan = self.prune(changes)
        st = [(it["keys"][0], it["status"]) for it in plan["r"]["items"]]
        self.assertEqual(st, [("r/r-done7", "keep"), ("r/r-done6", "keep"), ("r/r-done5", "keep"), ("r/r-done4", "keep"),
                              ("r/r-done3", "keep"), ("r/r-done2", "removed"), ("r/r-done1", "removed")])
        self.assertEqual([os.path.isdir(wt) for _, wt in items], [False, False, True, True, True, True, True])
        self.assertNotIn("feat/r-done1", self.local_branches())
        self.assertNotIn("feat/r-done1", self.remote_branches())
        rec = discard.load_json(discard.cleanup_file(), {})["removed"]
        self.assertEqual(sorted(r["keys"][0] for r in rec.values()), ["r/r-done1", "r/r-done2"])
        self.assertTrue(all(os.path.isdir(r["backup"]) for r in rec.values()))
        # 카드: 이 회차(annotate_done) · 다음 회차(merge)
        discard.annotate_done(changes, plan, T0)
        self.assertEqual(changes[0]["cleanup"]["text"], "작업 트리 정리됨 · 보관본 14일")
        nxt = [dict(c, cleanup=None) for c in changes]
        discard.merge(nxt, {}, T0 + 60)
        self.assertEqual([c["cleanup"]["text"] if c["cleanup"] else "" for c in sorted(nxt, key=lambda c: c["key"])],
                         ["작업 트리 정리됨 · 보관본 14일"] * 2 + [""] * 5)
        # 다음 회차에 다시 봐도 그대로(이제 5개)
        plan = self.prune(changes, T0 + 60)
        self.assertEqual([it["status"] for it in plan["r"]["items"]], ["keep"] * 5)

    def test_counted_per_repo(self):
        s_origin, s_clone = self.make_origin("s")
        self.repos.append({"short": "s", "repo": "o/s", "paths": [s_clone]})
        r_items = self.done(3)
        s_items = self.done(6, short="s", clone=s_clone)
        plan = self.prune([c for c, _ in r_items + s_items])
        self.assertEqual([it["status"] for it in plan["r"]["items"]], ["keep"] * 3)
        self.assertEqual([it["status"] for it in plan["s"]["items"]], ["keep"] * 5 + ["removed"])
        self.assertFalse(os.path.isdir(s_items[0][1]))
        self.assertNotIn("feat/s-done1", self.remote_branches(s_origin))

    def test_in_use_is_deferred_then_removed(self):
        items = self.done(6)
        changes = [c for c, _ in items]
        oldest = items[0][1]
        H.FakeProcs.users = {oldest: ["node(5, cwd)"]}
        plan = self.prune(changes)
        self.assertEqual(plan["r"]["items"][-1]["status"], "deferred")
        self.assertEqual(plan["r"]["items"][-2]["status"], "keep")            # 다음 것을 대신 지우지 않음(순서 유지)
        self.assertTrue(os.path.isdir(oldest))
        d = discard.load_json(discard.cleanup_file(), {})["defers"][oldest]
        self.assertEqual((d["n"], d["why"]), (1, "쓰는 프로세스: node(5, cwd)"))
        # 바로 다음 회차는 다시 둘러보지 않고 미룸(5분 간격) — 그 사이 프로세스가 끝나도
        H.FakeProcs.users = {}
        plan = self.prune(changes, T0 + 60)
        self.assertEqual(plan["r"]["items"][-1]["status"], "deferred")
        self.assertEqual(discard.load_json(discard.cleanup_file(), {})["defers"][oldest]["n"], 1)
        plan = self.prune(changes, T0 + 60 + discard.DEFER_RECHECK_SEC)
        self.assertEqual(plan["r"]["items"][-1]["status"], "removed")
        self.assertFalse(os.path.isdir(oldest))
        self.assertEqual(discard.load_json(discard.cleanup_file(), {})["defers"], {})

    def test_deferred_more_than_three_times_warns_once(self):
        items = self.done(6)
        changes = [c for c, _ in items]
        H.FakeProcs.users = {items[0][1]: ["node(5, cwd)"]}
        for i in range(6):
            self.prune(changes, T0 + i * (discard.DEFER_RECHECK_SEC + 1))
        warns = [x for x in self.logs if x.startswith("경고: 끝난 작업 트리 정리를")]
        self.assertEqual(len(warns), 1)
        self.assertIn("4번 미룸", warns[0])
        self.assertIn("r/r-done1", warns[0])

    def test_lender_nested_and_main_are_deferred(self):
        items = self.done(8)
        changes = [c for c, _ in items]
        a, b, c3 = items[0][1], items[1][1], items[2][1]
        os.symlink(os.path.join(a, "openspec"), os.path.join(items[7][1], "borrowed"))     # 남이 빌려 씀
        H.git(self.clone, "worktree", "add", "-q", "--detach", os.path.join(b, "inner"))   # 안에 작업 트리
        plan = self.prune(changes)
        got = {it["keys"][0]: (it["status"], it["why"]) for it in plan["r"]["items"]}
        self.assertEqual(got["r/r-done1"][0], "deferred")
        self.assertIn("빌려 주는 링크", got["r/r-done1"][1])
        self.assertEqual(got["r/r-done2"][0], "deferred")
        self.assertIn("안에 다른 작업 트리", got["r/r-done2"][1])
        self.assertEqual(got["r/r-done3"][0], "removed")
        self.assertTrue(os.path.isdir(a) and os.path.isdir(b))
        self.assertFalse(os.path.isdir(c3))

    def test_uncommitted_changes_are_deleted_into_backup(self):
        items = self.done(6, dirty=True)
        plan = self.prune([c for c, _ in items])
        self.assertEqual(plan["r"]["items"][-1]["status"], "removed")
        self.assertFalse(os.path.isdir(items[0][1]))
        rec = next(iter(discard.load_json(discard.cleanup_file(), {})["removed"].values()))
        with open(os.path.join(rec["backup"], "changes.patch"), encoding="utf-8") as f:
            self.assertIn("+v2 커밋 안 함", f.read())
        with tarfile.open(os.path.join(rec["backup"], "untracked.tar.gz")) as tf:
            self.assertEqual(tf.getnames(), ["notes/new.txt"])
        self.assertEqual(discard.read_meta(rec["backup"])["kind"], "done")
        # 되살리기도 같은 도구(되살린 뒤에는 정리에서 빠짐)
        self.assertEqual(discard.restore("r/r-done1", out=lambda *a: None), 0)
        plan = self.prune([c for c, _ in items], T0 + 60)
        self.assertEqual([it["status"] for it in plan["r"]["items"]], ["keep"] * 5)
        self.assertIn("되살려 고정함", [x["why"] for x in plan["r"]["excluded"]])

    def test_setting_changes_how_many_are_kept(self):
        with open(config.REPOS_FILE, "w") as f:
            json.dump({"keep_done_worktrees": 3, "repos": [{"short": "r", "keep_done_worktrees": 2}]}, f)
        self.assertEqual((discard.keep_setting("r"), discard.keep_setting("x")), (2, 3))
        items = self.done(4)
        plan = self.prune([c for c, _ in items])
        self.assertEqual([it["status"] for it in plan["r"]["items"]], ["keep", "keep", "removed", "removed"])

    def test_dry_run_and_report(self):
        items = self.done(7)
        changes = [c for c, _ in items]
        H.FakeProcs.users = {items[1][1]: ["node(5, cwd)"]}
        plan = self.prune(changes, dry_run=True)
        self.assertEqual([it["status"] for it in plan["r"]["items"]], ["keep"] * 5 + ["defer", "delete"])
        self.assertTrue(all(os.path.isdir(wt) for _, wt in items))
        self.assertFalse(os.path.exists(discard.cleanup_file()))
        out = []
        discard.done_report(self.repos, changes, T0, out=out.append)
        self.assertTrue(out[0].startswith("r: 끝난 작업 트리 7곳(남길 수 5) · 지울 것 1("), out[0])
        self.assertIn("미룰 것 1(", out[0])
        self.assertIn("- 지울 것 · ~/wt-r-done1 · feat/r-done1 · r/r-done1 · ", "\n".join(out))
        self.assertTrue(all(os.path.isdir(wt) for _, wt in items))

    def test_excluded_when_live_change_or_accept_uses_it(self):
        items = self.done(7)
        changes = [c for c, _ in items]
        live = self.change("other", items[0][1], branch="feat/r-done1", stage="구현 중")    # 같은 작업 트리에서 새 일
        acts = {"r/r-done2": {"short": "r", "branch": "feat/r-done2", "step": "archive", "at": T0}}
        plan = self.prune(changes + [live], actions=acts)
        self.assertEqual([x["why"] for x in plan["r"]["excluded"]], ["다른 change 가 씀(r/other)", "진행 중인 Accept"])
        self.assertEqual([it["status"] for it in plan["r"]["items"]], ["keep"] * 5)
        self.assertTrue(all(os.path.isdir(wt) for _, wt in items))

    def test_accept_done_this_round_counts_as_newest(self):
        items = self.done(5)
        wt = self.make_wt("fresh")
        fresh = self.change("fresh", wt, stage="검수 대기")
        acts = {"r/fresh": {"short": "r", "branch": "feat/fresh", "step": "done", "at": T0}}
        plan = self.prune([c for c, _ in items] + [fresh], actions=acts)
        self.assertEqual(plan["r"]["items"][0]["keys"], ["r/fresh"])
        self.assertEqual(plan["r"]["items"][-1]["status"], "removed")
        self.assertTrue(os.path.isdir(wt))
        self.assertFalse(os.path.isdir(items[0][1]))


class DoneRoundTripTest(unittest.TestCase):
    """run_once 끝까지(원격 없는 저장소): main 에 archive 된 change 6개 + 같은 이름 가지의 작업 트리 6개 →
    가장 오래된 하나를 지우고 「종료」 카드 · 「정리」 칸에 「작업 트리 정리됨 · 보관본 14일」."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.saved_repos_file = config.REPOS_FILE
        config.REPOS_FILE = os.path.join(self.root, "repos.json")
        with open(config.REPOS_FILE, "w") as f:
            json.dump({"repos": []}, f)
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.wts = []
        for i in range(1, 7):
            name = "d%d" % i
            H.write_change(self.repo, name, "끝난 것 %d" % i, archive_date="2026-11-%02d" % (24 + i))
            H.git(self.repo, "add", "-A")
            when = "2026-11-%02dT10:00:00+09:00" % (24 + i)
            H.sh(["git", "commit", "-q", "-m", name], self.repo, env={"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when})
        for i in range(1, 7):
            wt = os.path.join(self.root, "board-d%d" % i)
            H.git(self.repo, "worktree", "add", "-q", "-b", "feat/d%d" % i, wt)
            self.wts.append(wt)
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()

    def tearDown(self):
        config.REPOS_FILE = self.saved_repos_file
        self.gitsb.__exit__()
        self.env.__exit__()

    def test_round(self):
        from changeboard.runner import run_once
        logs = []
        run_once(self.repos, sheet_client=self.client, log=logs.append, now=T0)
        self.assertEqual([os.path.isdir(w) for w in self.wts], [False] + [True] * 5)
        self.assertTrue(any(x.startswith("끝난 작업 트리 정리: ") and "board/d1" in x for x in logs), logs)
        snap = discard.load_json(config.SNAPSHOT_FILE, {})
        by = {c["key"]: c for c in snap["changes"]}
        self.assertEqual(by["board/d1"]["stage"], "종료")
        self.assertEqual(by["board/d1"]["cleanup"]["text"], "작업 트리 정리됨 · 보관본 14일")
        self.assertIsNone(by["board/d2"]["cleanup"])
        rows = self.client.grid(TAB_CHANGES)
        head = rows[0]
        self.assertEqual(head[-13:], ["정리", "영상 만들기", "유형", "요청자", "재작업", "작업 진행", "기다림", "구현 전 확인", "기존 설계", "영향 수준", "프롬프트", "결과물", "소식"])   # (v1.10 「영상 만들기」 · v1.13 · v1.26 · v1.30 뒤에 덧붙임)
        d1 = next(r for r in rows if r[0] == "board/d1")
        self.assertEqual(d1[head.index("정리")], "작업 트리 정리됨 · 보관본 14일")
        meta = discard.read_meta(by["board/d1"]["cleanup"]["backup"] or discard.find_backups()[0][0])
        self.assertTrue(meta["headInBase"])            # 병합된 가지 — bundle 없이 HEAD 만
        self.assertIsNone(meta["bundle"])
        # 다음 회차: 그대로 5개 · 카드는 cleanup.json 으로
        run_once(self.repos, sheet_client=self.client, log=logs.append, now=T0 + 60)
        snap = discard.load_json(config.SNAPSHOT_FILE, {})
        by = {c["key"]: c for c in snap["changes"]}
        self.assertEqual(by["board/d1"]["cleanup"]["text"], "작업 트리 정리됨 · 보관본 14일")
        self.assertEqual([os.path.isdir(w) for w in self.wts], [False] + [True] * 5)


# ---- (2026-12-19 drop-stage-when-cleanup-fails) 정리를 못 해도 버림은 버림 -----------------------------------------
# 사건: board/voice-front-avatar-tts 를 버렸는데(16:45) 작업 트리를 쓰는 프로세스가 있어 지우지 못했고, 버린 줄 모르는 구현
# 에이전트가 40분 뒤(17:28) 남은 작업 트리에 커밋하자 merge 의 「버린 뒤 10분 넘어 바뀜 = 다시 일함」 규칙이 「구현 중」으로 되돌렸다.

KEPT_PY = "정리 남음(쓰는 프로세스: Python(41352, cwd))"


class KeptDropStageTest(Base):
    """지우지 못한 버림(정리 남음) — 남은 작업 트리에서 일이 이어져도 단계는 「버림」. 되살리는 것은 되살리기 도구 · 다시 연 PR 뿐."""

    def kept(self, wt, **kw):
        H.FakeProcs.users = {wt: ["Python(41352, cwd)"]}
        res = self.drop(self.change("x", wt, **kw), reason="필요 없어짐")
        self.assertEqual((res.state, res.text), ("kept", KEPT_PY))
        return res

    def test_leftover_work_after_drop_does_not_revive(self):
        wt = self.make_wt("x")
        self.kept(wt)
        # 40분 뒤: 버린 줄 모르는 에이전트가 남은 작업 트리에 커밋 → 수집은 「구현 중」 · 바뀐 때가 버림보다 40분 늦음
        changes = [self.change("x", wt, stage="구현 중", updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        c = changes[0]
        self.assertEqual(c["stage"], "버림")
        self.assertEqual((c["cleanup"]["state"], c["cleanup"]["text"]), ("kept", KEPT_PY))
        row = dict(zip(HEADERS[TAB_CHANGES], sheet.change_row(c)))
        self.assertEqual((row["단계"], row["정리"]), ("버림", KEPT_PY))
        # 하루 뒤에도 그대로(30일 안)
        changes = [self.change("x", wt, stage="구현 중", updated=iso(T0 + DAY))]
        discard.merge(changes, {}, T0 + DAY + 60)
        self.assertEqual(changes[0]["stage"], "버림")

    def test_old_ledger_text_reads_as_cleanup_pending(self):
        # 고치기 전 수집기가 남긴 흔적(「지우지 못함(…)」) — 카드 · 「정리」 칸에는 「정리 남음(…)」
        wt = self.make_wt("x")
        self.kept(wt)
        data = discard.load_json(discard.dropped_file(), {})
        data["items"]["r/x"]["text"] = "지우지 못함(쓰는 프로세스: Python(41352, cwd))"
        discard.save_json(discard.dropped_file(), data)
        changes = [self.change("x", wt, stage="구현 중", updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"]), ("버림", KEPT_PY))

    def test_pr_repo_closed_pr_then_leftover_work_stays_dropped(self):
        # PR 있는 저장소: 버림이 PR 을 닫았지만 작업 트리를 지우지 못함 → 닫힌 뒤 작업 트리가 바뀌면 core 는 「구현 중」으로 읽는다
        wt = self.make_wt("x")
        pr = {"number": 7, "url": "https://github.com/o/r/pull/7", "state": "CLOSED", "draft": False}
        self.kept(wt, pr=pr)
        stage, _, _ = core.decide_stage({"closed_pr": {"closedAt": iso(T0)}, "has_worktree": True, "wt_latest": T0 + 2400,
                                         "from_chat": True}, T0 + 2460)
        self.assertEqual(stage, "구현 중")
        changes = [self.change("x", wt, stage=stage, pr=pr, updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"]), ("버림", KEPT_PY))
        # PR 을 다시 열면(GitHub 에서 사람이) 되살린 것 — 버림으로 덮지 않음
        changes = [self.change("x", wt, stage="검수 대기", pr=dict(pr, state="OPEN"), updated=iso(T0 + 3000))]
        discard.merge(changes, {}, T0 + 3060)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]), ("검수 대기", None))

    def test_restored_kept_drop_is_not_covered(self):
        # 되살리기 도구로 되살린 흔적(restored)은 예전처럼 덮지 않음
        wt = self.make_wt("x")
        self.kept(wt)
        data = discard.load_json(discard.dropped_file(), {})
        data["items"]["r/x"]["state"] = "restored"
        discard.save_json(discard.dropped_file(), data)
        changes = [self.change("x", wt, stage="구현 중", updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]), ("구현 중", None))

    def test_kept_drop_outlives_30_days_while_tree_remains(self):
        # 30일이 지나도 작업 트리가 남아 있으면 흔적을 지우지 않음(지우면 다시 「구현 중」) — 작업 트리가 없어진 뒤에야 30일 규칙
        wt = self.make_wt("x")
        self.kept(wt)
        changes = [self.change("x", wt, stage="구현 중", updated=iso(T0 + 31 * DAY))]
        discard.merge(changes, {}, T0 + 31 * DAY + 60)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"]), ("버림", KEPT_PY))
        self.assertIn("r/x", self.items())
        H.git(self.clone, "worktree", "remove", "--force", wt)
        changes = []
        discard.merge(changes, {}, T0 + 31 * DAY + 120)
        self.assertEqual((changes, self.items()), ([], {}))

    def test_second_drop_on_kept_retries_and_keeps_first_time(self):
        # 정리 남음 change 를 한 번 더 버림 — 곧바로 다시 지워 보되 처음 버린 때 · 까닭은 그대로
        wt = self.make_wt("x")
        self.kept(wt)
        c = self.change("x", wt, stage="버림")
        proc = types.SimpleNamespace(changes={"r/x": c}, change_list=[c], repo_list=self.repos, now=T0 + 600, dry_run=False,
                                     log=self.logs.append, out=self.logs.append)
        self.assertEqual(discard.after_drop(proc, "r/x", "drop", "한 번 더"), " · " + KEPT_PY)   # 아직 씀
        it = self.items()["r/x"]
        self.assertEqual((it["state"], it["at"], it["reason"], it["tries"]), ("kept", iso(T0), "필요 없어짐", 1))
        H.FakeProcs.users = {}
        proc.now = T0 + 700
        self.assertEqual(discard.after_drop(proc, "r/x", "drop", "한 번 더"), " · " + DROPPED)
        it = self.items()["r/x"]
        self.assertEqual((it["state"], it["at"], it["reason"], it["tries"]), ("removed", iso(T0), "필요 없어짐", 2))
        self.assertFalse(os.path.isdir(wt))

    def items(self):
        return discard.load_json(discard.dropped_file(), {}).get("items", {})

    def test_restore_tool_lifts_kept_drop(self):
        # 정리 남음은 보관본이 없다 — 되살리기 도구는 흔적만 풀고(restored) 작업 트리를 끝난 작업 트리 정리에서 뺀다
        wt = self.make_wt("x")
        self.kept(wt)
        out = []
        self.assertEqual(discard.restore("r/x", now=T0 + 60, out=out.append, dry_run=True), 0)
        self.assertEqual(discard.load_json(discard.dropped_file(), {})["items"]["r/x"]["state"], "kept")
        self.assertEqual(discard.restore("r/x", now=T0 + 60, out=out.append), 0)
        self.assertIn("버림 흔적만 풀기", "\n".join(out))
        self.assertEqual(discard.load_json(discard.dropped_file(), {})["items"]["r/x"]["state"], "restored")
        self.assertIn(wt, discard.load_json(discard.cleanup_file(), {})["pins"])
        self.assertTrue(os.path.isdir(wt))
        changes = [self.change("x", wt, stage="구현 중", updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        H.FakeProcs.users = {}
        discard.cycle(self.repos, changes, T0 + 2460, self.logs.append)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"], os.path.isdir(wt)), ("구현 중", None, True))
        # 흔적도 보관본도 없는 key 는 예전처럼 「보관본을 찾지 못함」
        self.assertEqual(discard.restore("r/none", out=out.append), 2)

    def test_removed_drop_keeps_old_revive_rule(self):
        # 지운 버림(removed): 같은 이름의 작업 트리를 새로 만들어 일하면 예전처럼 되살린 것으로 본다(바뀌지 않음)
        wt = self.make_wt("x")
        self.drop(self.change("x", wt))
        wt2 = self.make_wt("x")
        changes = [self.change("x", wt2, stage="구현 중", updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]), ("구현 중", None))

    def test_kept_card_stays_when_change_leaves_the_scan(self):
        # 남은 작업 트리를 누가 손으로 지웠거나 change 폴더가 사라져 수집에 안 나와도 「버림」 카드는 30일
        wt = self.make_wt("x")
        self.kept(wt)
        H.git(self.clone, "worktree", "remove", "--force", wt)
        changes = []
        discard.merge(changes, {}, T0 + 2460)
        [card] = changes
        self.assertEqual((card["key"], card["stage"], card["where"]["worktree"], card["cleanup"]), ("r/x", "버림", None, None))
        changes = []
        discard.merge(changes, {}, T0 + 31 * DAY)
        self.assertEqual(changes, [])

    def test_cleanup_error_still_records_the_drop(self):
        # 지우기 처리가 고장 나도(예외) 버림 결정은 장부에 남는다 — 다음 회차에 되돌아가지 않음
        wt = self.make_wt("x")
        c = self.change("x", wt)
        proc = types.SimpleNamespace(changes={"r/x": c}, change_list=[c], repo_list=self.repos, now=T0, dry_run=False,
                                     log=self.logs.append, out=self.logs.append)
        saved = discard.make_backup

        def broken(*a, **kw):
            raise OSError("디스크 가득")
        discard.make_backup = broken
        try:
            tail = discard.after_drop(proc, "r/x", "drop", "필요 없어짐")
        finally:
            discard.make_backup = saved
        self.assertEqual(tail, " · 정리 남음(처리 오류 OSError)")
        item = discard.load_json(discard.dropped_file(), {})["items"]["r/x"]
        self.assertEqual((item["state"], item["kind"], item["why"]), ("kept", "drop", "처리 오류 OSError"))
        self.assertEqual(c["stage"], "버림")
        changes = [self.change("x", wt, stage="구현 중", updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"]), ("버림", "정리 남음(처리 오류 OSError)"))


class KeptRetryTest(Base):
    """정리 남음은 회차마다(5분 간격) 다시 본다 — 쓰는 프로세스가 사라지면 같은 길(보관본 14일 → 작업 트리 → 가지 → 원격 가지)로 지운다.
    버린 때 · 종류 · 까닭은 처음 버림 그대로."""

    def items(self):
        return discard.load_json(discard.dropped_file(), {})["items"]

    def test_retry_until_process_ends(self):
        wt = self.make_wt("x")
        H.FakeProcs.users = {wt: ["Python(41352, cwd)"]}
        self.drop(self.change("x", wt), reason="필요 없어짐")
        # 같은 회차 · 5분 안: 다시 보지 않음(lsof 를 회차마다 부르지 않게)
        changes = [self.change("x", wt, updated=iso(T0 + 30))]
        discard.merge(changes, {}, T0 + 60)
        discard.cycle(self.repos, changes, T0 + 60, self.logs.append)
        self.assertEqual((self.items()["r/x"]["state"], self.items()["r/x"].get("tries", 0)), ("kept", 0))
        # 5분 뒤 · 아직 씀 → 그대로, 보관본도 남기지 않음
        discard.cycle(self.repos, changes, T0 + 400, self.logs.append)
        it = self.items()["r/x"]
        self.assertEqual((it["state"], it["tries"], it["text"]), ("kept", 1, KEPT_PY))
        self.assertTrue(os.path.isdir(wt))
        self.assertEqual(os.listdir(discard.discarded_dir()) if os.path.isdir(discard.discarded_dir()) else [], [])
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"]), ("버림", KEPT_PY))
        # 프로세스가 끝남 → 다음 회차에 지움(보관본 14일)
        H.FakeProcs.users = {}
        discard.cycle(self.repos, changes, T0 + 800, self.logs.append)
        self.assertFalse(os.path.isdir(wt))
        self.assertNotIn("feat/x", self.local_branches())
        self.assertNotIn("feat/x", self.remote_branches())
        it = self.items()["r/x"]
        self.assertEqual((it["state"], it["kind"], it["at"], it["reason"], it["tries"]),
                         ("removed", "drop", iso(T0), "필요 없어짐", 2))
        meta = discard.read_meta(it["backup"])
        self.assertEqual((meta["kind"], meta["removed"]), ("drop", ["작업 트리", "가지", "원격 가지"]))
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"], changes[0]["where"]["worktree"]),
                         ("버림", "지움 · 보관본 14일", None))
        self.assertTrue(any(x.startswith("버림 정리(다시) r/x: 지움(작업 트리 · 가지 · 원격 가지)") for x in self.logs), self.logs)
        # 다음 회차: 작업 트리가 없어 수집에 안 나옴 → 흔적 카드(30일)
        nxt = []
        discard.merge(nxt, {}, T0 + 900)
        self.assertEqual([(c["key"], c["stage"], c["cleanup"]["text"]) for c in nxt], [("r/x", "버림", "지움 · 보관본 14일")])

    def test_retry_skips_revived_and_other_states(self):
        a, b = self.make_wt("a"), self.make_wt("b")
        H.FakeProcs.users = {a: ["Python(1, cwd)"], b: ["Python(2, cwd)"]}
        self.drop(self.change("a", a))
        self.drop(self.change("b", b, pr={"number": 3, "state": "CLOSED"}))
        H.FakeProcs.users = {}
        # b 는 PR 을 다시 엶 → 되살림: 지우지 않음
        changes = [self.change("a", a, updated=iso(T0 + 30)),
                   self.change("b", b, stage="검수 대기", pr={"number": 3, "state": "OPEN"}, updated=iso(T0 + 2400))]
        discard.merge(changes, {}, T0 + 2460)
        discard.cycle(self.repos, changes, T0 + 2460, self.logs.append)
        self.assertFalse(os.path.isdir(a))
        self.assertTrue(os.path.isdir(b))
        self.assertEqual((self.items()["r/a"]["state"], self.items()["r/b"]["state"]), ("removed", "kept"))

    def test_retry_failure_warns_after_three(self):
        wt = self.make_wt("x")
        H.FakeProcs.users = {wt: ["Python(41352, cwd)"]}
        self.drop(self.change("x", wt))
        changes = [self.change("x", wt)]
        discard.merge(changes, {}, T0 + 60)
        for i in range(1, 6):
            discard.cycle(self.repos, changes, T0 + i * 400, self.logs.append)
        warns = [x for x in self.logs if x.startswith("경고: 버림 정리를")]
        self.assertEqual(len(warns), 1, self.logs)
        self.assertIn("4번 미룸", warns[0])
        self.assertIn("r/x", warns[0])


class PrDropKeptTest(PrBase):
    """PR 있는 저장소(노트 앱 · web 꼴)의 버림: PR 닫기는 그대로, 작업 트리를 지우지 못하면 「정리 남음」 · 단계는 버림."""

    def test_drop_closes_pr_and_keeps_tree_in_use(self):
        self.make_branch()
        H.FakeProcs.users = {self.wt: ["node(4242, cwd)"]}
        rows = [ev("drop", "r/x")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "버림 — PR 닫음 · 정리 남음(쓰는 프로세스: node(4242, cwd))")
        self.assertIn("pr close 5 -R o/r", self.gh.calls())
        self.assertTrue(os.path.isdir(self.wt))
        self.assertEqual(self.changes[0]["stage"], "버림")
        item = discard.load_json(discard.dropped_file(), {})["items"]["r/x"]
        self.assertEqual((item["state"], item["kind"]), ("kept", "drop"))
        # 다음 회차: 닫힌 PR 뒤 작업 트리가 바뀌어 core 가 「구현 중」으로 읽어도 버림
        c = dict(self.changes[0], key="r/x", name="x", stage="구현 중", updatedAt=iso(T0 + 2400),
                 pr={"number": 5, "state": "CLOSED"})
        changes = [c]
        discard.merge(changes, {}, T0 + 2460)
        self.assertEqual((changes[0]["stage"], changes[0]["cleanup"]["text"]),
                         ("버림", "정리 남음(쓰는 프로세스: node(4242, cwd))"))
        # 프로세스가 끝나면 다음 회차에 지움(원격 가지까지)
        H.FakeProcs.users = {}
        discard.cycle(self.repos, changes, T0 + 2460, self.logs.append)
        self.assertFalse(os.path.isdir(self.wt))
        self.assertEqual(H.git(self.root, "--git-dir", self.origin, "branch", "--list", "feat/x"), "")
        self.assertEqual(discard.load_json(discard.dropped_file(), {})["items"]["r/x"]["state"], "removed")


class KeptDropRoundTripTest(unittest.TestCase):
    """run_once 끝까지(원격 없는 저장소 — board 꼴): 버림 사건 · 쓰는 프로세스 → 정리 남음 · 버림 → 40분 뒤 남은 작업 트리에 커밋
    → 그래도 버림 → 프로세스가 끝남 → 지움 → 흔적 카드. 단계 기록(stages.json)에 「구현 중」으로 되돌아간 줄이 없다."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.saved_repos_file = config.REPOS_FILE
        config.REPOS_FILE = os.path.join(self.root, "repos.json")
        with open(config.REPOS_FILE, "w") as f:
            json.dump({"repos": []}, f)
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.wt = os.path.join(self.root, "board-w")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/w", self.wt)
        H.write_change(self.wt, "w", "아바타 대화", record="# 기록\n")
        H.write(os.path.join(self.wt, "app.txt"), "code\n")
        H.commit_all(self.wt, "w")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.logs = []

    def tearDown(self):
        config.REPOS_FILE = self.saved_repos_file
        self.gitsb.__exit__()
        self.env.__exit__()

    def run_round(self, now):
        from changeboard.runner import run_once
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=now)
        snap = discard.load_json(config.SNAPSHOT_FILE, {})
        card = next(c for c in snap["changes"] if c["key"] == "board/w")
        rows = dict((r[0], dict(zip(HEADERS[TAB_CHANGES], r))) for r in self.client.grid(TAB_CHANGES)[1:])
        return card, rows["board/w"]

    def test_round_trip(self):
        from changeboard import people
        card, _ = self.run_round(T0)
        self.assertEqual(card["stage"], "구현 중")
        self.client.append_event("2026-12-05T21:01:00+09:00", "po@example.invalid", "board/w", "drop", "")
        H.FakeProcs.users = {self.wt: ["Python(41352, cwd)"]}
        card, row = self.run_round(T0 + 60)
        self.assertEqual([x[6] for x in self.client.grid(sheet.TAB_EVENTS)[1:]], ["버림 — 닫을 PR 없음 · " + KEPT_PY])
        self.assertEqual((card["stage"], card["cleanup"]["text"]), ("버림", KEPT_PY))
        # 40분 뒤 — 버린 줄 모르는 에이전트가 남은 작업 트리에 커밋(avatar-tts 17:28 과 같음)
        H.write(os.path.join(self.wt, "openspec/changes/w/record.md"), "# 기록\n\n- 사용자 결정 반영\n")
        when = iso(T0 + 2400)
        H.git(self.wt, "add", "-A")
        H.sh(["git", "commit", "-q", "-m", "docs: 늦은 커밋"], self.wt, env={"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when})
        card, row = self.run_round(T0 + 2460)
        self.assertEqual((card["stage"], card["cleanup"]["state"], card["cleanup"]["text"]), ("버림", "kept", KEPT_PY))
        self.assertEqual((row["단계"], row["정리"]), ("버림", KEPT_PY))
        self.assertTrue(os.path.isdir(self.wt))
        # 프로세스가 끝남 → 시트를 쓰지 않는 수동 실행(--no-sheet)은 지우지 않고, 5분 뒤 회차에 지움
        H.FakeProcs.users = {}
        from changeboard.runner import run_once
        run_once(self.repos, use_sheet=False, log=self.logs.append, now=T0 + 2460 + 300)
        self.assertTrue(os.path.isdir(self.wt))
        card, row = self.run_round(T0 + 2460 + 301)
        self.assertFalse(os.path.isdir(self.wt))
        self.assertNotIn("feat/w", H.git(self.repo, "branch", "--list"))
        self.assertEqual((card["stage"], card["cleanup"]["text"]), ("버림", "지움 · 보관본 14일"))
        self.assertEqual((row["단계"], row["정리"]), ("버림", "지움 · 보관본 14일"))
        card, row = self.run_round(T0 + 2460 + 400)
        self.assertEqual((card["stage"], card["sources"], card["cleanup"]["text"]), ("버림", ["dropped"], "지움 · 보관본 14일"))
        hist = discard.load_json(people.stages_file(), {})["changes"]["board/w"]["log"]
        self.assertEqual([r[1] for r in hist], ["구현 중", "버림"])


@unittest.skipIf(os.name == "nt", "Windows 에는 ps · lsof · /proc 가 없다 — 쓰는 중 확인을 못 해 지우지 않는다")
class RealProcsTest(unittest.TestCase):
    """진짜 프로세스 확인 — 맥은 ps · lsof, lsof 가 없는 리눅스(WSL · 컨테이너)는 /proc 로 cwd 를 찾는다."""

    def test_finds_process_with_cwd_inside(self):
        import tempfile
        d = os.path.realpath(tempfile.mkdtemp(prefix="cb-procs-"))
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], cwd=d)
        try:
            p = discard.Procs()
            self.assertTrue(p.ok, p.err)
            hits = p.index([d])
            self.assertTrue(any(str(child.pid) in x for x in hits.get(discard.fkey(d), [])), hits)
        finally:
            child.kill()
            child.wait()
            os.rmdir(d)


if __name__ == "__main__":
    unittest.main()
