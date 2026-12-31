"""(v1.3) 역할 — 「역할」 탭 읽기 · 처음 한 번 채우기(그 뒤로는 덮지 않음) · 사건 종류마다 필요한 역할 · domain_edit.

시트 · 드라이브는 가짜 클라이언트(helpers.FakeSheets)로만. 메일 주소는 지어낸 example.com 주소만 쓴다.
"""
import json
import unittest

import helpers as H
import test_requests as R
from changeboard import config, roles
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TABS, SheetSync, TAB_EVENTS, TAB_ROLES, save_json

PEOPLE = {"po@example.com": {"name": "하윤", "roles": ["po"]},
          "ux@example.com": {"name": "", "roles": ["uiux"]},
          "arch@example.com": {"name": "도현", "roles": ["architect"]}}


class ParseTest(unittest.TestCase):
    def test_parse_rows(self):
        vals = [["Ha-Yoon@Example.com", " 하윤 ", True, False, False],
                ["min-seo@example.com", "", "TRUE", "true", "FALSE"],      # 보이는 글로 읽어도
                ["", "", "", "", ""],                                     # 빈 줄
                ["no-at-sign", "", True, True, True],                     # @ 없음 → 건너뜀
                ["do-hyun@example.com", "도현"],                           # 역할 없음 → 건너뜀
                ["ha-yoon@example.com", "", False, False, True]]          # 같은 사람 두 줄 → 합침
        r = roles.parse_rows(vals)
        self.assertEqual(r["people"], {"ha-yoon@example.com": {"name": "하윤", "roles": ["po", "architect"]},
                                       "min-seo@example.com": {"name": "", "roles": ["po", "uiux"]}})
        self.assertEqual(r["skipped"], 2)
        self.assertEqual(roles.parse_rows([]), {"people": {}, "skipped": 0})

    def test_seed_rows_and_header(self):
        self.assertEqual(roles.seed_rows({"b@example.com", "a@example.com"}),
                         [["a@example.com", "", True, True, True], ["b@example.com", "", True, True, True]])
        self.assertEqual(roles.HEADER, ["이메일", "이름(선택)", "po — 프로덕트 오너", "uiux — UI/UX 담당", "architect — 아키텍트", "sales — 영업 담당", "cs — 현장 · CS 담당"])

    def test_domain_edit_flag(self):
        self.assertFalse(roles.domain_edit_on(None))
        self.assertFalse(roles.domain_edit_on({"spreadsheetId": "x"}))     # 기본 꺼짐
        self.assertFalse(roles.domain_edit_on({"domain_edit": "true"}))    # 참 · 거짓 값만
        self.assertTrue(roles.domain_edit_on({"domain_edit": True}))


class GateTest(unittest.TestCase):
    def setUp(self):
        self.g = roles.Gate(PEOPLE)

    def test_permission_per_kind(self):
        want = {"accept": (1, 0, 0), "drop": (1, 0, 0), "hold": (1, 0, 0), "unhold": (1, 0, 0),
                "propose": (1, 1, 1), "feedback": (1, 1, 1)}                # (po, uiux, architect)
        for kind, oks in want.items():
            for who, ok in zip(("po@example.com", "ux@example.com", "arch@example.com"), oks):
                err, _ = self.g.check(who, roles.KIND_ROLES[kind])
                self.assertEqual(err is None, bool(ok), (kind, who))
        self.assertEqual(self.g.check("ux@example.com", roles.KIND_ROLES["accept"]), ("거절: 역할 없음(po)", None))

    def test_docs(self):
        self.assertEqual(roles.DOC_ROLES, {"proposal": ("po",), "spec": ("po", "uiux"), "design": ("architect",)})
        self.assertEqual(roles.DOC_GROUP, {"proposal": "PO", "spec": "비즈니스", "design": "아키텍트"})
        self.assertEqual(self.g.check("ux@example.com", roles.DOC_ROLES["spec"]), (None, "uiux"))
        self.assertEqual(self.g.check("po@example.com", roles.DOC_ROLES["spec"]), (None, "po"))
        self.assertEqual(self.g.check("arch@example.com", roles.DOC_ROLES["spec"])[0], "거절: 역할 없음(po 또는 uiux)")

    def test_member_and_names(self):
        self.assertIsNone(self.g.member("PO@Example.com"))
        self.assertEqual(self.g.member("x@example.com"), "거절: 역할 없음(po 또는 uiux 또는 architect)")
        self.assertEqual(self.g.name_of("arch@example.com"), "도현")
        self.assertEqual(self.g.name_of("ux@example.com"), "ux")          # 이름이 없으면 @ 앞

    def test_owners_fallback(self):
        g = roles.Gate({}, {"po@example.com"})
        self.assertFalse(g.by_roles)
        self.assertEqual(g.check("po@example.com", roles.KIND_ROLES["accept"]), (None, "po"))
        self.assertEqual(g.check("x@example.com", roles.DOC_ROLES["design"])[0], "거절: 허용되지 않은 계정")
        self.assertEqual(roles.Gate({}, set()).check("x@example.com", ("po",)), (None, "po"))   # 둘 다 없으면 누구나(옛 동작)


class KindPermissionEventsTest(R.ProcessorBase):
    def setUp(self):
        super().setUp()
        self.gate = roles.Gate(PEOPLE)

    def test_rows(self):
        rows = [R.ev("hold", "board/x", who="ux@example.com"), R.ev("hold", "board/x", who="po@example.com", at="T2"),
                R.ev("unhold", "board/x", who="arch@example.com", at="T3"),
                R.ev("propose", "board", "review=none\n\n글", who="arch@example.com", at="T4"),
                R.ev("feedback", "board/x", "좋아요", who="ux@example.com", at="T5"),
                R.ev("drop", "board/x", who="ux@example.com", at="T6"),
                R.ev("accept", "board/x", who="arch@example.com", at="T7"),
                R.ev("hold", "board/y", who="nobody@example.com", at="T8")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "거절: 역할 없음(po)", "보류함", "거절: 역할 없음(po)", "접수 — change 로 만드는 중",
            "의견으로 받음 — O-1205-01 · AI 가 읽는 중", "거절: 역할 없음(po)", "거절: 역할 없음(po)",      # (v1.47) UI/UX 의 말은 의견
            "거절: 역할 없음(po 또는 uiux 또는 architect)"])
        self.assertEqual(next(x for x in self.inbox() if x["kind"] == "propose")["source"], "대시보드 · 도현")    # 역할 탭의 이름(메일 주소가 아님)


class RolesSheetTest(unittest.TestCase):
    """run_once 끝까지: owners.json 으로 「역할」 탭을 처음 한 번 채우고, 사람이 고친 뒤로는 덮지 않고 읽기만."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        repo = H.make_repo(self.root, "board")
        H.commit_all(repo, "main")
        self.repos = [{"short": "board", "repo": None, "paths": [repo]}]
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        self.client = H.FakeSheets()
        self.logs = []
        save_json(config.owners_file(), {"owners": ["Owner@Example.com"]})

    def tearDown(self):
        self.gh.__exit__()
        self.gitsb.__exit__()
        self.env.__exit__()

    def run_at(self, now):
        return run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=now)

    def test_seed_once_then_read_only(self):
        self.run_at(H.NOW)
        self.assertEqual(self.client.grid(TAB_ROLES), [HEADERS[TAB_ROLES], ["owner@example.com", "", True, True, True, "", ""]])   # F 열 sales · G 열 cs 는 비움
        self.assertTrue(self.client.sheets[TAB_ROLES]["protected"])
        self.assertEqual(self.client.sheets[TAB_ROLES]["protectDesc"], "시트 주인만 고침(역할 데이터베이스)")
        # 사람이 고침: 주인은 po 만 남기고, 새 사람 하나(uiux)
        cells = self.client.sheets[TAB_ROLES]["cells"]
        cells[(2, 4)], cells[(2, 5)] = False, False
        for j, v in enumerate(["ux@example.com", "민서", False, True, False]):
            cells[(3, j + 1)] = v
        self.client.append_event("T1", "ux@example.com", "board/x", "hold", "")
        self.client.append_event("T2", "owner@example.com", "board/x", "hold", "")
        self.client.append_event("T3", "ux@example.com", "board", "propose", "review=none\n\n새 기능")
        self.run_at(H.NOW + 60)
        self.run_at(H.NOW + config.FULL_RESYNC_SEC + 120)                # 통째로 다시 쓰는 회차에도
        self.assertEqual(self.client.grid(TAB_ROLES)[1:], [["owner@example.com", "", True, False, False, "", ""],
                                                           ["ux@example.com", "민서", False, True, False, "", ""]])   # 덮지 않음
        self.assertEqual([r[6] for r in self.client.grid(TAB_EVENTS)[1:]],
                         ["거절: 역할 없음(po)", "보류함", "접수 — change 로 만드는 중"])
        self.assertIn("UNFORMATTED_VALUE", self.client.renders)            # 체크박스는 값 그대로 읽음
        self.assertFalse(any("@" in m for m in self.logs))                 # 로그에 메일 주소를 쓰지 않음
        self.assertFalse(any(c[0].startswith("drive_") for c in self.client.calls))   # domain_edit 기본 꺼짐

    def test_old_sheet_gets_sales_column_once(self):
        """(v1.22) v1.21 까지 만든 시트(F 열 없음) — 머리글 한 칸과 체크박스만 더하고, 사람이 넣은 줄은 건드리지 않는다."""
        self.run_at(H.NOW)
        cells = self.client.sheets[TAB_ROLES]["cells"]
        cells.pop((1, 6), None)                                            # 옛 시트처럼 F1 이 없음
        st = json.load(open(config.SHEET_STATE_FILE, encoding="utf-8"))
        st["tabs"][TAB_ROLES].pop("salesCol", None)
        save_json(config.SHEET_STATE_FILE, st)
        self.run_at(H.NOW + config.HEARTBEAT_SEC + 60)                     # 쓸 게 있는 회차(심장박동)에 prepare 가 돈다
        self.assertEqual(self.client.grid(TAB_ROLES)[0][5], "sales — 영업 담당")
        self.assertEqual(self.client.grid(TAB_ROLES)[1][:5], ["owner@example.com", "", True, True, True])
        n = len(self.client.calls)
        self.run_at(H.NOW + 2 * config.HEARTBEAT_SEC + 120)                # 한 번만
        self.assertFalse(any(c[0] == "batch_update" and c[1] == ["setDataValidation"] for c in self.client.calls[n:]))

    def test_old_sheet_gets_cs_column_once(self):
        """(v1.24) F 열(sales)까지 있는 시트 — G 열 cs 머리글 한 칸과 체크박스만 더하고 사람이 넣은 줄은 건드리지 않는다."""
        self.run_at(H.NOW)
        cells = self.client.sheets[TAB_ROLES]["cells"]
        cells.pop((1, 7), None)                                            # G1 이 없는 옛 시트
        st = json.load(open(config.SHEET_STATE_FILE, encoding="utf-8"))
        st["tabs"][TAB_ROLES].pop("csCol", None)
        save_json(config.SHEET_STATE_FILE, st)
        self.run_at(H.NOW + config.HEARTBEAT_SEC + 60)
        self.assertEqual(self.client.grid(TAB_ROLES)[0][6], "cs — 현장 · CS 담당")
        self.assertEqual(self.client.grid(TAB_ROLES)[1][:5], ["owner@example.com", "", True, True, True])
        n = len(self.client.calls)
        self.run_at(H.NOW + 2 * config.HEARTBEAT_SEC + 120)                # 한 번만
        self.assertFalse(any(c[0] == "batch_update" and c[1] == ["setDataValidation"] for c in self.client.calls[n:]))

    def test_cs_role_is_read_from_column_g(self):
        r = roles.parse_rows([["c@example.com", "", False, False, False, False, True]])
        self.assertEqual(r["people"]["c@example.com"]["roles"], ["cs"])

    def test_empty_roles_tab_falls_back_to_owners(self):
        save_json(config.owners_file(), {"owners": []})                    # 채울 계정이 없으면 머리글만
        self.run_at(H.NOW)
        self.assertEqual(self.client.grid(TAB_ROLES), [HEADERS[TAB_ROLES]])
        save_json(config.owners_file(), {"owners": ["owner@example.com"]})
        self.client.append_event("T1", "ux@example.com", "board/x", "hold", "")
        self.client.append_event("T2", "owner@example.com", "board/x", "hold", "")
        self.run_at(H.NOW + 60)
        self.assertEqual([r[6] for r in self.client.grid(TAB_EVENTS)[1:]], ["거절: 허용되지 않은 계정", "보류함"])
        self.assertEqual(self.client.grid(TAB_ROLES), [HEADERS[TAB_ROLES]])   # 이미 한 번 봤으니 다시 채우지 않음


class DomainEditTest(unittest.TestCase):
    """domain_edit — 보호를 먼저 맞추고(받은 사건 = 주인 + 역할 사람, 나머지 = 주인만) 그 뒤에만 도메인 writer. 끄면 reader."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.client = H.FakeSheets()
        self.state = {}
        self.info = None
        self.people = dict(PEOPLE)
        self.logs = []

    def tearDown(self):
        self.env.__exit__()

    def sync(self, on, now, people):
        s = SheetSync(self.client, self.state, log=self.logs.append, owners={"owner@example.com"}, domain_edit=on)
        self.info, _ = s.sync(self.info, [], {}, "mac", "T", "h", now=now)
        return s.domain_edit_sync(self.info["spreadsheetId"], people, now=now)

    def editors(self, tab):
        return sorted(self.client.sheets[tab].get("editors") or [])

    def test_sales_only_person_edits_only_the_sales_tab(self):
        """(v1.22) sales 만 가진 사람은 「영업 받은 사건」 편집자이고 공장 「받은 사건」 편집자는 아니다."""
        people = dict(self.people, **{"s@example.com": {"name": "영업", "roles": ["sales"]}})
        self.sync(False, H.NOW, people)
        self.sync(True, H.NOW + 60, people)
        self.assertNotIn("s@example.com", self.editors(TAB_EVENTS))
        self.assertIn("s@example.com", self.editors("영업 받은 사건"))
        self.assertEqual(self.editors(TAB_ROLES), ["owner@example.com"])

    def test_cs_only_person_edits_neither_event_tab(self):
        """(v1.24) cs 만 가진 사람은 어느 사건 탭도 고치지 못하고, sales · cs 를 함께 가진 CS 오케스트레이터 계정은 영업 받은 사건 편집자다."""
        people = dict(self.people, **{"c@example.com": {"name": "현장", "roles": ["cs"]}, "bot@example.com": {"name": "오케", "roles": ["sales", "cs"]}})
        self.sync(False, H.NOW, people)
        self.sync(True, H.NOW + 60, people)
        for t in (TAB_EVENTS, "영업 받은 사건"):
            self.assertNotIn("c@example.com", self.editors(t))
        self.assertIn("bot@example.com", self.editors("영업 받은 사건"))
        self.assertNotIn("bot@example.com", self.editors(TAB_EVENTS))

    def test_off_by_default_touches_nothing(self):
        self.assertEqual(self.sync(False, H.NOW, self.people), "")
        self.assertEqual(self.client.domain_role(), ["reader"])
        self.assertFalse(any(c[0].startswith("drive_") for c in self.client.calls))
        self.assertTrue(all(self.client.sheets[t]["protected"] for t in TABS))
        self.assertFalse(roles.domain_edit_on({"domain_edit": "true"}))       # 참 · 거짓 값만
        self.assertTrue(roles.domain_edit_on({"domain_edit": True}))

    def test_on_protects_first_then_widens(self):
        self.sync(False, H.NOW, self.people)
        n = len(self.client.calls)
        self.assertEqual(self.sync(True, H.NOW + 60, self.people), "writer")
        calls = [c[0] for c in self.client.calls[n:]]
        self.assertLess(calls.index("batch_update"), calls.index("drive_permission_update"))   # 보호 뒤에 넓힘
        self.assertEqual(self.editors(TAB_EVENTS), ["arch@example.com", "owner@example.com", "po@example.com", "ux@example.com"])
        for t in TABS:
            if t not in (TAB_EVENTS, "영업 받은 사건"):
                self.assertEqual(self.editors(t), ["owner@example.com"], t)
        # (v1.22) 「영업 받은 사건」 편집자 = 주인 + 역할 탭의 모든 사람
        self.assertEqual(self.editors("영업 받은 사건"), ["arch@example.com", "owner@example.com", "po@example.com", "ux@example.com"])
        self.assertEqual(self.client.domain_role(), ["writer"])
        self.assertFalse(any("@" in m for m in self.logs))                  # 로그에 메일 주소를 쓰지 않음
        # 그대로면 아무 호출도 없음
        n = len(self.client.calls)
        self.assertEqual(self.sync(True, H.NOW + 90, self.people), "")
        self.assertEqual(len(self.client.calls), n)
        # 「역할」 탭에서 빠지면 받은 사건 편집자에서도 빠짐(도메인 권한은 그대로 writer)
        del self.people["arch@example.com"]
        self.sync(True, H.NOW + 120, self.people)
        self.assertEqual(self.editors(TAB_EVENTS), ["owner@example.com", "po@example.com", "ux@example.com"])
        self.assertEqual(self.client.domain_role(), ["writer"])
        # 역할을 못 읽은 회차엔 아무것도 하지 않음
        n = len(self.client.calls)
        self.assertEqual(self.sync(True, H.NOW + 150, None), "")
        self.assertEqual(len(self.client.calls), n)
        # 끔: 도메인 권한만 reader 로, 보호는 그대로(역할을 못 읽은 회차여도 되돌림)
        self.assertEqual(self.sync(False, H.NOW + 180, None), "reader")
        self.assertEqual(self.client.domain_role(), ["reader"])
        self.assertEqual(self.editors(TAB_EVENTS), ["owner@example.com", "po@example.com", "ux@example.com"])
        self.assertEqual(self.sync(False, H.NOW + 240, self.people), "")      # 한 번만

    def test_protection_failure_never_widens(self):
        self.sync(False, H.NOW, self.people)
        self.client.fail_protect = True
        self.assertEqual(self.sync(True, H.NOW + 60, self.people), "실패")
        self.assertEqual(self.client.domain_role(), ["reader"])
        self.assertFalse(any(c[0] in ("drive_permission_update", "drive_permission_create") for c in self.client.calls))
        self.assertTrue(any("공유를 넓히지 않음" in m for m in self.logs))
        self.client.fail_protect = False                                     # 다음 회차에 다시
        self.assertEqual(self.sync(True, H.NOW + 120, self.people), "writer")

    def test_creates_domain_permission_when_missing(self):
        self.client.perms = [p for p in self.client.perms if p["type"] != "domain"]
        self.sync(False, H.NOW, self.people)
        self.sync(True, H.NOW + 60, self.people)
        made = [c for c in self.client.calls if c[0] == "drive_permission_create"]
        self.assertEqual(made, [("drive_permission_create", {"type": "domain", "role": "writer", "domain": "example.com",
                                                              "allowFileDiscovery": False})])
        self.client.perms = [p for p in self.client.perms if p["type"] != "domain"]
        self.sync(False, H.NOW + 120, self.people)                         # 끌 때 도메인 권한이 없으면 만들지 않음
        self.assertEqual(self.client.domain_role(), [])


if __name__ == "__main__":
    unittest.main()
