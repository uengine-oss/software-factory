"""가상 시트 행과 임시 장부로 유지보수 사건의 권한, 형식 및 재접수를 확인한다."""
import helpers as H
import test_requests as R
from changeboard import events, roles
from changeboard.runner import run_once
from changeboard.sheet import TAB_EVENTS, TAB_ROLES

CS = "cs@example.invalid"
PO = "po@example.invalid"
BOTH = "both@example.invalid"
SALES = "sales@example.invalid"
CASE = "MC-0123456789abcdef"
EVENT = "fedcba9876543210"
NOTICE = "review=none\n\n[maintenance-case] " + CASE + " " + EVENT


def notice(text=NOTICE, who=CS, key="auto", kind="propose", at="T"):
    return R.ev(kind, key, text, who=who, at=at)


class MaintenanceTest(R.ProcessorBase):
    def setUp(self):
        super().setUp()
        self.gate = roles.Gate({
            CS: {"roles": ["cs"]}, PO: {"roles": ["po"]},
            BOTH: {"roles": ["po", "sales", "cs"]}, SALES: {"roles": ["sales"]},
        })

    def test_general_proposals_unchanged(self):
        rows = [notice(who=PO), notice(who=SALES), notice("일반 개발"), notice(), notice("일반 개발", who=PO)]
        self.round(rows)
        self.assertTrue(all(r[6].startswith("거절") for r in rows[:3]))
        self.assertEqual([r[6] for r in rows[3:]], [events.RESULT_AUTO] * 2)
        mc, regular = self.inbox()
        self.assertEqual(mc["maintenance"], {"caseId": CASE, "eventId": EVENT})
        self.assertEqual((mc["kind"], mc["key"], mc["who"], mc["text"]), ("propose", "auto", CS, NOTICE.split("\n\n")[1]))
        self.assertEqual((mc["repo"], mc["po"], mc["review"], mc["attachments"]), (None, False, False, []))
        self.assertNotIn("maintenance", regular)
        self.assertTrue(regular["po"])

    def test_exact_form_only_including_dual_role(self):
        rows = [notice(text, who=BOTH) for text in (
            NOTICE + "\n", " " + NOTICE, NOTICE.replace("none", "plan"), NOTICE.upper(),
            NOTICE.split("\n\n")[1], NOTICE[:-1], NOTICE + "f", NOTICE.replace(CASE, CASE.upper()),
            NOTICE + "\n\n첨부:\n- file https://example.invalid/example", NOTICE + "\n사이트 정보",
        )]
        rows += [notice(key="board", who=BOTH), notice(kind="PROPOSE", who=BOTH)]
        self.round(rows)
        self.assertTrue(all(r[6].startswith("거절") for r in rows))
        self.assertEqual(self.inbox(), [])

    def test_no_owner_fallback_even_when_roles_missing(self):
        for i, owners in enumerate(({CS}, set())):
            self.gate = roles.Gate(None, owners)
            rows = [notice(at=str(i))]
            self.round(rows)
            self.assertEqual(rows[0][6], "거절: 역할 없음(cs)")
        self.assertEqual(self.inbox(), [])

    def test_sales_and_local_paths_never_authorize(self):
        p = events.Processor(self.repos, [], gate=self.gate)
        local = dict(id="a1", at="T", who=BOTH, key="auto", kind="propose", text=NOTICE)
        p.run([], sales_rows=[notice(who=BOTH)], local=[local])
        self.assertEqual(len(p.events["processed"]), 2)
        self.assertTrue(all(r["result"].startswith("거절") for r in p.events["processed"].values()))
        self.assertEqual(p.inbox, [])

    def test_retry_same_batch_and_after_restart(self):
        rows = [notice(), notice(), notice(who=BOTH, at="T2")]
        self.round(rows)
        self.assertTrue(all(r[6].startswith("중복") for r in rows[1:]))
        other_case = NOTICE.replace(CASE, "MC-" + "0" * 16)
        other_event = NOTICE.replace(EVENT, "1" * 16)
        rows += [notice(at="T3"), notice(other_case), notice(other_event)]
        self.round(rows)
        self.assertTrue(rows[3][6].startswith("중복"))
        self.assertEqual(self.round(rows), [])
        self.assertEqual([r["text"] for r in self.inbox()], [s.split("\n\n")[1] for s in (NOTICE, other_case, other_event)])

    def test_sheet_role_and_replay_across_collector_runs(self):
        client = H.FakeSheets()

        def collect(offset):
            run_once(self.repos[:1], sheet_client=client, log=self.logs.append, now=H.NOW + offset)

        with H.FakeGh(self.root, {"live": {}}):
            collect(0)
            cells = client.sheets[TAB_ROLES]["cells"]
            cells[(2, 1)], cells[(2, 7)] = CS, True
            client.append_event("T1", CS, "auto", "propose", NOTICE)
            collect(60)
            client.append_event("T2", CS, "auto", "propose", NOTICE)
            collect(120)
            cells[(2, 7)], cells[(2, 3)] = False, True
            client.append_event("T3", CS, "auto", "propose", NOTICE.replace(EVENT, "0" * 16))
            collect(180)
        results = [row[6] for row in client.grid(TAB_EVENTS)[1:]]
        self.assertEqual(results[0], events.RESULT_AUTO)
        self.assertTrue(results[1].startswith("중복"))
        self.assertEqual(results[2], "거절: 역할 없음(cs)")
        self.assertEqual([line["maintenance"] for line in self.inbox()], [{"caseId": CASE, "eventId": EVENT}])
