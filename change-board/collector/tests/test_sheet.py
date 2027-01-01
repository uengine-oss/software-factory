"""시트 행 모양 · 바뀐 행만 쓰기 · 보호 · 심장 박동 · 자격 증명 사본 — 가짜 시트 클라이언트로."""
import io
import json
import os
import time
import unittest

import helpers as H
from changeboard import config, sheet
from changeboard.sheet import HEADERS, SheetSync, TAB_ASKS, TAB_CHANGES, TAB_DOCS, TAB_EVENTS, TAB_INFO, TAB_QA, TAB_ROLES, TokenStore
from changeboard.sheet import TAB_SCOUT   # (v1.14)

CONTRACT_V1 = ["key", "저장소", "이름", "제목", "단계", "만든 때", "바뀐 때", "작업 트리", "브랜치", "미커밋", "안 올린 커밋",
               "PR", "PR 상태", "CI", "문서", "진행", "영상", "요청"]


def change(key="notes/a", stage="검수 대기", **kw):
    c = {"key": key, "repo": "example-org/notes-app", "repoShort": key.split("/")[0], "name": key.split("/")[1],
         "title": "제목 " + key, "stage": stage, "createdAt": "2026-12-05T20:33:00+09:00",
         "updatedAt": "2026-12-05T21:00:00+09:00", "request": "> 요청",
         "where": {"worktree": os.path.join(config.HOME, "wt", key), "branch": "feat/x", "dirty": 2, "dirtyAll": 7, "ahead": 1},
         "pr": {"number": 222, "url": "https://github.com/o/r/pull/222", "state": "OPEN", "draft": False,
                "mergeable": "CONFLICTING", "ci": "SUCCESS", "mergedAt": None},
         "docs": {"proposal": True, "design": True, "specs": ["room-rules", "turn-plan"], "tasks": [20, 23], "record": True},
         "videos": [{"id": "dEmo-Vid01A", "label": "데모"}, {"id": "eXplain0002", "label": ""}],
         "archivedAt": None, "sources": ["worktree", "pr"]}
    c.update(kw)
    return c


class RowShapeTest(unittest.TestCase):
    def test_headers_follow_contract(self):
        self.assertEqual(HEADERS[TAB_CHANGES][:18], CONTRACT_V1)
        self.assertEqual(HEADERS[TAB_CHANGES][18:20], ["미커밋(작업 트리 전체)", "archive 된 때"])
        self.assertEqual(HEADERS[TAB_CHANGES][20:24], ["PR head", "보류", "사건 진행", "archive 폴더"])   # v1.2
        self.assertEqual(HEADERS[TAB_CHANGES][24:26], ["계획 검토", "승인"])                            # v1.3
        self.assertEqual(HEADERS[TAB_CHANGES][26:27], ["거절"])                                        # v1.5
        self.assertEqual(HEADERS[TAB_CHANGES][27:28], ["반영"])                                        # v1.6
        self.assertEqual(HEADERS[TAB_CHANGES][28:29], ["연구"])                                        # v1.8
        self.assertEqual(HEADERS[TAB_CHANGES][29:31], ["정리", "영상 만들기"])                          # v1.8.1 · v1.10
        self.assertEqual(HEADERS[TAB_CHANGES][31:34], ["유형", "요청자", "재작업"])                      # v1.13
        self.assertEqual(HEADERS[TAB_CHANGES][34:], ["작업 진행", "기다림", "구현 전 확인", "기존 설계", "영향 수준", "프롬프트", "결과물", "소식"])   # v1.26 · v1.30 · v1.35 · v1.36
        self.assertEqual(HEADERS[TAB_ROLES], ["이메일", "이름(선택)", "po — 프로덕트 오너", "uiux — UI/UX 담당", "architect — 아키텍트", "sales — 영업 담당", "cs — 현장 · CS 담당"])
        self.assertEqual(HEADERS[TAB_DOCS], ["key", "문서", "본문"])
        self.assertEqual(HEADERS[TAB_EVENTS], ["시각", "누가", "key", "종류", "글", "처리 시각", "처리 결과"])

    def test_change_row(self):
        r = sheet.change_row(change())
        self.assertEqual(len(r), len(HEADERS[TAB_CHANGES]))
        row = dict(zip(HEADERS[TAB_CHANGES], r))
        self.assertEqual(row["작업 트리"], "~/wt/notes/a")
        self.assertEqual(row["PR 상태"], "OPEN · 충돌")
        self.assertEqual(row["문서"], "proposal · design · specs(room-rules, turn-plan) · tasks · record")
        self.assertEqual(row["진행"], "20/23")
        self.assertEqual(row["영상"], "dEmo-Vid01A 데모\neXplain0002")
        self.assertEqual((row["미커밋"], row["안 올린 커밋"], row["미커밋(작업 트리 전체)"]), (2, 1, 7))
        self.assertEqual((row["계획 검토"], row["승인"]), ("", ""))
        r = dict(zip(HEADERS[TAB_CHANGES], sheet.change_row(change(planReview=True, approvals={
            "design": {"at": "T2", "group": "아키텍트", "by": "도현"}, "proposal": {"at": "T1", "group": "PO", "by": "하윤"}}))))
        self.assertEqual((r["계획 검토"], r["승인"]), ("먼저", "proposal · T1 · PO · 하윤\ndesign · T2 · 아키텍트 · 도현"))
        empty = dict(zip(HEADERS[TAB_CHANGES], sheet.change_row(change(
            pr=None, where={"worktree": None, "branch": "main", "dirty": None, "dirtyAll": None, "ahead": None},
            docs={"proposal": True, "design": False, "specs": [], "tasks": None, "record": False}, videos=[]))))
        self.assertEqual((empty["작업 트리"], empty["미커밋"], empty["PR"], empty["PR 상태"], empty["진행"]), ("", "", "", "", ""))
        draft = sheet.pr_state_text({"state": "OPEN", "draft": True, "mergeable": "MERGEABLE"})
        self.assertEqual(draft, "OPEN · 초안")

    def test_info_rows(self):
        rows = dict(sheet.info_rows([change(), change("notes/b", "구현 중")], "mac", "T1", "T0"))
        self.assertEqual(rows["change 수"], 2)
        self.assertEqual(rows["단계별 수"], "구현 중 1 · 검수 대기 1")          # (v1.5) 흐름 순서
        self.assertEqual(rows["약속 판"], "1.47")
        self.assertEqual(rows["등록 저장소"], "")
        repos = [{"short": "notes", "repo": "example-org/notes-app"}, {"short": "board", "repo": None},
                 {"short": "handbook", "repo": "example-org/handbook"}]
        rows = sheet.info_rows([change()], "mac", "T1", "T0", repos)
        self.assertEqual(rows[-1], ["등록 저장소", "notes=example-org/notes-app · board · handbook=example-org/handbook"])
        self.assertEqual([r[0] for r in rows], ["마지막 수집 시각", "마지막 반영 시각", "수집한 맥", "수집기 판", "change 수", "단계별 수",
                                                "약속 판", "등록 저장소"])


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.client = H.FakeSheets()
        self.state = {}
        self.sync = SheetSync(self.client, self.state)
        self.changes = [change("notes/a"), change("notes/b", "구현 중")]
        self.docs = {"notes/a": [["notes/a", "proposal", "# a"]], "notes/b": [["notes/b", "proposal", "# b"], ["notes/b", "design", "d"]]}

    def tearDown(self):
        self.env.__exit__()

    def do(self, info=None, changes=None, docs=None, dh="h1", now=H.NOW, at="T"):
        return self.sync.sync(info, changes or self.changes, docs or self.docs, "mac", at, dh, now=now)

    def test_first_sync_creates_protects_and_writes(self):
        info, wrote = self.do()
        self.assertTrue(wrote)
        self.assertEqual(info["spreadsheetId"], "sid-1")
        # (v1.8) 「승인 요청」 · 「질문」 탭도 처음부터(비었어도 — 대시보드가 탭이 있는지로 종 · 질문 칸을 켠다)
        # (v1.13) 「통계」 · 「검수자 평가」 탭도 처음부터(수집기만 씀 — 대시보드가 탭이 있는지로 통계 보기를 켠다) · (v1.14) 「조사」 도
        # · (v1.20) 「요청」(요청 장부) · (v1.21) 「처리 현황」 도(대시보드가 탭이 있는지로 일별 · 주별 칸을 켠다) · (v1.32) 「가치」
        self.assertEqual(self.client.calls[0], ("create", "소프트웨어 공장", [TAB_CHANGES, TAB_DOCS, TAB_EVENTS, "영업 받은 사건", TAB_INFO, TAB_ROLES, TAB_ASKS, TAB_QA,
                                                                        "통계", "검수자 평가", TAB_SCOUT, "요청", "연결", "릴리즈", "아키텍처", "가치", "컨스티튜션", "예상 시간", "예상 식", "처리 현황"]))
        self.assertTrue(all(s["protected"] for s in self.client.sheets.values()))   # 열 탭 모두 보호(역할은 주인만)
        self.assertEqual(self.client.grid(TAB_ROLES), [HEADERS[TAB_ROLES]])          # owners 가 없으면 머리글만
        g = self.client.grid(TAB_CHANGES)
        self.assertEqual(g[0], HEADERS[TAB_CHANGES])
        self.assertEqual([r[0] for r in g[1:]], ["notes/a", "notes/b"])
        self.assertEqual([r[:2] for r in self.client.grid(TAB_DOCS)[1:]], [["notes/a", "proposal"], ["notes/b", "proposal"], ["notes/b", "design"]])
        self.assertEqual(self.client.grid(TAB_EVENTS), [HEADERS[TAB_EVENTS]])
        self.assertEqual(dict(self.client.grid(TAB_INFO)[1:])["change 수"], 2)

    def test_unchanged_means_no_calls(self):
        info, _ = self.do()
        n = len(self.client.calls)
        info, wrote = self.do(info, now=H.NOW + 60)
        self.assertFalse(wrote)
        self.assertEqual(len(self.client.calls), n)

    def test_only_changed_rows_written(self):
        info, _ = self.do()
        n = len(self.client.calls)
        ch2 = [self.changes[0], change("notes/b", "검수 대기")]
        self.do(info, changes=ch2, dh="h2", now=H.NOW + 60)
        writes = [c for c in self.client.calls[n:] if c[0] == "values_batch_update"]
        ranges = [r for c in writes for r in c[1]]
        self.assertIn("'변경'!A3:AP3", ranges)          # notes/b 한 행만((v1.13) AH = 재작업 · (v1.26) AI = 작업 진행 · (v1.30) AJ = 기다림 · (v1.35) AK = 구현 전 확인 · (v1.36) AL = 기존 설계 · (v1.38) AM = 영향 수준 · (v1.39) AN = 프롬프트 · AO = 결과물)
        self.assertNotIn("'변경'!A2:T2", ranges)
        self.assertFalse(any(r.startswith("'문서'") for r in ranges))
        self.assertEqual(self.client.grid(TAB_CHANGES)[2][4], "검수 대기")

    def test_fewer_rows_are_cleared(self):
        info, _ = self.do()
        self.do(info, changes=[self.changes[0]], docs={"notes/a": self.docs["notes/a"]}, dh="h3", now=H.NOW + 60)
        self.assertEqual([r[0] for r in self.client.grid(TAB_CHANGES)], ["key", "notes/a"])
        self.assertEqual(len(self.client.grid(TAB_DOCS)), 2)

    def test_heartbeat_only_info(self):
        info, _ = self.do()
        n = len(self.client.calls)
        info, wrote = self.do(info, now=H.NOW + config.HEARTBEAT_SEC + 1, at="T2")
        self.assertTrue(wrote)
        ranges = [r for c in self.client.calls[n:] if c[0] == "values_batch_update" for r in c[1]]
        self.assertEqual(ranges, ["'정보'!A2:B2"])               # 마지막 수집 시각 한 칸만

    def test_grid_grows(self):
        many = [change("notes/c%04d" % i) for i in range(1200)]
        self.do(changes=many, docs={})
        self.assertEqual(len(self.client.grid(TAB_CHANGES)), 1201)

    def test_full_resync_rewrites_everything(self):
        info, _ = self.do()
        self.client.sheets[TAB_CHANGES]["cells"][(2, 4)] = "사람이 고친 값"
        self.do(info, now=H.NOW + config.FULL_RESYNC_SEC + 1)
        self.assertEqual(self.client.grid(TAB_CHANGES)[1][3], "제목 notes/a")


class TokenTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.src = os.path.join(config.SOURCE_CRED_DIR, "token.json")
        with open(self.src, "w") as f:
            json.dump({"access_token": "old", "refresh_token": "r", "client_id": "c", "client_secret": "s",
                       "expires_at": time.time() - 10}, f)
        self.src_before = open(self.src).read()

    def tearDown(self):
        self.env.__exit__()

    def test_refresh_writes_copy_only(self):
        seen = {}

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(req, timeout=None):
            seen["body"] = req.data.decode()
            return Resp(json.dumps({"access_token": "new", "expires_in": 3600}).encode())

        ts = TokenStore(opener=opener)
        self.assertEqual(ts.access_token(), "new")
        self.assertIn("grant_type=refresh_token", seen["body"])
        self.assertEqual(open(self.src).read(), self.src_before)          # 원본은 그대로
        with open(config.TOKEN_FILE) as f:
            self.assertEqual(json.load(f)["access_token"], "new")
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(os.stat(config.TOKEN_FILE).st_mode & 0o777, 0o600)
        self.assertEqual(ts.access_token(), "new")                         # 만료 전에는 다시 갱신하지 않음


if __name__ == "__main__":
    unittest.main()
