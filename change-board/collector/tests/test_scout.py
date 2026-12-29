"""(v1.14) 조사 큐(R-MMDD-NN) — scout.json · 시트 「조사」 탭 · 스냅숏 · 받은 사건 scout-request · scout-deepen · scout-adopt · scout-drop ·
역할 · 채택 → 새 요청(propose) → link-request 로 「change 만듦」 · 장부(주소 · 저장소 · 요약 지문).

임시 상태 폴더 · 가짜 시트 · 가짜 launchctl 로만 돈다.
"""
import json
import os
import subprocess
import sys
import unittest

import helpers as H
from changeboard import config, events, roles, scheduler, scout
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_SCOUT
from test_requests import PEOPLE, apply, ev

T0 = H.NOW       # 2026-12-05 21:00 한국 시각


class FakeRun:
    def __init__(self, code=0):
        self.calls, self.code = [], code

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        return subprocess.CompletedProcess(cmd, self.code, "", "")


def put_items(*fields, now=T0):
    with scout.locked():
        d = scout.load()
        out = [scout.add_item(d, f, now) for f in fields]
        scout.save(d)
    return [x["id"] for x in out]


def cand(title="새 에이전트 브라우저", kind="product", url="https://example.com/a", **kw):
    f = {"kind": kind, "title": title, "summary": "한 줄\n두 줄\n세 줄", "value": "improve", "why": "브라우저 작업이 나아짐",
         "capabilities": ["agent-browser"], "sources": [{"title": "발표 글", "url": url}]}
    f.update(kw)
    return f


class Base(unittest.TestCase):
    gate = None

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.repos = [{"short": "board", "repo": None, "paths": [os.path.join(self.env.root, "board")]},
                      {"short": "notes", "repo": "o/notes", "paths": [os.path.join(self.env.root, "notes")]}]
        self.kick = FakeRun()
        scout.kick_runner = self.kick
        self.logs = []

    def tearDown(self):
        scout.kick_runner = None
        self.env.__exit__()

    def round(self, rows, now=T0):
        proc = events.Processor(self.repos, [], now=now, log=self.logs.append, gate=self.gate)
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

    def item(self, num):
        return scout.load()["items"][num]


class QueueShapeTest(Base):
    def test_numbers_rows_order_and_storage(self):
        a, b, c = put_items(cand("가"), cand("나", url="https://example.com/b"), cand("다", url="https://example.com/c"))
        self.assertEqual((a, b, c), ("R-1205-01", "R-1205-02", "R-1205-03"))
        d = scout.load()
        d["items"][a]["status"] = scout.ST_REPORT
        d["items"][a]["report"] = "# 보고\n\n본문"
        d["items"][c]["status"] = scout.ST_DROP
        d["items"][c]["closedAt"] = "2026-12-05T21:00:00+09:00"
        scout.save(d)
        rows = scout.rows(scout.load(), T0)
        self.assertEqual([r[0] for r in rows], [a, b, c])             # 보고 있음 → 새로 → 버림
        self.assertEqual(scout.HEADER, HEADERS[TAB_SCOUT])
        r = dict(zip(scout.HEADER, rows[1]))
        self.assertEqual((r["갈래"], r["상태"], r["쓸모"], r["관련 기능"], r["출처"]),
                         ("신제품", "새로", "개선 — 브라우저 작업이 나아짐", "agent-browser", "발표 글 https://example.com/b"))
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(oct(os.stat(scout.path()).st_mode & 0o777), "0o600")
        # 닫힌 것(버림)은 30일 뒤 시트에서 빠지고 장부에는 남는다
        later = T0 + 31 * 86400
        self.assertEqual([r[0] for r in scout.rows(scout.load(), later)], [a, b])
        self.assertEqual(len(scout.load()["seen"]), 3)
        self.assertEqual(scout.public(scout.load(), T0)[0]["번호"], a)

    def test_long_report_is_cut_to_cell_limit(self):
        [a] = put_items(cand())
        d = scout.load()
        d["items"][a]["report"] = "가" * 60000
        scout.save(d)
        cell = scout.rows(scout.load(), T0)[0][scout.HEADER.index("보고")]
        self.assertLessEqual(len(cell), config.DOC_CELL_MAX)
        self.assertTrue(cell.endswith("…(잘림)"))

    def test_ledger_identity_is_literal_only(self):
        self.assertEqual(scout.norm_url("HTTPS://www.Example.com/a/?utm_source=x&id=3#top"), "https://example.com/a?id=3")
        self.assertEqual(scout.repo_of("https://github.com/Foo/Bar.git/tree/main"), "foo/bar")
        put_items(cand(url="https://github.com/acme/agent-kit"))
        d = scout.load()
        self.assertIsNotNone(scout.identity_hit(d, cand("이름만 다름", url="https://www.github.com/ACME/agent-kit/releases")))
        self.assertIsNotNone(scout.identity_hit(d, cand("주소 다름 · 요약 같음", url="https://other.example/x")))   # 요약 지문
        self.assertIsNone(scout.identity_hit(d, cand("다른 것", url="https://other.example/y", summary="전혀 다른 요약")))


class SheetTabTest(Base):
    def test_cycle_writes_scout_tab_and_snapshot(self):
        put_items(cand())
        client = H.FakeSheets()
        res = run_once([], sheet_client=client, now=T0, gh=_NoGh())      # 저장소 0개 — GitHub 을 부르지 않음
        self.assertIsNotNone(res)
        g = client.grid(TAB_SCOUT)
        self.assertEqual(g[0], scout.HEADER)
        self.assertEqual(g[1][0], "R-1205-01")
        with open(config.SNAPSHOT_FILE) as f:
            snap = json.load(f)
        self.assertEqual(snap["scout"][0]["제목"], "새 에이전트 브라우저")
        self.assertEqual(dict(client.grid("정보")[1:])["약속 판"], "1.44")


class _NoGh:
    """GitHub 을 부르지 않는 자리(저장소 0개)."""

    def __getattr__(self, name):
        raise AssertionError("GitHub 을 부르면 안 됨: " + name)


class EventsTest(Base):
    def test_request_creates_item_and_kicks_scout_job(self):
        text = "이 영상 보고 우리 라인업과 엮어 블로그로 써 줘\n\n첨부:\n- kind=audio mime=audio/mp4 회의 녹음.m4a https://drive.google.com/file/d/A1/view\n- 참고 글 https://example.com/post"
        rows = [ev("scout-request", "new", text)]
        self.round(rows)
        self.assertEqual(rows[0][6], "조사 요청 받음 — R-1205-01 · 조사 에이전트를 바로 깨움")
        # 조사 job 을 바로 깨움 — 맥은 launchctl kickstart gui/<uid>/<수집기 라벨>.scout(-k 없이)
        expect = scheduler.kick_cmd(scout.LABEL)
        if sys.platform == "darwin":
            self.assertEqual(expect, ["launchctl", "kickstart", "gui/%d/%s" % (os.getuid(), scout.LABEL)])
        self.assertEqual(self.kick.calls, [expect])
        it = self.item("R-1205-01")
        self.assertEqual((it["kind"], it["status"], it["title"]), ("request", "추가 조사 중", "이 영상 보고 우리 라인업과 엮어 블로그로 써 줘"))
        self.assertEqual([s["url"] for s in it["sources"]], ["https://drive.google.com/file/d/A1/view", "https://example.com/post"])
        self.assertEqual(it["sources"][0]["kind"], "audio")
        self.assertEqual(it["request"]["fp"], events.fingerprints(rows)[0])
        [line] = self.inbox()
        self.assertEqual((line["kind"], line["key"], line["status"]), ("scout-request", "R-1205-01", "추가 조사 중"))
        self.assertEqual(scout.rows(scout.load(), T0)[0][2], "요청")
        # 다시 돌아도 한 번만
        self.assertEqual(self.round(rows, T0 + 60), [])
        self.assertEqual(len(scout.load()["items"]), 1)

    def test_request_empty_bad_key_and_kick_failure(self):
        rows = [ev("scout-request", "new", ""), ev("scout-request", "R-1205-01", "글"), ev("scout-request", "new", "첨부 없는 글", at="2026-12-05T21:01:00+09:00")]
        self.kick.code = 113
        self.round(rows)
        self.assertEqual(rows[0][6], "실패: 요청 내용이 없음")
        self.assertEqual(rows[1][6], "실패: 조사 요청의 key 는 new")
        self.assertEqual(rows[2][6], "조사 요청 받음 — R-1205-01 · 매시 정각 확인 때 조사함(깨우지 못함)")

    def test_deepen_then_refusals(self):
        [a] = put_items(cand())
        rows = [ev("scout-deepen", a, "경쟁사 가격도 봐 주세요")]
        self.round(rows)
        self.assertEqual(rows[0][6], "추가 조사 받음 — 조사 에이전트를 바로 깨움")
        it = self.item(a)
        self.assertEqual(it["status"], "추가 조사 중")
        self.assertEqual(it["deepen"]["note"], "경쟁사 가격도 봐 주세요")
        self.assertEqual(it["log"][-1], "추가 조사 요청 · 2026-12-05 21:00 · po · 경쟁사 가격도 봐 주세요")
        again = [ev("scout-deepen", a, "", at="2026-12-05T21:05:00+09:00"), ev("scout-deepen", "R-1205-09"), ev("scout-deepen", "R-12x")]
        self.round(again)
        self.assertEqual([r[6] for r in again], ["거절: 이미 추가 조사 중(12-05 21:00)", "실패: 모르는 번호", "모르는 번호"])

    def test_adopt_change_goes_to_propose_and_links_to_change(self):
        [a] = put_items(cand())
        d = scout.load()
        d["items"][a].update(status=scout.ST_REPORT, report="# 보고\n\n## 무엇인가\n좋은 것")
        scout.save(d)
        rows = [ev("scout-adopt", a, "as=change\n이번 분기에")]
        self.round(rows)
        self.assertEqual(rows[0][6], "채택(새 기능) — 새 요청으로 넘김(저장소 배분 대기)")
        fp = events.fingerprints(rows)[0]
        [line] = self.inbox()
        self.assertEqual((line["kind"], line["key"], line["status"], line["result"], line["fp"], line["scout"], line["scoutAs"]),
                         ("propose", "auto", "received", "접수 — 저장소 배분 대기", fp, a, "change"))
        self.assertEqual((line["repo"], line["repoPath"], [r["short"] for r in line["repos"]]), (None, None, ["board", "notes"]))
        self.assertTrue(line["text"].startswith("새 기능 — 새 에이전트 브라우저\n"))
        self.assertIn("## 조사 보고(블로그 초안)", line["text"])
        self.assertIn("## 덧붙인 말\n이번 분기에", line["text"])
        self.assertEqual(line["attachments"], [{"name": "발표 글", "url": "https://example.com/a", "kind": "link"}])
        self.assertEqual(line["source"], "조사 · %s · po" % a)
        it = self.item(a)
        self.assertEqual((it["status"], it["adopt"]["as"], it["adopt"]["fp"]), ("채택", "change", fp))
        self.assertEqual(it["log"][-1], "채택 · 2026-12-05 21:00 · po · 새 기능 · 이번 분기에")
        # 오케스트레이터가 change 를 만들고 그 받은 사건 줄 지문으로 잇는다(new-change.sh --event-fp → link-request --add)
        self.assertEqual(events.link_request(fp, key=["notes/agent-browser-tabs"], add=True, now=T0)[0], 0)
        self.round(rows, T0 + 60)
        self.assertEqual(rows[0][6], "change 만듦 — notes/agent-browser-tabs")
        scout.cycle(T0 + 120)
        it = self.item(a)
        self.assertEqual((it["status"], it["change"]), ("change 만듦", ["notes/agent-browser-tabs"]))
        self.assertEqual(it["log"][-1], "change 만듦 · 2026-12-05 21:00 · notes/agent-browser-tabs")
        scout.cycle(T0 + 180)                                          # 한 번만
        self.assertEqual(sum(1 for x in self.item(a)["log"] if x.startswith("change 만듦")), 1)
        self.assertEqual(self.round([ev("scout-adopt", a, "as=demo", at="2026-12-05T22:00:00+09:00")])[0][1][0][1], "거절: 이미 change 만듦")

    def test_adopt_hard_problem_item_follows_the_root(self):
        """(v1.15) 난제 조사 항목(issue = 묶음 뿌리)을 채택(as=change) → 새 요청에 follows · 글에 「같은 이슈」, change 로 이어지면 같은 이슈 장부에."""
        from changeboard import issues
        [a] = put_items(cand())
        d = scout.load()
        d["items"][a].update(status=scout.ST_REPORT, issue="notes/paste-freeze", kind="rework")
        scout.save(d)
        gi = scout.HEADER.index("같은 이슈")                                           # (v1.16 뒤로 심각도 · 위반 칸이 붙음)
        self.assertEqual(scout.rows(scout.load(), T0)[0][gi], "notes/paste-freeze")     # 「조사」 탭 「같은 이슈」 칸
        self.assertEqual(gi, 13)
        rows = [ev("scout-adopt", a, "as=change")]
        self.round(rows)
        [line] = self.inbox()
        self.assertEqual((line["follows"], line["followsKind"]), ("notes/paste-freeze", "same-problem"))
        self.assertIn("조사 %s 채택" % a, line["followsWhy"])
        self.assertIn("## 같은 이슈\n같은 이슈 묶음 notes/paste-freeze 의 난제 해법이에요 — change 를 만들 때 `--follows notes/paste-freeze "
                      "--follows-kind same-problem`", line["text"])
        fp = events.fingerprints(rows)[0]
        self.assertEqual(events.link_request(fp, key=["notes/paste-freeze-fix"], add=True, now=T0)[0], 0)
        scout.cycle(T0 + 60)
        led = issues.load_follows()
        self.assertEqual((led["notes/paste-freeze-fix"]["follows"], led["notes/paste-freeze-fix"]["kind"], led["notes/paste-freeze-fix"]["source"]),
                         ("notes/paste-freeze", "same-problem", "scout"))
        self.assertEqual(self.item(a)["log"][-1], "같은 이슈 · 2026-12-05 21:01 · notes/paste-freeze-fix → 뿌리 notes/paste-freeze")
        # 데모 채택 · issue 없는 항목은 장부에 쓰지 않는다
        [b] = put_items(cand("데모", url="https://example.com/demo"))
        d = scout.load()
        d["items"][b].update(issue="notes/other")
        scout.save(d)
        rows = [ev("scout-adopt", b, "as=demo", at="2026-12-05T21:05:00+09:00")]
        self.round(rows)
        self.assertNotIn("follows", self.inbox()[-1])
        events.link_request(events.fingerprints(rows)[0], key=["notes/demo-x"], add=True, now=T0)
        scout.cycle(T0 + 120)
        self.assertNotIn("notes/demo-x", issues.load_follows())

    def test_adopt_demo_has_demo_header_and_qa_link(self):
        [a] = put_items(cand())
        rows = [ev("scout-adopt", a, "as=demo")]
        self.round(rows)
        self.assertEqual(rows[0][6], "채택(데모 · 예제) — 새 요청으로 넘김(저장소 배분 대기)")
        line = self.inbox()[0]
        self.assertTrue(line["text"].startswith("데모 · 예제 만들기 — 새 에이전트 브라우저\n"))
        self.assertIn("지금 있는 기능만으로 따라 할 수 있는 데모", line["text"])
        self.assertIn("마케팅 · 홍보 흐름(사람 승인)", line["text"])
        # 오케스트레이터가 질문 · 단순 작업으로 받으면(qa.py new --from-request)
        fp = events.fingerprints(rows)[0]
        self.assertTrue(events.request_known(fp))
        events.link_request_qa(fp, "Q-1205-07", "단순 작업", now=T0)
        scout.cycle(T0 + 60)
        it = self.item(a)
        self.assertEqual(it["status"], "채택")
        self.assertEqual(it["log"][-1], "단순 작업 Q-1205-07 으로 접수 · 2026-12-05 21:00")
        bad = [ev("scout-adopt", a, "as=later", at="2026-12-05T21:30:00+09:00")]
        self.round(bad)
        self.assertEqual(bad[0][6], "거절: 이미 채택")

    def test_drop_needs_reason_and_goes_to_ledger(self):
        [a, b] = put_items(cand(), cand("다른 것", url="https://example.com/z"))
        rows = [ev("scout-drop", a, "그냥"), ev("scout-drop", a, "reason=low\n우리 고객과 거리가 멀어요", at="2026-12-05T21:02:00+09:00")]
        self.round(rows)
        self.assertEqual(rows[0][6], "실패: 까닭 낱말이 없음(reason=known · irrelevant · low · dup · other)")
        self.assertEqual(rows[1][6], "버림 — 가치가 낮음")
        it = self.item(a)
        self.assertEqual((it["status"], it["drop"]["reason"]), ("버림", "low"))
        self.assertEqual(it["log"][-1], "버림 · 2026-12-05 21:02 · po · 까닭: 가치가 낮음 — 우리 고객과 거리가 멀어요")
        led = [e for e in scout.load()["seen"] if e["id"] == a][0]
        self.assertEqual((led["state"], led["reason"]), ("dropped", "가치가 낮음 — 우리 고객과 거리가 멀어요"))
        self.assertEqual(self.inbox()[-1]["kind"], "scout-drop")
        # 버린 것은 다시 받지 않는다
        again = [ev("scout-deepen", a, "", at="2026-12-05T21:10:00+09:00")]
        self.round(again)
        self.assertEqual(again[0][6], "거절: 이미 버림")
        self.assertEqual(self.item(b)["status"], "새로")


class RolesTest(Base):
    gate = roles.Gate(PEOPLE)

    def test_adopt_drop_are_po_deepen_request_anyone(self):
        [a] = put_items(cand())
        rows = [ev("scout-adopt", a, "as=change", who="ux@example.invalid"), ev("scout-drop", a, "reason=low", who="arch@example.invalid"),
                ev("scout-deepen", a, "", who="ux@example.invalid"), ev("scout-request", "new", "이것 좀", who="arch@example.invalid"),
                ev("scout-deepen", a, "", who="nobody@example.invalid")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "거절: 역할 없음(po)", "거절: 역할 없음(po)", "추가 조사 받음 — 조사 에이전트를 바로 깨움",
            "조사 요청 받음 — R-1205-02 · 조사 에이전트를 바로 깨움", "거절: 역할 없음(po 또는 uiux 또는 architect)"])
        self.assertEqual(self.item(a)["deepen"]["by"], "민서")
        self.assertEqual(roles.KIND_ROLES["scout-adopt"], ("po",))


class DryRunTest(Base):
    def test_dry_run_changes_nothing(self):
        [a] = put_items(cand())
        before = scout.load()
        out = []
        proc = events.Processor(self.repos, [], now=T0, log=lambda *x: None, dry_run=True, out=out.append, gate=roles.Gate(None, set()))
        for kind, key, text in (("scout-deepen", a, ""), ("scout-adopt", a, "as=demo"), ("scout-drop", a, "reason=dup"), ("scout-request", "new", "글")):
            proc.run([ev(kind, key, text)])
        self.assertEqual(scout.load(), before)
        self.assertEqual(self.kick.calls, [])
        self.assertTrue(any("scout.json" in x for x in out))


if __name__ == "__main__":
    unittest.main()
