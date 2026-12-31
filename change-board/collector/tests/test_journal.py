"""(2026-12-30 dashboard-journal-panel) 저널의 소식 — 때를 아는 것만 · 단계 왕복 추리기 · 결과물을 처음 본 때 · 비공개 · 시트 칸."""
import json
import os
import unittest

import helpers as H
from changeboard import config, journal, people, questions, sheet

T = H.NOW
MIN, HOUR, DAY = 60, 3600, 86400


def rows(*xs):
    """[(몇 분 전, 단계[, 검수 요청 줄이 몇 분 전])] → people._hist_rows 와 같은 꼴"""
    return [(T - x[0] * MIN, x[1], T - x[2] * MIN if len(x) > 2 else None) for x in xs]


def res(*xs):
    return {"items": [dict({"kind": k, "src": s, "id": i, "name": n}, **({"old": True} if old else {})) for k, s, i, n, old in xs], "fixed": [], "none": ""}


def change(key="notes/a", **kw):
    return dict({"key": key, "results": res()}, **kw)


class Stages(unittest.TestCase):
    def names(self, *xs):
        return [(int((T - t) / MIN), n) for t, n in journal.stages(rows(*xs))]

    def test_only_changes_worth_reading(self):
        self.assertEqual(self.names((90, "접수"), (80, "proposal 검토"), (70, "구현 중"), (30, "검수 대기", 31), (5, "스펙 반영 대기", 31), (4, "종료", 31)),
                         [(80, "proposal 검토"), (31, "검수 대기"), (5, "반영됨")])

    def test_back_and_forth_is_one_news_per_request(self):
        self.assertEqual(self.names((90, "구현 중"), (60, "검수 대기", 60), (50, "병합 실패", 60), (45, "검수 대기", 60), (40, "병합 실패", 60), (20, "검수 대기", 21), (10, "병합 실패", 21), (5, "종료", 21), (3, "구현 중", 21), (2, "종료", 21)),
                         [(60, "검수 대기"), (50, "병합 실패"), (21, "검수 대기"), (10, "병합 실패"), (5, "반영됨")])

    def test_the_first_line_only_says_since_when_we_know(self):
        self.assertEqual(self.names((90, "종료")), [])
        self.assertEqual(self.names((90, "검수 대기")), [])
        self.assertEqual(self.names((90, "검수 대기", 95)), [(95, "검수 대기")])
        self.assertEqual(self.names(), [])


class Cycle(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.addCleanup(self.env.__exit__)
        self.repos = [{"short": "notes", "repo": None, "paths": []}, {"short": "shut", "repo": None, "paths": [], "customer_private": True}]
        self.said = []

    def put(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def run_(self, c, now=T):
        cs = c if isinstance(c, list) else [c]
        journal.cycle(cs, self.repos, now, self.said.append)
        return cs[0]["news"]

    def test_results_get_the_time_we_first_saw_them(self):
        demo, more = ("video", "yt", "demoVideo01", "데모", False), ("doc", "document", "docdocdoc01", "설명서", False)
        self.assertEqual(self.run_(change(results=res(demo)))["items"], [], "처음 보는 change 의 것은 언제 나왔는지 모름")
        two = change(results=res(demo, more))
        self.assertEqual(self.run_(two, T + HOUR)["items"], [{"at": people.iso(T + HOUR), "kind": "결과물", "ref": "문서:document:docdocdoc01", "name": "설명서"}])
        again = self.run_(change(results=res(demo, more)), T + 5 * HOUR)["items"]
        self.assertEqual([x["at"] for x in again], [people.iso(T + HOUR)], "다음 회차에도 처음 본 때 그대로")
        # 다시 찍으면 새 글, 밀려난 것도 그때 그대로 · record 에서 지우면 사라짐
        new = ("video", "yt", "demoVideo02", "데모", False)
        got = self.run_(change(results=res(new, demo[:4] + (True,), more[:4] + (True,))), T + 6 * HOUR)["items"]
        self.assertEqual([x["ref"] for x in got], ["영상:yt:demoVideo02", "문서:document:docdocdoc01"])
        self.assertEqual([x["ref"] for x in self.run_(change(results=res(new)), T + 7 * HOUR)["items"]], ["영상:yt:demoVideo02"])

    def test_unreadable_record_keeps_what_we_know(self):
        self.run_(change())
        self.run_(change(results=res(("video", "yt", "demoVideo01", "데모", False))), T + HOUR)
        self.assertEqual(self.run_(change(results=None), T + 2 * HOUR)["items"], [])
        self.assertEqual(len(self.run_(change(results=res(("video", "yt", "demoVideo01", "데모", False))), T + 3 * HOUR)["items"]), 1)

    def test_pictures_newest_first_once_each_and_capped(self):
        files = {"shots/p%02d.png" % i: {"id": "progresspic%02d" % i, "at": T - i * MIN} for i in range(20)}
        files["old.png"] = {"id": "progressold01", "at": T - 15 * DAY}
        files["wait.png"] = {"sig": "아직 못 올림"}
        self.put(os.path.join(config.progress_dir(), "uploads.json"), {"notes/a": {"files": files}})
        self.run_(change())
        got = self.run_(change(results=res(("image", "drive", "progresspic03", "같은 그림", False), ("image", "drive", "resultpic0001", "앞뒤 010-1234-5678", False))), T + MIN)["items"]
        self.assertEqual(len(got), journal.MAX_PICS)
        self.assertEqual([x["ref"] for x in got[:3]], ["resultpic0001", "progresspic00", "progresspic01"])
        self.assertEqual(sum(x["ref"] == "progresspic03" for x in got), 1)
        self.assertNotIn("1234", got[0]["name"])
        self.assertEqual(got[1]["name"], "p00.png")

    def test_customer_repository_says_only_that_it_is_private(self):
        self.put(os.path.join(config.progress_dir(), "uploads.json"), {"shut/a": {"files": {"고객 화면.png": {"id": "secretpic0001", "at": T}}}})
        cs = [change("shut/a"), change("gone/b"), change()]
        self.run_(cs)
        self.assertEqual([c["news"] for c in cs], [{"private": True, "items": []}, {"private": True, "items": []}, {"items": []}], "등록이 풀린 저장소도 모르는 것이라 닫는다")
        self.assertEqual(journal.cell(cs[0]), "shut/a · 비공개")
        with open(journal.file(), encoding="utf-8") as f:
            self.assertNotIn("shut", f.read())

    def test_cell(self):
        c = change()
        self.assertEqual(journal.cell(c), "", "못 만든 것은 빈칸 — 화면이 싣지 않는다")
        self.run_(c)
        self.assertEqual(journal.cell(c), "notes/a · 소식 0")
        self.put(people.stages_file(), {"version": 1, "changes": {"notes/a": {"seen": people.iso(T), "log": [[people.iso(T - HOUR), "구현 중", ""], [people.iso(T - MIN), "검수 대기", people.iso(T - 2 * MIN)]]}}})
        self.run_(change(results=res(("video", "yt", "demoVideo01", "데모", False))), T)
        self.run_(c)
        self.assertEqual(journal.cell(c), "notes/a · 소식 1\n%s · 단계 · 검수 대기" % people.iso(T - 2 * MIN))
        self.assertEqual(sheet.HEADERS[sheet.TAB_CHANGES][-1], "소식")

    def test_one_broken_change_does_not_stop_the_others(self):
        cs = [change("notes/bad", results={"items": [{}]}), change()]
        self.run_(cs)
        self.assertEqual([c["news"] for c in cs], [None, {"items": []}])
        self.assertIn("notes/bad", self.said[0])

    def test_ledger_is_written_only_when_something_changed_and_forgets(self):
        self.run_(change())
        before = os.stat(journal.file()).st_mtime_ns
        self.run_(change(), T + MIN)
        self.assertEqual(os.stat(journal.file()).st_mtime_ns, before)
        self.run_(change("notes/b"), T + (journal.FORGET_DAYS + 2) * DAY)
        with open(journal.file(), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)["changes"]), ["notes/b"])

    def test_pictures_keep_their_post_when_more_arrive_or_the_first_is_gone(self):
        from changeboard import progress
        path = os.path.join(config.progress_dir(), progress.UPLOADS)
        up = lambda *xs: self.put(path, {"notes/a": {"files": {"%s.png" % i: {"id": i, "at": T - m * MIN} for i, m in xs}}})
        got = lambda now=T: [(x["ref"], x.get("group") or x["ref"]) for x in self.run_(change(), now)["items"]]
        up(("shotAAAAAAA", 50), ("shotBBBBBBB", 30), ("shotZZZZZZZ", 300))
        self.assertEqual(got(), [("shotBBBBBBB", "shotAAAAAAA"), ("shotAAAAAAA", "shotAAAAAAA"), ("shotZZZZZZZ", "shotZZZZZZZ")])
        up(("shotAAAAAAA", 50), ("shotBBBBBBB", 30), ("shotCCCCCCC", 2))
        self.assertEqual(got()[0], ("shotCCCCCCC", "shotAAAAAAA"), "더 붙어도 같은 글")
        up(("shotBBBBBBB", 30), ("shotCCCCCCC", 2))
        self.assertEqual(got(), [("shotCCCCCCC", "shotAAAAAAA"), ("shotBBBBBBB", "shotAAAAAAA")], "첫 사진이 빠져도 같은 글")
        with open(path, "w", encoding="utf-8") as f:
            f.write("{")
        self.assertEqual(got(), [], "사진 장부를 못 읽은 회차")
        up(("shotBBBBBBB", 30), ("shotCCCCCCC", 2))
        self.assertEqual(got()[0], ("shotCCCCCCC", "shotAAAAAAA"), "그 뒤에도 같은 글")
        up()
        pic = lambda i: ("image", "drive", i, "결과", False)
        self.run_(change(results=res(pic("shotBBBBBBB"))), T)
        led = lambda: json.load(open(journal.file(), encoding="utf-8"))["changes"]["notes/a"]["groups"]
        was = led()
        self.run_(change(results=None), T)
        self.assertEqual(led(), was, "record 를 못 읽은 회차에는 묶음을 고쳐 쓰지 않는다")
        up(("shotBBBBBBB", 30), ("shotCCCCCCC", 2))
        self.put(journal.file(), {"version": 1, "changes": {"notes/a": {"results": {}, "groups": {"shotBBBBBBB": "shotAAAAAAA"}}}})
        c = change()
        self.run_(c)
        self.assertIn(" · 사진 · shotCCCCCCC:shotAAAAAAA · ", journal.cell(c))

    def test_unreadable_ledger_is_not_overwritten(self):
        demo = ("video", "yt", "demoVideo01", "데모", False)
        self.run_(change(results=res()))
        self.run_(change(results=res(demo)), T + HOUR)
        with open(journal.file(), encoding="utf-8") as f:
            kept = f.read()
        with open(journal.file(), "w", encoding="utf-8") as f:
            f.write(kept[:30])
        self.assertEqual(self.run_(change(results=res(demo)), T + 2 * HOUR)["items"], [])
        with open(journal.file(), encoding="utf-8") as f:
            self.assertEqual(f.read(), kept[:30], "읽지 못한 장부를 빈 것으로 덮어쓰지 않는다")
        self.assertTrue(any("장부" in x for x in self.said))
        with open(journal.file(), "w", encoding="utf-8") as f:
            f.write(kept)
        self.assertEqual(self.run_(change(results=res(demo)), T + 3 * HOUR)["items"][0]["at"], people.iso(T + HOUR))


class PrivateAsk(unittest.TestCase):
    def test_the_sheet_tells_the_screen_to_leave_it_out(self):
        self.assertTrue(json.loads(questions.data_cell({"id": "A-1", "origin": "question", "answer": "고름", "private": True, "choices": []}))["private"])
        self.assertEqual(json.loads(questions.data_cell({"id": "A-1", "private": True})), {"v": 1, "private": True})
        self.assertNotIn("private", questions.data_cell({"id": "A-1", "origin": "question", "answer": "고름", "choices": []}))
        self.assertEqual(questions.data_cell({"id": "A-1"}), "")


if __name__ == "__main__":
    unittest.main()
