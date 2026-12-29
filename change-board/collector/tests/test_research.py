"""(v1.8) 추가 연구 · 기술 검증 — 받은 사건 research · record.md 「## 연구」 · 문서 research/ · 연구 상태(「변경」 「연구」 칸).

record.md 의 줄은 기계 꼴만 읽는다(사람 말의 뜻은 읽지 않음):
  수집기:     - 연구 요청 · <시각> · <역할> · <글 첫 줄>
  tech-spike: - 연구 · <시각> · <이름> · <진행 중|가능|조건부 가능|불가|중단> · research/<YYYYMMDD>-<이름>.md
"""
import json
import os
import unittest

import helpers as H
from changeboard import core, events, gitlocal, roles, textutil
from changeboard.github import GitHub, RemoteStore
from changeboard.sheet import HEADERS, TAB_CHANGES, change_row
from test_requests import PEOPLE, ProcessorBase, ev

AT = "2026-12-05T21:10:00+09:00"
REPORT = "# 연구 — CRDT 로 맞추기\n\n- 결론: 조건부 가능\n\n## 1. 우려\n\n두 기기에서 같은 문단을 고칠 때\n"
REC_HEAD = "# 기록 — p\n\n## 승인\n\n- 2026-12-05T20:00:00+09:00 · design · 아키텍트 · 도현\n"


class ParseTest(unittest.TestCase):
    def test_states_last_line_wins(self):
        self.assertIsNone(textutil.parse_research(None))
        self.assertIsNone(textutil.parse_research(REC_HEAD))
        r = REC_HEAD + "\n## 연구\n\n- 연구 요청 · 2026-12-05 21:10 · 아키텍트 · CRDT 로 정말 되나요?\n"
        self.assertEqual(textutil.parse_research(r), {"state": "요청됨", "at": "2026-12-05 21:10", "name": "", "report": "", "requests": 1})
        self.assertEqual(textutil.research_text(textutil.parse_research(r)), "요청됨 · 2026-12-05 21:10")
        r += "- 연구 · 2026-12-05 21:30 · crdt-sync · 진행 중 · research/20261205-crdt-sync.md\n"
        self.assertEqual(textutil.parse_research(r)["state"], "진행 중")
        self.assertEqual(textutil.research_text(textutil.parse_research(r)), "진행 중 · 2026-12-05 21:30 · crdt-sync")
        r2 = r.replace("진행 중 · research", "조건부 가능 · research")
        p = textutil.parse_research(r2)
        self.assertEqual((p["state"], p["name"], p["report"]), ("조건부 가능", "crdt-sync", "research/20261205-crdt-sync.md"))
        # 끝난 뒤 새 요청 → 다시 요청됨
        r3 = r2 + "- 연구 요청 · 2026-12-06 09:00 · PO · 비용도 봐 주세요\n"
        self.assertEqual((textutil.parse_research(r3)["state"], textutil.parse_research(r3)["requests"]), ("요청됨", 2))
        # 꼴이 다른 줄 · 코드 블록 · 다른 절은 읽지 않음
        odd = REC_HEAD + "\n## 연구\n\n- 연구 · 어제 · 이름 · 아마 될 듯 · x\n```\n- 연구 · 2026-12-05 21:30 · a · 불가 · r.md\n```\n\n## 메모\n\n- 연구 · 2026-12-05 21:30 · b · 불가 · r.md\n"
        self.assertIsNone(textutil.parse_research(odd))
        # 「## 연구」 절이 있어도 승인 줄 읽기는 그대로(tech-spike 시험과 같은 약속)
        self.assertEqual(textutil.parse_approvals(r3), {"design": {"at": "2026-12-05T20:00:00+09:00", "group": "아키텍트", "by": "도현"}})
        # 연구 절만 있으면 작업 기록 · 구현 흔적이 아님(단계가 바뀌지 않게)
        only = "## 연구\n\n- 연구 요청 · 2026-12-05 21:10 · PO · 질문\n"
        self.assertFalse(textutil.record_has_work(only))
        self.assertFalse(textutil.record_has_impl(only))

    def test_request_line_shape(self):
        line = textutil.research_request_line(AT, "아키텍트", "\n  동시 편집이 정말 되나요 · 지연은?\n둘째 줄 dev@example.com")
        self.assertEqual(line, "- 연구 요청 · 2026-12-05 21:10 · 아키텍트 · 동시 편집이 정말 되나요 · 지연은?")
        self.assertIn("[메일 가림]", textutil.research_request_line(AT, "PO", "연락: dev@example.com"))
        self.assertTrue(textutil.research_request_line("2026-12-05T12:10:00Z", "PO", "x").startswith("- 연구 요청 · 2026-12-05 21:10 · PO"))
        self.assertLessEqual(len(textutil.research_request_line(AT, "PO", "가" * 500)), 260)


class ResearchDocsTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root

    def tearDown(self):
        self.env.__exit__()

    def _change(self, base):
        H.write(os.path.join(base, "research", "20261205-crdt-sync.md"), REPORT)
        for fn in ("brief.md", "web.md", "codex.md"):
            H.write(os.path.join(base, "research", "20261205-crdt-sync", fn), "# " + fn + "\n")
        H.write(os.path.join(base, "research", "20261205-crdt-sync", "gemini.log"), "로그\n")     # .md 만
        H.write(os.path.join(base, "research", "20261205-crdt-sync", "deep", "x.md"), "셋째 단\n")  # 두 단까지

    def test_worktree_and_local_tree_and_doc_rows(self):
        repo = H.make_repo(self.root, "board")
        base = H.write_change(repo, "p", "맞추기")
        self._change(base)
        want = ["20261205-crdt-sync.md", "20261205-crdt-sync/brief.md", "20261205-crdt-sync/codex.md", "20261205-crdt-sync/web.md"]
        docs = gitlocal.read_change_dir(base)
        self.assertEqual(sorted(docs["research"]), want)
        self.assertEqual(docs["research"]["20261205-crdt-sync.md"], REPORT)
        # 로컬 git 객체(원격 없는 저장소의 main)
        with H.GitSandbox(self.root):
            H.commit_all(repo, "main")
            tree = H.git(repo, "rev-parse", "HEAD:openspec/changes/p").strip()
            tdocs = gitlocal.read_tree_docs(repo, tree)
        self.assertEqual(sorted(tdocs["research"]), want)
        self.assertEqual(tdocs["research"]["20261205-crdt-sync/web.md"].strip(), "# web.md")
        # 「문서」 탭: 보고서(폴더 밖) 먼저 · 근거는 그 뒤
        rows = core.doc_rows("board/p", docs)
        kinds = [r[1] for r in rows]
        self.assertEqual(kinds[-4:], ["research:20261205-crdt-sync.md", "research:20261205-crdt-sync/brief.md",
                                      "research:20261205-crdt-sync/codex.md", "research:20261205-crdt-sync/web.md"])
        self.assertLess(kinds.index("proposal"), kinds.index("research:20261205-crdt-sync.md"))

    def test_github_tree_reads_research(self):
        node = H.tree_node({"proposal.md": "# p\n", "record.md": "## 연구\n"}, {"cap-a": "b-spec"})
        node["entries"].append({"name": "research", "type": "tree", "oid": "t-r", "object": {"entries": [
            {"name": "20261205-crdt-sync.md", "type": "blob", "oid": "b-rep"},
            {"name": "notes.txt", "type": "blob", "oid": "b-txt"},
            {"name": "20261205-crdt-sync", "type": "tree", "oid": "t-sub", "object": {"entries": [
                {"name": "web.md", "type": "blob", "oid": "b-web"}, {"name": "gemini.log", "type": "blob", "oid": "b-log"}]}}]}})
        gh = GitHub()
        calls = []

        def fake(repo, tag, items, field_fn):
            calls.append(tag)
            if tag == "trees":
                return {k: node for k, _ in items}
            return {k: {"text": {"b-spec": "spec", "b-rep": REPORT, "b-web": "웹\n"}[k], "isBinary": False} for k, _ in items}
        gh._aliased = fake
        store = RemoteStore(gh, {"objects": {"t:t-old": {"files": {}, "specs": {}}}, "history": {}})
        got = store.docs("o/r", ["t-1"])["t-1"]
        self.assertEqual(got["research"], {"20261205-crdt-sync.md": REPORT, "20261205-crdt-sync/web.md": "웹\n"})
        self.assertEqual(got["specs"], {"cap-a": "spec"})
        # 옛 캐시(research 를 몰랐던 때)의 폴더는 다시 읽는다
        calls.clear()
        store.docs("o/r", ["t-old"])
        self.assertEqual(calls[0], "trees")


class ResearchEventTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.gate = roles.Gate(PEOPLE, set())
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write_change(self.wt, "p", "맞추기", record=REC_HEAD)
        self.changes = [{"key": "board/p", "stage": "design 검토", "where": {"worktree": self.wt, "branch": "feat/p"}},
                        {"key": "board/q", "stage": "spec 검토", "where": {"worktree": self.wt, "branch": "feat/p"}},
                        {"key": "board/z", "stage": "종료", "where": {"worktree": None}},
                        {"key": "board/n", "stage": "구현 중", "where": {"worktree": None}}]

    def record(self):
        with open(os.path.join(self.wt, "openspec/changes/p/record.md"), encoding="utf-8") as f:
            return f.read()

    def test_request_writes_record_and_inbox(self):
        text = "동시 편집을 CRDT 로 정말 맞출 수 있나요?\n지연이 걱정돼요.\n\n첨부:\n- kind=file mime=image/png 화면.png https://drive.google.com/file/d/F1/view"
        rows = [ev("research", "board/p", text, who="arch@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], events.RESULT_RESEARCH)
        rec = self.record()
        self.assertTrue(rec.startswith(REC_HEAD))
        self.assertIn("\n## 연구\n\n- 연구 요청 · 2026-12-05 21:10 · 아키텍트 · 동시 편집을 CRDT 로 정말 맞출 수 있나요?\n", rec)
        self.assertNotIn("@", rec)
        self.assertEqual(textutil.parse_approvals(rec)["design"]["by"], "도현", "「## 승인」 읽기는 그대로")
        self.assertEqual(self.changes[0]["research"]["state"], "요청됨", "이 회차 스냅숏에 바로")
        [line] = self.inbox()
        self.assertEqual({k: line[k] for k in ("kind", "key", "status", "result", "text", "role", "by", "stage", "sentAt")},
                         {"kind": "research", "key": "board/p", "status": "받음", "result": events.RESULT_RESEARCH,
                          "text": "동시 편집을 CRDT 로 정말 맞출 수 있나요?\n지연이 걱정돼요.", "role": "architect", "by": "arch",
                          "stage": "design 검토", "sentAt": AT})
        self.assertEqual(line["attachments"][0]["url"], "https://drive.google.com/file/d/F1/view")
        self.assertEqual(line["path"], os.path.normpath(os.path.join(self.wt, "openspec/changes/p/record.md")))
        self.assertNotIn("@", json.dumps(line, ensure_ascii=False))
        # PO 도 · 두 번째 요청은 같은 절 끝에
        rows.append(ev("research", "board/p", "비용도 봐 주세요", at="2026-12-05T21:20:00+09:00"))
        self.round(rows, H.NOW + 60)
        self.assertEqual(rows[1][6], events.RESULT_RESEARCH)
        self.assertIn("· 아키텍트 · 동시 편집을 CRDT 로 정말 맞출 수 있나요?\n- 연구 요청 · 2026-12-05 21:20 · PO · 비용도 봐 주세요\n", self.record())

    def test_refusals(self):
        rows = [ev("research", "board/p", "UI 담당은?", who="ux@example.invalid", at=AT),        # 역할
                ev("research", "board/q", "spec 검토 중", who="arch@example.invalid", at=AT),     # 단계(design 검토 전)
                ev("research", "board/z", "끝난 것", at=AT),                                     # 종료
                ev("research", "board/p", "  \n\n첨부:\n- 링크 https://example.com/x", at=AT),  # 글 없음(첨부만)
                ev("research", "board/n", "작업 트리 없음", at=AT),
                ev("research", "board/nope", "모름", at=AT)]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "거절: 역할 없음(architect 또는 po)",
            events.NO_RESEARCH_STAGE % "spec 검토", events.NO_RESEARCH_STAGE % "종료",
            events.NO_RESEARCH_TEXT, "실패: 작업 트리가 없음 — 채팅으로", "실패: 모르는 change"])
        self.assertEqual(self.inbox(), [])
        self.assertNotIn("## 연구", self.record())


class SheetColumnTest(unittest.TestCase):
    def test_change_row_research_column(self):
        i = HEADERS[TAB_CHANGES].index("연구")
        self.assertEqual(HEADERS[TAB_CHANGES][i + 1:i + 3], ["정리", "영상 만들기"])   # (v1.8.1 뒤에 「정리」 · v1.10 「영상 만들기」 · v1.13 뒤에 셋)
        c = {"key": "board/p", "name": "p", "stage": "design 검토", "research": {"state": "진행 중", "at": "2026-12-05 21:30", "name": "crdt-sync"}}
        row = change_row(c)
        self.assertEqual(len(row), len(HEADERS[TAB_CHANGES]))
        self.assertEqual(row[i], "진행 중 · 2026-12-05 21:30 · crdt-sync")
        self.assertEqual(change_row({"key": "board/p", "name": "p", "stage": "구현 중"})[i], "")


if __name__ == "__main__":
    unittest.main()
