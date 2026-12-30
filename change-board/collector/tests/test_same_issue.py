"""(v1.15) 같은 이슈 — 장부 follows.json(읽기 · 깨짐 · 쓰기) · 차례(proposal 줄 > 장부) · 사슬 → 뿌리 · 재작업 줄 꼴 · 분모(이슈 하나로) ·
난제(끝나지 않음 · 30일 안에 다시 옴 · 묶음 재작업 2회 이상) · 「통계」 「같은 이슈」 칸 · run_once · tools/set-follows.py ·
tools/same-issue.py(가짜 claude — JSON 깨짐 · 시간 초과 · related 는 재작업 아님 · 확신 문턱 · 훑기 · --apply).
임시 상태 폴더 · 임시 git 저장소 · 가짜 시트 · 가짜 claude 로만 돈다(진짜 모델을 부르지 않음)."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest

import helpers as H
from changeboard import config, issues, people, textutil
from changeboard.core import iso
from changeboard.runner import run_once
from changeboard.sheet import TAB_CHANGES, TAB_STATS, load_json

T0 = H.NOW            # 2026-12-05 21:00 한국 시각
DAY = 86400
TOOLS = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools")


def at(t):
    return iso(t)


def ent(key, created_days, stage="종료", requester="민서", follows=None, kind=None, why=None, result=True, ended=None, rounds=(), type_="결함 수정"):
    """people.json 의 항목 꼴(change_entry 가 만드는 것)."""
    c = T0 - created_days * DAY
    return {"key": key, "repo": "o/" + key.split("/")[0], "repoShort": key.split("/")[0], "title": "제목 " + key, "stage": stage,
            "type": type_, "typeFrom": "proposal", "requester": requester, "via": "대시보드", "follows": follows, "followsKind": kind,
            "followsWhy": why, "createdAt": at(c), "firstResultAt": at(c + DAY) if result else None,
            "endedAt": at(ended) if ended else (at(c + 2 * DAY) if stage == "종료" else None),
            "rounds": [dict(r) for r in rounds], "acts": [], "approvals": [], "rejects": [], "video": {}}


def ledger_of(*es):
    return {"version": 1, "changes": {e["key"]: dict(e, seenAt=at(T0)) for e in es}}


def all_by_key(led, follows=None):
    return {e["key"]: e for e in people.all_entries(led, follows=follows or {})}


class LedgerFileTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        os.makedirs(config.STATE_DIR, exist_ok=True)
        self.logs = []

    def tearDown(self):
        self.env.__exit__()

    def write(self, text):
        with open(issues.follows_file(), "w", encoding="utf-8") as f:
            f.write(text)

    def test_missing_is_empty(self):
        self.assertEqual(issues.load_follows(log=self.logs.append), {})
        self.assertEqual(self.logs, [])

    def test_broken_file_is_ignored_with_a_log(self):
        self.write("{깨진")
        self.assertEqual(issues.load_follows(log=self.logs.append), {})
        self.assertTrue(any("같은 이슈 장부 읽기 실패" in x for x in self.logs), self.logs)
        self.write("[1, 2]")
        self.assertEqual(issues.load_follows(log=self.logs.append), {})
        self.assertTrue(any("꼴이 틀림" in x for x in self.logs))
        # 깨진 장부는 도구가 덮어쓰지 않는다
        with self.assertRaises(issues.BrokenLedger):
            issues.update(lambda d: d.update({"notes/b": {}}))
        with open(issues.follows_file()) as f:
            self.assertEqual(f.read(), "[1, 2]")

    def test_bad_lines_are_skipped(self):
        self.write(json.dumps({
            "notes/b": {"follows": "notes/a", "kind": "same-problem", "why": "같은 오류 a@b.com", "source": "judge", "confidence": 0.9},
            "notes/c": {"follows": "notes/a", "kind": "모르는 것"},
            "notes/d": {"follows": "notes/d", "kind": "same-request"},
            "엉뚱": {"follows": "notes/a", "kind": "same-request"},
            "notes/e": {"follows": "notes/a", "kind": "같은 요청 다시", "source": "누군가"}}, ensure_ascii=False))
        got = issues.load_follows(log=self.logs.append)
        self.assertEqual(sorted(got), ["notes/b", "notes/e"])
        self.assertEqual((got["notes/b"]["kind"], got["notes/b"]["source"], got["notes/b"]["confidence"]), ("same-problem", "judge", 0.9))
        self.assertNotIn("a@b.com", got["notes/b"]["why"])                  # 메일 가림
        self.assertEqual((got["notes/e"]["kind"], got["notes/e"]["source"]), ("same-request", "orchestrator"))
        self.assertTrue(any("꼴이 틀린 줄 3개" in x for x in self.logs), self.logs)

    def test_update_writes_private_sorted_file(self):
        issues.update(lambda d: d.update({"notes/z": issues.entry("notes/a", "same-problem", "까닭", "나", at(T0), "orchestrator"),
                                          "notes/b": issues.entry("notes/a", "related", "", "나", at(T0), "judge", 0.81234)}))
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(stat.S_IMODE(os.stat(issues.follows_file()).st_mode), 0o600)
        with open(issues.follows_file()) as f:
            raw = json.load(f)
        self.assertEqual(list(raw), ["notes/b", "notes/z"])
        self.assertEqual(raw["notes/b"]["confidence"], 0.812)


class ProposalLineTest(unittest.TestCase):
    PROP = ("# 제목\n\n## 요청\n\n> 또 깨져요\n\n- 받은 때: 2026-12-09 10:00 · 받은 곳: 채팅\n- 고치는 change: notes/old\n"
            "- 같은 이슈: 같은 문제 다시 · 붙여 넣기 멈춤이 다시 · 또\n\n## Why\n\n- 같은 이슈: 같은 요청 다시(이 절은 읽지 않음)\n")

    def test_kind_and_why_line(self):
        self.assertEqual(textutil.parse_follows(self.PROP), "notes/old")
        self.assertEqual(textutil.parse_same_issue(self.PROP), ("same-problem", "붙여 넣기 멈춤이 다시 · 또"))
        self.assertEqual(textutil.parse_same_issue(self.PROP.replace("같은 문제 다시", "same-request")), ("same-request", "붙여 넣기 멈춤이 다시 · 또"))
        self.assertEqual(textutil.parse_same_issue(self.PROP.replace("같은 문제 다시", "비슷함")), (None, None))
        self.assertEqual(textutil.parse_same_issue("# x\n\n## 요청\n\n- 같은 이슈: 같은 요청 다시\n"), ("same-request", None))
        f = people.facts_from_docs({"proposal.md": self.PROP})
        self.assertEqual(f["followsSame"], ("same-problem", "붙여 넣기 멈춤이 다시 · 또"))

    def test_entry_carries_kind_only_with_follows(self):
        c = {"key": "notes/new", "title": "t", "stage": "구현 중", "createdAt": at(T0), "videos": [], "rejections": {}, "where": {}}
        ctx = people.Context(now=T0)
        f = people.facts_from_docs({"proposal.md": self.PROP})
        e = people.change_entry(c, f, ctx)
        self.assertEqual((e["follows"], e["followsKind"], e["followsWhy"]), ("notes/old", "same-problem", "붙여 넣기 멈춤이 다시 · 또"))
        f["follows"] = None
        e = people.change_entry(c, f, ctx)
        self.assertEqual((e["followsKind"], e["followsWhy"]), (None, None))


class LinkTest(unittest.TestCase):
    def test_proposal_line_beats_ledger_and_ledger_fills_kind(self):
        a, x = ent("notes/a", 30), ent("notes/x", 25)
        b = ent("notes/b", 10, follows="notes/a")
        led = {"notes/b": issues.entry("notes/x", "same-request", "장부는 x 라고 함", "모델", at(T0), "judge")}
        got = all_by_key(ledger_of(a, x, b), led)
        self.assertEqual((got["notes/b"]["follows"], got["notes/b"]["followsFrom"], got["notes/b"]["followsKind"]), ("notes/a", "proposal", None))
        self.assertEqual(len(got["notes/a"]["rounds"]), 1)
        self.assertEqual(got["notes/x"]["rounds"], [])
        # 장부가 같은 key 를 가리키면 kind · 까닭은 장부에서
        led["notes/b"] = issues.entry("notes/a", "same-problem", "같은 멈춤", "모델", at(T0), "judge")
        got = all_by_key(ledger_of(a, x, b), led)
        self.assertEqual((got["notes/b"]["followsKind"], got["notes/b"]["followsWhy"], got["notes/b"]["followsFrom"]),
                         ("same-problem", "같은 멈춤", "proposal"))
        # proposal 의 「같은 이슈」 줄이 있으면 그것이 이긴다
        b2 = ent("notes/b", 10, follows="notes/a", kind="same-request", why="다시 해 달라고 함")
        got = all_by_key(ledger_of(a, x, b2), led)
        self.assertEqual((got["notes/b"]["followsKind"], got["notes/b"]["followsWhy"]), ("same-request", "다시 해 달라고 함"))

    def test_related_override_of_a_proposal_line_only_by_orchestrator(self):
        a, b = ent("notes/a", 30), ent("notes/b", 10, follows="notes/a")
        judge = {"notes/b": issues.entry("notes/a", "related", "모델은 관련이라 봄", "모델", at(T0), "judge")}
        got = all_by_key(ledger_of(a, b), judge)
        self.assertEqual((got["notes/b"]["followsKind"], got["notes/b"]["root"]), (None, "notes/a"))    # 모델은 proposal 줄을 뒤집지 못함
        human = {"notes/b": issues.entry("notes/a", "related", "잘못 단 줄 — 같은 화면의 새 요구", "하윤", at(T0), "orchestrator")}
        got = all_by_key(ledger_of(a, b), human)
        self.assertEqual((got["notes/b"]["followsKind"], got["notes/b"].get("root"), got["notes/a"]["rounds"]), ("related", None, []))
        self.assertEqual(got["notes/b"]["related"]["why"], "잘못 단 줄 — 같은 화면의 새 요구")

    def test_ledger_only(self):
        a, b = ent("notes/a", 30), ent("notes/b", 10, requester="하윤")
        got = all_by_key(ledger_of(a, b), {"notes/b": issues.entry("notes/a", "same-problem", "같은 오류가 다시", "모델", at(T0), "judge")})
        self.assertEqual((got["notes/b"]["follows"], got["notes/b"]["followsFrom"], got["notes/b"]["root"]), ("notes/a", "judge", "notes/a"))
        [r] = got["notes/a"]["rounds"]
        self.assertEqual((r["kind"], r["same"], r["why"], r["by"], r["ref"]), ("후속 change", "same-problem", "같은 오류가 다시", ["하윤"], "notes/b"))
        self.assertEqual(got["notes/a"]["issue"]["members"], ["notes/b"])

    def test_chain_goes_to_the_root(self):
        a = ent("notes/a", 30, rounds=[{"at": at(T0 - 28 * DAY), "kind": "검수 중", "by": ["민서"], "ref": None}])
        b = ent("notes/b", 20, requester="하윤", rounds=[{"at": at(T0 - 18 * DAY), "kind": "검수 중", "by": [], "ref": None}])
        c = ent("notes/c", 5, stage="구현 중", result=False)
        led = {"notes/b": issues.entry("notes/a", "same-problem", "고친 게 안 됨", "모델", at(T0), "judge"),
               "notes/c": issues.entry("notes/b", "same-request", "또 요청", "오케스트레이터", at(T0), "orchestrator")}
        got = all_by_key(ledger_of(a, b, c), led)
        self.assertEqual((got["notes/c"]["root"], got["notes/c"]["chain"]), ("notes/a", ["notes/b", "notes/a"]))
        self.assertEqual((got["notes/b"]["root"], got["notes/b"]["chain"]), ("notes/a", ["notes/a"]))
        ra = [(r["kind"], r.get("ref"), r.get("via"), r.get("same")) for r in got["notes/a"]["rounds"]]
        self.assertEqual(ra, [("검수 중", None, None, None), ("후속 change", "notes/b", None, "same-problem"),
                              ("후속 change", "notes/c", "notes/b", "same-request")])
        rb = got["notes/b"]["rounds"]
        self.assertEqual([(r["kind"], r.get("root")) for r in rb], [("검수 중", None), ("후속 change", "notes/a")])
        self.assertEqual(len(issues.counted(rb)), 1)                       # 「→ 뿌리」 줄은 세지 않음
        i = got["notes/a"]["issue"]
        self.assertEqual((i["members"], i["rework"]), (["notes/b", "notes/c"], 4))   # a 3(검수 1 · 후속 2) + b 검수 1
        # 재작업 줄 꼴
        txt = people.rounds_text(got["notes/a"]["rounds"]).split("\n")
        self.assertEqual(txt[1], "%s · 후속 change · 하윤 · notes/b · 같은 문제 다시 · 까닭: 고친 게 안 됨" % at(T0 - 20 * DAY))
        self.assertEqual(txt[2], "%s · 후속 change · 민서 · notes/c · 같은 요청 다시 · 거쳐 notes/b · 까닭: 또 요청" % at(T0 - 5 * DAY))
        self.assertEqual(people.rounds_text(rb).split("\n")[1],
                         "%s · 후속 change · 민서 · notes/c · 같은 요청 다시 · → 뿌리 notes/a · 까닭: 또 요청" % at(T0 - 5 * DAY))
        # 「통계」 「같은 이슈」 칸
        self.assertEqual(issues.issue_text(got["notes/c"]), "notes/a · 같은 요청 다시 · 거쳐 notes/b · 까닭: 또 요청")
        self.assertEqual(issues.issue_text(got["notes/b"]), "notes/a · 같은 문제 다시 · 까닭: 고친 게 안 됨")
        self.assertTrue(issues.issue_text(got["notes/a"]).startswith("뿌리 · 뒤에 온 change 2 · 묶음 재작업 4 · 난제: "))
        rows = {r[0]: r for r in people.stats_rows(list(got.values()))}
        self.assertEqual(people.STATS_HEADER[-2:], ["고치는 change", "같은 이슈"])
        self.assertEqual(len(rows["notes/c"]), len(people.STATS_HEADER))
        self.assertEqual((rows["notes/c"][-2], rows["notes/c"][-1]), ("notes/b", "notes/a · 같은 요청 다시 · 거쳐 notes/b · 까닭: 또 요청"))
        # 검수자 평가는 「→ 뿌리」 줄을 세지 않는다(뿌리에서만)
        rv = people.reviewer_stats(list(got.values()), T0)
        self.assertEqual(sum(r["caught"] for r in rv if r["name"] == "민서"), 2)     # a 의 검수 중 1 + c 후속 1(뿌리에서만)

    def test_legacy_line_without_kind_still_counts(self):
        a, b = ent("notes/a", 30), ent("notes/b", 3, follows="notes/a")
        got = all_by_key(ledger_of(a, b))
        [r] = got["notes/a"]["rounds"]
        self.assertNotIn("same", r)
        self.assertEqual(people.rounds_text([r]), "%s · 후속 change · 민서 · notes/b" % at(T0 - 3 * DAY))
        self.assertEqual(issues.issue_text(got["notes/b"]), "notes/a · 후속 change")

    def test_related_is_recorded_not_rework(self):
        a, b = ent("notes/a", 30), ent("notes/b", 3)
        got = all_by_key(ledger_of(a, b), {"notes/b": issues.entry("notes/a", "related", "같은 화면의 새 요구", "모델", at(T0), "judge")})
        self.assertEqual(got["notes/a"]["rounds"], [])
        self.assertNotIn("root", got["notes/b"])
        self.assertNotIn("issue", got["notes/a"])
        self.assertEqual(got["notes/b"]["related"], {"key": "notes/a", "why": "같은 화면의 새 요구", "from": "judge"})
        self.assertEqual(issues.issue_text(got["notes/b"]), "관련 · notes/a · 까닭: 같은 화면의 새 요구")

    def test_cycle_is_cut_at_the_oldest(self):
        a, b = ent("notes/a", 30), ent("notes/b", 10)
        led = {"notes/a": issues.entry("notes/b", "same-problem", "", "모델", at(T0), "judge"),
               "notes/b": issues.entry("notes/a", "same-problem", "", "모델", at(T0), "judge")}
        got = all_by_key(ledger_of(a, b), led)
        self.assertEqual(got["notes/b"]["root"], "notes/a")
        self.assertNotIn("root", got["notes/a"])
        self.assertIn("사슬이 돌아 끊음", got["notes/a"]["followsNote"])
        self.assertEqual(len(got["notes/a"]["rounds"]), 1)

    def test_unknown_target_is_not_counted(self):
        b = ent("notes/b", 3, follows="notes/gone")
        got = all_by_key(ledger_of(b))
        self.assertEqual((got["notes/b"]["follows"], got["notes/b"].get("root")), ("notes/gone", None))
        self.assertEqual(issues.issue_text(got["notes/b"]), "")

    def test_rate_counts_one_issue_per_root(self):
        """같은 이슈를 change 셋으로 냈을 때 재작업률이 낮아 보이지 않게 — 뒤 change 는 분모에서 빼고 뿌리 하나로."""
        a = ent("notes/a", 30)
        b = ent("notes/b", 20, follows="notes/a")
        c = ent("notes/c", 10, follows="notes/a")
        d = ent("notes/d", 15, type_="개선")
        e2 = ent("notes/e", 12, result=False, stage="구현 중")
        got = list(all_by_key(ledger_of(a, b, c, d, e2)).values())
        us = {u["key"]: u for u in issues.units(got)}
        self.assertEqual(sorted(us), ["notes/a", "notes/d", "notes/e"])
        self.assertEqual((us["notes/a"]["reworked"], us["notes/a"]["rework"], us["notes/d"]["reworked"]), (True, 2, False))
        self.assertIsNone(us["notes/e"]["resultAt"])
        self.assertIn("전체 재작업률 50%(결과가 나온 이슈 2건 중 1)", people.summary(got, []))
        self.assertIn("같은 이슈로 다시 온 change 2", people.summary(got, []))
        # 뿌리에 결과가 없어도 묶음 안에 결과가 있으면 결과가 나온 이슈
        a2 = ent("notes/a", 30, result=False, stage="버림")
        got = list(all_by_key(ledger_of(a2, b)).values())
        [u] = issues.units(got)
        self.assertEqual((u["key"], u["resultAt"] is not None, u["reworked"]), ("notes/a", True, True))


class HardTest(unittest.TestCase):
    def hard(self, *es, follows=None):
        got = all_by_key(ledger_of(*es), follows)
        return got, [e["key"] for e in issues.hard_issues(list(got.values()))]

    def test_open_change_in_the_bundle(self):
        got, hard = self.hard(ent("notes/a", 60), ent("notes/b", 5, stage="구현 중", result=False, follows="notes/a"))
        self.assertEqual(hard, ["notes/a"])
        self.assertEqual(got["notes/a"]["issue"]["hard"], [issues.HARD_OPEN])
        self.assertEqual(got["notes/a"]["issue"]["open"], ["notes/b"])

    def test_came_back_within_30_days_of_ending(self):
        a = ent("notes/a", 60, ended=T0 - 50 * DAY)
        b = ent("notes/b", 40, follows="notes/a", ended=T0 - 38 * DAY)    # a 가 끝난 지 10일 뒤에 옴 · 지금은 끝남
        got, hard = self.hard(a, b)
        self.assertEqual(got["notes/a"]["issue"]["hard"], [issues.HARD_RECUR])
        self.assertEqual(got["notes/a"]["issue"]["recur"], ["notes/b"])
        # 40일 뒤에 다시 왔고 다 끝났고 재작업 1회 — 난제 아님
        b2 = ent("notes/b", 5, follows="notes/a")
        got, hard = self.hard(a, dict(b2, endedAt=at(T0 - 3 * DAY)))
        self.assertEqual(hard, [])
        self.assertEqual(got["notes/a"]["issue"]["hard"], [])

    def test_two_or_more_rework_in_the_bundle(self):
        a = ent("notes/a", 90, ended=T0 - 85 * DAY, rounds=[{"at": at(T0 - 88 * DAY), "kind": "검수 중", "by": [], "ref": None}])
        b = ent("notes/b", 10, follows="notes/a")
        got, hard = self.hard(a, b)
        self.assertEqual(got["notes/a"]["issue"]["hard"], [issues.HARD_MANY % 2])
        self.assertEqual(hard, ["notes/a"])

    def test_single_change_is_not_a_bundle(self):
        a = ent("notes/a", 10, stage="구현 중", rounds=[{"at": at(T0 - 8 * DAY), "kind": "검수 중", "by": [], "ref": None}] * 3)
        got, hard = self.hard(a)
        self.assertEqual(hard, [])
        self.assertNotIn("issue", got["notes/a"])


class RunOnceIssueTest(unittest.TestCase):
    """run_once 끝까지: 장부 → 스냅숏 stats(root · issue) · 「변경」 재작업 · 「통계」 「같은 이슈」 칸 · 깨진 장부는 무시하고 로그."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.gitsb = H.GitSandbox(self.env.root).__enter__()
        self.repo = H.make_repo(self.env.root, "board")
        H.write_change(self.repo, "a", "에이", created="2026-11-20")
        H.write_change(self.repo, "b", "비", created="2026-12-01")
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.logs = []
        os.makedirs(config.STATE_DIR, exist_ok=True)

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def rows(self, tab):
        g = self.client.grid(tab)
        return {r[0]: dict(zip(g[0], r)) for r in g[1:]}

    def test_ledger_round_trip_and_broken_ledger(self):
        issues.update(lambda d: d.update({"board/b": issues.entry("board/a", "same-request", "같은 요청을 다시 냄", "모델", at(T0), "judge")}))
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        snap = load_json(config.SNAPSHOT_FILE, {})
        st = {e["key"]: e for e in snap["stats"]}
        self.assertEqual((st["board/b"]["root"], st["board/b"]["followsFrom"]), ("board/a", "judge"))
        self.assertEqual(st["board/a"]["issue"]["members"], ["board/b"])
        ch = {c["key"]: c for c in snap["changes"]}
        self.assertEqual((ch["board/a"]["rework"], ch["board/b"]["rework"]), (1, 0))
        self.assertEqual(self.rows(TAB_CHANGES)["board/a"]["재작업"], 1)
        rows = self.rows(TAB_STATS)
        self.assertEqual(rows["board/b"]["같은 이슈"], "board/a · 같은 요청 다시 · 까닭: 같은 요청을 다시 냄")
        self.assertTrue(rows["board/a"]["같은 이슈"].startswith("뿌리 · 뒤에 온 change 1 · 묶음 재작업 1"))
        self.assertIn("같은 요청 다시 · 까닭: 같은 요청을 다시 냄", rows["board/a"]["재작업"])
        # 장부가 깨지면 무시하고(로그) 보드 · 통계는 그대로 돈다
        with open(issues.follows_file(), "w") as f:
            f.write("{깨짐")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        self.assertTrue(any("같은 이슈 장부 읽기 실패" in x for x in self.logs), self.logs)
        snap = load_json(config.SNAPSHOT_FILE, {})
        self.assertEqual({c["key"]: c["rework"] for c in snap["changes"]}, {"board/a": 0, "board/b": 0})
        self.assertEqual(self.rows(TAB_STATS)["board/b"]["같은 이슈"], "")


class SetFollowsToolTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-setfollows-"))
        self.state = os.path.join(self.root, "state")
        os.makedirs(self.state)
        led = ledger_of(ent("notes/a", 30), ent("notes/b", 10, follows="notes/a"), ent("notes/c", 5))
        with open(os.path.join(self.state, "people.json"), "w") as f:
            json.dump(led, f, ensure_ascii=False)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_tool(self, *args):
        p = subprocess.run([sys.executable, os.path.join(TOOLS, "set-follows.py")] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, env=dict(os.environ, CHANGEBOARD_STATE_DIR=self.state))
        return p.returncode, p.stdout, p.stderr

    def ledger(self):
        with open(os.path.join(self.state, "follows.json")) as f:
            return json.load(f)

    def test_set_list_clear(self):
        code, out, err = self.run_tool("notes/c", "notes/b", "--kind", "same-problem", "--why", "또 같은 멈춤")
        self.assertEqual(code, 0, err)
        e = self.ledger()["notes/c"]
        self.assertEqual((e["follows"], e["kind"], e["why"], e["source"], e["by"]), ("notes/b", "same-problem", "또 같은 멈춤", "orchestrator", "오케스트레이터"))
        code, out, err = self.run_tool("--list")
        self.assertEqual(code, 0, err)
        self.assertIn("notes/c", out)
        self.assertIn("이슈 묶음 1개", out)
        self.assertIn("notes/a — 뒤에 온 2(notes/b, notes/c)", out)            # 사슬 a ← b ← c
        code, out, _ = self.run_tool("--clear", "notes/c")
        self.assertEqual((code, self.ledger()), (0, {}))
        self.assertIn("지움", out)

    def test_refusals(self):
        self.assertEqual(self.run_tool("notes/c", "notes/b", "--kind", "비슷함", "--why", "x")[0], 2)
        self.assertEqual(self.run_tool("notes/c", "notes/b", "--kind", "same-problem")[0], 2)            # 까닭 없음
        self.assertEqual(self.run_tool("notes/c", "notes/c", "--kind", "same-problem", "--why", "x")[0], 2)
        self.assertEqual(self.run_tool("엉뚱", "notes/b", "--kind", "same-problem", "--why", "x")[0], 2)
        code, _, err = self.run_tool("notes/a", "notes/b", "--kind", "same-problem", "--why", "x")    # b 가 a 를 고침(proposal) → 사슬이 돎
        self.assertEqual(code, 2)
        self.assertIn("사슬이 돌게 됨", err)
        self.assertFalse(os.path.exists(os.path.join(self.state, "follows.json")) and self.ledger())
        self.assertEqual(self.run_tool("notes/a", "notes/b", "--kind", "related", "--why", "같은 화면")[0], 0)   # related 는 사슬이 아님
        with open(os.path.join(self.state, "follows.json"), "w") as f:
            f.write("{깨짐")
        code, _, err = self.run_tool("notes/c", "notes/b", "--kind", "same-problem", "--why", "x")
        self.assertEqual(code, 1)
        self.assertIn("follows.json", err)


FAKE = r'''
import json, os, sys, time
scn = json.load(open(sys.argv[1]))
prompt = sys.stdin.read()
with open(os.path.join(os.path.dirname(sys.argv[1]), "calls.jsonl"), "a") as f:
    f.write(json.dumps({"args": sys.argv[2:], "env": sorted(os.environ), "prompt": prompt, "cwd": os.getcwd()}, ensure_ascii=False) + "\n")
if scn.get("sleep"):
    time.sleep(scn["sleep"])
if scn.get("fail"):
    print(json.dumps({"type": "result", "is_error": True, "result": "usage limit"})); sys.exit(1)
ans = scn["answer"] if isinstance(scn["answer"], str) else json.dumps(scn["answer"], ensure_ascii=False)
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": ans, "total_cost_usd": 0.02}))
'''


class SameIssueToolTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-sameissue-"))
        self.state = os.path.join(self.root, "state")
        self.fake = os.path.join(self.root, "fake")
        os.makedirs(self.state)
        os.makedirs(self.fake)
        with open(os.path.join(self.fake, "claude.py"), "w") as f:
            f.write(textwrap.dedent(FAKE))
        self.scn = os.path.join(self.fake, "scenario.json")
        self.repos = os.path.join(self.root, "repos.json")
        with open(self.repos, "w") as f:
            json.dump({"repos": [{"short": "notes", "repo": None, "paths": [os.path.join(self.root, "nope")]},
                                 {"short": "shop", "repo": None, "paths": []}]}, f)
        es = [ent("notes/paste-freeze", 40), ent("notes/table-tools", 35), ent("notes/dark-mode", 30, type_="개선"), ent("notes/extra", 25),
              ent("notes/paste-freeze-again", 20, follows="notes/paste-freeze"), ent("shop/meetings", 15, type_="기능 추가"),
              ent("notes/undo-old", 12), ent("notes/paste-undo", 10), ent("notes/old", 300)]
        with open(os.path.join(self.state, "people.json"), "w") as f:
            json.dump(ledger_of(*es), f, ensure_ascii=False)
        snap = {"changes": [{"key": "notes/paste-freeze", "request": "> 붙여 넣으면 멈춰요\n> 큰 표에서\n\n- 받은 때: 2026-10-26 10:00 · 받은 곳: 채팅\n"
                                                                    "- 유형: 결함 수정\n", "where": {}}]}
        with open(os.path.join(self.state, "snapshot.json"), "w") as f:
            json.dump(snap, f, ensure_ascii=False)
        self.req = os.path.join(self.root, "req.txt")
        with open(self.req, "w") as f:
            f.write("표를 붙여 넣으면 또 화면이 멈춰요. 지난번에 고쳤다고 했는데요.\n")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def scenario(self, d):
        with open(self.scn, "w") as f:
            json.dump(d, f, ensure_ascii=False)

    def run_tool(self, *args, extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SAME_ISSUE_", "CHANGEBOARD_"))}
        env.update({"CHANGEBOARD_STATE_DIR": self.state, "CHANGEBOARD_REPOS": self.repos, "SAME_ISSUE_NOW": str(T0),
                    "SAME_ISSUE_CLAUDE": "%s %s %s" % (sys.executable, os.path.join(self.fake, "claude.py"), self.scn),
                    "ANTHROPIC_API_KEY": "sk-test-should-not-pass"})
        env.update(extra or {})
        p = subprocess.run([sys.executable, os.path.join(TOOLS, "same-issue.py")] + list(args), env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=60)
        return p.returncode, p.stdout, p.stderr

    def calls(self):
        p = os.path.join(self.fake, "calls.jsonl")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [json.loads(x) for x in f if x.strip()]

    def test_new_request_picks_the_surest_same_issue(self):
        self.scenario({"answer": {"matches": [
            {"key": "notes/dark-mode", "kind": "related", "confidence": 0.95, "why": "같은 편집기 화면"},
            {"key": "notes/paste-freeze-again", "kind": "same-problem", "confidence": 0.72, "why": "다시 멈춤"},
            {"key": "notes/paste-freeze", "kind": "same-problem", "confidence": 0.9, "why": "표 붙여 넣기 멈춤이 다시 — 고친 것이 안 됨"},
            {"key": "notes/없는것", "kind": "same-problem", "confidence": 1, "why": "x"}]}})
        code, out, err = self.run_tool("--request-file", self.req, "--title", "붙여 넣기 멈춤")
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual(res["follows"]["key"], "notes/paste-freeze")             # related 는 확신이 높아도 고르지 않음
        self.assertEqual(res["newChangeArgs"], ["--follows", "notes/paste-freeze", "--follows-kind", "same-problem", "--follows-why",
                                                "표 붙여 넣기 멈춤이 다시 — 고친 것이 안 됨"])
        self.assertEqual([m["key"] for m in res["matches"]], ["notes/dark-mode", "notes/paste-freeze", "notes/paste-freeze-again"])
        self.assertEqual(len(res["dropped"]), 1)
        self.assertEqual(res["candidates"], 8)                                    # 180일 밖(notes/old) 은 뺌
        [call] = self.calls()
        a = call["args"]
        self.assertEqual(a[a.index("--model") + 1], "opus")
        self.assertEqual(a[a.index("--tools") + 1], "")
        for x in ("-p", "--restricted", "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(x, a)
        self.assertNotIn("ANTHROPIC_API_KEY", call["env"])
        self.assertIn("붙여 넣으면 멈춰요 큰 표에서", call["prompt"])              # 스냅숏 요청 글 · 인용 표시와 기계 줄은 뗌
        self.assertNotIn("받은 곳: 채팅", call["prompt"])
        self.assertNotIn("notes/old", call["prompt"])
        self.assertTrue(os.path.isfile(os.path.join(res["runDir"], "prompt.md")))
        self.assertTrue(res["runDir"].startswith(self.state))                   # 상태 폴더가 ~/.claude 밖이면 그 아래

    def test_threshold_and_related_only(self):
        self.scenario({"answer": {"matches": [{"key": "notes/paste-freeze", "kind": "same-request", "confidence": 0.6, "why": "비슷"},
                                              {"key": "notes/dark-mode", "kind": "related", "confidence": 0.99, "why": "같은 영역"}]}})
        code, out, _ = self.run_tool("--request-file", self.req)
        res = json.loads(out)
        self.assertEqual((code, res["follows"], res["newChangeArgs"]), (0, None, []))
        code, out, _ = self.run_tool("--request-file", self.req, "--threshold", "0.5")
        self.assertEqual(json.loads(out)["follows"]["key"], "notes/paste-freeze")

    def test_repo_filter_and_existing_change(self):
        self.scenario({"answer": {"matches": []}})
        code, out, _ = self.run_tool("--request-file", self.req, "--repo", "shop")
        self.assertEqual((code, json.loads(out)["candidates"]), (0, 1))
        code, out, _ = self.run_tool("--request-file", self.req, "--key", "notes/paste-freeze-again")
        prompt = self.calls()[-1]["prompt"]
        self.assertNotIn('"notes/paste-freeze-again"', prompt)          # 자신
        self.assertNotIn('"shop/meetings"', prompt)                    # 자신보다 늦게 만든 것
        self.assertIn('"notes/paste-freeze"', prompt)
        self.assertEqual(self.run_tool("--request-file", self.req, "--repo", "nope")[0], 2)

    def test_failures_are_unsure_and_nonzero(self):
        for scn, extra in (({"answer": "같은 것 같아요(설명만)"}, None), ({"answer": {"matches": "x"}}, None), ({"fail": True, "answer": ""}, None),
                           ({"sleep": 5, "answer": {"matches": []}}, {"SAME_ISSUE_TIMEOUT": "1"})):
            self.scenario(scn)
            code, out, err = self.run_tool("--request-file", self.req, extra=extra)
            self.assertEqual(code, 1, scn)
            self.assertEqual(json.loads(out)["status"], "판단 못 함", scn)
            self.assertIn("판단 못 함", err)
        self.assertEqual(self.run_tool()[0], 2)

    def test_scan_view_only_then_apply(self):
        with open(os.path.join(self.state, "follows.json"), "w") as f:
            json.dump({"shop/meetings": issues.entry("notes/dark-mode", "related", "사람이 단 줄", "오케스트레이터", at(T0), "orchestrator")}, f)
        groups = {"groups": [
            {"root": "notes/paste-freeze", "summary": "표 붙여 넣기 멈춤",
             "members": [{"key": "notes/paste-freeze-again", "kind": "same-problem", "confidence": 0.95, "why": "같은 멈춤"},
                         {"key": "shop/meetings", "kind": "same-request", "confidence": 0.9, "why": "사람 줄이 있음"},
                         {"key": "notes/extra", "kind": "same-request", "confidence": 0.5, "why": "확신 낮음"}]},
            {"root": "notes/table-tools", "members": [{"key": "notes/dark-mode", "kind": "same-request", "confidence": 0.8, "why": "표 도구를 다시 요청"},
                                                     {"key": "notes/paste-freeze", "kind": "same-problem", "confidence": 0.9, "why": "겹침"}]},
            {"root": "notes/paste-undo", "members": [{"key": "notes/old", "kind": "same-problem", "confidence": 0.9, "why": "목록 밖"},
                                                    {"key": "notes/undo-old", "kind": "same-problem", "confidence": 0.9, "why": "뿌리보다 먼저"}]},
            {"root": "shop/meetings", "members": [{"key": "notes/paste-undo", "kind": "related", "confidence": 0.9, "why": "이미 쓴 뿌리"}]}]}
        self.scenario({"answer": groups})
        out_file = os.path.join(self.root, "scan.json")
        code, out, err = self.run_tool("--scan", "--since", "2026-10-01", "--out", out_file)
        self.assertEqual(code, 0, err)
        self.assertIn("| ″ | notes/paste-freeze-again<br>제목 notes/paste-freeze-again | 같은 문제 다시 | 0.95 | 같은 멈춤 |", out)
        self.assertIn("| **notes/paste-freeze**<br>제목 notes/paste-freeze | notes/extra<br>제목 notes/extra | 같은 요청 다시 | 0.50(문턱 아래) | 확신 낮음 |", out)
        self.assertIn("보기만", out)
        res = load_json(out_file, {})
        self.assertEqual([g["root"] for g in res["groups"]], ["notes/paste-freeze", "notes/table-tools"])
        notes = " / ".join(res["notes"])
        for n in ("겹친 change(notes/paste-freeze)", "목록에 없는 key(notes/old)", "뿌리보다 먼저 만든 change(notes/undo-old)", "뿌리가 다른 묶음에 이미 있음(shop/meetings)"):
            self.assertIn(n, notes)
        self.assertEqual(load_json(os.path.join(self.state, "follows.json"), {})["shop/meetings"]["source"], "orchestrator")   # 보기만 — 그대로
        self.assertEqual(len(self.calls()), 1)                     # 모델 한 번
        code, out, err = self.run_tool("--scan", "--since", "2026-10-01", "--apply")
        self.assertEqual(code, 0, err)
        led = load_json(os.path.join(self.state, "follows.json"), {})
        self.assertEqual(sorted(led), ["notes/dark-mode", "shop/meetings"])
        self.assertEqual((led["notes/dark-mode"]["follows"], led["notes/dark-mode"]["source"], led["notes/dark-mode"]["confidence"]),
                         ("notes/table-tools", "judge", 0.8))
        self.assertEqual(led["shop/meetings"]["source"], "orchestrator")    # 사람이 단 줄은 건드리지 않음 · proposal 줄 · 문턱 아래도 그대로
        self.assertIn("장부에 씀 1 · 건너뜀 3", out)
