"""(v1.35) tools/constitution.py — 꼴 확인 · 검증에 넘기는 것 · 확정한 초안을 저장소의 change 로 옮기기."""
import contextlib
import importlib.util
import io
import os
import re
import unittest
from unittest import mock

import helpers as H
from changeboard import constitution as con

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("constitution_tool", os.path.join(ROOT, "tools", "constitution.py"))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

RULE = "### %s. %s\n- **규칙**: 규칙 글.\n- **까닭**: 까닭 글.\n- **확인**: 확인 글.\n- **출처**: 결정\n\n"


def draft(ids="P1 P2 P3", base=None):
    return ("# 노트 컨스티튜션\n\n소개.\n\n- **버전**: 0.1.0 (초안)\n- **확정한 날**: 없음\n- **고친 날**: 2026-12-01\n"
            + ("- **바탕**: %s\n" % base if base else "") + "\n## 원칙\n\n" + "".join(RULE % (i, "이름 " + i) for i in ids.split())
            + "## 고친 이력\n\n| 버전 | 날짜 | 바뀐 것 | 까닭 |\n|---|---|---|---|\n| 0.1.0 | 2026-12-01 | 처음 씀 | 시작 |\n")


LITE_SCHEMA = "name: house\nversion: 1\nartifacts:\n  - id: proposal\n    template: proposal.md\n  - id: specs\n    template: spec.md\n    instruction: |\n      옛 꼴\n  - id: design\n    template: design.md\n    instruction: |\n      우리 설계 형식\napply:\n  requires: [tasks]\n"


class ContractTest(unittest.TestCase):
    def test_dashboard_reads_the_same_columns(self):
        with open(os.path.join(ROOT, "dashboard", "constitution.js"), encoding="utf-8") as f:
            cols = re.search(r"const COLS = \[(.*?)\]", f.read()).group(1)
        self.assertEqual(re.findall(r"'(.*?)'", cols), con.HEADER)


class ToolTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.addCleanup(self.env.__exit__, None, None, None)
        self.repo = H.make_repo(self.env.root, "notes")
        self.drafts = os.path.join(self.env.root, "drafts")
        os.makedirs(self.drafts)
        self.put(os.path.join(self.repo, "openspec", "config.yaml"), "schema: house\n\nrules:\n  specs:\n    - SHALL 을 쓴다\n")
        self.put(os.path.join(self.repo, "openspec", "schemas", "house", "schema.yaml"), LITE_SCHEMA)
        self.put(os.path.join(self.repo, "openspec", "schemas", "house", "templates", "spec.md"), "옛 틀\n")
        H.commit_all(self.repo)
        self.wt = os.path.join(self.env.root, "wt")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/rules", self.wt)
        self.repos = [{"short": "notes", "repo": None, "paths": [self.repo]}]
        self.put(os.path.join(self.drafts, "notes.md"), draft())

    def put(self, p, text):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, *p):
        with open(os.path.join(self.wt, "openspec", *p), encoding="utf-8") as f:
            return f.read()

    def install(self, tree=None, day=None, stories=False, short="notes"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tool.install(short, tree or self.wt, day, stories, self.repos, self.drafts)
        return out.getvalue()

    def test_confirmed_install(self):
        self.install(day="2026-12-28")
        c = con.parse(self.read("constitution.md"))
        self.assertEqual((c["version"], c["confirmed"], c["edited"], c["problems"]), ("1.0.0", "2026-12-28", "2026-12-28", []))
        self.assertEqual([h["version"] for h in c["history"]], ["1.0.0", "0.1.0"])
        # 병합 전에는 기본 가지에 없고, 병합하면 저장소 것이 보드 초안을 이긴다
        self.assertEqual(con.text_of(self.repos[0], None, self.drafts)[1], "보드 초안")
        H.commit_all(self.wt)
        H.git(self.repo, "merge", "-q", "feat/rules")
        self.assertEqual(con.load("notes", self.repos, None, self.drafts)["state"], con.ST_CONFIRMED)

    def test_draft_install_keeps_draft(self):
        self.install()
        self.assertEqual(self.read("constitution.md"), draft())

    def test_refuses(self):
        for kw, why in (({"tree": self.repo}, "기본 가지"), ({"short": "book"}, "초안이 없음"), ({"short": "board"}, "이 저장소의 change")):
            with self.assertRaisesRegex(ValueError, why):
                self.install(**kw)
        other = H.make_repo(self.env.root, "other")
        with self.assertRaisesRegex(ValueError, "작업 트리가 아님"):
            self.install(tree=other)
        self.install()
        with self.assertRaisesRegex(ValueError, "이미 있음"):
            self.install()

    def test_stories_schema_keeps_house_design(self):
        out = self.install(stories=True)
        self.assertIn("rules.specs", out)
        self.assertTrue(self.read("config.yaml").startswith("schema: house-stories\n"))
        s = self.read("schemas", "house-stories", "schema.yaml")
        self.assertIn("name: house-stories", s)
        self.assertIn("우리 설계 형식", s)
        self.assertIn("Edge Cases", s)
        self.assertNotIn("옛 꼴\n  - id: design", s)
        self.assertIn("User Scenarios & Testing", self.read("schemas", "house-stories", "templates", "spec.md"))
        self.assertEqual(self.read("schemas", "house", "schema.yaml"), LITE_SCHEMA)      # 옛 change 가 쓰는 옛 schema 는 그대로

    def test_stories_from_builtin(self):
        self.put(os.path.join(self.wt, "openspec", "config.yaml"), "schema: spec-driven\n")
        self.install(stories=True)
        self.assertIn("name: spec-driven-stories", self.read("schemas", "spec-driven-stories", "schema.yaml"))

    def test_blocked_schema_writes_nothing(self):
        self.put(os.path.join(self.wt, "openspec", "config.yaml"), "schema: nowhere\n")
        with self.assertRaises(ValueError):
            self.install(stories=True)
        self.assertFalse(os.path.exists(os.path.join(self.wt, "openspec", "constitution.md")))

    def test_brief(self):
        H.write_change(self.wt, "x", "바꾸기")
        cdir = os.path.join(self.wt, "openspec", "changes", "x")
        b = tool.brief(cdir, self.repos, self.drafts)
        self.assertEqual((b["state"], b["ids"], b["confirmed"]), ("초안", ["P1", "P2", "P3"], []))
        self.install(day="2026-12-28")
        self.assertEqual(tool.brief(cdir, self.repos, self.drafts)["confirmed"], ["P1", "P2", "P3"])      # 처음 넣는 change 는 자기 작업 트리의 것
        H.commit_all(self.wt)
        H.git(self.repo, "merge", "-q", "feat/rules")
        self.put(os.path.join(self.wt, "openspec", "constitution.md"), draft("P1 P2 P4"))
        self.assertEqual(tool.brief(cdir, self.repos, self.drafts)["ids"], ["P1", "P2", "P3"])            # 그 뒤로는 기본 가지의 것 — 제 기준을 스스로 낮추지 못한다

    def test_list_shows_repos_kept_off_the_sheet(self):
        out = io.StringIO()
        repos = [dict(self.repos[0], short="notes", paths=[self.repo], atlas=False)]
        with mock.patch.object(con, "all_repos", return_value=repos), contextlib.redirect_stdout(out):
            self.assertEqual(tool.main(["list"]), 0)
        self.assertIn("notes", out.getvalue())

    def test_brief_none(self):
        os.remove(os.path.join(self.drafts, "notes.md"))
        H.write_change(self.wt, "x", "바꾸기")
        self.assertEqual(tool.brief(os.path.join(self.wt, "openspec", "changes", "x"), self.repos, self.drafts), {"state": "없음", "stories": False})

    def test_drafts_in_this_repo_are_wellformed(self):
        for n in os.listdir(con.DRAFTS):
            if n.endswith(".md"):
                with open(os.path.join(con.DRAFTS, n), encoding="utf-8") as f:
                    self.assertEqual(con.parse(f.read())["problems"], [], n)


if __name__ == "__main__":
    unittest.main()
