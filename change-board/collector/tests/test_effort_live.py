"""(v1.44) 구현 중에 지금까지 일한 시간 — 기다린 구간(겹침 · 여러 번 · 걸려 있음) · 보류와 재생 · 조용함 · 뒤로 간 시각 · 1분마다 달라지지 않는 칸 · 회차."""
import json
import os
import unittest

import helpers as H
from changeboard import config, effort as E, effort_live as L, progress, waits
from changeboard.core import iso, to_epoch

T0 = int(H.NOW)
M = 60
KEY = "app/one"


def ask(a, b=None, answer=None, change=KEY, **kw):
    return dict({"change": change, "at": iso(T0 + a * M), "answer": answer or ("고름" if b is not None else "기다림"), "answeredAt": None if b is None else iso(T0 + b * M), "handledAt": None}, **kw)


def moves(a, b, every=5):
    return [T0 + m * M for m in range(a, b + 1, every)]


class LiveTest(unittest.TestCase):
    def run_(self, now, stamps, asks=(), holds=None, waited=(), run=None):
        self.run = L.step(run if run is not None else {}, KEY, stamps, asks, holds or {}, list(waited), T0 + now * M)
        return self.run["show"]

    def worked(self, now, *a, **kw):
        s = self.run_(now, *a, **kw)
        return (s["work"] if "work" in s else T0 + now * M - to_epoch(s["from"])) / M, s.get("why")

    def test_running_says_only_when_it_would_have_started(self):
        a, b = self.run_(12, moves(0, 10)), self.run_(13, moves(0, 10))
        self.assertEqual((a, b), ({"from": iso(T0)},) * 2, "가는 동안 값이 1분마다 달라지면 시트를 회차마다 다시 쓴다")

    def test_an_open_ask_stops_the_clock_even_while_the_agent_goes_on(self):
        for now, stamps in ((20, moves(0, 10)), (40, moves(0, 40)), (600, moves(0, 10))):
            self.assertEqual(self.worked(now, stamps, [ask(10)]), (10, "답"))

    def test_an_answer_goes_on_from_where_it_stopped(self):
        # 밤새 기다린 답 — 답한 때부터 다시 줄고, 에이전트가 아직 움직이기 전이어도 멈춘 것으로 보지 않는다
        self.assertEqual(self.worked(603, moves(0, 10), [ask(10, 600)]), (13, None))
        self.assertEqual(self.worked(620, moves(0, 10) + moves(605, 620), [ask(10, 600)]), (30, None))
        self.assertEqual(self.worked(620, moves(0, 10) + moves(605, 620), [ask(10, None, "취소", handledAt=iso(T0 + 600 * M))]), (30, None), "거둔 물음도 거둔 때까지만")

    def test_overlapping_waits_are_taken_off_once(self):
        asks = [ask(10, 40), ask(20, 50), ask(25, 30), ask(70, 80)]
        self.assertEqual(self.worked(90, moves(0, 90), asks), (40, None))
        self.assertEqual(self.worked(60, moves(0, 60), [ask(10, 40), ask(20)]), (10, "답"), "하나라도 남아 있으면 서 있다")
        w = {"change": KEY, "mode": "wait", "at": iso(T0 + 35 * M), "closedAt": iso(T0 + 60 * M)}
        self.assertEqual(self.worked(90, moves(0, 90), asks, waited=[w, dict(w, mode="notify", at=iso(T0), closedAt=None), dict(w, change="app/two", closedAt=None)]), (30, None))
        self.assertEqual(self.worked(90, moves(0, 90), [ask(0, change="app/two")]), (90, None))

    def test_a_wait_before_the_first_move_takes_nothing(self):
        self.assertEqual(self.worked(30, moves(20, 30), [ask(0, 10), ask(15, 25)]), (5, None))
        self.assertEqual(self.worked(30, moves(20, 30), [ask(10)]), (0, "답"))
        self.assertIsNone(self.run_(30, []))

    def test_hold_is_remembered_after_it_is_released(self):
        run, at = {}, iso(T0 + 10 * M)
        self.assertEqual(self.worked(30, moves(0, 10), [ask(5, 8)], {"holds": {KEY: {"at": at}}}, run=run), (7, "보류"))
        self.assertEqual(self.worked(61, moves(0, 10), [ask(5, 8)], {"holds": {}, "released": {KEY: iso(T0 + 60 * M)}}, run=run), (8, None))
        self.assertEqual(self.worked(70, moves(0, 10) + moves(65, 70), [ask(5, 8)], {"holds": {}}, run=run), (17, None), "푼 기록이 지워져도 구간은 장부에 남는다")
        self.assertEqual(self.worked(80, moves(65, 80), [ask(5, 8), ask(75)], {"holds": {KEY: {"at": iso(T0 + 78 * M)}}}, run=run), (22, "보류"), "물음과 보류가 겹치면 먼저 선 때에서, 까닭은 보류로")
        self.assertEqual(self.worked(90, moves(65, 80), [ask(5, 8), ask(75)], {"released": {KEY: iso(T0 + 85 * M)}}, run=run), (22, "답"), "재생해도 답할 물음이 남아 있으면 서 있다")

    def test_long_silence_is_not_work(self):
        self.assertEqual(self.worked(40, moves(0, 10)), (40, None))
        self.assertEqual(self.worked(41, moves(0, 10)), (10, "조용"), "30분 넘게 움직임이 없으면 마지막 움직임까지만")
        self.assertEqual(self.worked(105, moves(0, 10) + moves(100, 105)), (15, None))
        self.assertEqual(self.worked(200, moves(0, 10), [ask(100)]), (10, "답"), "조용하던 중에 물으면 까닭은 답")

    def test_times_that_go_backwards(self):
        self.assertEqual(self.worked(20, moves(0, 20), [ask(15, 10)]), (20, None), "답한 때가 물은 때보다 앞서면 없는 것으로")
        self.assertEqual(self.worked(20, moves(0, 20), [ask(25)]), (20, "답"), "앞날의 물음은 지금부터")
        self.assertEqual(self.worked(10, moves(0, 10) + [T0 + 500 * M]), (10, None), "앞날의 움직임은 세지 않는다")
        self.assertIsNone(self.run_(-5, moves(0, 10)))
        run = {}
        self.worked(20, moves(0, 20), run=run)
        self.assertEqual(self.worked(10, moves(0, 20), run=run), (10, None), "맥의 시계가 뒤로 가도 음수가 되지 않는다")
        self.assertEqual(self.worked(20, moves(0, 20), [ask(5, 9, answeredAt="?", handledAt=None)]), (20, None))

    def test_a_trimmed_progress_file_keeps_what_was_counted(self):
        run = {}
        self.worked(100, moves(0, 100), run=run)
        self.assertEqual(self.worked(120, moves(90, 120), run=run), (120, None))
        self.assertEqual(self.run["spans"], [[T0, T0 + 120 * M]])

    def test_cells(self):
        self.assertEqual(L.cell({}), "")
        self.assertEqual(L.cell({"run": {"show": {"from": "t"}}}), "가는 중 · t")
        self.assertEqual(L.cell({"run": {"show": {"work": 61, "why": "답", "since": "t"}}}), "멈춤 · 61 · 답 · t")
        self.assertEqual(L.cell({"resultAt": "t", "run": {"show": {"from": "t"}}}), "끝", "첫 구현이 끝난 뒤에는 다시 세지 않는다")


class CycleTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        os.makedirs(config.STATE_DIR, exist_ok=True)
        with E.editing() as d:
            d["changes"].update({KEY: {}, "app/two": {}, "app/three": {}})

    def tearDown(self):
        self.env.__exit__()

    def cells(self, now, stats=(), **kw):
        opt = dict(stages={KEY: "구현 중", "app/two": "검토"}, events={k: [{"ts": T0, "tool": "Bash"}, {"ts": T0 - 9999, "tool": "doc"}] for k in (KEY, "app/two")}, asks=[])
        logs = []
        got = E.cycle(list(stats), T0 + now * M, logs.append, **dict(opt, **kw))[E.TAB]
        return {r[0]: r[E.HEADER.index("일한 시간")] for r in got}, logs

    def test_only_what_is_being_built(self):
        self.assertEqual(self.cells(5)[0], {KEY: "가는 중 · " + iso(T0), "app/two": "", "app/three": ""})
        done = [{"key": KEY, "title": "가", "stage": "구현 중", "firstResultAt": iso(T0 + 300)}]
        self.assertEqual(self.cells(6, done)[0][KEY], "끝")
        self.assertNotIn("run", E.load()["changes"][KEY])

    def test_unread_sources_keep_the_last_value(self):
        before = self.cells(5)[0][KEY]
        for miss in ("asks", "events", "stages"):
            self.assertEqual(self.cells(50, **{miss: None})[0][KEY], before)
        with open(config.waits_file(), "w") as f:
            f.write("{")
        got, logs = self.cells(50)
        self.assertEqual(got[KEY], before)
        self.assertTrue(any("일한 시간을 잇지 못함" in x for x in logs))
        self.assertRaises(waits.Broken, waits.load)

    def test_hold_file_reaches_the_card(self):
        with open(config.holds_file(), "w") as f:
            json.dump({"holds": {KEY: {"at": iso(T0 + 3 * M)}}}, f)
        want = "멈춤 · 180 · 보류 · " + iso(T0 + 3 * M)
        self.assertEqual(self.cells(9)[0][KEY], want)
        for bad in ("{", "[]", '{"holds": [1]}'):                 # 깨진 보류 기록을 「풀림」으로 읽지 않는다
            with open(config.holds_file(), "w") as f:
                f.write(bad)
            got, logs = self.cells(20)
            self.assertEqual(got[KEY], want, bad)
            self.assertTrue(any("보류 기록" in x for x in logs), bad)
        os.remove(config.holds_file())
        self.assertTrue(self.cells(21)[0][KEY].startswith("가는 중"))

    def test_a_broken_ask_file_is_not_an_answer(self):
        want = self.cells(9, asks=[ask(3)])[0][KEY]
        self.assertEqual(want, "멈춤 · 180 · 답 · " + iso(T0 + 3 * M))
        for bad in ("{", "[]", '{"items": [1]}'):
            with open(config.asks_file(), "w") as f:
                f.write(bad)
            got, logs = self.cells(20, asks=[])                                          # queues.load 는 깨진 파일을 빈 것으로 준다
            self.assertEqual(got[KEY], want, bad)
            self.assertTrue(any("승인 요청 기록" in x for x in logs), bad)

    def test_an_ask_tied_only_to_a_question_stops_its_change(self):
        a = ask(3, change=None, qa="Q-1")
        self.assertEqual(self.cells(9, asks=[a], qa={"items": {"Q-1": {"change": KEY}}})[0][KEY], "멈춤 · 180 · 답 · " + iso(T0 + 3 * M))
        self.assertTrue(self.cells(10, asks=[a], qa={"items": {"Q-1": {"change": "app/two"}}})[0][KEY].startswith("가는 중"))

    def test_an_unreadable_progress_file_keeps_the_last_value(self):
        before = self.cells(5)[0][KEY]
        p = os.path.join(config.progress_dir(), progress.file_name(KEY))
        os.makedirs(p)                                                                   # 있는데 읽히지 않는 것
        self.assertEqual(self.cells(50, events={})[0][KEY], before)
        self.assertEqual(self.cells(50, events={KEY: [{"ts": T0 + 49 * M, "tool": "doc"}]})[0][KEY], before, "문서 줄만 온 회차도 같다")
        os.rmdir(p)
        self.assertTrue(self.cells(50, events={})[0][KEY].startswith("멈춤"))


if __name__ == "__main__":
    unittest.main()
