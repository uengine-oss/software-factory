"""(v1.3) 대시보드 「새 요청」(propose) · 「계획 검토」 단계 · 문서 승인(approve) · plan-approved · link-request · 「정보」 등록 저장소.
(v1.5) 단계 이름(접수 · proposal · spec · design 검토 · 구현 중) · 문서 거절(reject) 은 test_reject.py, (v1.7) 누적 승인은 test_cumulative.py.

임시 git 저장소(원격 없음) + 가짜 시트로. 받은 사건 줄 → inbox → link-request → 다음 회차에 처리 결과가 바뀌는 것까지.
"""
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout

import helpers as H
import collect
from changeboard import config, events, roles, textutil
from changeboard.core import ATTENTION, STAGES
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_CHANGES, TAB_EVENTS, TAB_INFO, load_json, save_json

T0 = H.NOW
PLAN_LINE = textutil.PLAN_REVIEW_LINE


def ev(kind, key, text="", who="po@example.invalid", at="2026-12-05T21:00:00+09:00"):
    return [at, who, key, kind, text, "", ""]


def apply(rows, writes):
    for rng, vals in writes:
        r = int(rng.split("!F")[1].split(":")[0])
        rows[r - 2][5], rows[r - 2][6] = vals[0]


def propose_text(body, review="none", attach=()):
    t = "review=%s\n\n%s" % (review, body)
    if attach:
        t += "\n\n첨부:\n" + "\n".join("- %s %s" % a for a in attach)
    return t


def proposal_with_plan(title="계획 먼저", plan=True):
    return ("# %s\n\n## 요청\n\n> 요청 글\n\n- 받은 때: 2026-12-05 10:30 · 받은 곳: 대시보드 · po\n%s\n## Why\n\n(계획 단계에서 씀)\n"
            % (title, (PLAN_LINE + "\n") if plan else ""))


class ParseProposeTest(unittest.TestCase):
    def test_review_token(self):
        self.assertEqual(events.parse_propose("review=plan\n\n글")["review"], True)
        self.assertEqual(events.parse_propose("review=none\n\n글")["review"], False)
        p = events.parse_propose("글만 있음\n둘째 줄")             # 낱말이 없으면 거짓, 글은 그대로
        self.assertEqual((p["review"], p["text"]), (False, "글만 있음\n둘째 줄"))
        p = events.parse_propose("  review=plan  \r\n\r\n첫 줄\r\n둘째")
        self.assertEqual((p["review"], p["text"]), (True, "첫 줄\n둘째"))
        # 낱말은 첫 줄에서만 — 글 가운데의 같은 글자는 글이다
        self.assertEqual(events.parse_propose("글\nreview=plan")["review"], False)

    def test_attachments(self):
        p = events.parse_propose(propose_text("화면이 느려요\n\n두 번째 문단", "plan", [
            ("화면 녹화 1.mov", "https://drive.google.com/file/d/AAA/view"), ("설계 메모", "https://example.com/m")]))
        self.assertEqual(p["text"], "화면이 느려요\n\n두 번째 문단")
        # (v1.4) 낱말이 없는 첨부: 드라이브 파일 주소는 file, 나머지는 link
        self.assertEqual(p["attachments"], [{"name": "화면 녹화 1.mov", "url": "https://drive.google.com/file/d/AAA/view", "kind": "file"},
                                            {"name": "설계 메모", "url": "https://example.com/m", "kind": "link"}])
        self.assertEqual(events.parse_propose("review=none\n\n글\n\n첨부:\n- https://x.example/a")["attachments"],
                         [{"name": "링크", "url": "https://x.example/a", "kind": "link"}])

    def test_not_an_attachment_block(self):
        # 주소가 아닌 항목이 섞이면 첨부가 아니라 글
        t = "review=none\n\n글\n\n첨부:\n- 그냥 메모"
        p = events.parse_propose(t)
        self.assertEqual((p["text"], p["attachments"]), ("글\n\n첨부:\n- 그냥 메모", []))
        # 앞에 빈 줄이 없으면 글의 일부
        p = events.parse_propose("review=none\n\n글\n첨부:\n- a https://x.example/a")
        self.assertEqual(p["attachments"], [])
        self.assertIn("첨부:", p["text"])
        # 「첨부:」 뒤에 아무것도 없으면 글
        self.assertEqual(events.parse_propose("review=none\n\n글\n\n첨부:")["attachments"], [])


class PlanMarkerTest(unittest.TestCase):
    def test_state_and_approvals(self):
        prop = proposal_with_plan()
        self.assertTrue(textutil.plan_marked(prop))
        self.assertEqual(textutil.plan_review_state(prop), "pending")
        self.assertIsNone(textutil.plan_review_state(proposal_with_plan(plan=False)))
        self.assertIsNone(textutil.plan_review_state(None))
        rec = None
        for doc, group in (("proposal", "PO"), ("spec", "비즈니스")):
            rec = textutil.add_approval(rec, textutil.approval_line("T", doc, group, "하윤"))
            self.assertEqual(textutil.plan_review_state(prop, rec), "pending")
        rec = textutil.add_approval(rec, textutil.approval_line("T", "design", "아키텍트", "도현"))
        self.assertEqual(textutil.plan_review_state(prop, rec), "approved")
        self.assertEqual(rec, "## 승인\n\n- T · proposal · PO · 하윤\n- T · spec · 비즈니스 · 하윤\n- T · design · 아키텍트 · 도현\n")
        self.assertIsNone(textutil.plan_review_state(proposal_with_plan(plan=False), rec))   # 표시가 없으면 승인은 막지 않음
        self.assertFalse(textutil.record_has_work(rec))                 # 승인만 있는 record 는 기록이 아님
        self.assertTrue(textutil.record_has_work("# 기록\n\n커밋 abc\n\n" + rec))

    def test_add_approval_keeps_other_sections(self):
        rec = "# 기록\n\n## 승인\n\n- a · proposal · PO · x\n\n## 피드백\n\n- f\n"
        new = textutil.add_approval(rec, "- b · design · 아키텍트 · y")
        self.assertEqual(new, "# 기록\n\n## 승인\n\n- a · proposal · PO · x\n- b · design · 아키텍트 · y\n\n## 피드백\n\n- f\n")
        self.assertEqual(textutil.add_approval("# 기록\n\n커밋", "- L"), "# 기록\n\n커밋\n\n## 승인\n\n- L\n")
        self.assertEqual(set(textutil.parse_approvals(new)), {"proposal", "design"})
        # 약속한 꼴이 아닌 줄 · 다른 절의 줄은 읽지 않음, 같은 문서는 첫 줄
        self.assertEqual(textutil.parse_approvals("## 승인\n\n- a · tasks · PO · x\n- 글 한 줄\n## 피드백\n- a · spec · PO · x\n"), {})
        self.assertEqual(textutil.parse_approvals("## 승인\n- 1 · spec · 비즈니스 · a\n- 2 · spec · 비즈니스 · b\n")["spec"]["by"], "a")
        # 이름 안의 · 와 빈칸은 다듬는다
        self.assertEqual(textutil.approval_line("t", "spec", "비즈니스", " 김 · 하윤 "), "- t · spec · 비즈니스 · 김 하윤")

    def test_stage_order(self):
        # (v1.5) 흐름 순서(보드 열 · 단계별 수) · 주의 순서(목록 정렬)
        self.assertEqual(STAGES, ["접수", "proposal 검토", "spec 검토", "design 검토", "구현 중", "검수 대기", "병합 실패",
                                  "스펙 반영 대기", "종료", "버림"])
        self.assertEqual(ATTENTION[:2], ["병합 실패", "검수 대기"])
        self.assertEqual(sorted(ATTENTION), sorted(STAGES))

    def test_decide_stage(self):
        from changeboard.core import decide_stage
        OPEN = {"state": "OPEN", "draft": False, "mergeable": "MERGEABLE", "ci": "SUCCESS"}
        st = lambda **f: decide_stage(f, H.NOW)[0]
        A = {"at": "t", "group": "PO", "by": "가"}
        three = {"proposal": A, "spec": A, "design": A}
        # (v1.5) 계획 검토 change 는 승인 안 된 첫 문서의 검토 단계(옛 「계획 검토」)
        self.assertEqual(st(has_worktree=True, plan_marked=True), "proposal 검토")
        self.assertEqual(st(has_worktree=True, has_record=True, plan_marked=True, approvals={"proposal": A}), "spec 검토")
        self.assertEqual(st(open_pr=dict(OPEN, draft=True), plan_marked=True, approvals={"proposal": A, "spec": A}), "design 검토")
        self.assertEqual(st(open_pr=OPEN, plan_marked=True), "proposal 검토")
        self.assertEqual(st(has_worktree=True, plan_marked=True, approvals=three), "구현 중")
        self.assertEqual(st(has_worktree=True, plan_marked=False), "구현 중")
        # 끝난 · 막힌 단계는 그대로
        self.assertEqual(st(open_pr=dict(OPEN, mergeable="CONFLICTING"), plan_marked=True), "병합 실패")
        self.assertEqual(st(in_main=True, main_pr={"state": "MERGED"}, plan_marked=True), "스펙 반영 대기")
        self.assertEqual(st(archived=H.days_ago(2), plan_marked=True), "종료")


class ProcessorBase(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.repo = H.make_repo(self.root, "board")
        H.commit_all(self.repo, "main")
        self.repos = [{"short": "board", "repo": None, "paths": [self.repo]},
                      {"short": "notes", "repo": "o/notes", "paths": [os.path.join(self.root, "notes")]}]
        self.changes = []
        self.logs = []

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    gate = None

    def round(self, rows, now=T0):
        proc = events.Processor(self.repos, self.changes, now=now, log=self.logs.append, gate=self.gate)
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


class ProposeTest(ProcessorBase):
    def test_valid_request_goes_to_inbox(self):
        text = propose_text("휴지통을 만들어 주세요.\n30일 동안 되살릴 수 있게.", "plan",
                            [("문의 모음.xlsx", "https://drive.google.com/file/d/F1/view")])
        rows = [ev("propose", "notes", text, who="Po@Example.invalid")]
        self.round(rows)
        self.assertEqual(rows[0][6], "접수 — change 로 만드는 중")
        self.assertTrue(rows[0][5].endswith("+09:00"))
        [line] = self.inbox()
        fp = events.fingerprints(rows)[0]
        self.assertEqual(line, {
            "at": "2026-12-05T21:00:00+09:00", "kind": "propose", "key": "notes", "status": "received",
            "result": "접수 — change 로 만드는 중", "fp": fp, "who": "Po@Example.invalid", "po": True, "source": "대시보드 · Po",
            "review": True, "repo": "o/notes", "repoPath": os.path.join(self.root, "notes"),
            "text": "휴지통을 만들어 주세요.\n30일 동안 되살릴 수 있게.",
            "attachments": [{"name": "문의 모음.xlsx", "url": "https://drive.google.com/file/d/F1/view", "kind": "file"}],
            "sentAt": "2026-12-05T21:00:00+09:00", "row": 2})
        self.assertFalse(any("@" in m for m in self.logs))            # 계정은 로그에 남기지 않음
        # 다시 돌아도 한 번만
        self.assertEqual(self.round(rows, T0 + 60), [])
        self.assertEqual(len(self.inbox()), 1)

    def test_review_none_and_repo_without_remote(self):
        rows = [ev("propose", "board", propose_text("문서만 고쳐 주세요"))]
        self.round(rows)
        line = self.inbox()[0]
        self.assertEqual((line["review"], line["repo"], line["repoPath"], line["attachments"]), (False, None, self.repo, []))

    def test_unknown_or_disabled_repo(self):
        rows = [ev("propose", "nope", propose_text("글")), ev("propose", "notes/x", propose_text("글"), at="T2")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["모르는 저장소", "모르는 저장소"])
        self.assertEqual(self.inbox(), [])
        # repos.json 에서 끈 저장소는 load_repos 가 빼므로 모르는 저장소
        p = os.path.join(self.root, "repos.json")
        save_json(p, {"repos": [{"short": "on", "repo": None, "paths": ["/x"]},
                                {"short": "off", "repo": None, "paths": ["/y"], "enabled": False}]})
        self.repos = config.load_repos(p)
        rows = [ev("propose", "off", propose_text("글"))]
        self.round(rows, T0 + 60)
        self.assertEqual(rows[0][6], "모르는 저장소")

    def test_empty_text_and_not_owner(self):
        rows = [ev("propose", "notes", "review=plan\n\n   \n")]
        self.round(rows)
        self.assertEqual(rows[0][6], "실패: 요청 내용이 없음")          # (v1.4) 글도 첨부도 없음
        save_json(config.owners_file(), {"owners": ["boss@example.invalid"]})
        rows += [ev("propose", "notes", propose_text("글"), who="other@example.invalid", at="T2"),
                 ev("propose", "notes", propose_text("글"), who="BOSS@example.invalid", at="T3")]
        self.round(rows, T0 + 60)
        self.assertEqual([r[6] for r in rows[1:]], ["거절: 허용되지 않은 계정", "접수 — change 로 만드는 중"])
        self.assertEqual([x["who"] for x in self.inbox()], ["BOSS@example.invalid"])

    def test_link_request_rewrites_result(self):
        rows = [ev("propose", "notes", propose_text("가")), ev("propose", "notes", propose_text("나"), at="T2")]
        self.round(rows)
        fp1, fp2 = events.fingerprints(rows)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(collect.main(["link-request", "--fp", fp1, "--key", "notes/add-trash-bin"]), 0)
            self.assertEqual(collect.main(["link-request", "--fp", fp2, "--fail", "같은 요청이 이미 있음(notes/a)"]), 0)
        self.assertIn("change 만듦 — notes/add-trash-bin", out.getvalue())
        reqs = load_json(config.requests_file(), {})["requests"]
        self.assertEqual(reqs[fp1]["key"], "notes/add-trash-bin")
        self.assertEqual(reqs[fp2]["fail"], "같은 요청이 이미 있음(notes/a)")
        writes = self.round(rows, T0 + 60)
        self.assertEqual(len(writes), 2)
        self.assertEqual([r[6] for r in rows], ["change 만듦 — notes/add-trash-bin", "실패: 같은 요청이 이미 있음(notes/a)"])
        self.assertEqual(self.round(rows, T0 + 120), [])                  # 다음 회차는 쓰지 않음
        self.assertEqual(len(self.inbox()), 2)                             # 잇기는 inbox 에 다시 쓰지 않음

    def test_link_request_refuses(self):
        rows = [ev("hold", "board/x"), ev("propose", "notes", propose_text("가"), at="T2")]
        self.round(rows)
        fp_hold, fp = events.fingerprints(rows)
        cases = [(["--fp", "abc", "--key", "notes/a"], 2), (["--fp", fp, "--key", "no-slash"], 2),
                 (["--fp", fp, "--key", "a/b/c"], 2), (["--fp", fp_hold, "--key", "notes/a"], 3),
                 (["--fp", "f" * 40, "--key", "notes/a"], 3)]
        for args, code in cases:
            with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
                self.assertEqual(collect.main(["link-request"] + args), code, args)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            collect.main(["link-request", "--fp", fp, "--key", "notes/a", "--fail", "x"])     # 둘 다는 안 됨
        self.assertFalse(os.path.exists(config.requests_file()))

    def test_state_dir_env_is_respected(self):
        """link-request 는 수집기와 같은 상태 폴더(CHANGEBOARD_STATE_DIR — 시험은 TempEnv)에 쓴다."""
        self.assertTrue(config.requests_file().startswith(self.root))


PEOPLE = {"po@example.invalid": {"name": "하윤", "roles": ["po"]},
          "ux@example.invalid": {"name": "민서", "roles": ["uiux"]},
          "arch@example.invalid": {"name": "", "roles": ["architect"]}}


def docs(design=True, specs=("cap-a",)):
    return {"proposal": True, "design": design, "specs": list(specs), "tasks": None, "record": False}


class ApproveTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write(os.path.join(self.wt, "openspec/changes/p/proposal.md"), proposal_with_plan())
        H.write(os.path.join(self.wt, "openspec/changes/q/proposal.md"), proposal_with_plan("곧바로", plan=False))
        self.rec = os.path.normpath(os.path.join(self.wt, "openspec/changes/p/record.md"))
        self.changes = [{"key": "board/p", "stage": "proposal 검토", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "docs": docs(), "planReview": True, "approvals": {}},
                        {"key": "board/q", "stage": "검수 대기", "where": {"worktree": self.wt, "branch": "feat/p"},
                         "docs": docs(), "planReview": False, "approvals": {}}]
        self.gate = roles.Gate(PEOPLE, set())

    def read(self, name="p"):
        with open(os.path.join(self.wt, "openspec/changes", name, "record.md"), encoding="utf-8") as f:
            return f.read()

    def test_three_approvals_then_plan_approved(self):
        rows = [ev("approve", "board/p", "doc=proposal", who="po@example.invalid", at="2026-12-06T10:01:00+09:00"),
                ev("approve", "board/p", "doc=spec\n", who="UX@example.invalid", at="2026-12-06T10:02:00+09:00"),
                ev("approve", "board/p", "doc=design", who="arch@example.invalid", at="2026-12-06T10:03:00+09:00")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["승인 — proposal(PO)", "승인 — spec(비즈니스)",
                                                "승인 — design(아키텍트) · 계획 승인 끝 — 구현 시작"])
        self.assertEqual(self.read(), "## 승인\n\n- 2026-12-06T10:01:00+09:00 · proposal · PO · 하윤\n"
                                      "- 2026-12-06T10:02:00+09:00 · spec · 비즈니스 · 민서\n"
                                      "- 2026-12-06T10:03:00+09:00 · design · 아키텍트 · arch\n")
        self.assertNotIn("@", self.read())                                 # 저장소에 남는 글에는 메일 주소를 쓰지 않음
        self.assertIn("openspec/changes/p/record.md", H.git(self.wt, "status", "--porcelain", "-uall"))   # 커밋하지 않음
        lines = self.inbox()
        self.assertEqual([x["kind"] for x in lines], ["approve", "approve", "approve", "plan-approved"])
        self.assertEqual(lines[2], {"at": "2026-12-05T21:00:00+09:00", "kind": "approve", "key": "board/p", "status": "승인",
                                    "result": "승인 — design(아키텍트)", "doc": "design", "role": "architect",
                                    "group": "아키텍트", "who": "arch@example.invalid", "by": "arch",
                                    "path": self.rec, "worktree": self.wt})
        self.assertEqual(lines[1]["role"], "uiux")
        self.assertEqual(lines[3], {"at": "2026-12-05T21:00:00+09:00", "kind": "plan-approved", "key": "board/p",
                                    "status": "구현 시작", "result": "계획 승인 끝 — 구현 시작",
                                    "approvals": {"proposal": {"at": "2026-12-06T10:01:00+09:00", "group": "PO", "by": "하윤"},
                                                  "spec": {"at": "2026-12-06T10:02:00+09:00", "group": "비즈니스", "by": "민서"},
                                                  "design": {"at": "2026-12-06T10:03:00+09:00", "group": "아키텍트", "by": "arch"}},
                                    "path": self.rec, "worktree": self.wt})

    def test_po_can_approve_spec_too(self):
        rows = [ev("approve", "board/p", "doc=proposal", who="po@example.invalid"),
                ev("approve", "board/p", "doc=spec", who="po@example.invalid", at="T2")]
        self.round(rows)
        self.assertEqual(rows[1][6], "승인 — spec(비즈니스)")
        self.assertEqual(self.inbox()[1]["role"], "po")

    def test_wrong_role(self):
        rows = [ev("approve", "board/p", "doc=spec", who="arch@example.invalid"),
                ev("approve", "board/p", "doc=design", who="po@example.invalid", at="T2"),
                ev("approve", "board/p", "doc=proposal", who="ux@example.invalid", at="T3"),
                ev("approve", "board/p", "doc=proposal", who="other@example.invalid", at="T4")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 역할 없음(po 또는 uiux)", "거절: 역할 없음(architect)",
                                                "거절: 역할 없음(po)", "거절: 역할 없음(po 또는 uiux 또는 architect)"])
        self.assertFalse(os.path.exists(self.rec))
        self.assertEqual(self.inbox(), [])

    def test_missing_doc_and_other_failures(self):
        self.changes[0]["docs"] = docs(design=False, specs=())
        self.changes[1]["where"] = {"worktree": None, "branch": "feat/q"}
        rows = [ev("approve", "board/p", "doc=design", who="arch@example.invalid"), ev("approve", "board/p", "doc=spec", at="T2"),
                ev("approve", "board/p", "doc=tasks", at="T3"), ev("approve", "board/p", "", at="T4"),
                ev("approve", "board/none", "doc=proposal", at="T5"), ev("approve", "board/q", "doc=proposal", at="T6"),
                ev("approve", "board/p", "doc=proposal", at="T7"), ev("approve", "board/p", "doc=proposal", at="T8")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [
            "실패: 아직 없는 문서 — design", "실패: 아직 없는 문서 — spec",
            "실패: 문서 낱말이 없음(doc=proposal · spec · design)", "실패: 문서 낱말이 없음(doc=proposal · spec · design)",
            "실패: 모르는 change", "실패: 작업 트리가 없음 — 채팅으로",
            "승인 — proposal(PO)", "이미 승인됨 — proposal(PO)"])
        self.assertEqual(self.read().count("· proposal ·"), 1)

    def test_without_plan_review_nothing_is_gated(self):
        """계획 검토 표시가 없는 change: 승인은 받아 적지만 plan-approved 는 없고, 승인 없이도 po 의 다른 사건은 그대로."""
        rows = [ev("approve", "board/q", "doc=%s" % d, who=w, at="T%d" % i) for i, (d, w) in enumerate(
            [("proposal", "po@example.invalid"), ("spec", "ux@example.invalid"), ("design", "arch@example.invalid")])]
        rows.append(ev("hold", "board/p", who="po@example.invalid", at="T9"))
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["승인 — proposal(PO)", "승인 — spec(비즈니스)", "승인 — design(아키텍트)", "보류함"])
        self.assertEqual([x["kind"] for x in self.inbox()], ["approve", "approve", "approve", "hold"])
        self.assertEqual(len(textutil.parse_approvals(self.read("q"))), 3)

    def test_owners_fallback_when_roles_empty(self):
        save_json(config.owners_file(), {"owners": ["po@example.invalid"]})
        self.gate = None                       # 「역할」 탭이 비었거나 못 읽음 → owners.json
        self.changes[0]["approvals"] = {"proposal": {"at": "t", "group": "PO", "by": "가"},
                                        "spec": {"at": "t", "group": "비즈니스", "by": "가"}}
        rows = [ev("approve", "board/p", "doc=design", who="po@example.invalid"),
                ev("approve", "board/p", "doc=spec", who="ux@example.invalid", at="T2")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["승인 — design(아키텍트) · 계획 승인 끝 — 구현 시작", "거절: 허용되지 않은 계정"])
        self.assertIn("· design · 아키텍트 · po\n", self.read())

    def test_dry_run_changes_nothing(self):
        save_json(config.SNAPSHOT_FILE, {"generatedAt": "x", "changes": self.changes})
        out = []
        events.dry_run(self.repos, simulate=("approve", "board/p", "doc=proposal"), out=out.append, now=T0)
        self.assertIn("승인 — proposal(PO)", "\n".join(out))
        self.assertFalse(os.path.exists(self.rec))
        out = []
        events.dry_run(self.repos, simulate=("propose", "notes", "글"), out=out.append, now=T0)
        self.assertIn("inbox 에 새 요청 한 줄(notes · 계획 검토 없이 곧바로 구현 · 첨부 0개)", "\n".join(out))
        self.assertFalse(os.path.exists(config.inbox_file()))


class RoundTripTest(ProcessorBase):
    """run_once 끝까지: 계획 표시가 있는 change → 「proposal 검토」 → 승인 둘 → 「design 검토」(승인만 있는 record 는 기록이
    아님) → 셋째 승인 → 「구현 중」, propose → inbox → link → 결과. (v1.5 단계 이름)"""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write_change(self.wt, "p", "계획 먼저 볼 것")
        prop = os.path.join(self.wt, "openspec/changes/p/proposal.md")
        with open(prop, encoding="utf-8") as f:
            body = f.read()
        with open(prop, "w", encoding="utf-8") as f:
            f.write(body.replace("받은 곳: 채팅\n", "받은 곳: 대시보드 · po\n" + PLAN_LINE + "\n"))
        H.write(os.path.join(self.wt, "openspec/changes/p/design.md"), "# 설계\n")
        self.repos = self.repos[:1]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()

    def tearDown(self):
        self.gh.__exit__()
        super().tearDown()

    def row(self):
        rows = dict((r[0], dict(zip(HEADERS[TAB_CHANGES], r))) for r in self.client.grid(TAB_CHANGES)[1:])
        return rows["board/p"]

    def stage(self):
        return self.row()["단계"]

    def test_round_trip(self):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(self.stage(), "proposal 검토")
        info = dict((r[0], r[1]) for r in self.client.grid(TAB_INFO)[1:])
        self.assertEqual(info["등록 저장소"], "board")
        self.assertEqual(info["약속 판"], "1.47")
        self.assertEqual(info["단계별 수"], "proposal 검토 1")
        self.client.append_event("2026-12-05T21:01:00+09:00", "po@example.invalid", "board", "propose",
                                 propose_text("새 기능", "plan"))
        self.client.append_event("2026-12-05T21:02:00+09:00", "po@example.invalid", "board/p", "approve", "doc=proposal")
        self.client.append_event("2026-12-05T21:03:00+09:00", "ux@example.invalid", "board/p", "approve", "doc=spec")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 60)
        g = self.client.grid(TAB_EVENTS)
        self.assertEqual([x[6] for x in g[1:]], ["접수 — change 로 만드는 중", "승인 — proposal(PO)", "승인 — spec(비즈니스)"])
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 120)
        self.assertEqual(self.stage(), "design 검토")            # record.md 는 생겼지만 승인 줄뿐 → 「검수 대기」 아님
        self.assertEqual(self.row()["계획 검토"], "먼저")
        self.assertEqual(self.row()["승인"], "proposal · 2026-12-05T21:02:00+09:00 · PO · po\n"
                                             "spec · 2026-12-05T21:03:00+09:00 · 비즈니스 · ux")
        self.client.append_event("2026-12-05T21:04:00+09:00", "arch@example.invalid", "board/p", "approve", "doc=design")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 150)
        self.assertEqual(self.client.grid(TAB_EVENTS)[4][6], "승인 — design(아키텍트) · 계획 승인 끝 — 구현 시작")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 170)
        self.assertEqual(self.stage(), "구현 중")
        self.assertEqual([x["kind"] for x in self.inbox()][-2:], ["approve", "plan-approved"])
        fp = [x for x in self.inbox() if x["kind"] == "propose"][0]["fp"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(collect.main(["link-request", "--fp", fp, "--key", "board/p"]), 0)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 180)
        self.assertEqual(self.client.grid(TAB_EVENTS)[1][6], "change 만듦 — board/p")


if __name__ == "__main__":
    unittest.main()
