"""(v1.7) 누적 승인 — 뒤 문서를 승인하면 그 앞의 아직 승인 안 된 문서(proposal → spec → design)도 같은 사람 · 같은 시각으로
함께 승인된다. 앞 문서마다 문서가 있고 그 역할이 있어야 한다(하나라도 아니면 아무것도 쓰지 않음). 거절은 그대로 차례대로.

임시 git 저장소(원격 없음) · 임시 상태 폴더로만 돈다.
"""
import os
import time
import unittest

import helpers as H
from changeboard import events, roles, textutil
from changeboard.core import decide_stage
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_CHANGES, TAB_EVENTS
from test_requests import PEOPLE, PLAN_LINE, ProcessorBase, docs, ev, proposal_with_plan

T0 = H.NOW
AT = "2026-12-07T09:30:00+09:00"
A = {"at": "2026-12-07T09:00:00+09:00", "group": "PO", "by": "하윤"}
# PEOPLE(하윤 po · 민서 uiux · arch architect) + 세 역할을 다 가진 지우 · UI/UX 와 아키텍트를 가진 서준
CUM = dict(PEOPLE, **{"all@example.invalid": {"name": "지우", "roles": ["po", "uiux", "architect"]},
                      "ua@example.invalid": {"name": "서준", "roles": ["uiux", "architect"]}})


class CumulativeTest(ProcessorBase):
    """board/p = 계획 검토 change(proposal 검토), board/q = 계획 검토가 아닌 change(proposal 검토)."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write(os.path.join(self.wt, "openspec/changes/p/proposal.md"), proposal_with_plan())
        H.write(os.path.join(self.wt, "openspec/changes/q/proposal.md"), proposal_with_plan("곧바로", plan=False))
        self.rec = os.path.normpath(os.path.join(self.wt, "openspec/changes/p/record.md"))
        self.changes = [{"key": "board/p", "stage": "proposal 검토", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "docs": docs(), "planReview": True, "approvals": {}},
                        {"key": "board/q", "stage": "proposal 검토", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "docs": docs(), "planReview": False, "approvals": {}}]
        self.gate = roles.Gate(CUM, set())

    def read(self, name="p"):
        path = os.path.join(self.wt, "openspec/changes", name, "record.md")
        if not os.path.isfile(path):
            return ""
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_design_approval_waits_for_prior_survey(self):
        """(v1.36) 「스펙 · 설계 먼저」 change 가 조사를 기다리는 동안(proposal 승인 · 접수)에는 spec · design 승인을 받지 않는다."""
        c = self.changes[0]
        c.update(stage="접수", approvals={"proposal": dict(A)}, prior={"hold": True})
        rows = [ev("approve", "board/p", "doc=spec", who="all@example.invalid", at=AT),
                ev("approve", "board/p", "doc=design", who="all@example.invalid", at=AT.replace("30:00", "31:00"))]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [events.NO_PRIOR] * 2)
        self.assertEqual(self.read(), "")
        c.update(stage="proposal 검토", approvals={})      # proposal 승인 전에 뒤 문서로 한꺼번에 승인하는 길도 막는다
        rows.append(ev("approve", "board/p", "doc=design", who="all@example.invalid", at=AT.replace("30:00", "33:00")))
        self.round(rows)
        self.assertEqual((rows[2][6], self.read(), c["approvals"]), (events.NO_PRIOR, "", {}))
        c.update(stage="spec 검토", approvals={"proposal": dict(A)}, prior={"hold": False})      # 조사가 끝나면 그대로 받는다
        rows.append(ev("approve", "board/p", "doc=spec", who="all@example.invalid", at=AT.replace("30:00", "32:00")))
        self.round(rows)
        self.assertTrue(rows[3][6].startswith("승인 — spec"), rows[3][6])

    def test_all_roles_design_approves_three(self):
        rows = [ev("approve", "board/p", "doc=design", who="all@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "승인 — design(아키텍트) · 앞 문서 proposal · spec 함께 · 계획 승인 끝 — 구현 시작")
        # 앞 문서부터 차례로 세 줄 — 시각 · 누가는 같음(받은 사건 줄의 시각 · 「역할」 탭 이름)
        self.assertEqual(self.read(), "## 승인\n\n- %s · proposal · PO · 지우\n- %s · spec · 비즈니스 · 지우\n"
                                      "- %s · design · 아키텍트 · 지우\n" % (AT, AT, AT))
        self.assertNotIn("@", self.read())
        self.assertIn("openspec/changes/p/record.md", H.git(self.wt, "status", "--porcelain", "-uall"))   # 커밋하지 않음
        lines = self.inbox()
        self.assertEqual([(x["kind"], x.get("doc")) for x in lines],
                         [("approve", "proposal"), ("approve", "spec"), ("approve", "design"), ("plan-approved", None)])
        self.assertEqual(lines[0], {"at": "2026-12-05T21:00:00+09:00", "kind": "approve", "key": "board/p", "status": "승인",
                                    "result": "승인 — proposal(PO)", "doc": "proposal", "role": "po", "group": "PO",
                                    "who": "all@example.invalid", "by": "지우", "path": self.rec, "worktree": self.wt,
                                    "with": "design"})
        self.assertEqual((lines[1]["result"], lines[1]["role"], lines[1]["with"]), ("승인 — spec(비즈니스)", "po", "design"))
        self.assertEqual((lines[2]["result"], lines[2]["role"]), ("승인 — design(아키텍트)", "architect"))
        self.assertNotIn("with", lines[2])
        self.assertEqual(lines[3]["result"], events.RESULT_PLAN_DONE)
        self.assertEqual(lines[3]["approvals"], {d: {"at": AT, "group": g, "by": "지우"}
                                                 for d, g in (("proposal", "PO"), ("spec", "비즈니스"), ("design", "아키텍트"))})
        self.assertEqual(self.changes[0]["stage"], "구현 중")
        # 다음 수집: 세 승인이 모였으니 계획 검토 끝(구현 중)
        f = {"has_worktree": True, "plan_marked": True, "approvals": textutil.parse_approvals(self.read())}
        self.assertEqual(decide_stage(f, T0)[0], "구현 중")
        # 같은 줄을 다시 보내면 이미 승인됨
        rows.append(ev("approve", "board/p", "doc=design", who="all@example.invalid", at="T2"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "이미 승인됨 — design(아키텍트)")
        self.assertEqual(self.read().count("· design ·"), 1)

    def test_spec_left_design_approves_two(self):
        H.write(self.rec, "## 승인\n\n- %s · proposal · PO · 하윤\n" % A["at"])
        self.changes[0].update(stage="spec 검토", approvals={"proposal": dict(A)})
        rows = [ev("approve", "board/p", "doc=design", who="ua@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "승인 — design(아키텍트) · 앞 문서 spec 함께 · 계획 승인 끝 — 구현 시작")
        self.assertEqual(self.read(), "## 승인\n\n- %s · proposal · PO · 하윤\n- %s · spec · 비즈니스 · 서준\n"
                                      "- %s · design · 아키텍트 · 서준\n" % (A["at"], AT, AT))
        lines = self.inbox()
        self.assertEqual([(x["kind"], x.get("doc"), x.get("role"), x.get("with")) for x in lines],
                         [("approve", "spec", "uiux", "design"), ("approve", "design", "architect", None),
                          ("plan-approved", None, None, None)])
        self.assertEqual(lines[2]["approvals"]["proposal"], A)

    def test_spec_approves_proposal_too(self):
        """뒤 문서가 design 이 아니어도 — spec 승인은 proposal 을 함께(계획 검토는 아직 design 을 기다림)."""
        rows = [ev("approve", "board/p", "doc=spec", who="po@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "승인 — spec(비즈니스) · 앞 문서 proposal 함께")
        self.assertEqual(set(textutil.parse_approvals(self.read())), {"proposal", "spec"})
        self.assertEqual([x["kind"] for x in self.inbox()], ["approve", "approve"])
        self.assertEqual(self.changes[0]["stage"], "proposal 검토")      # 회차 안에서는 단계를 다시 정하지 않음

    def test_missing_prev_role_refuses_and_writes_nothing(self):
        rows = [ev("approve", "board/p", "doc=design", who="arch@example.invalid"),
                ev("approve", "board/p", "doc=spec", who="ux@example.invalid", at="T2"),
                ev("approve", "board/p", "doc=design", who="ua@example.invalid", at="T3")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "거절: 앞 문서 proposal(PO) · spec(비즈니스) 승인이 먼저 — 그 역할이 없음",
            "거절: 앞 문서 proposal(PO) 승인이 먼저 — 그 역할이 없음",
            "거절: 앞 문서 proposal(PO) 승인이 먼저 — 그 역할이 없음"])    # spec 역할은 있어도 spec 줄도 쓰지 않음
        self.assertFalse(os.path.exists(self.rec))
        self.assertEqual(self.inbox(), [])
        self.assertEqual(self.changes[0]["approvals"], {})
        # 그 문서 자신의 역할이 없으면 예전대로(앞 문서보다 먼저 본다)
        rows.append(ev("approve", "board/p", "doc=design", who="po@example.invalid", at="T4"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[3][6], "거절: 역할 없음(architect)")

    def test_missing_prev_doc_refuses(self):
        self.changes[0]["docs"] = docs(specs=())
        rows = [ev("approve", "board/p", "doc=design", who="all@example.invalid"),
                ev("approve", "board/p", "doc=design", who="arch@example.invalid", at="T2")]   # 없는 문서를 역할보다 먼저 본다
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["실패: 아직 없는 문서 — spec", "실패: 아직 없는 문서 — spec"])
        self.assertFalse(os.path.exists(self.rec))
        self.assertEqual(self.inbox(), [])
        # proposal 은 그대로 승인할 수 있다
        rows.append(ev("approve", "board/p", "doc=proposal", who="all@example.invalid", at="T3"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[2][6], "승인 — proposal(PO)")

    def test_rejected_spec_is_released_by_design_approval(self):
        """spec 거절 뒤 작업자가 고치는 중 — design 을 승인하면 spec 도 함께 승인돼 거절이 풀린다."""
        H.write(self.rec, "## 승인\n\n- %s · proposal · PO · 하윤\n"
                          "- 2026-12-07T09:10:00+09:00 · spec · 거절 · 비즈니스 · 민서 · 까닭: 예외 흐름이 빠짐\n" % A["at"])
        rej = textutil.parse_rejections(self.read())
        self.assertEqual(set(rej), {"spec"})
        self.changes[0].update(stage="spec 검토", approvals={"proposal": dict(A)}, rejections=dict(rej))
        rows = [ev("approve", "board/p", "doc=design", who="all@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "승인 — design(아키텍트) · 앞 문서 spec 함께 · 계획 승인 끝 — 구현 시작")
        self.assertEqual(textutil.parse_rejections(self.read()), {})
        self.assertEqual(self.changes[0]["rejections"], {})
        self.assertEqual(len(textutil.parse_decisions(self.read())["rejects"]["spec"]), 1)   # 거절 줄은 기록으로 남는다
        f = {"has_worktree": True, "plan_marked": True, "approvals": textutil.parse_approvals(self.read()),
             "rejections": textutil.parse_rejections(self.read())}
        self.assertEqual(decide_stage(f, T0)[0], "구현 중")

    def test_non_plan_spec_with_proposal_starts_impl(self):
        rows = [ev("approve", "board/q", "doc=spec", who="all@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "승인 — spec(비즈니스) · 앞 문서 proposal 함께 · 구현 시작")
        self.assertEqual(self.changes[1]["stage"], "구현 중")
        lines = self.inbox()
        self.assertEqual([(x["kind"], x.get("doc")) for x in lines], [("approve", "proposal"), ("approve", "spec"), ("plan-approved", None)])
        self.assertEqual((lines[2]["status"], lines[2]["result"]), ("구현 시작", events.RESULT_IMPL_START))
        self.assertEqual(set(lines[2]["approvals"]), {"proposal", "spec"})
        # 이미 구현 중(proposal 승인 있음)이면 앞 문서가 없으니 예전 그대로
        rows.append(ev("approve", "board/q", "doc=design", who="arch@example.invalid", at="T2"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "승인 — design(아키텍트)")

    def test_reject_stays_one_at_a_time(self):
        rows = [ev("reject", "board/p", "doc=design\n그림이 없음", who="all@example.invalid"),
                ev("reject", "board/p", "doc=spec\n시나리오가 없음", who="all@example.invalid", at="T2")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 아직 차례가 아님 — proposal 승인 뒤", "거절: 아직 차례가 아님 — proposal 승인 뒤"])
        self.assertEqual(self.read(), "")

    def test_dry_run_changes_nothing(self):
        from changeboard.sheet import save_json
        from changeboard import config
        save_json(config.SNAPSHOT_FILE, {"generatedAt": "x", "changes": self.changes})
        out = []
        events.dry_run(self.repos, simulate=("approve", "board/p", "doc=design"), out=out.append, now=T0)
        text = "\n".join(out)
        self.assertIn("승인 — design(아키텍트) · 앞 문서 proposal · spec 함께 · 계획 승인 끝 — 구현 시작", text)
        self.assertIn("· proposal · PO · ", text)
        self.assertIn("inbox approve 3줄 · 계획 승인 끝 → inbox plan-approved", text)
        self.assertEqual(self.read(), "")
        self.assertFalse(os.path.exists(config.inbox_file()))


class CumulativeRoundTripTest(ProcessorBase):
    """run_once 끝까지: 계획 검토 change(「proposal 검토」) → design 승인 한 번 → 「승인」 칸 세 줄 → 「구현 중」."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write_change(self.wt, "p", "계획 먼저 볼 것")
        prop = os.path.join(self.wt, "openspec/changes/p/proposal.md")
        with open(prop, encoding="utf-8") as f:
            body = f.read()
        with open(prop, "w", encoding="utf-8") as f:
            f.write(body.replace("받은 곳: 채팅\n", "받은 곳: 대시보드 · po\n" + PLAN_LINE + "\n"))
        H.write(os.path.join(self.wt, "openspec/changes/p/design.md"), "# 설계\n")
        self.repos = self.repos[:1]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()

    def tearDown(self):
        self.gh.__exit__()
        super().tearDown()

    def row(self):
        rows = dict((r[0], dict(zip(HEADERS[TAB_CHANGES], r))) for r in self.client.grid(TAB_CHANGES)[1:])
        return rows["board/p"]

    def test_round_trip(self):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(self.row()["단계"], "proposal 검토")
        at = time.strftime("%Y-%m-%dT%H:%M:%S+09:00", time.localtime(time.time() - 3600))
        self.client.append_event(at, "arch@example.invalid", "board/p", "approve", "doc=design")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        self.assertEqual([x[6] for x in self.client.grid(TAB_EVENTS)[1:]],
                         ["승인 — design(아키텍트) · 앞 문서 proposal · spec 함께 · 계획 승인 끝 — 구현 시작"])
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 120)
        self.assertEqual(self.row()["승인"], "proposal · %s · PO · arch\nspec · %s · 비즈니스 · arch\ndesign · %s · 아키텍트 · arch"
                         % (at, at, at))
        self.assertEqual(self.row()["단계"], "구현 중")


if __name__ == "__main__":
    unittest.main()
