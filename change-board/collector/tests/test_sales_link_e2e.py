"""(v1.23) 영업 · 공장 연결 끝까지 한 바퀴 — 양쪽 모두 가짜 시트로(실제 시트 · 구글 API 에 닿지 않음).

영업 이슈 → 「개발로 보내기」(sales-assistant tools/link.py send) → 공장 「받은 사건」 propose 줄(`연결:` 묶음) → 수집기(역할 sales ·
inbox link) → new-change.sh --event-fp 가 proposal 에 연결 줄 → 「연결」 탭(진행 중) → 반영(archive)을 흉내 → 「연결」 탭(반영됨)
→ 영업 폴러(tools/link.py sync)가 `[반영]` 줄 · 고객 안내 초안 · 이슈 칸.

영업 비서 쪽 코드는 SALES_ASSISTANT_DIR(기본 ~/sales-assistant-factory-link — 브랜치 feat/factory-link-phase1)에서 읽는다. 없으면 건너뜀.
고객은 지어낸 이름(가나정밀 등)뿐이고, 그 이름이 공장 쪽(시트 · proposal · inbox)에 한 글자도 안 나갔는지도 확인한다.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stdout

import helpers as H
import test_requests as R
import test_newchange as N
from changeboard import config, links, roles, textutil
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_EVENTS, TAB_LINKS, TAB_ROLES, TAB_SALES_EVENTS

SALES_DIR = os.environ.get("SALES_ASSISTANT_DIR") or os.path.expanduser("~/sales-assistant-factory-link")
HAVE_SALES = os.path.isfile(os.path.join(SALES_DIR, "tools", "link.py")) and os.path.isdir(os.path.join(SALES_DIR, "tests"))
SCRIPT_OK = os.path.isfile(N.SCRIPT) and shutil.which("openspec") and shutil.which("patch")
CUSTOMER_NAMES = ("가나정밀", "하늘식품")


@unittest.skipUnless(HAVE_SALES and SCRIPT_OK, "영업 비서 작업 트리 · new-change.sh · openspec · patch 가 없음")
class SalesFactoryEndToEnd(R.ProcessorBase):
    def setUp(self):
        super().setUp()
        for sub in ("tools", "tests"):
            sys.path.insert(0, os.path.join(SALES_DIR, sub))
        global S                                     # 영업 비서 모듈(g · fakesheets · fixture · link · ids · sheet)
        import fakesheets, fixture, link as sales_link, ids as sales_ids, sheet as sales_sheet
        S = type("S", (), dict(fg=fakesheets, fixture=fixture, link=sales_link, ids=sales_ids, sheet=sales_sheet))
        self.repos = self.repos[:1]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        self.script = N.script_with_link(self.root)
        if not self.script:
            self.skipTest("new-change.sh --link 패치를 적용하지 못함")
        self.repos_file = os.path.join(self.root, "repos.json")
        with open(self.repos_file, "w") as f:
            json.dump({"repos": [{"short": "board", "repo": None, "paths": [self.repo]}]}, f)
        self.envv = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR,
                         CHANGEBOARD_REPOS=self.repos_file, CHANGEBOARD_COLLECT="")
        # 영업 쪽: 지어낸 시트 + 공장 시트 대역(받은 사건 · 연결)
        self.sales = S.fg.FakeGoogle()
        S.fixture.sales_book(self.sales, legacy=False)
        self.sales.books["FACT"] = {"영업 받은 사건": [["시각", "누가", "key", "종류", "글", "처리 시각", "처리 결과"]], "연결": [list(S.link.LINKS_HEAD)]}
        self.sales.install(config={"sheet_id": "SALES", "factory_sheet_id": "FACT", "factory_repo": "board"}, asker=("영업B", "sales-b@example.com"))
        with redirect_stdout(io.StringIO()):
            S.ids.migrate("SALES", apply=True)

    def tearDown(self):
        self.sales.uninstall()
        for sub in ("tools", "tests"):
            sys.path.remove(os.path.join(SALES_DIR, sub))
        self.gh.__exit__()
        super().tearDown()

    def run_at(self, now):
        return run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=now)

    def test_contract_headers_agree(self):
        self.assertEqual(S.link.LINKS_HEAD, HEADERS[TAB_LINKS])
        self.assertEqual(S.link.EVENTS_TAB, TAB_SALES_EVENTS)
        self.assertEqual(S.link.LINKS_TAB, links.TAB)

    def test_full_loop(self):
        self.run_at(R.T0)                                              # 공장 시트 만들기(역할 탭 포함)
        cells = self.client.sheets[TAB_ROLES]["cells"]                 # 영업 담당 등록(sales 체크)
        for c, v in enumerate(["sales-b@example.com", "영업B", False, False, False, True], start=1):
            cells[(2, c)] = v
        cells[(3, 1)], cells[(3, 2)], cells[(3, 3)] = "po@example.com", "하윤", True    # PO
        # 1) 영업: 이슈 → 개발로 보내기
        with redirect_stdout(io.StringIO()):
            S.link.cmd_send(type("A", (), dict(issue="IS-0001", text="모바일 브라우저에서 문서 열람이 되지 않는다. 열리도록 고쳐 달라.",
                                               kind="개발", again=False, dry_run=False)))
        row = self.sales.books["FACT"]["영업 받은 사건"][1]
        self.assertEqual(self.sales.table("SALES", "이슈")[0]["개발 상태"], "개발 요청됨")
        # 2) 공장 수집기: 받은 사건 줄을 그대로 받는다(역할 sales)
        self.client.append_event(*row[:5], tab=TAB_SALES_EVENTS)
        self.run_at(R.T0 + 60)
        ev = self.client.grid(TAB_SALES_EVENTS)
        self.assertEqual(ev[1][6], "접수 — change 로 만드는 중")
        ib = [x for x in self.inbox() if x["kind"] == "propose"][0]
        self.assertEqual((ib["link"]["customer"], ib["link"]["issue"], ib["po"]), ("CU-0001", "IS-0001", False))
        # 3) 오케스트레이터: new-change.sh --event-fp → proposal 연결 줄
        args = ["bash", self.script, "--repo", self.repo, "--name", "fix-doc-open", "--title", "모바일 문서 열람", "--base", "main",
                "--request-file", self._req(ib["text"]), "--source", ib["source"], "--event-fp", ib["fp"]]
        p = subprocess.run(args, env=self.envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        wt = os.path.join(self.root, "board-fix-doc-open")
        with open(os.path.join(wt, "openspec/changes/fix-doc-open/proposal.md"), encoding="utf-8") as f:
            prop = f.read()
        self.assertEqual(textutil.parse_link(prop), {"customer": "CU-0001", "issue": "IS-0001"})
        self.assertNotIn("요청자 역할: PO", prop)                      # 영업 요청은 proposal 승인이 필요
        self.run_at(R.T0 + 120)
        self.assertEqual(self.client.grid(TAB_SALES_EVENTS)[1][6], "change 만듦 — board/fix-doc-open")
        g = self.client.grid(TAB_LINKS)
        r = dict(zip(HEADERS[TAB_LINKS], g[1]))
        self.assertEqual((r["이슈 ID"], r["고객 ID"], r["key"], r["상태"]), ("IS-0001", "CU-0001", "board/fix-doc-open", "진행 중"))
        # 4) 영업 폴러: 진행 중이면 이슈 칸만 맞춘다(알림 없음)
        self.sales.books["FACT"]["연결"] = [list(x) for x in g]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(S.link.sync(), 0)
        iss = self.sales.table("SALES", "이슈")[0]
        self.assertEqual((iss["change"], iss["개발 상태"]), ("board/fix-doc-open", "개발 중"))
        # 5) Accept → 병합 · archive 를 흉내(실제 상태 기계는 test_actions 쪽) — main 에 archive 로 들어가면 「종료」
        H.commit_all(wt, "구현")
        H.git(self.repo, "merge", "-q", "--no-ff", "feat/fix-doc-open", "-m", "merge")
        src = os.path.join(self.repo, "openspec/changes/fix-doc-open")
        dst = os.path.join(self.repo, "openspec/changes/archive/2026-12-20-fix-doc-open")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        H.commit_all(self.repo, "archive: fix-doc-open")
        H.git(self.repo, "worktree", "remove", "--force", wt)
        self.run_at(R.T0 + 300)
        g = self.client.grid(TAB_LINKS)
        r = dict(zip(HEADERS[TAB_LINKS], g[1]))
        self.assertEqual((r["단계"], r["상태"]), ("종료", "반영됨"))
        self.assertTrue(r["반영 시각"])
        # 6) 영업 폴러: [반영] 줄 · 고객 안내 초안 · 지원이력 · 이슈 상태
        self.sales.books["FACT"]["연결"] = [list(x) for x in g]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(S.link.sync(), 1)
            self.assertEqual(S.link.sync(), 0)                         # 두 번째는 다시 쓰지 않음
        q = self.sales.table("SALES", "질문")
        self.assertEqual(len(q), 1)
        self.assertTrue(q[0]["질문"].startswith("[반영] IS-0001 · board/fix-doc-open · "))
        self.assertEqual((q[0]["질문자"], q[0]["상태"]), ("공장 연결", "완료"))
        self.assertIn("가나정밀", q[0]["답변"])                          # 영업 시트 안에는 이름이 있다(고객 안내 초안)
        self.assertEqual(self.sales.table("SALES", "이슈")[0]["상태"], "반영됨")
        self.assertEqual(self.sales.table("SALES", "지원이력")[-1]["이슈 ID"], "IS-0001")
        # 7) 공장 쪽에는 고객 이름이 한 글자도 없다(시트 · inbox · proposal · 연결 탭)
        blob = json.dumps(self.client.grid(TAB_EVENTS) + self.client.grid(TAB_SALES_EVENTS) + self.client.grid(TAB_LINKS) + self.inbox(), ensure_ascii=False)
        for n in CUSTOMER_NAMES:
            self.assertNotIn(n, blob)
            self.assertNotIn(n, prop)

    def _req(self, text):
        p = os.path.join(self.root, "req.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        return p


if __name__ == "__main__":
    unittest.main()
