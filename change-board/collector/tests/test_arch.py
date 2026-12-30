"""(v1.16) 아키텍처 점검 — 규칙 파일 · 지문 · 장부(collector/changeboard/archcheck.py) · 조사 큐 갈래 arch(scout.py — 칸 · 채택 → 개선 change ·
같은 위반 follows · 버림 · 추가 조사 거절) · 조사 에이전트 회차(tools/scout/run.py arch · tick — 가짜 claude · 임시 git 저장소):
diff 범위 장부 · 지문 거르기 · 심각도 · 주간 회차 판정(요일 · 이미 돈 주) · 보고서 경로 · 지난주 대비 · 경고 줄 · --dry.
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

import helpers as H
from changeboard import archcheck, config, events, issues, scout
from test_requests import apply, ev

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools", "scout", "run.py")
KST = dt.timezone(dt.timedelta(hours=9))
T0 = H.NOW


def at(day, h=5, m=0):
    return dt.datetime(2026, 12, day, h, m, tzinfo=KST).timestamp()


RULES = """# 시험 규칙

### L1 판정은 서버에
- 뜻: 상태 전이는 서버가 정한다.
- 기본 심각도: 높음

### L5 같은 규칙은 한 곳에
- 뜻: 같은 판정을 두 곳에 두지 않는다.
- 기본 심각도: 중간

### P1 상태는 공유 저장소에
- 기본 심각도: 높음

### U4 새 설정 값은 설명서에
- 기본 심각도: 낮음

### L4 SQL 함수는 무결성 위주
- 기본 심각도: 중간

### L1 같은 번호를 두 번 쓰면 앞의 것만
- 기본 심각도: 낮음

## 맺음
- 기본 심각도: 낮음
"""


class UnitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cb-arch-unit-")
        os.environ["SCOUT_ARCH_RULES"] = self.tmp
        H.write(os.path.join(self.tmp, "notes.md"), RULES)

    def tearDown(self):
        os.environ.pop("SCOUT_ARCH_RULES", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rules_file_shape(self):
        r = archcheck.load_rules("notes")
        self.assertEqual([(x["id"], x["severity"]) for x in r["rules"]], [("L1", "high"), ("L5", "medium"), ("P1", "high"), ("U4", "low"), ("L4", "medium")])
        self.assertIn("상태 전이는 서버가 정한다", archcheck.rule_of(r, "L1")["text"])
        self.assertIsNone(archcheck.load_rules("erp"))                                  # 규칙 파일이 없는 저장소는 점검하지 않음
        repos = [{"short": "notes"}, {"short": "erp"}]
        self.assertEqual([x["short"] for x in archcheck.repos_to_check(repos, {"repos": None})], ["notes"])
        self.assertEqual(archcheck.repos_to_check(repos, {"repos": ["erp"]}), [])
        # 템플릿의 견본(example.md)도 같은 꼴
        os.environ.pop("SCOUT_ARCH_RULES")
        real = archcheck.load_rules("example")
        ids = [x["id"] for x in real["rules"]]
        self.assertEqual(ids, ["C1", "C2", "U1"])
        self.assertEqual([archcheck.rule_of(real, x)["severity"] for x in ("C1", "C2", "U1")], ["high", "medium", "low"])
        self.assertIn("위반 판단 기준", archcheck.rule_of(real, "C2")["text"])

    def test_code_files_and_paths(self):
        yes = ["server/routes/a.js", "src/views/A.vue", "server/sql/010.sql", "desktop/main.mjs", "android/app/X.kt", "openspec/config.yaml", "CLAUDE.md"]
        no = [".github/workflows/x.yml", "docs/a.md", "README.md", "e2e/a.spec.js", "src/a.test.js", "public/vendor.min.js", "node_modules/x/a.js", "openspec/specs/a/spec.md",
              "src/tests/a.js", ".env.example", "a.png"]
        self.assertEqual([p for p in yes if archcheck.is_code(p, 100)], yes)
        self.assertEqual([p for p in no if archcheck.is_code(p, 100)], [])
        self.assertFalse(archcheck.is_code("src/big.js", archcheck.FILE_MAX + 1))
        self.assertEqual(archcheck.norm_path("./repo/src/a.js"), "src/a.js")
        self.assertEqual(archcheck.norm_path("/src/a.js"), "src/a.js")

    def test_fingerprint_ignores_line_and_spacing(self):
        a = archcheck.fingerprint("notes", "L1", "repo/src/a.js", " approve ")
        self.assertEqual(a, archcheck.fingerprint("notes", "L1", "src/a.js", "Approve"))
        self.assertNotEqual(a, archcheck.fingerprint("notes", "L1", "src/a.js", "reject"))
        self.assertNotEqual(a, archcheck.fingerprint("notes", "L5", "src/a.js", "approve"))
        self.assertNotEqual(a, archcheck.fingerprint("erp", "L1", "src/a.js", "approve"))
        self.assertEqual(archcheck.group_of("notes", "L1", "./src/a.js"), "notes|L1|src/a.js")

    def test_v_numbers_and_baseline_seed(self):
        self.assertEqual([archcheck.norm_known(x, "notes") for x in ("V-12", "notes/V-7", " V-041 ", "R-1205-01", "abc", None)],
                         ["notes/V-12", "notes/V-07", "notes/V-41", "", "", ""])
        bdir = tempfile.mkdtemp(prefix="cb-arch-base-")
        os.environ["SCOUT_ARCH_BASELINE"] = bdir
        try:
            d = {"arch": {}}
            self.assertEqual(archcheck.next_vid(d, "notes"), "V-01")
            self.assertEqual(archcheck.seed_baseline(d, "notes", T0), 0)               # 기준선 파일이 없으면 아무것도
            H.write(os.path.join(bdir, "notes.json"), json.dumps({"date": "2026-12-10", "commit": "c" * 40, "source": "~/r.md", "violations": [
                {"vid": "V-01", "rule": "L1", "severity": "high", "file": "src/a.js", "line": 3, "anchor": "go", "title": "가", "security": False},
                {"vid": "V-02", "rule": "P1", "severity": "high", "file": "server/b.js", "line": 1, "anchor": "", "title": "보안 — 나", "security": True},
                {"vid": "V-40", "rule": "U4", "severity": "low", "file": "docs/x.md", "line": 1, "anchor": "", "title": "다"},
                {"vid": "X-1", "rule": "L1", "file": "a"}]}, ensure_ascii=False))
            rules = archcheck.load_rules("notes")
            self.assertEqual(archcheck.seed_baseline(d, "notes", T0, rules), 3)
            fps = d["arch"]["fps"]
            self.assertEqual(sorted(fps), ["notes/V-01", "notes/V-02", "notes/V-40"])
            e = fps["notes/V-02"]
            self.assertEqual((e["state"], e["sensitive"], e["vid"], e["ruleTitle"], e["first"]), ("baseline", True, "V-02", "상태는 공유 저장소에", "2026-12-10"))
            rl = d["arch"]["repos"]["notes"]
            self.assertEqual((rl["commit"], rl["baseline"]["count"], rl["weekly"]["week"], rl["weekly"]["counts"], rl["weekly"]["baseline"]),
                             ("c" * 40, 3, "2026-W50", {"high": 2, "medium": 0, "low": 1}, True))
            self.assertEqual(archcheck.next_vid(d, "notes"), "V-41")                    # 기준선 다음 번호부터
            self.assertEqual(archcheck.next_vid(d, "erp"), "V-01")
            self.assertEqual(archcheck.seed_baseline(d, "notes", T0 + 60, rules), 0)    # 다시 불러도 그대로
            self.assertEqual(archcheck.find_identity(d, "notes", archcheck.fingerprint("notes", "L1", "./src/a.js", "GO")), "notes/V-01")
            # 보안 위반: 모델의 새 제목으로 덮지 않음 · 위반 칸에 「보안」
            archcheck.touch_fp(d, "notes/V-02", {"repo": "notes", "rule": "P1", "file": "server/b.js", "severity": "high", "title": "우회는 이렇게"}, T0, "daily")
            self.assertEqual((fps["notes/V-02"]["title"], fps["notes/V-02"]["seen"]), ("보안 — 나", 1))
            self.assertEqual(archcheck.violation_text({"vid": "V-02", "rule": "P1", "kind": "violation", "sensitive": True, "file": "server/b.js", "line": 1}),
                             "V-02 · 규칙 P1 · 위반 · 보안 · server/b.js:1")
            x = archcheck.item_fields({"rule": "P1", "ruleTitle": "t", "severity": "high", "kind": "violation", "file": "server/b.js", "line": 1, "anchor": "",
                                       "title": "보안 — 나", "why": "우회 방법", "fix": "고침", "fp": "notes/V-02", "vid": "V-02", "sensitive": True}, "notes", None, "daily", "r")
            self.assertEqual((x["summary"], x["arch"]["why"], x["arch"]["fix"]), (archcheck.SECURITY_NOTE, "", ""))
        finally:
            os.environ.pop("SCOUT_ARCH_BASELINE", None)
            shutil.rmtree(bdir, ignore_errors=True)

    def test_clean_finding_checks_shape_only(self):
        rules = archcheck.load_rules("notes")
        files = {"src/a.js": 40}
        base = {"rule": "L1", "file": "repo/src/a.js", "line": 3, "title": "프런트가 상태를 정함", "why": "까닭", "fix": "서버로", "anchor": "approve"}
        f, err = archcheck.clean_finding(dict(base, severity="high"), rules, files)
        self.assertIsNone(err)
        self.assertEqual((f["rule"], f["severity"], f["kind"], f["file"], f["line"], f["ruleTitle"]), ("L1", "high", "violation", "src/a.js", 3, "판정은 서버에"))
        self.assertEqual(archcheck.clean_finding(dict(base, severity="중간"), rules, files)[0]["severity"], "medium")   # 한국어 낱말도
        self.assertEqual(archcheck.clean_finding(dict(base, severity="??", rule="U4"), rules, files)[0]["severity"], "low")   # 모르면 규칙 기본
        self.assertIsNone(archcheck.clean_finding(dict(base, line=41), rules, files)[0]["line"])                       # 파일 밖 줄은 버림
        self.assertEqual(archcheck.clean_finding(dict(base, kind="suspect"), rules, files)[0]["kind"], "suspect")
        self.assertEqual(archcheck.clean_finding(dict(base, rule="Z9"), rules, files)[1], "모르는 규칙(Z9)")
        self.assertTrue(archcheck.clean_finding(dict(base, file="docs/x.md"), rules, files)[1].startswith("스냅숏에 없는 파일"))
        self.assertEqual(archcheck.clean_finding(dict(base, why=""), rules, files)[1], "제목 · 까닭이 비었음")
        self.assertEqual(archcheck.clean_finding(dict(base, known="V-3"), rules, files, known={"notes/V-03"}, short="notes")[0]["known"], "notes/V-03")
        self.assertEqual(archcheck.clean_finding(dict(base, known="V-9"), rules, files, known={"notes/V-03"}, short="notes")[0]["known"], "")   # 장부에 없는 번호는 무시
        sec = archcheck.clean_finding(dict(base, security=True), rules, files)[0]
        self.assertEqual((sec["sensitive"], sec["why"], sec["fix"]), (True, "", ""))                                # 보안 — 위치와 성격만
        self.assertNotIn("a@b.example", archcheck.clean_finding(dict(base, why="a@b.example 에게"), rules, files)[0]["why"])   # 메일 꼴은 가림

    def test_weekly_due_by_weekday_and_week(self):
        d = {"arch": {}}
        mon, tue, sun = at(14), at(15), at(13)                          # 2026-12-14 월 · 15 화 · 13 일
        self.assertTrue(archcheck.weekly_due(d, "notes", mon, 0))
        self.assertTrue(archcheck.weekly_due(d, "notes", tue, 0))       # 월요일에 맥이 꺼져 있었으면 그 주의 다음 회차에
        self.assertFalse(archcheck.weekly_due(d, "notes", sun - 86400 * 6, 1))   # 12-07 월 — 화요일로 정했으면 아직
        archcheck.repo_ledger(d, "notes")["weekly"] = {"week": archcheck.week_of(mon)}
        self.assertFalse(archcheck.weekly_due(d, "notes", tue, 0))      # 이미 돈 주
        self.assertTrue(archcheck.weekly_due(d, "notes", at(21), 0))    # 다음 주
        self.assertFalse(archcheck.weekly_due(d, "erp", sun - 86400 * 6, 3))
        self.assertEqual(archcheck.week_of(mon), "2026-W51")
        self.assertEqual([archcheck.weekday_index(x) for x in ("mon", "Wed", "금", "6", "x", None)], [0, 2, 4, 6, 0, 0])

    def test_violation_text_and_item_fields(self):
        f = {"rule": "L1", "ruleTitle": "판정은 서버에", "severity": "high", "kind": "violation", "file": "src/a.js", "line": 3, "anchor": "approve",
             "title": "t", "why": "까닭", "fix": "서버로", "commit": "a" * 40, "commitSubject": "고침", "pr": 12, "fp": "f1"}
        x = archcheck.item_fields(f, "notes", "o/notes", "daily", "run-1")
        self.assertEqual(archcheck.violation_text(x["arch"]), "규칙 L1 · 위반 · src/a.js:3 · 커밋 aaaaaaa · PR #12")
        self.assertEqual([s["url"] for s in x["sources"]], ["https://github.com/o/notes/commit/" + "a" * 40, "https://github.com/o/notes/pull/12"])
        self.assertEqual((x["kind"], x["value"], x["summary"]), ("arch", "improve", "까닭\n고칠 방향: 서버로"))
        y = archcheck.item_fields(dict(f, commit=None, pr=None, kind="suspect", line=None), "board", None, "weekly", "r", report="/x/board-2026-12-14.md")
        self.assertEqual(archcheck.violation_text(y["arch"]), "규칙 L1 · 의심 · src/a.js")
        self.assertEqual(y["sources"], [{"title": "주간 점검 보고 · /x/board-2026-12-14.md", "url": ""}])
        self.assertEqual(archcheck.violation_text({"weekly": True, "repo": "notes", "counts": {"high": 2, "medium": 1}}), "주간 점검 · notes · 높음 2 · 중간 1 · 낮음 0")

    def test_settings_defaults_and_file(self):
        env = H.TempEnv().__enter__()
        try:
            st = archcheck.settings()
            self.assertEqual((st["weeklyDay"], st["fetch"], st["model"], st["dailyMax"], st["on"]), (0, True, "opus", 10, True))
            self.assertEqual(st["reportsDir"], os.path.join(config.STATE_DIR, "arch-weekly"))
            os.makedirs(config.CONFIG_DIR, exist_ok=True)
            with open(os.path.join(config.CONFIG_DIR, "scout.json"), "w") as f:
                json.dump({"gemini": {"authuser": 1}, "arch": {"reportsDir": "~/r", "weeklyDay": "thu", "repos": ["notes"], "fetch": False, "dailyMax": 3}}, f)
            st = archcheck.settings()
            self.assertEqual((os.path.normpath(st["reportsDir"]), st["weeklyDay"], st["repos"], st["fetch"], st["dailyMax"]),
                             (os.path.normpath(os.path.expanduser("~/r")), 3, ["notes"], False, 3))
        finally:
            env.__exit__()


# ---- 조사 큐(scout.py) — 칸 · 채택 · 버림 · 추가 조사 ------------------------------------------------------------------

def arch_item(data, fp, rule="C1", file="src/views/Task.vue", anchor="approve", severity="high", now=T0):
    f = {"rule": rule, "ruleTitle": "진실의 원천은 서버", "severity": severity, "kind": "violation", "file": file, "line": 3, "anchor": anchor,
         "title": "프런트가 승인 상태를 정함", "why": "화면이 상태를 「승인됨」으로 바꿔 그대로 저장해요.", "fix": "서버의 승인 API 로 옮김",
         "commit": "c" * 40, "commitSubject": "승인 단추", "pr": 12, "fp": fp, "repo": "notes"}
    item = scout.add_item(data, archcheck.item_fields(f, "notes", "o/notes", "daily", "run-1"), now, log_line="찾음 · 시험")
    e, _ = archcheck.touch_fp(data, fp, f, now, "daily", commit=f["commit"], state=archcheck.FP_OPEN)
    e["item"] = item["id"]
    return item


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.repos = [{"short": "board", "repo": None, "paths": [os.path.join(self.env.root, "board")]},
                      {"short": "notes", "repo": "o/notes", "paths": [os.path.join(self.env.root, "notes")]}]
        scout.kick_runner = lambda *a, **k: subprocess.CompletedProcess(a, 0, "", "")

    def tearDown(self):
        scout.kick_runner = None
        self.env.__exit__()

    def round(self, rows, now=T0):
        proc = events.Processor(self.repos, [], now=now, log=lambda *_: None)
        writes = proc.run(rows)
        proc.save()
        apply(rows, writes)
        return writes

    def inbox(self):
        try:
            with open(config.inbox_file()) as f:
                return [json.loads(x) for x in f if x.strip()]
        except OSError:
            return []

    def test_columns_and_no_seen_ledger(self):
        with scout.locked():
            d = scout.load()
            a = arch_item(d, "fp1")
            scout.save(d)
        d = scout.load()
        self.assertEqual(d["seen"], [])                                 # 본 것 장부(웹 조사의 같은 것 거르기)에는 넣지 않음
        self.assertEqual(scout.HEADER[-3:], ["같은 이슈", "심각도", "위반"])
        r = dict(zip(scout.HEADER, scout.rows(d, T0)[0]))
        self.assertEqual((r["갈래"], r["쓸모"], r["심각도"], r["위반"]),
                         ("아키텍처", "개선 — 규칙 C1 진실의 원천은 서버 — 위반(높음)", "높음", "규칙 C1 · 위반 · src/views/Task.vue:3 · 커밋 ccccccc · PR #12"))
        self.assertEqual(r["출처"].split("\n")[1], "PR #12 https://github.com/o/notes/pull/12")
        self.assertEqual(scout.public(d, T0)[0]["심각도"], "높음")
        self.assertEqual(a["id"], "R-1205-01")

    def test_adopt_is_an_improvement_change_in_that_repo_and_follows_same_violation(self):
        rules = os.path.join(self.env.root, "arch-rules")
        H.write(os.path.join(rules, "notes.md"), RULES.replace("### L1 ", "### C1 "))
        os.environ["SCOUT_ARCH_RULES"] = rules
        self.addCleanup(os.environ.pop, "SCOUT_ARCH_RULES", None)
        with scout.locked():
            d = scout.load()
            old = arch_item(d, "fpA", anchor="approve")                 # 앞서 고친 같은 묶음(저장소 · 규칙 · 파일)
            led = archcheck.ledger(d)["fps"]["fpA"]
            led.update(state=archcheck.FP_GONE, changes=["notes/move-approve-to-server"], madeAt="2026-12-01T10:00:00+09:00")
            old["status"] = scout.ST_MADE
            b = arch_item(d, "fpB", anchor="reject")
            scout.save(d)
        rows = [ev("scout-adopt", b["id"], "as=change\n이번 주에")]
        self.round(rows)
        self.assertEqual(rows[0][6], "채택(개선) — 새 요청으로 넘김(저장소 notes)")
        [line] = self.inbox()
        self.assertEqual((line["kind"], line["key"], line["status"], line["result"], line["type"], line["scout"], line["scoutAs"]),
                         ("propose", "notes", "received", "접수 — change 로 만드는 중", "개선", b["id"], "change"))
        self.assertEqual((line["repo"], line["repoPath"]), ("o/notes", self.repos[1]["paths"][0]))
        self.assertEqual((line["follows"], line["followsKind"]), ("notes/move-approve-to-server", "same-problem"))
        self.assertIn("같은 위반(규칙 C1 · src/views/Task.vue) 다시", line["followsWhy"])
        t = line["text"]
        self.assertTrue(t.startswith("개선(리팩토링) — 프런트가 승인 상태를 정함\n"), t[:80])
        for part in ("## 위반", "- 규칙: C1 진실의 원천은 서버", "- 심각도: 높음 · 위반", "`src/views/Task.vue:3` · reject", "들어온 커밋: ccccccc — 승인 단추 · PR #12",
                     "## 까닭\n화면이 상태를", "## 고칠 방향\n서버의 승인 API 로 옮김", "## 규칙 C1 원문", "--type 개선", "## 덧붙인 말\n이번 주에",
                     "## 같은 위반", "--follows notes/move-approve-to-server --follows-kind same-problem"):
            self.assertIn(part, t)
        self.assertEqual([x["url"] for x in line["attachments"]], ["https://github.com/o/notes/commit/" + "c" * 40, "https://github.com/o/notes/pull/12"])
        it = scout.load()["items"][b["id"]]
        self.assertEqual((it["status"], it["adopt"]["follows"]), ("채택", "notes/move-approve-to-server"))
        self.assertEqual(it["log"][-1], "채택 · 2026-12-05 21:00 · po · 개선 · 이번 주에 · 같은 위반 → notes/move-approve-to-server")
        self.assertEqual(scout.load()["arch"]["fps"]["fpB"]["state"], archcheck.FP_ADOPTED)
        # 오케스트레이터가 change 를 만들고 잇는다 → 지문 장부 「고치는 중」 · 같은 이슈 장부(follows.json)
        fp = events.fingerprints(rows)[0]
        self.assertEqual(events.link_request(fp, key=["notes/move-reject-to-server"], add=True, now=T0)[0], 0)
        scout.cycle(T0 + 60)
        d = scout.load()
        self.assertEqual((d["items"][b["id"]]["status"], d["arch"]["fps"]["fpB"]["state"], d["arch"]["fps"]["fpB"]["changes"]),
                         ("change 만듦", archcheck.FP_MADE, ["notes/move-reject-to-server"]))
        led = issues.load_follows()["notes/move-reject-to-server"]
        self.assertEqual((led["follows"], led["kind"], led["source"]), ("notes/move-approve-to-server", "same-problem", "scout"))
        self.assertEqual(d["items"][b["id"]]["log"][-1], "같은 이슈 · 2026-12-05 21:01 · notes/move-reject-to-server → 앞서 고친 change notes/move-approve-to-server")

    def test_adopt_without_prior_change_has_no_follows_and_unknown_repo_goes_auto(self):
        with scout.locked():
            d = scout.load()
            a = arch_item(d, "fp1")
            d["items"][a["id"]]["arch"]["repo"] = "erp"                 # 등록돼 있지 않은 저장소 → 저장소 미정(auto)
            scout.save(d)
        rows = [ev("scout-adopt", a["id"], "")]
        self.round(rows)
        [line] = self.inbox()
        self.assertEqual((line["key"], line["result"], line["repo"], line["type"]), ("auto", "접수 — 저장소 배분 대기", None, "개선"))
        self.assertNotIn("follows", line)
        self.assertNotIn("## 같은 위반", line["text"])
        self.assertEqual(rows[0][6], "채택(개선) — 새 요청으로 넘김(저장소 배분 대기)")

    def test_demo_deepen_refused_and_drop_marks_fingerprint(self):
        with scout.locked():
            d = scout.load()
            a = arch_item(d, "fp1")
            scout.save(d)
        rows = [ev("scout-adopt", a["id"], "as=demo"), ev("scout-deepen", a["id"], "더 봐 주세요", at="2026-12-05T21:01:00+09:00")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [scout.ARCH_ONLY_CHANGE, scout.ARCH_NO_DEEPEN])
        self.assertEqual(self.inbox(), [])
        rows = [ev("scout-drop", a["id"], "reason=known\n이미 고치기로 함", at="2026-12-05T21:02:00+09:00")]
        self.round(rows)
        d = scout.load()
        self.assertEqual(d["items"][a["id"]]["status"], "버림")
        self.assertEqual((d["arch"]["fps"]["fp1"]["state"], d["arch"]["fps"]["fp1"]["reason"]), (archcheck.FP_DROPPED, "이미 알고 있음 — 이미 고치기로 함"))


# ---- 조사 에이전트 회차(run.py arch · tick) --------------------------------------------------------------------------

FAKE_CLAUDE = r'''
import json, os, sys
scn = json.load(open(sys.argv[1]))
prompt = sys.stdin.read()
files = []
for root, _, names in os.walk("repo"):
    files += [os.path.relpath(os.path.join(root, n), "repo").replace(os.sep, "/") for n in names]
log = os.path.join(os.path.dirname(sys.argv[1]), "claude-calls.jsonl")
with open(log, "a") as f:
    f.write(json.dumps({"args": sys.argv[2:], "cwd": os.getcwd(), "env": sorted(os.environ), "prompt": prompt, "files": sorted(files),
                        "inputs": sorted(os.listdir("input"))}, ensure_ascii=False) + "\n")
if scn.get("fail"):
    print(json.dumps({"type": "result", "is_error": True, "result": "Claude usage limit reached"})); sys.exit(1)
out = scn["weekly"] if "저장소 전체에서" in prompt else scn["daily"]
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "```json\n" + json.dumps(out, ensure_ascii=False) + "\n```",
                  "total_cost_usd": 0.02, "num_turns": 5}))
'''


def gitc(cwd, when, *args):
    """시각을 정해 git 을 부른다(범위 · blame 시험)."""
    d = dt.datetime.fromtimestamp(when, KST).isoformat()
    return H.sh(["git", "-c", "init.defaultBranch=main"] + list(args), cwd, env={"GIT_AUTHOR_DATE": d, "GIT_COMMITTER_DATE": d})


VUE = """<script>
export default {
  methods: { approve() { this.task.status = 'approved'; return save(this.task) } }
}
</script>
"""


class RunBase(unittest.TestCase):
    weekday = None

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-arch-run-"))
        self.state = os.path.join(self.root, "state")
        self.fake = os.path.join(self.root, "fake")
        self.rules = os.path.join(self.root, "rules")
        self.reports = os.path.join(self.root, "reports")
        os.makedirs(self.state)
        os.makedirs(self.fake)
        H.write(os.path.join(self.rules, "notes.md"), RULES)
        with open(os.path.join(self.fake, "claude.py"), "w") as f:
            f.write(textwrap.dedent(FAKE_CLAUDE))
        self.scn = os.path.join(self.fake, "scenario.json")
        self.scenario({"daily": {"findings": []}, "weekly": {"findings": [], "overview": "고칠 것 없음"}})
        # 대상 저장소(원격 없음 → 로컬 main) — 12-06 처음 커밋 · 12-08 PR #12 병합
        self.repo = os.path.join(self.root, "notes")
        os.makedirs(self.repo)
        gitc(self.repo, at(6, 10), "init", "-q")
        for p, body in (("server/routes/tasks.js", "const sessions = new Map()\nexport function list() { return [] }\n"),
                        ("src/views/Task.vue", "<script>\nexport default {}\n</script>\n"), ("server/sql/010_fn.sql", "create function f() returns int as $$ select 1 $$;\n"),
                        ("docs/guide.md", "# 안내\n"), ("e2e/a.spec.js", "test()\n"), ("README.md", "x\n"), ("openspec/config.yaml", "schema: spec-driven\n")):
            H.write(os.path.join(self.repo, p), body)
        gitc(self.repo, at(6, 10), "add", "-A")
        gitc(self.repo, at(6, 10), "commit", "-q", "-m", "처음")
        self.c0 = gitc(self.repo, at(6, 10), "rev-parse", "HEAD").strip()
        gitc(self.repo, at(8, 20), "checkout", "-q", "-b", "feat/approve")
        H.write(os.path.join(self.repo, "src/views/Task.vue"), VUE)
        H.write(os.path.join(self.repo, "docs/guide.md"), "# 안내\n승인 단추\n")
        gitc(self.repo, at(8, 20), "commit", "-q", "-am", "승인 단추를 화면에")
        self.c1 = gitc(self.repo, at(8, 20), "rev-parse", "HEAD").strip()
        gitc(self.repo, at(8, 21), "checkout", "-q", "main")
        gitc(self.repo, at(8, 21), "merge", "-q", "--no-ff", "-m", "Merge pull request #12 from o/feat-approve", "feat/approve")
        self.head = gitc(self.repo, at(8, 21), "rev-parse", "HEAD").strip()
        self.repos_file = os.path.join(self.root, "repos.json")
        with open(self.repos_file, "w") as f:
            json.dump({"repos": [{"short": "notes", "repo": None, "paths": [self.repo]}, {"short": "erp", "repo": None, "paths": [self.repo]}]}, f)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def scenario(self, d):
        with open(self.scn, "w") as f:
            json.dump(d, f, ensure_ascii=False)

    def commit(self, when, path, body, msg):
        H.write(os.path.join(self.repo, path), body)
        gitc(self.repo, when, "add", "-A")
        gitc(self.repo, when, "commit", "-q", "-m", msg)
        return gitc(self.repo, when, "rev-parse", "HEAD").strip()

    def run_py(self, *args, now, extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SCOUT_", "CHANGEBOARD_"))}
        py = sys.executable
        env.update({"CHANGEBOARD_STATE_DIR": self.state, "CHANGEBOARD_CONFIG_DIR": os.path.join(self.root, "config"), "CHANGEBOARD_NO_KICK": "1",
                    "CHANGEBOARD_REPOS": self.repos_file, "SCOUT_NOW": str(now), "SCOUT_ARCH_RULES": self.rules, "SCOUT_ARCH_REPORTS": self.reports,
                    "SCOUT_CLAUDE_CMD": "%s %s %s" % (py, os.path.join(self.fake, "claude.py"), self.scn), "SCOUT_POLISH": "0",
                    "SCOUT_SPECS": os.path.join(self.root, "no-specs"), "ANTHROPIC_API_KEY": "sk-test-should-not-pass",
                    "SCOUT_DAILY": "0", "SCOUT_GEMINI_CMD": "false", "SCOUT_ARCH_FETCH": "0",
                    "SCOUT_ARCH_BASELINE": os.path.join(self.root, "baseline")})   # 기준선은 BaselineRunTest 에서만   # 시장 조사 · Gemini 는 test_scout_run.py 에서
        if self.weekday:
            env["SCOUT_ARCH_WEEKDAY"] = self.weekday
        env.update(extra or {})
        r = subprocess.run([py, RUN] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=180)
        self.out, self.err = r.stdout, r.stderr
        return r.returncode

    def data(self):
        with open(os.path.join(self.state, "scout.json")) as f:
            return json.load(f)

    def calls(self):
        p = os.path.join(self.fake, "claude-calls.jsonl")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [json.loads(x) for x in f if x.strip()]

    def inbox(self):
        p = os.path.join(self.state, "inbox.jsonl")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [json.loads(x) for x in f if x.strip()]


def finding(rule="L1", file="repo/src/views/Task.vue", line=3, anchor="approve", severity="high", **kw):
    f = {"rule": rule, "kind": "violation", "severity": severity, "file": file, "line": line, "anchor": anchor,
         "title": "화면이 승인 상태를 정함", "why": "프런트가 status 를 approved 로 바꿔 저장해요.", "fix": "서버 승인 API 로", "known": None}
    f.update(kw)
    return f


class DailyRunTest(RunBase):
    weekday = "sun"             # 주간 점검은 따로(이번 주 일요일 전에는 돌지 않게)

    def test_first_daily_range_items_fingerprints_severity_warning(self):
        self.scenario({"daily": {"findings": [
            finding(), finding(rule="Z9"), finding(rule="L5", severity="중간", line=999, anchor="", title="같은 판정이 두 곳"),
            finding(rule="L1", file="docs/guide.md"), finding(line=4)], "notes": "메모"}})
        self.assertEqual(self.run_py("arch", "--repo", "notes", now=at(9)), 0, self.err)
        d = self.data()
        items = sorted(d["items"].values(), key=lambda x: x["id"])
        self.assertEqual([(i["id"], i["kind"], i["arch"]["rule"], i["arch"]["severity"]) for i in items],
                         [("R-1209-01", "arch", "L1", "high"), ("R-1209-02", "arch", "L5", "medium")])   # 모르는 규칙 · 없는 파일 · 같은 지문은 뺌
        a = items[0]["arch"]
        self.assertEqual((a["file"], a["line"], a["anchor"], a["commit"], a["pr"], a["kind"]), ("src/views/Task.vue", 3, "approve", self.c1, 12, "violation"))
        self.assertIsNone(items[1]["arch"]["line"])                    # 파일 밖 줄 번호는 버림
        self.assertTrue(items[0]["log"][0].startswith("찾음 · 2026-12-09 05:00 · 아키텍처 점검(하루 · notes)"))
        self.assertEqual({r[0]: r[-1] for r in scout.rows(d, at(9))}["R-1209-01"], "V-01 · 규칙 L1 · 위반 · src/views/Task.vue:3 · 커밋 %s · PR #12" % self.c1[:7])
        # 장부: 마지막 점검 커밋 · 지문
        self.assertEqual((d["arch"]["repos"]["notes"]["commit"], d["arch"]["repos"]["notes"]["day"]), (self.head, "2026-12-09"))
        fp1 = "notes/V-01"                                               # 번호는 저장소마다 V-01 부터(기준선이 없으면)
        self.assertEqual((d["arch"]["fps"][fp1]["state"], d["arch"]["fps"][fp1]["item"], d["arch"]["fps"]["notes/V-02"]["rule"]), ("open", "R-1209-01", "L5"))
        self.assertEqual(d["items"]["R-1209-01"]["arch"]["vid"], "V-01")
        self.assertEqual(d["seen"], [])
        # 회차 · 경고 줄(새 「높음」만) · 조사 회차 줄
        [run] = d["runs"]
        self.assertEqual((run["mode"], run["status"], run["focus"]), ("arch", "끝", "notes"))
        self.assertIn("새 2(높음 1) · 아는 위반 0 · 뺌 2 · %s..%s(2커밋 · 코드 1개)" % (self.c0[:7], self.head[:7]), run["note"])
        self.assertIn("처음 점검 — 하루 전부터", run["note"])
        warn, line = self.inbox()
        self.assertEqual((warn["kind"], warn["key"], warn["status"], warn["items"]), ("arch-warn", "notes", "높음 1", ["R-1209-01"]))
        self.assertTrue(warn["result"].startswith("아키텍처 경고 — notes 높음 1건 새로(하루 점검): R-1209-01 V-01 · 규칙 L1 · 위반 · src/views/Task.vue:3"), warn["result"])
        self.assertEqual((line["kind"], line["key"], line["items"]), ("scout", "arch-notes", ["R-1209-01", "R-1209-02"]))
        with open(os.path.join(self.state, "collector.log")) as f:
            self.assertIn("조사: 아키텍처 점검(하루) 끝 — notes — 새 2", f.read())
        # 헤드리스 Claude: 읽기 전용 도구 · opus · 회차 폴더 · 코드만 꺼낸 사본 · 규칙 · diff
        [call] = self.calls()
        args = call["args"]
        self.assertEqual(args[args.index("--tools") + 1], "Read,Grep,Glob")
        self.assertEqual(args[args.index("--model") + 1], "opus")
        for x in ("--restricted", "--strict-mcp-config", "-p"):
            self.assertIn(x, args)
        self.assertNotIn("Write", " ".join(args))
        self.assertFalse([k for k in call["env"] if k.startswith(("ANTHROPIC", "SCOUT", "CHANGEBOARD"))])
        self.assertEqual(call["files"], ["openspec/config.yaml", "server/routes/tasks.js", "server/sql/010_fn.sql", "src/views/Task.vue"])
        self.assertEqual(call["inputs"], ["diff.patch", "rules.md"])
        p = call["prompt"]
        for part in ("### L1 판정은 서버에", "this.task.status = 'approved'", "- %s 승인 단추를 화면에 — src/views/Task.vue" % self.c1[:7],
                     "(그 밖의 커밋 1개 — 병합 · 문서 · 그림만 바꿈)", "- M src/views/Task.vue", "지난 점검 뒤 들어온 변경"):   # 커밋 목록은 코드를 바꾼 것만
            self.assertIn(part, p)
        self.assertNotIn("docs/guide.md", p.split("### 바뀐 코드 파일")[1].split("## diff")[0])   # 코드 아닌 파일은 범위에서 뺌
        self.assertFalse(os.path.exists(os.path.join(call["cwd"], "repo")), "코드 사본은 회차 뒤 지움")
        self.assertTrue(os.path.exists(os.path.join(call["cwd"], "claude-answer.json")))

        # 같은 날 tick — 하루 점검은 한 번(주간은 수요일이라 아직)
        self.assertEqual(self.run_py("tick", now=at(9, 5, 30)), 0, self.err)
        self.assertEqual(len(self.calls()), 1)

        # 다음 날: 장부 커밋 뒤의 변경만 · 아는 위반(known · 같은 지문)은 새로 세지 않음 · 낮음은 경고 없음
        c2 = self.commit(at(9, 12), "src/views/Task.vue", VUE.replace("approve()", "// 승인\n    approve()"), "승인 주석")
        self.scenario({"daily": {"findings": [finding(line=4, known="V-01"), finding(rule="U4", file="server/routes/tasks.js", line=1, anchor="sessions",
                                                                                     severity="low", title="새 설정 값")]}})
        self.assertEqual(self.run_py("tick", now=at(10)), 0, self.err)
        d = self.data()
        self.assertEqual(len(d["items"]), 3)
        self.assertEqual((d["items"]["R-1210-01"]["arch"]["severity"], d["items"]["R-1210-01"]["arch"]["vid"]), ("low", "V-03"))
        self.assertEqual((d["arch"]["fps"][fp1]["seen"], d["arch"]["fps"][fp1]["line"]), (2, 4))
        self.assertEqual(d["arch"]["repos"]["notes"]["commit"], c2)
        self.assertIn("%s..%s(1커밋" % (self.head[:7], c2[:7]), d["runs"][-1]["note"])
        self.assertIn("아는 위반 1", d["runs"][-1]["note"])
        self.assertEqual([x["kind"] for x in self.inbox()], ["arch-warn", "scout", "scout"])   # 새 높음 없음 → 경고 없음
        p = self.calls()[-1]["prompt"]
        self.assertIn("- V-01 · 규칙 L1 · src/views/Task.vue:3 · approve · 높음 · 조사 칸에 있음", p)   # 아는 위반을 프롬프트에
        self.assertNotIn("승인 단추를 화면에", p)                        # 지난 범위의 커밋은 다시 보지 않음
        # 새 커밋이 없으면 모델을 부르지 않는다
        self.assertEqual(self.run_py("arch", "--repo", "notes", now=at(11)), 0, self.err)
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("새 커밋 없음", self.data()["runs"][-1]["note"])
        self.assertEqual(self.data()["arch"]["repos"]["notes"]["day"], "2026-12-11")

    def test_overflow_failure_and_unknown_repo(self):
        self.scenario({"fail": True})
        self.assertEqual(self.run_py("arch", "--repo", "notes", now=at(9)), 1)
        d = self.data()
        self.assertEqual(d["runs"][-1]["status"], "실패")
        self.assertNotIn("notes", d["arch"].get("repos", {}))           # 실패면 장부 커밋을 앞으로 옮기지 않는다(다음 회차가 다시 봄)
        self.assertEqual(self.run_py("arch", "--repo", "erp", now=at(9)), 1)   # 규칙 파일이 없음
        self.assertIn("규칙 파일이 없거나", self.data()["runs"][-1]["note"])
        many = [finding(anchor="f%d" % i, severity="medium") for i in range(5)]
        os.makedirs(os.path.join(self.root, "config"), exist_ok=True)
        with open(os.path.join(self.root, "config", "scout.json"), "w") as f:
            json.dump({"arch": {"dailyMax": 3}}, f)
        self.scenario({"daily": {"findings": many}})
        self.assertEqual(self.run_py("arch", "--repo", "notes", now=at(9, 6)), 0, self.err)
        d = self.data()
        self.assertEqual(len(d["items"]), 3)
        self.assertIn("상한 넘음 2", d["runs"][-1]["note"])
        self.assertEqual(sorted(e["state"] for e in d["arch"]["fps"].values()), ["open", "open", "open", "report", "report"])

    def test_dry_writes_nothing(self):
        self.scenario({"daily": {"findings": [finding()]}})
        self.assertEqual(self.run_py("arch", "--repo", "notes", "--since-days", "3", "--dry", "--out", os.path.join(self.root, "dry.json"), now=at(9)), 0, self.err)
        self.assertEqual(os.listdir(self.state), ["scout-runs"])         # 상태 폴더에는 회차 폴더(프롬프트 · 답)만 — 큐 · 장부 · 잠금 · 로그 · inbox 없음
        self.assertIn("| V-01 | 높음 | L1 | 위반 | `src/views/Task.vue:3` · approve | 화면이 승인 상태를 정함 |", self.out)
        self.assertIn("새로(V-01)", self.out)
        with open(os.path.join(self.root, "dry.json")) as f:
            j = json.load(f)
        self.assertEqual((j["status"], j["findings"][0]["pr"]), ("끝(보기만)", 12))
        self.assertIn("최근 3일", j["note"])
        self.assertEqual(len(self.calls()), 1)


class WeeklyRunTest(RunBase):
    def test_weekly_report_items_comparison_and_due(self):
        fp1 = "notes/V-01"
        self.scenario({"daily": {"findings": [finding(), finding(rule="L5", severity="medium", anchor="", title="같은 판정")]}})
        self.assertEqual(self.run_py("arch", "--repo", "notes", now=at(9)), 0, self.err)   # 수요일 하루 점검 — 항목 2
        fp_l5, fp_low = "notes/V-02", "notes/V-03"
        d = self.data()
        archcheck.touch_fp(d, fp_low, {"repo": "notes", "rule": "U4", "file": "server/routes/tasks.js", "anchor": "list", "severity": "low", "title": "옛 낮음",
                                       "line": 2}, at(9), "daily", state=archcheck.FP_REPORT)
        with open(os.path.join(self.state, "scout.json"), "w") as f:
            json.dump(d, f, ensure_ascii=False)
        # 월요일 05시 tick — 하루(새 커밋 없음 → 모델 안 부름) + 주간
        self.scenario({"weekly": {"findings": [finding(known="V-01"), finding(rule="P1", file="server/routes/tasks.js", line=1, anchor="sessions", title="세션을 메모리에"),
                                               finding(rule="L4", file="server/sql/010_fn.sql", line=1, anchor="f", severity="medium", title="SQL 함수에 업무")],
                                  "resolved": ["V-03"], "overview": "프런트 판정이 몰려 있어요.\n서버로 옮기는 것이 먼저예요."}})
        self.assertEqual(self.run_py("tick", now=at(14)), 0, self.err)
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("저장소 전체에서", self.calls()[-1]["prompt"])
        self.assertIn("- V-01 · 규칙 L1", self.calls()[-1]["prompt"])  # 아는 위반을 다시 확인하게
        d = self.data()
        rp = os.path.join(self.reports, "notes-2026-12-14.md")
        self.assertTrue(os.path.isfile(rp))
        with open(rp) as f:
            rep = f.read()
        for part in ("# 아키텍처 주간 점검 — notes · 2026-12-14", "지난 점검: 없음(처음 점검)", "| 높음 | 2 | — | — |", "| 중간 | 1 | — | — |",
                     "새로 나옴 2 · 그대로 1 · 사라짐 1 · 다시 확인 못 함 1", "프런트 판정이 몰려 있어요.", "## 새로 나온 위반", "`server/routes/tasks.js:1` · sessions",
                     "## 사라진 위반", "옛 낮음", "## 다시 확인하지 못한 아는 위반", "같은 판정", "| L1 | 판정은 서버에 | 1 | 0 | 0 |"):
            self.assertIn(part, rep)
        wk = [i for i in d["items"].values() if (i.get("arch") or {}).get("weekly")]
        self.assertEqual(len(wk), 1)
        wk = wk[0]
        self.assertEqual((wk["status"], wk["title"], wk["arch"]["report"], wk["arch"]["counts"]),
                         ("보고 있음", "주간 아키텍처 점검 — notes 2026-12-14", rp, {"high": 2, "medium": 1, "low": 0}))
        self.assertTrue(wk["report"].startswith("# 아키텍처 주간 점검"))
        self.assertEqual(wk["sources"][0], {"title": "주간 점검 보고 · %s" % archcheck.shown_path(rp), "url": ""})
        r = dict(zip(scout.HEADER, scout.rows(d, at(14))[0]))
        self.assertEqual((r["심각도"], r["위반"]), ("", "주간 점검 · notes · 높음 2 · 중간 1 · 낮음 0"))
        new_high = [i for i in d["items"].values() if (i.get("arch") or {}).get("rule") == "P1"]
        self.assertEqual(len(new_high), 1)                              # 새 「높음」만 항목 — 중간(L4)은 보고서 · 장부에만
        self.assertEqual(new_high[0]["arch"]["report"], rp)
        self.assertIn({"title": "주간 점검 보고 · %s" % archcheck.shown_path(rp), "url": ""}, new_high[0]["sources"])
        fp_l4 = "notes/V-05"                                             # 새 위반: P1 → V-04 · L4 → V-05
        self.assertEqual((d["arch"]["fps"][fp_l4]["state"], d["arch"]["fps"][fp_low]["state"], d["arch"]["fps"][fp_l5]["state"]), ("report", "gone", "open"))
        w = d["arch"]["repos"]["notes"]["weekly"]
        self.assertEqual((w["week"], w["day"], w["report"], w["item"], w["counts"]), ("2026-W51", "2026-12-14", rp, wk["id"], {"high": 2, "medium": 1, "low": 0}))
        warn = [x for x in self.inbox() if x["kind"] == "arch-warn"][-1]
        self.assertEqual((warn["items"], warn["report"]), ([new_high[0]["id"]], rp))
        self.assertIn("(주간 점검)", warn["result"])
        self.assertEqual(d["runs"][-1]["mode"], "arch-weekly")
        self.assertEqual(d["runs"][-2]["note"].split(" — ")[1], "새 커밋 없음")

        # 같은 주 다시(화요일 05시): 주간은 이미 돈 주 · 06시는 점검 없음
        self.assertEqual(self.run_py("tick", now=at(15)), 0, self.err)
        self.assertEqual(self.run_py("tick", now=at(15, 6)), 0, self.err)
        self.assertEqual(len(self.calls()), 2)

        # 다음 주 월요일: SQL 파일을 지움(→ 사라짐) · 지난주 대비 · 지난 요약은 「다음 주 점검으로 대신함」
        self.commit(at(16, 10), "server/sql/010_fn.sql", "", "빈 파일")
        os.remove(os.path.join(self.repo, "server/sql/010_fn.sql"))
        gitc(self.repo, at(16, 11), "commit", "-q", "-am", "SQL 함수 지움")
        fp_p1 = "V-04"
        self.scenario({"daily": {"findings": []},
                       "weekly": {"findings": [finding(known=fp1), finding(rule="P1", file="server/routes/tasks.js", line=1, anchor="sessions", known=fp_p1),
                                               finding(rule="L5", severity="low", anchor="", known="V-02")], "overview": ""}})
        self.assertEqual(self.run_py("tick", now=at(21)), 0, self.err)
        with open(os.path.join(self.reports, "notes-2026-12-21.md")) as f:
            rep2 = f.read()
        for part in ("지난 점검: 2026-12-14", "notes-2026-12-14.md", "| 높음 | 2 | 2 | 0 |", "| 중간 | 0 | 1 | -1 |", "| 낮음 | 1 | 0 | +1 |",
                     "새로 나옴 0 · 그대로 3 · 사라짐 1", "파일이 없어짐", "(모델이 소견을 남기지 않음)"):
            self.assertIn(part, rep2)
        d = self.data()
        self.assertEqual(d["arch"]["fps"][fp_l4]["state"], "gone")
        old = d["items"][wk["id"]]
        self.assertEqual(old["status"], "버림")
        self.assertIn("다음 주 점검", old["log"][-1])
        self.assertEqual([x for x in self.inbox() if x["kind"] == "arch-warn"].__len__(), 2)   # 이번 주는 새 높음 없음(수요일 하루 · 지난주 주간뿐)

    def test_weekday_setting(self):
        self.assertEqual(self.run_py("tick", now=at(14), extra={"SCOUT_ARCH_WEEKDAY": "wed"}), 0, self.err)   # 월요일 — 수요일로 정함
        self.assertEqual([c for c in self.calls() if "저장소 전체에서" in c["prompt"]], [])
        self.assertEqual(self.run_py("tick", now=at(16), extra={"SCOUT_ARCH_WEEKDAY": "wed"}), 0, self.err)
        self.assertEqual(len([c for c in self.calls() if "저장소 전체에서" in c["prompt"]]), 1)
        self.assertEqual(self.run_py("tick", now=at(23), extra={"SCOUT_ARCH": "0"}), 0)            # 끔(다음 주 수요일이어도)
        self.assertEqual(len(self.calls()), 1)


class BaselineRunTest(RunBase):
    """(기준선) 현황 보고서의 위반(V-01~)을 장부에 이미 아는 위반으로 — 하루 점검은 새로 생긴 위반만 · 번호는 이어서 · 보안은 위치와 성격만."""

    def baseline(self):
        H.write(os.path.join(self.root, "baseline", "notes.json"), json.dumps({"repo": "notes", "date": "2026-12-07", "commit": self.c0, "source": "~/reports/x.md",
            "violations": [
                {"vid": "V-01", "rule": "L1", "severity": "high", "file": "src/views/Task.vue", "line": 3, "anchor": "approve", "title": "화면이 승인 상태를 정함(기준선)"},
                {"vid": "V-02", "rule": "P1", "severity": "high", "file": "server/routes/tasks.js", "line": 1, "anchor": "sessions",
                 "title": "보안 — 세션 저장 위치의 접근 범위(위치와 성격만)", "security": True},
                {"vid": "V-03", "rule": "U4", "severity": "low", "file": "docs/guide.md", "line": 1, "anchor": "", "title": "설명서에 기본값 없음"}]},
            ensure_ascii=False))

    def test_daily_reports_only_new_and_continues_numbers(self):
        self.baseline()
        SECRET = "이 헤더를 빼고 부르면 다른 회사 세션이 보임"
        self.scenario({"daily": {"findings": [
            finding(),                                                                       # 기준선 V-01 과 글자 그대로 같음 → 아는 위반
            finding(rule="P1", file="server/routes/tasks.js", line=1, anchor="sessions", known="V-02", title=SECRET, why=SECRET, fix=SECRET),
            finding(rule="L5", severity="medium", anchor="", title="같은 판정이 두 곳"),       # 새 위반 → V-04
            finding(rule="P1", file="server/sql/010_fn.sql", line=1, anchor="f", security=True, title="보안 — SQL 함수의 권한 범위", why=SECRET)]}})
        self.assertEqual(self.run_py("arch", "--repo", "notes", now=at(9)), 0, self.err)
        d = self.data()
        fps = d["arch"]["fps"]
        self.assertEqual(sorted(fps), ["notes/V-01", "notes/V-02", "notes/V-03", "notes/V-04", "notes/V-05"])
        self.assertEqual([fps["notes/V-0%d" % i]["state"] for i in (1, 2, 3)], ["baseline", "baseline", "baseline"])
        self.assertEqual((fps["notes/V-01"]["seen"], fps["notes/V-02"]["seen"], fps["notes/V-03"]["seen"]), (1, 1, 0))
        self.assertEqual(fps["notes/V-02"]["title"], "보안 — 세션 저장 위치의 접근 범위(위치와 성격만)")
        items = sorted(d["items"].values(), key=lambda x: x["id"])
        self.assertEqual([(i["arch"]["vid"], i["arch"]["rule"]) for i in items], [("V-04", "P1"), ("V-05", "L5")])   # 새로 생긴 것만 · 번호는 이어서(높음 먼저)
        sec = items[0]
        self.assertEqual((sec["summary"], sec["arch"]["why"], sec["arch"]["fix"], sec["arch"]["sensitive"]), (archcheck.SECURITY_NOTE, "", "", True))
        self.assertEqual({r[0]: r[-1] for r in scout.rows(d, at(9))}[sec["id"]],
                         "V-04 · 규칙 P1 · 위반 · 보안 · server/sql/010_fn.sql:1 · 커밋 %s" % self.c0[:7])
        # 장부 · 시트 · inbox 어디에도 우회 방법 글이 없음
        blob = json.dumps(d, ensure_ascii=False) + json.dumps(scout.rows(d, at(9)), ensure_ascii=False) + json.dumps(self.inbox(), ensure_ascii=False)
        self.assertNotIn(SECRET, blob)
        rl = d["arch"]["repos"]["notes"]
        self.assertEqual((rl["baseline"]["count"], rl["commit"], rl["weekly"]["baseline"], rl["weekly"]["counts"]),
                         (3, self.head, True, {"high": 2, "medium": 0, "low": 1}))
        note = d["runs"][-1]["note"]
        self.assertIn("%s..%s" % (self.c0[:7], self.head[:7]), note)     # 첫 하루 점검은 기준선이 본 커밋 뒤부터
        self.assertIn("기준선 3건을 장부에 넣음", note)
        self.assertIn("아는 위반 2", note)
        self.assertNotIn("처음 점검", note)
        p = self.calls()[-1]["prompt"]
        self.assertIn("- V-02 · 규칙 P1 · server/routes/tasks.js:1 · sessions · 높음 · 기준선 · 보안 · 보안 — 세션 저장 위치", p)
        self.assertIn("새로 생긴 위반만", p)
        [warn] = [x for x in self.inbox() if x["kind"] == "arch-warn"]
        self.assertEqual(warn["items"], [sec["id"]])
        # 기준선 주(12-07 · W50)는 이미 기준이 있어 주간을 돌지 않음 → 다음 주 월요일 주간 보고는 기준선과 견줌 · 보안 줄은 성격만
        self.scenario({"weekly": {"findings": [finding(known="V-01"), finding(rule="P1", file="server/routes/tasks.js", line=1, anchor="sessions", known="V-02",
                                                                         why=SECRET, fix=SECRET, title=SECRET)],
                                  "resolved": [], "overview": "기준선과 비슷해요."}})
        self.assertEqual(self.run_py("tick", now=at(10)), 0, self.err)
        self.assertEqual([c for c in self.calls() if "저장소 전체에서" in c["prompt"]], [])
        self.assertEqual(self.run_py("tick", now=at(14)), 0, self.err)
        with open(os.path.join(self.reports, "notes-2026-12-14.md")) as f:
            rep = f.read()
        for part in ("지난 점검: 2026-12-07 · `%s` · x.md (현황 보고서 — 기준선)" % self.c0[:7], "| 높음 | 2 | 2 | 0 |",
                     "| V-02 | 높음 | P1 | `server/routes/tasks.js:1` · sessions | (보안) 보안 — 세션 저장 위치의 접근 범위(위치와 성격만) | — |",
                     "(보안) 표시는 위치와 성격만"):
            self.assertIn(part, rep)
        self.assertNotIn(SECRET, rep)
        self.assertNotIn(SECRET, json.dumps(self.data(), ensure_ascii=False))

    def test_dry_uses_baseline_without_writing(self):
        self.baseline()
        self.scenario({"daily": {"findings": [finding(), finding(rule="L5", severity="medium", anchor="")]}})
        self.assertEqual(self.run_py("arch", "--repo", "notes", "--dry", now=at(9)), 0, self.err)
        self.assertEqual(os.listdir(self.state), ["scout-runs"])
        self.assertIn("아는 위반 V-01(기준선)", self.out)
        self.assertIn("새로(V-04)", self.out)
        self.assertIn("기준선 3건을 장부에 넣음", self.out)


if __name__ == "__main__":
    unittest.main()
