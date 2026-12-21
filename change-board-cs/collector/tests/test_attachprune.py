"""(2026-12-08) 끝난 change 의 요청 첨부 폴더 — 30일 뒤 드라이브 휴지통. 판단(plan) · 하루 한 번(cycle) · 연결 없는 맥."""
import json
import os
import unittest

import helpers as H
from changeboard import attachprune as AP
from changeboard.core import iso

DAY = 86400
NOW = H.NOW   # 2026-12-05 21:00 한국 시각


def ch(name, stage, updated, merged=None, repo="lite", closed=None, dropped=None):
    pr = {"state": "MERGED", "mergedAt": iso(merged)} if merged else ({"state": "CLOSED", "closedAt": iso(closed)} if closed else None)
    return {"key": "%s/%s" % (repo, name), "name": name, "stage": stage, "updatedAt": iso(updated), "pr": pr,
            "archivedAt": None, "dropped": dropped}


def folder(fid, name, created, kind="change"):
    ap = {"wb": kind, "change": name} if kind == "change" else {"wb": kind, "mission": name}
    return {"id": fid, "name": "%s · 제목" % name, "createdTime": iso(created), "appProperties": ap}


def by_id(items):
    return {x["id"]: x for x in items}


class PlanTest(unittest.TestCase):
    def test_finished_over_30_days_goes_to_trash_others_stay(self):
        changes = [
            ch("old-done", "종료", NOW - 40 * DAY, merged=NOW - 40 * DAY),
            ch("recent-done", "종료", NOW - 10 * DAY, merged=NOW - 10 * DAY),
            ch("old-open", "구현 중", NOW - 90 * DAY),
            ch("old-drop", "버림", NOW - 45 * DAY, closed=NOW - 45 * DAY),
            ch("split", "종료", NOW - 60 * DAY, merged=NOW - 60 * DAY, repo="lite"),
            ch("split", "구현 중", NOW - 60 * DAY, repo="board"),
        ]
        folders = [folder("F1", "old-done", NOW - 50 * DAY), folder("F2", "recent-done", NOW - 20 * DAY),
                   folder("F3", "old-open", NOW - 90 * DAY), folder("F4", "old-drop", NOW - 50 * DAY),
                   folder("F5", "split", NOW - 70 * DAY), folder("F6", "unknown-change", NOW - 100 * DAY),
                   folder("F7", "M-1204-13", NOW - 100 * DAY, kind="mission"),
                   {"id": "F8", "name": "접수 대기 · x", "createdTime": iso(NOW - 100 * DAY), "appProperties": {"wb": "pool"}}]
        got = by_id(AP.plan(changes, folders, NOW))
        self.assertEqual({k for k, v in got.items() if v["status"] == "trash"}, {"F1", "F4"})
        self.assertEqual(got["F1"]["why"], "끝난 지 40일")
        self.assertEqual(got["F4"]["why"], "끝난 지 45일")
        self.assertEqual(got["F2"]["why"], "끝난 지 10일 — 20일 뒤 휴지통")
        self.assertTrue(got["F3"]["why"].startswith("진행 중(lite/old-open 구현 중"))
        self.assertTrue(got["F5"]["why"].startswith("진행 중(board/split"), got["F5"]["why"])  # 같은 이름의 다른 저장소 change 가 열려 있으면 남김
        self.assertEqual(got["F6"]["why"], "이름이 맞는 change 가 없음")
        self.assertEqual(got["F7"]["why"], "change 첨부 폴더가 아님")
        self.assertEqual(got["F8"]["why"], "change 첨부 폴더가 아님")

    def test_late_attachment_or_late_folder_restarts_the_clock(self):
        changes = [ch("done", "종료", NOW - 40 * DAY, merged=NOW - 40 * DAY)]
        f = folder("F1", "done", NOW - 50 * DAY)
        # 끝난 뒤에 녹화를 하나 더 넣었다(12일 전) → 그때부터 30일
        got = AP.plan(changes, [f], NOW, newest={"F1": NOW - 12 * DAY})[0]
        self.assertEqual((got["status"], got["why"]), ("keep", "끝난 지 12일 — 18일 뒤 휴지통"))
        # 폴더를 끝난 뒤에 만들었다(5일 전)
        got = AP.plan(changes, [folder("F2", "done", NOW - 5 * DAY)], NOW)[0]
        self.assertEqual(got["status"], "keep")

    def test_days_setting(self):
        changes = [ch("done", "종료", NOW - 10 * DAY, merged=NOW - 10 * DAY)]
        self.assertEqual(AP.plan(changes, [folder("F1", "done", NOW - 20 * DAY)], NOW, days=7)[0]["status"], "trash")
        self.assertEqual(AP.plan(changes, [folder("F1", "done", NOW - 20 * DAY)], NOW, days=30)[0]["status"], "keep")

    def test_unknown_end_time_stays(self):
        c = {"key": "lite/x", "name": "x", "stage": "종료", "updatedAt": None, "pr": None, "archivedAt": None}
        self.assertEqual(AP.plan([c], [folder("F1", "x", NOW - 90 * DAY)], NOW)[0]["why"], "끝난 때를 모름")


class CycleTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        os.makedirs(H.config.STATE_DIR, exist_ok=True)
        self.calls, self.logs = [], []

    def tearDown(self):
        self.env.__exit__()

    def run_ok(self, cmd):
        self.calls.append(cmd)
        return 0, "보기 줄\n" + json.dumps({"trashed": [{"id": "F1", "name": "old · 제목", "change": "old"}], "kept": [{"id": "F2"}],
                                         "failed": []}), ""

    def test_once_a_day_after_4am(self):
        early = NOW - 18 * 3600   # 12-05 03:00 한국 시각
        self.assertIsNone(AP.cycle(early, self.logs.append, run=self.run_ok))
        self.assertEqual(self.calls, [])
        res = AP.cycle(NOW, self.logs.append, run=self.run_ok)
        self.assertEqual(res, {"trashed": 1, "kept": 1, "failed": 0})
        self.assertEqual(self.calls[0][-6:], ["--apply", "--json", "--days", "30", "--now", str(int(NOW))])
        self.assertEqual(self.logs, ["첨부 정리: 휴지통 1(old)"])
        self.assertIsNone(AP.cycle(NOW + 3600, self.logs.append, run=self.run_ok))   # 같은 날 두 번째 회차는 그냥 지나감
        self.assertEqual(len(self.calls), 1)
        AP.cycle(NOW + DAY, self.logs.append, run=self.run_ok)                       # 다음 날 다시
        self.assertEqual(len(self.calls), 2)
        with open(AP.state_file()) as f:
            st = json.load(f)
        self.assertEqual(st["lastRun"], "2026-12-06")
        self.assertEqual([x["id"] for x in st["trashed"]], ["F1", "F1"])

    def test_failure_is_logged_and_waits_for_tomorrow(self):
        res = AP.cycle(NOW, self.logs.append, run=lambda cmd: (3, "", "작업 보드 드라이브 연결이 없음\n"))
        self.assertEqual(res, {"error": "작업 보드 드라이브 연결이 없음"})
        self.assertEqual(self.logs, ["첨부 정리 실패: 작업 보드 드라이브 연결이 없음"])
        self.assertIsNone(AP.cycle(NOW + 60, self.logs.append, run=self.run_ok))

    def test_machine_without_work_board_skips_quietly(self):
        # 시험의 임시 HOME 에는 작업 보드 스크립트가 없다 — 도구를 부르지 않고, 로그도 남기지 않음
        res = AP.cycle(NOW, self.logs.append)
        self.assertEqual(res, {"skipped": "작업 보드 드라이브 연결 없음"})
        self.assertEqual(self.logs, [])


if __name__ == "__main__":
    unittest.main()
