"""(v1.40) 새 요청 버리기 — request-drop. 받은 사건 줄 → 요청 장부 · 처리 결과 · inbox 한 줄. change 버리기(PR 닫기 · 작업 트리 지우기)는 타지 않는다."""
import os
import subprocess
import unittest
from unittest import mock

import helpers as H  # noqa: F401 — 시험 자리(TempEnv)
from changeboard import config, discard, events, reqledger, roles
from changeboard.sheet import load_json, save_json
from test_requests import T0, ProcessorBase, ev, propose_text

PO, UX = "po@example.invalid", "ux@example.invalid"
PEOPLE = {PO: {"name": "하윤", "roles": ["po"]}, UX: {"name": "민서", "roles": ["uiux"]}}
AT = "2026-12-05T21:00:0%d+09:00"
CHECK = os.path.join(os.path.dirname(os.path.dirname(config.COLLECTOR_DIR)), ".claude", "tools", "change", "check.sh")


class RequestDropTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.gate = roles.Gate(PEOPLE, set())
        self.rows = [ev("propose", "auto", propose_text("가"), who=UX, at=AT % 1), ev("propose", "notes", propose_text("가"), who=UX, at=AT % 2)]
        self.round(self.rows)
        self.fps = events.fingerprints(self.rows)

    def drop(self, row, at, why="", who=PO, sent="2026-12-06T09:00:00+09:00", now=T0 + 60):
        self.rows.append(ev("request-drop", "row:%s" % row, "at=" + at + ("\n" + why if why else ""), who=who, at=sent))
        self.round(self.rows, now)
        return self.rows[-1][6]

    def test_drops_only_that_request(self):
        with mock.patch.object(events, "drop", side_effect=AssertionError("change 버리기를 탐")), \
                mock.patch.object(discard, "after_drop", side_effect=AssertionError("작업 트리 지우기를 탐")):
            self.assertEqual(self.drop(2, AT % 1, "겹치는\n요청"), "요청 버림 — 2026-12-05 21:01 · 하윤 · 겹치는 요청")
        self.assertEqual([r[6] for r in self.rows[:2]], ["요청 버림 — 2026-12-05 21:01 · 하윤 · 겹치는 요청", "접수 — change 로 만드는 중"])
        line = self.inbox()[-1]
        self.assertEqual((line["kind"], line["key"], line["status"], line["fp"], line["row"], line["reason"]), ("request-drop", "auto", "버림", self.fps[0], 2, "겹치는 요청"))
        self.assertNotIn("who", line)
        n = len(self.inbox())
        self.assertEqual(self.round(self.rows, T0 + 120), [])                      # 되풀이해 읽어도 그대로
        self.assertEqual(self.drop(2, AT % 1, sent="2026-12-06T09:01:00+09:00"), "이미 버린 요청")
        self.assertEqual(len(self.inbox()), n)
        # 「요청」 탭의 결과도 같은 글
        led = reqledger.entries(load_json(config.requests_file(), {})["requests"], load_json(config.events_file(), {})["processed"], self.inbox(), now=T0 + 120)
        self.assertEqual(sorted(e["result"][:5] for e in led), ["요청 버림", "접수 — "])

    def test_unknown_or_shifted_row(self):
        for i, (row, at) in enumerate([(3, AT % 1), (99, AT % 1), (2, ""), ("x", AT % 1), (0, AT % 1), (1, AT % 1)]):
            self.assertEqual(self.drop(row, at, sent="2026-12-06T09:00:%02d+09:00" % i), "실패: 모르는 요청")
        self.assertEqual(self.drop(4, "2026-12-06T09:00:00+09:00", sent="T9"), "실패: 모르는 요청")     # 새 요청 줄이 아님
        self.assertEqual(len(self.inbox()), 2)
        self.assertFalse(os.path.exists(config.requests_file()))

    def test_role(self):
        self.assertEqual(self.drop(2, AT % 1, who=UX), "거절: 역할 없음(po)")
        self.assertEqual(self.rows[0][6], "접수 — 저장소 배분 대기")

    def test_already_linked(self):
        self.assertEqual(events.link_request(self.fps[0], "notes/a")[0], 0)
        events.link_request_qa(self.fps[1], "Q-1205-01", "질문")
        self.assertEqual(self.drop(2, AT % 1), "거절: 이미 change 가 된 요청(notes/a)")
        self.assertEqual(self.drop(3, AT % 2), "거절: 이미 질문이 된 요청(Q-1205-01)")
        self.assertEqual([r[6] for r in self.rows[:2]], ["change 만듦 — notes/a", "질문 Q-1205-01 으로 접수"])

    def test_dropped_request_is_not_linked_later(self):
        self.drop(2, AT % 1)
        self.assertEqual(events.link_request(self.fps[0], "notes/a", add=True)[0], 3)
        self.assertFalse(events.request_known(self.fps[0]))
        events.link_request_qa(self.fps[0], "Q-1205-01", "질문")
        self.assertTrue(load_json(config.requests_file(), {})["requests"][self.fps[0]]["dropped"])

    def test_rejected_request_can_be_dropped(self):
        self.rows.append(ev("propose", "nope", propose_text("나"), at=AT % 3))
        self.round(self.rows)
        self.assertEqual(self.rows[2][6], "모르는 저장소")
        self.drop(4, AT % 3)
        self.assertEqual(self.rows[2][6], "요청 버림 — 2026-12-05 21:01 · 하윤")

    def test_interrupted_round_leaves_the_inbox_line(self):
        self.rows.append(ev("request-drop", "row:2", "at=" + AT % 1, at="T5"))
        fp = events.fingerprints(self.rows)[2]
        save_json(config.requests_file(), {"version": 1, "requests": {self.fps[0]: {"at": "2026-12-05T21:01:00+09:00", "repo": "auto", "dropped": {"by": "하윤", "reason": "", "event": fp}}}})
        self.round(self.rows, T0 + 60)
        self.assertEqual(self.inbox()[-1]["kind"], "request-drop")

    @unittest.skipUnless(os.path.isfile(CHECK), "오케스트레이터 점검 스크립트가 없는 맥")
    def test_check_script_skips_dropped(self):
        def todo():
            out = subprocess.run([H.BASH, CHECK], capture_output=True, text=True,
                                 env=dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR)).stdout
            return [x for x in out.splitlines() if "fp=" in x]
        self.assertEqual(len(todo()), 2)
        self.drop(2, AT % 1)
        self.assertEqual([self.fps[1][:12] in x for x in todo()], [True])


if __name__ == "__main__":
    unittest.main()
