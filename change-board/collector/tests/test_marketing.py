"""(v1.9) 마케팅 · 홍보 — 「종료」 change 의 marketing · marketing-skip 사건 · 질문 큐(분류 「마케팅」) · ask.py new --qa · qa.py fail.

marketing 글 첫 줄은 대시보드가 만든 약속 낱말 `items=blog,card,shorts,product auto=on|off`, 그 아래는 강조할 점(뜻은 읽지 않음).
상태는 질문 큐 항목 하나(change 연결) — 접수(요청됨) → 답하는 중(만드는 중 · 걸린 승인 요청이 기다리면 미리 보기) → 답함(홈페이지 반영됨)
· 안 함 · 못 함(다시 요청할 수 있음).
"""
import json
import os
import unittest

import helpers as H
from changeboard import config, events, queues, roles
from changeboard.sheet import HEADERS, TAB_QA, save_json
from test_queues import T0, Tool
from test_requests import PEOPLE, ProcessorBase, ev

AT = "2026-12-05T21:10:00+09:00"


class ParseTest(unittest.TestCase):
    def test_tokens(self):
        self.assertEqual(events.parse_marketing("items=card,blog auto=off\n개발자 대상\n둘째 줄"),
                         (["blog", "card"], False, "개발자 대상\n둘째 줄", None))
        self.assertEqual(events.parse_marketing("items=blog"), (["blog"], True, "", None), "auto 가 없으면 켬")
        self.assertEqual(events.parse_marketing("items=blog,tv,blog auto=on"), (["blog"], True, "", "tv"))
        self.assertEqual(events.parse_marketing("블로그 써 주세요")[0], [], "약속 낱말이 아니면 고른 것이 없음(뜻은 읽지 않음)")
        self.assertEqual(events.parse_marketing("")[:2], ([], True))
        # (v1.12) 튜토리얼 반영 — 순서는 블로그 · 메인 카드 · 튜토리얼 · 쇼츠 · 제품
        self.assertEqual(events.parse_marketing("items=shorts,tutorial,blog"), (["blog", "tutorial", "shorts"], True, "", None))
        self.assertEqual(queues.marketing_text("board/done", "다크 테마", ["tutorial"], True, "").splitlines()[1],
                         "- 할 것: 튜토리얼 반영")


class MarketingEventTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.t = Tool()
        self.gate = roles.Gate(PEOPLE, set())
        self.changes = [{"key": "board/done", "name": "done", "title": "다크 테마", "stage": "종료", "where": {"worktree": None},
                         "archivePath": "openspec/changes/archive/2026-12-05-done", "pr": {"url": "https://github.com/o/b/pull/7"}},
                        {"key": "board/old", "name": "old", "title": "옛 기능", "stage": "종료", "where": {"worktree": None}},
                        {"key": "board/fail", "name": "fail", "title": "반영 실패", "stage": "종료", "where": {"worktree": None}},
                        {"key": "board/impl", "name": "impl", "title": "구현 중", "stage": "구현 중", "where": {"worktree": None}}]
        save_json(config.actions_file(), {"actions": {
            "board/done": {"kind": "accept", "key": "board/done", "fp": "f1", "step": "done", "at": T0,
                           "result": "병합됨 1a2b3c4 · archive openspec/changes/archive/2026-12-05-done · 반영됨 — 홈페이지",
                           "deploy": {"items": [{"kind": "homepage", "target": "app-tutorial", "phase": "post", "state": "done"}]}},
            "board/fail": {"kind": "accept", "key": "board/fail", "fp": "f2", "step": "stopped", "at": T0,
                           "result": "실패: 운영 SQL 078_x.sql — 오류 · 코드는 병합됨 5d6e7f8"}}})

    def qa(self):
        return queues.load(queues.QA)["items"]

    def test_marketing_makes_qa_item_and_inbox(self):
        rows = [ev("marketing", "board/done", "items=card,blog auto=off\n개발자 대상 — dev@example.com 으로 연락", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "홍보 요청 받음 — Q-1205-01 · 올리기 전에 미리 보기로 승인 요청")
        q = self.qa()["Q-1205-01"]
        self.assertEqual((q["class"], q["change"], q["status"], q["source"], q["ask"]), ("마케팅", "board/done", "접수", "대시보드", ""))
        self.assertEqual(q["text"].split("\n")[:3], ["홍보 · board/done — 다크 테마", "- 할 것: 블로그 글(한 · 영) · 메인 페이지 최근 소식 카드",
                                                     "- 홈페이지: 올리기 전에 미리 보기로 승인 요청"])
        self.assertNotIn("@", q["text"], "강조할 점은 가려서 시트로")
        [line] = self.inbox()
        self.assertEqual({k: line[k] for k in ("kind", "key", "status", "qa", "items", "auto", "title", "by", "sentAt", "archivePath", "pr")},
                         {"kind": "marketing", "key": "board/done", "status": "받음", "qa": "Q-1205-01", "items": ["blog", "card"], "auto": False,
                          "title": "다크 테마", "by": "하윤", "sentAt": AT, "archivePath": "openspec/changes/archive/2026-12-05-done",
                          "pr": "https://github.com/o/b/pull/7"})
        self.assertEqual(line["itemsKo"], ["블로그 글(한 · 영)", "메인 페이지 최근 소식 카드"])
        self.assertNotIn("@", json.dumps(line, ensure_ascii=False))
        # 두 번째 요청 · 안 함은 거절(이미 정함)
        rows += [ev("marketing", "board/done", "items=blog auto=on", at="2026-12-05T21:11:00+09:00"),
                 ev("marketing-skip", "board/done", "", at="2026-12-05T21:12:00+09:00")]
        self.round(rows, T0 + 60)
        self.assertEqual([r[6] for r in rows[1:]], ["거절: 이미 정함 — Q-1205-01(요청됨)"] * 2)
        self.assertEqual(len(self.inbox()), 1)

        # 오케스트레이터: start → (자동 끔) 미리 보기 승인 요청을 그 항목에 건다 → 답 → answer
        self.assertEqual(self.t("qa", "start", "Q-1205-01"), 0)
        self.assertEqual(self.t("ask", "new", "--title", "홍보 미리 보기 — 올릴까요", "--kind", "push", "--qa", "Q-1205-01", "--body", "- 무엇을: 블로그"), 0)
        self.assertEqual(self.t.out, ["A-1205-01"])
        a = queues.load(queues.ASKS)["items"]["A-1205-01"]
        self.assertEqual((a["change"], a["qa"]), ("board/done", "Q-1205-01"), "change 는 그 항목에서")
        self.assertEqual(self.qa()["Q-1205-01"]["ask"], "A-1205-01")
        rows.append(ev("answer", "A-1205-01", "decision=approve", at="2026-12-05T21:20:00+09:00"))
        self.round(rows, T0 + 120)
        self.assertEqual(rows[-1][6], "승인 — 홍보 미리 보기 — 올릴까요")
        self.assertEqual(self.inbox()[-1]["qa"], "Q-1205-01")
        self.assertEqual(self.t("qa", "answer", "Q-1205-01", "--answer", "블로그 · 메인 카드를 올렸어요", "--links", "https://example.com/blog/dark"), 0)
        row = dict(zip(queues.QA_HEADER, queues.qa_rows(queues.load(queues.QA))[0]))
        self.assertEqual({k: row[k] for k in ("번호", "분류", "상태", "답함", "관련", "change", "승인 요청")},
                         {"번호": "Q-1205-01", "분류": "마케팅", "상태": "답함", "답함": "예",
                          "관련": "change board/done · https://example.com/blog/dark", "change": "board/done", "승인 요청": "A-1205-01"})
        # 마케팅 항목은 확인함만(다시 묻기 · change 로 바꾸기는 받지 않음)
        rows += [ev("qa-followup", "Q-1205-01", "쇼츠도?", at="2026-12-05T21:30:00+09:00"),
                 ev("qa-reclass", "Q-1205-01", "", at="2026-12-05T21:31:00+09:00"),
                 ev("qa-ack", "Q-1205-01", "", at="2026-12-05T21:32:00+09:00")]
        self.round(rows, T0 + 180)
        self.assertEqual([r[6] for r in rows[-3:]], ["거절: 마케팅 항목은 확인함만 받음"] * 2 + ["확인함 — 홍보 · board/done — 다크 테마"])
        self.assertEqual(self.t("qa", "to-change", "Q-1205-01", "--change", "board/x"), 3)

    def test_skip_and_fail_then_retry(self):
        rows = [ev("marketing-skip", "board/old", "이미 지난달에 알림", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "홍보 안 함 — Q-1205-01")
        q = self.qa()["Q-1205-01"]
        self.assertEqual((q["status"], q["answer"], q["change"], q["text"]),
                         ("안 함", "이미 지난달에 알림", "board/old", "홍보 안 함 · board/old — 옛 기능\n- 까닭: 이미 지난달에 알림"))
        [line] = self.inbox()
        self.assertEqual({k: line[k] for k in ("kind", "key", "status", "qa", "text", "by")},
                         {"kind": "marketing-skip", "key": "board/old", "status": "안 함", "qa": "Q-1205-01", "text": "이미 지난달에 알림", "by": "하윤"})
        rows.append(ev("marketing", "board/old", "items=blog", at="2026-12-05T21:11:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "거절: 이미 정함 — Q-1205-01(안 함)")
        self.assertEqual(dict(zip(queues.QA_HEADER, queues.qa_rows(queues.load(queues.QA))[0]))["답함"], "아니오")
        # 기록이 없는(7일 지남 · 채팅 병합) 종료 change: 진행 → 못 함 → 다시 요청할 수 있음
        rows.append(ev("marketing", "board/done", "items=shorts", at="2026-12-05T21:12:00+09:00"))
        self.round(rows, T0 + 120)
        self.assertEqual(rows[2][6], "홍보 요청 받음 — Q-1205-02 · 다 되면 홈페이지에 바로 올림")
        self.assertEqual(self.t("qa", "fail", "Q-1205-02", "--result", "쇼츠 녹화 도구가 멈춤"), 0)
        self.assertEqual((self.qa()["Q-1205-02"]["status"], self.qa()["Q-1205-02"]["answer"]), ("못 함", "쇼츠 녹화 도구가 멈춤"))
        self.assertEqual(self.t("qa", "fail", "Q-1205-02", "--result", "x"), 3)
        rows.append(ev("marketing", "board/done", "items=blog", at="2026-12-05T21:13:00+09:00"))
        self.round(rows, T0 + 180)
        self.assertEqual(rows[3][6], "홍보 요청 받음 — Q-1205-03 · 다 되면 홈페이지에 바로 올림")

    def test_refusals(self):
        rows = [ev("marketing", "board/done", "items=blog", who="ux@example.invalid", at=AT),   # PO 아님
                ev("marketing", "board/impl", "items=blog", at=AT),                              # 종료 아님
                ev("marketing-skip", "board/impl", "", at=AT),
                ev("marketing", "board/fail", "items=blog", at=AT),                              # 반영 멈춤
                ev("marketing", "board/done", "auto=on\n블로그", at=AT),                         # 고른 것 없음
                ev("marketing", "board/done", "items=blog,tv", at=AT),                           # 모르는 항목
                ev("marketing", "board/nope", "items=blog", at=AT)]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "거절: 역할 없음(po)", events.NO_MK_STAGE % "구현 중", events.NO_MK_STAGE % "구현 중",
            events.NO_MK_DEPLOY % "실패: 운영 SQL 078_x.sql — 오류 · 코드는 병합됨 5d6e7f8", events.NO_MK_ITEMS, events.BAD_MK_ITEM % "tv",
            "실패: 모르는 change"])
        self.assertEqual(self.inbox(), [])
        self.assertEqual(self.qa(), {})

    def test_deploy_unfinished(self):
        proc = events.Processor(self.repos, self.changes, now=T0, log=self.logs.append, gate=self.gate)
        acts = proc.actions["actions"]
        self.assertIsNone(proc._deploy_unfinished("board/done"))
        self.assertIsNone(proc._deploy_unfinished("board/old"), "기록이 없으면 끝난 것으로")
        acts["board/old"] = {"kind": "accept", "step": "ci", "result": "진행 중 — CI 기다림", "at": T0}
        self.assertEqual(proc._deploy_unfinished("board/old"), "진행 중 — CI 기다림")
        acts["board/old"] = {"kind": "accept", "step": "done", "result": "병합됨", "at": T0,
                             "deploy": {"items": [{"state": "done"}, {"state": "skip"}, {"state": "todo"}]}}
        self.assertEqual(proc._deploy_unfinished("board/old"), "남은 항목 1개")


class ToolTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.t = Tool()

    def tearDown(self):
        self.env.__exit__()

    def test_marketing_kind_and_links(self):
        self.assertEqual(self.t("qa", "new", "--kind", "마케팅", "--text", "홍보해 줘"), 2, "마케팅은 --change 필요")
        self.assertEqual(self.t("qa", "new", "--kind", "단순작업", "--text", "x", "--change", "board/a"), 2)
        self.assertEqual(self.t("qa", "new", "--kind", "마케팅", "--change", "board/a", "--text", "채팅으로 받은 홍보 요청"), 0)
        self.assertEqual(self.t("qa", "new", "--kind", "마케팅", "--change", "board/a", "--text", "또"), 3, "이미 정함")
        self.assertEqual(self.t("qa", "list"), 0)
        self.assertIn("[board/a]", self.t.out[0])
        # 걸 수 있는 것은 답을 기다리는 항목만 — 접수면 답하는 중으로
        self.assertEqual(self.t("ask", "new", "--title", "올릴까요", "--body", "b", "--qa", "Q-1205-01"), 0)
        it = queues.load(queues.QA)["items"]["Q-1205-01"]
        self.assertEqual((it["status"], it["ask"]), ("답하는 중", "A-1205-01"))
        self.assertEqual(self.t("ask", "new", "--title", "x", "--body", "b", "--qa", "Q-1205-77"), 3)
        self.assertEqual(self.t("ask", "new", "--title", "x", "--body", "b", "--qa", "nope"), 2)
        self.t("qa", "answer", "Q-1205-01", "--answer", "올림")
        self.assertEqual(self.t("ask", "new", "--title", "x", "--body", "b", "--qa", "Q-1205-01"), 3)
        self.assertEqual(self.t("qa", "fail", "Q-1205-01", "--result", "x"), 3, "답한 뒤에는 못 함으로 바꾸지 않음")
        self.assertEqual(self.t("qa", "fail", "Q-1205-01", "--result", "토큰 ghp_abcdefghijklmnopqrstuvwxyz0123456789"), 4)

    def test_sheet_columns(self):
        self.assertEqual(HEADERS[TAB_QA][-2:], ["change", "승인 요청"])
        self.t("qa", "new", "--kind", "질문", "--text", "q")
        [row] = queues.qa_rows(queues.load(queues.QA))
        self.assertEqual(len(row), len(HEADERS[TAB_QA]))
        self.assertEqual(row[-2:], ["", ""])


if __name__ == "__main__":
    unittest.main()
