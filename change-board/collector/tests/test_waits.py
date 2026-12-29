"""(v1.30) 기다림 — 기록(더하기 · 거절 · 고리 · 풀림 · 버려짐 · 사라짐) · 알림 한 번만 · 함께 고치기 · Accept 막기 · unwait(역할) · 시트 「기다림」 칸 ·
수집기를 다시 켜도 남음 · tools/wait.py · tools/impact.py(가짜 claude) · 고객 비공개 저장소 가르기 · watch.sh 한 줄.
임시 상태 폴더 · 임시 git 저장소 · 가짜 시트로만 돈다(진짜 모델을 부르지 않음)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

import helpers as H
from changeboard import config, events, roles, waits, walls
from changeboard.actions import Ops
from changeboard.core import iso
from changeboard.runner import run_once
from changeboard.sheet import TAB_CHANGES, load_json, save_json
from test_same_issue import FAKE

T0 = H.NOW
TOOLS = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools")
WATCH = os.path.join(os.path.dirname(os.path.dirname(config.COLLECTOR_DIR)), ".claude", "tools", "change", "watch.sh")


def ch(key, stage="구현 중", **kw):
    return dict({"key": key, "stage": stage, "title": "제목 " + key, "approvals": {}, "where": {}}, **kw)


def inbox():
    try:
        with open(config.inbox_file(), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except OSError:
        return []


class Base(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        os.makedirs(config.STATE_DIR, exist_ok=True)
        self.a, self.b, self.c = ch("r/a"), ch("r/b"), ch("r/c")
        self.logs = []

    def tearDown(self):
        self.env.__exit__()

    def add(self, me, on, until="design", now=T0, **kw):
        with waits.editing() as d:
            return waits.add(d, me, on, until, kw.pop("why", "저장 구조를 씀"), "시험", now, **kw)[0]

    def cycle(self, now=T0 + 60):
        waits.cycle([self.a, self.b, self.c], now, self.logs.append)

    def open(self):
        return [w["id"] for w in waits.open_of(waits.load())]


class LedgerTest(Base):
    def test_add_refuses_cycle_self_ended_reviewed(self):
        self.add(self.b, self.a)
        self.add(self.c, self.b)
        for me, on, word in ((self.a, self.b, "서로"), (self.a, self.c, "서로"), (self.a, self.a, "자기 자신"),
                             (ch("r/x", "종료"), self.a, "끝난"), (ch("r/x"), ch("r/y", "버림"), "끝난"), (ch("r/x", "검수 대기"), self.a, "알리기만")):
            with self.assertRaises(waits.Refused) as e:
                self.add(me, on)
            self.assertIn(word, str(e.exception))
        self.add(self.a, self.c, mode="notify")                 # 알리기만은 고리가 아니다
        self.assertEqual(len(self.open()), 3)

    def test_same_pair_updates_one_row_and_notify_never_lowers_wait(self):
        w = self.add(self.b, self.a)
        again = self.add(self.b, self.a, until="merge", now=T0 + 5)
        self.assertEqual((again["id"], again["until"]), (w["id"], "merge"))
        self.assertEqual(self.add(self.b, self.a, mode="notify")["mode"], "wait")
        self.assertEqual(self.open(), [w["id"]])

    def test_design_approval_after_the_wait_releases_once(self):
        self.a["approvals"] = {"design": {"at": iso(T0 - 100), "by": "아라"}}      # 바뀌기 전 설계의 승인
        self.add(self.b, self.a, what="테이블을 실제 테이블로")
        self.cycle()
        self.assertEqual(len(self.open()), 1)
        self.a["approvals"] = {"design": {"at": iso(T0 + 100), "by": "아라"}}
        self.a["progress"] = {"plan": {"now": {"text": "새 테이블을 만든다"}}}
        self.a["where"] = {"worktree": "/wt"}
        self.cycle(T0 + 120)
        self.cycle(T0 + 180)
        self.assertEqual(self.open(), [])
        got = inbox()
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["kind"], got[0]["key"], got[0]["status"], got[0]["on"], got[0]["left"]), ("wait", "r/b", "풀림", "r/a", []))
        self.assertIn("앞 작업 설계 승인됨", got[0]["result"])
        self.assertIn("테이블을 실제 테이블로", got[0]["text"])
        self.assertIn("새 테이블을 만든다", got[0]["text"])
        self.assertTrue(got[0]["path"].endswith(os.path.join("openspec", "changes", "a")))

    def test_approval_older_than_the_wait_does_not_release(self):
        self.add(self.b, self.a)
        self.a["approvals"] = {"design": {"at": iso(T0 - 30), "by": "아라"}}       # 스냅숏이 늦게 본 앞선 승인
        self.cycle()
        self.assertEqual(len(self.open()), 1)

    def test_merge_condition(self):
        self.add(self.b, self.a, until="merge")
        self.a["approvals"] = {"design": {"at": iso(T0 + 1), "by": "아라"}}
        self.cycle()
        self.assertEqual(len(self.open()), 1)
        self.a["stage"] = "스펙 반영 대기"
        self.cycle()
        self.assertEqual(self.open(), [])

    def test_two_waits_say_what_is_left(self):
        self.add(self.c, self.a, until="merge")
        self.add(self.c, self.b, until="merge")
        self.a["stage"] = "종료"
        self.cycle()
        self.assertEqual(inbox()[-1]["left"], ["r/b"])
        self.assertIn("이어 가지 않음", inbox()[-1]["result"])
        self.b["stage"] = "종료"
        self.cycle()
        self.assertIn("이어서 진행", inbox()[-1]["result"])
        self.assertEqual(len(inbox()), 2)

    def test_dropped_predecessor_tells_once_and_keeps_waiting(self):
        w = self.add(self.b, self.a)
        self.a["stage"] = "버림"
        self.cycle()
        self.cycle()
        self.assertEqual(self.open(), [w["id"]])
        self.assertEqual([x["status"] for x in inbox()], ["앞 작업 버려짐"])
        self.a["stage"] = "구현 중"                    # 되살아나면 다시 보통 기다림
        self.cycle()
        self.assertNotIn("stuck", waits.load()["waits"][w["id"]])
        self.add(self.b, self.a, now=T0 + 200)         # 고쳐 적어도 다음 알림이 앞 번호에 묻히지 않는다
        self.a["stage"] = "종료"
        self.cycle(T0 + 300)
        self.assertEqual([x["status"] for x in inbox()], ["앞 작업 버려짐", "풀림"])

    def test_missing_predecessor_waits_an_hour(self):
        self.add(self.b, self.a)
        for t in (60, 1800):
            waits.cycle([self.b], T0 + t)
        self.assertEqual(inbox(), [])
        waits.cycle([self.b], T0 + 60 + 3600)
        waits.cycle([self.b], T0 + 60 + 7200)
        self.assertEqual([x["status"] for x in inbox()], ["앞 작업을 찾지 못함"])
        self.assertEqual(len(self.open()), 1)

    def test_waiter_ended_and_notify_close_quietly(self):
        self.add(self.b, self.a)
        self.add(self.c, self.a, mode="notify")
        self.b["stage"] = "버림"
        self.a["stage"] = "종료"
        self.cycle()
        self.assertEqual((self.open(), inbox()), ([], []))

    def test_crash_between_send_and_save_does_not_repeat(self):
        self.add(self.b, self.a)
        self.a["stage"] = "종료"
        real, calls = save_json, []

        def dying(path, data, mode=0o600):
            calls.append(path)
            if len(calls) == 2:                         # 보낸 뒤 「보냄」을 적기 전에 꺼짐
                raise OSError("꺼짐")
            real(path, data, mode)
        from changeboard import sheet
        sheet.save_json = dying
        try:
            with self.assertRaises(OSError):
                self.cycle()
        finally:
            sheet.save_json = real
        self.assertEqual(len(inbox()), 1)
        self.assertEqual(len(waits.load()["outbox"]), 1)
        self.cycle()
        self.assertEqual((len(inbox()), waits.load()["outbox"]), (1, []))

    def test_broken_file_is_kept(self):
        with open(config.waits_file(), "w") as f:
            f.write("{깨짐")
        self.cycle()
        self.assertTrue(any("기다림 기록 읽기 실패" in x for x in self.logs))
        with open(config.waits_file()) as f:
            self.assertEqual(f.read(), "{깨짐")

    def test_no_file_when_nothing_waits(self):
        self.cycle()
        self.assertFalse(os.path.exists(config.waits_file()))

    def test_old_closed_rows_are_pruned(self):
        self.add(self.b, self.a)
        self.a["stage"] = "종료"
        self.cycle()
        self.cycle(T0 + 31 * 86400)
        self.assertEqual(waits.load()["waits"], {})

    def test_many_writers_lose_nothing(self):
        code = ("import sys;sys.path.insert(0,%r);from changeboard import waits\n"
                "for i in range(10):\n"
                "  with waits.editing() as d: waits.add(d,{'key':'r/w%%s-%%d'%%(sys.argv[1],i),'stage':'구현 중'},{'key':'r/a','stage':'구현 중'},'merge','까닭','시험',%f)\n"
                % (config.COLLECTOR_DIR, T0))
        ps = [subprocess.Popen([sys.executable, "-c", code, str(n)], env=dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR)) for n in range(4)]
        self.assertEqual([p.wait() for p in ps], [0] * 4)
        self.assertEqual(len(self.open()), 40)


class EventTest(Base):
    def rounds(self, *rows, people=None):
        rows = [[iso(T0 + i), who, key, kind, text, "", ""] for i, (who, key, kind, text) in enumerate(rows)]
        gate = roles.Gate(people or {"po@x.invalid": {"name": "피오", "roles": ["po"]}, "ar@x.invalid": {"name": "아라", "roles": ["architect"]}})
        p = events.Processor([{"short": "r", "repo": None, "paths": []}], [self.a, self.b, self.c], ops=Ops(log=self.logs.append), now=T0 + 60,
                             log=self.logs.append, gate=gate)
        w = p.run(rows)
        p.save()
        return [v[0][1] for _, v in w]

    def test_accept_is_refused_while_waiting(self):
        self.b["stage"] = "검수 대기"
        self.add(ch("r/b"), self.a, why="예제가 그 원장을 씀")
        self.assertEqual(self.rounds(("po@x.invalid", "r/b", "accept", "")), ["거절: 대기 중 — r/a 의 설계 승인을 기다림 · 예제가 그 원장을 씀"])
        self.assertEqual(self.b["stage"], "검수 대기")
        self.assertEqual(load_json(config.actions_file(), {})["actions"], {})

    def test_accept_is_refused_when_the_ledger_is_broken(self):
        self.b["stage"] = "검수 대기"
        with open(config.waits_file(), "w") as f:
            f.write("[]")
        self.assertIn("기다림 기록을 읽지 못해", self.rounds(("po@x.invalid", "r/b", "accept", ""))[0])

    def test_notify_does_not_block_accept(self):
        self.b["stage"] = "검수 대기"
        self.add(self.b, self.a, mode="notify")
        self.assertNotIn("대기 중", self.rounds(("po@x.invalid", "r/b", "accept", ""))[0])

    def test_unwait_is_po_only_and_once(self):
        w = self.add(self.b, self.a)
        t = "wait=" + w["id"]
        self.assertEqual(self.rounds(("ar@x.invalid", "r/b", "unwait", t))[0], "거절: 역할 없음(po)")
        self.assertEqual(len(self.open()), 1)
        got = self.rounds(("po@x.invalid", "r/b", "unwait", "wait=W-0101-01"), ("po@x.invalid", "r/c", "unwait", t), ("po@x.invalid", "r/b", "unwait", ""),
                          ("po@x.invalid", "r/b", "unwait", t), ("po@x.invalid", "r/b", "unwait", t))
        self.assertEqual(got[:3], [events.NO_WAIT] * 3)
        self.assertEqual(got[3:], ["기다림 풀음 — r/a", "이미 풀림 — r/a"])
        self.assertEqual([(x["kind"], x["status"], x.get("by")) for x in inbox()], [("wait", "풀림", "피오")])

    def test_unwait_on_notify_just_closes(self):
        w = self.add(self.b, self.a, mode="notify")
        self.assertEqual(self.rounds(("po@x.invalid", "r/b", "unwait", "wait=" + w["id"])), ["영향 알림 확인함 — r/a"])
        self.assertEqual((self.open(), inbox()), ([], []))

    def test_dry_run_unwait_changes_nothing(self):
        w = self.add(self.b, self.a)
        with waits.editing() as d:                       # 보내기 전에 꺼진 알림 줄이 남아 있음
            pass
        d["outbox"] = [{"kind": "wait", "notice": "W-X#1", "key": "r/c"}]
        save_json(config.waits_file(), d)
        before = load_json(config.waits_file(), {})
        p = events.Processor([{"short": "r", "repo": None, "paths": []}], [self.a, self.b], now=T0 + 60, log=self.logs.append, dry_run=True,
                             gate=roles.Gate({"po@x.invalid": {"name": "피오", "roles": ["po"]}}))
        self.assertEqual([v[0][1] for _, v in p.run([[iso(T0), "po@x.invalid", "r/b", "unwait", "wait=" + w["id"], "", ""]])], ["기다림 풀음 — r/a"])
        self.assertEqual((load_json(config.waits_file(), {}), inbox()), (before, []))

    def test_hold_is_separate(self):
        w = self.add(self.b, self.a)
        self.rounds(("po@x.invalid", "r/b", "hold", ""), ("po@x.invalid", "r/b", "unhold", ""))
        self.assertEqual(self.open(), [w["id"]])


class RunOnceTest(unittest.TestCase):
    """수집기 한 회차 끝까지 — 시트 칸 · 스냅숏 · 설계 승인 사건 → 다음 회차에 풀림 · 다시 켜도 남음."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.gitsb = H.GitSandbox(self.env.root).__enter__()
        self.repo = H.make_repo(self.env.root, "board")
        H.commit_all(self.repo, "main")
        for n in ("ledger", "example"):
            wt = os.path.join(self.env.root, n)
            H.git(self.repo, "worktree", "add", "-q", "-b", "feat/" + n, wt)
            base = H.write_change(wt, n, "제목 " + n)
            H.write(os.path.join(base, "design.md"), "# 설계\n")
            H.commit_all(wt, n)
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client, self.logs = H.FakeSheets(), []
        self.run_(0)

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def run_(self, t):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + t)
        return {c["key"]: c for c in load_json(config.SNAPSHOT_FILE, {})["changes"]}

    def cell(self, key):
        g = self.client.grid(TAB_CHANGES)
        return next(dict(zip(g[0], r)) for r in g[1:] if r[0] == key).get("기다림", "")

    def test_wait_shows_and_design_approval_releases(self):
        snap = load_json(config.SNAPSHOT_FILE, {})["changes"]
        by = {c["key"]: c for c in snap}
        with waits.editing() as d:
            waits.add(d, by["board/example"], by["board/ledger"], "design", "원장 · 구조를 씀", "시험", T0 + 5)
        got = self.run_(60)
        self.assertEqual(got["board/example"]["waits"][0]["on"], "board/ledger")
        self.assertEqual(got["board/ledger"]["waitedBy"], ["board/example"])
        self.assertEqual(self.cell("board/example"), "대기 · W-1205-01 · board/ledger · design · %s · - · 까닭: 원장 · 구조를 씀" % iso(T0 + 5))
        for i, v in enumerate([iso(T0 + 100), "po@example.invalid", "board/ledger", "approve", "doc=design"]):
            self.client.sheets["받은 사건"]["cells"][(2, i + 1)] = v
        self.run_(120)
        got = self.run_(180)
        self.assertEqual((got["board/example"]["waits"], got["board/ledger"]["waitedBy"]), ([], []))
        self.assertEqual(self.cell("board/example"), "")
        self.assertEqual([x["status"] for x in inbox() if x["kind"] == "wait"], ["풀림"])
        self.assertFalse([x for x in self.logs if "실패" in x], self.logs)


class ToolBase(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-waits-"))
        self.state = os.path.join(self.root, "state")
        os.makedirs(self.state)
        self.fake = os.path.join(self.root, "claude.py")
        with open(self.fake, "w") as f:
            f.write(textwrap.dedent(FAKE))
        self.repos = os.path.join(self.root, "repos.json")
        H.write(self.repos, json.dumps({"repos": [{"short": "notes", "repo": None, "paths": []}, {"short": "board", "repo": None, "paths": []},
                                                  {"short": "cust", "repo": None, "paths": [], "customer_private": True}]}))
        self.wt = os.path.join(self.root, "wt")
        H.write_change(self.wt, "example", "예제")
        H.write(os.path.join(self.wt, "openspec", "changes", "example", "design.md"), "# 설계\n\n- 원장은 ledger 의 몫이다\n")
        full = {"docs": {"proposal": True}, "request": "> 요청 글"}
        self.snap([ch("notes/ledger", **full), ch("notes/example", **dict(full, where={"worktree": self.wt})), ch("board/review", "검수 대기", **full),
                   ch("notes/done", "종료", **full), ch("notes/ghost", docs={"proposal": False}), ch("cust/secret", **dict(full, title="고객비밀제목")),
                   ch("cust/other", **full)])
        self.text = os.path.join(self.root, "fb.txt")
        H.write(self.text, "저장 구조를 실제 테이블로 바꾼다\n")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def snap(self, changes):
        H.write(os.path.join(self.state, "snapshot.json"), json.dumps({"changes": changes}, ensure_ascii=False))

    def run_tool(self, name, *args, answer=None, **scn):
        if answer is not None or scn:
            with open(os.path.join(self.root, "scn.json"), "w") as f:
                json.dump(dict(scn, answer=answer or {}), f, ensure_ascii=False)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("IMPACT_", "CHANGEBOARD_"))}
        env.update(CHANGEBOARD_STATE_DIR=self.state, CHANGEBOARD_REPOS=self.repos, IMPACT_NOW=str(T0), SECRET_TOKEN="s3cret",
                   IMPACT_CLAUDE="%s %s %s" % (sys.executable, self.fake, os.path.join(self.root, "scn.json")))
        p = subprocess.run([sys.executable, os.path.join(TOOLS, name)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        return p.returncode, p.stdout, p.stderr

    def calls(self):
        try:
            with open(os.path.join(self.root, "calls.jsonl")) as f:
                return [json.loads(x) for x in f]
        except OSError:
            return []

    def waits(self):
        d = load_json(os.path.join(self.state, "waits.json"), {"waits": {}})
        return {w["change"]: w for w in d["waits"].values() if not w.get("closedAt")}


class WaitToolTest(ToolBase):
    def test_add_list_release(self):
        code, out, err = self.run_tool("wait.py", "add", "notes/example", "--on", "notes/ledger", "--until", "design", "--why", "원장을 씀")
        self.assertEqual(code, 0, err)
        self.assertIn("notes/ledger 의 설계 승인을 기다림", self.run_tool("wait.py", "list")[1])
        self.assertEqual(self.run_tool("wait.py", "release", "--on", "notes/ledger", "--until", "merge", "--why", "x")[0], 2)
        code, out, _ = self.run_tool("wait.py", "release", "--on", "notes/ledger", "--until", "design", "--why", "채팅에서 설계 승인")
        self.assertEqual((code, self.waits()), (0, {}))
        with open(os.path.join(self.state, "inbox.jsonl")) as f:
            line = json.loads(f.read())
        self.assertIn("채팅에서 설계 승인", line["result"])

    def test_refusals(self):
        base = ("--on", "notes/ledger", "--until", "merge", "--why", "x")
        self.assertIn("보드가 모르는", self.run_tool("wait.py", "add", "notes/none", *base)[2])
        self.assertIn("알리기만", self.run_tool("wait.py", "add", "board/review", *base)[2])
        self.assertIn("고객 비공개", self.run_tool("wait.py", "add", "cust/secret", *base)[2])
        self.assertEqual(self.waits(), {})
        self.assertEqual(self.run_tool("wait.py", "notify", "board/review", "--on", "notes/ledger", "--why", "x")[0], 0)
        H.write(os.path.join(self.state, "waits.json"), "{깨짐")
        self.assertEqual(self.run_tool("wait.py", "add", "notes/example", *base)[0], 1)


class ImpactToolTest(ToolBase):
    ANSWER = {"what": "원장을 실제 테이블로", "impacts": [
        {"key": "notes/example", "effect": "wait", "until": "design", "confidence": 0.9, "why": "그 원장을 씀"},
        {"key": "board/review", "effect": "wait", "until": "merge", "confidence": 0.9, "why": "같은 약속을 씀"},
        {"key": "notes/done", "effect": "wait", "until": "merge", "confidence": 0.9, "why": "후보가 아님"},
        {"key": "cust/secret", "effect": "notify", "until": "merge", "confidence": 0.9, "why": "후보가 아님"}]}

    def go(self, *args, key="notes/ledger", **kw):
        code, out, err = self.run_tool("impact.py", "--key", key, "--text-file", self.text, *args, **kw)
        return code, json.loads(out) if out.strip() else None, err

    def test_apply_writes_waits_and_lowers_reviewed(self):
        code, out, err = self.go("--apply", answer=self.ANSWER)
        self.assertEqual(code, 0, err)
        w = self.waits()
        self.assertEqual({k: v["mode"] for k, v in w.items()}, {"notes/example": "wait", "board/review": "notify"})
        self.assertEqual((w["notes/example"]["what"], w["notes/example"]["until"]), ("원장을 실제 테이블로", "design"))
        self.assertEqual((out["candidates"], out["cost"], len(out["dropped"])), (2, 0.02, 2))

    def test_materials_and_privacy(self):
        self.go(answer=self.ANSWER)
        c = self.calls()[0]
        self.assertNotIn("고객비밀제목", c["prompt"])
        self.assertNotIn("cust/", c["prompt"])
        self.assertNotIn("notes/ghost", c["prompt"])
        self.assertIn("원장은 ledger 의 몫이다", c["prompt"])          # 문서가 바뀐 change 를 가리킨 줄
        self.assertNotIn("SECRET_TOKEN", c["env"])
        self.assertIn("--tools", c["args"])
        self.assertEqual(self.waits(), {})                               # --apply 없이는 보기만
        self.go(key="cust/secret", answer={"what": "x", "impacts": []})
        p = self.calls()[1]["prompt"]
        self.assertIn("cust/other", p)
        self.assertNotIn("notes/", p)

    def test_same_question_is_not_asked_twice(self):
        self.go(answer=self.ANSWER)
        out = self.go("--apply", answer=self.ANSWER)[1]
        self.assertEqual((len(self.calls()), out["cached"], out["cost"]), (1, True, 0))
        self.assertIn("notes/example", self.waits())
        self.go("--again", answer=self.ANSWER)
        self.assertEqual(len(self.calls()), 2)

    def test_threshold_and_cycle_become_notify(self):
        self.go("--apply", answer={"what": "x", "impacts": [dict(self.ANSWER["impacts"][0], confidence=0.5)]})
        self.assertEqual(self.waits()["notes/example"]["mode"], "notify")
        os.unlink(os.path.join(self.state, "waits.json"))
        self.run_tool("wait.py", "add", "notes/ledger", "--on", "notes/example", "--until", "merge", "--why", "x")
        _, out, _ = self.go("--apply", "--again", answer={"what": "x", "impacts": self.ANSWER["impacts"][:1]})
        self.assertEqual(self.waits()["notes/example"]["mode"], "notify")
        self.assertIn("서로 기다려", out["impacts"][0]["note"])

    def test_design_already_approved_says_how_to_release(self):
        self.snap([dict(c, approvals={"design": {"at": iso(T0), "by": "아라"}}) if c["key"] == "notes/ledger" else c
                   for c in load_json(os.path.join(self.state, "snapshot.json"), {})["changes"]])
        _, out, _ = self.go("--apply", answer={"what": "x", "impacts": self.ANSWER["impacts"][:1]})
        self.assertIn("release --on", out["impacts"][0]["note"])

    def test_wait_that_could_not_be_written_is_not_called_a_wait(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("impact_tool", os.path.join(TOOLS, "impact.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        with H.TempEnv():
            os.makedirs(config.STATE_DIR, exist_ok=True)
            save_json(config.SNAPSHOT_FILE, {"changes": [ch("notes/ledger"), ch("notes/ended", "종료")]})      # 답하는 사이에 끝남 · 빠짐
            out = {"what": "x", "impacts": [{"key": k, "effect": "wait", "until": "design", "confidence": 0.9, "why": "y"} for k in ("notes/ended", "notes/gone")]}
            m.apply(out, "notes/ledger", T0)
            self.assertEqual([(i["effect"], i["recorded"], bool(i["note"])) for i in out["impacts"]], [("notify", False, True)] * 2)
            self.assertEqual(waits.load()["waits"], {})
            root = os.path.join(config.STATE_DIR, "runs")
            for n in ("20250101-000000-impact", "20250102-000000-impact", "다른 것"):
                os.makedirs(os.path.join(root, n))
            for n in ("20250101-000000-impact", "다른 것"):
                os.utime(os.path.join(root, n), (T0 - 31 * 86400,) * 2)
            os.utime(os.path.join(root, "20250102-000000-impact"), (T0,) * 2)
            m.prune(root, T0)
            self.assertEqual(sorted(os.listdir(root)), ["20250102-000000-impact", "다른 것"])

    def test_no_candidates_no_call(self):
        self.snap([ch("notes/ledger", docs={"proposal": True}), ch("cust/secret", docs={"proposal": True})])
        code, out, _ = self.go(answer=self.ANSWER)
        self.assertEqual((code, out["impacts"], self.calls()), (0, [], []))

    def test_model_failure_writes_nothing(self):
        self.assertEqual(self.go("--apply", fail=True)[0], 1)
        self.assertEqual(self.go("--apply", answer="그냥 글")[0], 1)
        self.assertEqual(self.waits(), {})
        self.assertEqual(self.go(key="notes/none", answer={})[0], 2)


class WallsTest(unittest.TestCase):
    def test_same_room(self):
        w = walls.Walls([{"short": "cust", "customer_private": True}, {"short": "notes"}])
        self.assertTrue(w.same_room("notes/a", "board/b") and w.same_room("cust/a", "cust/b") and w.same_room("notes/a", None))
        self.assertFalse(w.same_room("cust/a", "notes/b") or w.same_room("notes/a", "cust/b") or w.same_room("cust/a", None))


@unittest.skipUnless(os.path.isfile(WATCH), "공용 감시 도구가 없음")
class WatchTest(ToolBase):
    def raw(self, path):
        with open(path, "rb") as f:
            return f.read()

    def test_release_line_reaches_the_watch(self):
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=self.state, CHANGEBOARD_ORCH="/nonexistent", HOME=self.root)
        log = os.path.join(self.root, "watch.out")      # 파이프로 받으면 Windows 에서 셸 아래 것이 붙잡고 있어 끝나지 않는다
        with open(log, "wb") as f:
            p = subprocess.Popen([H.BASH, WATCH], stdout=f, stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        try:
            time.sleep(1.5 if os.name != "nt" else 8)      # Windows 는 셸이 파이썬을 여럿 띄우는 데 더 걸린다
            self.run_tool("wait.py", "add", "notes/example", "--on", "notes/ledger", "--until", "design", "--why", "원장을 씀", "--what", "실제 테이블로 바뀜")
            self.run_tool("wait.py", "release", "notes/example", "--why", "채팅에서 설계 승인")
            for _ in range(60):
                if b"wait notes/example" in self.raw(log):
                    break
                time.sleep(0.5)
        finally:
            H.stop_group(p)
        p.wait(timeout=10)
        out = self.raw(log).decode()
        line = [x for x in out.splitlines() if x.startswith("change 보드: wait notes/example")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("이어서 진행", line[0])
        self.assertIn("실제 테이블로 바뀜", line[0])


if __name__ == "__main__":
    unittest.main()
