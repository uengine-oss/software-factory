"""(v1.32) 비즈니스 가치 — 점수 꼴 · PO 점수는 AI 가 덮지 못함 · 받은 사건(역할 · 끝난 change) · 참여자 배분 · 회차가 기다리지 않음 · 다시 하기 상한 ·
「가치」 탭 · tools/value-score.py(가짜 claude): 참고할 점수를 줌 · 참고 key 확인 · 없으면 고정 예시 · 묶음 차례 · 이어 하기 · 고객 비공개 저장소.
임시 상태 폴더 · 임시 git 저장소 · 가짜 시트로만 돈다(진짜 모델을 부르지 않음)."""
import itertools
import json
import os
import subprocess
import sys
import textwrap
import threading
import time
import unittest

import helpers as H
from changeboard import config, events, filelock, roles, values
from changeboard.core import iso
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, QUEUE_TABS, TABS, load_json, save_json

T0 = H.NOW
TOOL = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "value-score.py")
S = lambda u, t, r: {"user": u, "time": t, "risk": r}      # noqa: E731
STATE = values.HEADER.index("상태")
WHY = {"user": "가", "time": "나", "risk": "다"}


def act(role, name, a="Accept"):
    return {"role": role, "name": name, "act": a, "at": None}


def stat(key, stage="종료", **kw):
    return dict({"key": key, "repoShort": key.split("/")[0], "title": "제목 " + key, "stage": stage, "type": "개선", "createdAt": iso(T0 - 9e5), "endedAt": iso(T0 - 1e5),
                 "requester": "채팅", "via": "채팅", "acts": []}, **kw)


def ch(key, stage="구현 중", **kw):
    return dict({"key": key, "stage": stage, "title": "제목 " + key, "docs": {"proposal": True}, "createdAt": iso(T0 - 9e5)}, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        os.makedirs(config.STATE_DIR, exist_ok=True)

    def tearDown(self):
        self.env.__exit__()

    def vals(self):
        return values.load()["values"]

    def ai(self, key, s, **kw):
        with values.editing() as d:
            values.set_ai(d, key, s, WHY, [], kw.pop("now", T0), **kw)
            d["values"][key].setdefault("stage", "종료")

    def po(self, key, s, now=T0):
        with values.editing() as d:
            return values.set_po(d, key, s, "피오", now)


class ScoreTest(Base):
    def test_only_fibonacci_1_to_21(self):
        self.assertEqual(values.parse("user=1 time=21 risk=13"), S(1, 21, 13))
        for bad in ("", "user=4 time=1 risk=1", "user=34 time=1 risk=1", "user=0 time=1 risk=1", "user=1 time=1", "time=1 user=1 risk=1",
                    "user=1 time=1 risk=1 x=2", "user=-1 time=1 risk=1", "user=1.0 time=1 risk=1"):
            self.assertIsNone(values.parse(bad), bad)
        for bad in (S(True, 1, 1), S("3", 1, 1), S(1.0, 1, 1), S(None, 1, 1), None, []):
            self.assertIsNone(values.check(bad))

    def test_ai_never_replaces_po(self):
        self.ai("r/a", S(1, 1, 1))
        self.assertTrue(self.po("r/a", S(8, 3, 5), T0 + 1))
        self.assertFalse(self.po("r/a", S(8, 3, 5), T0 + 2))
        for i in range(3):
            self.ai("r/a", S(21, 21, 21), now=T0 + 10 + i)
        e = self.vals()["r/a"]
        self.assertEqual(values.current(e), (S(8, 3, 5), values.PO))
        self.assertEqual(e["ai"]["scores"], S(21, 21, 21), "비교 자료로만")
        self.assertEqual([(x["side"], x["who"], x["from"], x["to"]) for x in e["log"]],
                         [("AI 채점", "AI", None, S(1, 1, 1)), ("PO 확정", "피오", S(1, 1, 1), S(8, 3, 5))])

    def test_broken_ledger_is_left_alone(self):
        for text in ("{", "[]", '{"values": {"r/a": 3}}'):
            with open(values.path(), "w") as f:
                f.write(text)
            with self.assertRaises(values.Broken):
                values.cycle([ch("r/a")], [], T0)
            with open(values.path()) as f:
                self.assertEqual(f.read(), text)

    def test_concurrent_edits_are_all_kept(self):
        ts = [threading.Thread(target=self.po, args=("r/%d" % i, S(1, 1, 1))) for i in range(12)]
        [t.start() for t in ts], [t.join() for t in ts]
        self.assertEqual(len(self.vals()), 12)


def fix(**kw):
    return dict({"is": True, "why": "고침", "new": None, "newWhy": "", "urgent": ""}, **kw)


class ReworkTest(Base):
    """(v1.34) 재작업 · 오류 수정은 약 절반 — 셈은 values.settle 한 곳."""
    def put(self, key, s, rework=None, chain=(), at=0, stage="종료"):
        with values.editing() as d:
            d["values"].setdefault(key, {}).update(chain=list(chain), stage=stage, createdAt=iso(T0 + at))
            values.set_ai(d, key, s, WHY, [], T0, rework=rework or fix(**{"is": False}))

    def settle(self):
        with values.editing() as d:
            return values.settle(d, T0 + 60)

    def bv(self, key):
        return values.bv(values.current(self.vals()[key])[0])

    def test_half_on_the_scale(self):
        for full in itertools.product(values.FIB, repeat=3):
            got = values.fit(tuple(x / 2 for x in full), 63, full)
            want = sum(full) / 2
            self.assertTrue(want * 0.8 <= values.bv(got) <= max(3, want + 1.5), (full, got))
            self.assertTrue(all(got[k] <= full[i] for i, k in enumerate(values.KEYS)), (full, got))
        self.assertEqual(values.fit((4, 4, 4), 24), S(3, 3, 5), "한 항목만 푹 꺼지지 않는다")

    def test_new_work_keeps_its_score(self):
        self.put("r/a", S(8, 5, 13))
        self.assertEqual(self.vals()["r/a"]["ai"]["scores"], S(8, 5, 13))
        self.assertEqual(values.row("r/a", self.vals()["r/a"])[-1], "")

    def test_rework_is_half_of_the_original_not_of_itself(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(8, 13, 8), fix(), ["r/a"], 1)
        self.assertEqual(self.bv("r/b"), 11)
        self.assertEqual(self.vals()["r/b"]["ai"]["full"], S(8, 13, 8))
        s = self.vals()["r/b"]["ai"]["scores"]
        self.assertGreaterEqual(s["time"], max(s["user"], s["risk"]), "항목 비율은 이 일의 것")
        self.assertEqual(values.row("r/b", self.vals()["r/b"])[-1], "고침 · r/a · 24 · 0\n낮추기 전 · 8,13,8\n까닭 · 고침")

    def test_link_survives_when_the_original_leaves_the_stats(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(8, 8, 8), fix(), ["r/a"], 1)
        self.put("r/c", S(8, 8, 8), fix(**{"is": False}), ["r/b", "r/a"], 2)
        b = {"key": "r/b", "stage": "종료", "createdAt": iso(T0 + 1), "follows": "r/a", "followsKind": "same-problem"}
        c = {"key": "r/c", "stage": "종료", "createdAt": iso(T0 + 2), "follows": "r/b"}

        def run(*stats):
            with values.editing() as d:
                values.step(d, [], list(stats))
                values.settle(d, T0 + 60)
            return [self.bv("r/b"), self.bv("r/c")], self.vals()["r/c"]["chain"]
        self.assertEqual(run(dict(b, chain=[]), dict(c, chain=["r/b"])), ([11, 11], ["r/b", "r/a"]), "원래 change 만 365일이 지나 빠짐")
        self.assertEqual(run(dict(c, chain=[])), ([11, 11], ["r/b", "r/a"]), "사이의 것도 빠짐")
        self.assertEqual(run(dict(c, chain=[], follows=None)), ([11, 24], []), "사람이 이음을 풂")
        self.assertEqual(run(dict(c, chain=[], followsKind="related")), ([11, 24], []))

    def test_small_fix_of_a_big_feature_is_not_raised(self):
        self.put("r/a", S(21, 13, 21))
        self.put("r/b", S(2, 1, 1), fix(), ["r/a"], 1)
        self.assertEqual(self.bv("r/b"), 4)

    def test_chain_uses_the_root_and_never_adds_up_over_it(self):
        self.put("r/a", S(8, 3, 13))
        for i, k in enumerate("bcdef"):
            self.put("r/" + k, S(8, 8, 8), fix(), ["r/" + x for x in reversed("abcdef"[:i + 1])], i + 1)
        self.assertEqual([self.bv("r/" + k) for k in "bcdef"], [11, 11, 3, 3, 3], "반씩 거듭 줄지 않고, 다 나눠 쓴 뒤에는 눈금의 가장 낮은 값")

    def test_odd_original_is_not_exceeded(self):
        self.put("r/a", S(8, 2, 13))
        self.put("r/b", S(8, 8, 8), fix(), ["r/a"], 1)
        self.put("r/c", S(8, 8, 8), fix(), ["r/a"], 2)
        self.assertLessEqual(self.bv("r/b") + self.bv("r/c"), 23)
        self.assertGreaterEqual(self.bv("r/b") + self.bv("r/c"), 22)

    def test_original_that_is_itself_a_fix_is_not_halved_twice(self):
        self.put("r/a", S(8, 8, 5), fix())
        for i, k in enumerate("bcd"):
            self.put("r/" + k, S(8, 8, 8), fix(), ["r/a"], i + 1)
        self.assertEqual([self.bv("r/" + k) for k in "abcd"], [11, 10, 3, 3], "기준은 낮추기 전 21, 원래 것의 몫까지 더해 21")
        self.po("r/a", S(2, 2, 2))
        self.settle()
        self.assertEqual([self.bv("r/" + k) for k in "bcd"], [3, 3, 3], "PO 가 정한 점수가 기준이면 그 절반")

    def test_new_part_is_added_on_top(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(13, 5, 8), fix(new=S(5, 2, 2), newWhy="한 번에 받기"), ["r/a"], 1)
        self.assertEqual(self.bv("r/b"), 21)
        self.put("r/c", S(8, 8, 8), fix(), ["r/a"], 2)
        self.assertEqual(self.bv("r/c"), 11, "새 몫은 원래 점수를 나눠 쓴 것으로 치지 않는다")
        self.assertIn("새 몫 · 5,2,2 · 한 번에 받기", values.row("r/b", self.vals()["r/b"])[-1])

    def test_fix_of_an_old_feature_is_half_of_itself(self):
        self.put("r/a", S(8, 8, 5), fix())
        self.assertIn(self.bv("r/a"), (10, 11))
        self.assertTrue(values.row("r/a", self.vals()["r/a"])[-1].startswith("고침 · 옛 기능\n낮추기 전 · 8,8,5"))

    def test_outage_keeps_its_score_with_the_reason(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(13, 21, 8), fix(urgent="아무도 로그인하지 못함"), ["r/a"], 1)
        self.assertEqual(self.bv("r/b"), 42)
        text = values.row("r/b", self.vals()["r/b"])[-1]
        self.assertIn("예외 · 아무도 로그인하지 못함", text)
        self.assertIn("고침 · r/a · 24 · 0", text, "예외여도 앞 작업은 남는다")
        self.put("r/c", S(8, 8, 8), fix(), ["r/b", "r/a"], 2)
        self.assertEqual((self.bv("r/c"), self.vals()["r/c"]["ai"]["from"]["spent"]), (11, 0), "예외는 원래 값을 나눠 쓰지 않는다")
        self.put("r/d", S(8, 8, 8), fix(urgent="자료를 잃음"))
        self.assertIn("고침 · 옛 기능", values.row("r/d", self.vals()["r/d"])[-1])

    def test_the_link_decides_even_when_the_model_says_new(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(8, 8, 8), None, ["r/a"], 1)
        self.assertEqual(self.bv("r/b"), 11)
        self.assertTrue(values.row("r/b", self.vals()["r/b"])[-1].endswith("까닭 · 앞 작업을 고치는 change 로 이어져 있음"))

    def test_dropped_or_unscored_original_does_not_count(self):
        self.put("r/a", S(21, 21, 21), stage="버림")
        self.put("r/b", S(8, 8, 8), fix(), ["r/a"], 1)
        self.assertEqual(self.bv("r/b"), 11)
        self.assertNotIn("from", self.vals()["r/b"]["ai"])
        self.put("r/c", S(8, 8, 8), fix(), ["r/none"], 1)
        self.assertEqual(self.bv("r/c"), 11)

    def test_po_changes_the_original_and_rework_follows_without_asking(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(8, 8, 8), fix(), ["r/a"], 1)
        self.po("r/a", S(3, 2, 3))
        self.assertEqual(self.settle(), ["r/b"])
        self.assertEqual(self.bv("r/b"), 4)
        self.assertEqual(self.vals()["r/b"]["log"][-1]["to"], self.vals()["r/b"]["ai"]["scores"])
        self.assertEqual(self.settle(), [], "바뀐 것이 없으면 이력도 늘지 않는다")

    def test_po_score_on_rework_is_never_touched(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(8, 8, 8), None, (), 1)
        self.po("r/b", S(13, 13, 13))
        log = self.vals()["r/b"]["log"]
        with values.editing() as d:
            d["values"]["r/b"]["chain"] = ["r/a"]
            values.set_rework(d, "r/b", fix(), T0)
        e = self.vals()["r/b"]
        self.assertEqual((values.current(e), e["log"]), ((S(13, 13, 13), values.PO), log))
        self.assertEqual(values.bv(e["ai"]["scores"]), 11, "AI 의견만 낮춰진다")

    def test_scores_from_before_are_left_until_judged(self):
        self.put("r/a", S(8, 3, 13))
        with values.editing() as d:
            d["values"]["r/b"] = {"stage": "종료", "chain": ["r/a"], "ai": {"scores": S(8, 8, 8), "at": iso(T0), "why": {}, "refs": []}}
        self.assertEqual(self.settle(), [])
        self.assertEqual(self.bv("r/b"), 24)
        with values.editing() as d:
            values.set_rework(d, "r/b", fix(), T0)
        self.assertEqual(self.bv("r/b"), 11)

    def test_cycle_picks_up_a_new_link(self):
        self.put("r/a", S(8, 3, 13))
        self.put("r/b", S(8, 8, 8), None, (), 1)
        self.assertEqual(self.bv("r/b"), 24)
        values.cycle([], [stat("r/a"), stat("r/b", chain=["r/a"])], T0)
        self.assertEqual(self.bv("r/b"), 11)


class EventTest(Base):
    PEOPLE = {"po@x.invalid": {"name": "피오", "roles": ["po"]}, "p2@x.invalid": {"name": "둘째", "roles": ["po"]}, "ar@x.invalid": {"name": "아키", "roles": ["architect", "uiux", "sales", "cs"]}}

    def send(self, who, key, text, changes=(), tab=None, **kw):
        row = [iso(T0 + self.n), who, key, "value", text, "", ""]
        self.n += 1
        p = events.Processor([{"short": "r", "repo": None, "paths": []}], list(changes), now=T0 + self.n, gate=roles.Gate(self.PEOPLE), **kw)
        out = p.run([] if tab else [row], sales_rows=[row] if tab else None)
        if not kw.get("dry_run"):
            p.save()
        return out[0][1][0][1]

    def setUp(self):
        super().setUp()
        self.n = 0

    def test_two_owners_in_a_row_last_wins_and_both_are_logged(self):
        self.ai("r/a", S(8, 5, 13))
        self.send("po@x.invalid", "r/a", "user=13 time=5 risk=13")
        self.send("p2@x.invalid", "r/a", "user=8 time=8 risk=13")
        e = values.load()["values"]["r/a"]
        self.assertEqual(values.current(e), (S(8, 8, 13), values.PO))
        self.assertEqual([x["who"] for x in e["log"]][-2:], ["피오", "둘째"])

    def test_role_is_enforced_by_the_collector(self):
        self.ai("r/a", S(2, 2, 2))
        c = [ch("r/a")]
        self.assertEqual(self.send("ar@x.invalid", "r/a", "user=8 time=3 risk=5", c), "거절: 역할 없음(po)")
        self.assertIn("거절: 역할 없음", self.send("no@x.invalid", "r/a", "user=8 time=3 risk=5", c))
        self.assertIn("거절", self.send("po@x.invalid", "r/a", "user=8 time=3 risk=5", c, tab="sales"))
        self.assertEqual(values.current(self.vals()["r/a"]), (S(2, 2, 2), values.AI))
        self.assertEqual(self.send("po@x.invalid", "r/a", "user=8 time=3 risk=5", c), "BV 16(PO 확정) — 2,2,2 → 8,3,5")
        self.assertEqual(self.send("po@x.invalid", "r/a", "user=8 time=3 risk=5", c), "그대로 — 이미 BV 16(PO 확정)")
        self.assertEqual(self.vals()["r/a"]["po"]["who"], "피오")
        self.assertNotIn("@", json.dumps(self.vals()))

    def test_bad_scores_are_refused(self):
        self.assertEqual(self.send("po@x.invalid", "r/a", "user=4 time=3 risk=5", [ch("r/a")]), values.BAD_SCORES)
        self.assertEqual(self.vals(), {})

    def test_any_stage_even_after_leaving_the_board(self):
        for i, st in enumerate(("proposal 검토", "검수 대기", "종료", "버림")):
            self.assertIn("PO 확정", self.send("po@x.invalid", "r/s%d" % i, "user=1 time=1 risk=2", [ch("r/s%d" % i, st)]))
        self.ai("r/old", S(1, 1, 1))
        self.assertIn("1,1,1 → 1,1,2", self.send("po@x.invalid", "r/old", "user=1 time=1 risk=2"))
        self.assertEqual(self.send("po@x.invalid", "r/none", "user=1 time=1 risk=2"), "실패: 모르는 change")

    def test_dry_run_changes_nothing(self):
        self.assertIn("BV 4", self.send("po@x.invalid", "r/a", "user=1 time=1 risk=2", [ch("r/a")], dry_run=True))
        self.assertEqual(self.vals(), {})


class PeopleTest(unittest.TestCase):
    def test_everyone_once_and_no_agents(self):
        e = stat("r/a", requester="하윤", via="대시보드", acts=[
            act("등록", "하윤", "요청"), act("PO", "하윤"), act("비즈니스", "하윤", "spec 승인"), act("아키텍트", "가람", "design 승인"), act("피드백", "가람", "이슈"),
            act("PO", "나루", "마케팅"), act("PO", "나루", "홍보 안 함"), act("PO", "채팅"), act("PO", "알 수 없음"), act("피드백", "오케스트레이터", "피드백")])
        self.assertEqual(values.people_weights(e), {"가람": 1, "하윤": 1})

    def test_source_labels_are_not_people(self):
        for via, who in (("채팅", "채팅"), ("음성", "음성"), ("그 밖", "채팅 화면 녹화"), (None, "알 수 없음")):
            self.assertEqual(values.people_weights(stat("r/a", requester=who, via=via, acts=[act("등록", who, "요청")])), {})

    def test_shares_add_up_to_the_total(self):
        names = ["가", "나", "다", "라", "마", "바", "사"]
        total, by, unknown = 0, {}, 0
        for i in range(500):
            n = values.bv(S(values.FIB[i % 7], values.FIB[i // 7 % 7], values.FIB[i // 49 % 7]))
            w = values.people_weights(stat("r/%d" % i, acts=[act("PO", x) for x in names[:i % 8]]))
            total += n
            for k, x in w.items():
                by[k] = by.get(k, 0) + n * x / sum(w.values())
            unknown += 0 if w else n
        self.assertAlmostEqual(sum(by.values()) + unknown, total, places=6)


class CycleTest(Base):
    def setUp(self):
        super().setUp()
        self.woke, self.orig = [], values.wake
        values.wake = lambda log=None: self.woke.append(1)
        os.environ["CHANGEBOARD_VALUE_AUTO"] = "on"

    def tearDown(self):
        values.wake = self.orig
        super().tearDown()

    def test_open_changes_with_a_proposal_only(self):
        cs = [ch("r/a"), ch("r/b", docs={"proposal": False}), ch("r/c", "종료"), ch("r/d", "버림")]
        rows = values.cycle(cs, [stat(c["key"], c["stage"]) for c in cs], T0)
        self.assertEqual([(r[0], r[STATE]) for r in rows], [("r/a", "채점 기다림")])
        self.assertEqual(self.woke, [1])
        values.cycle([ch("r/a", "종료")], [stat("r/a")], T0)
        self.assertEqual(values.due(values.load(), T0), ["r/a"], "매기기 전에 끝나도 매긴다")
        self.ai("r/a", S(1, 1, 1))
        values.cycle(cs, [], T0)
        self.assertEqual(len(self.woke), 2, "매긴 것은 다시 깨우지 않는다")

    def test_dropped_before_scoring_is_forgotten(self):
        values.cycle([ch("r/a")], [stat("r/a", "구현 중")], T0)
        self.assertEqual(values.cycle([ch("r/a", "버림")], [stat("r/a", "버림")], T0), [])

    def test_tries_are_spaced_and_stop(self):
        values.cycle([ch("r/a")], [], T0)
        t, n = T0, 0
        while n < 20 and values.due(values.load(), t):
            with values.editing() as d:
                values.set_failed(d, "r/a", "시간 초과", t)
            self.assertEqual(values.due(values.load(), t + 60), [], "곧바로 다시 하지 않는다")
            t, n = t + 86400, n + 1
        self.assertEqual(n, values.TRIES)
        self.assertEqual(values.rows(values.load())[0][STATE], "채점 못 함 · 시간 초과")

    def test_ended_value_outlives_the_people_ledger(self):
        self.ai("r/a", S(8, 3, 5))
        values.cycle([], [stat("r/a", acts=[act("PO", "하윤")])], T0)
        r = dict(zip(values.HEADER, values.cycle([], [], T0 + 400 * 86400)[0]))
        self.assertEqual((r["단계"], r["BV"], r["끝난 때"], r["참여자"], r["정한 쪽"]), ("종료", 16, iso(T0 - 1e5), "하윤 · 1", "AI 채점"))


class RunOnceTest(Base):
    """수집기 한 회차 끝까지 — 탭 · 스냅숏 · 사건 · 느린 채점기를 기다리지 않음."""

    def setUp(self):
        super().setUp()
        self.gitsb = H.GitSandbox(self.env.root).__enter__()
        self.repo = H.make_repo(self.env.root, "board")
        H.write_change(self.repo, "one", "첫 일")
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client, self.logs = H.FakeSheets(), []

    def tearDown(self):
        self.gitsb.__exit__()
        super().tearDown()

    def run_(self, t):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + t)
        g = self.client.grid(values.TAB)
        return {r[0]: dict(zip(g[0], r)) for r in g[1:] if r and r[0]}

    def test_tab_and_snapshot(self):
        self.assertIn(values.TAB, TABS)
        self.assertIn(values.TAB, QUEUE_TABS)
        self.assertEqual(self.run_(0)["board/one"]["상태"], "채점 기다림")
        self.assertEqual(self.client.grid(values.TAB)[0], HEADERS[values.TAB])
        self.ai("board/one", S(8, 3, 5))
        r = self.run_(60)["board/one"]
        self.assertEqual((str(r["BV"]), r["정한 쪽"], r["제목"]), ("16", "AI 채점", "첫 일"))
        self.assertEqual(load_json(config.SNAPSHOT_FILE, {})["values"][0]["BV"], 16)

    def test_broken_ledger_keeps_the_tab_and_the_cycle(self):
        self.ai("board/one", S(8, 3, 5))
        self.run_(0)
        with open(values.path(), "w") as f:
            f.write("{")
        self.assertEqual(str(self.run_(60)["board/one"]["BV"]), "16")
        self.assertTrue(any("비즈니스 가치 처리 실패" in x for x in self.logs))

    def test_a_slow_scorer_does_not_hold_the_cycle(self):
        slow = os.path.join(self.env.root, "slow.py")
        with open(slow, "w") as f:
            f.write("import time; time.sleep(4)")
        orig, seen = subprocess.Popen, []

        def popen(args, **kw):
            if isinstance(args, list) and any("value-score.py" in str(a) for a in args):
                seen.append((args, kw))
                args = [sys.executable, slow]
            return orig(args, **kw)
        os.environ["CHANGEBOARD_VALUE_AUTO"] = "on"
        values.subprocess.Popen = popen
        try:
            t = time.time()
            self.run_(0)
            took = time.time() - t
        finally:
            values.subprocess.Popen = orig
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0][-1], "--auto")
        self.assertTrue(seen[0][1].get("start_new_session") or os.name == "nt")
        self.assertLess(took, 4)
        values._WORKERS.pop().wait()

    def test_no_second_scorer_while_one_runs(self):
        with filelock.held(values.run_lock()):
            values.wake()
        self.assertEqual(values._WORKERS, [])


FAKE = r'''
import json, os, sys, time
d = os.path.dirname(os.path.abspath(__file__))
scn = json.load(open(os.path.join(d, "scenario.json")))
p = sys.stdin.read()
pool, ask = p.split("## 이미 점수가 매겨진 change")[1].split("## 채점할 change") if "## 판단할 change" not in p else ("", p.split("## 판단할 change")[1].split("## 규칙")[0])
js = lambda t: [json.loads(x) for x in t.splitlines() if x.startswith("{") and '"key": "<' not in x]
pool, ask = js(pool), js(ask.split("## 답")[0])
with open(os.path.join(d, "calls.jsonl"), "a") as f:
    f.write(json.dumps({"pool": pool, "ask": ask, "prompt": p}, ensure_ascii=False) + "\n")
n = sum(1 for _ in open(os.path.join(d, "calls.jsonl")))
if scn.get("killScorer"):
    os.kill(os.getppid(), 9); sys.exit(1)
if scn.get("fail") or scn.get("failAt") == n:
    print(json.dumps({"is_error": True, "result": "usage limit"})); sys.exit(1)
out = []
for a in ask:
    o = {"key": a["key"], "user": 3, "time": 1, "risk": 2, "why": {"user": "a@b.com 이 원함", "time": "급하지 않음", "risk": "바탕"},
         "refs": [{"key": x["key"], "why": "비슷하게 매김"} for x in pool[:5]], "rework": {"is": False, "why": "새 일", "new": None, "urgent": ""}}
    o.update(scn.get(a["key"], {}))
    out.append(o)
print(json.dumps({"result": json.dumps({"scores": out}, ensure_ascii=False), "is_error": False, "total_cost_usd": 0.01}))
'''


class ToolTest(Base):
    def setUp(self):
        super().setUp()
        self.d = os.path.join(self.env.root, "fake")
        os.makedirs(self.d)
        with open(os.path.join(self.d, "claude.py"), "w") as f:
            f.write(textwrap.dedent(FAKE))
        self.scenario({})

    def scenario(self, d):
        with open(os.path.join(self.d, "scenario.json"), "w") as f:
            json.dump(d, f)

    def make(self, *keys, **kw):
        """proposal 이 있는 change 들 — 저장소 r(보통) · p(고객 비공개)."""
        for k in keys:
            short, name = k.split("/")
            H.write_change(os.path.join(self.env.root, short), name, "제목 " + name)
        save_json(config.SNAPSHOT_FILE, {"changes": [], "stats": [stat(k, kw.get("stage", "종료")) for k in keys]})
        with open(os.path.join(self.d, "repos.json"), "w") as f:
            json.dump({"repos": [{"short": "r", "paths": [os.path.join(self.env.root, "r")]},
                                 {"short": "p", "paths": [os.path.join(self.env.root, "p")], "customer_private": True}]}, f)

    def tool(self, *args):
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR, CHANGEBOARD_REPOS=os.path.join(self.d, "repos.json"),
                   VALUE_CLAUDE="%s %s" % (sys.executable, os.path.join(self.d, "claude.py")), VALUE_NOW=str(T0), VALUE_RUNS_DIR=os.path.join(self.d, "runs"))
        r = subprocess.run([sys.executable, TOOL] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def calls(self):
        try:
            with open(os.path.join(self.d, "calls.jsonl"), encoding="utf-8") as f:
                return [json.loads(x) for x in f]
        except OSError:
            return []

    def test_scored_changes_are_given_per_item_with_po_first(self):
        self.make("r/new", "r/a", "r/b")
        self.ai("r/a", S(3, 2, 1))
        self.po("r/b", S(13, 8, 5))
        self.assertEqual(self.tool("--keys", "r/new")[0], 0)
        c = self.calls()[0]
        self.assertEqual([(x["key"], x["user"], x["time"], x["risk"], x["by"]) for x in c["pool"]], [("r/b", 13, 8, 5, "PO"), ("r/a", 3, 2, 1, "AI")])
        self.assertIn("가장 단순한 문구 수정", c["prompt"], "고정 기준 예시는 늘 함께")
        e = self.vals()["r/new"]["ai"]
        self.assertEqual(e["refs"], [{"key": "r/b", "scores": S(13, 8, 5), "side": "PO 확정", "why": "비슷하게 매김"},
                                     {"key": "r/a", "scores": S(3, 2, 1), "side": "AI 채점", "why": "비슷하게 매김"}])
        self.assertNotIn("a@b.com", json.dumps(e), "까닭의 메일은 가린다")
        r = dict(zip(values.HEADER, values.row("r/new", self.vals()["r/new"])))
        self.assertEqual(r["참고한 change"].split("\n")[0], "r/b · 13,8,5 · PO · 비슷하게 매김")

    def test_made_up_and_self_references_are_dropped(self):
        self.make("r/new", "r/a", "r/unscored")
        self.ai("r/a", S(3, 2, 1))
        self.ai("r/new", S(1, 1, 1))
        self.scenario({"r/new": {"refs": [{"key": k, "why": "x", "user": 21} for k in ("r/new", "r/ghost", "r/unscored", "r/a", "r/a")] + ["r/a", None]}})
        self.assertEqual(self.tool("--keys", "r/new")[0], 0)
        self.assertNotIn("r/new", [x["key"] for x in self.calls()[0]["pool"]])
        self.assertEqual([(x["key"], x["scores"]) for x in self.vals()["r/new"]["ai"]["refs"]], [("r/a", S(3, 2, 1))])

    def test_nothing_similar_means_fixed_examples_only(self):
        self.make("r/new")
        self.assertEqual(self.tool("--keys", "r/new")[0], 0)
        self.assertIn("고정 기준 예시로만", self.calls()[0]["prompt"])
        self.assertEqual(self.vals()["r/new"]["ai"]["refs"], [])

    def test_bad_scores_from_the_model_are_not_stored(self):
        self.make("r/a", "r/b")
        self.scenario({"r/a": {"user": 4}})
        self.assertEqual(self.tool("--keys", "r/a,r/b")[0], 1)
        self.assertNotIn("ai", self.vals()["r/a"])
        self.assertEqual(self.vals()["r/a"]["tries"], 1)
        self.assertEqual(self.vals()["r/b"]["ai"]["scores"], S(3, 1, 2))

    @unittest.skipIf(os.name == "nt", "SIGKILL 없음")
    def test_a_scorer_killed_while_asking_still_counts_as_a_try(self):
        self.make("r/a")
        values.cycle([ch("r/a")], [], T0)
        self.scenario({"killScorer": True})
        self.assertNotEqual(self.tool("--auto")[0], 0)
        self.assertEqual(self.vals()["r/a"]["tries"], 1)
        self.assertEqual(values.due(values.load(), T0 + 60), [], "다음 회차에 곧바로 다시 부르지 않는다")
        self.assertEqual(values.due(values.load(), T0 + 601), ["r/a"])

    def test_po_score_survives_rescoring(self):
        self.make("r/a")
        self.po("r/a", S(13, 8, 5))
        self.tool("--keys", "r/a")
        self.tool("--all")
        self.assertEqual(values.current(self.vals()["r/a"]), (S(13, 8, 5), values.PO))

    def test_all_goes_batch_by_batch_and_resumes(self):
        keys = ["r/c%02d" % i for i in range(9)]
        self.make(*keys)
        self.scenario({"failAt": 2})
        code, out = self.tool("--all", "--batch", "3")
        self.assertEqual(code, 1, out)
        cs = self.calls()
        self.assertEqual([len(c["ask"]) for c in cs], [3, 3, 3])
        self.assertEqual([len(c["pool"]) for c in cs], [0, 3, 3], "앞 묶음에서 매긴 점수를 뒤 묶음이 참고한다")
        self.assertEqual({x["key"] for x in cs[1]["pool"]}, {x["key"] for x in cs[0]["ask"]})
        self.scenario({})
        self.assertEqual(self.tool("--all", "--batch", "3")[0], 0)
        self.assertEqual(len(self.calls()), 4, "못 매긴 묶음만 이어서")
        self.assertEqual({k for k, e in self.vals().items() if e.get("ai")}, set(keys))
        self.tool("--all")
        self.assertEqual(len(self.calls()), 4, "다 매긴 뒤에는 부르지 않는다")

    def test_all_compares_the_first_ones_again(self):
        self.make(*["r/c%02d" % i for i in range(36)])
        self.assertEqual(self.tool("--all", "--batch", "12")[0], 0)
        cs = self.calls()
        first = {x["key"] for x in cs[0]["ask"]}
        again = {x["key"] for c in cs[3:] for x in c["ask"]}
        self.assertTrue(first <= again)
        self.assertEqual(len(cs[3]["pool"]), 24, "자기 묶음은 뺀 모두")
        self.assertTrue(self.vals()[sorted(first)[0]]["ai"]["refs"])

    def test_all_stops_after_failures_in_a_row_and_dry_run_asks_nothing(self):
        self.make(*["r/c%02d" % i for i in range(12)])
        self.assertIn("채점할 change 12건", self.tool("--all", "--dry-run")[1])
        self.assertEqual((self.calls(), self.vals()), ([], {}))
        self.scenario({"fail": True})
        code, out = self.tool("--all", "--batch", "2")
        self.assertEqual((code, len(self.calls())), (1, 3), out)

    def test_private_repo_never_shares_a_question(self):
        self.make("r/a", "r/b", "p/x", "p/y")
        self.ai("r/a", S(3, 2, 1))
        self.ai("p/x", S(5, 5, 5))
        self.assertEqual(self.tool("--all")[0], 0)
        for c in self.calls():
            self.assertEqual(len({x["key"][0] for x in c["pool"] + c["ask"]}), 1)

    def test_auto_takes_only_due_ones_and_one_at_a_time(self):
        self.make("r/a", "r/b", stage="구현 중")
        values.cycle([ch("r/a")], [], T0)
        with filelock.held(values.run_lock()):
            self.assertEqual(self.tool("--auto")[0], 3)
        self.assertEqual(self.tool("--auto")[0], 0)
        self.assertEqual([x["key"] for c in self.calls() for x in c["ask"]], ["r/a"])
        self.tool("--auto")
        self.assertEqual(len(self.calls()), 1)

    def link(self, key, *chain):
        s = load_json(config.SNAPSHOT_FILE, {})
        next(e for e in s["stats"] if e["key"] == key)["chain"] = list(chain)
        save_json(config.SNAPSHOT_FILE, s)

    def test_scoring_gives_the_original_and_lowers_rework(self):
        self.make("r/a", "r/b", "r/c")
        self.ai("r/a", S(8, 3, 13))
        self.link("r/b", "r/a")
        self.scenario({"r/b": {"user": 8, "time": 8, "risk": 8, "rework": {"is": True, "why": "같은 문제", "new": None, "urgent": ""}}})
        self.assertEqual(self.tool("--keys", "r/b,r/c")[0], 0)
        ask = {x["key"]: x for x in self.calls()[0]["ask"]}
        self.assertEqual({k: ask["r/b"]["fixes"][k] for k in ("key", "user", "time", "risk")}, dict(S(8, 3, 13), key="r/a"))
        self.assertNotIn("fixes", ask["r/c"])
        self.assertEqual(values.bv(self.vals()["r/b"]["ai"]["scores"]), 11)
        self.tool("--keys", "r/c")
        self.assertEqual({x["key"]: x["user"] + x["time"] + x["risk"] for x in self.calls()[1]["pool"]}["r/b"], 24, "참고 목록에는 낮추기 전 점수")
        self.assertEqual({x["key"]: x["scores"] for x in self.vals()["r/c"]["ai"]["refs"]}["r/b"], S(8, 8, 8), "까닭과 어긋나지 않게 모델이 본 점수를 남긴다")

    def test_an_answer_without_the_judgement_is_not_stored(self):
        self.make("r/a", "r/b", "r/c")
        self.scenario({"r/a": {"rework": None}, "r/b": {"rework": {"is": "yes"}}, "r/c": {"rework": {"is": True, "new": {"user": 4, "time": 1, "risk": 1}}}})
        self.assertEqual(self.tool("--all")[0], 1)
        self.assertEqual([k for k, e in self.vals().items() if e.get("ai")], [])

    def test_private_original_is_not_shown_to_another_room(self):
        self.make("p/x", "r/b")
        self.ai("p/x", S(8, 3, 13))
        self.link("r/b", "p/x")
        self.assertEqual(self.tool("--keys", "r/b")[0], 0)
        self.assertNotIn("p/x", self.calls()[0]["prompt"])

    def test_rework_pass_only_lowers_fixes_and_resumes(self):
        self.make("r/a", "r/b", "r/c", "r/d")
        for k in "abcd":
            self.ai("r/" + k, S(8, 3, 13))
        self.po("r/d", S(13, 13, 13))
        self.link("r/b", "r/a")
        yes = {"rework": {"is": True, "why": "고침", "new": None, "urgent": ""}}
        self.scenario({"r/b": yes, "r/d": yes, "r/c": {"rework": None}})
        before = self.vals()
        self.assertIn("판단할 change 4건", self.tool("--rework", "--dry-run")[1])
        self.assertEqual((self.calls(), self.vals()), ([], before))
        code, out = self.tool("--rework")
        self.assertEqual(code, 1, out)
        self.assertIn("| r/b | 24 (8 · 3 · 13) | 12 (", out)
        self.assertIn("창출한 가치(종료) 111 → 99", out)
        self.assertIn("낮춘 change 1건 · PO 가 정한 1건은 그대로", out)
        v = self.vals()
        self.assertEqual(v["r/a"]["ai"]["scores"], S(8, 3, 13))
        self.assertEqual(v["r/d"]["po"], before["r/d"]["po"])
        self.scenario({})
        self.assertEqual(self.tool("--rework")[0], 0)
        self.assertEqual([x["key"] for x in self.calls()[1]["ask"]], ["r/c"], "못 한 것만 이어서")

    def test_dropped_and_missing_proposals_are_skipped(self):
        self.make("r/a")
        s = load_json(config.SNAPSHOT_FILE, {})
        s["stats"] += [stat("r/gone"), stat("r/drop", "버림")]
        save_json(config.SNAPSHOT_FILE, s)
        code, out = self.tool("--all")
        self.assertEqual((code, set(self.vals())), (0, {"r/a"}))
        self.assertIn("proposal 없음 1", out)
        self.assertEqual(self.tool("--keys", "r/nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
