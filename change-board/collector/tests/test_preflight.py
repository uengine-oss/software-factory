"""(v1.35) 구현 전 확인 — record.md 절의 꼴(쓰기 · 읽기 · 갈아 끼우기) · 카드에 실을 것(스펙이 이김) · tools/preflight.py(가짜 claude) ·
컨스티튜션 읽기(둔 곳의 차례 · 바탕 이어받기 · 초안과 확정 · 꼴 문제) · 「컨스티튜션」 탭. 진짜 모델을 부르지 않는다."""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import helpers as H
from changeboard import config, constitution as con, preflight as pf, sheet, textutil
from test_same_issue import FAKE

TOOL = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "preflight.py")

CON = """# 시험 저장소 컨스티튜션

모든 변경이 지킨다.

- **버전**: %(v)s
- **확정한 날**: %(ok)s
- **고친 날**: 2026-12-27
%(base)s
## 원칙

%(ps)s
## 고친 이력

| 버전 | 날짜 | 바뀐 것 | 까닭 |
|---|---|---|---|
| %(v)s | 2026-12-27 | 처음 | 시험 |
"""


def constitution(prefix="P", n=3, ok="없음", base="", v="0.1.0"):
    ps = "".join("### %s%d. 이름 %d\n- **규칙**: 규칙 %d\n- **까닭**: 까닭\n- **확인**: 시험이 있다\n- **출처**: 결정\n\n" % (prefix, i, i, i) for i in range(1, n + 1))
    return CON % {"v": v, "ok": ok, "base": "- **바탕**: %s\n" % base if base else "", "ps": ps}


class SectionTest(unittest.TestCase):
    RES = {"at": "2026-12-27 10:00", "state": "물을 것 1", "summary": "보관 기간 · 하나만 정하면 됨", "asked": [{"at": "2026-12-27 10:00", "id": "Q1", "q": "30일 · 7일 가운데 무엇인가"}],
           "assumptions": [{"id": "A1", "text": "30일 · 휴일 포함", "hard": False}, {"id": "A2", "text": "옛 자료를 지움", "hard": True}],
           "clarify": [{"q": "누가 보나요?", "start": "모두 보이게 함"}],
           "findings": [{"kind": "conflict", "about": "cap-a · 둘째", "why": "보관 · 삭제가 부딪침"}]}

    def test_round_trip(self):
        got = pf.parse(pf.put(None, pf.render(self.RES), "x"))
        self.assertEqual((got["state"], got["summary"], got["asked"]), ("물을 것 1", "보관 기간 · 하나만 정하면 됨", self.RES["asked"]))
        self.assertEqual(got["assumptions"], self.RES["assumptions"])
        self.assertEqual(got["clarify"], self.RES["clarify"])
        self.assertEqual(got["findings"], [{"kind": "conflict", "about": "cap-a, 둘째", "why": "보관 · 삭제가 부딪침"}])

    def test_put_replaces_only_its_section(self):
        rec = "# 기록 — x\n\n## 구현 전 확인\n\n- 아직 하지 않음\n\n## 승인\n\n- 줄\n"
        self.assertEqual(pf.parse(rec)["state"], pf.ST_PENDING)
        out = pf.put(rec, pf.render(self.RES))
        self.assertNotIn(pf.PENDING, out)
        self.assertTrue(out.endswith("\n\n## 승인\n\n- 줄\n"))
        self.assertEqual(pf.put(out, pf.render(self.RES)), out)
        plain = pf.put("# 기록\n\n한 일\n", ["- x"])
        self.assertEqual(plain, "# 기록\n\n한 일\n\n## 구현 전 확인\n\n- x\n")

    def test_not_a_trace_of_work(self):
        rec = pf.put(None, pf.render(self.RES), "x")
        self.assertFalse(textutil.record_has_impl(rec))
        self.assertFalse(textutil.record_has_work(rec.replace("# 기록 — x\n", "")))

    def test_card_prefers_spec(self):
        rec = pf.put(None, pf.render(self.RES), "x")
        c = pf.card({"record.md": rec, "specs": {"cap-a": H.VALID_DELTA}})
        self.assertEqual((c["from"], pf.line(c)), ("check", "물을 것 1 · 가정 2 · 모르는 것 1"))
        story = "# Feature Specification: 가\n\n## User Scenarios & Testing\n\n## Assumptions\n\n- **AS-001**: 하루는 24시간이다. [NEEDS CLARIFICATION: 휴일은?]\n"
        c = pf.card({"record.md": rec, "specs": {"cap-b": story}})
        self.assertEqual((c["from"], [x["id"] for x in c["assumptions"]], c["clarify"][0]["spec"]), ("spec", ["AS-001"], "cap-b"))
        self.assertEqual(json.loads(pf.cell(c).split("\n", 1)[1]), c)
        self.assertIsNone(pf.card({"record.md": "# 기록\n"}))
        self.assertEqual(pf.cell(None), "")


class ConstitutionTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-con-"))
        self.drafts = os.path.join(self.root, "drafts")
        self.repo = H.make_repo(self.root, "app")
        H.commit_all(self.repo)
        H.git(self.repo, "branch", "-M", "main")
        self.repos = [{"short": "app", "repo": None, "paths": [self.repo]}, {"short": "base", "repo": None, "paths": []}]

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_where_order(self):
        self.assertIsNone(con.load("app", self.repos, drafts=self.drafts))
        H.write(os.path.join(self.drafts, "app.md"), constitution(n=3))
        self.assertEqual(con.load("app", self.repos, drafts=self.drafts)["where"], "보드 초안")
        H.write(os.path.join(self.repo, con.FILE), constitution(n=4))
        self.assertEqual(con.load("app", self.repos, worktree=self.repo, drafts=self.drafts)["where"], "작업 트리")
        self.assertEqual(con.load("app", self.repos, drafts=self.drafts)["where"], "보드 초안")     # 커밋하지 않은 것은 원천이 아님
        H.write(os.path.join(self.repo, con.FILE), constitution(n=5, ok="2026-12-28", v="1.0.0"))
        H.commit_all(self.repo)
        c = con.load("app", self.repos, worktree=self.repo, drafts=self.drafts)
        self.assertEqual((c["where"], c["state"], len(c["principles"])), ("저장소", "확정", 5))

    def test_base_is_inherited_with_its_own_state(self):
        H.write(os.path.join(self.drafts, "base.md"), constitution(ok="2026-12-28"))
        H.write(os.path.join(self.drafts, "app.md"), constitution("V", base="base"))
        c = con.load("app", self.repos, drafts=self.drafts)
        self.assertEqual([(p["id"], p["from"], p["confirmed"]) for p in c["principles"]][2:4], [("P3", "base", True), ("V1", "app", False)])
        self.assertEqual(c["problems"], [])
        H.write(os.path.join(self.drafts, "app.md"), constitution("P", base="base"))
        self.assertIn("바탕과 번호가 겹침", con.load("app", self.repos, drafts=self.drafts)["problems"][0])

    def test_unreadable_git_is_not_absence(self):
        H.write(os.path.join(self.repo, con.FILE), constitution(ok="2026-12-28", v="1.0.0"))
        H.commit_all(self.repo)
        H.write(os.path.join(self.drafts, "app.md"), constitution())
        last = con.public(con.rows(self.repos, self.drafts))
        self.assertEqual(last[0]["상태"], "확정")
        real = con.gitlocal.git
        def broken(args, cwd, *a, **k):
            if args[0] == "ls-tree":
                raise con.gitlocal.GitError("lock")
            return real(args, cwd, *a, **k)
        with mock.patch.object(con.gitlocal, "git", broken):
            self.assertEqual(con.public(con.rows(self.repos, self.drafts, last)), last)
            self.assertEqual(con.public(con.rows(self.repos, self.drafts))[0]["상태"], "읽지 못함")
            with self.assertRaises(con.gitlocal.GitError):
                con.load("app", self.repos, drafts=self.drafts)

    def test_private_repo_stays_out_of_the_sheet(self):
        H.write(os.path.join(self.drafts, "app.md"), constitution())
        repos = [dict(r, atlas=r["short"] != "app") for r in self.repos]
        self.assertEqual([r["저장소"] for r in con.public(con.rows(repos, self.drafts))], ["base"])
        self.assertEqual(con.load("app", repos, drafts=self.drafts)["state"], "초안")      # 확인과 검증에는 그대로 쓴다

    def test_text_is_masked(self):
        H.write(os.path.join(self.drafts, "app.md"), constitution().replace("규칙 1", "someone@example.com 에 알린다"))
        self.assertNotIn("someone@", json.dumps(con.rows(self.repos, self.drafts), ensure_ascii=False))
        self.assertNotIn("someone@", con.for_prompt(con.load("app", self.repos, drafts=self.drafts)))

    def test_problems(self):
        t = constitution(n=2).replace("- **확인**: 시험이 있다\n", "", 1).replace("P2.", "P1.").replace("- **버전**: 0.1.0", "- **버전**: 0.2.0")
        text = " / ".join(con.parse(t)["problems"])
        for want in ("번호가 겹침: P1", "P1 에 확인", "3개 이상", "이력 맨 윗줄"):
            self.assertIn(want, text)

    def test_rows(self):
        H.write(os.path.join(self.drafts, "app.md"), constitution())
        rows = con.public(con.rows(self.repos, self.drafts))
        self.assertEqual([(r["저장소"], r["상태"]) for r in rows], [("app", "초안"), ("base", "없음")])
        self.assertEqual(len(json.loads(rows[0]["원칙"])), 3)
        self.assertEqual({len(r) for r in con.rows(self.repos, self.drafts)}, {len(con.HEADER)})
        self.assertEqual(con.short_for(self.repo, self.repos), "app")

    def test_our_drafts_are_well_formed(self):
        repos = config.load_repos()
        for fn in sorted(os.listdir(con.DRAFTS)):
            with self.subTest(fn):
                c = con.load(fn[:-3], [dict(r, paths=[]) for r in repos])
                self.assertEqual(c["problems"], [])


class ToolTest(unittest.TestCase):
    ANSWER = {"summary": "하나만 정하면 돼요", "findings": [
        {"kind": "exists", "about": "cap-a", "why": "이미 됨"},
        {"kind": "conflict", "about": "cap-a", "why": "보관과 삭제가 부딪침", "options": [
            {"name": "지금대로", "pros": "그대로", "cons": "빠짐", "recommended": True}, {"name": "바꿈", "pros": "됨", "cons": "약속이 바뀜"}]},
        {"kind": "conflict", "about": "no-such-spec", "why": "지어낸 것"},
        {"kind": "principle", "about": "P2 이름 2", "why": "원칙에 어긋남"}, {"kind": "principle", "about": "P9", "why": "없는 원칙"}],
        "assumptions": [{"text": "30일로 봄", "hard": False}], "clarify": [{"q": "누가 보나요?", "start": "모두"}]}

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-pre-"))
        self.repo = H.make_repo(self.root, "app")
        H.write(os.path.join(self.repo, "openspec", "specs", "cap-a", "spec.md"), "# cap-a\n\n### Requirement: 30일 보관\n\n글\n")
        H.write(os.path.join(self.repo, con.FILE), constitution())
        self.cdir = H.write_change(self.repo, "new", "새 기능")
        H.commit_all(self.repo)
        H.git(self.repo, "branch", "-M", "main")
        self.repos = os.path.join(self.root, "repos.json")
        with open(self.repos, "w") as f:
            json.dump({"repos": [{"short": "app", "repo": None, "paths": [self.repo]}]}, f)
        self.state = os.path.join(self.root, "state")
        os.makedirs(self.state)
        self.fake = os.path.join(self.root, "claude.py")
        H.write(self.fake, FAKE)

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_tool(self, *args, scn=None, impact=False, **env):
        p = os.path.join(self.root, "scenario.json")
        with open(p, "w") as f:
            json.dump(scn or {"answer": self.ANSWER}, f)
        e = dict(os.environ, CHANGEBOARD_REPOS=self.repos, CHANGEBOARD_STATE_DIR=self.state, SECRET_TOKEN="x", IMPACT_RUNS_DIR=os.path.join(self.root, "runs"),
                 PREFLIGHT_CLAUDE=" ".join(shlex.quote(x) for x in (sys.executable, self.fake, p)), PREFLIGHT_RUNS_DIR=os.path.join(self.root, "runs"), **env)
        r = subprocess.run([sys.executable, TOOL, self.cdir] + ([] if impact else ["--no-impact"]) + ([] if "PRIOR_CLAUDE" in env else ["--no-prior"]) + ([] if "EFFORT_CLAUDE" in env else ["--no-effort"]) + list(args), env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        rec = os.path.join(self.cdir, "record.md")
        return r.returncode, r.stdout, open(rec, encoding="utf-8").read() if os.path.isfile(rec) else ""

    def call(self):
        with open(os.path.join(self.root, "calls.jsonl"), encoding="utf-8") as f:
            return json.loads(f.readlines()[-1])

    def test_estimate_runs_along_and_its_failure_does_not_stop_the_check(self):
        """(v1.43) 예상 시간 · 추천 모델은 함께 돌고, 못 내도 구현 전 확인의 결과는 그대로다."""
        code, out, rec = self.run_tool("--no-ask", EFFORT_CLAUDE="%s -c 'import sys; sys.exit(1)'" % sys.executable, EFFORT_RUNS_DIR=os.path.join(self.root, "runs"))
        self.assertEqual((code, pf.parse(rec)["state"]), (3, "물을 것 1"), out)
        self.assertIn("## 예상과 모델", rec)
        self.assertIn("추천 · 하지 못함", rec)

    def test_conflict_asks_and_draft_principle_only_tells(self):
        code, out, rec = self.run_tool("--no-ask")
        self.assertEqual(code, 3, out)
        c = pf.parse(rec)
        self.assertEqual(c["state"], "물을 것 1")                       # 초안 원칙은 묻지 않음
        self.assertEqual([(f["kind"], f["about"]) for f in c["findings"]], [("conflict", "cap-a"), ("principle", "P2 이름 2(초안)"), ("exists", "cap-a")])
        self.assertIn("버린 답 2", out)                                  # 없는 스펙 · 없는 원칙
        self.assertIn("아직 올리지 못한 물음: cap-a", out)
        call = self.call()
        self.assertEqual(os.path.realpath(call["cwd"]), self.repo)
        self.assertIn("Read,Grep,Glob", call["args"])
        self.assertNotIn("SECRET_TOKEN", call["env"])
        self.assertIn("30일 보관", call["prompt"])
        self.assertIn("P2 이름 2 [초안]", call["prompt"])

    def test_confirmed_principle_asks(self):
        H.write(os.path.join(self.repo, con.FILE), constitution(ok="2026-12-28"))
        H.commit_all(self.repo)
        code, _, rec = self.run_tool("--no-ask", scn={"answer": dict(self.ANSWER, findings=self.ANSWER["findings"][3:4])})
        self.assertEqual((code, pf.parse(rec)["state"]), (3, "물을 것 1"))

    def test_nothing_found_goes_on(self):
        code, _, rec = self.run_tool(scn={"answer": {"summary": "바로 시작", "findings": [], "assumptions": [{"text": "두 줄로 봄"}], "clarify": []}})
        self.assertEqual((code, pf.parse(rec)["state"]), (0, "문제 없음"))

    def test_failure_and_timeout_do_not_hold_the_work(self):
        code, _, rec = self.run_tool(scn={"fail": True, "answer": {}})
        self.assertEqual((code, pf.parse(rec)["state"], pf.parse(rec)["summary"]), (1, "확인하지 못함", "usage limit"))
        code, _, rec = self.run_tool(scn={"sleep": 5, "answer": {}}, PREFLIGHT_TIMEOUT="1")
        self.assertEqual((code, pf.parse(rec)["summary"]), (1, "시간 초과(1초)"))
        code, _, rec = self.run_tool("--no-ask")                          # 다시 돌리면 갈아 끼운다
        self.assertEqual((code, rec.count(pf.HEAD)), (3, 1))

    ASKED = ["- 결과 · 2026-12-27 09:00 · 물을 것 1 · x", "- 물음 · 2026-12-27 09:00 · Q1 · 보관을 며칠로 할지"]

    def test_same_question_is_not_posted_twice(self):
        H.write(os.path.join(self.cdir, "record.md"), pf.put(None, self.ASKED, "new"))
        same = [dict(f, asked="Q1") for f in self.ANSWER["findings"][1:2]]
        code, out, rec = self.run_tool(scn={"answer": dict(self.ANSWER, findings=same)})
        self.assertEqual((code, [x["id"] for x in pf.parse(rec)["asked"]]), (3, ["Q1"]))
        self.assertNotIn("올리지 못한", out)
        self.assertIn("Q1: 보관을 며칠로 할지", self.call()["prompt"])

    def test_failed_recheck_keeps_the_earlier_result(self):
        _, _, first = self.run_tool("--no-ask")
        code, out, rec = self.run_tool(scn={"fail": True, "answer": {}})
        self.assertEqual((code, rec), (1, first))
        self.assertIn("그대로 둠", out)

    def test_line_written_while_saving_is_kept(self):
        """갈아 끼우는 사이에 수집기가 붙인 피드백 줄이 지워지지 않는다."""
        rec, real = os.path.join(self.cdir, "record.md"), pf.put
        H.write(rec, "# 기록\n\n## 피드백\n\n- 하나\n")
        def slow(old, lines, name="", head=pf.HEAD):
            if "- 둘" not in old:
                with open(rec, "a", encoding="utf-8") as f:
                    f.write("- 둘\n")
            return real(old, lines, name, head)
        with mock.patch.object(pf, "put", slow):
            pf.save(rec, ["- 결과 · 2026-12-27 09:00 · 문제 없음 · x"])
        with open(rec, encoding="utf-8") as f:
            t = f.read()
        self.assertEqual((t.count("- 둘"), pf.parse(t)["state"], os.listdir(self.cdir).count("record.md")), (1, "문제 없음", 1))

    def test_new_question_in_the_same_place_is_not_swallowed(self):
        """다시 돌렸을 때 같은 자리(가정 A1 · 같은 스펙)에 다른 물음이 나오면 새로 올린다. 없는 번호를 대도 새 물음이다."""
        H.write(os.path.join(self.cdir, "record.md"), pf.put(None, self.ASKED, "new"))
        hard = [{"text": "옛 자료를 지움", "hard": True, "effect": "사라져요", "asked": "Q7"}]
        code, out, _ = self.run_tool("--no-ask", scn={"answer": dict(self.ANSWER, findings=self.ANSWER["findings"][1:2], assumptions=hard)})
        self.assertEqual((code, out.count("아직 올리지 못한 물음")), (3, 2), out)

    def test_hard_assumption_asks_with_effect(self):
        code, out, rec = self.run_tool("--no-ask", scn={"answer": {"summary": "x", "findings": [], "clarify": [], "assumptions": [
            {"text": "옛 자료를 지움", "hard": True, "effect": "1년 전 자료가 사라져요"}]}})
        self.assertEqual((code, pf.parse(rec)["assumptions"][0]["hard"]), (3, True))

    def asks(self):
        with open(os.path.join(self.state, "asks.json"), encoding="utf-8") as f:
            return [a for a in json.load(f)["items"].values()]

    def test_asks_reach_the_approval_queue(self):
        """실제 progress_report.py 로 올린다 — 부딪침은 한 물음(되돌릴 수 있음), 되돌리기 어려운 가정은 저마다 한 물음(저절로 진행되지 않음)."""
        pdir = os.path.join(self.state, "progress")
        os.makedirs(pdir)
        with open(os.path.join(pdir, "index.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "worktrees": [{"path": self.repo, "changes": [{"key": "app/new", "file": "app__new.jsonl"}]}]}, f)
        two = [{"name": "바꾼다", "pros": "빠름", "cons": "옛 약속이 깨짐", "recommended": True}, {"name": "지킨다", "pros": "그대로", "cons": "늦음"}]
        ans = {"summary": "하나 부딪침", "clarify": [], "findings": [{"kind": "conflict", "about": "cap-a", "why": "30일과 7일", "options": two}],
               "assumptions": [{"text": "옛 자료를 지움", "hard": True, "effect": "1년 전 자료가 사라져요", "options": two}]}
        code, out, rec = self.run_tool(scn={"answer": ans}, CHANGEBOARD_NO_KICK="1")
        self.assertEqual(code, 3, out)
        got = self.asks()
        self.assertEqual([(a["change"], bool(a.get("reversible"))) for a in got], [("app/new", True), ("app/new", False)], out)
        self.assertIn("30일과 7일", json.dumps(got[0], ensure_ascii=False))
        self.assertIn("1년 전 자료가 사라져요", json.dumps(got[1], ensure_ascii=False))
        self.assertEqual([(x["id"], x["q"][:5]) for x in pf.parse(rec)["asked"]], [("Q1", "cap-a"), ("Q2", "이렇게 여")])
        self.assertNotIn("올리지 못한", out)
        code, out, _ = self.run_tool(scn={"answer": ans}, CHANGEBOARD_NO_KICK="1")          # 다시 돌려도 늘지 않는다
        self.assertEqual((code, len(self.asks())), (3, 2))

    def test_overlap_comes_from_the_impact_tool(self):
        H.write_change(self.repo, "other", "보관 기간 고치기")
        row = lambda n: {"key": "app/" + n, "repo": "app", "name": n, "title": n, "stage": "구현 중", "docs": {"proposal": True}, "request": "> 요청", "where": {"worktree": self.repo}}
        with open(os.path.join(self.state, "snapshot.json"), "w", encoding="utf-8") as f:
            json.dump({"changes": [row("new"), row("other")]}, f)
        two = os.path.join(self.root, "two")
        H.write(os.path.join(two, "scenario.json"), json.dumps({"answer": {"what": "보관 기간", "impacts": [
            {"key": "app/other", "effect": "wait", "until": "merge", "confidence": 0.9, "why": "같은 약속을 고침"}]}}))
        quiet = {"answer": {"summary": "x", "findings": [], "assumptions": [], "clarify": []}}
        code, out, rec = self.run_tool(scn=quiet, impact=True, IMPACT_CLAUDE=" ".join(shlex.quote(x) for x in (sys.executable, self.fake, os.path.join(two, "scenario.json"))))
        self.assertEqual((code, pf.parse(rec)["state"]), (0, "알릴 것 1"), out)
        self.assertEqual([(f["kind"], f["about"]) for f in pf.parse(rec)["findings"]], [("overlap", "app/other")])
        with open(os.path.join(self.state, "waits.json"), encoding="utf-8") as f:
            self.assertEqual([w["change"] for w in json.load(f)["waits"].values()], ["app/other"])
        shutil.rmtree(os.path.join(self.root, "runs"))              # impact.py 는 같은 물음의 앞 답을 다시 쓴다
        code, out, rec = self.run_tool(scn=quiet, impact=True, IMPACT_CLAUDE="/nonexistent")      # 영향을 못 봐도 확인은 끝난다
        self.assertEqual((code, pf.parse(rec)["state"]), (0, "문제 없음"))
        self.assertIn("영향 판정:", out)

    def test_bad_folder(self):
        self.assertEqual(subprocess.run([sys.executable, TOOL, self.repo], stderr=subprocess.DEVNULL).returncode, 2)


class SheetTest(unittest.TestCase):
    def test_columns_are_appended_last(self):
        self.assertEqual(sheet.HEADERS[sheet.TAB_CHANGES][-7:], ["기다림", "구현 전 확인", "기존 설계", "영향 수준", "프롬프트", "결과물", "소식"])
        self.assertIn(con.TAB, sheet.QUEUE_TABS)
        self.assertEqual(sheet.HEADERS[con.TAB], con.HEADER)


if __name__ == "__main__":
    unittest.main()
