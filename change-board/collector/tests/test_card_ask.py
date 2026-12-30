"""(v1.25) change 카드의 「질문하기」 — qa-ask 사건 → 질문 큐(분류 「질문」 · change 칸) · inbox 한 줄 · 답(qa.py answer) · 재작업 · 보류가 아님.

질문인지 피드백인지는 사람이 단추로 고른다 — 글 뜻을 읽지 않으므로 같은 글을 feedback 으로 보내면 피드백, qa-ask 로 보내면 질문이다.
"""
import json
import os
import unittest

import helpers as H
from changeboard import config, events, localevents, queues, roles
from changeboard.sheet import load_json
from test_queues import T0, Tool
from test_requests import PEOPLE, ProcessorBase, ev

AT = "2026-12-20T20:10:00+09:00"


class CardAskTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.t = Tool()
        self.gate = roles.Gate(PEOPLE, set())
        wt = os.path.join(self.root, "wt-impl")
        os.makedirs(os.path.join(wt, "openspec/changes/impl"))
        self.record = os.path.join(wt, "openspec/changes/impl/record.md")
        with open(self.record, "w", encoding="utf-8") as f:
            f.write("# 기록\n")
        self.changes = [{"key": "board/impl", "name": "impl", "title": "구현 중인 일", "stage": "구현 중", "where": {"worktree": wt}},
                        {"key": "board/done", "name": "done", "title": "끝난 일", "stage": "종료", "where": {"worktree": None}},
                        {"key": "board/gone", "name": "gone", "title": "버린 일", "stage": "버림", "where": {"worktree": None}}]

    def qa(self):
        return queues.load(queues.QA)["items"]

    def test_ask_becomes_question_with_change_and_inbox(self):
        rows = [ev("qa-ask", "board/impl", "뭐하고있니?? dev@example.com 에게도 알려줘", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "질문 접수 — Q-1205-01 · 오케스트레이터가 답함(작업 지시 아님)")
        q = self.qa()["Q-1205-01"]
        self.assertEqual((q["class"], q["change"], q["status"], q["source"], q["follow"]), ("질문", "board/impl", "접수", "대시보드", ""))
        self.assertNotIn("@", q["text"], "개인 주소는 가려서 장부 · 시트로")
        [line] = self.inbox()
        self.assertEqual({k: line[k] for k in ("kind", "key", "status", "qa", "title", "stage", "by", "sentAt", "via")},
                         {"kind": "qa-ask", "key": "board/impl", "status": "받음", "qa": "Q-1205-01", "title": "구현 중인 일", "stage": "구현 중",
                          "by": "하윤", "sentAt": AT, "via": "dashboard"})
        # 작업 지시가 아니다 — record.md 에 피드백 줄이 붙지 않고 보류도 걸리지 않으며 inbox 에 feedback · hold 가 없다
        with open(self.record, encoding="utf-8") as f:
            self.assertEqual(f.read(), "# 기록\n")
        self.assertEqual({x["kind"] for x in self.inbox()}, {"qa-ask"})
        self.assertFalse(load_json(config.holds_file(), {}).get("holds"))
        # 시트 「질문」 줄 — 관련 칸에 change, change 칸에 key
        row = dict(zip(queues.QA_HEADER, queues.qa_rows(queues.load(queues.QA))[0]))
        self.assertEqual((row["분류"], row["상태"], row["관련"], row["change"]), ("질문", "접수", "change board/impl", "board/impl"))

    def test_same_text_as_feedback_is_a_feedback_the_button_decides(self):
        rows = [ev("feedback", "board/impl", "뭐하고있니??", at=AT)]
        self.round(rows)
        self.assertEqual(self.qa(), {})
        with open(self.record, encoding="utf-8") as f:
            self.assertIn("뭐하고있니??", f.read())
        self.assertEqual([x["kind"] for x in self.inbox()], ["feedback"])

    def test_answer_flows_back_and_follow_up_keeps_change(self):
        rows = [ev("qa-ask", "board/impl", "뭐하고있니??", at=AT)]
        self.round(rows)
        self.assertEqual(self.t("qa", "start", "Q-1205-01"), 0)
        self.assertEqual(self.t("qa", "answer", "Q-1205-01", "--answer", "시험을 돌리는 중이에요."), 0)
        row = dict(zip(queues.QA_HEADER, queues.qa_rows(queues.load(queues.QA))[0]))
        self.assertEqual((row["상태"], row["답함"], row["답"], row["change"]), ("답함", "예", "시험을 돌리는 중이에요.", "board/impl"))
        # 다시 묻기 → 오케스트레이터가 qa.py new --follow — 같은 change 에 이어 둠
        rows.append(ev("qa-followup", "Q-1205-01", "언제 끝나요?", at="2026-12-20T20:30:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "언제 끝나요?", "--follow", "Q-1205-01"), 0)
        self.assertEqual(self.qa()[self.t.out[0]]["change"], "board/impl")
        # 채팅에서 바로 change 를 걸어 물을 수도 있다(단순 작업에는 못 검)
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "채팅 질문", "--change", "board/done"), 0)
        self.assertEqual(self.qa()[self.t.out[0]]["change"], "board/done")
        self.assertEqual(self.t("qa", "new", "--kind", "단순작업", "--text", "정리", "--change", "board/done"), 2)
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "x", "--change", "nope"), 2)

    def test_ended_changes_accept_questions_and_refusals(self):
        rows = [ev("qa-ask", "board/done", "왜 이렇게 만들었나요", at=AT),
                ev("qa-ask", "board/gone", "왜 버렸나요", at=AT),
                ev("qa-ask", "board/nope", "없는 것", at=AT),
                ev("qa-ask", "board/impl", "   ", at=AT),
                ev("qa-ask", "board/impl", "x" * (queues.BODY_MAX + 1), at=AT),
                ev("qa-ask", "board/impl", "역할 없는 사람", who="stranger@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "질문 접수 — Q-1205-01 · 오케스트레이터가 답함(작업 지시 아님)", "질문 접수 — Q-1205-02 · 오케스트레이터가 답함(작업 지시 아님)",
            "실패: 모르는 change", events.NO_ASK_TEXT, events.NO_ASK_TEXT_LONG % (queues.BODY_MAX + 1, queues.BODY_MAX), "거절: 역할 없음(po 또는 uiux 또는 architect)"])
        self.assertEqual([q["change"] for q in self.qa().values()], ["board/done", "board/gone"])

    def test_any_staff_role_may_ask(self):
        rows = [ev("qa-ask", "board/impl", "UX 쪽 질문", who="ux@example.invalid", at=AT)]
        self.round(rows)
        self.assertTrue(rows[0][6].startswith("질문 접수"))
        self.assertEqual(self.inbox()[0]["by"], "민서")

    def test_local_event_path_same_handler(self):
        e = localevents.append("board/impl", "qa-ask", "이 컴퓨터에서 묻기", now=T0)
        proc = events.Processor(self.repos, self.changes, now=T0, log=self.logs.append, gate=self.gate)
        proc.run([], local=localevents.read(T0))
        proc.save()
        rec = load_json(config.events_file(), {})["processed"][localevents.fp_of(e)]
        self.assertTrue(rec["result"].startswith("질문 접수 — Q-"))
        [q] = self.qa().values()
        self.assertEqual((q["change"], q["class"]), ("board/impl", "질문"))
        self.assertEqual(self.inbox()[0]["via"], "dashboard")
        self.assertEqual(q["source"], "대시보드", "받은 곳 — 이 컴퓨터의 대시보드")
        with self.assertRaises(ValueError):
            localevents.append("board/impl", "no-such-kind", "x", now=T0)


if __name__ == "__main__":
    unittest.main()
