"""(v1.22) 로컬 사건 길 — 이 컴퓨터 보드 화면이 덧붙이는 local-events.jsonl 을 시트 줄과 같은 처리기로 처리한다.

시험 환경(임시 장부 폴더 · 임시 git 저장소 · 가짜 gh)은 test_events 의 것을 그대로 쓴다. 실제 ~/.claude/change-board 는 건드리지 않는다.
"""
import json
import os
import time
import unittest

import helpers as H
from changeboard import config, events, localdash, localevents, roles
from changeboard.actions import Ops
from changeboard.runner import process_events
from changeboard.sheet import load_json
from test_events import PrBase, T0, ev


class LocalBase(PrBase):
    def local_round(self, now=T0, rows=None, gate=None):
        proc = events.Processor(self.repos, self.changes, ops=Ops(log=self.logs.append), now=now, log=self.logs.append, gate=gate)
        writes = proc.run(rows, local=localevents.read(now))
        proc.save()
        return proc, writes

    def processed(self, entry):
        return (load_json(config.events_file(), {}) or {}).get("processed", {}).get(localevents.fp_of(entry))


class LocalEventTest(LocalBase):
    def test_feedback_is_handled_like_a_sheet_row(self):
        self.make_branch()
        e = localevents.append("r/x", "feedback", "버튼 글자가 작아요\n두 번째 줄", now=T0)
        _, writes = self.local_round()
        self.assertEqual(writes, [])                    # 시트에 쓸 것 없음
        rec = self.processed(e)
        self.assertEqual((rec["kind"], rec["key"], rec["local"]), ("feedback", "r/x", True))
        self.assertIsNone(rec["row"])
        with open(os.path.join(self.wt, "openspec/changes/x/record.md"), encoding="utf-8") as f:
            self.assertIn("버튼 글자가 작아요", f.read())     # record.md 피드백 줄 — 시트 줄과 같음
        self.assertTrue(any(x.get("kind") == "feedback" and x.get("key") == "r/x" for x in self.inbox()))   # inbox 줄도 같음

    def test_local_who_is_po_even_when_roles_tab_and_owners_exclude_it(self):
        self.make_branch()
        gate = roles.Gate({"someone@example.invalid": {"name": "", "roles": ["architect"]}}, {"someone@example.invalid"})
        e = localevents.append("r/x", "hold", "고객 확인", now=T0)
        sheet_hold = ev("hold", "r/x", "x", who=localevents.LOCAL_WHO)      # 시트에서 같은 이름을 쓰면 PO 예외 없음
        proc, writes = self.local_round(rows=[sheet_hold], gate=gate)
        self.assertEqual(self.processed(e)["result"], "보류함")
        self.assertEqual(writes[0][1][0][1], "거절: 역할 없음(po 또는 uiux 또는 architect)")
        self.assertIn("r/x", load_json(config.holds_file(), {})["holds"])

    def test_accept_with_head_runs_the_same_state_machine(self):
        self.make_branch()
        e = localevents.append("r/x", "accept", "head=" + self.head, now=T0)
        self.local_round()
        self.assertEqual(self.processed(e)["result"], "진행 중 — 확인 끝 · archive 할 차례")
        self.assertEqual(self.action("r/x")["fp"], localevents.fp_of(e))

    def test_accept_with_other_head_stops(self):
        self.make_branch()
        e = localevents.append("r/x", "accept", "head=" + "0" * 40, now=T0)
        self.local_round()
        self.assertTrue(self.processed(e)["result"].startswith("실패: head 가 바뀜"))      # 검수한 머리와 다르면 멈춤 — 시트 Accept 와 같음
        self.assertEqual(self.action("r/x")["step"], "stopped")

    def test_hold_then_accept_is_refused_then_unhold(self):
        self.make_branch()
        self.changes[0]["stage"] = "구현 중"            # 검수 대기의 보류는 accept 가 푼다(v1.41 — test_events)
        a = localevents.append("r/x", "hold", "", now=T0)
        b = localevents.append("r/x", "accept", "head=" + self.head, now=T0 + 1)
        self.local_round()
        self.assertEqual((self.processed(a)["result"], self.processed(b)["result"]), ("보류함", "거절: 보류 중"))
        c = localevents.append("r/x", "unhold", "", now=T0 + 60)
        self.local_round(now=T0 + 60)
        self.assertEqual(self.processed(c)["result"], "보류 풀림")

    def test_held_review_accept_and_reject_release(self):
        """(v1.41) 이 컴퓨터의 대시보드에서 누른 Accept · 반려도 판단 보류를 푼다(이 길은 PO)."""
        self.make_branch()
        localevents.append("r/x", "hold", "", now=T0)
        b = localevents.append("r/x", "accept", "head=" + self.head, now=T0 + 1)
        self.local_round()
        self.assertEqual(self.processed(b)["result"], "진행 중 — 확인 끝 · archive 할 차례")
        self.assertEqual(load_json(config.holds_file(), {})["holds"], {})

    def test_held_review_reject_releases_and_goes_back(self):
        """AI CTO 화면의 반려도 보류를 풀고 구현 중으로 돌린다 — 다시 검수를 요청하기 전에 온 Accept 는 받지 않는다."""
        self.make_branch()
        localevents.append("r/x", "hold", "", now=T0)
        a = localevents.append("r/x", "feedback", "글자를 키워 주세요", now=T0 + 1)
        b = localevents.append("r/x", "accept", "head=" + self.head, now=T0 + 2)
        self.local_round()
        self.assertEqual(self.processed(a)["result"], "피드백 받음 — record.md 에 덧붙임 · 보류 풀림 · 구현 중으로 돌아감")
        self.assertEqual(self.processed(b)["result"], events.NOT_READY_FB)
        self.assertEqual(load_json(config.holds_file(), {})["holds"], {})

    def test_dedupe_same_line_is_handled_once(self):
        self.make_branch()
        e = localevents.append("r/x", "feedback", "한 번만", now=T0)
        self.local_round()
        self.local_round(now=T0 + 60)
        with open(os.path.join(self.wt, "openspec/changes/x/record.md"), encoding="utf-8") as f:
            self.assertEqual(f.read().count("한 번만"), 1)
        self.assertEqual(len([x for x in self.inbox() if x.get("kind") == "feedback"]), 1)
        # 같은 글 · 같은 초에 두 번 누르면 줄이 둘(id 가 다름) — 둘 다 처리
        localevents.append("r/x", "feedback", "한 번만", now=T0)
        self.local_round(now=T0 + 120)
        self.assertEqual(len([x for x in self.inbox() if x.get("kind") == "feedback"]), 2)

    def test_kinds_outside_local_set_are_refused_even_if_file_has_them(self):
        self.make_branch()
        os.makedirs(os.path.dirname(localevents.path()), exist_ok=True)
        row = {"id": "abc123", "at": "2026-12-05T21:00:00+09:00", "who": "x", "key": "r/x", "kind": "scout-adopt", "text": "x"}
        with open(localevents.path(), "w", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        self.local_round(now=T0)
        self.assertEqual(self.processed(row)["result"], "거절: 로컬 사건으로는 받지 않는 종류")

    def test_unknown_key_gets_the_same_result_as_sheet(self):
        self.make_branch()
        e = localevents.append("zz/none", "feedback", "글", now=T0)
        self.local_round()
        self.assertEqual(self.processed(e)["result"], "모르는 key")

    def test_collector_round_without_sheet_still_reads_local_events(self):
        self.make_branch()
        e = localevents.append("r/x", "feedback", "시트 없이도", now=T0)
        writes, stats = process_events(self.repos, self.changes, None, None, None, self.logs.append, T0, ops=Ops(log=self.logs.append))
        self.assertEqual((writes, stats["new"]), ([], 1))
        self.assertTrue(self.processed(e)["result"])


class LocalRequestLinkTest(LocalBase):
    """이 컴퓨터의 대시보드에서 보낸 새 요청도 시트 줄처럼 만든 change 에 이어진다(지문 local:<id>)."""

    def test_local_request_links_to_its_change(self):
        self.make_branch()
        e = localevents.append("r", "propose", "인사말을 바꿔 주세요", now=T0)
        self.local_round()
        fp = localevents.fp_of(e)
        self.assertTrue(events.request_known(fp))
        self.assertEqual(events.link_request(fp, key="r/x", now=T0)[0], 0)
        self.assertEqual(load_json(config.requests_file(), {})["requests"][fp]["keys"], ["r/x"])
        self.local_round(now=T0 + 60)
        self.assertIn("r/x", localdash.event_rows(T0 + 60)[0][6])       # 대시보드 카드의 결과

    def test_other_fingerprint_shapes_are_refused(self):
        for bad in ("local:", "local:zz", "local:0123456789abc", "0" * 39, "local:" + "0" * 40, ""):
            self.assertEqual(events.link_request(bad, key="r/x")[0], 2, bad)


class LocalFileTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()

    def tearDown(self):
        self.env.__exit__()

    def test_append_validates_kind_and_key(self):
        with self.assertRaises(ValueError):
            localevents.append("r/x", "scout-adopt", "x")
        with self.assertRaises(ValueError):
            localevents.append("rx", "hold")
        with self.assertRaises(ValueError):
            localevents.append("r/x/y", "hold")
        with self.assertRaises(ValueError):
            localevents.append("r/x", "propose", "저장소 약칭만 받는다")
        self.assertFalse(os.path.exists(localevents.path()))

    def test_row_shape_matches_sheet_row(self):
        e = localevents.append("r/x", "feedback", "글", now=T0)
        row = localevents.row_of(e)
        self.assertEqual(len(row), 7)
        self.assertEqual(row[1:5], [localevents.LOCAL_WHO, "r/x", "feedback", "글"])
        self.assertTrue(row[0].endswith("+09:00"))

    def test_old_and_broken_lines_are_skipped_and_pruned(self):
        old = localevents.append("r/x", "hold", now=T0 - 30 * 86400)
        new = localevents.append("r/x", "unhold", now=T0)
        with open(localevents.path(), "a", encoding="utf-8") as f:
            f.write("not json\n")
        self.assertEqual([d["id"] for d in localevents.read(T0)], [new["id"]])
        self.assertEqual(localevents.prune(T0), 2)
        with open(localevents.path(), encoding="utf-8") as f:
            self.assertEqual([json.loads(x)["id"] for x in f], [new["id"]])
        with open(localevents.path(), encoding="utf-8") as f:
            self.assertNotIn(old["id"], f.read())

    def test_file_is_private_and_who_is_forced(self):
        localevents.append("r/x", "hold", now=T0)
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(os.stat(localevents.path()).st_mode & 0o777, 0o600)
        with open(localevents.path(), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "i1", "at": "2026-12-05T21:00:00+09:00", "who": "evil@x", "key": "r/x", "kind": "hold", "text": ""}) + "\n")
        self.assertEqual(localevents.read(T0)[0]["who"], localevents.LOCAL_WHO)

    def test_loads_and_works_without_fcntl_like_windows(self):
        """(12-25) 맨 위 `import fcntl` 때문에 Windows 에서 수집기 import 가 깨지던 결함 — fcntl 이 없어도 불러와지고 덧붙이기 · 걷어 내기가 된다."""
        import importlib.util
        import sys
        saved = sys.modules.get("fcntl")
        sys.modules["fcntl"] = None                       # import fcntl → ImportError(Windows 처럼)
        try:
            spec = importlib.util.spec_from_file_location("changeboard._localevents_nt", localevents.__file__)
            nt = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(nt)
        finally:
            if saved is None:
                sys.modules.pop("fcntl", None)
            else:
                sys.modules["fcntl"] = saved
        self.assertIsNone(nt.fcntl)
        nt.append("r/x", "hold", now=T0 - 30 * 86400)
        new = nt.append("r/x", "unhold", now=T0)
        self.assertEqual(nt.prune(T0), 1)
        self.assertEqual([d["id"] for d in nt.read(T0)], [new["id"]])

    def test_append_waits_for_the_lock_file(self):
        """덧붙이기는 잠금 전용 파일을 잡는다 — 다른 쪽이 잡고 있는 동안은 쓰지 않고 기다린다."""
        import threading
        from changeboard import filelock
        os.makedirs(os.path.dirname(localevents.path()), exist_ok=True)
        done = []
        with filelock.held(localevents.path() + ".lock"):
            t = threading.Thread(target=lambda: done.append(localevents.append("r/x", "hold", now=T0)))
            t.start()
            time.sleep(0.3)
            self.assertEqual(done, [])
            self.assertEqual(localevents.read(T0), [])
        t.join(5)
        self.assertEqual(len(done), 1)
        self.assertEqual([d["id"] for d in localevents.read(T0)], [done[0]["id"]])


if __name__ == "__main__":
    unittest.main()
