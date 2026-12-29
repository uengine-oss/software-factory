"""(v1.21) 처리 현황 — 일별 · 주별(한국 시각, 월요일 시작): 구현 끝 · 재검수 · 검수 · 버림 · 홍보 게시 · 홍보 안 함 · 검수된 것의 유형별.
장부(ledger 항목 · 단계 기록 · 질문 큐 · 받은 사건 처리 기록)를 꾸며 셈을 보고, run_once 로 스냅숏 · 시트 「처리 현황」 탭(가짜 시트)까지 본다.
운영 시트는 건드리지 않는다(H.FakeSheets · 임시 상태 폴더)."""
import datetime as dt
import json
import os
import subprocess
import sys
import unittest

import helpers as H
from changeboard import config, people, queues, throughput as TP
from changeboard.core import iso
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_STATS, TAB_THROUGHPUT, TABS, load_json, save_json

KST = H.KST
DAY, HOUR, MIN = 86400, 3600, 60


def kt(y, m, d, hh=12, mm=0):
    return dt.datetime(y, m, d, hh, mm, tzinfo=KST).timestamp()


NOW = kt(2026, 12, 19, 21, 0)          # 토요일 21:00 — 이번 주 = 12-14(월) ~ 12-20(일)
BOARD = kt(2026, 12, 6, 9, 19)         # 보드가 사건을 받기 시작한 때
HIST0 = kt(2026, 12, 9, 12, 21)        # 단계 기록이 시작된 때


def entry(key, stage="종료", type_="기능 추가", first=None, ended=None, acts=(), title=None):
    return {"key": key, "repoShort": key.split("/")[0], "title": title or "제목 " + key, "stage": stage, "type": type_,
            "firstResultAt": iso(first) if first else None, "endedAt": iso(ended) if ended else None,
            "acts": [{"role": "PO", "name": n, "act": a, "at": iso(t)} for a, n, t in acts]}


def hist_of(rows_by_key):
    return {"version": 1, "changes": {k: {"log": [[iso(t), st, iso(rr) if rr else ""] for t, st, rr in v], "seen": iso(NOW)}
                                      for k, v in rows_by_key.items()}}


def mk(key, status, at, answered=None):
    return {"class": queues.MK_CLASS, "change": key, "status": status, "at": iso(at), "answeredAt": iso(answered) if answered else None}


EVS = [{"kind": "accept", "sentAt": iso(BOARD), "at": iso(BOARD + 30)}]


class ReviewRequestTest(unittest.TestCase):
    def test_line_then_pr_ready_is_one_request(self):
        t = kt(2026, 12, 12, 10)
        rows = [(t - HOUR, "구현 중", None), (t + 60, "구현 중", t), (t + 240, "검수 대기", t)]
        self.assertEqual(TP.review_requests(rows), [t])

    def test_new_line_while_in_review_is_a_new_request(self):
        t = kt(2026, 12, 12, 10)
        rows = [(t, "검수 대기", t), (t + HOUR, "검수 대기", t + HOUR - 60), (t + 2 * HOUR, "검수 대기", t + 2 * HOUR - 60)]
        self.assertEqual(TP.review_requests(rows), [t, t + HOUR - 60, t + 2 * HOUR - 60])

    def test_back_to_work_and_ready_again_without_new_line(self):
        t = kt(2026, 12, 12, 10)
        rows = [(t, "구현 중", None), (t + 60, "검수 대기", None), (t + HOUR, "구현 중", None), (t + 2 * HOUR, "검수 대기", None)]
        self.assertEqual(TP.review_requests(rows), [t + 60, t + 2 * HOUR])

    def test_merge_failure_and_done_are_not_requests(self):
        t = kt(2026, 12, 12, 10)
        rows = [(t, "검수 대기", t), (t + 60, "병합 실패", t), (t + 120, "검수 대기", t), (t + 180, "종료", t), (t + 240, "병합 실패", t),
                (t + 300, "종료", None), (t + 360, "종료", t)]      # 끝난 뒤 줄이 잠깐 안 보였다 다시 보여도 같은 요청
        self.assertEqual(TP.review_requests(rows), [t])

    def test_first_history_row_already_in_review(self):
        t = kt(2026, 12, 9, 12, 21)
        self.assertEqual(TP.review_requests([(t, "검수 대기", None)]), [t])
        self.assertEqual(TP.review_requests([(t, "검수 대기", t - DAY)]), [t - DAY])


class ChangeEventsTest(unittest.TestCase):
    def kinds(self, e, rows=()):
        return [(k, iso(t)) for t, k in sorted(TP.change_events(e, list(rows)), key=lambda x: x[0])]

    def test_first_request_rereview_and_accept(self):
        t = kt(2026, 12, 18, 10)
        rows = [(t, "검수 대기", t), (t + 2 * HOUR, "구현 중", t), (t + 3 * HOUR, "검수 대기", t + 3 * HOUR - 60),
                (t + 4 * HOUR, "검수 대기", t + 4 * HOUR), (t + DAY, "스펙 반영 대기", t + 4 * HOUR), (t + DAY + 60, "검수 대기", t + DAY + 60)]
        e = entry("notes/a", stage="종료", first=t, ended=t + DAY, acts=[("Accept", "하윤", t + DAY - 30)])
        self.assertEqual(self.kinds(e, rows), [("구현 끝", iso(t)), ("재검수", iso(t + 3 * HOUR - 60)), ("재검수", iso(t + 4 * HOUR)),
                                               ("검수", iso(t + DAY - 30))])

    def test_request_within_ten_minutes_of_first_result_is_the_same(self):
        t = kt(2026, 12, 18, 10)
        rows = [(t + 50, "검수 대기", t - 10)]          # 처음 결과(t) 와 줄 시각(t-10) 이 몇십 초 차이
        e = entry("notes/a", stage="검수 대기", first=t)
        self.assertEqual(self.kinds(e, rows), [("구현 끝", iso(t))])

    def test_unknown_accept_that_moves_with_updates_is_not_trusted(self):
        # 이미 「스펙 반영 대기」로 처음 보인 change — 이름 없는 Accept 의 때는 바뀐 때(작업 트리가 바뀔 때마다 움직임)
        e = entry("board/p", stage="스펙 반영 대기", first=HIST0, acts=[("Accept", people.UNKNOWN, NOW - HOUR)])
        self.assertEqual(self.kinds(e, [(HIST0, "스펙 반영 대기", None)]), [("구현 끝", iso(HIST0)), ("검수", iso(HIST0))])
        # 기록에서 끝난 단계로 넘어간 회차가 보이면 그때
        t = kt(2026, 12, 15, 9)
        rows = [(HIST0, "검수 대기", None), (t, "스펙 반영 대기", None)]
        self.assertEqual(self.kinds(entry("board/q", stage="스펙 반영 대기", first=HIST0, acts=[("Accept", people.UNKNOWN, NOW)]), rows)[-1],
                         ("검수", iso(t)))
        # 단계 기록 전에 끝난 옛 change — 이름 없는 Accept(병합 시각)가 기록보다 이르면 그것
        old = kt(2026, 11, 12, 22)
        self.assertEqual(self.kinds(entry("shop/o", stage="스펙 반영 대기", first=old, acts=[("Accept", people.UNKNOWN, old)]),
                                    [(HIST0, "스펙 반영 대기", None)])[-1], ("검수", iso(old)))

    def test_archived_without_name_uses_ended_at(self):
        t = kt(2026, 12, 7, 15)
        e = entry("shop/x", stage="종료", first=t - HOUR, ended=t, acts=[("Accept", people.UNKNOWN, t)])
        self.assertEqual(self.kinds(e), [("구현 끝", iso(t - HOUR)), ("검수", iso(t))])

    def test_dropped_and_not_finished(self):
        t = kt(2026, 12, 17, 11)
        e = entry("web/d", stage="버림", first=t - DAY, ended=t, acts=[("버림", "하윤", t)])
        self.assertEqual(self.kinds(e), [("구현 끝", iso(t - DAY)), ("버림", iso(t))])
        self.assertEqual(self.kinds(entry("notes/w", stage="구현 중")), [])


class MarketingTest(unittest.TestCase):
    def test_published_skipped_and_pending(self):
        t = kt(2026, 12, 18, 4)
        qa = {"items": {
            "Q1": mk("notes/a", queues.QS_ACKED, t, t + 17 * HOUR),
            "Q2": mk("notes/b", queues.QS_ANSWERED, t, t + 18 * HOUR),
            "Q3": mk("notes/c", queues.QS_SKIPPED, t + DAY, t + DAY - 60),
            "Q4": mk("notes/d", queues.QS_NEW, t),                      # 아직 만드는 중 — 게시 아님
            "Q5": mk("notes/e", queues.QS_FAILED, t),                   # 못 함 뒤
            "Q6": mk("notes/e", queues.QS_ANSWERED, t + HOUR, t + 2 * HOUR),   # 다시 요청해 반영 — 마지막 것
            "Q7": {"class": "질문", "change": "notes/f", "status": queues.QS_ANSWERED, "at": iso(t), "answeredAt": iso(t)},
        }}
        got = sorted((k, kind, iso(x)) for x, kind, k in TP.marketing_events(qa))
        self.assertEqual(got, [("notes/a", "홍보 게시", iso(t + 17 * HOUR)), ("notes/b", "홍보 게시", iso(t + 18 * HOUR)),
                               ("notes/c", "홍보 안 함", iso(t + DAY - 60)), ("notes/e", "홍보 게시", iso(t + 2 * HOUR))])
        self.assertEqual(TP.marketing_events(None), [])


class BuildTest(unittest.TestCase):
    def setUp(self):
        a = kt(2026, 12, 19, 9)            # 오늘
        self.entries = [
            entry("notes/a", stage="종료", type_="결함 수정", first=a, ended=a + 5 * HOUR, acts=[("Accept", "하윤", a + 5 * HOUR)]),
            entry("notes/b", stage="검수 대기", type_="개선", first=kt(2026, 12, 18, 23, 59)),             # 금요일 밤 — 어제
            entry("web/c", stage="종료", type_=None, first=kt(2026, 12, 15, 10), ended=kt(2026, 12, 19, 0, 1),
                  acts=[("Accept", "채팅", kt(2026, 12, 19, 0, 1))]),                                     # 토요일 0:01 — 오늘, 유형 없음
            entry("board/d", stage="종료", type_="문서 · 영상", first=kt(2026, 12, 13, 22), ended=kt(2026, 12, 14, 0, 30),
                  acts=[("Accept", "하윤", kt(2026, 12, 14, 0, 30))]),                                    # 일요일 → 월요일(이번 주)
            entry("notes/e", stage="버림", type_="기능 추가", first=kt(2026, 12, 8, 10), ended=kt(2026, 12, 8, 11)),
            entry("shop/old", stage="종료", type_="개선", first=kt(2026, 11, 3, 10), ended=kt(2026, 11, 4, 10),
                  acts=[("Accept", people.UNKNOWN, kt(2026, 11, 4, 10))]),                               # 보드 전 — 되살린 것
            entry("shop/ancient", stage="종료", type_="개선", first=kt(2026, 7, 1), ended=kt(2026, 7, 2),
                  acts=[("Accept", people.UNKNOWN, kt(2026, 7, 2))]),                                    # 창 밖
        ]
        self.hist = hist_of({"notes/a": [(HIST0, "구현 중", None), (a, "검수 대기", a), (a + 2 * HOUR, "검수 대기", a + 2 * HOUR)],
                             "notes/z": [(HIST0, "구현 중", None)]})
        self.qa = {"items": {"Q1": mk("notes/a", queues.QS_SKIPPED, a + 6 * HOUR, a + 6 * HOUR),
                             "Q2": mk("board/d", queues.QS_ACKED, kt(2026, 12, 14, 1), kt(2026, 12, 16, 9))}}
        self.tp = TP.build(self.entries, self.hist, self.qa, EVS, NOW)
        self.p = {(p["unit"], p["from"]): p for p in self.tp["periods"]}

    def test_periods(self):
        days = [p for p in self.tp["periods"] if p["unit"] == "일"]
        weeks = [p for p in self.tp["periods"] if p["unit"] == "주"]
        self.assertEqual((len(days), len(weeks)), (14, 8))
        self.assertEqual((days[0]["from"], days[0]["label"], days[-1]["from"]), ("2026-12-19", "12-19(토)", "2026-12-06"))
        self.assertEqual((weeks[0]["from"], weeks[0]["to"], weeks[0]["label"]), ("2026-12-14", "2026-12-20", "12-14 ~ 12-20"))
        self.assertEqual(weeks[-1]["from"], "2026-10-26")
        self.assertTrue(all(dt.date.fromisoformat(w["from"]).weekday() == 0 for w in weeks), "주는 월요일부터")
        self.assertEqual(self.tp["today"], "2026-12-19")
        self.assertEqual(self.tp["since"], {"board": iso(BOARD), "history": iso(HIST0)})

    def test_counts_kst_days_and_types(self):
        today = self.p[("일", "2026-12-19")]
        self.assertEqual(today["counts"], {"구현 끝": 1, "재검수": 1, "검수": 2, "버림": 0, "홍보 게시": 0, "홍보 안 함": 1})
        self.assertEqual(today["types"]["결함 수정"], 1)
        self.assertEqual(today["types"]["유형 없음"], 1, "유형 없는 change 도 셈")
        self.assertEqual(sum(today["types"].values()), today["counts"]["검수"], "유형 칸 합 = 검수")
        self.assertEqual(self.p[("일", "2026-12-18")]["counts"]["구현 끝"], 1, "금요일 23:59 는 금요일")
        week = self.p[("주", "2026-12-14")]
        self.assertEqual(week["counts"]["검수"], 3, "월요일 0:30 은 이번 주")
        self.assertEqual(week["counts"]["홍보 게시"], 1)
        self.assertEqual(self.p[("주", "2026-12-07")]["counts"]["검수"], 0)
        self.assertEqual(self.p[("주", "2026-12-07")]["counts"]["구현 끝"], 2)      # 버린 notes/e(12-08) · board/d(12-13 일요일)
        self.assertEqual(self.p[("일", "2026-12-08")]["counts"]["버림"], 1)
        keys = {x["key"] for x in self.tp["events"]}
        self.assertNotIn("shop/ancient", keys, "창(8주) 밖은 싣지 않음")
        self.assertIn("shop/old", keys)
        x = next(x for x in self.tp["events"] if x["key"] == "web/c" and x["kind"] == "검수")
        self.assertEqual((x["day"], x["week"], x["repoShort"], x["type"]), ("2026-12-19", "2026-12-14", "web", None))

    def test_cover(self):
        self.assertEqual(self.p[("일", "2026-12-19")]["cover"], "")
        self.assertEqual(self.p[("일", "2026-12-09")]["cover"], TP.COVER_PART_RR)
        self.assertEqual(self.p[("일", "2026-12-08")]["cover"], TP.COVER_NO_RR)
        self.assertIsNone(self.p[("일", "2026-12-08")]["counts"]["재검수"], "단계 기록 전 재검수는 모름(0 이 아님)")
        self.assertEqual(self.p[("일", "2026-12-06")]["cover"], TP.COVER_PART, "보드가 그날 아침에 시작")
        self.assertEqual(self.p[("주", "2026-11-30")]["cover"], TP.COVER_PART)
        self.assertEqual(self.p[("주", "2026-11-02")]["cover"], TP.COVER_PART, "보드 전이지만 되살린 사건이 있음")
        self.assertEqual(self.p[("주", "2026-11-02")]["counts"]["검수"], 1)
        self.assertEqual(self.p[("주", "2026-11-16")]["cover"], TP.COVER_EMPTY)
        self.assertTrue(self.p[("주", "2026-11-16")]["coverText"].startswith("비었음 · "))

    def test_sheet_rows_round_trip(self):
        rows = TP.rows(self.tp)
        self.assertEqual(len(TP.HEADER), len(rows[0]))
        body = rows[:22]
        self.assertEqual([r[0] for r in body], ["일"] * 14 + ["주"] * 8)
        self.assertEqual(rows[22], [""] * len(TP.HEADER), "빈 줄 뒤 읽는 법")
        self.assertTrue(rows[23][0].startswith("읽는 법"))
        col = {h: i for i, h in enumerate(TP.HEADER)}
        today = body[0]
        self.assertEqual((today[col["구현 끝"]], today[col["검수"]], today[col["결함 수정"]], today[col["유형 없음"]]), (1, 2, 1, 1))
        self.assertEqual(body[12][col["재검수"]], "", "모름은 빈칸")
        lines = today[col["사건"]].split("\n")
        self.assertIn("검수 · web/c · %s · 유형 없음" % iso(kt(2026, 12, 19, 0, 1)), lines)
        # 「문서 · 영상」처럼 가운뎃점이 든 유형도 줄 끝이라 되읽힘
        wk = body[14][col["사건"]].split("\n")
        ln = next(x for x in wk if "board/d" in x and x.startswith("검수"))
        p = ln.split(" · ")
        self.assertEqual((p[0], p[1], " · ".join(p[3:])), ("검수", "board/d", "문서 · 영상"))

    def test_summary_and_repo_filter(self):
        s = TP.summary(self.tp)
        self.assertIn("12-19(토)", s)
        self.assertIn("12-14 ~ 12-20", s)
        s2 = TP.summary(self.tp, repo="web")
        today = next(l for l in s2.splitlines() if "12-19(토)" in l)
        self.assertEqual(today.split()[1:7], ["0", "0", "1", "0", "0", "0"])
        # 한글은 터미널에서 두 칸 — 머리글과 줄의 「|」가 같은 칸에 온다(글자 수로 맞추면 밀림)
        rows = [l for l in s.splitlines() if " | " in l]
        self.assertEqual(len({TP._w(l.split(" | ")[0]) for l in rows}), 1, rows[:3])


class RunOnceThroughputTest(unittest.TestCase):
    """run_once: 스냅숏 throughput · 시트 「처리 현황」 탭(보호 · 머리글 · 읽는 법) · 처리 현황이 실패해도 「통계」는 그대로."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.gitsb = H.GitSandbox(self.env.root).__enter__()
        self.repo = H.make_repo(self.env.root, "board")
        H.commit_all(self.repo, "main")
        wt = os.path.join(self.env.root, "wt-a")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/a", wt)
        H.write_change(wt, "a", "에이", record="# 기록\n\n- 한 일\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-05 10:00\n")
        H.commit_all(wt, "a")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.logs = []
        os.makedirs(config.STATE_DIR, exist_ok=True)
        save_json(config.events_file(), {"version": 1, "processed": {"x": {"kind": "accept", "key": "board/z", "sentAt": "2026-12-01T09:00:00+09:00"}}})

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def test_snapshot_and_sheet_tab(self):
        self.assertIn(TAB_THROUGHPUT, TABS)
        self.assertEqual(HEADERS[TAB_THROUGHPUT], TP.HEADER)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW)
        tp = load_json(config.SNAPSHOT_FILE, {})["throughput"]
        self.assertEqual(tp["today"], "2026-12-05")
        ev = [x for x in tp["events"] if x["key"] == "board/a"]
        self.assertEqual([(x["kind"], x["day"]) for x in ev], [("구현 끝", "2026-12-05")])
        g = self.client.grid(TAB_THROUGHPUT)
        self.assertEqual(g[0], TP.HEADER)
        self.assertEqual(g[1][:3], ["일", "12-05(토)", "2026-12-05"])
        self.assertEqual(g[1][TP.HEADER.index("구현 끝")], 1)
        self.assertTrue(self.client.sheets[TAB_THROUGHPUT]["protected"], "수집기만 씀")
        self.assertTrue(any(r and str(r[0]).startswith("읽는 법") for r in g))
        # CLI(읽기만)
        p = subprocess.run([sys.executable, os.path.join(config.COLLECTOR_DIR, "collect.py"), "throughput", "--repo", "board"],
                           env=dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("12-05(토)", p.stdout)
        p = subprocess.run([sys.executable, os.path.join(config.COLLECTOR_DIR, "collect.py"), "throughput", "--json"],
                           env=dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR), stdout=subprocess.PIPE, text=True)
        self.assertEqual(json.loads(p.stdout)["days"], 14)

    def test_failure_keeps_stats_and_old_tab(self):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW)
        before = self.client.grid(TAB_THROUGHPUT)
        orig = TP.build
        TP.build = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("시험"))
        try:
            run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=H.NOW + DAY)
        finally:
            TP.build = orig
        self.assertTrue(any("처리 현황 실패" in x for x in self.logs))
        self.assertEqual(self.client.grid(TAB_STATS)[1][0], "board/a", "「통계」는 그대로 씀")
        self.assertEqual(self.client.grid(TAB_THROUGHPUT), before, "못 낸 회차에는 지난번 처리 현황을 지우지 않음")
        self.assertNotIn("throughput", load_json(config.SNAPSHOT_FILE, {}))


if __name__ == "__main__":
    unittest.main()
