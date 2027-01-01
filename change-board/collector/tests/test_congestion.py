import importlib.util
import os
import unittest

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "congestion.py")
spec = importlib.util.spec_from_file_location("congestion", P)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

VALS = {"board/low": {"ai": {"scores": {"user": 2, "time": 3, "risk": 2}}},
        "board/high": {"ai": {"scores": {"user": 8, "time": 3, "risk": 8}}, "po": {"scores": {"user": 13, "time": 8, "risk": 8}}},
        "board/high-more": {"ai": {"scores": {"user": 1, "time": 1, "risk": 1}}}}


def p(pid, ppid, et, cmd):
    return {"pid": pid, "ppid": ppid, "et": et, "cmd": cmd, "cpu": 0, "mb": 0}


R = "/bin/bash /x/reclock.sh run "


class T(unittest.TestCase):
    def state(self, *extra):
        ps = [p(1, 0, "10:00", R + "low-demo -- node a.js"),
              p(20, 0, "05:00", "/bin/zsh -c RECLOCK_LOCK=render reclock.sh run nar -- x"),
              p(2, 20, "05:00", R + "nar -- x"),
              p(3, 0, "01:05:00", R + "zzz -- y"),
              p(4, 0, "02:00", R + "high-ui -- y")] + list(extra)
        held = {"rec": {"name": "low-demo", "pid": 1, "since": 400}, "render": None}
        return C.gather(ps, held, {3: "~/w/change-board-low"}, VALS, list(VALS), 1000)

    def test_who_holds_and_who_waits_by_value(self):
        s = self.state()
        self.assertEqual((s["rec"]["held"]["key"], s["rec"]["held"]["sec"]), ("board/low", 600))
        self.assertEqual([(r["key"], r["bv"]) for r in s["rec"]["wait"]], [("board/high", 29), ("board/low", 7)])   # PO 점수가 먼저 · 작업 폴더로 앎
        self.assertEqual([(r["name"], r["key"], r["bv"]) for r in s["render"]["wait"]], [("nar", None, None)])     # 모르는 일은 모름으로

    def test_crowded_and_line(self):
        s = self.state()
        self.assertTrue(C.crowded(s["rec"]))            # 65분 기다린 일
        self.assertFalse(C.crowded(s["render"]))
        l = C.line(s)
        self.assertIn("board/high(BV 29 · 2분)", l)
        self.assertNotIn("렌더", l)
        self.assertEqual(C.line({"rec": {"held": None, "wait": []}}), "")

    def test_repeats_only_after_quiet_or_new_lock(self):
        s = self.state()
        self.assertTrue(C.fresh(s, {}, 1000))
        self.assertFalse(C.fresh(s, {"at": 900, "names": ["rec"]}, 1000))
        self.assertTrue(C.fresh(s, {"at": 900, "names": ["render"]}, 1000))
        self.assertTrue(C.fresh(s, {"at": 900, "names": ["rec"]}, 900 + C.QUIET))

    def test_lagging_in_progress(self):
        now = 1798599600.0                                      # 2026-12-30T12:00+09:00
        c = lambda key, at, last, **kw: dict({"key": key, "stage": "구현 중", "createdAt": "2026-12-30T%s:00+09:00" % at,
                                              "progress": {"lastAt": "2026-12-30T%s:00+09:00" % last}}, **kw)
        rows = [c("board/low", "08:00", "11:59"),                 # 예상 2시간을 넘김
                c("board/high", "11:00", "11:10"),                # 50분 움직임 없음
                c("board/ok", "11:00", "11:55"),
                c("board/held", "08:00", "08:10", hold={"at": "x"}),
                c("board/after", "08:00", "08:10", waits=[{"mode": "wait"}]),
                c("board/told", "08:00", "08:10", waits=[{"mode": "notify"}]),
                c("board/review", "08:00", "08:10", stage="검수 대기")]
        late = C.lagging(rows, {"board/low": 7200}, VALS, now)
        self.assertEqual([r["key"] for r in late], ["board/high", "board/low", "board/told"])
        self.assertTrue(C.fresh({}, {}, now, late))
        self.assertIn("「구현 중」 밀림 3건 — board/high(BV 29 · 60분)", C.line({}, late))
        self.assertEqual(C.line({}, late[:2]), "")

    def test_longest_name_wins_and_time(self):
        self.assertEqual(C.key_of("change-board-high-more", list(VALS)), "board/high-more")
        self.assertEqual(C.key_of("human-review-ui -- x", ["board/human-review-request"]), "board/human-review-request")
        self.assertIsNone(C.key_of("spec-map-x", ["board/spec-map-a", "board/spec-map-b"]))   # 둘이면 모름
        self.assertEqual((C.seconds("1-02:03:04"), C.seconds("05:06")), (93784, 306))


if __name__ == "__main__":
    unittest.main()
