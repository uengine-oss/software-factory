"""검수 대기에서 받은 피드백 → 「구현 중」(feedback-returns-to-implementing).

끝에서 끝까지(run_once · 임시 git · 가짜 시트 · 가짜 gh)로 12-30 persona-3d-live-lipsync 사고를 되풀이하고,
처리기 하나(Processor)로 겹침 · 역할 · 취소를, 순수 함수로 풀리는 조건과 통계 · 진행 요약을 본다.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import unittest

import helpers as H
from changeboard import config, events, people, progress, returns, throughput
from changeboard.core import KST, iso, to_epoch
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_CHANGES, TAB_EVENTS, load_json, save_json
from test_events import Base, PrBase, T0, ev

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REC = "openspec/changes/x/record.md"


def t(text):
    return to_epoch(text)


def hm(epoch):
    return dt.datetime.fromtimestamp(epoch, KST).strftime("%Y-%m-%d %H:%M")


def request(wt, when, name="x"):
    """review-request.sh 처럼 줄 하나만 둔다(있으면 시각만 바꿈). when=None 이면 --clear."""
    p = os.path.join(wt, "openspec/changes", name, "record.md")
    with open(p, encoding="utf-8") as f:
        body = [x for x in f.read().split("\n") if not x.startswith("- 검수 요청 · ")]
    H.write(p, "\n".join(body + (["- 검수 요청 · " + when, ""] if when else [])))


class RuleTest(unittest.TestCase):
    """풀리는 조건 — 적어 둔 것보다 늦은 검수 요청 줄뿐."""

    def entry(self, req="2026-12-30 01:04", **kw):
        return dict({"at": "2026-12-30T06:04:48+09:00", "got": "2026-12-30T06:05:45+09:00", "request": req, "by": "가온", "fp": "f1"}, **kw)

    def test_only_a_later_request_releases(self):
        e = [self.entry()]
        for same in ("2026-12-30 01:04", "2026-12-29 23:00", None, "", "곧"):      # 그대로 · 옛 사본 · 거둠 · 못 읽음 · 꼴 틀림
            self.assertTrue(returns.live(e, same), same)
        self.assertFalse(returns.live(e, "2026-12-30 01:05"))

    def test_no_line_before(self):
        """PR 로만 검수 중이던 change 는 적어 둘 값이 없다 — 피드백을 처리한 분부터의 줄이면 새 요청."""
        e = [self.entry(req="")]
        self.assertTrue(returns.live(e, "2026-12-30 01:04"))        # 그때 못 읽은 옛 줄이 뒤늦게 보인 것으로 풀리지 않는다
        self.assertFalse(returns.live(e, "2026-12-30 06:05"))

    def test_apply_touches_only_review_stages(self):
        for stage, want, on in (("검수 대기", "구현 중", True), ("병합 실패", "구현 중", True), ("구현 중", "구현 중", True),
                                ("종료", "종료", False), ("버림", "버림", False), ("스펙 반영 대기", "스펙 반영 대기", False), ("spec 검토", "spec 검토", False)):
            c = {"key": "r/x", "stage": stage, "reviewRequest": "2026-12-30 01:04"}
            returns.apply(c, {"r/x": [self.entry()]})
            self.assertEqual((c["stage"], bool(c["returned"])), (want, on), stage)
        c = {"key": "r/y", "stage": "검수 대기"}
        returns.apply(c, {"r/x": [self.entry()]})
        self.assertEqual((c["stage"], c["returned"]), ("검수 대기", None))

    def test_undone_between_collect_and_processor(self):
        """모은 뒤 · 처리기 시작 사이에 취소했다 → 되돌리기 전 단계로(그 회차 동안 표시 없는 「구현 중」으로 남지 않는다)."""
        for stage in ("검수 대기", "병합 실패", "구현 중"):
            c, e = {"key": "r/x", "stage": stage, "reviewRequest": "2026-12-30 01:04"}, self.entry()
            returns.apply(c, {"r/x": [e]})
            returns.apply(c, {"r/x": [e]})
            self.assertEqual((c["stage"], c["returned"]["from"]), ("구현 중", stage))
            returns.undo([e], c["reviewRequest"], "가온", 0)
            returns.apply(c, {"r/x": [e]})
            self.assertEqual((c["stage"], c["returned"]), (stage, None))

    def test_second_feedback_beside_a_fresh_request(self):
        """돌아가 있는 change 를 모은 직후 새 검수 요청 줄이 써지고 같은 회차에 둘째 피드백이 처리된다 → 둘째도 적힌다."""
        book, now = {"r/x": [self.entry()]}, t("2026-12-30T07:10:30+09:00")
        c = {"key": "r/x", "stage": "검수 대기", "reviewRequest": "2026-12-30 01:04"}
        returns.apply(c, book)
        self.assertTrue(returns.take(book, c, "2026-12-30 07:10", "2026-12-30T07:09:00+09:00", "가온", "f2", now))
        self.assertEqual((c["stage"], c["returned"]["at"]), ("구현 중", "2026-12-30T07:09:00+09:00"))

    def test_broken_ledger_is_dropped(self):
        ev = {"returned": {"r/x": [self.entry(), "깨짐", {"at": None}, {"at": 5}, self.entry(req=3)], "r/y": "깨짐", "r/z": [{}]}}
        self.assertEqual(returns.book_of(ev), {"r/x": [self.entry()]})
        for broken in (None, [], "깨짐"):
            self.assertEqual(returns.book_of({"returned": broken}), {})

    def test_prune(self):
        book = {"r/done": [self.entry()], "r/again": [self.entry(), self.entry(req="2026-12-30 07:00", fp="f2")], "r/lost": [self.entry()], "r/old": [self.entry(got="2026-10-01T00:00:00+09:00")]}
        returns.prune(book, [{"key": "r/done", "stage": "종료"}, {"key": "r/again", "stage": "구현 중", "reviewRequest": "2026-12-30 07:00"}],
                      t("2026-12-30T08:00:00+09:00"), 30 * 86400)
        self.assertEqual({k: [e["fp"] for e in v] for k, v in book.items()}, {"r/again": ["f2"], "r/lost": ["f1"]})

    def test_undo_picks(self):
        e = [self.entry(), self.entry(fp="f2")]
        with self.assertRaises(ValueError):
            returns.undo(e, "2026-12-30 01:04", "가온", 0)
        with self.assertRaises(ValueError):
            returns.undo(e, "2026-12-30 01:04", "가온", 0, pick=3)
        self.assertEqual(returns.undo(e, "2026-12-30 01:04", "가온", 0, pick=2)["fp"], "f2")
        self.assertEqual([x["fp"] for x in returns.live(e, None)], ["f1"])
        returns.undo(e, None, "가온", 0)
        self.assertEqual(returns.live(e, None), [])
        with self.assertRaises(ValueError):
            returns.undo(e, None, "가온", 0)


class IncidentTest(Base):
    """2026-12-30 board/persona-3d-live-lipsync: 원격 없는 저장소 · 01:04 검수 요청 · 06:04:48 피드백 · 06:05:45 처리 → 06:31 까지 「검수 대기」."""

    ASKED, FED, GOT = t("2026-12-30T01:04:00+09:00"), t("2026-12-30T06:04:48+09:00"), t("2026-12-30T06:05:45+09:00")

    def setUp(self):
        super().setUp()
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.wt = os.path.join(self.root, "wt")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/x", self.wt)
        H.write_change(self.wt, "x", "엑스", record="# 기록\n\n## 구현\n\n- 함\n\n## 검수 요청\n\n")
        H.write(os.path.join(self.wt, "app.txt"), "code\n")
        request(self.wt, hm(self.ASKED))
        self.commit("x", self.ASKED - 60)
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()

    def commit(self, msg, at):
        """재작업은 피드백 뒤의 커밋으로도 센다 — 커밋 때도 이야기의 때로."""
        os.environ["GIT_COMMITTER_DATE"] = iso(at)
        try:
            H.commit_all(self.wt, msg)
        finally:
            del os.environ["GIT_COMMITTER_DATE"]

    def cycle(self, now):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=now)
        row = {r[0]: dict(zip(HEADERS[TAB_CHANGES], r)) for r in self.client.grid(TAB_CHANGES)[1:]}["board/x"]
        self.card = next(c for c in load_json(config.SNAPSHOT_FILE, {})["changes"] if c["key"] == "board/x")
        self.assertEqual(row["단계"], self.card["stage"])
        return row

    def send(self, kind, text="", at=None):
        self.client.append_event(at or iso(self.FED), "po@example.invalid", "board/x", kind, text)

    def text(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def results(self):
        return [r[6] for r in self.client.grid(TAB_EVENTS)[1:]]

    def test_incident(self):
        self.assertEqual(self.cycle(self.GOT - 120)["단계"], "검수 대기")
        self.send("feedback", "윤곽이 너무 달라 보이니 다시 다듬어 봐")
        row = self.cycle(self.GOT)                                      # 피드백을 처리한 바로 그 회차에
        self.assertEqual(row["단계"], "구현 중")
        self.assertEqual(row["사건 진행"], "feedback: 피드백 받아 고치는 중 · 2026-12-30T06:04:48+09:00")
        self.assertEqual(self.results(), ["피드백 받음 — record.md 에 덧붙임 · 구현 중으로 돌아감"])
        self.assertEqual(self.card["returned"], {"at": "2026-12-30T06:04:48+09:00", "from": "검수 대기"})
        line = [x for x in self.inbox() if x["kind"] == "feedback"][0]
        self.assertIs(line["returned"], True)
        with open(os.path.join(self.wt, REC), encoding="utf-8") as f:
            self.assertIn("- 검수 요청 · 2026-12-30 01:04", f.read())    # 줄은 지우지 않는다

        self.assertEqual(self.cycle(self.GOT + 60)["단계"], "구현 중")    # 다음 회차에도
        self.send("accept", at="2026-12-30T06:20:00+09:00")             # 고치기 전 판에 누른 Accept
        self.cycle(self.GOT + 900)
        self.assertEqual(self.results()[1], events.NOT_READY_FB)
        self.assertIsNone(self.action("board/x"))

        H.write(os.path.join(self.wt, "app.txt"), "code 2\n")
        self.commit("다듬음", self.GOT + 1500)                            # 커밋만으로는 돌아오지 않는다
        self.assertEqual(self.cycle(self.GOT + 1800)["단계"], "구현 중")
        request(self.wt, "2026-12-30 07:10")
        row = self.cycle(self.GOT + 4000)
        self.assertEqual((row["단계"], row["사건 진행"], self.card["returned"]), ("검수 대기", "", None))
        request(self.wt, None)                                          # 풀린 뒤에 줄을 거둬도 옛 피드백이 되살아나지 않는다
        self.assertEqual(self.cycle(self.GOT + 4060)["단계"], "구현 중")
        self.assertIsNone(self.card["returned"])
        self.assertNotIn("returned", load_json(config.events_file(), {}))
        self.assertEqual(self.card["rework"], 1)

    def test_feedback_and_accept_in_one_cycle(self):
        self.cycle(self.GOT - 120)
        self.send("feedback", "고쳐 주세요")
        self.send("accept", at="2026-12-30T06:05:00+09:00")
        self.assertEqual(self.cycle(self.GOT)["단계"], "구현 중")
        self.assertEqual(self.results()[1], events.NOT_READY_FB)

    def test_sent_before_the_request_but_read_after(self):
        """피드백을 보내고 처리되기 전에 검수 요청 줄이 새로 써져도, 작업자는 그 글을 못 봤다 — 「구현 중」."""
        self.cycle(self.GOT - 120)
        self.send("feedback", "고쳐 주세요")
        request(self.wt, "2026-12-30 06:05")
        self.assertEqual(self.cycle(self.GOT)["단계"], "구현 중")
        self.assertEqual(self.cycle(self.GOT + 60)["단계"], "구현 중")

    def test_question_goes_back_with_the_first_request(self):
        self.cycle(self.GOT - 120)
        self.send("feedback", "이건 왜 이렇게 했어요?")
        self.cycle(self.GOT)
        tool = os.path.join(ROOT, "tools", "feedback-undo.py")
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR)
        run = lambda *a: subprocess.run([sys.executable, tool, *a], env=env, capture_output=True, text=True, timeout=60)
        self.assertIn("board/x\n  1) 2026-12-30T06:04:48+09:00", run().stdout)
        r = run("board/x")
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        row = self.cycle(self.GOT + 120)
        self.assertEqual((row["단계"], row["사건 진행"], self.card["reviewRequest"]), ("검수 대기", "", "2026-12-30 01:04"))
        self.assertEqual(self.card["rework"], 0)                         # 답만 한 것은 재작업이 아니다
        hist = people._hist_rows(people.load_history(), "board/x")
        self.assertEqual(throughput.review_requests(hist), [self.ASKED])   # 재검수도 아니다
        self.assertEqual(run("board/x").returncode, 1)

    def test_voice_review_does_the_same(self):
        self.cycle(self.GOT - 120)
        with open(os.path.join(config.STATE_DIR, "voice-inbox.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "V-1230-01", "at": iso(self.FED), "text": "입술이 늦어요", "review": {"change": "board/x", "moments": []}}, ensure_ascii=False) + "\n")
        cli = [sys.executable, os.path.join(ROOT, "voice", "bin", "review-feedback"), "V-1230-01", "--state", config.STATE_DIR]
        r = subprocess.run(cli, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual((got["returned"], got["stage"], got["apart"]), (True, "구현 중", False))
        self.send("accept", at="2026-12-30T06:05:00+09:00")
        self.assertEqual(self.cycle(self.GOT)["단계"], "구현 중")
        self.assertEqual(self.results(), [events.NOT_READY_FB])
        self.assertEqual(json.loads(subprocess.run(cli, capture_output=True, text=True, timeout=60).stdout.splitlines()[-1])["result"], "이미 덧붙임")
        self.assertEqual(len(load_json(config.events_file(), {})["returned"]["board/x"]), 1)

    def test_voice_review_stopped_between_ledger_and_text(self):
        """장부에 적고 글을 덧붙이기 전에 꺼졌다 → 다시 돌리면 글만 이어 쓰고 기록은 하나다."""
        self.cycle(self.GOT - 120)
        with open(os.path.join(config.STATE_DIR, "voice-inbox.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "V-1230-01", "at": iso(self.FED), "text": "입술이 늦어요", "review": {"change": "board/x", "moments": []}}, ensure_ascii=False) + "\n")
        cli = [sys.executable, os.path.join(ROOT, "voice", "bin", "review-feedback"), "V-1230-01", "--state", config.STATE_DIR]
        rec = os.path.join(self.wt, REC)
        os.chmod(rec, 0o400)                       # 읽히지만 쓰이지 않는다 — 장부를 적은 다음 걸음에서 멈춤
        self.assertNotEqual(subprocess.run(cli, capture_output=True, text=True, timeout=60).returncode, 0)
        self.assertEqual(len(load_json(config.events_file(), {})["returned"]["board/x"]), 1)
        self.assertNotIn("입술이 늦어요", self.text(rec))
        os.chmod(rec, 0o600)
        r = subprocess.run(cli, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(r.stdout.splitlines()[-1])["returned"])
        self.assertEqual(self.text(rec).count("입술이 늦어요"), 1)
        self.assertEqual(len(load_json(config.events_file(), {})["returned"]["board/x"]), 1)

    def test_direct_road_never_overwrites_an_unreadable_ledger(self):
        """음성 검토 · ask.py change 는 못 읽는 장부를 빈 것으로 덮지 않는다(처리한 사건이 모두 다시 처리되므로)."""
        path = os.path.realpath(config.events_file())
        self.assertTrue(path.startswith(os.path.realpath(self.root) + os.sep), "시험용 임시 폴더가 아님")
        H.write(path, "{깨짐")
        with self.assertRaises(RuntimeError):
            returns.take_direct({"key": "board/x", "stage": "검수 대기"}, "", True, None, "채팅", "f", self.GOT)
        self.assertEqual(self.text(path), "{깨짐")

    def test_broken_ledger_does_not_stop_the_cycle(self):
        self.cycle(self.GOT - 120)
        book = load_json(config.events_file(), {})
        save_json(config.events_file(), dict(book, returned={"board/x": ["깨짐"], "board/y": 3}))
        self.assertEqual(self.cycle(self.GOT)["단계"], "검수 대기")         # 스냅숏과 시트는 그대로 나온다
        self.send("feedback", "다시")
        self.assertEqual(self.cycle(self.GOT + 60)["단계"], "구현 중")      # 새 기록은 바로 쓰인다

    def test_deploying_moves_no_card(self):
        """이 판을 올리는 순간 — 전에 받은 피드백에는 기록이 없으므로 아무 카드도 움직이지 않는다."""
        with open(os.path.join(self.wt, REC), "a", encoding="utf-8") as f:
            f.write("\n## 피드백\n\n- 2026-12-30T06:04:48+09:00 — 전에 받은 것\n")
        self.assertEqual(self.cycle(self.GOT)["단계"], "검수 대기")


class PrTest(PrBase):
    """열린 PR 이 있는 change — 검수 요청 줄이 없을 수도 있다."""

    def cycle(self, now, **pr):
        def listing(d):
            d["repos"] = {"o/r": {"listing": {
                "defaultBranchRef": {"name": "main", "target": {"oid": "m1"}}, "changes": {"entries": []}, "archive": {"entries": []},
                "open": {"nodes": [H.pr_node(5, "feat/x", head=self.origin_tip(), paths=[REC, "app.txt"], updated=iso(now), **pr)]},
                "closed": {"nodes": []}, "merged": {"nodes": []}}, "exprs": {}, "trees": {}, "blobs": {}, "history": {}}}
        self.fx(listing)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=now, force_gh=True)
        return next(c for c in load_json(config.SNAPSHOT_FILE, {})["changes"] if c["key"] == "r/x")

    def test_open_pr_returns_and_needs_a_new_request(self):
        os.environ["GIT_COMMITTER_DATE"] = iso(T0 - 60)
        self.addCleanup(os.environ.pop, "GIT_COMMITTER_DATE", None)
        self.make_branch()
        self.client = H.FakeSheets()
        c = self.cycle(T0)
        self.assertEqual((c["stage"], c["pr"]["number"], c["reviewRequest"]), ("검수 대기", 5, None), self.logs)
        self.client.append_event(iso(T0 + 30), "po@example.invalid", "r/x", "feedback", "제목을 더 크게")
        self.assertEqual(self.cycle(T0 + 60)["stage"], "구현 중")
        os.environ["GIT_COMMITTER_DATE"] = iso(T0 + 500)
        H.write(os.path.join(self.wt, "app.txt"), "code 2\n")
        H.commit_all(self.wt, "고침")
        H.git(self.wt, "push", "-q", "origin", "feat/x")
        self.assertEqual(self.cycle(T0 + 600, ci="SUCCESS")["stage"], "구현 중")         # 새 커밋 · CI 통과만으로는 아님
        self.assertEqual(self.cycle(T0 + 660, ci="FAILURE")["stage"], "구현 중")         # 「병합 실패」가 되어 Accept 가 열리지 않는다
        self.assertEqual(self.cycle(T0 + 720, mergeable="CONFLICTING")["stage"], "구현 중")
        request(self.wt, hm(T0 + 780))
        c = self.cycle(T0 + 840, ci="SUCCESS")
        self.assertEqual((c["stage"], c["returned"], c["rework"]), ("검수 대기", None, 1))


class ProcessorTest(PrBase):
    def book(self):
        return load_json(config.events_file(), {}).get("returned") or {}

    def one(self, rows, now=T0, **kw):
        self.round(rows, now, **kw)
        return [r[6] for r in rows], self.changes[0]["stage"]

    def test_running_accept_wins(self):
        """이미 Accept 한 것은 지금 규칙 그대로 — 단계를 돌리지 않고, 그 까닭을 결과에 적는다."""
        self.make_branch()
        got, stage = self.one([ev("accept", "r/x"), ev("feedback", "r/x", "하나 더")])
        self.assertEqual((got[1], stage), ("피드백 받음 — record.md 에 덧붙임 · Accept 진행 중이라 단계는 그대로", "검수 대기"))
        self.assertEqual(self.book(), {})

    def test_merge_failed_and_implementing_stay(self):
        self.make_branch()
        for stage in ("병합 실패", "구현 중", "스펙 반영 대기"):
            self.changes[0]["stage"] = stage
            got, after = self.one([ev("feedback", "r/x", stage)])
            self.assertEqual((got, after), (["피드백 받음 — record.md 에 덧붙임"], stage))
        self.assertEqual(self.book(), {})

    def test_two_feedbacks_undo_one(self):
        self.make_branch()
        rows = [ev("feedback", "r/x", "하나"), ev("feedback", "r/x", "둘", at="2026-12-05T21:01:00+09:00")]
        got, stage = self.one(rows)
        self.assertEqual(got, ["피드백 받음 — record.md 에 덧붙임 · 구현 중으로 돌아감", "피드백 받음 — record.md 에 덧붙임"])
        d = load_json(config.events_file(), {})
        returns.undo(d["returned"]["r/x"], None, "시험", T0, pick=1)
        save_json(config.events_file(), d)
        c = dict(self.changes[0], stage="검수 대기")
        returns.apply(c, returns.load())
        self.assertEqual((c["stage"], c["returned"]["at"]), ("구현 중", "2026-12-05T21:01:00+09:00"))

    def test_without_worktree(self):
        self.make_branch(worktree=False)
        got, stage = self.one([ev("feedback", "r/x", "글")])
        self.assertEqual((got[0], stage), ("피드백 받음 — 따로 둠(작업 트리 · record.md 없음) · 구현 중으로 돌아감", "구현 중"))

    def test_held_review(self):
        """PO 의 반려는 보류를 풀고 돌린다. 아키텍트의 것은 돌리되 보류를 남긴다. (v1.47) UI/UX 의 말은 의견이라 카드가 그대로다."""
        from changeboard import roles
        self.make_branch()
        got, stage = self.one([ev("hold", "r/x"), ev("feedback", "r/x", "글", at="2026-12-05T21:01:00+09:00")])
        self.assertEqual((got[1], stage), ("피드백 받음 — record.md 에 덧붙임 · 보류 풀림 · 구현 중으로 돌아감", "구현 중"))
        os.remove(config.events_file())
        self.changes[0]["stage"] = "검수 대기"
        people_ = {"po@example.invalid": {"name": "가온", "roles": ["po"]}, "arch@example.invalid": {"name": "나래", "roles": ["architect"]}, "ux@example.invalid": {"name": "다솜", "roles": ["uiux"]}}
        proc = events.Processor(self.repos, self.changes, now=T0, log=self.logs.append)
        proc.gate = roles.Gate(people_, set())
        rows = [ev("hold", "r/x", at="2026-12-05T22:00:00+09:00"), ev("feedback", "r/x", "글", who="ux@example.invalid", at="2026-12-05T22:00:30+09:00")]
        proc.run(rows)
        self.assertEqual(self.changes[0]["stage"], "검수 대기")
        rows.append(ev("feedback", "r/x", "글", who="arch@example.invalid", at="2026-12-05T22:01:00+09:00"))
        proc.run(rows)
        self.assertIn("r/x", proc.holds["holds"])
        self.assertEqual(self.changes[0]["stage"], "구현 중")

    def test_dry_run_writes_nothing(self):
        self.make_branch()
        proc = events.Processor(self.repos, self.changes, now=T0, dry_run=True)
        proc.run([ev("feedback", "r/x", "글")])
        proc.save()
        self.assertFalse(os.path.exists(config.events_file()))


class StatsTest(unittest.TestCase):
    A, B, C, D = (t("2026-12-30T0%d:00:00+09:00" % h) for h in (1, 6, 7, 8))

    def hist(self, *rows):
        return {"changes": {"r/x": {"log": [list(r) for r in rows]}}}

    def test_new_request_counts_once(self):
        h = people._hist_rows(self.hist([iso(self.A), "검수 대기", iso(self.A)], [iso(self.B), "구현 중", iso(self.A), people.BY_FEEDBACK],
                                        [iso(self.C), "검수 대기", iso(self.C)]), "r/x")
        self.assertEqual(throughput.review_requests(h), [self.A, self.C])

    def test_record_history_marks_only_returned(self):
        hist = self.hist([iso(self.A), "검수 대기", iso(self.A)])
        facts = {"r/x": {"rr": self.A}}
        self.assertTrue(people.record_history(hist, [{"key": "r/x", "stage": "구현 중", "returned": {"at": "x"}}], facts, self.B))
        self.assertEqual(hist["changes"]["r/x"]["log"][-1], [iso(self.B), "구현 중", iso(self.A), people.BY_FEEDBACK])
        people.record_history(hist, [{"key": "r/x", "stage": "검수 대기", "returned": None}], facts, self.C)
        self.assertEqual(len(hist["changes"]["r/x"]["log"][-1]), 3)

    def test_pr_without_line_counts_the_first_line_as_rework(self):
        rows = [(self.A, "검수 대기", None), (self.B, "검수 대기", None), (self.C, "검수 대기", self.C)]
        ctx = people.Context(now=self.D)
        got, _ = people._rounds({"key": "r/x"}, {"rr": self.C}, ctx, rows, [(self.B, "가온")], None, self.A)
        self.assertEqual([(r["kind"], r["by"]) for r in got], [("검수 중", ["가온"])])


class ProgressTest(unittest.TestCase):
    """며칠 검수를 기다린 카드가 돌아오자마자 「멈춘 듯」 · 「계획 보고 없음」이 되거나 옛 일이 「지금」으로 읽히지 않는다."""
    OLD, FED = 1_000_000, 1_000_000 + 3 * 86400

    def ev(self, ts, **kw):
        return dict({"ts": ts, "tool": "Bash", "what": "python3", "desc": "카드 글 시험"}, **kw)

    def test_before_and_after(self):
        old = [self.ev(self.OLD), self.ev(self.OLD + 3000)]
        s = progress.summarize(old, "구현 중", self.FED + 60, since=self.FED)
        self.assertEqual((s["stale"], s["now"], (s["plan"] or {}).get("state")), (False, None, None))
        self.assertEqual(s["lastAt"], progress._iso(self.OLD + 3000))                       # 마지막 움직임은 사실 그대로
        self.assertTrue(progress.summarize(old, "구현 중", self.FED + 1800, since=self.FED)["stale"])      # 아무도 시작하지 않으면 30분 뒤에는 알린다
        s = progress.summarize(old + [self.ev(self.FED + 60, desc="윤곽 다시 다듬기")], "구현 중", self.FED + 90, since=self.FED)
        self.assertEqual((s["now"]["text"], s["plan"]["state"]), ("윤곽 다시 다듬기", "early"))
        self.assertTrue(progress.summarize(old, "구현 중", self.FED + 60)["stale"])                 # 피드백이 아니면 전과 같다


if __name__ == "__main__":
    unittest.main()
