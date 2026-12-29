"""(v1.20) 요청 장부 · 시트 「요청」 탭 — 채팅 · 음성 요청(add-request) · 대시보드 새 요청(지문) · 되살리기 도구 · new-change.sh 패치.

임시 상태 폴더(CHANGEBOARD_STATE_DIR) · 임시 git 저장소 · 가짜 시트로만 돈다. 실제 운영 시트 · 이 맥의 장부는 건드리지 않는다.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

import helpers as H
import collect
from changeboard import config, events, people, reqledger, textutil
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, QUEUE_TABS, TABS, TAB_REQUESTS, load_json, save_json

T0 = H.NOW            # 2026-12-05 21:00 한국 시각
BOARD_ROOT = os.path.dirname(config.COLLECTOR_DIR)
COLLECT = os.path.join(config.COLLECTOR_DIR, "collect.py")
BACKFILL = os.path.join(BOARD_ROOT, "tools", "backfill-requests.py")
COMMON_SCRIPT = os.environ.get("CHANGEBOARD_NEW_CHANGE_BASE") or os.path.join(os.path.dirname(os.path.dirname(config.COLLECTOR_DIR)), ".claude", "tools", "change", "new-change.sh")


def proposal(request, source, when="2026-12-05 10:30", po=False, title="제목"):
    quoted = "\n".join("> " + x if x else ">" for x in request.split("\n"))
    return ("# %s\n\n## 요청\n\n%s\n\n- 받은 때: %s · 받은 곳: %s\n%s- 유형: 개선\n\n## Why\n\n이유\n\n## What Changes\n\n- 바꿈\n"
            % (title, quoted, when, source, (textutil.PO_REQUEST_LINE + "\n") if po else ""))


def ledger():
    return (load_json(config.requests_file(), {}) or {}).get("requests") or {}


class Base(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        config.ensure_dirs()

    def tearDown(self):
        self.env.__exit__()


class ParseTest(unittest.TestCase):
    def test_source_via(self):
        sv = textutil.source_via
        self.assertEqual(sv("채팅"), ("채팅", ""))
        self.assertEqual(sv("음성 · V-1219-04"), ("음성", "V-1219-04"))
        self.assertEqual(sv("음성 V-1219-04"), ("음성", "V-1219-04"))
        self.assertEqual(sv("대시보드 · 민서"), ("대시보드", "민서"))
        self.assertEqual(sv("대시보드"), ("대시보드", ""))
        self.assertEqual(sv("조사 · R-1209-01 · 검토자"), ("조사", "R-1209-01 · 검토자"))
        self.assertEqual(sv("화면 녹화(채팅 방)"), ("그 밖", "화면 녹화(채팅 방)"))
        self.assertEqual(sv(""), ("그 밖", ""))
        self.assertEqual(sv(None), ("그 밖", ""))

    def test_parse_quote_and_machine_lines(self):
        p = reqledger.parse(proposal("첫 줄\n\n둘째 문단 a@b.example 로 알려 주세요", "음성 · V-1219-04", "2026-12-19 17:31", po=True))
        self.assertEqual(p["text"], "첫 줄\n\n둘째 문단 [메일 가림] 로 알려 주세요")    # 인용 표시는 떼고 메일은 가림
        self.assertEqual(p["sentAt"], "2026-12-19T17:31:00+09:00")
        self.assertEqual((p["via"], p["detail"], p["po"]), ("음성", "V-1219-04", True))
        self.assertNotIn("유형", p["text"])                                              # 기계 줄은 원문이 아님

    def test_nested_quote(self):
        p = reqledger.parse(proposal("> 겹친 인용\n> (음성 질문 · V-1219-04)", "채팅"))
        self.assertEqual(p["text"], "겹친 인용\n(음성 질문 · V-1219-04)")

    def test_no_request_section(self):
        self.assertIsNone(reqledger.parse("# 제목\n\n## Why\n\n이유\n"))
        self.assertIsNone(reqledger.parse("# 제목\n\n## 요청\n\n> 글\n\n## Why\n"))     # 받은 때 줄 없음

    def test_long_text_is_cut(self):
        p = reqledger.parse(proposal("가" * 3000, "채팅"))
        self.assertEqual(len(p["text"]), reqledger.TEXT_MAX)
        self.assertTrue(p["text"].endswith("…"))


class AddTest(Base):
    def add(self, prop, *keys, **kw):
        return reqledger.add(prop, list(keys), now=T0, **kw)

    def test_chat_gets_c_number_and_po(self):
        code, msg, rid = self.add(proposal("휴지통을 만들어 주세요", "채팅", "2026-12-19 09:10"), "notes/trash")
        self.assertEqual((code, rid), (0, "C-1219-01"))
        item = ledger()["C-1219-01"]
        self.assertEqual((item["via"], item["by"], item["keys"], item["key"], item["from"]), ("채팅", "PO", ["notes/trash"], "notes/trash", "new-change"))
        self.assertEqual(item["sentAt"], "2026-12-19T09:10:00+09:00")
        self.assertEqual(item["text"], "휴지통을 만들어 주세요")
        self.assertIn("넣음: C-1219-01", msg)

    def test_same_text_same_day_stacks_keys(self):
        prop = proposal("두 저장소에 걸친 요청", "채팅", "2026-12-19 09:10")
        self.add(prop, "notes/a")
        code, msg, rid = self.add(proposal("두 저장소에 걸친 요청", "채팅", "2026-12-19 11:00"), "board/b")
        self.assertEqual((code, rid), (0, "C-1219-01"))
        self.assertEqual(ledger()["C-1219-01"]["keys"], ["notes/a", "board/b"])
        self.assertIn("덧붙임", msg)
        # 다른 글 → 다음 번호, 다른 날 같은 글 → 그날 번호
        self.assertEqual(self.add(proposal("다른 요청", "채팅", "2026-12-19 12:00"), "notes/c")[2], "C-1219-02")
        self.assertEqual(self.add(proposal("두 저장소에 걸친 요청", "채팅", "2026-12-20 08:00"), "notes/d")[2], "C-1220-01")

    def test_voice_uses_intake_number(self):
        code, _, rid = self.add(proposal("요청 탭에 남게", "음성 · V-1219-04", "2026-12-19 17:31", po=True), "board/ledger")
        self.assertEqual((code, rid), (0, "V-1219-04"))
        self.assertEqual(ledger()["V-1219-04"]["by"], "PO")
        # 같은 접수 번호로 다른 글의 change — 같은 요청에 쌓임
        self.assertEqual(self.add(proposal("나눠 쓴 둘째", "음성 · V-1219-04", "2026-12-19 17:40", po=True), "board/ledger-2")[2], "V-1219-04")
        self.assertEqual(ledger()["V-1219-04"]["keys"], ["board/ledger", "board/ledger-2"])

    def test_voice_without_po_line_has_no_requester(self):
        self.add(proposal("mcp 로 온 것", "음성 · V-1219-09", "2026-12-19 18:00"), "board/x")
        self.assertEqual(ledger()["V-1219-09"]["by"], "")

    def test_voice_without_intake_number_is_e(self):
        """접수 번호 없는 음성 요청은 V- 를 스스로 매기지 않는다(음성 앞단의 번호 공간과 부딪치지 않게) — E-."""
        code, _, rid = self.add(proposal("번호 없는 음성", "음성", "2026-12-19 18:00", po=True), "board/y")
        self.assertEqual((code, rid), (0, "E-1219-01"))
        self.assertEqual((ledger()["E-1219-01"]["via"], ledger()["E-1219-01"]["by"]), ("음성", "PO"))
        # 뒤에 음성 앞단이 V-1219-01 을 매긴 다른 요청이 와도 합쳐지지 않는다
        self.assertEqual(self.add(proposal("다른 음성 요청", "음성 · V-1219-01", "2026-12-19 18:05", po=True), "board/z")[2], "V-1219-01")
        self.assertEqual(ledger()["V-1219-01"]["keys"], ["board/z"])

    def test_other_sources(self):
        self.assertEqual(self.add(proposal("후속", "대시보드 · 민서", "2026-12-19 10:00"), "notes/f")[2], "D-1219-01")
        self.assertEqual(ledger()["D-1219-01"]["by"], "민서")
        self.assertEqual(self.add(proposal("녹화", "화면 녹화(채팅 방)", "2026-12-19 10:00"), "notes/g")[2], "E-1219-01")
        self.assertEqual(self.add(proposal("이름 줌", "채팅", "2026-12-19 10:00"), "notes/h", requester="하윤")[2], "C-1219-01")
        self.assertEqual(ledger()["C-1219-01"]["by"], "하윤")

    def test_idempotent_and_linked_elsewhere(self):
        prop = proposal("한 번만", "채팅", "2026-12-19 09:10")
        self.add(prop, "notes/a")
        before = json.dumps(ledger(), sort_keys=True)
        code, msg, rid = self.add(prop, "notes/a")
        self.assertEqual((code, rid), (0, "C-1219-01"))
        self.assertIn("이미 있음", msg)
        self.assertEqual(json.dumps(ledger(), sort_keys=True), before)
        # 대시보드 새 요청(지문)으로 이미 이은 key 는 건너뜀
        data = load_json(config.requests_file(), {})
        data["requests"]["ab" * 20] = {"at": "x", "repo": "auto", "key": "notes/z", "keys": ["notes/z"]}
        save_json(config.requests_file(), data)
        code, msg, rid = self.add(proposal("다른 글", "채팅", "2026-12-19 09:30"), "notes/z")
        self.assertEqual((code, rid), (0, None))
        self.assertIn("이미 다른 요청에 있음: notes/z(abababab…)", msg)
        self.assertNotIn("C-1219-02", ledger())

    def test_bad_inputs(self):
        self.assertEqual(self.add(proposal("글", "채팅"), "nokey")[0], 2)
        self.assertEqual(self.add("# 없음\n", "notes/a")[0], 2)
        self.assertEqual(self.add(proposal("글", "채팅"), "notes/a", rid="X-1")[0], 2)
        self.assertEqual(ledger(), {})

    def test_explicit_id_and_dry_run(self):
        self.add(proposal("첫 글", "채팅", "2026-12-19 09:10"), "notes/a")
        code, msg, rid = self.add(proposal("나눠 쓴 글", "채팅", "2026-12-19 09:20"), "notes/b", rid="C-1219-01", dry_run=True)
        self.assertEqual((code, rid), (0, "C-1219-01"))
        self.assertTrue(msg.startswith("(dry-run) 덧붙임"))
        self.assertEqual(ledger()["C-1219-01"]["keys"], ["notes/a"])       # dry-run 은 쓰지 않음
        self.add(proposal("나눠 쓴 글", "채팅", "2026-12-19 09:20"), "notes/b", rid="C-1219-01")
        self.assertEqual(ledger()["C-1219-01"]["keys"], ["notes/a", "notes/b"])

    def test_cli(self):
        path = os.path.join(self.root, "proposal.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(proposal("채팅 요청", "채팅", "2026-12-19 09:10"))
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(collect.main(["add-request", "--proposal", path, "--key", "notes/a,board/b"]), 0)
            self.assertEqual(collect.main(["add-request", "--proposal", path, "--key", "bad key"]), 2)
            self.assertEqual(collect.main(["add-request", "--proposal", path + ".none", "--key", "notes/a"]), 2)
        self.assertIn("넣음: C-1219-01 → notes/a · board/b", out.getvalue())
        self.assertEqual(ledger()["C-1219-01"]["keys"], ["notes/a", "board/b"])

    def test_old_readers_ignore_number_keys(self):
        """옛 수집기 · 지금 수집기의 지문 쪽 셈(처리 결과 · 사람 통계 · 조사 채택)은 번호 열쇠를 건너뛴다."""
        self.add(proposal("채팅 요청", "채팅", "2026-12-19 09:10"), "notes/a")
        ctx = people.Context(requests=ledger())
        self.assertEqual(ctx.requester_of, {})
        self.assertEqual(events.Processor([], [], now=T0).requests.get("C-1219-01", {}).get("keys"), ["notes/a"])


class RowsTest(Base):
    def setUp(self):
        super().setUp()
        self.fp1, self.fp2, self.fp3 = "1" * 40, "2" * 40, "3" * 40
        self.processed = {
            self.fp1: {"at": "2026-12-19T07:28:00+09:00", "kind": "propose", "key": "auto", "fp": self.fp1, "row": 5, "by": "검토자",
                       "sentAt": "2026-12-19T07:27:09+09:00", "result": "접수 — 저장소 배분 대기"},
            self.fp2: {"at": "2026-12-19T08:00:00+09:00", "kind": "propose", "key": "notes", "fp": self.fp2, "row": 6, "by": "민서",
                       "sentAt": "2026-12-19T07:59:00+09:00", "result": "접수 — change 로 만드는 중"},
            self.fp3: {"at": "2026-12-13T05:31:00+09:00", "kind": "scout-adopt", "key": "R-1213-06", "fp": self.fp3, "row": 4, "by": "검토자",
                       "sentAt": "2026-12-13T05:31:06+09:00", "result": "채택(개선) — 새 요청으로 넘김(저장소 배분 대기)"},
            "4" * 40: {"at": "2026-12-19T08:00:00+09:00", "kind": "accept", "key": "notes/x", "fp": "4" * 40, "result": "병합됨"},
        }
        self.inbox = [
            {"kind": "propose", "fp": self.fp1, "source": "대시보드 · 검토자", "text": "", "sentAt": "2026-12-19T07:27:09+09:00",
             "attachments": [{"kind": "audio", "name": "음성", "url": "https://drive.google.com/file/d/A/view"}]},
            {"kind": "propose", "fp": self.fp2, "source": "대시보드 · 민서", "text": "목록이 느려요 po@example.invalid", "sentAt": "x"},
            {"kind": "propose", "fp": self.fp3, "source": "조사 · R-1213-06 · 검토자", "text": "조사에서 채택한 글", "scout": "R-1213-06"},
        ]
        self.reqs = {
            self.fp1: {"at": "x", "repo": "auto", "key": "notes/voice-a", "keys": ["notes/voice-a", "board/voice-b"]},
            self.fp3: {"at": "x", "repo": "auto", "key": "notes/scouted", "keys": ["notes/scouted"]},
            "V-1219-04": {"id": "V-1219-04", "via": "음성", "source": "음성 · V-1219-04", "sentAt": "2026-12-19T17:31:00+09:00", "by": "PO",
                          "text": "요청 탭에 남게", "keys": ["board/ledger"], "key": "board/ledger"},
            "C-1219-01": {"id": "C-1219-01", "via": "채팅", "source": "채팅", "sentAt": "2026-12-19T09:10:00+09:00", "by": "PO",
                          "text": "채팅 요청", "keys": ["notes/trash"], "key": "notes/trash"},
            "E-1219-01": {"id": "E-1219-01", "via": "그 밖", "source": "화면 녹화(채팅 방)", "sentAt": "2026-12-19T10:00:00+09:00", "by": "",
                          "text": "녹화", "keys": ["notes/rec"], "key": "notes/rec"},
            "C-1101-01": {"id": "C-1101-01", "via": "채팅", "source": "채팅", "sentAt": "2025-11-01T09:00:00+09:00", "by": "PO",
                          "text": "1년 넘은 것", "keys": ["notes/old"]},
        }
        self.now = 1797670800      # 2026-12-19 18:00 한국 시각

    def test_rows_merge_dashboard_and_direct(self):
        rows = reqledger.rows(self.reqs, self.processed, self.inbox, now=self.now)
        by_text = {r[4]: dict(zip(reqledger.HEADER, r)) for r in rows}
        self.assertEqual([r[1] for r in rows], sorted([r[1] for r in rows], reverse=True))      # 받은 때 늦은 것부터
        self.assertNotIn("1년 넘은 것", by_text)                                                   # KEEP_DAYS 밖
        v = by_text["요청 탭에 남게"]
        self.assertEqual((v["번호"], v["받은 곳"], v["요청자"], v["change"], v["결과"]),
                         ("V-1219-04", "음성 · V-1219-04", "PO", "board/ledger", "change 만듦 — board/ledger"))
        c = by_text["채팅 요청"]
        self.assertEqual((c["번호"], c["받은 곳"], c["요청자"]), ("C-1219-01", "채팅", "PO"))
        e = by_text["녹화"]
        self.assertEqual((e["받은 곳"], e["요청자"]), ("화면 녹화(채팅 방)", ""))
        d = by_text["(글 없음 — 첨부 음성 1)"]
        self.assertEqual((d["번호"], d["받은 곳"], d["요청자"], d["change"], d["결과"]),
                         ("", "대시보드", "검토자", "notes/voice-a\nboard/voice-b", "change 만듦 — notes/voice-a · board/voice-b"))
        m = by_text["목록이 느려요 [메일 가림]"]                                                   # 메일 주소는 가림
        self.assertEqual((m["요청자"], m["change"], m["결과"]), ("민서", "", "접수 — change 로 만드는 중"))
        s = by_text["조사에서 채택한 글"]
        self.assertEqual((s["받은 곳"], s["요청자"], s["결과"]), ("조사 · R-1213-06", "검토자", "change 만듦 — notes/scouted"))
        self.assertEqual(len(rows), 6)                                                              # accept 줄 · 1년 넘은 것 빠짐
        self.assertEqual(reqledger.public(rows)[0]["번호"], rows[0][0])

    def test_names_mapping(self):
        rows = reqledger.rows(self.reqs, self.processed, self.inbox, now=self.now, names=lambda n: {"민서": "김민서"}.get(n, n))
        self.assertIn("김민서", [r[3] for r in rows])
        self.assertIn("PO", [r[3] for r in rows])                                                   # PO 는 이름 맞추기를 거치지 않음


class RunOnceTest(Base):
    """run_once 끝까지: 「요청」 탭이 만들어지고(보호) 장부를 비추며, 바뀔 때만 다시 쓴다. 스냅숏 requests 도."""

    def setUp(self):
        super().setUp()
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]}]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        self.logs = []

    def tearDown(self):
        self.gh.__exit__()
        self.gitsb.__exit__()
        super().tearDown()

    def test_tab_and_snapshot(self):
        self.assertIn(TAB_REQUESTS, TABS)
        self.assertIn(TAB_REQUESTS, QUEUE_TABS)
        self.assertEqual(HEADERS[TAB_REQUESTS], ["번호", "받은 때", "받은 곳", "요청자", "요청", "change", "결과"])
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(self.client.grid(TAB_REQUESTS), [HEADERS[TAB_REQUESTS]])                 # 비었어도 탭은 만든다
        self.assertTrue(self.client.sheets[TAB_REQUESTS]["protected"])
        reqledger.add(proposal("채팅 요청", "채팅", "2026-12-05 20:50"), ["board/x"], now=T0)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        g = self.client.grid(TAB_REQUESTS)
        self.assertEqual(g[1], ["C-1205-01", "2026-12-05T20:50:00+09:00", "채팅", "PO", "채팅 요청", "board/x", "change 만듦 — board/x"])
        snap = load_json(config.SNAPSHOT_FILE, {})
        self.assertEqual(snap["requests"][0]["번호"], "C-1205-01")
        # 대시보드 새 요청 → 접수 → link-request 로 이으면 같은 탭에 「change 만듦」
        self.client.append_event("2026-12-05T21:01:00+09:00", "po@example.invalid", "board", "propose", "review=none\n\n대시보드 요청")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 120)
        g = self.client.grid(TAB_REQUESTS)
        self.assertEqual([(r[2], r[4], r[6]) for r in g[1:]],
                         [("대시보드", "대시보드 요청", "접수 — change 로 만드는 중"), ("채팅", "채팅 요청", "change 만듦 — board/x")])
        with open(config.inbox_file(), encoding="utf-8") as f:
            fp = [json.loads(x) for x in f if x.strip()][-1]["fp"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(collect.main(["link-request", "--fp", fp, "--key", "board/y"]), 0)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 180)
        self.assertEqual(self.client.grid(TAB_REQUESTS)[1][5:], ["board/y", "change 만듦 — board/y"])

    def test_broken_ledger_keeps_tab(self):
        reqledger.add(proposal("채팅 요청", "채팅", "2026-12-05 20:50"), ["board/x"], now=T0)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(len(self.client.grid(TAB_REQUESTS)), 2)
        orig = reqledger.cycle
        reqledger.cycle = lambda *a, **k: (_ for _ in ()).throw(ValueError("깨짐"))
        try:
            run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 7 * 3600)   # 통째로 다시 쓰는 회차라도
        finally:
            reqledger.cycle = orig
        self.assertEqual(len(self.client.grid(TAB_REQUESTS)), 2)                                    # 못 읽은 회차는 탭을 지우지 않음
        self.assertTrue(any("요청 장부 읽기 실패" in x for x in self.logs))


class PeopleViaTest(unittest.TestCase):
    def test_voice_is_one_branch(self):
        ctx = people.Context()
        self.assertEqual(people.requester_of({"key": "board/a"}, {"source": "음성 · V-1219-04"}, ctx), ("음성", "음성"))
        self.assertEqual(people.requester_of({"key": "board/b"}, {"source": "음성 · V-1219-07"}, ctx), ("음성", "음성"))
        self.assertEqual(people.requester_of({"key": "board/c"}, {"source": "채팅"}, ctx), ("채팅", "채팅"))
        self.assertEqual(people.requester_of({"key": "board/d"}, {"source": "화면 녹화(채팅 방)"}, ctx), ("화면 녹화(채팅 방)", "그 밖"))


class BackfillTest(Base):
    """tools/backfill-requests.py — 스냅숏의 그날 change 가운데 채팅 · 음성 요청만, 보이기만(기본) · --apply · 두 번 돌려도 같음."""

    def setUp(self):
        super().setUp()
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        base = os.path.join(self.repo, "openspec", "changes")
        specs = [("chat-a", "채팅", "2026-12-19 09:10", "채팅 요청 A"), ("voice-b", "음성 · V-1219-04", "2026-12-19 17:31", "음성 요청 B"),
                 ("dash-c", "대시보드 · 민서", "2026-12-19 10:00", "대시보드 요청 C"), ("old-d", "채팅", "2026-12-18 09:00", "어제 요청 D")]
        changes = []
        for name, src, when, text in specs:
            H.write(os.path.join(base, name, "proposal.md"), proposal(text, src, when, po=src.startswith("음성")))
            changes.append({"key": "board/" + name, "name": name, "repoShort": "board", "createdAt": when.replace(" ", "T") + ":00+09:00",
                            "where": {"worktree": None, "branch": "main"}, "stage": "구현 중"})
        changes.append({"key": "board/gone", "name": "gone", "repoShort": "board", "createdAt": "2026-12-19T11:00:00+09:00",
                        "where": {"worktree": None, "branch": "feat/gone"}, "stage": "버림"})
        self.snap = os.path.join(self.root, "snap.json")
        save_json(self.snap, {"generatedAt": "2026-12-19T18:00:00+09:00", "changes": changes})
        self.repos_file = os.path.join(self.root, "repos.json")
        with open(self.repos_file, "w") as f:
            json.dump({"repos": [{"short": "board", "repo": None, "paths": [self.repo]}]}, f)

    def tearDown(self):
        self.gitsb.__exit__()
        super().tearDown()

    def run_tool(self, *extra):
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR)
        return subprocess.run([sys.executable, BACKFILL, "--snapshot", self.snap, "--repos", self.repos_file] + list(extra),
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)

    def test_dry_run_then_apply_then_again(self):
        p = self.run_tool("--date", "2026-12-19")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("board/chat-a", p.stdout)
        self.assertIn("넣음: C-1219-01", p.stdout)
        self.assertIn("넣음: V-1219-04", p.stdout)
        self.assertNotIn("board/dash-c", p.stdout)                 # 받은 곳이 대시보드 — 기본 갈래(채팅 · 음성) 밖
        self.assertNotIn("board/old-d", p.stdout)                  # 다른 날
        self.assertIn("board/gone", p.stdout)                      # proposal 을 못 찾은 것은 까닭과 함께
        self.assertIn("넣을 것 2", p.stdout)
        self.assertEqual(ledger(), {})                             # 보이기만
        p = self.run_tool("--date", "2026-12-19", "--apply")
        self.assertEqual(p.returncode, 0, p.stderr)
        got = ledger()
        self.assertEqual(sorted(got), ["C-1219-01", "V-1219-04"])
        self.assertEqual(got["C-1219-01"]["from"], "backfill")
        self.assertEqual(got["V-1219-04"]["keys"], ["board/voice-b"])
        before = json.dumps(got, sort_keys=True)
        p = self.run_tool("--date", "2026-12-19", "--apply")
        self.assertIn("넣을 것 0", p.stdout)
        self.assertEqual(json.dumps(ledger(), sort_keys=True), before)

    def test_since_and_via(self):
        p = self.run_tool("--since", "2026-12-18", "--via", "채팅,대시보드", "--apply")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(sorted(ledger()), ["C-1218-01", "C-1219-01", "D-1219-01"])
        self.assertEqual(self.run_tool("--via", "엉뚱").returncode, 2)


def _patched_script(root):
    """작업 공간의 new-change.sh — 있고 openspec 이 있을 때만."""
    return COMMON_SCRIPT if os.path.isfile(COMMON_SCRIPT) and shutil.which("openspec") else None


class NewChangePatchTest(Base):
    """new-change.sh — --event-fp 없이 만들면 요청 장부에 한 줄, --event-fp 면 예전처럼 link-request, --no-ledger 는 남기지 않음."""

    def setUp(self):
        super().setUp()
        self.script = _patched_script(self.root)
        if not self.script:
            self.skipTest("new-change.sh · openspec CLI · patch 가운데 없는 것이 있음")
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.repo = H.make_repo(self.root, "notes")
        H.commit_all(self.repo, "main")
        self.repos_file = os.path.join(self.root, "repos.json")
        with open(self.repos_file, "w") as f:
            json.dump({"repos": [{"short": "notes", "repo": None, "paths": [self.repo]}]}, f)
        self.req = os.path.join(self.root, "req.txt")
        with open(self.req, "w", encoding="utf-8") as f:
            f.write("휴지통을 만들어 주세요.\n둘째 줄\n")
        self.envv = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR,
                         CHANGEBOARD_REPOS=self.repos_file, CHANGEBOARD_COLLECT="")

    def tearDown(self):
        self.gitsb.__exit__()
        super().tearDown()

    def run_script(self, name, *extra):
        args = [H.BASH, self.script, "--repo", self.repo, "--name", name, "--title", "휴지통", "--request-file", self.req,
                "--base", "main", "--board", COLLECT] + list(extra)
        return subprocess.run(args, env=self.envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)

    def test_chat_goes_to_ledger(self):
        p = self.run_script("trash-a")
        self.assertEqual(p.returncode, 0, p.stderr)
        got = ledger()
        rid = [k for k in got if k.startswith("C-")][0]
        self.assertEqual(got[rid]["keys"], ["notes/trash-a"])
        self.assertEqual((got[rid]["via"], got[rid]["by"], got[rid]["text"]), ("채팅", "PO", "휴지통을 만들어 주세요.\n둘째 줄"))
        self.assertIn("넣음: %s → notes/trash-a" % rid, p.stdout)
        # 같은 요청 글로 둘째 change → 같은 번호에 쌓임
        p = self.run_script("trash-b")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(ledger()[rid]["keys"], ["notes/trash-a", "notes/trash-b"])

    def test_voice_requester_and_request_id(self):
        p = self.run_script("voice-a", "--source", "음성 · V-1219-04", "--po-request", "--requester", "하윤")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((ledger()["V-1219-04"]["by"], ledger()["V-1219-04"]["po"]), ("하윤", True))
        p = self.run_script("voice-b", "--request-id", "V-1219-04")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(ledger()["V-1219-04"]["keys"], ["notes/voice-a", "notes/voice-b"])
        self.assertEqual(self.run_script("bad-id", "--request-id", "Q-1219-01").returncode, 2)
        self.assertEqual(self.run_script("bad-who", "--requester", "a@b.example").returncode, 2)

    def test_no_ledger_and_event_fp(self):
        p = self.run_script("quiet", "--no-ledger")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(ledger(), {})
        rows = [["2026-12-05T21:00:00+09:00", "po@example.invalid", "notes", "propose", "review=none\n\n휴지통", "", ""]]
        proc = events.Processor(config.load_repos(self.repos_file), [], now=T0)
        proc.run(rows)
        proc.save()
        fp = events.fingerprints(rows)[0]
        p = self.run_script("from-dash", "--event-fp", fp)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(ledger(), {fp: ledger()[fp]})                  # 대시보드 요청은 지문 열쇠 하나만(번호 열쇠 없음)
        self.assertEqual(ledger()[fp]["keys"], ["notes/from-dash"])

    def test_old_collector_is_skipped_with_hint(self):
        d = os.path.join(self.root, "old-collector")                   # add-request 를 모르는 수집기(약칭 찾기는 되게 changeboard 는 그대로)
        os.makedirs(d)
        os.symlink(os.path.join(config.COLLECTOR_DIR, "changeboard"), os.path.join(d, "changeboard"))
        old = os.path.join(d, "collect.py")
        with open(old, "w") as f:
            f.write("import sys\nsys.exit(0)\n")
        args = [H.BASH, self.script, "--repo", self.repo, "--name", "old-board", "--title", "t", "--request-file", self.req,
                "--base", "main", "--board", old]
        p = subprocess.run(args, env=self.envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("요청 장부(약속 v1.20 add-request)를 모름", p.stderr)
        self.assertEqual(ledger(), {})


if __name__ == "__main__":
    unittest.main()
