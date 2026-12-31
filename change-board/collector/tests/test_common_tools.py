"""(v1.35) change 도구(.claude/tools/change) — 검증의 원칙 판정 · 구현 전 확인 관문 · Spec Kit 꼴 archive 미리 보기 · (v1.36) 기존 설계 관문 · (v1.37) 영향 수준 관문 · (2026-12-30) 검수 결과물 관문.

임시 사본으로 시험한다. 모델은 가짜 명령으로 바꾼다."""
import json
import os
import shutil
import subprocess
import sys
import unittest

import helpers as H

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.environ.get("CHANGEBOARD_CHANGE_TOOLS") or os.path.join(os.path.dirname(ROOT), ".claude", "tools", "change")

STORY = """# Feature Specification: 노트 보관함

**Created**: 2026-12-04
**Status**: Draft
**Input**: proposal.md 의 「요청」

## User Scenarios & Testing

### User Story 1 - 노트를 보관한다 (Priority: P1)

다 쓴 노트를 치운다.

**Why this priority**: 이것만 있어도 쓸모가 있다.

**Independent Test**: 노트 하나를 보관한다.

**Acceptance Scenarios**:

1. **Given** 노트가 있다, **When** 「보관」을 누른다, **Then** 목록에서 사라진다.

---

### Edge Cases

- **EC-001 보관하는 중에 연결이 끊기면?** 목록에 그대로 둔다.

## Requirements

### Functional Requirements

- **FR-001**: 노트를 보관할 수 있어야 한다.

## Success Criteria

### Measurable Outcomes

- **SC-001**: 보관한 노트를 모두 다시 찾을 수 있다.

## Assumptions

- **AS-001**: 보관한 노트는 지우지 않는다.
"""

FAKE = """#!/usr/bin/env python3
import json, os, sys
open(os.environ["FAKE_PROMPT"], "w").write(sys.stdin.read())
print(json.dumps({"result": open(os.environ["FAKE_ANSWER"]).read()}))
"""


@unittest.skipUnless(os.path.isdir(TOOLS) and H.BASH, "공용 도구가 없는 맥")
class CommonToolsTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.addCleanup(self.env.__exit__, None, None, None)
        self.tools = os.path.join(self.env.root, "tools-change")
        os.makedirs(self.tools)
        for n in os.listdir(TOOLS):
            if os.path.isfile(os.path.join(TOOLS, n)):
                shutil.copy(os.path.join(TOOLS, n), self.tools)
        self.repo = H.make_repo(self.env.root, "notes")
        H.write(os.path.join(self.repo, "openspec", "constitution.md"), self.rules("2026-12-01"))
        self.ch = H.write_change(self.repo, "box", "노트 보관함")
        H.commit_all(self.repo)
        self.answer, self.prompt = (os.path.join(self.env.root, x) for x in ("answer", "prompt"))
        fake = H.write_exe(os.path.join(self.env.root, "claude"), FAKE)
        self.osenv = dict(os.environ, CHANGE_WS_ROOT=os.path.dirname(ROOT), CHANGEBOARD_COLLECT=os.path.join(ROOT, "collector", "collect.py"), CHANGEBOARD_ROOT=ROOT, SPEC_CHECK_CLAUDE=fake, FAKE_ANSWER=self.answer, FAKE_PROMPT=self.prompt)

    @staticmethod
    def rules(confirmed):
        return ("# 노트 컨스티튜션\n\n- **버전**: 1.0.0\n- **확정한 날**: %s\n- **고친 날**: 2026-12-01\n\n## 원칙\n\n" % confirmed
                + "".join("### P%d. 이름 %d\n- **규칙**: 규칙 %d.\n- **까닭**: 까닭.\n- **확인**: 확인.\n- **출처**: 결정\n\n" % (i, i, i) for i in (1, 2, 3))
                + "## 고친 이력\n\n| 버전 | 날짜 | 바뀐 것 | 까닭 |\n|---|---|---|---|\n| 1.0.0 | 2026-12-01 | 확정 | 시작 |\n")

    def story(self, text=STORY):
        shutil.rmtree(os.path.join(self.ch, "specs"))
        H.write(os.path.join(self.ch, "specs", "note-archive", "spec.md"), text)

    def check(self, table, verdict="통과"):
        H.write(self.answer, "# 검증 — box\n\n" + ("## C. 컨스티튜션\n| 원칙 | 판정 | 근거 | 까닭 |\n|---|---|---|---|\n" + table + "\n\n" if table else "") + "판정: " + verdict + "\n")
        p = subprocess.run([sys.executable, os.path.join(self.tools, "spec-check.py"), self.ch], env=self.osenv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.out = p.stdout + p.stderr
        return p.returncode

    def verify(self):
        with open(os.path.join(self.ch, "verify.md"), encoding="utf-8") as f:
            return f.read()

    def sent(self):
        with open(self.prompt, encoding="utf-8") as f:
            return f.read()

    def review(self, *more, results=True):
        rec = os.path.join(self.ch, "record.md")
        if results:                                                 # 다른 관문을 보는 시험이 결과물 관문에 걸리지 않게
            with open(rec, "a+", encoding="utf-8") as f:
                f.seek(0)
                if "결과물 없음" not in f.read():
                    f.write("\n## 결과물\n\n- 결과물 없음 · 시험이라 보여 줄 것이 없다\n")
        p = subprocess.run([H.BASH, os.path.join(self.tools, "review-request.sh"), self.ch, *more], env=self.osenv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.out = p.stdout + p.stderr
        return p.returncode

    OK = "| P1 | 지킴 | 문서 | - |\n| P2 | 해당 없음 | 상관없음 | - |\n"

    def test_every_principle_judged(self):
        self.assertEqual(self.check(self.OK + "| P3 | 지킴 | 코드 | - |"), 0, self.out)
        self.assertIn("P3 이름 3 [확정]", self.sent())
        with open(os.path.join(self.ch, "record.md"), encoding="utf-8") as f:
            self.assertIn("원칙 3개", f.read())

    def test_missing_principle_is_not_a_pass(self):
        self.assertEqual(self.check(self.OK), 1)
        self.assertIn("원칙 판정이 빠짐(P3)", self.out)
        self.assertFalse(os.path.exists(os.path.join(self.ch, "verify.md")))

    def test_confirmed_breach_needs_reason(self):
        self.assertEqual(self.check(self.OK + "| P3 | 어긋남 | 코드 | 없음 |"), 3)      # 모델이 통과라고 해도 도구가 센다
        self.assertRegex(self.verify(), r"까닭 없이 어긋난 확정 원칙: P3\n\n판정: 고칠 것 1 · 물을 것 0\n")
        self.assertEqual(self.review(), 4)
        self.assertEqual(self.check(self.OK + "| P3 | 어긋남 | 코드 | design.md 「지키지 못한 것」 |"), 0, self.out)
        self.assertEqual(self.review(), 0, self.out)

    def test_draft_only_tells(self):
        H.write(os.path.join(self.repo, "openspec", "constitution.md"), self.rules("없음"))
        H.commit_all(self.repo)
        self.assertEqual(self.check(self.OK + "| P3 | 어긋남 | 코드 | 없음 |"), 0, self.out)
        self.assertIn("P3(초안)", self.out)

    def test_repo_without_constitution(self):
        os.remove(os.path.join(self.repo, "openspec", "constitution.md"))
        H.commit_all(self.repo)
        self.assertEqual(self.check(""), 0, self.out)
        self.assertNotIn("컨스티튜션", self.sent())
        self.osenv["CHANGEBOARD_ROOT"] = self.env.root            # 보드 도구가 없는 맥
        self.assertEqual(self.check(""), 0, self.out)

    def test_story_spec_checked_first_and_archived_by_board(self):
        ok = self.OK + "| P3 | 지킴 | 코드 | - |"
        self.assertEqual(self.check(ok), 0)
        self.assertNotIn("A6", self.sent())                       # 옛 꼴은 예전 물음 그대로
        os.remove(self.prompt)
        self.story(STORY.replace("- **EC-001 보관하는 중에 연결이 끊기면?** 목록에 그대로 둔다.\n", ""))
        self.assertEqual(self.check(ok), 3)
        self.assertIn("꼴부터 고칠 것", self.out)
        self.assertFalse(os.path.exists(self.prompt))              # 모델을 부르지 않았다
        self.story()
        self.assertEqual(self.check(ok), 0, self.out)
        self.assertIn("A6 Edge Cases", self.sent())
        self.assertEqual(self.review(), 0, self.out)
        if not shutil.which("openspec"):                           # 없으면 도구가 미리 보기를 건너뛴다고 알린다
            return self.assertIn("openspec CLI 를 찾지 못함", self.out)
        self.assertIn("archive 미리 보기 통과", self.out)
        self.assertTrue(os.path.isdir(self.ch))
        self.assertFalse(os.path.exists(os.path.join(self.repo, "openspec", "specs", "note-archive")))
        self.osenv["CHANGEBOARD_ROOT"] = self.env.root
        H.write(os.path.join(self.ch, ".openspec.yaml"), "schema: spec-driven-stories\n")      # openspec new change 가 쓰는 파일
        self.assertEqual(self.review(), 2)                         # 합칠 도구가 없으면 이야기를 버리느니 거절한다
        self.assertIn("tools/spec.py", self.out)

    def test_preflight_gate(self):
        rec = os.path.join(self.ch, "record.md")
        self.assertEqual(self.check(self.OK + "| P3 | 지킴 | 코드 | - |"), 0)
        H.write(rec, "# 기록 — box\n\n## 구현 전 확인\n\n- 아직 하지 않음\n\n## 시험\n\n통과\n")
        self.assertEqual(self.review(), 4)
        self.assertIn("구현 전 확인을 하지 않음", self.out)
        H.write(rec, "# 기록 — box\n\n## 구현 전 확인\n\n- 2026-12-05 20:00 · 확인하지 못함\n")
        self.assertEqual(self.review(), 0, self.out)               # 확인하지 못한 것은 붙잡지 않는다

    def test_prior_design_gate(self):
        """(v1.36) 조사에서 앞선 설계가 나왔으면 design.md 에 그 관계가 있어야 검수를 요청한다. 조사가 없던 change 는 지나간다."""
        rec, design = os.path.join(self.ch, "record.md"), os.path.join(self.ch, "design.md")
        line = "- **%s** · `openspec/changes/archive/2026-12-01-keep/design.md` · 그때: 30일 → 이번: 60일%s\n"
        ok = lambda: self.assertEqual(self.check(self.OK + "| P3 | 지킴 | 코드 | - |"), 0)
        H.write(rec, "# 기록 — box\n\n## 기존 설계 조사\n\n- 결과 · 2026-12-05 20:00 · 앞선 설계 1 · 보관\n" + line % ("넓힘", "") + "\n## 시험\n\n통과\n")
        ok()
        self.assertEqual(self.review(), 4)
        self.assertIn("기존 설계와의 관계", self.out)
        H.write(design, "# 설계\n\n## 기존 설계와의 관계\n\n" + line % ("바꿈", ""))
        ok()
        self.assertEqual(self.review(), 4)
        self.assertIn("그때 까닭", self.out)
        H.write(design, "# 설계\n\n## 기존 설계와의 관계\n\n" + line % ("바꿈", " → 그때 까닭: 더는 맞지 않음"))
        ok()
        self.assertEqual(self.review(), 0, self.out)
        self.osenv["CHANGEBOARD_ROOT"] = self.env.root                 # 도구가 없는 맥에서는 보지 않는다
        os.remove(design)
        ok()
        self.assertEqual(self.review(), 0, self.out)

    def test_impact_level_gate(self):
        """(v1.38) 코드를 바꿨는데 영향 수준을 적지 않았으면 적으라고 하며 거절한다. 모델은 부르지 않는다."""
        self.assertEqual(self.check(self.OK + "| P3 | 지킴 | 코드 | - |"), 0)
        self.assertEqual(self.review(), 0, self.out)                    # 바꾼 코드가 없으면 묻지 않는다
        H.write(os.path.join(self.repo, "a.py"), "x = 1\n")
        self.assertEqual(self.review(), 4)
        self.assertIn("검수 요청 거절 — 영향 수준을 적지 않음", self.out)
        H.write(os.path.join(self.ch, "record.md"), "# 기록\n\n## 영향 수준\n\n- 실제 · 2026-12-05 20:00 · 코드 안 · 함수만 고침\n")
        self.assertEqual(self.review(), 0, self.out)
        self.assertIn("영향 수준: 코드 안 — 함수만 고침", self.out)

    def test_results_gate(self):
        """(2026-12-30) 검수자가 열어 볼 결과물도 없는 까닭도 없으면 적는 법을 보이며 거절한다. 검수 요청 줄은 쓰지 않는다."""
        rec = os.path.join(self.ch, "record.md")
        def read():
            with open(rec, encoding="utf-8") as f:
                return f.read()
        self.assertEqual(self.check(self.OK + "| P3 | 지킴 | 코드 | - |"), 0)
        self.assertEqual(self.review(results=False), 4)
        for s in ("검수 요청 거절 — 검수자가 열어 볼 결과물이 record.md 에 없습니다", "- 결과물 없음 · <까닭>"):
            self.assertIn(s, self.out)
        self.assertNotIn("## 검수 요청", read())
        H.write(rec, read() + "\n## 영상\n\n- 데모: https://youtu.be/firstVideo1\n")
        self.assertEqual(self.review(results=False), 0, self.out)
        self.assertIn("결과물: 영상 1", self.out)
        H.write(rec, "# 기록\n")
        self.assertEqual(self.review("--clear", results=False), 0, "거두는 일은 막지 않는다")
        self.osenv["CHANGEBOARD_ROOT"] = self.env.root              # 도구가 없는 맥에서는 보지 않는다
        self.assertEqual(self.review(results=False), 0, self.out)

    @unittest.skipUnless(shutil.which("openspec"), "openspec CLI 없음")
    def test_new_change_leaves_pending_line(self):
        req = os.path.join(self.env.root, "req.txt")
        H.write(req, "보관함을 만들어 주세요\n")
        run = lambda name, *a, **e: subprocess.run([H.BASH, os.path.join(self.tools, "new-change.sh"), "--repo", self.repo, "--name", name, "--title", "제목", "--request-file", req, "--no-worktree", *a],
                                                   env=dict(self.osenv, **e), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p = run("one", "--board", os.path.join(ROOT, "collector", "collect.py"), "--no-ledger")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("tools/preflight.py", p.stdout)
        with open(os.path.join(self.repo, "openspec", "changes", "one", "record.md"), encoding="utf-8") as f:
            self.assertIn("## 구현 전 확인\n\n- 아직 하지 않음\n", f.read())
        old = os.path.join(self.env.root, "old", "collector", "collect.py")       # 확인 도구가 없는 옛 보드 — 줄을 두지 않는다(검수가 막히지 않게)
        H.write(old, "")
        self.assertEqual(run("two", "--board", old, "--no-ledger").returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.repo, "openspec", "changes", "two", "record.md")))


if __name__ == "__main__":
    unittest.main()
