"""(v1.5) 문서 거절(reject) · 순서대로 거절 · 계획 검토가 아닌 change 의 proposal 승인 → 구현 중 · 거절 줄 읽기.
(v1.7) 승인은 누적(뒤 문서를 승인하면 앞 문서도 함께 — 자세한 것은 test_cumulative.py), 거절은 차례대로 그대로.

임시 git 저장소(원격 없음 · PR 저장소는 FakeGh) · 임시 상태 폴더로만 돈다.
"""
import os
import time
import unittest

import helpers as H
from changeboard import events, roles, textutil
from changeboard.core import decide_stage
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_CHANGES, TAB_EVENTS
from test_events import PrBase
from test_requests import PEOPLE, PLAN_LINE, ProcessorBase, docs, ev, proposal_with_plan

T0 = H.NOW
A = {"at": "2026-12-06T10:00:00+09:00", "group": "PO", "by": "하윤"}


class TextTest(unittest.TestCase):
    def test_reject_line_and_reason(self):
        line = textutil.reject_line("t1", "spec", "비즈니스", " 민 · 서 ", "예외 흐름이 빠짐\n\n  둘째   줄 ")
        self.assertEqual(line, "- t1 · spec · 거절 · 비즈니스 · 민 서 · 까닭: 예외 흐름이 빠짐 / 둘째 줄")
        self.assertEqual(len(textutil.reason_line("가" * 400)), textutil.REASON_MAX)
        self.assertNotIn("@", textutil.reason_line("po@example.invalid 에게 물어봄"))      # 가림(mask)

    def test_parse_decisions(self):
        rec = ("# 기록\n\n## 승인\n\n"
               "- t1 · proposal · PO · 하윤\n"
               "- t2 · spec · 거절 · 비즈니스 · 민서 · 까닭: 예외 흐름 · 오류 표시가 빠짐\n"
               "- t3 · spec · 거절 · 비즈니스 · 민서 · 까닭: 아직 빠짐\n"
               "- t4 · design · 거절 · 아키텍트 · arch · 까닭: 그림 없음\n"
               "- t5 · design · 아키텍트 · arch\n"
               "- t6 · tasks · 거절 · PO · x · 까닭: 약속에 없는 문서\n"
               "- t7 · spec · 거절 · 비즈니스 · 민서\n"                  # 까닭이 없으면 거절 줄이 아님
               "\n## 피드백\n\n- t9 · spec · 거절 · 비즈니스 · 민서 · 까닭: 다른 절\n")
        d = textutil.parse_decisions(rec)
        self.assertEqual(set(d["approvals"]), {"proposal", "design"})
        self.assertEqual([r["reason"] for r in d["rejects"]["spec"]], ["예외 흐름 · 오류 표시가 빠짐", "아직 빠짐"])
        # 걸려 있는 거절 = 승인 안 된 문서의 마지막 거절(design 은 다시 승인돼 풀림)
        self.assertEqual(textutil.parse_rejections(rec),
                         {"spec": {"at": "t3", "group": "비즈니스", "by": "민서", "reason": "아직 빠짐"}})
        # v1.3 승인 읽기는 거절 줄을 승인으로 읽지 않는다
        self.assertEqual(set(textutil.parse_approvals(rec)), {"proposal", "design"})
        self.assertEqual(textutil.turn_of({}), "proposal")
        self.assertEqual(textutil.turn_of({"proposal": A}), "spec")
        self.assertEqual(textutil.turn_of({"proposal": A, "spec": A, "design": A}), None)

    def test_proposal_written_and_record_impl(self):
        head = "# 제목\n\n## 요청\n\n> 요청 글\n\n- 받은 때: t · 받은 곳: 채팅\n\n"
        self.assertFalse(textutil.proposal_written(None))
        self.assertFalse(textutil.proposal_written(head))
        self.assertFalse(textutil.proposal_written(head + "## Why\n\n(계획 단계에서 씀)\n\n## What Changes\n\n(계획 단계에서 씀)\n"))
        self.assertFalse(textutil.proposal_written(head + "## 해석한 의도\n\n(오케스트레이터가 채운다 — x)\n"))
        self.assertTrue(textutil.proposal_written(head + "## Why\n\n화면이 단계를 말하지 않는다.\n"))
        self.assertFalse(textutil.record_has_impl(None))
        self.assertFalse(textutil.record_has_impl("# 기록\n\n## 승인\n\n- t · proposal · PO · x\n\n## 피드백\n\n- 글\n"))
        self.assertFalse(textutil.record_has_impl("# 기록\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-06 10:00\n"))
        self.assertTrue(textutil.record_has_impl("# 기록\n\n## 구현\n\n- 수집기 고침\n"))


class RejectTest(ProcessorBase):
    """원격 없는 저장소: board/p = 계획 검토 change, board/q = 계획 검토가 아닌 change."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write(os.path.join(self.wt, "openspec/changes/p/proposal.md"), proposal_with_plan())
        H.write(os.path.join(self.wt, "openspec/changes/q/proposal.md"), proposal_with_plan("곧바로", plan=False))
        self.changes = [{"key": "board/p", "stage": "proposal 검토", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "docs": docs(), "planReview": True, "approvals": {}},
                        {"key": "board/q", "stage": "proposal 검토", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "docs": docs(), "planReview": False, "approvals": {}}]
        self.gate = roles.Gate(PEOPLE, set())

    def read(self, name="p"):
        path = os.path.join(self.wt, "openspec/changes", name, "record.md")
        if not os.path.isfile(path):
            return ""
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_reason_is_required(self):
        rows = [ev("reject", "board/p", "doc=proposal"), ev("reject", "board/p", "doc=proposal\n   \n", at="T2"),
                ev("reject", "board/p", "", at="T3"), ev("reject", "board/p", "doc=tasks\n까닭", at="T4")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [events.NO_REASON, events.NO_REASON,
                                                "실패: 문서 낱말이 없음(doc=proposal · spec · design)",
                                                "실패: 문서 낱말이 없음(doc=proposal · spec · design)"])
        self.assertEqual(self.read(), "")
        self.assertEqual(self.inbox(), [])
        self.assertEqual(self.changes[0]["stage"], "proposal 검토")

    def test_order_is_enforced(self):
        """(v1.7) 승인은 누적 — 앞 문서의 역할이 없는 사람은 뒤 문서를 승인하지 못한다(차례 대신 역할로 거절).
        거절은 v1.5 그대로 차례인 문서만."""
        rows = [ev("approve", "board/p", "doc=spec", who="ux@example.invalid"),
                ev("reject", "board/p", "doc=design\n그림이 없음", who="arch@example.invalid", at="T2"),
                ev("approve", "board/p", "doc=proposal", at="T3"),
                ev("approve", "board/p", "doc=design", who="arch@example.invalid", at="T4"),
                ev("reject", "board/p", "doc=proposal\n늦은 거절", at="T5")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "거절: 앞 문서 proposal(PO) 승인이 먼저 — 그 역할이 없음", "거절: 아직 차례가 아님 — proposal 승인 뒤",
            "승인 — proposal(PO)", "거절: 앞 문서 spec(비즈니스) 승인이 먼저 — 그 역할이 없음", "거절: 이미 승인됨 — proposal(PO)"])
        self.assertEqual(set(textutil.parse_decisions(self.read())["approvals"]), {"proposal"})
        self.assertEqual(textutil.parse_decisions(self.read())["rejects"], {})

    def test_role_is_checked_like_approve(self):
        self.changes[0]["approvals"] = {"proposal": A}
        rows = [ev("reject", "board/p", "doc=proposal\n까닭", who="ux@example.invalid"),
                ev("reject", "board/p", "doc=spec\n까닭", who="arch@example.invalid", at="T2"),
                ev("reject", "board/p", "doc=design\n까닭", who="po@example.invalid", at="T3")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 역할 없음(po)", "거절: 역할 없음(po 또는 uiux)",
                                                "거절: 역할 없음(architect)"])
        self.assertEqual(self.read(), "")

    def test_spec_reject_returns_to_worker_then_reapprove(self):
        rows = [ev("approve", "board/p", "doc=proposal", at="2026-12-06T10:01:00+09:00"),
                ev("reject", "board/p", "doc=spec\n예외 흐름이 빠졌어요.\n오류 표시도", who="ux@example.invalid",
                   at="2026-12-06T10:02:00+09:00")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["승인 — proposal(PO)", "거절 — spec(비즈니스) · 작업자에게 되돌림"])
        self.assertIn("- 2026-12-06T10:02:00+09:00 · spec · 거절 · 비즈니스 · 민서 · 까닭: 예외 흐름이 빠졌어요. / 오류 표시도\n",
                      self.read())
        self.assertNotIn("@", self.read())
        self.assertIn("openspec/changes/p/record.md", H.git(self.wt, "status", "--porcelain", "-uall"))   # 커밋하지 않음
        line = self.inbox()[-1]
        self.assertEqual(line, {"at": "2026-12-05T21:00:00+09:00", "kind": "reject", "key": "board/p", "status": "되돌림",
                                "result": "거절 — spec(비즈니스) · 작업자에게 되돌림", "doc": "spec", "role": "uiux",
                                "group": "비즈니스", "who": "ux@example.invalid", "by": "민서",
                                "text": "예외 흐름이 빠졌어요.\n오류 표시도",
                                "path": os.path.normpath(os.path.join(self.wt, "openspec/changes/p/record.md")), "worktree": self.wt})
        self.assertEqual(textutil.parse_rejections(self.read())["spec"]["reason"], "예외 흐름이 빠졌어요. / 오류 표시도")
        self.assertEqual(self.changes[0]["stage"], "proposal 검토")      # 회차 안에서는 단계를 다시 정하지 않음(다음 수집)
        # 수집기 단계: 거절된 문서의 차례(spec 검토) — 버림이 아님
        f = {"has_worktree": True, "plan_marked": True, "approvals": textutil.parse_approvals(self.read()),
             "rejections": textutil.parse_rejections(self.read())}
        self.assertEqual(decide_stage(f, T0)[0], "spec 검토")
        # 고친 뒤 다시 승인 → 거절이 풀림
        rows.append(ev("approve", "board/p", "doc=spec", who="ux@example.invalid", at="2026-12-06T11:00:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[2][6], "승인 — spec(비즈니스)")
        self.assertEqual(textutil.parse_rejections(self.read()), {})
        self.assertEqual(self.changes[0].get("rejections"), {})

    def test_proposal_reject_without_pr_is_drop(self):
        rows = [ev("reject", "board/p", "doc=proposal\n이번 분기 범위 밖", at="2026-12-06T10:05:00+09:00")]
        self.round(rows)
        # (v1.8.1) board/q 가 같은 작업 트리를 써서 지우지 않음(다른 change 가 쓰는 가지)
        self.assertEqual(rows[0][6], "거절 — proposal(PO) · 버림 — 닫을 PR 없음 · 지우지 못함(다른 change 가 씀(board/q))")
        self.assertEqual(self.changes[0]["stage"], "버림")
        self.assertIn("· proposal · 거절 · PO · 하윤 · 까닭: 이번 분기 범위 밖\n", self.read())
        line = self.inbox()[-1]
        self.assertEqual((line["kind"], line["status"], line["doc"], line["text"]), ("reject", "버림", "proposal", "이번 분기 범위 밖"))
        # 다음 수집: record.md 의 거절 줄로 「버림」(PR 이 없어도)
        f = {"has_worktree": True, "plan_marked": True, "impl_started": True,
             "rejections": textutil.parse_rejections(self.read())}
        self.assertEqual(decide_stage(f, time.time())[0], "버림")
        # 버린 change 에는 승인 · 거절을 받지 않음
        rows += [ev("approve", "board/p", "doc=proposal", at="T2"), ev("reject", "board/p", "doc=proposal\n다시", at="T3")]
        self.round(rows, T0 + 60)
        self.assertEqual([r[6] for r in rows[1:]], ["거절: 이미 끝난 change(버림)", "거절: 이미 끝난 change(버림)"])

    def test_end_stages_refuse(self):
        self.changes[0]["stage"] = "종료"
        self.changes[1].update(stage="스펙 반영 대기", approvals={})
        rows = [ev("approve", "board/p", "doc=proposal"), ev("reject", "board/p", "doc=proposal\n까닭", at="T2"),
                ev("reject", "board/q", "doc=proposal\n까닭", at="T3"), ev("approve", "board/q", "doc=proposal", at="T4")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 이미 끝난 change(종료)", "거절: 이미 끝난 change(종료)",
                                                "거절: 이 단계에서는 거절하지 않음(스펙 반영 대기)", "승인 — proposal(PO)"])

    def test_non_plan_proposal_approval_starts_impl(self):
        rows = [ev("approve", "board/q", "doc=proposal", at="2026-12-06T10:01:00+09:00")]
        self.round(rows)
        self.assertEqual(rows[0][6], "승인 — proposal(PO) · 구현 시작")
        self.assertEqual(self.changes[1]["stage"], "구현 중")
        lines = self.inbox()
        self.assertEqual([x["kind"] for x in lines], ["approve", "plan-approved"])
        self.assertEqual((lines[1]["status"], lines[1]["result"]), ("구현 시작", events.RESULT_IMPL_START))
        self.assertEqual(lines[1]["approvals"], {"proposal": {"at": "2026-12-06T10:01:00+09:00", "group": "PO", "by": "하윤"}})
        # 이미 구현 중(옛 change)이면 승인만 받아 적는다 — 다시 「구현 시작」을 알리지 않음
        self.changes[1].update(stage="구현 중", approvals={})
        os.remove(os.path.join(self.wt, "openspec/changes/q/record.md"))
        rows.append(ev("approve", "board/q", "doc=proposal", at="T2"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "승인 — proposal(PO)")
        self.assertEqual([x["kind"] for x in self.inbox()][2:], ["approve"])

    def test_spec_reject_closes_accept_in_same_round(self):
        """계획 검토가 아닌 change 가 검수 대기일 때 spec 거절 → 구현 중(같은 회차의 Accept 도 거절)."""
        self.changes[1].update(stage="검수 대기", approvals={"proposal": A})
        rows = [ev("reject", "board/q", "doc=spec\n화면 시나리오가 없음"), ev("accept", "board/q", at="T2")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절 — spec(비즈니스) · 작업자에게 되돌림",
                                                "거절: 아직 검수 대기가 아님(구현 중)"])
        f = {"has_worktree": True, "review_requested": True, "approvals": {"proposal": A},
             "rejections": textutil.parse_rejections(self.read("q"))}
        self.assertEqual(decide_stage(f, T0)[0], "구현 중")

    def test_dry_run_changes_nothing(self):
        from changeboard.sheet import save_json
        from changeboard import config
        self.changes[0]["approvals"] = {"proposal": A}
        save_json(config.SNAPSHOT_FILE, {"generatedAt": "x", "changes": self.changes})
        out = []
        events.dry_run(self.repos, simulate=("reject", "board/p", "doc=spec\n예외 흐름"), out=out.append, now=T0)
        text = "\n".join(out)
        self.assertIn("거절 — spec(비즈니스) · 작업자에게 되돌림", text)
        self.assertIn("· spec · 거절 · 비즈니스 · ", text)
        self.assertEqual(self.read(), "")
        self.assertFalse(os.path.exists(config.inbox_file()))


class RejectPrTest(PrBase):
    """PR 이 있는 저장소: proposal 거절 = 버림 길 그대로(PR 닫기 → (v1.8.1) 보관본 · 작업 트리 · 가지 · 원격 가지 지움)."""

    def test_proposal_reject_closes_pr(self):
        self.make_branch()
        self.changes[0].update(stage="proposal 검토", docs=docs(), planReview=True, approvals={})
        rows = [ev_pr("reject", "r/x", "doc=proposal\n요청과 다른 범위")]
        self.round(rows, T0)
        self.assertEqual(rows[0][6], "거절 — proposal(PO) · 버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일")
        self.assertIn("pr close 5 -R o/r", self.gh.calls())
        self.assertFalse(os.path.isdir(self.wt))
        from changeboard import discard
        item = discard.load_json(discard.dropped_file(), {})["items"]["r/x"]
        self.assertEqual((item["kind"], item["state"], item["reason"]), ("reject", "removed", "요청과 다른 범위"))
        # 거절 줄(커밋 안 함)은 보관본 패치에 남는다
        with open(os.path.join(item["backup"], "changes.patch"), encoding="utf-8") as f:
            self.assertIn("· proposal · 거절 · PO · ", f.read())
        self.assertEqual(self.inbox()[-1]["kind"], "reject")

    def test_proposal_reject_stops_running_accept(self):
        self.make_branch()
        rows = [ev_pr("accept", "r/x")]
        self.round(rows, T0)
        self.changes[0].update(stage="구현 중", docs=docs(), approvals={})
        rows.append(ev_pr("reject", "r/x", "doc=proposal\n멈춤", at="2026-12-05T21:01:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(self.action("r/x")["result"], "실패: 버림으로 멈춤")
        self.assertEqual(rows[1][6], "거절 — proposal(PO) · 버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일")


def ev_pr(kind, key, text="", at="2026-12-05T21:00:00+09:00"):
    return [at, "po@example.invalid", key, kind, text, "", ""]


class RejectRoundTripTest(ProcessorBase):
    """run_once 끝까지: 계획 검토 change → proposal 승인 → spec 거절(까닭) → 「spec 검토」 · 「거절」 칸 → spec 고침(fixedAt) →
    다시 승인 → design 승인 → 「구현 중」."""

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
        self.spec = os.path.join(self.wt, "openspec/changes/p/specs/cap-a/spec.md")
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
        self.assertTrue(os.path.isfile(self.spec), "helpers.write_change 가 spec 을 만든다고 봄")
        old = time.time() - 3 * 86400
        os.utime(self.spec, (old, old))
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(self.row()["단계"], "proposal 검토")
        self.assertEqual(self.row()["거절"], "")
        reject_at = time.strftime("%Y-%m-%dT%H:%M:%S+09:00", time.localtime(time.time() - 86400))
        self.client.append_event(reject_at, "po@example.invalid", "board/p", "approve", "doc=proposal")
        self.client.append_event(reject_at, "ux@example.invalid", "board/p", "reject", "doc=spec\n예외 흐름이 빠짐")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        self.assertEqual([x[6] for x in self.client.grid(TAB_EVENTS)[1:]],
                         ["승인 — proposal(PO)", "거절 — spec(비즈니스) · 작업자에게 되돌림"])
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 120)
        self.assertEqual(self.row()["단계"], "spec 검토")
        self.assertEqual(self.row()["거절"], "spec · %s · 비즈니스 · ux · 까닭: 예외 흐름이 빠짐" % reject_at)
        # 작업자가 spec 을 고침(거절보다 늦은 수정) → 「고침」
        H.write(self.spec, "# 고친 spec\n")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 180)
        self.assertRegex(self.row()["거절"], r"^spec · .* · 비즈니스 · ux · 고침 \S+ · 까닭: 예외 흐름이 빠짐$")
        self.assertEqual(self.row()["단계"], "spec 검토")
        self.client.append_event("2026-12-06T12:00:00+09:00", "ux@example.invalid", "board/p", "approve", "doc=spec")
        self.client.append_event("2026-12-06T12:01:00+09:00", "arch@example.invalid", "board/p", "approve", "doc=design")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 240)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 300)
        self.assertEqual(self.row()["단계"], "구현 중")
        self.assertEqual(self.row()["거절"], "")


if __name__ == "__main__":
    unittest.main()
