"""(2026-12-18) 원래 깨진 검사 — 기준 가지(main)에서도 같은 이름으로 실패하는 검사는 이 PR 탓이 아니라 병합을 막지 않는다.

사용자 12-18 「병합은 진행 + 보안 change 따로」: web PR #266 · #267 의 Accept 가 Security Scan(IaC · SCA) 실패로 멈췄는데,
그 두 검사는 main 에서도 11-30 부터 똑같이 실패한다. 판단은 github.split_ci 하나 — 보드 단계(RemoteStore 목록)와
accept 상태 기계(actions._ci_preexisting)가 같이 쓴다. accept 흐름 시험은 test_events.AcceptPreexistingCiTest.
"""
import os
import unittest

import helpers as H
from changeboard import core, sheet
from changeboard.github import GitHub, RemoteStore, base_ci, ci_skip_note, split_ci

IAC = "IaC · Dockerfile / Kubernetes"
SCA = "SCA · npm dependencies"


def roll(nodes, state="FAILURE", more=False):
    return {"state": state, "contexts": {"pageInfo": {"hasNextPage": more}, "nodes": nodes}}


def hist(*commits):
    """기준 가지 최근 커밋들(새것부터) — 각 [검사…] 또는 None(검사 없음)."""
    return [{"oid": "b%d" % i, "statusCheckRollup": roll(c, state=None) if c is not None else None}
            for i, c in enumerate(commits)]


def run(name, conclusion="FAILURE", **kw):
    return H.check_run(name, conclusion, **kw)


class SplitTest(unittest.TestCase):
    def test_both_fail_is_skipped(self):
        pr = roll([run(IAC), run(SCA), run("build", "SUCCESS", workflow="CI")])
        sp = split_ci(pr, hist([run(IAC), run(SCA), run("build", "SUCCESS", workflow="CI")]))
        self.assertEqual(sp, {"state": "SUCCESS", "skipped": [IAC, SCA], "new": []})

    def test_pr_only_failure_blocks(self):
        sp = split_ci(roll([run(IAC)]), hist([run(IAC, "SUCCESS")]))
        self.assertEqual(sp, {"state": "FAILURE", "skipped": [], "new": [IAC]})

    def test_partial_overlap_blocks(self):
        """PR 이 둘 실패 · main 은 하나만 — 새 실패가 남으면 막는다(겹친 것은 skipped 로 알려 줌)."""
        sp = split_ci(roll([run(IAC), run(SCA)]), hist([run(IAC), run(SCA, "SUCCESS")]))
        self.assertEqual(sp, {"state": "FAILURE", "skipped": [IAC], "new": [SCA]})

    def test_required_check_never_skipped(self):
        sp = split_ci(roll([run(IAC, required=True), run(SCA)]), hist([run(IAC), run(SCA)]))
        self.assertEqual(sp, {"state": "FAILURE", "skipped": [SCA], "new": [IAC]})

    def test_same_job_name_other_workflow_is_other_check(self):
        sp = split_ci(roll([run("build", workflow="CI")]), hist([run("build", workflow="Docs")]))
        self.assertEqual(sp["state"], "FAILURE")
        self.assertEqual(sp["new"], ["build"])

    def test_pending_rest_waits(self):
        pr = roll([run(IAC), run("build", status="IN_PROGRESS", workflow="CI")])
        self.assertEqual(split_ci(pr, hist([run(IAC)]))["state"], "PENDING")

    def test_push_and_pull_request_runs_of_same_check(self):
        """PR head 에는 같은 검사가 push · pull_request 두 번 — 하나라도 실패면 실패, 둘 다 원래 깨진 것으로 뺀다."""
        pr = roll([run(IAC), run(IAC), run("Trivy", "SUCCESS", workflow=None)])
        self.assertEqual(split_ci(pr, hist([run(IAC)]))["state"], "SUCCESS")

    def test_status_context(self):
        ctx = lambda s: {"__typename": "StatusContext", "context": "ci/legacy", "state": s}
        self.assertEqual(split_ci(roll([ctx("ERROR")]), hist([ctx("FAILURE")]))["state"], "SUCCESS")
        self.assertEqual(split_ci(roll([ctx("FAILURE")]), hist([ctx("SUCCESS")]))["state"], "FAILURE")

    def test_base_unknown_is_none_or_new(self):
        pr = roll([run(IAC)])
        self.assertIsNone(split_ci(pr, None), "기준 가지 ref 를 못 읽음 → 모름")
        self.assertEqual(split_ci(pr, [])["state"], "FAILURE", "기준 가지 커밋 기록 없음")
        self.assertEqual(split_ci(pr, hist(None, [run("other", "FAILURE")]))["state"], "FAILURE", "그 검사 기록 없음")

    def test_pr_side_unknown_is_none(self):
        base = hist([run(IAC)])
        self.assertIsNone(split_ci(roll([run(IAC)], more=True), base), "100개 넘어 다 못 읽음")
        self.assertIsNone(split_ci(roll([run(IAC, "SUCCESS")]), base), "실패라는데 실패한 검사가 없음")
        self.assertIsNone(split_ci(roll([run(IAC)], state="SUCCESS"), base), "CI 실패가 아님")
        self.assertIsNone(split_ci(None, base))
        self.assertIsNone(split_ci(roll([{"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "FAILURE"}]), base))
        self.assertEqual(split_ci(roll([run(IAC, "ACTION_REQUIRED")]), base)["state"], "SUCCESS",
                         "PR 쪽은 통과가 아니면 실패로 본다(기준 가지도 실패면 뺌)")

    def test_base_latest_result_per_check(self):
        """기준 가지는 검사마다 결과가 난 가장 새 커밋 — 진행 중 · 취소 · 검사 없는 커밋은 건너뛰고 더 옛 커밋을 본다."""
        h = hist([run(IAC, status="IN_PROGRESS"), run(SCA, "CANCELLED")], None, [run(IAC), run(SCA, "SUCCESS")],
                 [run(SCA)])
        self.assertEqual(base_ci(h), {("Security Scan", IAC): "FAILURE", ("Security Scan", SCA): "SUCCESS"})
        fixed = hist([run(IAC, "SUCCESS")], [run(IAC)])
        self.assertEqual(split_ci(roll([run(IAC)]), fixed)["state"], "FAILURE", "main 은 이미 고쳤으면 PR 탓(main 을 합칠 차례)")
        self.assertEqual(base_ci(hist([run(IAC)], [run(IAC, "SUCCESS")]))[("Security Scan", IAC)], "FAILURE")
        both = hist([run(IAC, "SUCCESS"), run(IAC)])
        self.assertEqual(base_ci(both)[("Security Scan", IAC)], "FAILURE", "한 커밋에 같은 검사가 여럿이면 하나라도 실패면 실패")

    def test_base_truncated_commit_stops(self):
        h = [{"oid": "b0", "statusCheckRollup": roll([run(SCA, "SUCCESS")], state=None, more=True)}] + hist([run(IAC)])
        self.assertEqual(base_ci(h), {}, "다 못 읽은 커밋에서 멈춤 — 그 뒤는 모름")

    def test_note(self):
        self.assertEqual(ci_skip_note([IAC, SCA]),
                         "CI: main 에서도 실패하는 검사 2개(%s, %s)는 이 PR 탓이 아니라 건너뜀" % (IAC, SCA))
        self.assertEqual(ci_skip_note(["a", "b", "c", "d", "e"], "develop"),
                         "CI: develop 에서도 실패하는 검사 5개(a, b, c 외 2)는 이 PR 탓이 아니라 건너뜀")


class SheetCellTest(unittest.TestCase):
    def test_ci_cell(self):
        self.assertEqual(sheet.ci_text({"ci": "SUCCESS"}), "SUCCESS")
        self.assertEqual(sheet.ci_text({"ci": None}), "")
        self.assertEqual(sheet.ci_text(None), "")
        self.assertEqual(sheet.ci_text({"ci": "SUCCESS", "ciSkipped": [IAC, SCA], "ciBase": "main"}),
                         "SUCCESS · main 에서도 깨진 검사 2개 건너뜀")
        cell = sheet.ci_text({"ci": "PENDING", "ciSkipped": [IAC]})
        self.assertEqual(cell, "PENDING · main 에서도 깨진 검사 1개 건너뜀")
        self.assertNotRegex(cell.upper(), r"FAIL|ERROR|실패", "예전 대시보드는 칸 전체에서 실패 낱말을 먼저 찾는다")


class BoardStageTest(unittest.TestCase):
    """보드 단계도 accept 와 같은 기준 — 원래 깨진 검사만 실패한 PR 은 「병합 실패」가 아니라 「검수 대기」."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        root = self.env.root
        origin = os.path.join(root, "origin.git")
        H.git(root, "init", "-q", "--bare", origin)
        src = H.make_repo(root, "seed")
        H.write(os.path.join(src, "README.md"), "x\n")
        H.commit_all(src, "seed")
        H.git(src, "push", "-q", origin, "main")
        self.clone = os.path.join(root, "clone")
        H.git(root, "clone", "-q", origin, self.clone)
        self.fixture = {"repos": {"o/r": {
            "listing": {
                "defaultBranchRef": {"name": "main", "target": {"oid": "m1"}},
                "changes": {"entries": []}, "archive": {"entries": []},
                "open": {"nodes": [H.pr_node(7, "feat/sec", ci="FAILURE",
                                             paths=["openspec/changes/sec/proposal.md", "src/x.js"])]},
                "closed": {"nodes": []}, "merged": {"nodes": []},
            },
            "exprs": {"h7:openspec/changes/sec": "t-sec"},
            "trees": {"t-sec": H.tree_node({"proposal.md": "# 보안 아닌 PR\n"})},
            "checks": {"h7": [run(IAC), run(SCA), run("build", "SUCCESS", workflow="CI")]},
            "baseChecks": [[run(IAC), run(SCA), run("build", "SUCCESS", workflow="CI")]],
        }}}
        self.gh = H.FakeGh(root, self.fixture).__enter__()
        self.repos = [{"short": "r", "repo": "o/r", "paths": [self.clone]}]
        self.cache, self.logs = {}, []

    def tearDown(self):
        self.gh.__exit__()
        self.env.__exit__()

    def collect(self, now=H.NOW):
        store = RemoteStore(GitHub(), self.cache, self.logs.append)
        changes, _, _ = core.collect(self.repos, self.cache, store, now=now, log=self.logs.append)
        return {c["key"]: c for c in changes}["r/sec"]

    def set(self, **kw):
        self.fixture["repos"]["o/r"].update(kw)
        self.gh.set(self.fixture)

    def test_preexisting_only_is_review_stage(self):
        c = self.collect()
        self.assertEqual(c["stage"], "검수 대기")
        self.assertEqual((c["pr"]["ci"], c["pr"]["ciSkipped"], c["pr"]["ciBase"]), ("SUCCESS", [IAC, SCA], "main"))
        self.assertEqual(sheet.ci_text(c["pr"]), "SUCCESS · main 에서도 깨진 검사 2개 건너뜀")
        self.assertEqual(self.gh.calls().count("cifail"), 1)
        n = len(self.gh.calls())
        self.collect(now=H.NOW + 60)                                   # 5분 안 → 캐시(다시 묻지 않음)
        self.assertEqual(len(self.gh.calls()), n)
        self.assertEqual(self.collect(now=H.NOW + 60)["pr"]["ciSkipped"], [IAC, SCA])
        self.collect(now=H.NOW + 301)
        self.assertEqual(self.gh.calls()[n:], ["listing", "cifail"])

    def test_new_failure_stays_merge_fail(self):
        self.set(baseChecks=[[run(IAC), run(SCA, "SUCCESS")]])
        c = self.collect()
        self.assertEqual((c["stage"], c["pr"]["ci"]), ("병합 실패", "FAILURE"))
        self.assertNotIn("ciSkipped", c["pr"])
        self.assertEqual(sheet.ci_text(c["pr"]), "FAILURE")

    def test_base_unknown_stays_merge_fail(self):
        for kw in ({"baseChecks": None}, {"baseChecks": []}, {"ciFail": True}):
            self.cache.clear()
            self.set(**dict({"baseChecks": [[run(IAC), run(SCA)]], "ciFail": False}, **kw))
            c = self.collect()
            self.assertEqual((c["stage"], c["pr"]["ci"]), ("병합 실패", "FAILURE"), kw)
        self.assertTrue(any("기준 가지 CI 읽기 실패" in x for x in self.logs), self.logs)

    def test_no_query_without_ci_failure(self):
        lst = self.fixture["repos"]["o/r"]["listing"]["open"]["nodes"][0]
        lst["commits"]["nodes"][0]["commit"]["statusCheckRollup"] = {"state": "SUCCESS"}
        self.gh.set(self.fixture)
        self.assertEqual(self.collect()["stage"], "검수 대기")
        self.assertNotIn("cifail", self.gh.calls())


if __name__ == "__main__":
    unittest.main()
