"""(v1.23) 영업 연결 — sales 역할 · propose `연결:` 묶음 · proposal 연결 줄 · 시트 「연결」 탭 · 끝까지 한 바퀴(받은 사건 → inbox → change → 종료 → 연결 탭).

시트 · 드라이브는 가짜(helpers.FakeSheets). 고객은 지어낸 ID(CU-0007 등)만 — 이름 · 연락처는 어디에도 없다.
"""
import io
import json
import os
import unittest
from contextlib import redirect_stdout

import helpers as H
import test_requests as R
import collect
from changeboard import config, events, links, roles, textutil
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_EVENTS, TAB_LINKS, TAB_ROLES, TAB_SALES_EVENTS

PEOPLE = {"po@example.com": {"name": "하윤", "roles": ["po"]},
          "arch@example.com": {"name": "도현", "roles": ["architect"]},
          "sales@example.com": {"name": "영업B", "roles": ["sales"]}}
BLOCK = "연결:\n- 고객=CU-0007 이슈=IS-0123 영업기회=OP-0031 유형=개발"


class ParseLinkTest(unittest.TestCase):
    def test_block_before_attachments(self):
        t = "review=none\n\n모바일에서 문서가 열리지 않아요\n\n" + BLOCK + "\n\n첨부:\n- 메모 https://x.example/m"
        p = events.parse_propose(t)
        self.assertEqual(p["text"], "모바일에서 문서가 열리지 않아요")
        self.assertEqual(p["link"], {"customer": "CU-0007", "issue": "IS-0123", "opportunity": "OP-0031", "kind": "개발"})
        self.assertEqual([a["url"] for a in p["attachments"]], ["https://x.example/m"])

    def test_block_after_attachments_and_alone(self):
        p = events.parse_propose("review=none\n\n글\n\n첨부:\n- https://x.example/a\n\n" + BLOCK)
        self.assertEqual((p["text"], p["link"]["issue"], len(p["attachments"])), ("글", "IS-0123", 1))
        p = events.parse_propose("review=none\n\n글\n\n" + BLOCK)
        self.assertEqual(p["text"], "글")

    def test_only_exact_ids_count(self):
        # ID 꼴이 정확하지 않으면 버린다(뜻을 읽지 않음). 고객 · 이슈 둘 다 없으면 link 없음 — 묶음은 뗀다
        p = events.parse_propose("review=none\n\n글\n\n연결:\n- 고객=cu-7 이슈=IS-12 영업기회=OP-0001")
        self.assertIsNone(p["link"])
        self.assertEqual(p["text"], "글")
        p = events.parse_propose("review=none\n\n글\n\n연결:\n- 고객=CU-0007 유형=데모")
        self.assertEqual(p["link"], {"customer": "CU-0007", "kind": "데모"})
        p = events.parse_propose("review=none\n\n글\n\n연결:\n- 고객=CU-0007 유형=아무거나")
        self.assertEqual(p["link"]["kind"], "개발")

    def test_not_a_block(self):
        # 앞에 빈 줄이 없거나 항목이 아닌 줄이 섞이면 글의 일부
        p = events.parse_propose("review=none\n글\n연결:\n- 고객=CU-0007")
        self.assertIsNone(p["link"])
        self.assertIn("연결:", p["text"])
        p = events.parse_propose("review=none\n\n글\n\n연결:\n그냥 줄")
        self.assertIsNone(p["link"])

    def test_no_link_is_none(self):
        self.assertIsNone(events.parse_propose("review=none\n\n글")["link"])


class ProposalLineTest(unittest.TestCase):
    def test_line_roundtrip(self):
        line = textutil.link_line("CU-0007", "OP-0031", "IS-0123")
        self.assertEqual(line, "- 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123")
        prop = "# t\n\n## 요청\n\n> 글\n\n- 받은 때: 2026-12-20 10:00 · 받은 곳: 영업 · 영업B\n%s\n\n## Why\n" % line
        self.assertEqual(textutil.parse_link(prop), {"customer": "CU-0007", "opportunity": "OP-0031", "issue": "IS-0123"})
        self.assertEqual(textutil.parse_link("## 요청\n\n- 고객: CU-0007\n"), {"customer": "CU-0007"})
        self.assertIsNone(textutil.parse_link("## 요청\n\n- 고객: 가나정밀\n"))     # 이름은 ID 가 아님
        self.assertIsNone(textutil.parse_link("## 요청\n\n> 글\n"))
        self.assertIsNone(textutil.parse_link("## Why\n\n- 고객: CU-0007\n"))       # 「## 요청」 밖은 읽지 않음


class SalesRoleTest(R.ProcessorBase):
    """(v1.23) 영업 담당은 「영업 받은 사건」 탭으로만 — 그 탭은 영업 권한(propose · feedback)으로만 처리하고, 공장 탭의 영업 줄은 거절한다."""

    def setUp(self):
        super().setUp()
        self.gate = roles.Gate(PEOPLE)

    def round_sales(self, rows, sales_rows, now=R.T0):
        proc = events.Processor(self.repos, self.changes, now=now, log=self.logs.append, gate=self.gate)
        writes = proc.run(rows, sales_rows=sales_rows)
        proc.save()
        return writes

    def test_sales_tab_only_propose_and_feedback_whoever_signs(self):
        text = "review=none\n\n로그인이 느려요\n\n" + BLOCK
        sales = [R.ev("propose", "board", text, who="sales@example.com"),
                 R.ev("feedback", "board/x", "좋아요", who="sales@example.com", at="T2"),
                 R.ev("accept", "board/x", who="sales@example.com", at="T3"),
                 R.ev("accept", "board/x", who="po@example.com", at="T4"),            # 「누가」에 PO 를 써도
                 R.ev("approve", "board/x", "doc=proposal", who="po@example.com", at="T5"),
                 R.ev("drop", "board/x", who="po@example.com", at="T6"),
                 R.ev("video", "board/x", "만들어", who="sales@example.com", at="T7"),
                 R.ev("hold", "board/x", who="arch@example.com", at="T8"),
                 R.ev("propose", "board", "review=none\n\n글", who="nobody@example.com", at="T9")]
        writes = self.round_sales([], sales)
        res = [w[1][0][1] for w in writes]
        self.assertEqual(res[0], "접수 — change 로 만드는 중")
        self.assertEqual(res[1], "의견으로 받음 — O-1205-01 · AI 가 읽는 중")   # 연결 줄이 없는 change 에도 받는다(PO 결정 「일단은 다 남길 수 있음」) — (v1.47) 의견으로
        self.assertEqual(res[2:8], ["거절: 영업 탭은 propose · feedback 만 받음"] * 6)
        self.assertEqual(res[8], "거절: 역할 없음(「역할」 탭에 sales 등을 등록해야 함)")
        self.assertTrue(all(w[0].startswith("'영업 받은 사건'!F") for w in writes))

    def test_sales_lines_on_the_factory_tab_are_refused(self):
        text = "review=none\n\n로그인이 느려요\n\n" + BLOCK
        rows = [R.ev("propose", "board", text, who="sales@example.com"),
                R.ev("feedback", "board/x", "좋아요", who="sales@example.com", at="T2"),
                R.ev("accept", "board/x", who="sales@example.com", at="T3"),
                R.ev("propose", "board", "review=none\n\n글", who="po@example.com", at="T4")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 역할 없음(po 또는 uiux 또는 architect)"] * 2 + ["거절: 역할 없음(po)", "접수 — change 로 만드는 중"])

    def test_same_line_in_both_tabs_is_two_events_and_sales_tab_is_never_po(self):
        line = lambda: R.ev("propose", "board", "review=none\n\n글\n\n" + BLOCK, who="po@example.com")
        self.round_sales([line()], [line()])
        ib = self.inbox()
        self.assertEqual(len(ib), 2)                                   # 지문이 탭마다 달라 섞이지 않는다
        self.assertEqual([x["po"] for x in ib], [True, False])         # 영업 탭은 영업 권한으로만 — PO 가 써도 승인을 건너뛰지 않는다
        self.assertEqual(ib[1]["source"], "영업 · 하윤")

    def test_inbox_carries_link_and_not_po(self):
        self.round_sales([], [R.ev("propose", "board", "review=none\n\n로그인이 느려요\n\n" + BLOCK, who="sales@example.com")])
        ib = self.inbox()[0]
        self.assertEqual(ib["link"], {"customer": "CU-0007", "issue": "IS-0123", "opportunity": "OP-0031", "kind": "개발"})
        self.assertFalse(ib["po"])                       # 영업 담당은 PO 가 아니다 — proposal 승인이 필요하다(v1.18)
        self.assertEqual(ib["source"], "영업 · 영업B")    # 이름만(메일 주소 아님)
        self.assertEqual(ib["text"], "로그인이 느려요")

    def test_po_propose_without_link_unchanged(self):
        self.round([R.ev("propose", "board", "review=none\n\n글", who="po@example.com")])
        ib = self.inbox()[0]
        self.assertNotIn("link", ib)
        self.assertTrue(ib["po"])
        self.assertEqual(ib["source"], "대시보드 · 하윤")

    def test_cs_only_account_cannot_send_dev_work_but_sales_plus_cs_can(self):
        gate = roles.Gate({"c@example.com": {"name": "현장", "roles": ["cs"]}, "bot@example.com": {"name": "오케", "roles": ["sales", "cs"]}})
        self.assertIsNotNone(gate.check("c@example.com", roles.SALES_KIND_ROLES["propose"])[0])
        self.assertIsNone(gate.check("bot@example.com", roles.SALES_KIND_ROLES["propose"])[0])

    def test_role_header_and_columns(self):
        self.assertEqual(roles.HEADER[roles.SALES_COL], "sales — 영업 담당")
        self.assertEqual(roles.HEADER[roles.CS_COL], "cs — 현장 · CS 담당")
        r = roles.parse_rows([["s@example.com", "", False, False, False, True]])
        self.assertEqual(r["people"]["s@example.com"]["roles"], ["sales"])
        r = roles.parse_rows([["p@example.com", "", True, False, False]])
        self.assertEqual(r["people"]["p@example.com"]["roles"], ["po"])


def change_doc(root, name, line, stage_archive=None):
    H.write_change(root, name, "로그인 느림 고치기", archive_date=stage_archive)
    prop = os.path.join(root, "openspec/changes/%s/proposal.md" % name)
    if stage_archive:
        prop = os.path.join(root, "openspec/changes/archive/%s-%s/proposal.md" % (stage_archive, name))
    with open(prop, encoding="utf-8") as f:
        body = f.read()
    with open(prop, "w", encoding="utf-8") as f:
        f.write(body.replace("받은 곳: 채팅\n", "받은 곳: 영업 · 영업B\n" + line + "\n"))


class LinksTabTest(unittest.TestCase):
    def test_entries_and_states(self):
        ch = [{"key": "board/a", "title": "A", "stage": "구현 중", "updatedAt": "2026-12-20T10:00:00+09:00",
               "link": {"customer": "CU-0007", "issue": "IS-0123"}, "videos": []},
              {"key": "board/b", "title": "B", "stage": "종료", "updatedAt": "2026-12-20T11:00:00+09:00",
               "archivedAt": "2026-12-20T10:55:00+09:00", "link": {"customer": "CU-0007", "opportunity": "OP-0031", "issue": "IS-0124"},
               "videos": [{"id": "abc", "label": "데모"}]},
              {"key": "board/c", "title": "C", "stage": "버림", "updatedAt": "2026-12-19T10:00:00+09:00", "link": {"issue": "IS-0125"}},
              {"key": "board/d", "title": "D", "stage": "종료", "updatedAt": "t"}]            # 연결 없음 → 줄 없음
        rows = links.rows(ch)
        self.assertEqual([r[3] for r in rows], ["board/b", "board/a", "board/c"])
        self.assertEqual(rows[0], ["IS-0124", "CU-0007", "OP-0031", "board/b", "B", "종료", "반영됨", "2026-12-20T10:55:00+09:00", "abc",
                                   "2026-12-20T11:00:00+09:00"])
        self.assertEqual([r[6] for r in rows], ["반영됨", "진행 중", "버림"])
        self.assertEqual(rows[1][7], "")           # 반영 전엔 반영 시각이 비어 있다
        self.assertEqual(len(HEADERS[TAB_LINKS]), len(rows[0]))


class RoundTripLinkTest(R.ProcessorBase):
    """받은 사건(sales 가 보낸 propose) → inbox(link) → new-change 가 쓴 proposal 연결 줄 → 「연결」 탭(진행 중) → archive → 반영됨."""

    def setUp(self):
        super().setUp()
        self.repos = self.repos[:1]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        # 「역할」 탭을 미리 채운다(사람이 고치는 탭)
        self.run_at(R.T0)
        self.client.append_event("2026-12-20T10:00:00+09:00", "sales@example.com", "board", "propose", "review=none\n\n로그인이 느려요\n\n" + BLOCK,
                                 tab=TAB_SALES_EVENTS)

    def tearDown(self):
        self.gh.__exit__()
        super().tearDown()

    def run_at(self, now):
        return run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=now)

    def links_grid(self):
        return self.client.grid(TAB_LINKS)

    def test_flow(self):
        # 1) 시트의 「역할」 탭에 sales 줄을 넣는다(체크 = 참)
        cells = self.client.sheets[TAB_ROLES]["cells"]
        for c, v in enumerate(["sales@example.com", "영업B", False, False, False, True], start=1):
            cells[(2, c)] = v
        self.run_at(R.T0 + 60)
        ev = self.client.grid(TAB_SALES_EVENTS)
        self.assertEqual(ev[1][6], "접수 — change 로 만드는 중")
        ib = [x for x in self.inbox() if x["kind"] == "propose"][0]
        self.assertEqual(ib["link"]["issue"], "IS-0123")
        self.assertEqual(self.links_grid(), [HEADERS[TAB_LINKS]])         # change 가 아직 없음 — 머리글만
        # 2) 오케스트레이터가 new-change.sh --link 로 만든 change(연결 줄이 proposal 에 있음)
        wt = os.path.join(self.root, "wt-l")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/l", wt)
        change_doc(wt, "l", textutil.link_line("CU-0007", "OP-0031", "IS-0123"))
        self.run_at(R.T0 + 120)
        g = self.links_grid()
        self.assertEqual(len(g), 2)
        row = dict(zip(HEADERS[TAB_LINKS], g[1]))
        self.assertEqual((row["이슈 ID"], row["고객 ID"], row["key"], row["상태"], row["반영 시각"]), ("IS-0123", "CU-0007", "board/l", "진행 중", ""))
        self.assertNotIn("sales@example.com", json.dumps(g, ensure_ascii=False))
        snap = json.load(open(config.SNAPSHOT_FILE, encoding="utf-8"))
        self.assertEqual(snap["links"][0]["issue"], "IS-0123")
        self.assertEqual([c["link"] for c in snap["changes"] if c["key"] == "board/l"][0]["issue"], "IS-0123")


if __name__ == "__main__":
    unittest.main()


class CsSiteLinkTest(unittest.TestCase):
    """(CS) `연결:` 묶음의 사이트=ST-nnnn — CS 오케스트레이터의 「개발로 보내기」가 사이트 ID 를 싣는다. 모양만 본다."""

    def test_site_is_read_with_exact_shape(self):
        p = events.parse_propose("review=none\n\n글\n\n연결:\n- 고객=CU-0007 사이트=ST-0003 유형=개발")
        self.assertEqual(p["link"], {"customer": "CU-0007", "site": "ST-0003", "kind": "개발"})

    def test_site_alone_is_enough(self):
        p = events.parse_propose("review=none\n\n글\n\n연결:\n- 사이트=ST-0003")
        self.assertEqual(p["link"], {"site": "ST-0003", "kind": "개발"})
        self.assertEqual(p["text"], "글")

    def test_bad_site_dropped(self):
        p = events.parse_propose("review=none\n\n글\n\n연결:\n- 고객=CU-0007 사이트=ST-3")
        self.assertEqual(p["link"], {"customer": "CU-0007", "kind": "개발"})
        p = events.parse_propose("review=none\n\n글\n\n연결:\n- 사이트=st-0003")
        self.assertIsNone(p["link"])

    def test_proposal_line_round_trip(self):
        line = textutil.link_line("CU-0007", None, None, "ST-0003")
        self.assertEqual(line, "- 고객: CU-0007 · 사이트: ST-0003")
        self.assertEqual(textutil.parse_link("## 요청\n" + line + "\n"), {"customer": "CU-0007", "site": "ST-0003"})
        self.assertEqual(textutil.link_line("CU-0007", "OP-0031", "IS-0123"), "- 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123")   # 기존 꼴 그대로
