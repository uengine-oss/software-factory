"""(v1.36) 기존 설계 — 요구사항이 어느 change 에서 왔는지 세기(archive 델타 · 이름 바꿈 · 「온 곳」 · 커밋 · docs/) · 절의 꼴(쓰기 · 읽기) · 관문 ·
카드에 실을 것 · tools/prior.py(가짜 claude) · 단계와 승인. 진짜 모델을 부르지 않는다."""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers as H
from changeboard import config, core, events, preflight as pf, prior, sheet
from test_same_issue import FAKE

ROOT = os.path.dirname(config.COLLECTOR_DIR)
TOOL = os.path.join(ROOT, "tools", "prior.py")
PREFLIGHT = os.path.join(ROOT, "tools", "preflight.py")


def old(op, *names):
    return "## %s Requirements\n\n" % op + "".join("### Requirement: %s\n시스템은 한다(SHALL).\n\n#### Scenario: 보통\n- **WHEN** 가\n- **THEN** 나\n\n" % n for n in names)


def spec(*names):
    return "# cap Specification\n\n## Purpose\n\n글\n\n## Requirements\n\n" + old("ADDED", *names).split("\n\n", 1)[1]


DESIGN = "# 설계\n\n## 정한 것\n\n30일 보관한다. 7일 안은 짧아서 버렸다.\n"
RES = {"at": "2026-12-27 15:20", "state": "앞선 설계 2", "summary": "보관 규칙에서 · 출발한다", "again": "앞 고침이 한 길만 고쳤다",
       "specs": [{"spec": "trash", "item": "30일 보관 · 휴일 포함", "why": "기간이 바뀐다 → 짧아진다"}],
       "prior": [{"verdict": "replace", "repo": "", "path": "openspec/changes/archive/2026-12-01-keep/design.md", "name": "keep", "section": "정한 것 · 보관",
                  "then": "30일로 정함", "dropped": "7일 → 너무 짧음", "now": "60일로 늘림", "reason": "저장 비용 걱정은 더는 맞지 않음"},
                 {"verdict": "extend", "repo": "lib", "path": "openspec/changes/archive/2026-12-02-find/design.md", "name": "find", "section": "", "then": "이름으로 찾음", "now": "본문도 찾음"},
                 {"verdict": "unrelated", "repo": "", "path": "docs/trash/design.md", "name": "docs/trash/design.md", "section": ""}]}


class Repo(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-prior-"))
        self.repo = H.make_repo(self.root, "app")

    def tearDown(self):
        shutil.rmtree(self.root)

    def arch(self, date, name, specs, design=DESIGN, time="10:30"):
        d = os.path.join(self.repo, "openspec/changes/archive/%s-%s" % (date, name))
        H.write(os.path.join(d, "proposal.md"), "# %s\n\n## 요청\n\n> 글\n\n- 받은 때: %s %s\n" % (name, date, time))
        if design:
            H.write(os.path.join(d, "design.md"), design)
        for cap, text in specs.items():
            H.write(os.path.join(d, "specs", cap, "spec.md"), text)

    def main(self, cap, text):
        H.write(os.path.join(self.repo, "openspec/specs", cap, "spec.md"), text)


class CountTest(Repo):
    def test_archive_order_and_rename(self):
        self.main("trash", spec("60일 보관", "찾기"))
        self.arch("2026-12-02", "a-later", {"trash": old("MODIFIED", "30일 보관")}, time="15:00")      # 이름 차례로는 앞이지만 늦게 받음
        self.arch("2026-12-02", "b-first", {"trash": old("ADDED", "30일 보관")}, time="09:00")
        self.arch("2026-12-03", "rename", {"trash": "## RENAMED Requirements\n\n- FROM: `### Requirement: 30일 보관`\n- TO: `### Requirement: 60일 보관`\n"})
        h = prior.History(self.repo)
        self.assertEqual(h.trace("trash", "60일 보관"), ["b-first", "a-later", "rename"])
        self.assertEqual(h.trace("trash", "찾기", git=True), [])                     # 기록이 없으면 지어내지 않는다
        self.assertEqual(h.doc("b-first"), "openspec/changes/archive/2026-12-02-b-first/design.md")

    def test_from_note_wins_and_story_items(self):
        self.main("trash", "# trash\n\n## User Scenarios & Testing\n\n## Requirements\n\n### Functional Requirements\n\n- **FR-001**: 보관한다. <!-- 온 곳: one, two -->\n- **FR-002**: 찾는다.\n")
        self.arch("2026-12-01", "zero", {"trash": "# Feature Specification: 가\n\n## User Scenarios & Testing\n\n## Requirements\n\n### Functional Requirements\n\n- **FR-001**: 다른 것 [ADDED]\n- **FR-002**: 찾는다. [ADDED]\n"})
        h = prior.History(self.repo)
        self.assertEqual((h.trace("trash", "FR-001"), h.trace("trash", "FR-002")), (["one", "two"], ["zero"]))
        self.assertNotIn("온 곳", json.dumps(h.main("trash"), ensure_ascii=False))

    def test_commit_and_docs(self):
        H.commit_all(self.repo, "처음")
        self.main("a", spec("가"))
        H.write(os.path.join(self.repo, "openspec/changes/with/proposal.md"), "# x\n")
        H.commit_all(self.repo, "change 와 함께")
        self.main("b", spec("나"))
        H.write(os.path.join(self.repo, "docs/b/design.md"), DESIGN)
        H.commit_all(self.repo, "문서와 함께")
        self.main("c", spec("다"))
        H.commit_all(self.repo, "스펙만 바로")
        h = prior.History(self.repo)
        self.assertEqual(h.trace("a", "가"), [])
        self.assertEqual([h.trace(c, i, git=True) for c, i in (("a", "가"), ("b", "나"), ("c", "다"))], [["with"], ["docs/b/design.md"], []])
        self.assertTrue(h.commit("c", "다").endswith("스펙만 바로"))
        self.assertEqual(h.doc("docs/../secret.md"), None)


class SectionTest(unittest.TestCase):
    def test_round_trip_in_both_documents(self):
        for head in (prior.HEAD, prior.DESIGN_HEAD):
            text = prior.put("# 제목\n\n머리글\n\n## 다음\n\n글\n", prior.render(RES), head)
            got = prior.parse(text, head)
            self.assertEqual({k: got[k] for k in ("at", "state", "summary", "again", "specs")}, {k: RES[k] for k in ("at", "state", "summary", "again", "specs")})
            self.assertEqual(got["prior"], RES["prior"])
            self.assertEqual(prior.put(text, prior.render(RES), head), text)
            self.assertTrue(text.startswith("# 제목\n\n머리글\n\n" + head) and text.endswith("\n\n## 다음\n\n글\n"))

    def test_free_text_is_left_alone(self):
        text = "## 기존 설계와의 관계\n\n앞선 것을 읽고 정했다.\n\n- **넓힘** · `openspec/changes/keep/design.md` · 그때: 가 → 이번: 나\n- 그냥 줄\n\n## 다음\n"
        got = prior.parse(text, prior.DESIGN_HEAD)
        self.assertEqual((got["state"], [(x["name"], x["now"]) for x in got["prior"]]), ("앞선 설계 1", [("keep", "나")]))


class GateTest(unittest.TestCase):
    def rec(self, **kw):
        return prior.put(None, prior.render(dict(RES, **kw)), prior.HEAD, "x")

    def test_holding(self):
        pend = "# 기록\n\n## 구현 전 확인\n\n%s\n" % pf.PENDING
        self.assertEqual([prior.holding(d) for d in (
            None, {"record.md": "# 기록\n"}, {"record.md": "# 기록\n\n## 구현 전 확인\n\n손으로 쓴 표\n"},        # 이 기능 전에 만든 change
            {"record.md": pend}, {"record.md": self.rec()}, {"record.md": self.rec(state="앞선 설계 없음", prior=[])},
            {"record.md": self.rec(state="조사 없이 진행")}, {"record.md": self.rec(state="조사하지 못함", prior=[])})],
            ["", "", "", "아직", "", "", "", "조사하지 못함"])

    def test_stage(self):
        base = {"plan_marked": True, "approvals": {"proposal": {}}, "has_worktree": True}
        stage = lambda **kw: core.decide_stage(dict(base, **kw), H.NOW)[0]
        self.assertEqual([stage(), stage(prior_hold="아직"), stage(prior_hold="아직", approvals={"proposal": {}, "spec": {}}), stage(prior_hold="아직", approvals={}),
                          stage(prior_hold="아직", plan_marked=False)], ["spec 검토", "접수", "접수", "proposal 검토", "구현 중"])

    def test_problems(self):
        rec = self.rec()
        self.assertEqual(prior.problems({"record.md": "# 기록\n"}), [])
        self.assertIn("절이 없음", prior.problems({"record.md": rec})[0])
        design = lambda ps: {"record.md": rec, "design.md": prior.put("# 설계\n", prior.render(dict(RES, prior=ps)), prior.DESIGN_HEAD)}
        self.assertEqual(prior.problems(design(RES["prior"])), [])
        self.assertEqual(prior.problems(design(RES["prior"][:2])), [])                 # 관련 없는 것은 옮기지 않아도 됨
        self.assertIn("find 가 없음", prior.problems(design(RES["prior"][:1]))[0])
        self.assertIn("그때 까닭", prior.problems(design([dict(RES["prior"][0], reason=""), RES["prior"][1]]))[0])
        self.assertIn("가운데 하나로", prior.problems(design([dict(RES["prior"][0], verdict="missed"), RES["prior"][1]]))[0])


class CardTest(Repo):
    def test_design_wins_then_record_then_delta(self):
        self.main("trash", spec("30일 보관"))
        self.arch("2026-12-01", "keep", {"trash": old("ADDED", "30일 보관")})
        h = prior.History(self.repo)
        docs = {"specs": {"trash": old("MODIFIED", "30일 보관")}, "record.md": None, "design.md": None}
        c = prior.card(docs, "app", h, "new")
        self.assertEqual((c["from"], prior.line(c), c["origins"], c["prior"][0]["key"], c["prior"][0]["date"]),
                         ("specs", "앞선 change 1", {"trash": {"30일 보관": ["keep"]}}, "app/keep", "2026-12-01"))
        self.assertIsNone(prior.card(docs, "app", h, "keep"))                          # 합친 뒤의 자기 자신은 앞선 것이 아니다
        docs["record.md"] = prior.put(None, prior.render(RES), prior.HEAD)
        self.assertEqual(prior.card(docs, "app", h)["from"], "record")
        docs["design.md"] = prior.put(None, prior.render(dict(RES, again="", specs=[], prior=RES["prior"][1:2])), prior.DESIGN_HEAD)
        c = prior.card(docs, "app", h)
        self.assertEqual((c["from"], [x["key"] for x in c["prior"]], c["again"], len(c["specs"])), ("design", ["lib/find"], RES["again"], 1))
        self.assertEqual(json.loads(prior.cell(c).split("\n", 1)[1]), c)
        self.assertIsNone(prior.card({"record.md": "# 기록\n"}, "app", lambda: self.fail("셀 것이 없으면 읽지 않는다")))
        self.assertIn("기존 설계", sheet.HEADERS[sheet.TAB_CHANGES])

    def test_hold_mask_and_isolation(self):
        """기다림은 단계와 따로 실린다 · 사람이 고친 줄도 가린다 · 읽다 난 오류는 이 칸만 비운다."""
        pend = {"record.md": "# 기록\n\n" + pf.HEAD + "\n\n" + pf.PENDING + "\n"}
        c = prior.card(pend, "app", hold=prior.holding(pend))
        self.assertEqual((c["state"], c["hold"]), ("아직", True))
        self.assertIsNone(prior.card(pend, "app"))                                    # 곧바로 구현하는 change 의 카드에는 아무 말도 하지 않는다
        got = prior.cell(prior.card({"design.md": prior.put(None, ["- **넓힘** · `%s` 「hana@example.com」 · 이번: hana@example.com 에게 물어 60일로" % RES["prior"][0]["path"]], prior.DESIGN_HEAD),
                                     "specs": {}}, "app"))
        self.assertIn("60일로", got)
        self.assertNotIn("hana@example.com", got)
        logs, bad = [], {"specs": {"trash": old("MODIFIED", "30일 보관")}}
        self.assertIsNone(prior.card(bad, "app", lambda: 1 / 0, "new", log=logs.append))
        self.assertIn("app/new", logs[0])
        self.assertTrue(prior.card(bad, "app", lambda: 1 / 0, "new", hold="아직")["hold"])

    def test_long_list_keeps_names(self):
        many = [dict(RES["prior"][0], name="k%d" % i, path="openspec/changes/archive/2026-09-01-k%d/design.md" % i) for i in range(15)]
        c = prior.card({"record.md": prior.put(None, prior.render(dict(RES, prior=many)), prior.HEAD)}, "app")
        self.assertEqual((len(c["prior"]), c["more"], "then" in c["prior"][11], "then" in c["prior"][12], c["prior"][14]["verdict"]), (15, 0, True, False, "replace"))

    def test_doc_rows_stay_in_this_repository(self):
        self.arch("2026-12-01", "keep", {})
        H.write(os.path.join(self.repo, "secret.md"), "비밀\n")
        rows = prior.doc_rows("app/new", {"prior": [
            RES["prior"][0], RES["prior"][1], dict(RES["prior"][0], path="openspec/changes/../../secret.md", name="x"), dict(RES["prior"][0], verdict="unrelated")]}, self.repo)
        self.assertEqual([r[:2] for r in rows], [["app/new", "prior:keep"]])
        self.assertIn("30일 보관", rows[0][2])
        by = {"app/new": rows, "app/keep": [["app/keep", "design", "글"]]}
        prior.drop_shown(by)
        self.assertEqual(by["app/new"], [])                                            # 보드에 있는 change 의 문서는 거기서 연다


class CollectTest(Repo):
    def test_copies_and_hold_reach_the_snapshot(self):
        """진짜 수집 — 그때 설계의 사본이 실리고, 글을 더 싣지 않기로 한 저장소("atlas": false)는 자리만 남는다."""
        self.main("trash", spec("30일 보관"))
        self.arch("2026-09-01", "keep", {"trash": old("ADDED", "30일 보관")})
        path = "openspec/changes/archive/2026-09-01-keep/design.md"      # 보드에서 사라진 것(30일 지남)
        H.write_change(self.repo, "new", "60일로", record=prior.put(None, prior.render(dict(RES, prior=[dict(RES["prior"][0], path=path)])), prior.HEAD))
        H.commit_all(self.repo)
        H.git(self.repo, "branch", "-M", "main")
        for atlas, want in ((True, ["prior:keep"]), (False, [])):
            with H.TempEnv():
                changes, docs, _ = core.collect([{"short": "app", "repo": None, "paths": [self.repo], "atlas": atlas}], {}, {}, now=H.NOW, log=lambda *a: None)
            c = [x for x in changes if x["name"] == "new"][0]
            self.assertEqual((c["prior"]["prior"][0]["path"], c["prior"]["hold"]), (path, False))
            self.assertEqual([r[1] for rows in docs.values() for r in rows if r[1].startswith("prior:")], want)


class ToolTest(Repo):
    ANSWER = {"summary": "보관 규칙에서 출발", "again": "한 길만 고쳤다", "specs": [
        {"spec": "trash", "item": "30일 보관", "why": "기간이 바뀐다"}, {"spec": "trash", "item": "지어낸 요구", "why": "x"}, {"spec": "nope", "item": "x", "why": "x"}],
        "prior": [{"change": "keep", "verdict": "replace", "section": "정한 것", "then": "30일", "now": "60일", "reason": "더는 맞지 않음"},
                  {"change": "ghost", "verdict": "keep", "then": "없는 change"}]}

    def setUp(self):
        super().setUp()
        self.main("trash", spec("30일 보관", "찾기"))
        self.arch("2026-12-01", "keep", {"trash": old("ADDED", "30일 보관", "찾기")})
        self.arch("2026-12-02", "longer", {"trash": old("MODIFIED", "30일 보관")})
        self.cdir = H.write_change(self.repo, "new", "60일로 늘린다")
        shutil.rmtree(os.path.join(self.cdir, "specs"))
        H.commit_all(self.repo)
        H.git(self.repo, "branch", "-M", "main")
        self.state = os.path.join(self.root, "state")
        os.makedirs(self.state)
        self.conf([{"short": "app", "repo": None, "paths": [self.repo]}])
        self.fake = os.path.join(self.root, "claude.py")
        H.write(self.fake, FAKE)

    def conf(self, repos, stats=()):
        with open(os.path.join(self.root, "repos.json"), "w") as f:
            json.dump({"repos": repos}, f)
        with open(os.path.join(self.state, "snapshot.json"), "w") as f:
            json.dump({"changes": [], "stats": list(stats)}, f)

    def run_tool(self, *args, scn=None, tool=TOOL, **env):
        p = os.path.join(self.root, "scenario.json")
        with open(p, "w") as f:
            json.dump(scn or {"answer": self.ANSWER}, f)
        fake = " ".join(shlex.quote(x) for x in (sys.executable, self.fake, p))
        e = dict(os.environ, CHANGEBOARD_REPOS=os.path.join(self.root, "repos.json"), CHANGEBOARD_STATE_DIR=self.state, SECRET_TOKEN="x",
                 PRIOR_CLAUDE=fake, PREFLIGHT_CLAUDE=fake, **env)
        r = subprocess.run([sys.executable, tool] + (list(args) or [self.cdir]), env=e, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return r.returncode, r.stdout, self.read("record.md")

    def read(self, name):
        p = os.path.join(self.cdir, name)
        return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""

    def call(self):
        with open(os.path.join(self.root, "calls.jsonl"), encoding="utf-8") as f:
            return json.loads(f.readlines()[-1])

    def test_survey_then_design(self):
        code, out, rec = self.run_tool()
        self.assertEqual(code, 0, out)
        got = prior.parse(rec)
        self.assertEqual([(x["name"], x["verdict"]) for x in got["prior"]], [("keep", "replace"), ("longer", "missed")])     # 표에 있는데 답하지 않은 것을 드러낸다
        self.assertEqual((got["state"], got["specs"][0]["item"], got["again"], got["prior"][0]["section"]), ("앞선 설계 2", "30일 보관", "", "정한 것"))   # 이어진 change 가 없으면 again 은 버린다
        self.assertIn("버린 답 3", out)
        call = self.call()
        self.assertEqual((os.path.realpath(call["cwd"]), "SECRET_TOKEN" in call["env"], "--add-dir" in call["args"]), (self.repo, False, True))
        self.assertEqual(self.run_tool("check", self.cdir)[0], 4)
        self.assertEqual(self.run_tool("put", self.cdir)[0], 0)
        code, out, _ = self.run_tool("check", self.cdir)
        self.assertEqual((code, "longer" in out, "keep" in out), (4, True, False), out)
        with open(os.path.join(self.cdir, "design.md"), "w", encoding="utf-8") as f:
            f.write(prior.put("# 설계\n", [prior.line_of(dict(got["prior"][0], now="사람이 고친 글"))], prior.DESIGN_HEAD))
        self.run_tool("put", self.cdir)
        d = self.read("design.md")
        self.assertEqual((d.count("사람이 고친 글"), d.count("2026-12-01-keep"), d.count("2026-12-02-longer")), (1, 1, 1))      # 고친 것은 그대로, 빠진 것만

    def test_table_is_what_the_model_reads(self):
        self.run_tool()
        run = os.path.join(self.state, "prior-runs", os.listdir(os.path.join(self.state, "prior-runs"))[0])
        with open(os.path.join(run, "tables", "trash.md"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn("- 30일 보관 ← keep, longer", t)
        self.assertIn("- keep: openspec/changes/archive/2026-12-01-keep/design.md", t)
        self.assertFalse(os.path.isdir(os.path.join(self.repo, "tables")))

    def test_failure_is_visible_and_never_erases(self):
        code, _, rec = self.run_tool(scn={"fail": True, "answer": {}})
        self.assertEqual((code, prior.survey({"record.md": rec})["state"]), (1, "조사하지 못함"))
        self.assertEqual(self.run_tool("skip", self.cdir)[0], 2)
        _, _, rec = self.run_tool("skip", self.cdir, "문구만 고침")
        self.assertEqual((prior.survey({"record.md": rec})["summary"], prior.holding({"record.md": rec})), ("문구만 고침", ""))
        _, _, first = self.run_tool()
        code, out, rec = self.run_tool(scn={"fail": True, "answer": {}})
        self.assertEqual((code, rec), (1, first))
        self.assertIn("그대로 둠", out)
        self.assertEqual(self.run_tool("skip", self.cdir, "건너뛰기")[::2], (2, first))                # 나온 설계를 지우고 관문을 여는 길이 아니다

    def test_same_problem_chain_and_private_wall(self):
        lib = H.make_repo(self.root, "lib")
        H.write(os.path.join(lib, "openspec/changes/archive/2026-12-01-old/design.md"), "# 비공개 설계\n")
        H.write(os.path.join(lib, "openspec/changes/archive/2026-12-01-old/proposal.md"), "# 비공개 제목\n")
        H.commit_all(lib)
        H.git(lib, "branch", "-M", "main")
        stat = [{"key": "app/new", "follows": "app/longer", "root": "app/keep"}, {"key": "app/longer", "title": "둘째", "chain": ["lib/old"]},
                {"key": "app/keep", "title": "처음", "issue": {"members": ["app/longer", "app/new"]}}, {"key": "lib/old", "title": "비공개 제목"}]
        for private, want in ((True, ["app/longer", "app/keep"]), (False, ["app/longer", "lib/old", "app/keep"])):
            self.conf([{"short": "app", "repo": None, "paths": [self.repo]}, {"short": "lib", "repo": None, "paths": [lib], "customer_private": private}], stat)
            code, out, rec = self.run_tool()
            self.assertEqual(code, 0, out)
            p = self.call()["prompt"]
            self.assertEqual([k for k in ("app/longer", "lib/old", "app/keep") if "- %s:" % k in p], want)
            self.assertEqual(("비공개" in p, "lib" in rec), (not private, not private))
            self.assertEqual(prior.survey({"record.md": rec})["again"], "한 길만 고쳤다")
        os.unlink(os.path.join(self.cdir, "record.md"))                                                # 이어진 change 가 있는데 조사가 실패해도 빠져나갈 길이 있다
        code, _, rec = self.run_tool(scn={"fail": True, "answer": {}})
        self.assertEqual((code, prior.holding({"record.md": rec}), prior.survey({"record.md": rec})["prior"][0]["verdict"]), (1, "조사하지 못함", "missed"))
        self.assertEqual(self.run_tool("check", self.cdir)[0], 0)
        code, out, rec = self.run_tool("skip", self.cdir, "급함")
        self.assertEqual((code, prior.holding({"record.md": rec})), (0, ""), out)

    def test_no_specs_is_an_answer_without_the_model(self):
        shutil.rmtree(os.path.join(self.repo, "openspec/specs"))
        code, _, rec = self.run_tool()
        self.assertEqual((code, prior.survey({"record.md": rec})["state"], os.path.exists(os.path.join(self.root, "calls.jsonl"))), (0, "앞선 설계 없음", False))

    def test_preflight_runs_it_too(self):
        code, out, rec = self.run_tool(self.cdir, "--no-impact", "--no-ask", "--no-effort", tool=PREFLIGHT, scn={"answer": dict(self.ANSWER, findings=[], assumptions=[], clarify=[])})
        self.assertEqual((code, pf.parse(rec)["state"], prior.parse(rec)["state"]), (0, "문제 없음", "앞선 설계 2"), out)
        self.assertIn("기존 설계 조사", out)

    def test_dead_survey_does_not_open_the_gate(self):
        """조사 도구가 죽거나 빼고 돌려도 「아직」 줄만 사라져 관문이 열리지 않는다 · 앞서 나온 결과는 지우지 않는다."""
        ans = {"answer": dict(self.ANSWER, findings=[], assumptions=[], clarify=[])}
        H.write(os.path.join(self.cdir, "record.md"), "# 기록\n\n%s\n\n%s\n" % (pf.HEAD, pf.PENDING))
        _, out, rec = self.run_tool(self.cdir, "--no-impact", "--no-ask", "--no-effort", "--no-prior", tool=PREFLIGHT, scn=ans)
        self.assertEqual((pf.parse(rec)["state"], prior.holding({"record.md": rec})), ("문제 없음", "조사하지 못함"), out)
        H.write(os.path.join(self.cdir, "record.md"), "# 기록\n\n%s\n\n%s\n" % (pf.HEAD, pf.PENDING))
        _, out, rec = self.run_tool(self.cdir, "--no-impact", "--no-ask", "--no-effort", tool=PREFLIGHT, scn=ans, PRIOR_TIMEOUT="죽음")
        self.assertEqual((pf.parse(rec)["state"], prior.holding({"record.md": rec})), ("문제 없음", "조사하지 못함"), out)
        self.run_tool()
        _, out, rec = self.run_tool(self.cdir, "--no-impact", "--no-ask", "--no-effort", tool=PREFLIGHT, scn=ans, PRIOR_TIMEOUT="죽음")
        self.assertEqual(prior.survey({"record.md": rec})["state"], "앞선 설계 2", out)


if __name__ == "__main__":
    unittest.main()
