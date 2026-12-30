"""(v1.38) 영향 수준 — record.md 의 줄 읽기 · 코드에 있는 것과 견주기 · 칸과 문서의 꼴 · tools/impact-level.py(가짜 claude): 적기 · 관문(모델 0회) · 요청한 보고서 ·
두 번 눌러도 한 번 · 근거 확인 · 부르는 곳 · 운영의 양 · 수집기가 바뀜을 알아보기. 진짜 모델 · 운영 · 네트워크를 부르지 않는다."""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers as H
from changeboard import config, core, events, gitlocal, impactlevel as il, roles, sheet, textutil
from test_requests import PEOPLE, ProcessorBase, ev

ROOT = os.path.dirname(config.COLLECTOR_DIR)
TOOL = os.path.join(ROOT, "tools", "impact-level.py")
PG = os.environ.get("CHANGEBOARD_ATLAS_PYTHON") or os.path.expanduser("~/.cache/change-board/atlas/venv/bin/python")
if os.path.exists(PG):
    os.environ.setdefault("CHANGEBOARD_ATLAS_PYTHON", PG)      # 도구가 같은 문법기를 쓰게(기본 자리는 작업 공간의 상태 폴더)

# 물은 글에 든 낱말로 답을 고른다. 답이 목록이면 부를 때마다 하나씩.
FAKE = r'''
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
prompt = sys.stdin.read()
log = os.path.join(here, "calls.jsonl")
n = len(open(log).readlines()) if os.path.exists(log) else 0
open(log, "a").write(json.dumps({"args": sys.argv[1:], "prompt": prompt, "env": sorted(os.environ)}) + "\n")
scn = json.load(open(os.path.join(here, "scn.json")))
kind = "callers" if "## 후보" in prompt else "estimate" if "## 잰 값" in prompt else "expected" if "아직 만들지 않았다" in prompt else "actual"
ans = scn.get(kind)
if isinstance(ans, list):
    ans = ans[0] if "다시 묻는 까닭" not in prompt else ans[1]
if ans is None:
    print(json.dumps({"is_error": True, "result": "usage limit"})); sys.exit(1)
print(json.dumps({"result": json.dumps(ans, ensure_ascii=False), "total_cost_usd": 0.02}))
'''
FULL = {"migration": "켤 때 한 번 채운다", "time": "행 수에 비례", "lock": "행 잠금", "rollback": "칸을 지운다", "irreversible": "없음 — 옛 칸이 남는다", "order": "SQL 먼저", "coexist": "옛 판도 돈다", "fix": ""}


def item(level, file, quote, **kw):
    return dict({"level": level, "kind": "code", "name": "이름", "what": "바뀜", "before": "", "after": "", "moves": False, "facts": [], "look": [], "evidence": [{"file": file, "quote": quote}]}, **kw)


def judged(level, at, items=None, **kw):
    return dict({"level": level, "also": [], "at": at, "summary": level + " 결론", "items": items or [], "tables": [], "report": {}, "callers": None, "touch": [], "unknown": []}, **kw)


class ShapeTest(unittest.TestCase):
    def rec(self, *lines):
        return "# 기록\n\n## 영향 수준\n\n" + "\n".join(lines) + "\n\n## 시험\n\n- 실제 · 2026-12-30 09:00 · 화면 · 다른 절\n"

    def test_nothing_written_is_not_a_level(self):
        s = il.summary(None, {}, {})
        self.assertEqual((s["level"], s["state"], il.line(s)), ("", "판정 없음", "판정 없음"))
        self.assertIsNone(il.summary(None, {}, {}, ended=True))
        s = il.summary(self.rec("- 실제 · 2026-12-27 09:00 · 작음 · 까닭", "- 화면만"), {}, {})
        self.assertEqual((s["level"], s["why"]), ("", "적은 줄의 꼴이 틀림"))
        got, bad = il.read_levels(self.rec("- 실제 · 2026-12-27 09:00 · 화면 · 까닭", "- 검증 · 2026-12-27 10:00 · 단계 A+B · 통과"))   # 다른 도구가 파일 끝에 붙인 줄
        self.assertEqual((got["actual"]["level"], bad), ("ui", []))
        self.assertEqual(len(il.read_levels(self.rec("- 실제 · 2026-12-27 09:00 · 화면 +API · 까닭", "- 실제 · 2026-12-27 09:00 · 화면"))[1]), 2)

    def test_actual_beats_expected_human_beats_both(self):
        e, a = "- 예상 · 2026-12-27 09:00 · 더하기 · 칸을 더한다", "- 실제 · 2026-12-27 12:00 · 자료 바꿈 +API · 쌓인 것을 옮긴다 · 응답도 바뀜"
        s = il.summary(self.rec(e), {}, {})
        self.assertEqual((s["level"], s["phase"], il.line(s)), ("add", "expected", "더하기 · 예상"))
        s = il.summary(self.rec(e, "- 실제 · 2026-12-27 10:00 · 화면 · 옛 줄", a), {}, {})
        self.assertEqual((s["level"], s["also"], s["phase"], s["diff"], s["summary"]), ("data", ["api"], "actual", True, "쌓인 것을 옮긴다 · 응답도 바뀜"))
        self.assertEqual(il.line(s), "자료 바꿈 +API · 예상과 다름")
        s = il.summary(self.rec("- 사람이 고침 · 2026-12-27 11:00 · 코드 안 · 시험 자료만 (PO)", e, a), {}, {})      # 뒤에 다시 적어도 사람이 고친 것이 위
        self.assertEqual((s["level"], s["also"], s["human"]["was"], s["summary"]), ("code", [], "data", "시험 자료만 (PO)"))

    def test_code_facts_are_shown_when_larger_than_the_written_level(self):
        sql = {"tables": [{"name": "public.a", "op": "add", "file": "1.sql", "rows": []}, {"name": "public.b", "op": "change", "file": "1.sql", "rows": [{"op": "add", "what": "칸 x"}]}],
               "statements": [{"kind": "delete", "names": ["a"], "file": "1.sql", "line": 3}, {"kind": "update", "names": ["notes"], "file": "1.sql", "line": 9}, {"kind": "drop", "names": ["f"], "file": "1.sql", "line": 1}]}
        facts = il.sql_facts(sql)
        self.assertEqual([f["level"] for f in facts], ["add", "add", "data"])                 # 새 테이블의 행을 지우는 것과 함수를 다시 만드는 것은 세지 않는다
        mine, docs = {"facts": {"list": facts}}, {"deploy.json": json.dumps({"prod_sql": [{"file": "db/1.sql"}]})}
        for level, n in (("화면", 4), ("더하기", 1), ("자료 바꿈", 0)):
            s = il.summary(self.rec("- 실제 · 2026-12-27 09:00 · %s · 까닭" % level), docs, mine)
            self.assertEqual((il.KO[s["level"]], len(s["facts"]), "코드와 다름" in il.line(s)), (level, n, n > 0))
        self.assertIn("운영에서 돌리는 SQL 파일 1개", il.summary(None, docs, {})["facts"][0])   # 적은 것이 없어도 알 수 있는 것은 보인다

    def test_request_that_stopped_can_be_asked_again(self):
        mine = {"request": {"state": "만드는 중", "at": "2026-12-27 09:00", "ts": 1000}}
        self.assertEqual(il.request_of(mine, 1000 + 60)["state"], "만드는 중")
        self.assertEqual(il.request_of(mine, 1000 + il.RUN_MAX + 1), {"state": "못 만듦", "at": "2026-12-27 09:00", "note": "만들다가 멈춤"})

    def test_document_fits_the_cell_and_parses(self):
        ev = [{"file": "a.py", "quote": "가" * 600}] * 4
        items = [dict(item("data", "a.py", "x"), name="public.t%d" % i, what="나" * 500, evidence=ev) for i in range(40)]
        tables = [{"name": "public.t%d" % i, "file": "a.sql", "op": "change", "rows": [{"op": "add", "what": "칸 c", "before": "", "after": "text"}] * 40} for i in range(40)]
        m = {"report": judged("data", "2026-12-27 12:00", items, tables=tables, report={k: "글 ```json\n{}\n``` " * 200 for k, _ in il.REPORT})}
        rows = il.doc_rows("a/b", il.summary(None, {}, m), m)
        self.assertLessEqual(len(rows[0][2]), config.DOC_CELL_MAX)
        text = "\n" + rows[0][2]
        d = json.loads(text[text.rindex("\n```json\n") + 9:text.rindex("\n```")])
        self.assertEqual((d["v"], d["level"], d["reportLevel"]), (2, "", "data"))
        self.assertTrue(any("개만 실음" in x for x in d["unknown"]))

    def test_cell_and_column(self):
        self.assertEqual(sheet.HEADERS[sheet.TAB_CHANGES][-2], il.COL)
        s = il.summary(self.rec("- 실제 · 2026-12-27 09:00 · 화면 · 색만"), {}, {})
        first, second = il.cell(s).split("\n")
        self.assertEqual((first, json.loads(second)["level"]), ("화면", "ui"))
        self.assertEqual(il.cell(None), "")

    def test_signature_ignores_place_not_content(self):
        a = "diff --git a/x b/x\nindex 11..22 100644\n--- a/x\n+++ b/x\n@@ -1 +1 @@ def f\n-a\n+b\n"
        self.assertEqual(il.signature(a), il.signature(a.replace("11..22", "33..44").replace("@@ -1 +1 @@ def f", "@@ -9 +9 @@ def g")))
        self.assertNotEqual(il.signature(a), il.signature(a.replace("+b", "+c")))


class ToolCase(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-level-test-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.repo, self.lib, self.secret = (H.make_repo(self.root, n) for n in ("app", "lib", "closed"))
        H.write(os.path.join(self.repo, "db/1_notes.sql"), "create table notes (id bigint primary key, title text, status text);\n")
        H.write(os.path.join(self.repo, "api.py"), "def read_note(note_id):\n    return {'title': 'a'}\n")
        H.write(os.path.join(self.repo, "use.py"), "from api import read_note\nprint(read_note(1)['title'])\n")
        H.commit_all(self.repo)
        for r in (self.lib, self.secret):
            H.write(os.path.join(r, "call.py"), "import requests\nrequests.get('/x')\nread_note(3)\n")
            H.commit_all(r)
        H.git(self.repo, "checkout", "-q", "-b", "feat/box")
        self.cdir = H.write_change(self.repo, "box", "노트에 보관한 때를 더한다")
        self.state = os.path.join(self.root, "state")
        os.makedirs(self.state)
        self.repos = os.path.join(self.root, "repos.json")
        H.write(self.repos, json.dumps({"repos": [{"short": "app", "repo": None, "paths": [self.repo]}, {"short": "lib", "repo": None, "paths": [self.lib]},
                                                  {"short": "closed", "repo": None, "paths": [self.secret], "customer_private": True}, {"short": "far", "repo": None, "paths": [os.path.join(self.root, "nope")]}]}))
        self.fake = os.path.join(self.root, "fake")
        H.write(os.path.join(self.fake, "claude.py"), FAKE)

    def run_tool(self, *args, inp=None, **scn):
        H.write(os.path.join(self.fake, "scn.json"), json.dumps(scn, ensure_ascii=False))
        env = dict(os.environ, CHANGEBOARD_REPOS=self.repos, CHANGEBOARD_STATE_DIR=self.state, LEVEL_RUNS_DIR=os.path.join(self.root, "runs"), LEVEL_GRAPH="/usr/bin/false", SECRET_TOKEN="x",
                   LEVEL_CLAUDE=" ".join(shlex.quote(x) for x in (sys.executable, os.path.join(self.fake, "claude.py"))))
        r = subprocess.run([sys.executable, TOOL] + list(args), input=inp, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.out = r.stdout + r.stderr
        return r.returncode

    def calls(self):
        with open(os.path.join(self.fake, "calls.jsonl"), encoding="utf-8") as f:
            return [json.loads(x) for x in f]

    def record(self):
        return gitlocal.read_text(os.path.join(self.cdir, "record.md")) or ""

    def called(self):
        return os.path.exists(os.path.join(self.fake, "calls.jsonl"))

    def mine(self):
        return il.load(gitlocal.read_text(os.path.join(self.state, "impact-level", "app__box.json")))

    def change_api(self):
        H.write(os.path.join(self.repo, "api.py"), "def read_note(note_id):\n    return {'name': 'a'}\n")


class NoteTest(ToolCase):
    """수준을 적고 검수를 요청하는 동안 모델은 한 번도 부르지 않는다."""

    def tearDown(self):
        self.assertFalse(self.called())

    def test_agent_writes_the_line_and_the_gate_reads_it(self):
        self.assertEqual(self.run_tool("gate", self.cdir), 0, self.out)                       # 바뀐 코드가 없으면 물을 것도 없다
        self.change_api()
        self.assertEqual(self.run_tool("gate", self.cdir), 4)
        self.assertIn("영향 수준을 적지 않음", self.out)
        self.assertIn("note %s --level" % self.cdir, self.out)
        self.assertEqual(self.run_tool("note", self.cdir, "--level", "add", "--expected", "--why", "칸을 더할 듯"), 0, self.out)
        self.assertEqual(self.run_tool("gate", self.cdir), 4)                                 # 예상만으로는 검수를 요청하지 않는다
        self.assertEqual(self.run_tool("note", self.cdir, "--level", "api", "--why", "응답의 title 이 name 으로 바뀐다"), 0, self.out)
        self.assertEqual(self.run_tool("gate", self.cdir), 0, self.out)
        self.assertIn("API 바꿈 · 예상과 다름 — 응답의 title", self.out)
        self.assertEqual(sorted(il.read_levels(self.record())[0]), ["actual", "expected"])
        self.assertFalse(textutil.record_has_work(self.record()) or textutil.record_has_impl(self.record()))      # 예상을 미리 적어도 「구현 중」으로 넘어가지 않는다
        self.assertEqual(self.run_tool("note", self.cdir, "--level", "ui", "--with-api", "--why", "x"), 2)

    def test_wrong_line_and_feedback_after_the_line(self):
        self.change_api()
        path = os.path.join(self.cdir, "record.md")
        H.write(path, "# 기록\n\n## 영향 수준\n\n- 실제 · 큼 · 까닭\n")
        self.assertEqual(self.run_tool("gate", self.cdir), 4)
        self.assertIn("꼴이 틀린 줄", self.out)
        H.write(path, "# 기록\n\n## 영향 수준\n\n- 실제 · 2026-12-27 09:00 · 코드 안 · 까닭\n\n## 피드백\n\n- 2026-12-27T10:00:00+09:00 — 다르게\n")
        self.assertEqual(self.run_tool("gate", self.cdir), 4)
        self.assertIn("다시 보지 않음", self.out)
        self.assertEqual(self.run_tool("note", self.cdir, "--level", "code", "--why", "그대로", "--by", "PO"), 0, self.out)
        self.assertIn("코드 안 · 그대로 (PO)", self.record())
        self.assertEqual(self.run_tool("gate", self.cdir), 0, self.out)

    @unittest.skipUnless(os.path.exists(PG), "SQL 문법기가 없는 맥")
    def test_sql_that_says_otherwise_is_told_but_not_refused(self):
        H.write(os.path.join(self.repo, "db/2_done.sql"), "alter table notes add column done_at timestamptz;\nupdate notes set done_at = now() where status = 'done';\n")
        self.assertEqual(self.run_tool("note", self.cdir, "--level", "code", "--why", "안쪽만"), 0, self.out)
        self.assertIn("쌓인 행을 고치는 SQL: update notes (db/2_done.sql:2)", self.out)
        self.assertEqual(self.run_tool("gate", self.cdir), 0, self.out)
        self.assertEqual([f["level"] for f in self.mine()["facts"]["list"]], ["add", "data"])


class ReportTest(ToolCase):
    def test_expected_reads_documents(self):
        code = self.run_tool("report", self.cdir, "--again", expected={"summary": "칸을 더한다", "items": [item("add", "proposal.md", "노트에 보관한 때를 더한다")], "report": {}, "unknown": []})
        self.assertEqual(code, 0, self.out)
        self.assertEqual((self.mine()["report"]["level"], self.mine()["report"]["phase"]), ("add", "expected"))
        c = self.calls()[0]
        self.assertNotIn("SECRET_TOKEN", c["env"])
        self.assertIn("--restricted", c["args"])

    @unittest.skipUnless(os.path.exists(PG), "SQL 문법기가 없는 맥")
    def test_actual_sees_uncommitted_sql_and_writes_nothing_to_git(self):
        H.write(os.path.join(self.repo, "db/2_done.sql"), "alter table notes add column done_at timestamptz;\nupdate notes set done_at = now() where status = 'done';\n")
        H.write(os.path.join(self.repo, ".env.local"), "PASSWORD=notforanyone\n")
        before = H.git(self.repo, "count-objects", "-v"), H.git(self.repo, "status", "--porcelain")
        code = self.run_tool("report", self.cdir, "--again", actual={"summary": "채운다", "report": FULL, "unknown": ["바깥"], "items": [
            item("data", "db/2_done.sql", "+update notes set done_at = now()  where status = 'done';", kind="db", name="notes", moves=True, facts=["S1"])]})
        self.assertEqual(code, 0, self.out)
        j = self.mine()["report"]
        self.assertEqual((j["level"], j["touch"], j["counts"]), ("data", ["public.notes"], [{"target": "public.notes", "where": "status = 'done'"}]))
        self.assertEqual(j["tables"][0]["rows"], [{"op": "add", "what": "칸 done_at", "before": "", "after": "timestamptz"}])
        self.assertIn("보고서가 다루지 않은 SQL: 테이블 public.notes", " ".join(j["unknown"]))              # T1 을 어느 항목도 다루지 않았다
        self.assertNotIn("notforanyone", self.calls()[0]["prompt"])
        after = H.git(self.repo, "count-objects", "-v"), H.git(self.repo, "status", "--porcelain")
        self.assertEqual(before, after)                                                                # 작업 트리에는 아무것도 남기지 않는다

    def test_lost_evidence_asks_again_then_says_so(self):
        H.write(os.path.join(self.repo, "api.py"), "def read_note(note_id):\n    return {'name': 'a'}\n")
        bad, low = item("api", "api.py", "return {'없는 글': 1}", name="read_note", look=["read_note"]), item("code", "api.py", "return {'name': 'a'}")
        code = self.run_tool("report", self.cdir, "--again", actual=[{"summary": "a", "items": [bad, low]}, {"summary": "b", "items": [low, item("ui", "use.py", "print(read_note(1)['title'])")]}])
        self.assertEqual(code, 0, self.out)
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual([i["level"] for i in self.mine()["report"]["items"]], ["code"])                # 바뀌지 않은 파일의 근거는 실제 판정에 쓰지 않는다
        code = self.run_tool("report", self.cdir, "--again", actual=[{"summary": "a", "items": [bad, low]}] * 2)
        self.assertIn("근거를 확인하지 못해 뺀 항목: read_note(API 바꿈)", self.mine()["report"]["unknown"])
        self.assertEqual(self.run_tool("report", self.cdir, "--again", actual=[{"summary": "a", "items": [bad]}] * 2), 1)
        self.assertEqual(self.mine()["report"]["level"], "code")                                        # 못 하면 앞 판정이 남고 까닭만
        self.assertIn("근거", self.mine()["request"]["note"])

    def test_callers_split_by_repository(self):
        H.write(os.path.join(self.repo, "api.py"), "def read_note(note_id):\n    return {'name': 'a'}\n")
        H.git(self.repo, "commit", "-qam", "바꿈")
        rows = [{"id": "C%d" % i, "call": True, "needs": True, "why": "title 을 읽는다"} for i in range(1, 9)]
        code = self.run_tool("report", self.cdir, "--again", actual={"summary": "a", "report": FULL, "items": [item("api", "api.py", "return {'name': 'a'}", look=["read_note"], name="read_note")]}, callers={"rows": rows})
        self.assertEqual(code, 0, self.out)
        c = self.mine()["report"]["callers"]
        self.assertEqual({(r["repo"], r["where"]) for r in c["rows"]}, {("app", "api.py:1"), ("app", "use.py:1"), ("app", "use.py:2"), ("lib", "call.py:3")})
        self.assertNotIn("closed", json.dumps(self.mine()) + "".join(x["prompt"] for x in self.calls()))      # 고객 비공개 저장소는 찾지도 않는다
        self.assertIn("far 저장소(이 맥에 없음)", c["notSearched"])
        self.assertTrue(any("코드 그래프" in x for x in c["notSearched"]))
        self.assertEqual(il.gaps(self.mine()["report"]), ["고쳐야 할 쪽"])                                # FULL 의 fix 가 비었다
        self.assertNotIn("lib", H.git(self.repo, "status", "--porcelain", "-uall") + self.record())      # 작업 트리에는 아무것도 남지 않는다

    def test_edited_text_survives_a_new_judgement(self):
        ans = {"summary": "a", "items": [item("data", "proposal.md", "노트에 보관한 때를 더한다")], "report": dict(FULL, rollback="모델이 쓴 법")}
        self.run_tool("report", self.cdir, "--again", expected=ans)
        self.run_tool("edit", self.cdir, "--field", "rollback", "--text", "사람이 쓴 법")
        f = os.path.join(self.state, "impact-level", "app__box.json")
        d = self.mine()
        d["edits"]["rollback"]["at"] = "2026-01-01 00:00"
        H.write(f, json.dumps(d))
        self.run_tool("report", self.cdir, "--again", expected=ans)
        self.assertIn("사람이 고친 글을 그대로 둠 — 되돌리는 법", self.out)
        self.assertEqual(self.mine()["report"]["report"]["rollback"], "모델이 쓴 법")
        m = self.mine()
        b = il.body(il.summary(None, {}, m), m)
        self.assertEqual((b["report"]["rollback"], b["edited"]), ("사람이 쓴 법", ["rollback"]))
        self.run_tool("edit", self.cdir, "--field", "rollback", "--text", "")
        self.assertEqual(self.mine()["edits"], {})                                                     # 거두면 모델의 글로

    def test_edits_at_the_same_time_all_stay(self):
        self.run_tool("report", self.cdir, "--again", expected={"summary": "a", "items": [item("data", "proposal.md", "노트에 보관한 때를 더한다")], "report": {}})
        env = dict(os.environ, CHANGEBOARD_REPOS=self.repos, CHANGEBOARD_STATE_DIR=self.state)
        ps = [subprocess.Popen([sys.executable, TOOL, "edit", self.cdir, "--field", k, "--text", "글 " + k], env=env, stdout=subprocess.DEVNULL) for k in il.EDITS]
        self.assertEqual([p.wait() for p in ps], [0] * len(ps))
        self.assertEqual(set(self.mine()["edits"]), set(il.EDITS))
        self.assertEqual(self.mine()["report"]["level"], "data")


    def test_existing_report_is_not_made_again_unless_asked(self):
        ans = {"summary": "a", "items": [item("add", "proposal.md", "노트에 보관한 때를 더한다")]}
        self.run_tool("report", self.cdir, expected=ans)
        self.assertEqual(self.run_tool("report", self.cdir, expected=ans), 0)
        self.assertIn("이미 만든 보고서가 있음", self.out)
        self.assertEqual(len(self.calls()), 1)
        self.run_tool("report", self.cdir, "--again", expected=ans)
        self.assertEqual(len(self.calls()), 2)
        self.assertNotIn("request", self.mine())

    def test_tells_the_orchestrator_only_when_there_is_something_to_measure(self):
        inbox = os.path.join(self.state, "inbox.jsonl")
        self.run_tool("report", self.cdir, expected={"summary": "a", "items": [item("add", "proposal.md", "노트에 보관한 때를 더한다")]})
        self.assertFalse(os.path.exists(inbox))
        self.run_tool("report", self.cdir, "--again", expected={"summary": "a", "report": FULL, "items": [item("data", "proposal.md", "노트에 보관한 때를 더한다", kind="db", name="notes", moves=True)]})
        d = json.loads(gitlocal.read_text(inbox))
        self.assertEqual((d["kind"], d["key"], d["targets"]), ("impact-report", "app/box", ["public.notes"]))


class MeasureTest(ToolCase):
    def setUp(self):
        super().setUp()
        j = judged("data", "2026-12-27 12:00", [item("data", "a", "b")], touch=["public.notes"] + ["public.t%d" % i for i in range(7)] + ["노트 JSON 파일"], counts=[
            {"target": "public.notes", "where": "status = 'done'"}, {"target": "public.notes", "where": "status = 'failed'"}, {"target": "public.tags", "where": ""}])
        H.write(os.path.join(self.state, "impact-level", "app__box.json"), json.dumps({"v": 2, "report": j}, ensure_ascii=False))

    def test_sql_then_results(self):
        self.before = H.git(self.repo, "status", "--porcelain")
        self.assertEqual(self.run_tool("measure-sql", self.cdir), 0, self.out)
        files = [x for x in self.out.split("\n") if x.endswith(".sql")]
        self.assertEqual(len(files), 3)                                           # 크기 둘 + 닿는 행 하나(결과 낱말이 든 조건과 조건 없는 것은 세지 않는다)
        ids = {}
        for f in files:
            t = gitlocal.read_text(f)
            self.assertIn("set local transaction_read_only = on;", t)
            self.assertIn("statement_timeout", t)
            for w in ("Success", "No rows returned", "ERROR", "error:", "Failed"):
                self.assertNotIn(w, t)
            kind, pid = re.search(r"IL([12]) ([0-9a-f]{8})", t).groups()
            ids.setdefault(kind, []).append((pid, t))
        first = next(p for p, t in ids["1"] if "public.notes" in t)
        text = "[Success] r | Success IL1 %s 2612281430 0:51000:98304000:3650:365;1:-1:8192:x:x;2:x:x:x:x END | x\n[Success] Success IL2 %s 2612281431 420 END\nSuccess IL1 deadbeef 2612281430 0:1:1:1:1 END" % (first, ids["2"][0][0])
        self.assertEqual(self.run_tool("measure-load", self.cdir, inp=text, estimate={"text": "몇 초 예상"}), 0, self.out)
        ms = {m["target"]: m for m in self.mine()["measures"]}
        self.assertEqual({k: ms["public.notes"][k] for k in ("rows", "bytes", "perDay", "affected", "at")}, {"rows": 51000, "bytes": 98304000, "perDay": 10.0, "affected": 420, "at": "2026-12-28 14:31"})
        self.assertIn("어림", ms["public.notes"]["how"])
        self.assertIn("셈", ms["public.notes"]["how"])
        self.assertIsNone(ms["public.t0"].get("rows"))
        self.assertIn("모름", ms["public.t0"]["note"])
        self.assertIn("없음", ms["public.t1"]["note"])
        self.assertIn("결과가 없는 것 1개", self.out)
        self.assertEqual(self.mine()["estimate"]["text"], "몇 초 예상")
        self.assertEqual(H.git(self.repo, "status", "--porcelain"), self.before)   # 운영의 수는 저장소에 남지 않는다
        self.assertEqual(self.run_tool("measure-load", self.cdir, inp="잘린 글 IL1 %s 2612281430 0:5" % first), 1)

    def test_put_by_hand(self):
        self.assertEqual(self.run_tool("measure-put", self.cdir, "--target", "노트 JSON 파일", "--how", "파일 수를 셈", "--rows", "12"), 0, self.out)
        self.assertEqual(self.mine()["measures"][0]["rows"], 12)
        self.assertEqual(self.run_tool("measure-put", self.cdir, "--target", "x", "--how", "y"), 2)


class RequestTest(ProcessorBase):
    """사건 impact-report — 보고서 도구는 띄우는 자리만 본다."""

    def setUp(self):
        super().setUp()
        self.gate = roles.Gate(PEOPLE, set())
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write_change(self.wt, "p", "고침")
        at = {"worktree": self.wt, "branch": "feat/p"}
        self.changes = [{"key": "board/p", "stage": "검수 대기", "where": at, "impactLevel": {"stale": False}}, {"key": "board/z", "stage": "종료", "where": at}, {"key": "board/n", "stage": "구현 중", "where": {"worktree": None}}]
        self.woken = []
        old, il.wake = il.wake, lambda key, cdir: self.woken.append((key, os.path.relpath(cdir, self.wt).replace(os.sep, "/")))
        self.addCleanup(setattr, il, "wake", old)

    def ask(self, *keys, who="ux@example.invalid", now=H.NOW):
        rows = [ev("impact-report", k, "", who=who, at="%s:%02d" % (now, i)) for i, k in enumerate(keys)]
        self.round(rows, now)
        return [r[6] for r in rows]

    def test_two_presses_make_one(self):
        one, two = self.ask("board/p", "board/p")
        self.assertTrue(one.startswith("보고서 만들기 시작함"), one)
        self.assertTrue(two.startswith("거절: 이미 요청됨(요청됨"), two)
        self.assertEqual(self.woken, [("board/p", "openspec/changes/p")])
        self.assertEqual(il.request_of(il.local("board/p"), H.NOW)["state"], "요청됨")
        self.assertNotIn("record.md", H.git(self.wt, "status", "--porcelain", "-uall"))      # 요청은 저장소에 흔적을 남기지 않아 Accept 를 막지 않는다
        self.assertTrue(self.ask("board/p", now=H.NOW + il.RUN_MAX + 5)[0].startswith("보고서 만들기 시작함"))                  # 만들다 멈춘 것은 다시 받는다

    def test_existing_report_only_again_when_changed(self):
        os.makedirs(os.path.dirname(il.local_file("board/p")), exist_ok=True)
        il.save(il.local_file("board/p"), {"v": 2, "report": judged("add", "2026-12-27 09:00")})
        self.assertIn("이미 만든 보고서가 있음", self.ask("board/p")[0])
        self.assertEqual(self.woken, [])
        self.changes[0]["impactLevel"].update(stale=True, reportAt="2026-12-27 08:00")                # 앞 보고서를 보고 수집한 값
        self.assertIn("이미 만든 보고서가 있음", self.ask("board/p", now=H.NOW + 30)[0])
        self.changes[0]["impactLevel"]["reportAt"] = "2026-12-27 09:00"
        self.assertTrue(self.ask("board/p", now=H.NOW + 60)[0].startswith("보고서 만들기 시작함"))
        self.assertEqual(il.local("board/p")["report"]["level"], "add")                                                    # 다 만들 때까지 앞 보고서가 보인다

    def test_refusals_and_a_tool_that_does_not_start(self):
        self.assertEqual([x.split(" ")[0] for x in self.ask("board/z", "board/n", "board/none")], ["실패:"] * 3)
        self.assertTrue(self.ask("board/p", who="nobody@example.invalid")[0].startswith("거절"))
        self.changes[0]["impactLevel"]["closed"] = True                      # 글을 시트에 싣지 않는 저장소 — 만들어도 읽을 수 없다
        self.assertIn("싣지 않는 저장소", self.ask("board/p", now=H.NOW + 30)[0])
        self.changes[0]["impactLevel"]["closed"] = False
        self.assertEqual(self.woken, [])

        def broken(key, cdir):
            raise FileNotFoundError("x")
        il.wake = broken
        self.assertTrue(self.ask("board/p", now=H.NOW + 60)[0].startswith("실패: 보고서 도구"))
        self.assertEqual(il.request_of(il.local("board/p"))["state"], "못 만듦")


class CollectTest(ToolCase):
    def collect(self, **kw):
        old = config.STATE_DIR
        config.STATE_DIR = self.state
        try:
            ch, docs, _ = core.collect([dict({"short": "app", "repo": None, "paths": [self.repo]}, **kw)], {}, None)
        finally:
            config.STATE_DIR = old
        c = next(x for x in ch if x["key"] == "app/box")
        return c["impactLevel"], [r for r in docs["app/box"] if r[1] == il.DOC]

    def write_line(self, line):
        H.write(os.path.join(self.cdir, "record.md"), "# 기록\n\n## 영향 수준\n\n%s\n" % line)

    def test_level_comes_from_the_record_and_the_report_only_when_made(self):
        s, rows = self.collect()
        self.assertEqual((s["state"], rows), ("판정 없음", []))
        self.write_line("- 실제 · 2026-12-27 12:00 · 코드 안 · 함수만 고침")
        s, rows = self.collect()
        self.assertEqual((s["level"], s["summary"], s["report"], rows), ("code", "함수만 고침", False, []))

    def test_report_is_stale_only_when_committed_content_changes(self):
        self.write_line("- 실제 · 2026-12-27 12:00 · 코드 안 · 함수만 고침")
        H.write(os.path.join(self.repo, "api.py"), "limit = 1\n")
        self.run_tool("report", self.cdir, actual={"summary": "a", "items": [item("code", "api.py", "limit = 1", what="x 를 정함")]})
        H.git(self.repo, "add", "-A")
        H.git(self.repo, "commit", "-qm", "커밋")
        s, rows = self.collect()
        self.assertEqual((s["level"], s["stale"], s["report"], s["reportLevel"], len(rows)), ("code", False, True, "code", 1))
        H.git(self.repo, "checkout", "-q", "main")
        H.write(os.path.join(self.repo, "other.py"), "y\n")
        H.git(self.repo, "add", "-A")
        H.git(self.repo, "commit", "-qm", "main 이 앞서감")
        H.git(self.repo, "checkout", "-q", "feat/box")
        H.git(self.repo, "merge", "-q", "main", "-m", "합침")
        self.assertFalse(self.collect()[0]["stale"])
        H.write(os.path.join(self.repo, "api.py"), "limit = 2\n")
        H.git(self.repo, "commit", "-qam", "더 고침")
        self.assertTrue(self.collect()[0]["stale"])
        s, rows = self.collect(atlas=False)
        self.assertTrue(s["closed"])
        self.assertEqual((s["level"], s["report"], rows), ("code", False, []))    # 글을 싣지 않기로 한 저장소는 수준만
        f = os.path.join(self.state, "impact-level", "app__box.json")
        for bad in ({"report": {"level": "data", "report": "글"}}, {"report": {"level": "data", "items": ["글"]}}, {"report": [1]}, {"request": 3}, {"edits": {"fix": "글"}, "report": {"level": "ui"}}):
            H.write(f, json.dumps(bad))
            self.assertEqual(self.collect()[1], [], bad)                          # 꼴이 틀려도 회차는 이어진다

    def test_document_report_is_stale_once_code_appears(self):
        self.run_tool("report", self.cdir, expected={"summary": "a", "items": [item("add", "proposal.md", "노트에 보관한 때를 더한다")]})
        H.git(self.repo, "add", "-A")
        H.git(self.repo, "commit", "-qm", "문서")
        self.assertFalse(self.collect()[0]["stale"])
        self.change_api()
        H.git(self.repo, "commit", "-qam", "코드")
        self.assertTrue(self.collect()[0]["stale"])


if __name__ == "__main__":
    unittest.main()
