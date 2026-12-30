"""단계 계산 — CONTRACT.md 「단계」 v1.1 순서(「작업 중」 → v1.5 「구현 중」) · v1.5 문서 검토 · 거절 · 이주."""
import unittest

from helpers import NOW, days_ago, iso_ago
from changeboard.core import decide_stage

OPEN = {"state": "OPEN", "draft": False, "mergeable": "MERGEABLE", "ci": "SUCCESS"}


def st(**f):
    return decide_stage(f, NOW)


class StageTest(unittest.TestCase):
    def test_worktree_only(self):
        self.assertEqual(st(has_worktree=True)[0], "구현 중")
        # (v1.3) record.md 가 있다는 것만으로는 「검수 대기」가 아니다 — 검수 요청 줄이 있어야
        self.assertEqual(st(has_worktree=True, has_record=True)[0], "구현 중")
        self.assertEqual(st(has_worktree=True, has_record=True, review_requested=True)[0], "검수 대기")
        # (v1.5) 계획 검토 change 는 검수 요청 줄이 있어도 승인 안 된 첫 문서의 검토 단계
        self.assertEqual(st(has_worktree=True, review_requested=True, plan_marked=True)[0], "proposal 검토")

    def test_open_pr(self):
        self.assertEqual(st(open_pr=OPEN)[0], "검수 대기")
        self.assertEqual(st(open_pr=dict(OPEN, draft=True))[0], "구현 중")
        self.assertEqual(st(open_pr=dict(OPEN, mergeable="CONFLICTING"))[0], "병합 실패")
        self.assertEqual(st(open_pr=dict(OPEN, ci="FAILURE"))[0], "병합 실패")
        self.assertEqual(st(open_pr=dict(OPEN, ci="PENDING"))[0], "검수 대기")

    def test_open_pr_beats_worktree_and_record(self):
        self.assertEqual(st(open_pr=dict(OPEN, draft=True), has_worktree=True, has_record=True)[0], "구현 중")
        # (v1.3) PR 이 있으면 검수 요청 줄과 상관없이 PR 로 본다
        self.assertEqual(st(open_pr=dict(OPEN, draft=True), has_worktree=True, review_requested=True)[0], "구현 중")

    def test_archive_only_pr_on_main(self):
        self.assertEqual(st(open_pr=OPEN, open_pr_archive_only=True, in_main=True)[0], "스펙 반영 대기")
        # main 에 없으면(같은 PR 안에서 archive) 보통 PR 처럼
        self.assertEqual(st(open_pr=OPEN, open_pr_archive_only=True, in_main=False)[0], "검수 대기")

    def test_main(self):
        self.assertEqual(st(in_main=True, main_pr={"state": "MERGED"})[0], "스펙 반영 대기")
        self.assertEqual(st(in_main=True, has_record=True)[0], "스펙 반영 대기")          # (v1.3) 검수 요청 줄 없음
        self.assertEqual(st(in_main=True, has_record=True, review_requested=True)[0], "검수 대기")
        self.assertEqual(st(in_main=True)[0], "스펙 반영 대기")
        self.assertEqual(st(in_main=True, main_pr={"state": "MERGED"}, review_requested=True)[0], "스펙 반영 대기")

    def test_archived(self):
        stage, at, vis = st(archived=days_ago(3), in_main=False)
        self.assertEqual((stage, at, vis), ("종료", days_ago(3), True))
        self.assertFalse(st(archived=days_ago(31))[2])          # 30일 지나면 빠짐
        self.assertEqual(st(archived=days_ago(3), open_pr=OPEN)[0], "검수 대기")   # 열린 PR 이 이김
        # 같은 이름의 새 change(created 가 archive 날짜보다 늦음)
        self.assertEqual(st(archived=days_ago(40), created=days_ago(2), has_worktree=True)[0], "구현 중")

    def test_closed(self):
        closed = {"state": "CLOSED", "closedAt": iso_ago(2)}
        stage, _, vis = st(closed_pr=closed, has_worktree=True, wt_latest=NOW - 5 * 86400)
        self.assertEqual((stage, vis), ("버림", True))
        # 닫힌 뒤 작업 트리에서 더 고침 → 구현 중
        self.assertEqual(st(closed_pr=closed, has_worktree=True, wt_latest=NOW - 3600)[0], "구현 중")
        self.assertFalse(st(closed_pr={"state": "CLOSED", "closedAt": iso_ago(40)})[2])

    def test_merged_nowhere(self):
        stage, at, vis = st(merged_pr={"state": "MERGED", "mergedAt": iso_ago(2)}, has_worktree=True)
        self.assertEqual((stage, at, vis), ("종료", None, True))
        self.assertFalse(st(merged_pr={"state": "MERGED", "mergedAt": iso_ago(45)}, has_worktree=True)[2])


class ReviewStageTest(unittest.TestCase):
    """(v1.5) 접수 → proposal · spec · design 검토 → 구현 중 · 거절 · 기존 change 이주."""
    A = {"at": "2026-12-06 20:30", "group": "PO", "by": "가"}

    def appr(self, *docs):
        return {d: dict(self.A) for d in docs}

    def test_fresh_change_waits_for_proposal(self):
        # 흔적 없음: 요청뿐 → 접수, proposal 을 씀 → proposal 검토
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=False)[0], "접수")
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=True)[0], "proposal 검토")
        # proposal 승인 → (계획 검토가 아니면) 곧바로 구현 중
        self.assertEqual(st(has_worktree=True, impl_started=False, approvals=self.appr("proposal"))[0], "구현 중")

    def test_migration_keeps_started_changes_in_impl(self):
        # 승인 기록이 없는 기존 change: 구현 흔적이 있으면 구현 중(접수로 몰지 않음)
        self.assertEqual(st(has_worktree=True, impl_started=True, proposal_written=False)[0], "구현 중")
        self.assertEqual(st(has_worktree=True)[0], "구현 중")             # 흔적을 모르는 옛 호출도 구현 중
        # 흔적이 있어도 검수 요청 · PR 판단은 그대로
        self.assertEqual(st(has_worktree=True, impl_started=True, review_requested=True)[0], "검수 대기")
        self.assertEqual(st(open_pr=OPEN, impl_started=True)[0], "검수 대기")

    def test_plan_review_walks_documents_in_order(self):
        base = dict(has_worktree=True, plan_marked=True, impl_started=True)
        self.assertEqual(st(**base, proposal_written=False)[0], "접수")
        self.assertEqual(st(**base)[0], "proposal 검토")
        self.assertEqual(st(**base, approvals=self.appr("proposal"))[0], "spec 검토")
        self.assertEqual(st(**base, approvals=self.appr("proposal", "spec"))[0], "design 검토")
        self.assertEqual(st(**base, approvals=self.appr("proposal", "spec", "design"))[0], "구현 중")
        # 차례를 어겨 들어온 승인(옛 기록)이 있어도 앞 문서부터
        self.assertEqual(st(**base, approvals=self.appr("design"))[0], "proposal 검토")
        self.assertEqual(st(**base, approvals=self.appr("proposal", "design"))[0], "spec 검토")
        # 열린 PR · 검수 요청 줄이 있어도 문서 차례가 먼저
        self.assertEqual(st(open_pr=OPEN, plan_marked=True, approvals=self.appr("proposal"))[0], "spec 검토")
        self.assertEqual(st(**base, review_requested=True, approvals=self.appr("proposal"))[0], "spec 검토")
        # 다 승인되면 v1.1 순서 그대로
        self.assertEqual(st(**base, review_requested=True, approvals=self.appr("proposal", "spec", "design"))[0], "검수 대기")

    def test_ended_and_blocked_stages_stay(self):
        for f in ({"plan_marked": True}, {"impl_started": False}):
            self.assertEqual(st(open_pr=dict(OPEN, mergeable="CONFLICTING"), **f)[0], "병합 실패")
            self.assertEqual(st(in_main=True, main_pr={"state": "MERGED"}, **f)[0], "스펙 반영 대기")
            self.assertEqual(st(archived=days_ago(2), **f)[0], "종료")
            closed = {"state": "CLOSED", "closedAt": iso_ago(2)}
            self.assertEqual(st(closed_pr=closed, **f)[0], "버림")

    def test_proposal_rejected_is_dropped(self):
        rej = {"proposal": {"at": iso_ago(2), "group": "PO", "by": "가", "reason": "범위가 넓음"}}
        stage, at, vis = st(has_worktree=True, plan_marked=True, rejections=rej)
        self.assertEqual((stage, at, vis), ("버림", None, True))
        self.assertEqual(st(open_pr=OPEN, rejections=rej)[0], "버림")          # 닫히기 전 PR 이 남아 있어도
        old = {"proposal": dict(rej["proposal"], at=iso_ago(40))}
        self.assertFalse(st(has_worktree=True, rejections=old)[2])             # 거절한 지 30일 지나면 빠짐
        # 끝난 change 는 그대로(거절 뒤 되살려 병합한 경우)
        self.assertEqual(st(archived=days_ago(1), rejections=rej)[0], "종료")

    def test_spec_rejection_returns_to_worker(self):
        rej = {"spec": {"at": iso_ago(1), "group": "비즈니스", "by": "나", "reason": "예외 흐름이 빠짐"}}
        # 계획 검토 change: 거절된 문서의 차례로 돌아감
        self.assertEqual(st(has_worktree=True, plan_marked=True, approvals=self.appr("proposal"), rejections=rej)[0],
                         "spec 검토")
        # 계획 검토가 아닌 change: 검수 대기 → 구현 중(거절을 두고 Accept 하지 않게)
        self.assertEqual(st(has_worktree=True, review_requested=True, approvals=self.appr("proposal"),
                            rejections=rej)[0], "구현 중")
        self.assertEqual(st(open_pr=OPEN, approvals=self.appr("proposal"), rejections=rej)[0], "구현 중")
        self.assertEqual(st(open_pr=dict(OPEN, ci="FAILURE"), rejections=rej)[0], "병합 실패")

    def test_chat_request_skips_proposal_review(self):
        # (v1.17) 받은 곳이 채팅이면 proposal 승인 없이 곧바로 「구현 중」 — 흔적이 없어도
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=True, from_chat=True)[0], "구현 중")
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=False, from_chat=True)[0], "구현 중")
        # 채팅이 아니면 그대로 proposal 검토
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=True)[0], "proposal 검토")
        # 계획 검토 표시가 있으면(채팅에서 일부러 --review-plan) 계획 검토 규칙이 먼저
        self.assertEqual(st(has_worktree=True, impl_started=False, plan_marked=True, from_chat=True)[0], "proposal 검토")

    def test_po_request_skips_proposal_review(self):
        # (v1.18) 요청자가 PO 인 change 는 proposal 승인 없이 곧바로 「구현 중」 — 계획 검토(체크) change 는 그대로 검토
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=True, po_request=True)[0], "구현 중")
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=False, po_request=True)[0], "구현 중")
        self.assertEqual(st(has_worktree=True, impl_started=False, plan_marked=True, po_request=True)[0], "proposal 검토")
        self.assertEqual(st(has_worktree=True, impl_started=False, proposal_written=True)[0], "proposal 검토")

    def test_po_request_line(self):
        from changeboard import textutil
        self.assertTrue(textutil.po_requested("## 요청\n\n- 받은 때: 2026-12-11 22:00 · 받은 곳: 대시보드 · 검토자\n%s\n" % textutil.PO_REQUEST_LINE))
        self.assertFalse(textutil.po_requested("## 요청\n\n- 받은 때: 2026-12-11 22:00 · 받은 곳: 대시보드 · 검토자\n"))
        self.assertFalse(textutil.po_requested("본문에 요청자 역할: PO 라고만 적힘"))
        # (2026-12-29) 괄호 안 설명이 달라도 칸의 값이 PO 면 PO 요청 · 다른 역할이나 인용은 아님
        self.assertTrue(textutil.po_requested("- 요청자 역할: PO(proposal 승인은 생략, 구현은 스펙 · 설계 승인 뒤)"))
        self.assertTrue(textutil.po_requested("- 요청자 역할: PO"))
        self.assertFalse(textutil.po_requested("- 요청자 역할: PO 아님"))
        self.assertFalse(textutil.po_requested("- 요청자 역할: 비즈니스"))
        self.assertFalse(textutil.po_requested("> - 요청자 역할: PO(proposal 승인 없이 곧바로 구현)"))
        self.assertFalse(textutil.po_requested(None))

    def test_from_chat_line(self):
        from changeboard import textutil
        self.assertTrue(textutil.from_chat("## 요청\n\n- 받은 때: 2026-12-10 10:15 · 받은 곳: 채팅\n"))
        self.assertFalse(textutil.from_chat("## 요청\n\n- 받은 때: 2026-12-10 10:15 · 받은 곳: 대시보드\n"))
        self.assertFalse(textutil.from_chat("## 요청\n\n본문에 받은 곳: 채팅 이라고 적힘\n"))
        self.assertFalse(textutil.from_chat(None))


if __name__ == "__main__":
    unittest.main()
