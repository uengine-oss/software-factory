"""한 번 돌기 끝까지: 스냅숏 모양(CONTRACT) · 바뀐 게 없으면 시트에 안 씀 · 잠금."""
import json
import os
import unittest
from unittest import mock

import helpers as H
from changeboard import config, filelock
from changeboard.runner import run_once

KEYS = {"link", "release", "key", "repo", "repoShort", "name", "title", "stage", "createdAt", "updatedAt", "request", "where", "pr",
        "docs", "videos", "archivedAt", "sources", "hold", "action", "archivePath", "returned", "reviewRequest",
        "planReview", "approvals",   # (v1.3)
        "rejections", "deploy",   # (v1.5 · v1.6 deploy)   # 약속 v1.2
        "research",   # (v1.8)
        "cleanup",    # (v1.8.1)
        "videoReq",   # (v1.10)
        "type", "typeFrom", "requester", "rework",   # (v1.13)
        "progress",   # (v1.26)
        "waits", "waitedBy",   # (v1.30)
        "preflight", "prior", "impactLevel", "prompts", "results", "news"}   # (v1.35) · (v1.36) · (v1.38) · (v1.39) · (2026-12-30) results


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.repo = H.make_repo(self.env.root, "board")
        H.write_change(self.repo, "onmain", "main 의 것")
        H.commit_all(self.repo)
        wt = os.path.join(self.env.root, "wt")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/x", wt)
        H.write_change(wt, "x", "작업 중인 것", request="메일 a@b.co 로")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.logs = []

    def tearDown(self):
        self.env.__exit__()

    def test_snapshot_and_sheet(self):
        res = run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW)
        with open(config.SNAPSHOT_FILE) as f:
            snap = json.load(f)
        self.assertEqual(snap["version"], 1)
        self.assertTrue(snap["generatedAt"].endswith("+09:00"))
        self.assertTrue(snap["host"])
        self.assertEqual([c["key"] for c in snap["changes"]], ["board/x", "board/onmain"])
        for c in snap["changes"]:
            self.assertEqual(set(c), KEYS)
            self.assertEqual(set(c["where"]), {"worktree", "branch", "dirty", "dirtyAll", "ahead"})
            self.assertEqual(set(c["docs"]), {"proposal", "design", "specs", "tasks", "record"})
        self.assertNotIn("a@b.co", json.dumps(snap, ensure_ascii=False))
        self.assertTrue(res["wroteSheet"])
        with open(config.SHEET_FILE) as f:
            self.assertEqual(json.load(f)["spreadsheetId"], "sid-1")
        n = len(self.client.calls)
        res2 = run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW + 60)
        self.assertFalse(res2["wroteSheet"])
        self.assertEqual(len(self.client.calls), n)               # 바뀐 게 없으면 시트를 건드리지 않음

    def test_constitution_failure_keeps_the_rest(self):
        with mock.patch("changeboard.runner.constitution.rows", side_effect=RuntimeError("깨짐")):
            res = run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW)
        self.assertTrue(res["wroteSheet"])
        with open(config.SNAPSHOT_FILE) as f:
            snap = json.load(f)
        self.assertEqual((len(snap["changes"]), "constitutions" in snap), (2, False))
        self.assertTrue([x for x in self.logs if "컨스티튜션 읽기 실패" in x])

    def test_journal_failure_keeps_the_rest(self):
        with mock.patch("changeboard.runner.journal.cycle", side_effect=RuntimeError("깨짐")):
            res = run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW)
        self.assertTrue(res["wroteSheet"])
        with open(config.SNAPSHOT_FILE) as f:
            self.assertEqual(len(json.load(f)["changes"]), 2)
        self.assertTrue([x for x in self.logs if "저널 소식 만들기 실패" in x])

    def test_sheet_failure_keeps_snapshot(self):
        class Broken(H.FakeSheets):
            def create(self, *a):
                raise RuntimeError("네트워크")
        res = run_once(self.repos, sheet_client=Broken(), log=self.logs.append, now=H.NOW)
        self.assertFalse(res["wroteSheet"])
        self.assertTrue(os.path.exists(config.SNAPSHOT_FILE))
        self.assertTrue(any("시트 쓰기 실패" in m for m in self.logs))

    def test_lock_skips_overlap(self):
        config.ensure_dirs()
        with filelock.held(config.LOCK_FILE, blocking=False):
            self.assertIsNone(run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW))
        self.assertTrue(any("건너뜀" in m for m in self.logs))


if __name__ == "__main__":
    unittest.main()
