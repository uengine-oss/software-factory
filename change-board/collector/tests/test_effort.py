"""(v1.43) 예상 시간 · 모델과 생각 깊이 — 걸린 시간 재기(대화 기록) · 식(앞의 일로만 맞히기 · 더 나을 때만 바꾸기) · 고르기(사람이 앞섬) · 받은 사건 ·
「예상 시간」 · 「예상 식」 탭 · tools/effort.py(가짜 claude). 임시 상태 폴더 · 임시 git 저장소 · 가짜 시트로만 돈다(진짜 모델 · 진짜 대화 기록은 보지 않음)."""
import json
import math
import os
import random
import shlex
import subprocess
import sys
import textwrap
import unittest

import helpers as H
from changeboard import config, effort as E, effort_fit as F, effort_time as T, events, roles, walls
from changeboard.core import iso
from changeboard.runner import run_once
from changeboard.sheet import QUEUE_TABS, TABS, load_json

T0 = H.NOW
TOOL = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "effort.py")
FACTS = {"size": 3, "ui": True, "browser": True, "app": False, "data": False, "outside": False, "unknown": False, "docs": False, "langs": ["javascript"]}
ANSWER = {"facts": FACTS, "advice": {"model": "opus", "effort": "high", "why": "화면과 저장이 함께 바뀌어서"}, "similar": [{"key": "app/p1", "why": "화면이 비슷"}, {"key": "app/made-up", "why": "없는 일"}]}
OPEN = walls.Walls([])


def past(minutes, i=0, size=3, model="claude-opus-5-5", ok=True, **kw):
    end = T0 - (200 - i) * 7200
    return {"title": "지난 일 %d" % i, "stage": "종료", "type": "개선", "facts": dict(FACTS, size=size, **kw),
            "actual": {"min": minutes, "wait": 9, "start": iso(end - minutes * 60), "end": iso(end), "model": model, "effort": "high", "ok": ok}}


def history(n=80, noise=.25, slope=.4, seed=3, first=0, repo="app"):
    r, out = random.Random(seed), {}
    for i in range(first, first + n):
        s = r.randint(1, 5)
        out["%s/p%d" % (repo, i)] = past(round(math.exp(3 + slope * s + r.gauss(0, noise)), 1), i, s, ui=r.random() < .5, browser=r.random() < .5)
    return out


class TimeTest(unittest.TestCase):
    def read(self, *lines):
        env = H.TempEnv().__enter__()
        try:
            p = os.path.join(env.root, "a.jsonl")
            with open(p, "w") as f:
                f.write("깨진 줄\n" + "\n".join(json.dumps(x) for x in lines))
            return T.read(p, T.folder_names({"app/one", "app/two"}, [{"short": "app", "paths": ["/w/app"]}]))
        finally:
            env.__exit__()

    @staticmethod
    def say(t, text):
        return {"type": "user", "timestamp": iso(T0 + t), "message": {"content": text}}

    @staticmethod
    def ai(t, path=None, stop=None):
        return {"type": "assistant", "timestamp": iso(T0 + t), "effort": "high", "message": {"model": "claude-opus-5-5", "stop_reason": stop,
                                                                                         "content": [{"type": "tool_use", "input": {"file_path": path}}] if path else []}}

    @staticmethod
    def result(t):
        return {"type": "user", "timestamp": iso(T0 + t), "message": {"content": [{"type": "tool_result", "content": "x"}]}}

    def test_waiting_for_people_is_not_work(self):
        g = self.read(self.say(0, "/w/app-one 을 맡아 주세요"), self.ai(60, "/w/app-one/a.js"), self.result(600), self.ai(660, stop="end_turn"),
                      self.say(4000, "고쳐 주세요"), self.ai(4060), self.say(4100, "<task-notification>끝"), self.ai(4300))
        self.assertEqual(T.minutes(g["spans"]), round((660 + 300) / 60, 1))
        self.assertEqual((g["models"], g["efforts"], T.owner(g)), ({"claude-opus-5-5": 4}, {"high": 4}, "app/one"))

    def test_a_message_after_the_end_was_waited_for_but_not_one_sent_while_working(self):
        q = lambda t: {"type": "attachment", "timestamp": iso(T0 + t), "attachment": {"type": "queued_command", "prompt": "이것도"}}      # noqa: E731
        self.assertEqual(T.minutes(self.read(self.say(0, "a"), self.ai(60, stop="end_turn"), q(1200), self.ai(1260))["spans"]), 2.0)
        self.assertEqual(T.minutes(self.read(self.say(0, "a"), self.ai(60), q(1200), self.ai(1260))["spans"]), 21.0)

    def test_sleep_is_not_work_and_parallel_work_counts_once(self):
        self.assertEqual(T.minutes(self.read(self.say(0, "a"), self.ai(60), self.result(60 + T.GAP_MAX + 1), self.ai(T.GAP_MAX + 121))["spans"]), 2.0)
        self.assertEqual(T.minutes(T.merge([[0, 600], [300, 900], [2000, 2060]])), 16.0)

    def test_owner_needs_a_clear_majority(self):
        self.assertIsNone(T.owner({"hits": {"app/one": 5, "app/two": 5}, "ask": {"app/one": 1}}))
        self.assertEqual(T.owner({"hits": {"app/one": 1}, "ask": {"app/one": 1}}), "app/one")
        self.assertNotIn("one", T.folder_names({"app/one", "b/one"}, []), "두 저장소가 같은 이름을 쓰면 이름만으로 정하지 않는다")


class FitTest(unittest.TestCase):
    def rows(self, **kw):
        return E.lessons({"changes": history(**kw)}, OPEN)

    def test_regression_finds_the_slope_and_beats_the_median(self):
        f = E.learn(self.rows())
        self.assertEqual(f["kind"], "ridge")
        self.assertAlmostEqual(dict(zip(f["names"], f["w"][1:]))["size"], .4, delta=.07)
        self.assertLess(f["test"]["ridge"], f["test"]["median"])
        self.assertGreater(f["drop"]["size"], 0.05)

    def test_noise_only_keeps_the_median(self):
        f = E.learn(self.rows(noise=.6, slope=0, seed=11))
        self.assertEqual((f["kind"], f["drop"]), ("median", {}))
        self.assertGreaterEqual(f["test"]["ridge"], f["test"]["median"])

    def test_too_few_makes_no_formula(self):
        self.assertIsNone(E.learn(self.rows(n=F.FEW - 1)))

    def test_backtest_never_sees_the_future(self):
        rows = self.rows()
        before = {t["key"]: t["ridge"] for t in F.backtest(rows)}
        cut = sorted(rows, key=lambda r: r["end"])[60]
        for r in rows:                      # 뒤의 일을 엉뚱하게 바꿔도 앞의 예상은 그대로다
            if r["end"] >= cut["end"]:
                r["min"] = 9999
        after = {t["key"]: t["ridge"] for t in F.backtest(rows)}
        early = [r["key"] for r in rows if r["at"] < cut["end"] and r["key"] in before]
        self.assertGreater(len(early), 20)
        self.assertEqual([before[k] for k in early], [after[k] for k in early])
        self.assertNotIn(min(rows, key=lambda r: r["end"])["key"], before, "앞선 일이 모자라면 맞혀 보지 않는다")

    def test_a_running_job_does_not_teach(self):
        a, b = {"key": "a", "min": 10, "at": 0, "end": 100, "x": {}}, {"key": "b", "min": 10, "at": 50, "end": 200, "x": {}}
        self.assertEqual(F.backtest([a] * F.FEW + [b]), [], "맡긴 때에 아직 끝나지 않은 일로는 맞히지 않는다")

    def test_replace_only_when_better(self):
        d = {"changes": history(80)}
        E.refit(d, OPEN, T0)
        self.assertIn("모자라", E.refit(d, OPEN, T0), "새로 끝난 일이 없으면 견주지 않는다")
        d["changes"].update(history(30, first=80, seed=5))
        good = json.dumps(d["formula"])
        d["formula"]["w"][0] += 2.0        # 지금 식을 망가뜨리면 바뀌고
        E.refit(d, OPEN, T0)
        self.assertEqual((d["formula"]["no"], d["trials"][-1]["kept"]), (2, False))
        d["formula"] = json.loads(good)
        for k in list(d["changes"])[80:95]:        # 새로 배울 앞 절반이 엉뚱하면 그대로 둔다
            d["changes"][k]["actual"]["min"] = 2000
        self.assertIn("그대로", E.refit(d, OPEN, T0))
        self.assertEqual((d["formula"]["no"], d["trials"][-1]["kept"]), (1, True))

    def test_effort_is_left_out_while_it_moves_with_the_model(self):
        d = {"changes": history(60)}
        for i, e in enumerate(d["changes"].values()):
            if i % 2:
                e["actual"].update(model="claude-sonnet-5", effort="medium")
        rows = E.lessons(d, OPEN)
        self.assertTrue(E.tangled(rows))
        f = E.learn(rows)
        self.assertFalse([n for n in f["names"] if n.startswith("effort:")])
        self.assertTrue(f["left"][0].startswith("생각 깊이"))
        for i, r in enumerate(rows):
            r["x"] = {k: v for k, v in r["x"].items() if not k.startswith("effort:")}
            r["x"]["effort:" + ("low" if i % 4 < 2 else "high")] = 1
        self.assertFalse(E.tangled(rows))


class Base(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        os.makedirs(config.STATE_DIR, exist_ok=True)

    def tearDown(self):
        self.env.__exit__()


class LedgerTest(Base):
    def test_person_wins_and_can_go_back_to_ai(self):
        d = {"changes": {"r/a": {"advice": {"model": "opus", "effort": "high"}}}}
        self.assertTrue(E.set_pick(d, "r/a", E.parse_pick("model=fable ui=on"), "하윤", T0))
        self.assertFalse(E.set_pick(d, "r/a", {"model": "fable"}, "하윤", T0))
        c = E.chosen(d["changes"]["r/a"])
        self.assertEqual((c["model"], c["effort"], c["from"]), ("fable", "high", {"model": "사람", "effort": "추천"}))
        E.set_pick(d, "r/a", E.parse_pick("model=ai effort=ai ui=auto"), "하윤", T0)
        self.assertEqual(E.chosen(d["changes"]["r/a"])["model"], "opus")
        self.assertEqual(len(d["changes"]["r/a"]["picks"]), 2, "누가 언제 바꿨는지 남는다")

    def test_costly_values_only_by_hand(self):
        self.assertEqual(E.parse_pick("model=fable effort=max"), {"model": "fable", "effort": "max"})
        for bad in ({"model": "fable", "effort": "high"}, {"model": "opus", "effort": "max"}, {"model": "gpt", "effort": "high"}, {"model": "opus"}, None, []):
            self.assertIsNone(E.clean_advice(bad))
        for bad in ("", "model=gpt", "model=opus model=haiku", "model=opus 말", "size=3"):
            self.assertIsNone(E.parse_pick(bad), bad)

    def test_mock_first_rule(self):
        def m(mid, ui=True, **pick):
            return E.mock_first({"facts": dict(FACTS, ui=ui), "estimate": {"mid": mid}, "pick": pick})[0]
        self.assertEqual([m(60), m(70), m(300, ui=False), m(300, ui_="x"), m(None), m(10, ui=False)], [False, True, False, True, False, False])
        self.assertTrue(E.mock_first({"pick": {"ui": "on"}})[0])
        self.assertFalse(E.mock_first({"pick": {"ui": "off"}, "facts": FACTS, "estimate": {"mid": 500}})[0])
        os.environ["CHANGEBOARD_MOCK_MIN"] = "120"
        try:
            self.assertFalse(m(110))
        finally:
            del os.environ["CHANGEBOARD_MOCK_MIN"]

    def test_little_history_says_so(self):
        d = {"changes": dict(history(3), **{"app/new": {"facts": FACTS}, "app/raw": {}})}
        self.assertEqual(E.estimate(d, "app/new", OPEN, T0)["none"], "견줄 지난 일이 3건뿐")
        self.assertIn("읽지 못함", E.estimate(d, "app/raw", OPEN, T0)["none"])
        d["changes"].update(history(9))
        x = E.estimate(d, "app/new", OPEN, T0)
        self.assertEqual((x["basis"], x["n"]), ("few", 9))
        self.assertTrue(x["lo"] <= x["mid"] <= x["hi"])

    def test_private_work_never_reaches_another_room(self):
        wall = walls.Walls([{"short": "cust", "customer_private": True}])
        d = {"changes": dict(history(40), **history(20, repo="cust", seed=9))}
        d["changes"].update({"app/new": {"facts": FACTS}, "cust/new": {"facts": FACTS}})
        E.refit(d, wall, T0)
        self.assertEqual(d["formula"]["n"], 40)
        self.assertNotIn("cust", json.dumps([d["formula"]["points"], d["formula"]["names"]]))
        self.assertFalse([k for k, _ in E.pool(d, "app/new", wall) if k.startswith("cust/")])
        self.assertTrue(all(k.startswith("cust/") for k, _ in E.pool(d, "cust/new", wall)))

    def test_only_given_candidates_can_be_similar(self):
        c = [("app/p1", past(30))]
        got = E.clean_similar([{"key": "app/p1", "why": "a"}, {"key": "app/p1"}, {"key": "x/y"}, "글"], c)
        self.assertEqual([(g["key"], g["min"]) for g in got], [("app/p1", 30)])

    def test_row_leaves_no_dangling_separator(self):
        e = dict(past(74), pick={"model": "opus", "by": "하윤", "at": "t"}, advice={"model": "opus", "effort": "high", "why": ""})
        r = dict(zip(E.HEADER, E.row("app/x", e)))
        self.assertEqual((r["실제"], r["추천"], r["고름"]), ("74 · 9", "model=opus effort=high", "model=opus · 하윤 · t"))

    def test_broken_ledger_is_left_alone(self):
        for text in ("{", "[]", '{"changes": 3}'):
            with open(E.path(), "w") as f:
                f.write(text)
            with self.assertRaises(E.Broken):
                E.cycle([], T0)
            with open(E.path()) as f:
                self.assertEqual(f.read(), text)


class EventTest(Base):
    PEOPLE = {"po@x.invalid": {"name": "피오", "roles": ["po"]}, "ar@x.invalid": {"name": "아키", "roles": ["architect"]}}

    def send(self, who, key, kind, text, changes=(), **kw):
        p = events.Processor([{"short": "r", "repo": None, "paths": []}], list(changes), now=T0, gate=roles.Gate(self.PEOPLE), **kw)
        out = p.run([[iso(T0), who, key, kind, text, "", ""]])
        inbox = list(p.inbox)
        if not kw.get("dry_run"):
            p.save()
        return out[0][1][0][1], inbox

    def test_po_changes_it_on_the_card(self):
        c = [{"key": "r/a", "stage": "구현 중", "title": "가", "docs": {}}]
        self.assertEqual(self.send("ar@x.invalid", "r/a", "effort", "model=opus", c)[0], "거절: 역할 없음(po)")
        self.assertIn("정함", self.send("po@x.invalid", "r/a", "effort", "model=opus", c, dry_run=True)[0])
        self.assertEqual(E.load()["changes"], {})
        self.assertEqual(self.send("po@x.invalid", "r/a", "effort", "model=opus effort=max", c)[0], "정함 — model=opus effort=max")
        self.assertEqual(self.send("po@x.invalid", "r/a", "effort", "model=gpt", c)[0], E.BAD_PICK)
        self.assertEqual(self.send("po@x.invalid", "r/b", "effort", "model=opus", c)[0], "실패: 모르는 change")
        self.assertEqual(self.send("po@x.invalid", "r/a", "effort", "model=haiku", [dict(c[0], stage="종료")])[0], "거절: 끝난 change")
        self.assertEqual(E.load()["changes"]["r/a"]["pick"]["by"], "피오")

    def test_words_on_the_first_line_of_a_request(self):
        p = events.parse_propose("review=none model=opus effort=max ui=on\n\n달력 보기")
        self.assertEqual((p["pick"], p["text"], p["review"]), ({"model": "opus", "effort": "max", "ui": "on"}, "달력 보기", False))
        self.assertEqual(events.parse_propose("review=none\n\nmodel=opus 로 해 주세요")["pick"], {}, "글 안의 낱말은 고른 것이 아니다")
        self.assertEqual(events.parse_propose("review=none model=gpt\n\n가")["text"], "review=none model=gpt\n\n가", "모르는 낱말이면 첫 줄을 떼지 않는다")

    def test_first_line_with_the_same_box_twice_or_left_to_ai(self):
        self.assertEqual(events.parse_propose("review=none model=opus model=haiku\n\n가")["pick"], {})
        self.assertEqual(events.parse_propose("review=none model=ai ui=auto effort=low\n\n가")["pick"], {"effort": "low"})

    def test_request_pick_reaches_the_inbox_and_then_the_change(self):
        _, inbox = self.send("po@x.invalid", "r", "propose", "review=none model=fable ui=off\n\n가")
        line = [x for x in inbox if x["kind"] == "propose"][0]
        self.assertEqual((line["model"], line.get("effort"), line["ui"], line["text"]), ("fable", None, "off", "가"))
        d = E.load()
        fp = line["fp"]
        self.assertEqual(d["asked"][fp]["pick"], {"model": "fable", "ui": "off"})
        E.land(d, {}, T0, OPEN)
        self.assertNotIn("r/a", d["changes"])
        E.land(d, {fp: {"keys": ["r/a"]}}, T0, OPEN)
        self.assertEqual((d["changes"]["r/a"]["pick"]["model"], d["changes"]["r/a"]["pick"]["by"]), ("fable", "피오"))
        E.set_pick(d, "r/a", {"model": "haiku"}, "피오", T0)
        E.land(d, {fp: {"keys": ["r/a"]}}, T0, OPEN)
        self.assertEqual(d["changes"]["r/a"]["pick"]["model"], "haiku", "카드에서 고친 것을 되돌리지 않는다")

    def test_plain_request_and_broken_ledger(self):
        _, inbox = self.send("po@x.invalid", "r", "propose", "review=none\n\n가")
        self.assertEqual((inbox[-1].get("model"), os.path.exists(E.path())), (None, False))
        with open(E.path(), "w") as f:
            f.write("{")
        self.assertIn("접수", self.send("po@x.invalid", "r", "propose", "review=none model=opus\n\n나")[0], "장부가 깨져도 요청은 받는다")


FAKE = textwrap.dedent('''\
    import json, sys
    s = json.load(open(sys.argv[1]))
    prompt = sys.stdin.read()
    open(sys.argv[1] + ".calls", "a").write(json.dumps(prompt, ensure_ascii=False) + "\\n")
    if s.get("die"):
        sys.exit(1)
    a = s["answer"]
    if "learn" in s and "## change" in prompt:
        a = {"facts": [dict(s["learn"], key=json.loads(l)["key"]) for l in prompt.splitlines() if l.startswith('{"key": "app/')]}
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(a, ensure_ascii=False), "total_cost_usd": 0.01}))
    ''')


class ToolTest(Base):
    def setUp(self):
        super().setUp()
        self.gitsb = H.GitSandbox(self.env.root).__enter__()
        self.repo = H.make_repo(self.env.root, "app")
        self.cdir = os.path.join(self.repo, "openspec", "changes", "one")
        H.write_change(self.repo, "one", "첫 일")
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "app", "repo": None, "paths": [self.repo]}]
        self.rf, self.sc, self.fake = (os.path.join(self.env.root, x) for x in ("repos.json", "sc.json", "claude.py"))
        with open(self.rf, "w") as f:
            json.dump({"repos": self.repos}, f)
        H.write(self.fake, FAKE)
        self.tr = os.path.join(self.env.root, "transcripts")

    def tearDown(self):
        self.gitsb.__exit__()
        super().tearDown()

    def tool(self, *args, scn=None, **env):
        with open(self.sc, "w") as f:
            json.dump(scn or {"answer": ANSWER}, f)
        e = dict(os.environ, CHANGEBOARD_REPOS=self.rf, CHANGEBOARD_STATE_DIR=config.STATE_DIR, EFFORT_RUNS_DIR=os.path.join(self.env.root, "runs"), EFFORT_TRANSCRIPTS=self.tr,
                 EFFORT_NOW=str(T0), EFFORT_CLAUDE=" ".join(shlex.quote(x) for x in (sys.executable, self.fake, self.sc)), **env)
        r = subprocess.run([sys.executable, TOOL] + list(args), env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return r.returncode, r.stdout

    def seed(self, n=60):
        with E.editing() as d:
            d["changes"].update(history(n))
            E.refit(d, OPEN, T0)

    def test_guess_writes_the_estimate_and_show_tells_what_to_use(self):
        self.seed()
        code, out = self.tool("guess", self.cdir)
        self.assertEqual(code, 0, out)
        e = E.load()["changes"]["app/one"]
        self.assertEqual((e["advice"]["model"], [s["key"] for s in e["similar"]], e["estimate"]["basis"]), ("opus", ["app/p1"], "ridge"))
        with open(os.path.join(self.cdir, "record.md"), encoding="utf-8") as f:
            rec = f.read()
        self.assertIn("## 예상과 모델\n\n- 예상 · ", rec)
        self.assertEqual(self.tool("pick", "app/one", "model=haiku", "ui=on", "--who", "하윤")[0], 0)
        got = json.loads(self.tool("show", self.cdir, "--json")[1])
        self.assertEqual((got["model"], got["effort"], got["from"]["model"], got["mockFirst"]), ("haiku", "high", "사람", True))
        self.assertTrue(got["estimate"]["mid"])
        self.assertEqual(self.tool("pick", "app/one", "model=gpt", "--who", "하윤")[0], 2)

    def test_failed_guess_leaves_the_reason_and_the_defaults(self):
        self.seed()
        code, out = self.tool("guess", self.cdir, scn={"die": True, "answer": {}})
        self.assertEqual(code, 1, out)
        got = json.loads(self.tool("show", "app/one", "--json")[1])
        self.assertEqual((got["model"], got["from"]["model"], got["mockFirst"]), (None, "기본", False))
        self.assertIn("예상하지 못함", E.row("app/one", E.load()["changes"]["app/one"])[E.HEADER.index("상태")])

    def test_a_new_pick_keeps_the_estimate_before_it_and_never_rewrites_a_finished_one(self):
        self.seed()
        self.assertEqual(self.tool("guess", self.cdir)[0], 0)
        with E.editing() as d:
            first = dict(d["changes"]["app/one"]["estimate"], mid=999)
            d["changes"]["app/one"]["estimate"] = first
        self.assertEqual(self.tool("pick", "app/one", "model=haiku", "--who", "하윤")[0], 0)
        e = E.load()["changes"]["app/one"]
        self.assertEqual(e["was"], [first])
        self.assertNotEqual(e["estimate"]["mid"], 999)
        with E.editing() as d:
            d["changes"]["app/one"].update(resultAt=iso(T0 + 9), estimate=first)
        self.assertEqual(self.tool("pick", "app/one", "model=opus", "--who", "하윤")[0], 0)
        self.assertEqual(self.tool("guess", self.cdir)[0], 0)
        e = E.load()["changes"]["app/one"]
        self.assertEqual((e["estimate"], e["pick"]["model"]), (first, "opus"), "끝난 일은 카드에 보였던 예상 그대로")

    def test_finished_without_an_estimate_never_gets_one(self):
        self.seed()
        with E.editing() as d:
            d["changes"]["app/one"] = {"facts": FACTS, "resultAt": iso(T0), "actual": {"min": 25, "ok": True, "end": iso(T0)}}
            before = E.fit_rows(d)[0]
        self.assertEqual(self.tool("pick", "app/one", "model=haiku", "--who", "하윤")[0], 0)
        d = E.load()
        self.assertEqual((d["changes"]["app/one"]["pick"]["model"], d["changes"]["app/one"]["estimate"].get("mid"), E.fit_rows(d)[0]), ("haiku", None, before))

    def test_a_request_pick_that_lands_late_moves_the_estimate(self):
        self.seed()
        self.assertEqual(self.tool("guess", self.cdir)[0], 0)
        with E.editing() as d:
            d["changes"]["app/one"]["estimate"]["mid"] = 999
            E.ask_pick(d, "fp", {"model": "haiku"}, "하윤", T0)
            E.land(d, {"fp": {"key": "app/one"}}, T0, OPEN)
        self.assertNotEqual(E.load()["changes"]["app/one"]["estimate"]["mid"], 999)

    def test_time_that_could_not_be_measured_says_why(self):
        self.assertEqual(dict(zip(E.HEADER, E.row("app/one", {"actual": {"ok": "맡긴 기록이 없음"}})))["실제"], "? ·  · 맡긴 기록이 없음")

    def test_mock_remembers_the_original_file(self):
        """AI CTO 가 띄운 시안을 볼 때 이 맥의 원본을 먼저 찾는다 — 올린 때의 자리와 크기를 적어 둔다(aicto-sees-open-picture)."""
        import importlib.util
        from types import SimpleNamespace
        from unittest import mock

        spec = importlib.util.spec_from_file_location("effort_tool", TOOL)
        t = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(t)
        shot = os.path.join(self.env.root, "01 목록.png")
        H.write(shot, "그림")
        up = json.dumps({"files": [{"path": shot, "name": "1230-101010-01 목록.png", "url": "https://drive.google.com/file/d/mockpicture01/view"}]}, ensure_ascii=False)
        runs = [SimpleNamespace(returncode=0, stdout=up, stderr=""), SimpleNamespace(returncode=0, stdout="올림 · A-1230-01", stderr="")]
        with mock.patch.dict(os.environ, EFFORT_RUNS_DIR=os.path.join(self.env.root, "runs")), mock.patch.object(t, "key_of", return_value=("app/one", self.cdir)), mock.patch.object(t.subprocess, "run", side_effect=runs), mock.patch("builtins.print"):
            self.assertEqual(t.mock(self.cdir, "봐 주세요", [shot], "", self.repos), 0)
        [pic] = E.load()["changes"]["app/one"]["mock"]["pics"]
        st = os.stat(shot)
        self.assertEqual(pic, {"id": "mockpicture01", "name": "01 목록.png", "path": shot, "sig": [int(st.st_mtime), st.st_size]})

    def test_a_mock_already_shown_is_not_asked_again(self):
        self.seed()
        self.assertEqual(self.tool("pick", "app/one", "ui=on", "--who", "하윤")[0], 0)
        self.assertTrue(json.loads(self.tool("show", "app/one", "--json")[1])["mockFirst"])
        with E.editing() as d:
            d["changes"]["app/one"]["mock"] = {"ask": "A-1205-11", "at": iso(T0), "pics": []}
        got = json.loads(self.tool("show", "app/one", "--json")[1])
        self.assertEqual((got["mockFirst"], got["mockWhy"]), (False, "이미 올림 — A-1205-11"))

    def test_reasons_of_a_repo_kept_off_the_sheet(self):
        e = {"advice": {"model": "opus", "effort": "high", "why": "비밀 까닭"}, "similar": [{"key": "app/p", "min": 9, "title": "가", "why": "비밀 까닭"}]}
        said = lambda hush: str(E.rows({"changes": {"app/one": e}}, hush))
        self.assertIn("비밀 까닭", said(()))
        self.assertNotIn("비밀 까닭", said({"app"}))
        self.assertIn("model=opus effort=high", said({"app"}))

    def test_auto_goes_on_after_it_stopped_halfway(self):
        with E.editing() as d:
            d["changes"]["app/one"] = {"stage": "종료", "createdAt": iso(T0), "resultAt": iso(T0 + 1600), "actual": {"min": 25, "ok": True, "end": iso(T0 + 1600)}}
        self.assertEqual(E.due(E.load()), ["app/one"], "재기만 하고 멈춘 것")
        self.tool("auto", scn={"die": True, "answer": {}})
        self.assertEqual(E.due(E.load()), ["app/one"], "모델이 죽어도 다음에 이어서")
        self.tool("auto", scn={"answer": {}, "learn": FACTS})
        e = E.load()["changes"]["app/one"]
        self.assertEqual((e["facts"]["size"], e["actual"]["min"], E.due(E.load())), (3, 25, []))
        with E.editing() as d:
            d["changes"]["app/one"].update(facts=None, learnTries=3)
        self.assertEqual(E.due(E.load()), [], "세 번 못 읽으면 그만 깨운다")

    def test_auto_measures_learns_and_fits(self):
        path = os.path.join(self.tr, "p", "s", "subagents", "a.jsonl")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            for x in (TimeTest.say(0, "openspec/changes/one 을 맡아 주세요"), TimeTest.ai(600, "x"), TimeTest.result(1200), TimeTest.ai(1500, stop="end_turn")):
                f.write(json.dumps(x) + "\n")
        with E.editing() as d:
            d["changes"].update({"app/one": {"stage": "검수 대기", "createdAt": iso(T0 - 60), "resultAt": iso(T0 + 1600)}, "app/none": {"stage": "종료", "createdAt": iso(T0), "resultAt": iso(T0 + 9)}})
        self.assertEqual(E.due(E.load()), ["app/none", "app/one"])
        code, out = self.tool("auto", scn={"answer": {}, "learn": FACTS})
        self.assertEqual(code, 0, out)
        d = E.load()
        self.assertEqual((d["changes"]["app/one"]["actual"]["min"], d["changes"]["app/one"]["actual"]["ok"], d["changes"]["app/one"]["facts"]["size"]), (25.0, True, 3))
        self.assertEqual(d["changes"]["app/none"]["actual"]["ok"], "맡긴 기록이 없음")
        self.assertEqual(E.due(d), [], "재지 못한 것도 다시 깨우지 않는다")
        self.assertIn("1건뿐", out)

    def test_learning_reads_the_first_request_not_the_last(self):
        with open(os.path.join(self.cdir, "proposal.md"), "a", encoding="utf-8") as f:
            f.write("\n끝난 뒤에 알게 된 것\n")
        H.commit_all(self.repo, "뒤에 고침")
        with E.editing() as d:
            d["changes"]["app/one"] = {k: v for k, v in past(30).items() if k != "facts"}
        self.assertEqual(self.tool("learn", scn={"answer": {}, "learn": FACTS})[0], 0)
        with open(self.sc + ".calls", encoding="utf-8") as f:
            text = f.read()
        self.assertIn("첫 일", text)
        self.assertNotIn("끝난 뒤에 알게 된 것", text)

    def test_cycle_fills_two_tabs_and_the_snapshot(self):
        self.seed()
        client, logs = H.FakeSheets(), []
        with E.editing() as d:
            d["changes"]["app/one"] = {"facts": FACTS, "advice": {"model": "opus", "effort": "high", "why": "가"}}
        run_once(self.repos, sheet_client=client, log=logs.append, now=T0)
        for t, head in ((E.TAB, E.HEADER), (E.TAB_FIT, E.FIT_HEADER)):
            self.assertIn(t, TABS)
            self.assertIn(t, QUEUE_TABS)
            self.assertEqual(client.grid(t)[0], head, logs)
        self.assertIn("app/one", [r[0] for r in client.grid(E.TAB)[1:] if r])
        snap = load_json(config.SNAPSHOT_FILE, {})
        self.assertTrue([r for r in snap["effortFit"] if r["구분"] == "식"])
        with open(E.path(), "w") as f:
            f.write("{")
        run_once(self.repos, sheet_client=client, log=logs.append, now=T0 + 60)
        self.assertIn("app/one", [r[0] for r in client.grid(E.TAB)[1:] if r], "장부가 깨지면 탭을 지우지 않고 그대로 둔다")
        self.assertTrue(any("예상 시간 처리 실패" in x for x in logs))


if __name__ == "__main__":
    unittest.main()
