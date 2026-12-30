"""사이트 등록은 임시 장부와 가상 계정만 사용해 검증한다."""
from unittest.mock import patch

import test_requests as R
from changeboard import events, roles, queues
from test_maintenance import CS, BOTH, PO, SALES, EVENT, NOTICE as MAINTENANCE

NOTICE = "review=none\n\n[site-registration] " + EVENT


def notice(text=NOTICE, who=CS, key="auto", kind="propose", at="T"):
    return R.ev(kind, key, text, who=who, at=at)


class SiteRegistrationTest(R.ProcessorBase):
    def setUp(self):
        super().setUp()
        self.gate = roles.Gate({
            CS: {"roles": ["cs"]}, PO: {"roles": ["po"]},
            BOTH: {"roles": ["po", "sales", "cs"]}, SALES: {"roles": ["sales"]},
        })

    def test_cs_only_and_distinct_notice_namespaces(self):
        rows = [notice(who=PO), notice(who=SALES), notice(), notice(MAINTENANCE),
                notice("일반 요청", who=PO)]
        self.round(rows)
        self.assertEqual([r[6] for r in rows[:2]], ["거절: 역할 없음(cs)"] * 2)
        self.assertEqual([r[6] for r in rows[2:]], [events.RESULT_AUTO] * 3)
        site, maintenance, ordinary = self.inbox()
        self.assertEqual(site["siteRegistration"], {"eventId": EVENT})
        self.assertEqual((site["kind"], site["key"], site["who"], site["text"]),
                         ("propose", "auto", CS, NOTICE.split("\n\n")[1]))
        self.assertEqual((site["repo"], site["review"], site["attachments"]), (None, False, []))
        self.assertNotIn("maintenance", site)
        self.assertNotIn("siteRegistration", maintenance)
        self.assertNotIn("siteRegistration", ordinary)

    def test_strict_raw_cells_even_for_dual_role(self):
        rows = [notice(text, who=BOTH) for text in (
            NOTICE + "\n", " " + NOTICE, NOTICE.replace("none", "plan"), NOTICE.upper(),
            NOTICE.replace(EVENT, EVENT.upper()), NOTICE.replace("\n", "\r\n"),
            NOTICE.split("\n\n")[1], NOTICE[:-1], NOTICE + "a", NOTICE + "\n정보",
            NOTICE + "\n\n첨부:\n- file https://example.invalid/example", MAINTENANCE + NOTICE,
        )]
        rows += [notice(key="board", who=BOTH), notice(key="auto ", who=BOTH),
                 notice(kind="PROPOSE", who=BOTH), notice(kind="feedback", key="board/x", who=BOTH)]
        self.round(rows)
        self.assertTrue(all(r[6].startswith("거절") for r in rows))
        self.assertEqual(self.inbox(), [])

    def test_owner_sales_local_never_authorize(self):
        for i, owners in enumerate(({CS}, set())):
            p = events.Processor(self.repos, [], gate=roles.Gate(None, owners))
            writes = p.run([notice(at=str(i))])
            self.assertEqual(writes[0][1][0][1], "거절: 역할 없음(cs)")
        p = events.Processor(self.repos, [], gate=self.gate)
        local = dict(id="a1", at="T", who=BOTH, key="auto", kind="propose", text=NOTICE)
        p.run([], sales_rows=[notice(who=BOTH)], local=[local])
        self.assertEqual(len(p.events["processed"]), 2)
        self.assertTrue(all(r["result"].startswith("거절") for r in p.events["processed"].values()))
        self.assertEqual(p.inbox, [])

    def test_retry_requires_new_event_id_even_after_failure(self):
        rows = [notice(), notice(), notice(who=BOTH, at="T2")]
        self.round(rows)
        self.assertEqual(events.link_request(self.inbox()[0]["fp"], fail="temporary")[0], 0)
        rows += [notice(at="T3"), notice(NOTICE.replace(EVENT, "0" * 16))]
        self.round(rows)
        self.assertTrue(all(r[6].startswith("중복") for r in rows[1:4]))
        self.assertEqual(self.round(rows), [])
        self.assertEqual([r["siteRegistration"]["eventId"] for r in self.inbox()], [EVENT, "0" * 16])

    def test_recover_only_missing_rows_after_interrupted_append(self):
        append = queues.append_inbox

        def interrupt(lines):
            append(lines[:1])
            raise OSError("interrupted")

        rows = [notice(), notice(NOTICE.replace(EVENT, "1" * 16))]
        with patch.object(queues, "append_inbox", interrupt), self.assertRaises(OSError):
            self.round(rows)
        self.round(rows)
        self.assertEqual(self.round(rows), [])
        self.assertEqual([r["siteRegistration"]["eventId"] for r in self.inbox()], [EVENT, "1" * 16])
