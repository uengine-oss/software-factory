"""루프 도구의 시험 — 임시 폴더에 필요한 것만 복사해 명령 그대로 부른다. 지금 쓰는 보드와 모델은 건드리지 않는다.

    python3 -m unittest discover -s change-board/loop/tests

보고서는 contracts/examples 의 예시를 대역(growth.mjs)이 그대로 내준다. 마지막 묶음만 진짜 반응 모으기 도구로 돈다.
"""
import contextlib
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EXAMPLES = os.path.join(ROOT, "templates", "company", "contracts", "examples")
NODE = shutil.which("node")
# report 는 곁에 둔 파일을 그대로, 셈은 진짜 stats.mjs 로
STAND_IN = """
import { readFileSync } from 'node:fs'
import { judge, judgeBeforeAfter, needPerVariant } from './stats.mjs'
const [name, ...a] = process.argv.slice(2), o = {}
a.forEach((x, i) => { if (x.startsWith('--')) o[x.slice(2)] = a[i + 1] })
const two = (t) => { const [seen, done] = t.split(',').map(Number); return { seen, done } }
const rule = { perVariant: +o.need, minDays: +(o['min-days'] ?? 7), days: +o.days }
console.log(JSON.stringify({
  report: () => JSON.parse(readFileSync(new URL(`report-${o.app}-${o.source}.json`, import.meta.url), 'utf8')),
  need: () => ({ perVariant: needPerVariant(+o.baseline, +o.lift) }),
  judge: () => o.before ? judgeBeforeAfter(two(o.before), two(o.after), rule) : judge(two(o.a), two(o.b), rule),
}[name]()))
"""


def example(name):
    with open(os.path.join(EXAMPLES, name + ".json"), encoding="utf-8") as f:
        return json.load(f)


class Case(unittest.TestCase):
    real_growth = False

    def setUp(self):
        self.ws = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws, True)
        skip = shutil.ignore_patterns("__pycache__", "node_modules", "tests", "repos.json")
        for d in ("change-board/loop", "change-board/collector", "change-board/tools", "templates/company/contracts") + (("change-board/growth",) if self.real_growth else ()):
            shutil.copytree(os.path.join(ROOT, *d.split("/")), self.at(d), ignore=skip)
        shutil.copy(os.path.join(ROOT, "templates", "company", "company.json"), self.at("templates/company/company.json"))
        if not self.real_growth:
            os.makedirs(self.at("change-board/growth"))
            shutil.copy(os.path.join(ROOT, "change-board", "growth", "stats.mjs"), self.at("change-board/growth"))
            with open(self.at("change-board/growth/growth.mjs"), "w", encoding="utf-8") as f:
                f.write(STAND_IN)
        # 모델을 부르면 들키게 — 이름이 claude 인 것이 먼저 잡히고, 불리면 파일이 남는다
        os.makedirs(self.at("bin"))
        with open(self.at("bin/claude"), "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % self.at("model-was-called"))
        os.chmod(self.at("bin/claude"), 0o755)
        self.addCleanup(lambda: self.assertFalse(os.path.exists(self.at("model-was-called"))))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CHANGEBOARD_", "CHANGE_"))}
        self.env.update(CHANGEBOARD_NO_KICK="1", CHANGEBOARD_ENV_FILE=os.devnull, PYTHONUTF8="1", PATH=self.at("bin") + os.pathsep + os.environ["PATH"])
        self.changes = {}

    def at(self, path):
        return os.path.join(self.ws, *path.split("/"))

    def put(self, path, value):
        os.makedirs(os.path.dirname(self.at(path)), exist_ok=True)
        with open(self.at(path), "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False)

    def get(self, path):
        with open(self.at(path), encoding="utf-8") as f:
            return json.load(f)

    def python(self, *args, **kw):
        return subprocess.run([sys.executable] + list(args), cwd=self.ws, env=self.env, capture_output=True, encoding="utf-8", timeout=60, **kw)

    def loop(self, *args, ok=True):
        r = self.python(self.at("change-board/loop/loop.py"), *args)
        self.assertEqual(r.returncode, 0 if ok else 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr

    def company_on(self):
        self.put("change-board/collector/repos.json", {"repos": [
            {"short": s, "repo": None, "paths": [self.at("company/" + d)]} for s, d in (("practice", "practice"), ("sample-server", "server"), ("sample-service", "service"), ("sample-site", "site"))]})

    def event(self, **row):
        os.makedirs(self.at(".change-board/state"), exist_ok=True)
        with open(self.at(".change-board/state/inbox.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict({"at": "2027-01-02T10:00:00+09:00"}, **row), ensure_ascii=False) + "\n")

    def merged(self, key):
        self.event(kind="accept", key=key, status="병합", result="병합됨 abc1234 · archive 2027-01-02")

    def stage(self, key, stage, title="제목", at="2027-01-02T10:00:00+09:00"):
        self.changes[key] = {"key": key, "stage": stage, "title": title, "updatedAt": at}
        self.put(".change-board/state/snapshot.json", {"changes": list(self.changes.values())})

    def ledger(self, kind=None):
        try:
            with open(self.at(".change-board/loop/ledger.jsonl"), encoding="utf-8") as f:
                return [r for r in map(json.loads, f) if kind in (None, r["kind"])]
        except OSError:
            return []

    def report(self, value, app="service"):
        self.put("change-board/growth/report-%s-%s.json" % (app, value["source"]), value)

    def draft(self, name="explore", **change):
        p = dict(example("loop-proposal-" + name), state="draft", ask=None, **change)
        self.put(".change-board/loop/proposals/%s.json" % p["id"], p)
        return p["id"]

    def asks(self):
        try:
            return self.get(".change-board/state/asks.json")["items"]
        except OSError:
            return {}

    def answer(self, number, decision, text=""):
        r = self.python(self.at("change-board/tools/ask.py"), "answer", number, "--decision", decision, "--text", text, "--by", "chat")
        self.assertEqual(r.returncode, 0, r.stderr)


class PromoteTests(Case):
    def test_quiet_until_the_company_is_on(self):
        self.merged("sample-service/rest-days")
        self.assertEqual(self.loop("due", "--line"), "")
        self.assertIn("꺼져 있어요", self.loop("status"))

    def test_merge_is_told_once_and_the_site_does_not_call_itself(self):
        self.company_on()
        self.merged("sample-service/rest-days")
        self.merged("sample-site/promo-old")                                     # 웹사이트의 병합은 다시 알리기를 부르지 않는다
        self.merged("practice/hello")
        self.event(kind="accept", key="sample-service/broken", status="실패", result="실패: 충돌")
        self.stage("sample-server/export", "종료", "파일로 내보내기")           # 채팅으로 병합해 사건 줄이 없는 것
        self.assertEqual([x["ref"] for x in json.loads(self.loop("due", "--json"))["due"]], ["sample-service/rest-days", "sample-server/export"])
        self.assertIn("홍보 글 자동 작성은 꺼져 있어", self.loop("due", "--line"))
        said = self.loop("after-merge", "sample-service/rest-days")
        self.assertIn("sample-site/promo-rest-days", said)
        self.assertIn("이미 홍보 글 작성을 시작한 기능", self.loop("after-merge", "sample-service/rest-days"))
        self.assertEqual(len(self.ledger("merged")), 1)
        self.assertNotIn("rest-days", self.loop("due", "--line"))
        self.loop("after-merge", "sample-site/promo-old", ok=False)
        self.loop("after-merge", "sample-service/broken", ok=False)
        self.loop("after-merge", "sample-server/export", "--skip")
        self.assertEqual(self.ledger("promo-declined")[0]["ref"], "sample-site/promo-export")
        self.assertEqual(self.loop("due", "--line"), "")

    def test_auto_writing_is_off_until_turned_on(self):
        self.company_on()
        self.merged("sample-service/rest-days")
        self.assertFalse(json.loads(self.loop("due", "--json"))["auto"])
        self.put(".change-board/loop/settings.json", {"autoWrite": True})
        self.assertIn("홍보 글 자동 작성은 켜져 있어요", self.loop("due", "--line"))

    def test_draft_post_moves_from_review_to_published(self):
        self.company_on()
        for name in ("rest-days", "two-colors"):
            self.merged("sample-service/" + name)
            self.loop("after-merge", "sample-service/" + name)
        rows = self.at(".change-board/loop/ledger.jsonl")
        with open(rows, encoding="utf-8") as f:
            text = f.read()
        with open(rows, "w", encoding="utf-8") as f:                              # 두 시간 전에 시작하고 멈춘 것처럼
            f.write(text.replace(text.split('"at": "')[1][:10], "2027-01-01"))
        self.assertIn("홍보 글 2건이 아직 검수 요청 전이에요", self.loop("due", "--line"))
        self.stage("sample-site/promo-rest-days", "구현 중")
        self.loop("due")
        self.assertEqual(self.ledger("promo-drafted"), [])
        self.stage("sample-site/promo-rest-days", "검수 대기")
        self.stage("sample-site/promo-two-colors", "검수 대기")
        self.loop("due")
        self.stage("sample-site/promo-rest-days", "종료")
        self.event(kind="drop", key="sample-site/promo-two-colors", status="버림")
        for _ in range(2):
            self.loop("due")
        self.assertEqual([r["ref"] for r in self.ledger("promo-drafted")], ["sample-site/promo-rest-days", "sample-site/promo-two-colors"])
        self.assertEqual([r["ref"] for r in self.ledger("promo-published")], ["sample-site/promo-rest-days"])
        self.assertEqual([r["ref"] for r in self.ledger("promo-declined")], ["sample-site/promo-two-colors"])
        self.assertEqual(self.loop("due", "--line"), "")

    def button(self, key, at, status="접수"):
        """대시보드의 「마케팅 · 홍보 진행」을 「바로 올리기」로 누른 것(「안 함」이면 「홍보 안 함」) — 수집기가 하는 그대로 질문 큐에 넣는다."""
        code = ("import sys; from changeboard import queues as q; from changeboard.core import to_epoch; d = q.load(q.QA)\n"
                "i = q.new_qa(d, q.MK_CLASS, q.marketing_text(sys.argv[1], '제목', ['blog'], True, ''), source='대시보드', now=to_epoch(sys.argv[2]), change=sys.argv[1])\n"
                "i['status'] = sys.argv[3]; q.save(q.QA, d); print(i['id'])")
        return self.collector(code, key, at, status).strip()

    def collector(self, code, *args):
        r = subprocess.run([sys.executable, "-c", code] + list(args), cwd=self.at("change-board/collector"), env=self.env, capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def shown(self, key):
        """→ (대시보드가 보이는 이름, 통계의 홍보 줄 수, 다시 시킬 수 있나)."""
        return tuple(json.loads(self.collector("import json, sys; from changeboard import queues as q, throughput as t; d = q.load(q.QA); i = q.marketing_of(d, sys.argv[1])\n"
                                               "print(json.dumps([q.marketing_label(i), len(t.marketing_events(d)), q.marketing_refusal(i) is None]))", key)))

    def qa(self, *args):
        r = self.python(self.at("change-board/tools/qa.py"), *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_said_no_on_the_dashboard_is_not_told_again(self):
        self.company_on()
        for name in ("rest-days", "two-colors"):
            self.merged("sample-service/" + name)
        self.button("sample-service/rest-days", "2027-01-02T10:10:00+09:00", "안 함")
        self.assertIn("홍보하지 않은 기능이 1건 있어요(sample-service/two-colors)", self.loop("due", "--line"))

    def test_a_post_from_the_button_counts_only_after_it_is_merged(self):
        self.company_on()
        key, post = "sample-service/rest-days", "sample-site/promo-rest-days"
        self.merged(key)
        q = self.button(key, "2027-01-02T10:10:00+09:00")
        self.loop("after-merge", key)
        self.qa("start", q)
        for stage in ("구현 중", "검수 대기", "구현 중", "검수 대기"):                # 반려되면 고쳐서 다시 검수로 온다
            self.stage(post, stage)
            self.assertEqual((self.shown(key), self.loop("due", "--line")), (("만드는 중", 0, False), ""))
        self.event(kind="drop", key=post, status="버림", at="2027-01-02T11:00:00+09:00")
        self.assertIn("마무리할 요청이 1건 있어요(%s)" % key, self.loop("due", "--line"))
        self.assertIn("못 함으로", json.loads(self.loop("due", "--json"))["due"][0]["title"])
        self.qa("fail", q, "--result", "글을 버림")
        self.assertEqual((self.shown(key), self.loop("due", "--line")), (("못 함", 0, True), ""))

        q = self.button(key, "2027-01-02T12:00:00+09:00")                         # 다시 시킨 것은 앞에서 버린 글 때문에 끝나지 않는다
        self.qa("start", q)
        self.assertEqual((self.shown(key), self.loop("due", "--line")), (("만드는 중", 0, False), ""))
        self.event(kind="accept", key=post, status="병합", result="병합됨 abc1234", at="2027-01-02T13:00:00+09:00")
        self.assertIn("처리 결과를 남겨요", json.loads(self.loop("due", "--json"))["due"][0]["title"])
        self.qa("answer", q, "--answer", "웹사이트에 게시했어요", "--links", post)
        self.assertEqual((self.shown(key), self.loop("due", "--line")), (("홈페이지 반영됨", 1, False), ""))
        self.assertEqual([r["kind"] for r in self.ledger() if r["ref"] == post], ["promo-drafted", "promo-declined", "promo-published"])

    @unittest.skipIf(os.name == "nt", "감시는 셸 스크립트다")
    def test_watch_says_it_in_one_line(self):
        shutil.copytree(os.path.join(ROOT, ".claude", "tools", "change"), self.at(".claude/tools/change"))
        watch = ["bash", self.at(".claude/tools/change/watch.sh"), "--once"]
        self.company_on()
        self.merged("sample-service/rest-days")
        run = lambda: subprocess.run(watch, cwd=self.ws, env=self.env, capture_output=True, encoding="utf-8", timeout=60).stdout  # noqa: E731
        self.assertNotIn("루프:", run())                                          # company/ 가 없으면 부르지도 않는다
        os.makedirs(self.at("company"))
        self.assertIn("루프: 아직 홍보하지 않은 기능이 1건 있어요(sample-service/rest-days)", run())


@unittest.skipUnless(NODE, "Node 가 없음")
class ReadTests(Case):
    def test_few_visits_are_unknown_and_nothing_is_decided(self):
        self.report(example("growth-report-few"))
        said = self.loop("read", "--app", "service")
        self.assertIn("아직 모름", said)
        self.assertNotIn("%", said)
        self.assertEqual([r["kind"] for r in self.ledger()], ["started", "reported"])

    def test_decided_once_even_when_more_arrives(self):
        r = example("growth-report")
        self.report(r)
        self.loop("read", "--source", "practice")
        r["findings"][0].update(verdict="no-clear-difference", text="뒤집힌 결과")
        r["experiments"][0]["variants"][1].update(seen=900, done=190)
        self.report(r)
        said = self.loop("read", "--source", "practice")
        self.assertIn("이미 확정했어요", said)
        self.assertNotIn("뒤집힌 결과", said)
        self.assertEqual([x["data"]["verdict"] for x in self.ledger("decided")], ["higher"])
        last = self.get(".change-board/loop/reports/%s.json" % self.ledger("reported")[-1]["ref"])
        self.assertEqual((last["findings"][0]["verdict"], last["experiments"][0]["variants"][1]["seen"]), ("higher", 606))
        self.assertEqual(len({x["ref"] for x in self.ledger("reported")}), 2)     # 같은 분에 읽어도 앞의 보고서를 덮지 않는다

    def test_an_ended_experiment_keeps_its_result_but_is_shown_as_ended(self):
        r = example("growth-report")
        self.report(r)
        self.loop("read", "--source", "practice")
        r["experiments"][0]["state"] = "stopped"
        self.report(r)
        self.loop("read", "--source", "practice")
        last = self.get(".change-board/loop/reports/%s.json" % self.ledger("reported")[-1]["ref"])
        self.assertEqual((last["experiments"][0]["state"], last["findings"][0]["verdict"]), ("stopped", "higher"))

    def test_an_experiment_ended_too_early_does_not_wait_for_more(self):
        r = example("growth-report-few")
        for state, need, want in (("running", r["findings"][0]["need"], "wait"), ("stopped", None, "done")):
            r["experiments"][0]["state"], r["findings"][0]["need"] = state, need
            self.report(r)
            self.loop("read", "--app", "service")
            self.loop("page")
            with open(self.at(".change-board/loop/result.html"), encoding="utf-8") as f:
                d = json.loads(f.read().split('id="data">')[1].split("</script>")[0])
            self.assertEqual(d["steps"][2]["state"], want)
        self.assertEqual(self.ledger("decided"), [])

    def test_changed_promise_is_not_read(self):
        r = example("growth-report")
        self.report(r)
        self.loop("read", "--source", "practice")
        for change in ({"goal": "first-plant"}, {"perVariant": 300}, {"startedOn": "2026-12-25"}):
            other = json.loads(json.dumps(r))
            other["experiments"][0].update(change)
            self.report(other)
            self.assertIn("조건이 바뀌어 분석에서 제외했어요", self.loop("read", "--source", "practice"))
            last = self.get(".change-board/loop/reports/%s.json" % self.ledger("reported")[-1]["ref"])
            self.assertEqual((last["experiments"], [f for f in last["findings"] if f["kind"] == "experiment"]), ([], []))
        self.assertEqual(len(self.ledger("started")), 1)

    def test_the_agent_reads_only_the_top_cells(self):
        r = example("growth-report")
        r["pages"][0]["maps"][0]["clicks"] = [[i, 1, i] for i in range(1, 30)]
        self.report(r)
        self.loop("read", "--source", "practice")
        rid = self.ledger("reported")[0]["ref"]
        cells = lambda name: self.get(".change-board/loop/reports/%s.json" % name)["pages"][0]["maps"][0]["clicks"]  # noqa: E731
        self.assertEqual((len(cells(rid + ".full")), [c[2] for c in cells(rid)]), (29, [29, 28, 27, 26, 25]))


class AfterReading(Case):
    """연습용 예시 보고서를 한 번 읽은 뒤."""

    def setUp(self):
        super().setUp()
        self.company_on()
        self.report(example("growth-report"))
        self.loop("read", "--source", "practice")
        self.rid = self.ledger("reported")[0]["ref"]


@unittest.skipUnless(NODE, "Node 가 없음")
class ProposalTests(AfterReading):

    def refused(self, why, name="explore", **change):
        pid = self.draft(name, **change)
        self.assertIn(why, self.loop("check", pid, ok=False))
        self.loop("ask", pid, ok=False)
        self.assertEqual(self.asks(), {})
        self.assertEqual(self.ledger("proposed"), [])

    def test_the_example_drafts_pass(self):
        for name in ("apply", "explore", "promotion"):
            self.loop("check", self.draft(name))

    def test_drafts_that_say_more_than_the_report_are_refused(self):
        p = example("loop-proposal-apply")
        self.refused("보고서의 숫자와 다름", "apply", evidence=[dict(p["evidence"][0], numbers={"bRate": 0.31})])
        self.refused("보고서는 practice 기록인데", "apply", source="real")
        few = example("growth-report-few")
        self.report(few)
        self.loop("read")
        few_id = self.ledger("reported")[-1]["ref"]
        self.refused("「적용」의 근거로 쓸 수 없음", "apply", source="real", request=p["request"].replace("(연습용 기록을 근거로 한 요청) ", ""),
                     evidence=[{"report": few_id, "finding": "F1", "numbers": {"aSeen": 3}}],
                     measure=dict(p["measure"], before={"report": few_id, "seen": 3, "done": 1}))

    def test_drafts_that_hide_something_are_refused(self):
        p = example("loop-proposal-explore")
        self.refused("첫머리", request=p["request"].replace("(연습용 기록을 근거로 한 요청) ", ""))
        self.refused("measure.before", measure=dict(p["measure"], before=dict(p["measure"]["before"], done=500)))
        self.refused("개수가 맞지 않음", unknowns=[])
        self.refused("보고서를 찾을 수 없어요", evidence=[dict(p["evidence"][0], report="g-20270101T0000-service-practice")])
        self.refused("promotion", "promotion", repo="sample-service")

    def test_nothing_starts_without_a_persons_answer(self):
        pid = self.draft("apply")
        self.loop("ask", pid)
        (number, item), = self.asks().items()
        for hint in ("origin", "options", "choices", "recommend", "reversible"):
            self.assertFalse(item.get(hint), hint)                                # 저절로 진행되는 것은 이런 표시가 있는 물음뿐이다
        for word in ("(연습용 기록)", "A 20.4%, B 27.1%", "왜 더 높았는지는", "답하지 않으면"):
            self.assertIn(word, item["title"] + item["body"])
        auto = ("import time; from changeboard import questions as q, queues; a = queues.load(queues.ASKS)['items']['%s'];"
                "print(q.auto_block(a)); q.cycle([], time.time() + 9 * 86400); print(queues.load(queues.ASKS)['items']['%s']['answer'])" % (number, number))
        r = subprocess.run([sys.executable, "-c", auto], cwd=self.at("change-board/collector"), env=self.env, capture_output=True, encoding="utf-8")
        self.assertEqual(r.stdout.split(), ["old", "기다림"], r.stderr)            # 아흐레가 지나도 그대로
        self.assertIn("아직 답이 없어요", self.loop("accepted", pid, ok=False))
        self.loop("accepted", pid, "--change", "sample-service/x", ok=False)
        self.assertEqual((self.get(".change-board/loop/proposals/%s.json" % pid)["state"], self.ledger("accepted")), ("asked", []))
        self.loop("ask", pid, ok=False)                                           # 두 번 올리지 않는다
        self.assertEqual(len(self.asks()), 1)

    def test_yes_hands_over_the_words_unchanged(self):
        pid = self.draft("explore", title="첫 화면의 \"당번표\"를 $(눌러) 볼 수 있게")
        self.loop("ask", pid)
        number, = self.asks()
        self.answer(number, "승인")
        self.assertIn("답이 온 개선안이 1건", self.loop("due", "--line"))
        said = self.loop("accepted", pid)
        with open(self.at(".change-board/loop/requests/%s.txt" % pid), encoding="utf-8") as f:
            self.assertEqual(f.read(), example("loop-proposal-explore")["request"] + "\n")
        self.assertIn("'사용자 반응 분석 · 개선안 %s · 근거 보고서 %s'" % (pid, self.rid), said)
        self.assertIn("'첫 화면의 \"당번표\"를 $(눌러) 볼 수 있게'", said)        # 제목이 셸 명령으로 풀리지 않게
        self.assertIn("구현을 시작하지 않은 개선안이 1건", self.loop("due", "--line"))
        self.loop("accepted", pid, "--change", "sample-site/home-roster-try", ok=False)
        self.loop("accepted", pid, "--change", "sample-service/home-roster-try")
        self.loop("accepted", pid, "--change", "sample-service/other", ok=False)
        self.assertEqual(len(self.ledger("accepted")), 1)
        self.assertEqual(self.asks()[number]["handled"], "처리함")
        self.assertEqual(self.loop("due", "--line"), "")
        self.stage("sample-service/home-roster-try", "버림")                       # 승인한 뒤 그만두면 둘 다 장부에 남는다
        self.loop("due")
        self.assertEqual([r["ref"] for r in self.ledger("declined")], ["sample-service/home-roster-try"])

    def test_no_ends_it(self):
        for decision, text in (("거절", ""), ("의견", "한 편만")):
            pid = self.draft("explore", id="P-0102-%02d" % (len(self.asks()) + 1))
            self.loop("ask", pid)
            number = sorted(self.asks())[-1]
            self.answer(number, decision, text)
            self.assertIn("작업을 시작하지 않아요", self.loop("accepted", pid))
            self.loop("accepted", pid, ok=False)
        self.assertEqual((len(self.ledger("declined")), self.ledger("accepted")), (2, []))

    def test_an_opened_page_follows_the_next_steps(self):
        page = self.at(".change-board/loop/result.html")
        pid = self.draft("apply")
        self.loop("ask", pid)
        self.assertFalse(os.path.exists(page))                                     # 열어 보지 않았으면 만들지 않는다
        self.loop("page")
        self.answer(list(self.asks())[0], "승인")
        self.loop("accepted", pid)
        with open(page, encoding="utf-8") as f:
            d = json.loads(f.read().split('id="data">')[1].split("</script>")[0])
        self.assertEqual(d["steps"][3]["text"], "승인 1건")

    def test_page_holds_everything_in_one_file(self):
        pid = self.draft("explore", why="</script><script>alert(1)</script> 눌러 본 사람이 많아요.")
        self.loop("ask", pid)
        self.loop("page")
        with open(self.at(".change-board/loop/result.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertNotIn("alert(1)</script>", html)
        d = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertEqual((d["report"]["source"], [s["name"] for s in d["steps"]]), ("practice", ["기능 만들기", "홍보", "사용자 반응 분석", "개선안 승인", "개선 효과 측정"]))
        self.assertEqual(d["steps"][3]["text"], "승인 요청 1건")
        self.assertEqual(d["decided"], {r["ref"]: r["at"][:10] for r in self.ledger("decided")})      # 언제 정한 결과인지 함께 보인다
        self.assertEqual(len(d["decided"]), 1)
        self.assertIn("742명", d["proposals"][0]["facts"][0])
        self.assertNotIn("http", html.split("<script>")[0].split("data\">")[0].replace("http-equiv", ""))


@unittest.skipUnless(NODE, "Node 가 없음")
class CompareTests(AfterReading):
    KEY = "sample-service/two-step"

    def agree(self, name, key=KEY, **change):
        pid = self.draft(name, **change)
        self.loop("ask", pid)
        self.answer(sorted(self.asks())[-1], "승인")
        self.loop("accepted", pid)
        self.loop("accepted", pid, "--change", key)
        return pid

    def after(self, seen, done, days=14):
        """바꾼 뒤의 기록 — 시험이 끝나 모두 같은 화면을 본다."""
        r = dict(example("growth-report"), experiments=[], visitors=seen * 2, period={"from": "2027-01-03", "to": "2027-01-16", "days": days})
        r["findings"] = [f for f in r["findings"] if f["kind"] != "experiment"]
        r["pages"][1].update(visitors=seen)
        r["funnel"] = [dict(s, visitors={"signup": seen, "signup-done": done}.get(s["id"], s["visitors"])) for s in r["funnel"]]
        self.report(r)

    def test_before_and_after(self):
        pid = self.agree("apply")
        self.assertIn("아직 병합되지 않았어요", self.loop("compare", pid, ok=False))
        self.merged(self.KEY)
        self.assertIn("효과를 측정할 개선안이 1건 있어요(%s)" % pid, self.loop("due", "--line"))
        self.assertIn("개선 전과 같아요", self.loop("compare", pid, ok=False))            # 바꾸기 전 기록을 다시 읽어 좋아졌다고 하지 않는다
        self.after(41, 9, days=3)
        said = self.loop("compare", pid)
        self.assertIn("더 필요해요", said)
        self.assertIn("제품 개선 외에", said)
        self.assertNotIn("효과를 측정할 개선안", self.loop("due", "--line"))                  # 필요한 날수가 지나야 다시 알린다
        self.after(1210, 330)
        self.assertIn("목표 행동을 마친 비율이 더 높아요", self.loop("compare", pid))
        self.after(1210, 100)
        self.assertIn("이미 판단했어요", self.loop("compare", pid, ok=False))
        rows = self.ledger("compared")
        self.assertEqual([(r["ref"], r["data"]["verdict"], r["data"]["after"]["seen"]) for r in rows], [(self.KEY, "unknown", 41), (self.KEY, "higher", 1210)])
        self.assertEqual((rows[1]["data"]["before"]["seen"], rows[1]["data"]["numbers"]["perVariant"]), (598, 575))
        self.loop("page")

    def test_a_new_experiment_is_read_from_its_own_two_screens(self):
        pid = self.agree("explore")
        self.merged(self.KEY)
        self.assertIn("보고서에 없어요", self.loop("compare", pid, ok=False))
        r = example("growth-report")
        r["experiments"][0].update(id="home-roster-try", page="home")
        r["findings"][0].update(ref="home-roster-try")
        self.report(r)
        self.assertIn("목표 행동을 마친 비율이 더 높아요", self.loop("compare", pid))
        self.assertEqual(self.ledger("compared")[0]["data"]["how"], "experiment")

    def test_an_experiment_ended_too_early_says_why_there_is_no_answer(self):
        pid = self.agree("explore")
        self.merged(self.KEY)
        r = example("growth-report")
        r["experiments"][0].update(id="home-roster-try", page="home", state="stopped")
        f = r["findings"][0]
        f.update(ref="home-roster-try", verdict="unknown", need=None, numbers={k: f["numbers"][k] for k in ("aSeen", "aDone", "bSeen", "bDone", "perVariant")})
        self.report(r)
        self.assertIn("시험을 끝내서 개선 효과를 알 수 없어요", self.loop("compare", pid))
        self.assertNotIn("효과를 측정할", self.loop("due"))                               # 더 기다릴 것이 없으므로 다시 알리지 않는다

    def test_posts_of_one_channel_are_added_up(self):
        pid = self.agree("promotion", key="sample-site/two-posts")
        self.merged("sample-site/two-posts")
        r = example("growth-report")
        r["channels"][2].update(visitors=700, done=150)
        r["channels"].insert(3, {"id": "site-blog", "label": "블로그", "post": 4, "visitors": 800, "done": 180})
        self.report(r)
        self.loop("compare", pid)
        self.assertEqual(self.ledger("compared")[0]["data"]["after"]["seen"], 1500)

    def test_the_ledger_only_grows_and_cycles_turn(self):
        self.merged("sample-service/rest-days")
        self.loop("after-merge", "sample-service/rest-days")
        self.assertEqual([r["cycle"] for r in self.ledger("merged")], [2])         # 반응을 읽은 뒤의 병합은 다음 바퀴
        before = self.ledger()
        self.agree("apply")
        self.merged(self.KEY)
        self.loop("due")
        self.loop("page")
        self.loop("status")
        self.assertEqual(self.ledger()[:len(before)], before)
        self.assertEqual({r["cycle"] for r in self.ledger()[len(before):]}, {2})


@unittest.skipUnless(NODE and os.path.isfile(os.path.join(ROOT, "change-board", "growth", "growth.mjs")), "반응 모으기 도구가 없음")
class WithTheRealTool(Case):
    real_growth = True

    def growth(self, *args):
        r = subprocess.run([NODE, self.at("change-board/growth/growth.mjs")] + list(args), cwd=self.ws, env=self.env, capture_output=True, encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_one_turn_with_practice_visits(self):
        plan = os.path.join(ROOT, "templates", "company", "service", "growth.plan.json")
        os.makedirs(self.at("company/service"))
        shutil.copy(plan, self.at("company/service/growth.plan.json"))
        self.company_on()
        self.assertIn("아직 모름", self.loop("read"))                               # 아무도 오지 않음
        self.growth("practice", "--app", "service", "--people", "4000", "--a", "0.2", "--b", "0.32")
        self.loop("read", "--source", "practice")
        r = self.get(".change-board/loop/reports/%s.json" % self.ledger("reported")[-1]["ref"])
        f, e = r["findings"][0], r["experiments"][0]
        self.assertEqual(f["verdict"], "higher")
        before = {"report": r["id"], "seen": e["variants"][0]["seen"], "done": e["variants"][0]["done"]}
        pid = self.draft("apply", evidence=[{"report": r["id"], "finding": "F1", "numbers": f["numbers"]}], measure={"goal": e["goal"], "how": "before-after", "experiment": None, "before": before})
        self.loop("ask", pid)
        self.answer(list(self.asks())[0], "승인")
        self.loop("accepted", pid)
        self.loop("accepted", pid, "--change", "sample-service/two-step")
        self.merged("sample-service/two-step")
        self.assertIn("개선 전과 같아요", self.loop("compare", pid, ok=False))
        stopped = self.get("company/service/growth.plan.json")
        stopped["experiments"][0]["state"] = "stopped"
        self.put("company/service/growth.plan.json", stopped)
        self.growth("wipe", "--app", "service", "--source", "practice")
        self.growth("practice", "--app", "service", "--people", "4000", "--a", "0.32", "--seed", "8")
        self.assertIn("목표 행동을 마친 비율이 더 높아요", self.loop("compare", pid))
        self.loop("page")

    def test_the_product_screen_is_read_once_and_kept(self):
        """히트맵의 바탕 — 켜져 있는 제품에서 읽고, 꺼진 뒤에도 그 보고서의 그림은 그대로다."""
        class Product(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("content-type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write('<a data-growth="home-start">시작하기</a>'.encode())

            def log_message(self, *a):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Product)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        c = self.get("templates/company/company.json")
        next(p for p in c["projects"] if p["id"] == "service")["port"] = server.server_address[1]
        self.put("templates/company/company.json", c)
        self.put("company/service/growth.plan.json", json.load(open(os.path.join(ROOT, "templates", "company", "service", "growth.plan.json"), encoding="utf-8")))
        self.company_on()
        self.growth("practice", "--app", "service", "--people", "300")
        self.loop("read", "--source", "practice")
        for _ in range(2):
            self.loop("page")
            with open(self.at(".change-board/loop/result.html"), encoding="utf-8") as f:
                d = json.loads(f.read().split('id="data">')[1].split("</script>")[0])
            self.assertEqual(list(d["screens"]), ["home"])
            self.assertIn("시작하기", d["screens"]["home"])
            self.assertGreater(d["report"]["journey"]["visits"], 0)
            server.shutdown()
            server.server_close()
        small = self.get(".change-board/loop/reports/%s.json" % d["report"]["id"])                 # 에이전트가 읽는 것에는 그림에 쓸 것이 없다
        self.assertFalse({"path", "journey"} & set(small) or "spots" in small["pages"][0]["maps"][0])


if __name__ == "__main__":
    unittest.main()
