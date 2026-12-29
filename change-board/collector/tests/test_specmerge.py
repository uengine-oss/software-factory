"""스펙 합치기(change spec-kit-constitution) — Spec Kit 꼴의 확인 · 더함 · 바뀜 · 빠짐 · 번호 옮기기 · 옛 꼴과 섞임 · 실제 openspec CLI 로 archive."""
import glob
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import helpers  # noqa: F401  (경로)
from changeboard import actions, config
from changeboard import specmerge as sm

TOOL = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "spec.py")
OWN = os.path.dirname(config.COLLECTOR_DIR)
HERE = os.path.dirname(os.path.realpath(__file__))

NEW = """# Feature Specification: 노트 휴지통

**Created**: 2026-12-27

**Status**: Draft

지운 노트를 되살리는 곳이다.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 지운 노트를 되살린다 (Priority: P1)

노트를 지운 사람이 휴지통에서 되살린다. FR-001 을 쓴다.

**Why this priority**: 잃은 글은 다시 쓸 수 없다.

**Independent Test**: 하나를 지우고 되살린다.

**Acceptance Scenarios**:

1. **Given** 지운 노트가 있다, **When** 되살린다, **Then** 처음 자리에 있다.

---

### User Story 2 - 휴지통을 비운다 (Priority: P2)

자리를 비우려는 사람이 쓴다.

**Why this priority**: 되살리기가 먼저다.

**Independent Test**: 비우고 목록을 본다.

**Acceptance Scenarios**:

1. **Given** 노트가 셋 있다, **When** 비운다, **Then** 하나도 없다.

### Edge Cases

- **EC-001 비었다면?** 비었다고 알린다.
- **EC-002 남의 노트라면?** 보이지 않는다.

## Requirements

### Functional Requirements

**되살리기**

- **FR-001**: 되살릴 수 있어야 한다.
  - 여러 줄도 이어진다.
- **FR-002**: 비울 수 있어야 한다.

### Key Entities *(include if feature involves data)*

- **노트**: 글 한 편.

## Success Criteria

### Measurable Outcomes

- **SC-001**: 잃은 노트가 0건이다.

## Assumptions

- **AS-001**: 30일 동안 둔다.
"""

ADD = """# Feature Specification: 휴지통에서 찾기

## User Scenarios & Testing

### User Story 3 - 이름으로 찾는다 (Priority: P2) [ADDED]

많이 지운 사람이 찾는다(User Story 3).

**Why this priority**: 목록이 길 때만 필요하다.

**Independent Test**: 이름으로 찾는다.

**Acceptance Scenarios**:

1. **Given** 노트가 많다, **When** 이름을 넣는다, **Then** 맞는 것만 나온다. FR-003 을 본다.

### Edge Cases

- 해당 없음 — 목록과 같다.

## Requirements

### Functional Requirements

- **FR-003** [ADDED]: 이름으로 찾을 수 있어야 한다. FR-0031 은 다른 것이다.

## Assumptions

- **AS-002** [ADDED]: 본문은 찾지 않는다.
"""

EDIT = """# Feature Specification: 보관 기간

### Functional Requirements

## Requirements

### Functional Requirements

- **FR-002** [REMOVED]: 비우기는 하지 않기로 했다.

## User Scenarios & Testing

### Edge Cases

- **EC-001 비었다면?** [MODIFIED] 그림과 함께 알린다.

## Assumptions

- **AS-001** [MODIFIED]: 60일 동안 둔다.
"""

OLD_MAIN = """# notes Specification

## Purpose
TBD - created by archiving change x. Update Purpose after archive.
## Requirements
### Requirement: 가를 한다
시스템은 가를 해야 한다(SHALL).

#### Scenario: 가
- **WHEN** 가
- **THEN** 나

### Requirement: 다를 한다
시스템은 다를 해야 한다(SHALL).

#### Scenario: 다
- **WHEN** 다
- **THEN** 라
"""
OLD_DELTA = """## MODIFIED Requirements

### Requirement: 다를 한다
시스템은 다를 더 잘해야 한다(SHALL).

#### Scenario: 다
- **GIVEN** 처음
- **WHEN** 다
- **THEN** 라
"""


# 실제 크기의 옛 본 스펙 — 요구사항 여덟 개(지어낸 노트 앱). 구분선 · 표 · 코드 울타리 · 시나리오 여럿이 섞여 있다.
BIG_NAMES = ["지운 노트는 휴지통에 남는다", "휴지통은 지운 차례로 보인다", "휴지통에서 되살린다", "공책을 지우면 노트도 함께 간다",
             "30일이 지나면 스스로 지운다", "읽기만 하는 사람은 지울 수 없다", "휴지통을 비운다", "지운 기록을 남긴다"]
BIG_EXTRA = {1: "\n| 칸 | 뜻 |\n| --- | --- |\n| 지운 때 | 분까지 |\n", 4: "\n```\n### Requirement: 울타리 안의 글\n## Assumptions\n```\n"}
BIG_OLD = "# note-trash Specification\n\n## Purpose\n지운 노트를 되찾는 곳이다.\n\n## Requirements\n" + "\n".join(
    "### Requirement: %s\n시스템은 「%s」 를 지켜야 한다(SHALL). FR-001 이라는 글자도 그대로 둔다.\n%s\n#### Scenario: 보통\n- **WHEN** 상황 %d\n- **THEN** 결과 %d\n"
    "\n#### Scenario: 연결이 끊김\n- **GIVEN** 연결이 없다\n- **WHEN** 상황 %d\n- **THEN** 다시 연결되면 결과 %d\n%s" % (
        n, n, BIG_EXTRA.get(i, ""), i, i, i, i, "\n---\n" if i == 5 else "") for i, n in enumerate(BIG_NAMES))
BIG_NEW = """# Feature Specification: 휴지통에서 찾아 되살리기

## User Scenarios & Testing

### User Story 1 - 지운 노트를 찾아 되살린다 (Priority: P1) [ADDED]

노트를 지운 사람이 이름으로 찾아 처음 자리로 되살린다.

**Why this priority**: 되살리지 못하면 휴지통이 쓸모없다.

**Independent Test**: 노트 하나를 지우고 이름으로 찾아 되살린다.

**Acceptance Scenarios**:

1. **Given** 지운 노트가 있다, **When** 이름으로 찾아 되살린다, **Then** 처음 공책에 있다.

### Edge Cases

- **EC-001 처음 공책이 없어졌다면?** [ADDED] 기본 공책으로 되살리고 알린다.

## Requirements

### Functional Requirements

- **FR-001** [ADDED]: 이름으로 찾을 수 있어야 한다.

## Success Criteria

### Measurable Outcomes

- **SC-001** [ADDED]: 되살리지 못한 노트가 0건이다.

## Assumptions

- **AS-001** [ADDED]: 본문은 찾지 않는다.

## REMOVED Requirements

### Requirement: 휴지통에서 되살린다
**Reason**: User Story 1 로 옮김
"""
BIG_OLD_DELTA = """## MODIFIED Requirements

### Requirement: 휴지통을 비운다
시스템은 비우기 전에 한 번 물어야 한다(SHALL).

#### Scenario: 비우기
- **WHEN** 「비우기」 를 누른다
- **THEN** 몇 개를 지우는지 묻는다

## ADDED Requirements

### Requirement: 휴지통의 크기를 보인다
시스템은 휴지통이 쓰는 크기를 보여야 한다(SHALL).

#### Scenario: 크기
- **WHEN** 휴지통을 연다
- **THEN** 크기가 보인다
"""


def blocks(text):
    """옛 요구사항마다 글자 그대로의 글 — 합치는 코드의 읽기를 쓰지 않고 따로 자른다."""
    out, cur, fence = {}, None, False
    for ln in text.split("\n"):
        if ln.startswith("```"):
            fence = not fence
        elif not fence and ln.startswith(("## ", "### ")):
            cur = ln[17:] if ln.startswith("### Requirement: ") else None
            if cur:
                out[cur] = []
        if cur:
            out[cur].append(ln)
    return {k: "\n".join(v).strip() for k, v in out.items()}



def ids(text):
    return [x["id"] for x in sm.parse(text)["items"]]


class MergeTest(unittest.TestCase):
    def base(self):
        return sm.merge(NEW, None, "trash")[0]

    def test_new_spec_keeps_every_item(self):
        out = self.base()
        a, b = sm.parse(NEW), sm.parse(out)
        self.assertEqual([(x["id"], x["title"], x["priority"], x["group"], x["text"]) for x in a["items"]],
                         [(x["id"], x["title"], x["priority"], x["group"], x["text"]) for x in b["items"]])
        self.assertEqual(len(b["items"]), 9)
        self.assertIn("지운 노트를 되살리는 곳이다.", out)
        self.assertNotIn("Status", out)
        self.assertEqual(sm.merge(sm.render(b), None)[0], out)            # 다시 읽어 써도 같다

    def test_added_modified_removed(self):
        main = self.base()
        out, moved = sm.merge(sm.stamp(EDIT, main), main)
        self.assertEqual((moved, ids(out)), ({}, ["US1", "US2", "EC-001", "EC-002", "FR-001", "노트", "SC-001", "AS-001"]))
        self.assertIn("**EC-001 비었다면?** 그림과 함께", out)
        self.assertIn("**AS-001**: 60일", out)
        self.assertNotIn("base:", out)
        # 뺀 번호(FR-002)는 다시 쓰지 않는다
        out2, moved = sm.merge(ADD.replace("FR-003", "FR-002"), out)
        self.assertEqual(moved, {"FR-002": "FR-003"})
        self.assertIn("**FR-003**: 이름으로", out2)

    def test_two_changes_add_the_same_numbers(self):
        one, moved = sm.merge(ADD, self.base())
        self.assertEqual(moved, {})
        two, moved = sm.merge(ADD.replace("이름으로 찾", "날짜로 찾"), one)
        self.assertEqual(moved, {"US3": "US4", "FR-003": "FR-004", "AS-002": "AS-003"})
        self.assertIn("### User Story 4 - 날짜로 찾는다", two)
        self.assertIn("찾는다(User Story 4)", two)
        self.assertIn("FR-004 을 본다", two)
        self.assertIn("FR-0031 은 다른 것", two)                             # 앞부분만 같은 번호는 건드리지 않음
        self.assertIn("**FR-003**: 이름으로", two)

    def test_same_item_changed_meanwhile_stops(self):
        main = self.base()
        a, b = sm.stamp(EDIT, main), sm.stamp(EDIT.replace("60일", "90일"), main)
        first, _ = sm.merge(a, main)
        with self.assertRaises(sm.SpecError) as e:
            sm.merge(b.replace("- **FR-002** [REMOVED]", "- **FR-001** [REMOVED]"), first)
        self.assertIn("AS-001 — 옮겨 온 뒤", str(e.exception))

    def test_title_or_priority_changed_meanwhile_stops(self):
        """본문은 같고 제목 · 우선순위 · 물음 · 묶음만 먼저 바뀌었어도 말없이 덮지 않는다."""
        main = self.base()
        d = sm.parse(main)
        for id_, was, now in (("US1", "지운 노트를 되살린다 (Priority: P1)", "지운 노트를 되찾는다 (Priority: P1)"), ("US1", "되살린다 (Priority: P1)", "되살린다 (Priority: P2)"),
                              ("EC-001", "**EC-001 비었다면?**", "**EC-001 하나도 없다면?**"), ("FR-001", "**되살리기**", "**되찾기**")):
            x = next(x for x in d["items"] if x["id"] == id_)
            mine = sm.render(dict(d, items=[dict(x, mark="MODIFIED", base=sm.digest(x))], none=set()), mark=True)
            mine += "".join("\n## %s\n\n%s- 해당 없음 — 그대로\n" % h for h in (("User Scenarios & Testing", "### Edge Cases\n\n"), ("Assumptions", "")))
            self.assertEqual(sm.check(mine, main), [])
            self.assertEqual(main.count(was), 1)
            self.assertIn("%s — 옮겨 온 뒤" % sm.label(x), " ".join(sm.check(mine, main.replace(was, now))))

    def test_old_and_new_together(self):
        self.assertFalse(sm.is_story(OLD_MAIN))
        delta = NEW + "\n## REMOVED Requirements\n\n### Requirement: 가를 한다\n**Reason**: 이야기로 옮김\n"
        for x in ("- **FR-", "- **EC-", "- **SC-", "- **AS-"):
            delta = delta.replace(x, x)                                       # 표시는 아래에서 한꺼번에
        d = sm.parse(delta)
        for x in d["items"]:
            x["mark"] = "ADDED"
        marked = sm.render(d, mark=True) + "\n## REMOVED Requirements\n\n### Requirement: 가를 한다\n**Reason**: 이야기로 옮김\n"
        mixed, _ = sm.merge(marked, OLD_MAIN)
        self.assertNotIn("가를 한다", mixed)
        self.assertIn("### Requirement: 다를 한다", mixed)
        self.assertIn("## Purpose\n\n지운 노트를 되살리는 곳이다.", mixed)      # 자리 글을 소개로
        self.assertEqual(len(ids(mixed)), 9)
        out, _ = sm.merge(OLD_DELTA, mixed)                                    # 섞인 본 스펙에 옛 델타
        self.assertIn("다를 더 잘해야", out)
        self.assertEqual(ids(out), ids(mixed))
        with self.assertRaises(sm.SpecError):
            sm.merge(OLD_DELTA.replace("다를 한다", "없는 것"), mixed)

    def test_mark_in_the_wrong_place_is_named(self):
        """표시를 잘못된 자리에 쓰면 「없음」이 아니라 자리가 틀렸다고, 바른 꼴의 예와 함께 알린다."""
        base, right = self.base(), "- **FR-003** [ADDED]: 이름으로"
        self.assertEqual(sm.check(ADD, base), [])
        for wrong in ("- **FR-003**: [ADDED] 이름으로", "- **FR-003 [ADDED]**: 이름으로", "- **FR-003** [added]: 이름으로", "- **FR-003** **[ADDED]**: 이름으로"):
            bad = sm.check(ADD.replace(right, wrong), base)
            self.assertEqual(len(bad), 1, bad)
            self.assertIn("읽히지 않는 자리에 있음", bad[0])
            self.assertIn("`- **FR-003** [ADDED]: …`", bad[0])
        bad = sm.check(ADD.replace(right, "- **FR-003**: `[ADDED]` 를 붙이고 이름으로"), base)      # 글이 표시를 말할 뿐이면 「없음」
        self.assertIn("표시가 없음", bad[0])
        self.assertIn("`- **FR-003** [ADDED]: …`", bad[0])
        self.assertIn("`- **FR-003** [MODIFIED]: …`", " ".join(sm.check(ADD.replace(right, "- [MODIFIED] **FR-003**: 이름으로"), base)))
        self.assertIn("(Priority: P2) [ADDED]`", " ".join(sm.check(ADD.replace("### User Story 3 - 이름으로 찾는다 (Priority: P2) [ADDED]",
                                                                         "### User Story 3 [ADDED] - 이름으로 찾는다 (Priority: P2)"), base)))
        ent = NEW.replace("- **노트**: 글", "- **노트 [ADDED]**: 글")                                     # 새 스펙에서도 이름에 섞이지 않게
        self.assertIn("노트 의 표시 [ADDED] 가 읽히지 않는 자리에", sm.check(ent)[0])
        self.assertIn("**EC-001 비었다면?**", self.base())
        self.assertIn("`- **EC-001 무엇이라면?** [MODIFIED] …`", " ".join(sm.check(EDIT.replace("**EC-001 비었다면?** [MODIFIED]", "**EC-001 비었다면? [MODIFIED]**"), base)))

    def test_nothing_is_dropped_without_a_word(self):
        self.assertIn("- **FR-001 되살리기**: 되살릴", sm.merge(NEW.replace("**FR-001**: 되살릴", "**FR-001 되살리기**: 되살릴"), None)[0])
        odd = OLD_MAIN.replace("### Requirement: 다를", "### 그 밖의 묶음\n\n### Requirement: 다를")
        with self.assertRaises(sm.SpecError) as e:
            sm.merge(BIG_NEW, odd)
        self.assertIn("그 밖의 묶음", str(e.exception))
        self.assertIn("## ADDED Requirements", " ".join(sm.check(NEW.replace("### Key Entities", "### Requirement: 라를 한다\n글\n\n### Key Entities"))))

    def test_heading_only_while_both_forms_live_together(self):
        head = "### " + sm.LEGACY_HEAD
        one = sm.merge(BIG_NEW, BIG_OLD)[0]
        self.assertEqual((one.count(head), one.count(sm.LEGACY_NOTE)), (1, 1))
        self.assertEqual(sm.render(sm.parse(one)), one)
        left = "## REMOVED Requirements\n" + "".join("\n### Requirement: %s\n**Reason**: 옮김\n" % n for n in BIG_NAMES if n != "휴지통에서 되살린다")
        done = sm.merge(left, one)[0]
        self.assertNotIn(head, done)                                             # 옛 요구사항을 다 옮기면 머리글도 없다
        self.assertNotIn(sm.LEGACY_NOTE, done)
        self.assertNotIn(head, sm.merge(NEW, None)[0])

    def test_check_names_what_is_missing(self):
        bad = " / ".join(sm.check(NEW.replace("**Given** 지운 노트가 있다, ", "").replace("- **AS-001**: 30일 동안 둔다.\n", "").replace(
            "**Why this priority**: 되살리기가 먼저다.\n", "")))
        for w in ("User Story 1 의 시나리오 1 에 빠짐: **Given**", "Assumptions 가 비었음", "User Story 2 에 빠짐: **Why this priority**"):
            self.assertIn(w, bad)
        self.assertEqual(sm.check(NEW), [])
        q = "".join("- **AS-00%d**: [NEEDS CLARIFICATION: 물음 %d]\n" % (i, i) for i in range(2, 6))
        self.assertIn("4개", " ".join(sm.check(NEW + q)))
        self.assertIn("표시가 없음", " ".join(sm.check(NEW, self.base())))
        self.assertIn("번호가 없거나", " ".join(sm.check(NEW + "- 번호 없는 가정\n")))
        self.assertIn("지문이 없음", " ".join(sm.check(EDIT, self.base())))

    def test_code_fence_is_not_structure(self):
        t = NEW.replace("- **SC-001**: 잃은 노트가 0건이다.", "- **SC-001**: 잃은 노트가 0건이다.\n  ```\n## Assumptions\n### User Story 9 - x\n  ```")
        self.assertEqual(ids(t), ids(NEW))
        self.assertIn("### User Story 9 - x", sm.merge(t, None)[0])

    def test_assumptions_for_the_card(self):
        a, q = sm.assumptions(NEW + "- **AS-002**: [NEEDS CLARIFICATION: 며칠? — 지금은 30일]\n")
        self.assertEqual(([x["id"] for x in a], q), (["AS-001", "AS-002"], ["며칠? — 지금은 30일"]))


@unittest.skipUnless(shutil.which("openspec"), "openspec CLI 없음")
class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="cb-spec-t-")
        self.addCleanup(shutil.rmtree, self.root, True)

    def put(self, name, specs):
        os.makedirs(os.path.join(self.root, "openspec", "changes", name))
        for cap, text in specs.items():
            p = os.path.join(self.root, "openspec", "changes", name, "specs", cap, "spec.md")
            os.makedirs(os.path.dirname(p))
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        with open(os.path.join(self.root, "openspec", "changes", name, "proposal.md"), "w", encoding="utf-8") as f:
            f.write("# 제목\n\n## Why\n까닭\n\n## What Changes\n- 바꿈\n")

    def run_tool(self, *a):
        r = subprocess.run([sys.executable, TOOL] + list(a), cwd=self.root, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def main(self, cap):
        with open(os.path.join(self.root, "openspec", "specs", cap, "spec.md"), encoding="utf-8") as f:
            return f.read()

    def test_real_archives_in_a_row(self):
        self.put("one", {"trash": NEW, "old": OLD_DELTA.replace("MODIFIED", "ADDED")})       # 새 꼴과 옛 꼴이 한 change 에
        self.assertEqual(actions.story_caps(self.root, "one"), ["trash"])
        code, out = self.run_tool("archive", "one")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(ids(self.main("trash"))), 9)
        self.assertIn("다를 더 잘해야", self.main("old"))
        home = glob.glob(os.path.join(self.root, "openspec/changes/archive/*-one/specs/*/spec.md"))
        self.assertEqual(len(home), 2)                                          # 델타 문서도 archive 폴더에 남는다
        self.put("two", {"trash": ADD})
        self.put("three", {"trash": ADD.replace("이름으로 찾", "날짜로 찾")})
        self.assertEqual(self.run_tool("archive", "two")[0], 0)
        code, out = self.run_tool("archive", "three")
        self.assertEqual(code, 0, out)
        self.assertIn("FR-003 → FR-004", out)
        self.assertIn("**FR-004**: 날짜로", self.main("trash"))

    def test_old_spec_then_new_old_new(self):
        """실제 크기의 옛 스펙 → 새 양식 → 옛 양식 → 새 양식의 바뀜. 손대지 않은 것은 글자까지 같고, 더한 것은 모두 남는다. (PO 피드백 2026-12-27)"""
        p = os.path.join(self.root, "openspec/specs/note-trash/spec.md")
        os.makedirs(os.path.dirname(p))
        with open(p, "w", encoding="utf-8") as f:
            f.write(BIG_OLD)
        was, head = blocks(BIG_OLD), "### " + sm.LEGACY_HEAD
        self.assertEqual(list(was), BIG_NAMES)

        def step(name):
            code, out = self.run_tool("archive", name)
            self.assertEqual(code, 0, out)
            self.assertNotIn("No deltas found", out)
            self.assertIn("note-trash: 합침", out)
            now = self.main("note-trash")
            self.assertEqual((now.count(head), now.count(sm.LEGACY_NOTE)), (1, 1))
            return now

        self.put("find", {"note-trash": BIG_NEW})
        one = step("find")
        self.assertEqual(blocks(one), {k: v for k, v in was.items() if k != "휴지통에서 되살린다"})
        self.assertEqual(ids(one), ["US1", "EC-001", "FR-001", "SC-001", "AS-001"])
        self.assertEqual([x for x in one.split("\n") if x.startswith("## ")],
                         ["## Purpose", "## User Scenarios & Testing", "## Requirements", "## Assumptions", "## Success Criteria", "## Assumptions"])   # 셋째는 울타리 안의 글

        self.put("size", {"note-trash": BIG_OLD_DELTA})
        two = step("size")
        want = dict(blocks(one), **blocks(BIG_OLD_DELTA))
        self.assertEqual(blocks(two), want)
        self.assertEqual(sm.parse(two)["items"], sm.parse(one)["items"])

        self.put("body", {})
        cdir = os.path.join(self.root, "openspec/changes/body")
        self.assertEqual(self.run_tool("take", cdir, "note-trash", "FR-001")[0], 0)
        d = os.path.join(cdir, "specs/note-trash/spec.md")
        with open(d, encoding="utf-8") as f:
            text = f.read().replace("이름으로 찾을", "이름과 본문으로 찾을")
        with open(d, "w", encoding="utf-8") as f:
            f.write(text + "\n## User Scenarios & Testing\n\n### Edge Cases\n\n- 해당 없음 — 그대로\n\n## Assumptions\n\n- 해당 없음 — 그대로\n")
        three = step("body")
        line = next(x for x in two.split("\n") if "이름으로 찾을" in x)
        self.assertTrue(line.endswith(" <!-- 온 곳: find -->"), line)                  # (v1.36) 더하고 고친 change 가 항목에 남는다
        self.assertEqual(three, two.replace(line, line.replace("이름으로 찾을", "이름과 본문으로 찾을").replace("온 곳: find", "온 곳: find, body")))   # 그 한 줄만 다르다
        with open(os.path.join(HERE, "fixtures", "spec-mixed-merged.md"), encoding="utf-8") as f:
            self.assertEqual(three, f.read())                                        # 합친 스펙의 견본

    def test_only_the_misleading_warning_is_hidden(self):
        self.put("one", {"trash": NEW})
        code, out = self.run_tool("archive", "one")
        self.assertEqual(code, 0, out)
        self.assertIn("Why section must be at least", out)                          # 다른 경고는 그대로
        self.assertNotIn("No deltas found", out)
        self.assertIn("이 도구가 합친다", out)
        self.put("none", {})                                                       # 정말 스펙이 없는 change 는 CLI 의 말 그대로
        self.assertIn("No deltas found", self.run_tool("archive", "none")[1])
        cli = os.path.join(self.root, "fail-openspec")
        with open(cli, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho 'Proposal warnings in proposal.md (non-blocking):'\necho '  x Change must have at least one delta. No deltas found.'\necho '  x disk is full'\nexit 7\n")
        os.chmod(cli, 0o755)
        self.put("two", {"fresh": NEW})
        r = subprocess.run([sys.executable, TOOL, "archive", "two", "--root", self.root], env=dict(os.environ, CHANGEBOARD_OPENSPEC=cli), capture_output=True, text=True)
        self.assertEqual(r.returncode, 7)
        self.assertIn("disk is full", r.stdout)                                     # 실패하면 하나도 빼지 않는다
        self.assertIn("No deltas found", r.stdout)

    def test_refusal_changes_nothing(self):
        self.put("one", {"trash": NEW})
        self.run_tool("archive", "one")
        before = self.main("trash")
        self.put("bad", {"trash": EDIT, "fresh": NEW})
        code, out = self.run_tool("archive", "bad")
        self.assertEqual(code, 1)
        self.assertEqual(actions.archive_abort_reason(out, 60)[:6], "trash:")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "openspec/changes/bad/specs/fresh")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "openspec/specs/fresh")))
        self.assertEqual(self.main("trash"), before)

    def test_cli_failure_puts_specs_back(self):
        self.put("one", {"trash": NEW, "old": OLD_DELTA})                       # 본 스펙이 없는데 MODIFIED — CLI 가 멈춘다
        code, out = self.run_tool("archive", "one")
        self.assertNotEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "openspec/changes/one/specs/trash/spec.md")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "openspec/specs/trash")))

    def tree(self):
        out = {}
        for d, _, fs in os.walk(os.path.join(self.root, "openspec")):
            for n in fs:
                with open(os.path.join(d, n), "rb") as f:
                    out[os.path.relpath(os.path.join(d, n), self.root)] = f.read()
        return out

    def test_killed_midway_leaves_the_repo_as_it_was(self):
        self.put("one", {"trash": NEW, "old": OLD_DELTA.replace("MODIFIED", "ADDED")})
        slow = os.path.join(self.root, "slow-openspec")
        with open(slow, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\ntouch %s/started\nexec sleep 30\n" % self.root)
        os.chmod(slow, 0o755)
        before = self.tree()
        p = subprocess.Popen([sys.executable, TOOL, "archive", "one", "--root", self.root], env=dict(os.environ, CHANGEBOARD_OPENSPEC=slow),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(200):
            if os.path.exists(os.path.join(self.root, "started")):
                break
            time.sleep(0.05)
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        self.assertEqual(self.tree(), before)

    def test_write_failure_puts_everything_back(self):
        self.put("one", {"trash": NEW})
        self.run_tool("archive", "one")
        self.put("two", {"fresh": NEW})
        before = self.tree()
        adir = os.path.join(self.root, "openspec/changes/archive")
        os.chmod(adir, 0o555)                         # 폴더를 옮기는 마지막 걸음이 실패한다
        try:
            code, out = self.run_tool("archive", "two")
        finally:
            os.chmod(adir, 0o755)
        self.assertEqual((code, self.tree()), (1, before), out)
        self.assertIn(actions.OPENSPEC_ABORT_MARKS[0] if hasattr(actions, "OPENSPEC_ABORT_MARKS") else "Aborted", out)

    def test_take_edit_check_archive(self):
        self.put("one", {"trash": NEW})
        self.run_tool("archive", "one")
        self.put("two", {})
        cdir = os.path.join(self.root, "openspec/changes/two")
        code, out = self.run_tool("take", cdir, "trash", "US1", "FR-002")
        self.assertEqual(code, 0, out)
        p = os.path.join(cdir, "specs/trash/spec.md")
        with open(p, encoding="utf-8") as f:
            t = f.read()
        self.assertIn("### User Story 1 - 지운 노트를 되살린다 (Priority: P1) [MODIFIED]", t)
        with open(p, "w", encoding="utf-8") as f:
            f.write(t.replace("비울 수 있어야", "한 번에 비울 수 있어야").replace("## Requirements", "### Edge Cases\n\n- 해당 없음 — 그대로\n\n## Requirements")
                    + "\n## Assumptions\n\n- 해당 없음 — 그대로\n")
        self.assertEqual(self.run_tool("check", cdir), (0, "꼴 확인 통과 — Spec Kit 꼴 1개 · 옛 꼴 0개\n"))
        self.assertEqual(self.run_tool("archive", "two")[0], 0)
        self.assertIn("한 번에 비울", self.main("trash"))
        self.assertEqual(len(ids(self.main("trash"))), 9)


if __name__ == "__main__":
    unittest.main()
