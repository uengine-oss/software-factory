"""(v1.3) .claude/tools/change/new-change.sh 와 수집기가 맞는지 — --review-plan 의 표시 줄 · --event-fp 의 link-request.

new-change.sh 는 이 저장소 밖(오케스트레이터의 공용 도구)에 있다. 없거나 openspec CLI 가 없으면 건너뛴다.
임시 git 저장소(원격 없음) · 임시 상태 폴더(CHANGEBOARD_STATE_DIR) · 임시 repos.json(CHANGEBOARD_REPOS)로만 돈다.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

import helpers as H
from changeboard import config, events, roles, textutil
from changeboard.sheet import load_json

SCRIPT = os.environ.get("CHANGEBOARD_NEW_CHANGE") or os.path.join(config.TOOLS_DIR, "new-change.sh")
COLLECT = os.path.join(config.COLLECTOR_DIR, "collect.py")


@unittest.skipUnless(os.path.isfile(SCRIPT) and shutil.which("openspec") and H.BASH, "new-change.sh · openspec CLI · bash 가운데 없는 것이 있음")
class NewChangeScriptTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.repo = H.make_repo(self.root, "notes")
        H.commit_all(self.repo, "main")
        self.repos_file = os.path.join(self.root, "repos.json")
        with open(self.repos_file, "w") as f:
            json.dump({"repos": [{"short": "notes", "repo": None, "paths": [self.repo]}]}, f)
        self.req = os.path.join(self.root, "req.txt")
        with open(self.req, "w", encoding="utf-8") as f:
            f.write("휴지통을 만들어 주세요.\n")
        self.envv = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR,
                         CHANGEBOARD_REPOS=self.repos_file, CHANGEBOARD_COLLECT="")

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def propose_fp(self):
        """대시보드 propose 줄 하나를 수집기가 처리한 상태(events.json)를 만든다 → 그 줄의 지문."""
        rows = [["2026-12-05T21:00:00+09:00", "po@example.invalid", "notes", "propose", "review=plan\n\n휴지통", "", ""]]
        proc = events.Processor(config.load_repos(self.repos_file), [], now=H.NOW)
        proc.run(rows)
        proc.save()
        return events.fingerprints(rows)[0]

    def run_script(self, *extra, name="add-trash-bin"):
        args = [H.BASH, SCRIPT, "--repo", self.repo, "--name", name, "--title", "휴지통", "--request-file", self.req,
                "--base", "main", "--source", "대시보드 · po"] + list(extra)
        return subprocess.run(args, env=self.envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)

    def proposal(self, name="add-trash-bin"):
        wt = os.path.join(self.root, "notes-" + name)
        with open(os.path.join(wt, "openspec/changes", name, "proposal.md"), encoding="utf-8") as f:
            return f.read()

    def test_review_plan_marker_is_what_the_collector_reads(self):
        p = self.run_script("--review-plan")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal()
        lines = prop.splitlines()
        i = [k for k, x in enumerate(lines) if x.startswith("- 받은 때: ")][0]
        self.assertTrue(lines[i].endswith("· 받은 곳: 대시보드 · po"))
        self.assertEqual(lines[i + 1], textutil.PLAN_REVIEW_LINE)
        self.assertEqual(textutil.plan_review_state(prop), "pending")
        self.assertIn("계획 검토: 먼저", p.stdout)
        # 세 문서 승인(record.md 「## 승인」)이 모이면 끝
        rec = "".join(textutil.approval_line("t", d, "g", "po") + "\n" for d in textutil.APPROVAL_DOCS)
        self.assertEqual(textutil.plan_review_state(prop, "## 승인\n\n" + rec), "approved")

    def test_po_request_marker_is_what_the_collector_reads(self):
        # (v1.18) --po-request → 「받은 때」 아래 PO 요청 줄, 수집기가 읽어 proposal 승인 없이 구현으로(글자 그대로 같은지)
        with open(SCRIPT, encoding="utf-8") as f:
            self.assertIn("PO_REQUEST_LINE='%s'" % textutil.PO_REQUEST_LINE, f.read())
        p = self.run_script("--po-request")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal()
        lines = prop.splitlines()
        i = [k for k, x in enumerate(lines) if x.startswith("- 받은 때: ")][0]
        self.assertEqual(lines[i + 1], textutil.PO_REQUEST_LINE)
        self.assertTrue(textutil.po_requested(prop))
        self.assertIn("요청자 역할: PO", p.stdout)

    def test_event_fp_po_requester_from_inbox(self):
        # (v1.18) 수집기가 propose 줄에 po 를 적고(owners · 역할 탭이 비면 누구나 PO), new-change.sh 가 그것을 읽어 PO 줄을 쓴다
        fp = self.propose_fp()
        line = [json.loads(x) for x in open(config.inbox_file(), encoding="utf-8") if x.strip()][-1]
        self.assertTrue(line["po"])
        p = self.run_script("--event-fp", fp, "--board", COLLECT)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(textutil.po_requested(self.proposal()))

    def test_event_fp_not_po_requester(self):
        # 역할 탭에서 PO 가 아닌 사람(uiux 만)이 올린 요청은 PO 줄 없이 — proposal 승인을 기다린다
        rows = [["2026-12-05T21:00:00+09:00", "ux@example.invalid", "notes", "propose", "휴지통", "", ""]]
        gate = roles.Gate({"ux@example.invalid": {"name": "유엑스", "roles": ["uiux"]}})
        proc = events.Processor(config.load_repos(self.repos_file), [], now=H.NOW, gate=gate)
        proc.run(rows)
        proc.save()
        line = [json.loads(x) for x in open(config.inbox_file(), encoding="utf-8") if x.strip()][-1]
        self.assertFalse(line["po"])
        p = self.run_script("--event-fp", events.fingerprints(rows)[0], "--board", COLLECT)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(textutil.po_requested(self.proposal()))

    def test_without_review_plan_no_marker(self):
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsNone(textutil.plan_review_state(self.proposal()))
        # (v1.3 「검수 요청」) 일을 마친 뒤 쓸 도구를 알려 준다 — 만든 직후에는 검수 요청 줄이 없다(「작업 중」)
        self.assertIn("review-request.sh", p.stdout)
        ch = os.path.join(self.root, "notes-add-trash-bin/openspec/changes/add-trash-bin")
        # (v1.35) record.md 에는 「구현 전 확인」의 「아직」 줄만 있다
        rec = open(os.path.join(ch, "record.md"), encoding="utf-8").read()
        self.assertIn("## 구현 전 확인", rec)
        self.assertNotIn("검수 요청", rec)

    def test_fresh_change_is_reception_until_proposal_is_written(self):
        """(v1.5) 새로 만든 change(커밋 · 코드 없음): 자리 글뿐인 proposal → 「접수」, --proposal-file 로 쓴 proposal → 「proposal 검토」.
        수집기가 new-change.sh 의 자리 글을 「요청뿐」으로 읽는지 실제 도구로 견준다."""
        from changeboard import core
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(textutil.proposal_written(self.proposal()))
        body = self.write("body.md", "## 해석한 의도\n\n1. 휴지통\n\n## Why\n\n- 지운 것을 되살릴 길이 없다.\n\n"
                                     "## What Changes\n\n- 30일 휴지통\n")
        p = self.run_script("--proposal-file", body, name="add-bin-two")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(textutil.proposal_written(self.proposal("add-bin-two")))
        repos = config.load_repos(self.repos_file)
        changes, _, _ = core.collect(repos, {}, None, now=H.NOW, log=lambda *a: None)
        st = dict((c["key"], c["stage"]) for c in changes)
        self.assertEqual((st["notes/add-trash-bin"], st["notes/add-bin-two"]), ("접수", "proposal 검토"))

    def test_event_fp_links_the_request(self):
        fp = self.propose_fp()
        p = self.run_script("--review-plan", "--event-fp", fp, "--board", COLLECT)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("change 만듦 — notes/add-trash-bin", p.stdout)
        self.assertEqual(load_json(config.requests_file(), {})["requests"][fp]["key"], "notes/add-trash-bin")
        # 다음 회차에 그 줄의 처리 결과가 바뀐다
        rows = [["2026-12-05T21:00:00+09:00", "po@example.invalid", "notes", "propose", "review=plan\n\n휴지통",
                 "2026-12-05T21:00:00+09:00", "접수 — change 로 만드는 중"]]
        proc = events.Processor(config.load_repos(self.repos_file), [], now=H.NOW + 60)
        writes = proc.run(rows)
        self.assertEqual(writes[0][1][0][1], "change 만듦 — notes/add-trash-bin")

    def test_event_fp_from_env_and_worktree_path(self):
        """--board 없이 CHANGEBOARD_COLLECT 로, --repo 에 작업 트리를 줘도 같은 저장소로 찾는다."""
        fp = self.propose_fp()
        other = os.path.join(self.root, "notes-other")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/other", other)
        self.envv["CHANGEBOARD_COLLECT"] = COLLECT
        args = [H.BASH, SCRIPT, "--repo", other, "--name", "x-one", "--title", "엑스", "--request-file", self.req,
                "--no-worktree", "--event-fp", fp]
        p = subprocess.run(args, env=self.envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(load_json(config.requests_file(), {})["requests"][fp]["key"], "notes/x-one")

    # ---- (v1.4) 음성 요청 · 저장소 미정 ----

    def auto_fp(self):
        """대시보드가 「알아서 정하기」 · 음성만으로 보낸 propose 줄을 수집기가 접수한 상태 → 그 줄의 지문."""
        body = ("review=none\n\n첨부:\n- kind=audio mime=audio/webm dur=83 음성 요청 2026-12-06 13-05.webm "
                "https://drive.google.com/file/d/VOICE0001/view")
        rows = [["2026-12-05T21:00:00+09:00", "po@example.invalid", "auto", "propose", body, "", ""]]
        proc = events.Processor(config.load_repos(self.repos_file), [], now=H.NOW)
        proc.run(rows)
        proc.save()
        self.assertEqual(proc.events["processed"][events.fingerprints(rows)[0]]["result"], events.RESULT_AUTO)
        return rows, events.fingerprints(rows)[0]

    def run_raw(self, *args):
        return subprocess.run([H.BASH, SCRIPT, "--repo", self.repo, "--base", "main"] + list(args), env=self.envv,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)

    def write(self, name, text):
        path = os.path.join(self.root, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_transcript_only(self):
        """음성만 보낸 요청: --request-file 없이 --transcript — 「요청」 절에 받아쓰기 머리와 인용, 음성 주소는 첨부 줄."""
        tr = self.write("transcript.txt", "메모 앱에서 음성으로 검색할 수 있게 해 주세요.\n사용 설명서에도 한 쪽 적어 주세요.\n")
        link = "[음성 요청 2026-12-06 13-05.webm](https://drive.google.com/file/d/VOICE0001/view)"
        p = self.run_raw("--name", "voice-memo-search", "--title", "음성으로 메모 찾기", "--transcript", tr,
                         "--attach", link, "--source", "대시보드 · po")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal("voice-memo-search")
        self.assertIn("## 요청\n\n> (음성 받아쓰기 — whisper 로 자동, 틀린 낱말이 있을 수 있음)\n"
                      "> 메모 앱에서 음성으로 검색할 수 있게 해 주세요.\n> 사용 설명서에도 한 쪽 적어 주세요.\n\n- 받은 때: ", prop)
        self.assertIn("\n- 첨부: " + link + "\n", prop)
        # 수집기가 읽는 「요청」(스냅숏 · 시트 「요청」 칸)에 받아쓴 글이 들어간다
        self.assertIn("음성으로 검색할 수 있게", textutil.parse_request(prop))

    def test_text_and_transcript(self):
        tr = self.write("transcript.txt", "그리고 휴지통은 30일 뒤에 비워 주세요.")       # 끝 줄바꿈 없음도
        p = self.run_raw("--name", "trash-voice", "--title", "휴지통", "--request-file", self.req, "--transcript", tr)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("## 요청\n\n> 휴지통을 만들어 주세요.\n>\n> (음성 받아쓰기 — whisper 로 자동, 틀린 낱말이 있을 수 있음)\n"
                      "> 그리고 휴지통은 30일 뒤에 비워 주세요.\n\n- 받은 때: ", self.proposal("trash-voice"))

    def test_needs_text_or_transcript(self):
        p = self.run_raw("--name", "nothing", "--title", "없음")
        self.assertEqual(p.returncode, 2)
        self.assertIn("--transcript 로도 됨", p.stderr)
        p = self.run_raw("--name", "empty-tr", "--title", "없음", "--transcript", self.write("e.txt", ""))
        self.assertEqual(p.returncode, 2)
        self.assertIn("받아쓴 글 파일이 없거나 비었음", p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.root, "notes-nothing")))

    # (2026-12-06 사용자 「원문만 넣지 말고 의도를 해석해 맥락을 보강해서」) --proposal-file
    PROPOSAL_BODY = ("## 해석한 의도\n\n지운 메모를 30일 동안 되살릴 수 있게 한다.\n\n## Why\n\n잘못 지운 메모를 찾을 길이 없다.\n\n"
                     "## What Changes\n\n- 휴지통 목록 · 되살리기\n\n## 범위 밖\n\n- 영구 삭제 예약\n\n"
                     "## 확인할 것 · 위임 판단\n\n- 30일(위임 판단)\n")

    def test_proposal_file_goes_under_the_request(self):
        p = self.run_script("--proposal-file", self.write("prop.md", self.PROPOSAL_BODY), name="trash-prop")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal("trash-prop")
        self.assertTrue(prop.startswith("# 휴지통\n\n## 요청\n\n> 휴지통을 만들어 주세요.\n\n- 받은 때: "), prop)
        self.assertTrue(prop.endswith("· 받은 곳: 대시보드 · po\n\n" + self.PROPOSAL_BODY), prop)   # 원문 절 바로 아래, 글자 그대로
        self.assertNotIn("오케스트레이터가 채운다", prop)
        self.assertNotIn("proposal 보강 필요", p.stderr)
        self.assertIn("휴지통을 만들어 주세요.", textutil.parse_request(prop))                       # 요청 원문은 그대로 읽힌다

    def test_without_proposal_file_leaves_placeholders_and_warns(self):
        p = self.run_script(name="trash-raw")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal("trash-raw")
        for h in ("## 해석한 의도", "## Why", "## What Changes"):
            self.assertIn("\n" + h + "\n", prop)
        self.assertIn("채우기 전까지 보드 단계는 「접수」", prop)
        self.assertIn("proposal 보강 필요", p.stderr)

    def test_proposal_file_is_checked(self):
        p = self.run_script("--proposal-file", self.write("noWhy.md", "## 해석한 의도\n\n뜻\n\n## What Changes\n\n- 하나\n"),
                            name="bad-one")
        self.assertEqual(p.returncode, 2)
        self.assertIn("「## Why」 · 「## What Changes」", p.stderr)
        p = self.run_script("--proposal-file", self.write("req.md", "## 요청\n\n> 가짜\n\n" + self.PROPOSAL_BODY), name="bad-two")
        self.assertEqual(p.returncode, 2)
        self.assertIn("「## 요청」 절을 넣지 않는다", p.stderr)
        p = self.run_script("--proposal-file", os.path.join(self.root, "없음.md"), name="bad-three")
        self.assertEqual(p.returncode, 2)
        for n in ("bad-one", "bad-two", "bad-three"):
            self.assertFalse(os.path.exists(os.path.join(self.root, "notes-" + n)))              # 검사가 작업 트리보다 먼저
        self.assertFalse(os.path.exists(os.path.join(self.root, "notes-empty-tr")))

    def test_split_request_accumulates_keys(self):
        """저장소 미정 요청을 change 둘로 나눔: 같은 --event-fp 로 두 번 → link-request --add 로 key 가 쌓인다."""
        rows, fp = self.auto_fp()
        tr = self.write("transcript.txt", "메모를 음성으로 찾게 해 주세요. 설명서도 써 주세요.\n")
        for name in ("voice-memo-search", "voice-memo-guide"):
            p = self.run_raw("--name", name, "--title", name, "--transcript", tr, "--event-fp", fp, "--board", COLLECT)
            self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("change 만듦 — notes/voice-memo-search · notes/voice-memo-guide", p.stdout)
        item = load_json(config.requests_file(), {})["requests"][fp]
        self.assertEqual(item["keys"], ["notes/voice-memo-search", "notes/voice-memo-guide"])
        self.assertEqual(item["repo"], "auto")
        rows[0][5:7] = ["2026-12-05T21:00:00+09:00", events.RESULT_AUTO]
        proc = events.Processor(config.load_repos(self.repos_file), [], now=H.NOW + 60)
        writes = proc.run(rows)
        self.assertEqual(writes[0][1][0][1], "change 만듦 — notes/voice-memo-search · notes/voice-memo-guide")

    def test_v13_collector_without_add_still_links(self):
        """본 체크아웃이 아직 v1.3 수집기(link-request 에 --add 가 없음)여도 예전처럼 잇는다(--add 를 넘기지 않음)."""
        fp = self.propose_fp()
        oldc = os.path.join(self.root, "oldc")
        os.makedirs(oldc)
        os.symlink(os.path.join(os.path.dirname(COLLECT), "changeboard"), os.path.join(oldc, "changeboard"))
        with open(COLLECT, encoding="utf-8") as f:
            src = f.read()
        # --add 를 모르는 collect.py 흉내: 그 인자 · 검사를 뺀다
        src = re.sub(r'    ap\.add_argument\("--add",[^\n]*\n[^\n]*\n', "", src)
        src = re.sub(r'    if a\.add and not a\.key:\n[^\n]*\n', "", src).replace("add=a.add", "add=False")
        self.assertNotIn('"--add"', src)
        with open(os.path.join(oldc, "collect.py"), "w", encoding="utf-8") as f:
            f.write(src)
        p = self.run_script("--event-fp", fp, "--board", os.path.join(oldc, "collect.py"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("경고", p.stderr)
        self.assertEqual(load_json(config.requests_file(), {})["requests"][fp]["keys"], ["notes/add-trash-bin"])

    def test_link_failure_only_warns(self):
        p = self.run_script("--event-fp", "f" * 40, "--board", COLLECT)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("경고: 대시보드 줄을 잇지 못함", p.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "notes-add-trash-bin/openspec/changes/add-trash-bin/proposal.md")))
        p = self.run_script("--event-fp", "f" * 40, "--board", os.path.join(self.root, "nope.py"), name="second")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("수집기(collect.py)를 찾지 못해", p.stderr)
        # 모양이 틀린 지문은 만들기 전에 거절
        p = self.run_script("--event-fp", "xyz", name="third")
        self.assertEqual(p.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(self.root, "notes-third")))



REVIEW_SCRIPT = os.environ.get("CHANGEBOARD_REVIEW_REQUEST") or os.path.join(config.TOOLS_DIR, "review-request.sh")


@unittest.skipUnless(os.path.isfile(REVIEW_SCRIPT) and H.BASH, "review-request.sh 또는 bash 없음")
class ReviewRequestScriptTest(unittest.TestCase):
    """(v1.3 「검수 요청」) review-request.sh 가 쓰는 줄 = 수집기가 읽는 줄(textutil.review_requested)."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.ch = H.write_change(self.root, "x", "엑스")
        H.write_verify(self.ch)          # 검수 요청 관문(verify.md 통과) — 관문 자체는 ReviewRequestVerifyGateTest
        self.rec = os.path.join(self.ch, "record.md")

    def tearDown(self):
        self.env.__exit__()

    def run_script(self, *args):
        return subprocess.run([H.BASH, REVIEW_SCRIPT] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=dict(os.environ, CHANGEBOARD_ROOT=os.path.join(self.root, "없는-보드")),   # 다른 관문은 건너뜀(test_common_tools 가 본다)
                              text=True, timeout=60)

    def read(self):
        with open(self.rec, encoding="utf-8") as f:
            return f.read()

    def test_prefix_is_the_same(self):
        with open(REVIEW_SCRIPT, encoding="utf-8") as f:
            line = [x for x in f if x.startswith("REVIEW_REQUEST_PREFIX=")][0]
        self.assertEqual(line.strip(), "REVIEW_REQUEST_PREFIX='%s'" % textutil.REVIEW_REQUEST_PREFIX)

    def test_write_move_and_clear(self):
        # record.md 가 없으면 머리와 함께 만든다
        p = self.run_script(self.ch, "--at", "2026-12-06 10:00")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.read(), "# 기록 — x\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-06 10:00\n")
        self.assertEqual(textutil.review_requested(self.read()), "2026-12-06 10:00")
        # 다시 쓰면 줄 하나만(시각만 바뀜) — 승인 절 · 다른 글은 그대로
        with open(self.rec, "a", encoding="utf-8") as f:
            f.write("\n## 승인\n\n- 2026-12-06T10:01:00+09:00 · proposal · PO · 하윤\n")
        p = self.run_script(self.ch, "--at", "2026-12-06 11:00")
        self.assertEqual(p.returncode, 0, p.stderr)
        text = self.read()
        self.assertEqual(text.count(textutil.REVIEW_REQUEST_PREFIX), 1)
        self.assertEqual(textutil.review_requested(text), "2026-12-06 11:00")
        self.assertEqual(set(textutil.parse_approvals(text)), {"proposal"})
        # 승인이 더 와도(수집기 add_approval) 검수 요청 줄은 그대로 읽힌다
        text = textutil.add_approval(text, textutil.approval_line("t", "spec", "비즈니스", "도윤"))
        self.assertEqual(set(textutil.parse_approvals(text)), {"proposal", "spec"})
        self.assertEqual(textutil.review_requested(text), "2026-12-06 11:00")
        # --clear: 다시 일을 시작할 때 — 줄과 절 머리를 지운다
        with open(self.rec, "w", encoding="utf-8") as f:
            f.write(text)
        p = self.run_script(self.ch, "--clear")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsNone(textutil.review_requested(self.read()))
        self.assertNotIn("## 검수 요청", self.read())
        self.assertEqual(set(textutil.parse_approvals(self.read())), {"proposal", "spec"})

    def test_fenced_example_is_not_a_request(self):
        with open(self.rec, "w", encoding="utf-8") as f:
            f.write("# 기록\n\n```\n- 검수 요청 · 2026-12-06 10:00\n```\n\n`- 검수 요청 · <시각>` 을 쓰면 된다\n")
        self.assertIsNone(textutil.review_requested(self.read()))
        p = self.run_script(self.ch, "--clear")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("```\n- 검수 요청 · 2026-12-06 10:00\n```", self.read())     # 울타리 안 예시는 그대로

    def test_refuses_what_is_not_a_change(self):
        self.assertEqual(self.run_script(self.root).returncode, 2)                        # openspec/changes 밖
        arch = H.write_change(self.root, "y", "와이", archive_date="2026-12-01")
        self.assertEqual(self.run_script(arch).returncode, 2)                            # archive 된 것
        self.assertEqual(self.run_script(os.path.join(self.root, "nope")).returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(arch, "record.md")))


def _gate_script():
    try:
        with open(REVIEW_SCRIPT, encoding="utf-8") as f:
            t = f.read()
        return "verify.md" in t and "--skip-verify" in t
    except OSError:
        return False


@unittest.skipUnless(_gate_script(), "review-request.sh 새 판(검수 요청 관문 · verify.md) 없음")
class ReviewRequestVerifyGateTest(unittest.TestCase):
    """(2026-12-09~) review-request.sh 검수 요청 관문 — spec-check 가 쓴 verify.md 가 지금 문서(proposal · specs · design)를
    본 「판정: 통과」여야 받는다(아니면 종료 4 · 줄을 쓰지 않음). 통과가 아니어도 record.md 「## 승인」에 proposal · spec · design
    승인(수집기가 쓴 줄)이 다 있으면 받고, --skip-verify "<까닭>" 은 「- 검증 생략 · …」 줄을 남기고 건너뛴다.
    archive 미리 보기는 CHANGEBOARD_OPENSPEC 을 없는 경로로 두어 건너뛴다(그쪽은 test_archive_precheck)."""

    AT = "2026-12-09 10:00"

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.ch = H.write_change(self.root, "x", "엑스")
        self.rec = os.path.join(self.ch, "record.md")

    def tearDown(self):
        self.env.__exit__()

    def run_script(self, *args):
        e = dict(os.environ, CHANGEBOARD_OPENSPEC=os.path.join(self.root, "없는-openspec"), CHANGEBOARD_ROOT=os.path.join(self.root, "없는-보드"))
        return subprocess.run([H.BASH, REVIEW_SCRIPT, self.ch, "--at", self.AT] + list(args), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, timeout=60, env=e)

    def read(self):
        with open(self.rec, encoding="utf-8") as f:
            return f.read()

    def accepted(self):
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(textutil.review_requested(self.read()), self.AT)
        return p

    def refused(self, needle):
        before = self.read() if os.path.exists(self.rec) else None
        p = self.run_script()
        self.assertEqual(p.returncode, 4, p.stdout + p.stderr)
        self.assertIn(needle, p.stderr)
        self.assertEqual(self.read() if os.path.exists(self.rec) else None, before)      # 줄을 쓰지 않음
        return p

    def put(self, rel, text):
        H.write(os.path.join(self.ch, rel), text)

    def test_no_verify_refused(self):
        self.refused("검수 요청 거절 — 검증(verify.md)이 없음")
        self.assertFalse(os.path.exists(self.rec))

    def test_passing_verify_accepted(self):
        H.write_verify(self.ch)
        self.accepted()
        self.assertNotIn("검증 생략", self.read())

    def test_failing_verdict_refused(self):
        H.write_verify(self.ch, verdict="고칠 것 1 · 물을 것 0")
        self.refused("검수 요청 거절 — 검증 판정이 통과가 아님(판정: 고칠 것 1 · 물을 것 0)")

    def test_stale_verify_refused_until_checked_again(self):
        """검증 뒤 proposal · specs 델타 · design 중 무엇이 바뀌어도(새로 생겨도) 낡은 검증 — 다시 검증하면 받는다."""
        changes = [
            ("proposal.md", lambda t: t + "\n## What Changes\n\n- 더 함\n"),
            ("specs/cap-a/spec.md", lambda t: t.replace("나\n", "다\n")),
            ("specs/cap-b/spec.md", lambda t: H.VALID_DELTA),
            ("design.md", lambda t: "# 설계\n\n바꾼 설계\n"),
        ]
        for rel, edit in changes:
            with self.subTest(rel=rel):
                H.write_verify(self.ch)
                path = os.path.join(self.ch, rel)
                old = ""
                if os.path.exists(path):
                    with open(path, encoding="utf-8") as f:
                        old = f.read()
                self.put(rel, edit(old))
                self.refused("검수 요청 거절 — 검증 뒤 proposal · specs · design 이 바뀌었음")
        H.write_verify(self.ch)
        self.accepted()

    def test_other_files_and_plan_line_do_not_stale(self):
        """지문은 proposal · design · specs 의 .md 만 — tasks · record · 코드 · 계획 검토 표시 줄은 검증을 낡게 하지 않는다."""
        H.write_verify(self.ch)
        self.put("tasks.md", "- [x] 가\n")
        self.put("research/20261209-x.md", "# 연구\n")
        self.put("specs/cap-a/shot.png", "그림 대신\n")
        with open(os.path.join(self.ch, "proposal.md"), encoding="utf-8") as f:
            t = f.read()
        self.put("proposal.md", t.replace("- 받은 때:", textutil.PLAN_REVIEW_LINE + "\n- 받은 때:"))
        self.accepted()

    def test_three_approvals_accepted_without_passing_verify(self):
        """사람이 지적을 보고 proposal · spec · design 을 다 승인했으면 verify.md 없이도 · 통과가 아니어도 받는다. 거절 줄은 세지 않는다."""
        line = lambda doc: textutil.approval_line("2026-12-09T09:00:00+09:00", doc, "PO", "하윤")
        text = textutil.add_approval("# 기록 — x\n", line("proposal"))
        text = textutil.add_approval(text, line("spec"))
        text = textutil.add_approval(text, textutil.reject_line("2026-12-09T09:03:00+09:00", "design", "PO", "하윤", "다시"))
        with open(self.rec, "w", encoding="utf-8") as f:
            f.write(text)
        self.refused("검증(verify.md)이 없음")                       # 둘 + 거절 하나 — 아직
        H.write_verify(self.ch, verdict="고칠 것 2 · 물을 것 1")
        self.refused("검증 판정이 통과가 아님")
        with open(self.rec, "w", encoding="utf-8") as f:
            f.write(textutil.add_approval(text, line("design")))
        self.accepted()                                             # 셋 다 승인 — 판정이 통과가 아니어도 받음
        os.remove(os.path.join(self.ch, "verify.md"))
        self.accepted()                                             # verify.md 가 없어도 받음

    def test_skip_verify_writes_reason_once(self):
        p = self.run_script("--skip-verify", "스펙 없는 데모 change")
        self.assertEqual(p.returncode, 0, p.stderr)
        text = self.read()
        self.assertEqual(textutil.review_requested(text), self.AT)
        self.assertEqual(text.count("- 검증 생략 · "), 1)
        self.assertIn("- 검증 생략 · %s · 스펙 없는 데모 change" % self.AT, text)
        p = self.run_script("--skip-verify", "다시")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.read().count("- 검증 생략 · "), 1)                 # 두 번 부르면 줄 하나
        p = self.run_script("--skip-verify", "두\n줄")
        self.assertEqual(p.returncode, 2)                                         # 까닭은 한 줄

    def test_clear_does_not_check(self):
        with open(self.rec, "w", encoding="utf-8") as f:
            f.write("# 기록 — x\n\n## 검수 요청\n\n- 검수 요청 · 2026-12-09 09:00\n")
        p = self.run_script("--clear")                              # verify.md 가 없어도 지우기는 된다
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsNone(textutil.review_requested(self.read()))

    def test_docs_hash_matches_spec_check(self):
        """helpers.docs_hash = spec-check.py docs_hash(verify.md 를 쓰는 쪽). review-request.sh 쪽과 같은지는 위 시험들이 본다."""
        tool = os.path.join(os.path.dirname(REVIEW_SCRIPT), "spec-check.py")
        if not os.path.isfile(tool):
            self.skipTest("spec-check.py 없음")
        import importlib.util
        spec = importlib.util.spec_from_file_location("spec_check_under_test", tool)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.put("design.md", "# 설계\n\n" + textutil.PLAN_REVIEW_LINE + "\n본문\n")
        self.put("specs/cap-b/spec.md", H.VALID_DELTA)
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)        # 공용 도구 쪽 open().read()
            self.assertEqual(H.docs_hash(self.ch), mod.docs_hash(self.ch))


PATCH = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "change-tools", "new-change.sh.patch")


def script_with_type(tmp):
    """(v1.13) --type · --follows 를 아는 new-change.sh — 공용 도구가 이미 알면 그것, 아니면 이 저장소의 패치를 임시 사본에 적용한 것(못 하면 None)."""
    with open(SCRIPT, encoding="utf-8") as f:
        if "--type)" in f.read():
            return SCRIPT
    dst = os.path.join(tmp, "new-change.sh")
    shutil.copyfile(SCRIPT, dst)
    p = subprocess.run(["patch", "-s", "-p1", "-d", tmp, "-i", PATCH], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        return None
    # 같은 폴더의 attach.py 를 찾는다 — 첨부가 없는 시험이라 부르지 않지만 모양은 맞춘다
    return dst


@unittest.skipUnless(os.path.isfile(SCRIPT) and shutil.which("openspec") and shutil.which("patch"), "new-change.sh · openspec · patch 없음")
class TypeFollowsTest(unittest.TestCase):
    """(v1.13) new-change.sh --type · --follows → proposal 「## 요청」의 `- 유형:` · `- 고치는 change:` 줄을 수집기가 그대로 읽는다."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.repo = H.make_repo(self.root, "notes")
        H.commit_all(self.repo, "main")
        self.req = os.path.join(self.root, "req.txt")
        with open(self.req, "w", encoding="utf-8") as f:
            f.write("고쳐 주세요.\n")
        self.script = script_with_type(self.root)
        if not self.script:
            self.skipTest("패치를 적용하지 못함(공용 new-change.sh 가 바뀜) — tools/change-tools/new-change.sh.patch 를 다시 만들 것")
        self.envv = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR, CHANGEBOARD_COLLECT="")

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def run_script(self, *extra, name="fix-x"):
        args = [H.BASH, self.script, "--repo", self.repo, "--name", name, "--title", "고치기", "--request-file", self.req, "--base", "main"] + list(extra)
        return subprocess.run(args, env=self.envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)

    def proposal(self, name="fix-x"):
        with open(os.path.join(self.root, "notes-" + name, "openspec/changes", name, "proposal.md"), encoding="utf-8") as f:
            return f.read()

    def test_constants_match_the_collector(self):
        from changeboard import people
        with open(self.script, encoding="utf-8") as f:
            body = f.read()
        m = re.search(r"^CHANGE_TYPES=\((.*)\)$", body, re.M)
        self.assertEqual(re.findall(r"'([^']*)'", m.group(1)), people.TYPES)
        self.assertIn("TYPE_PREFIX='%s'" % textutil.TYPE_PREFIX, body)
        self.assertIn("FOLLOWS_PREFIX='%s'" % textutil.FOLLOWS_PREFIX, body)

    def test_type_and_follows_lines(self):
        p = self.run_script("--type", "문서", "--follows", "notes/old-thing", "--review-plan")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal()
        self.assertIn("\n- 유형: 문서 · 영상\n", prop)
        self.assertEqual(textutil.parse_type_line(prop), "문서 · 영상")
        self.assertEqual(textutil.parse_follows(prop), "notes/old-thing")
        self.assertEqual(textutil.plan_review_state(prop), "pending")          # 계획 검토 줄도 그대로
        self.assertIn("유형: 문서 · 영상", p.stdout)
        p = self.run_script("--type", "결함 수정", name="fix-y")
        self.assertEqual(textutil.parse_type_line(self.proposal("fix-y")), "결함 수정")
        self.assertIsNone(textutil.parse_follows(self.proposal("fix-y")))

    def test_bad_values_are_refused_before_making_anything(self):
        p = self.run_script("--type", "버그")
        self.assertEqual(p.returncode, 2)
        self.assertIn("모르는 유형", p.stderr)
        p = self.run_script("--follows", "그냥 글")
        self.assertEqual(p.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(self.root, "notes-fix-x")))


SAME_PATCH = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "change-tools", "new-change.sh.same-issue.patch")


def script_with_same_issue(tmp):
    """(v1.15) --follows-kind · --follows-why 를 아는 new-change.sh — 공용 도구가 이미 알면 그것, 아니면 패치를 임시 사본에(못 하면 None)."""
    src = script_with_type(tmp)
    if not src:
        return None
    with open(src, encoding="utf-8") as f:
        if "--follows-kind)" in f.read():
            return src
    d = os.path.join(tmp, "same")
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, "new-change.sh")
    shutil.copyfile(src, dst)
    p = subprocess.run(["patch", "-s", "-p1", "-d", d, "-i", SAME_PATCH], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return dst if p.returncode == 0 else None


@unittest.skipUnless(os.path.isfile(SCRIPT) and shutil.which("openspec") and shutil.which("patch"), "new-change.sh · openspec · patch 없음")
class SameIssueLineTest(TypeFollowsTest):
    """(v1.15) new-change.sh --follows <key> --follows-kind · --follows-why → `- 같은 이슈:` 줄을 수집기가 그대로 읽는다(same-issue.py newChangeArgs)."""

    def setUp(self):
        super().setUp()
        self.script = script_with_same_issue(self.root)
        if not self.script:
            self.skipTest("패치를 적용하지 못함(공용 new-change.sh 가 바뀜) — tools/change-tools/new-change.sh.same-issue.patch 를 다시 만들 것")

    def test_constants_match_the_collector(self):
        super().test_constants_match_the_collector()
        with open(self.script, encoding="utf-8") as f:
            self.assertIn("SAME_ISSUE_PREFIX='%s'" % textutil.SAME_ISSUE_PREFIX, f.read())

    def test_same_issue_line(self):
        p = self.run_script("--follows", "notes/paste-freeze", "--follows-kind", "same-problem", "--follows-why", "표 붙여 넣기 멈춤이\n다시 · 또")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal()
        self.assertIn("\n- 고치는 change: notes/paste-freeze\n- 같은 이슈: 같은 문제 다시 · 표 붙여 넣기 멈춤이 다시 · 또\n", prop)
        self.assertEqual(textutil.parse_follows(prop), "notes/paste-freeze")
        self.assertEqual(textutil.parse_same_issue(prop), ("same-problem", "표 붙여 넣기 멈춤이 다시 · 또"))
        self.assertIn("같은 이슈: 같은 문제 다시", p.stdout)
        p = self.run_script("--follows", "notes/x", "--follows-kind", "same-request", name="fix-y")
        self.assertEqual(textutil.parse_same_issue(self.proposal("fix-y")), ("same-request", None))

    def test_same_issue_refusals(self):
        for extra in (("--follows-kind", "same-problem"), ("--follows", "notes/x", "--follows-kind", "related"),
                      ("--follows", "notes/x", "--follows-kind", "비슷함")):
            p = self.run_script(*extra)
            self.assertEqual(p.returncode, 2, extra)
        self.assertFalse(os.path.exists(os.path.join(self.root, "notes-fix-x")))



SALES_LINK_PATCH = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "change-tools", "new-change.sh.sales-link.patch")


def script_with_link(tmp):
    """(v1.22) --link 를 아는 new-change.sh — 공용 도구가 이미 알면 그것, 아니면 이 저장소의 패치를 임시 사본에(못 하면 None)."""
    with open(SCRIPT, encoding="utf-8") as f:
        if "--link)" in f.read():
            return SCRIPT
    d = os.path.join(tmp, "link")
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, "new-change.sh")
    shutil.copyfile(SCRIPT, dst)
    p = subprocess.run(["patch", "-s", "-p1", "-d", d, "-i", SALES_LINK_PATCH], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return dst if p.returncode == 0 else None


@unittest.skipUnless(os.path.isfile(SCRIPT) and shutil.which("openspec") and shutil.which("patch"), "new-change.sh · openspec · patch 없음")
class SalesLinkLineTest(unittest.TestCase):
    """(v1.22) new-change.sh --link · inbox propose 줄의 link → proposal 「## 요청」의 `- 고객: CU-… · 이슈: IS-…` 줄을 수집기가 그대로 읽는다."""

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.gitsb = H.GitSandbox(self.root).__enter__()
        self.repo = H.make_repo(self.root, "notes")
        H.commit_all(self.repo, "main")
        self.repos_file = os.path.join(self.root, "repos.json")
        with open(self.repos_file, "w") as f:
            json.dump({"repos": [{"short": "notes", "repo": None, "paths": [self.repo]}]}, f)
        self.req = os.path.join(self.root, "req.txt")
        with open(self.req, "w", encoding="utf-8") as f:
            f.write("로그인이 느려요.\n")
        self.envv = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR,
                         CHANGEBOARD_REPOS=self.repos_file, CHANGEBOARD_COLLECT="")
        self.script = script_with_link(self.root)
        if not self.script:
            self.skipTest("패치를 적용하지 못함(공용 new-change.sh 가 바뀜) — tools/change-tools/new-change.sh.sales-link.patch 를 다시 만들 것")

    def tearDown(self):
        self.gitsb.__exit__()
        self.env.__exit__()

    def proposal(self, name):
        with open(os.path.join(self.root, "notes-" + name, "openspec/changes", name, "proposal.md"), encoding="utf-8") as f:
            return f.read()

    def run_script(self, *extra, name="fix-login"):
        args = [H.BASH, self.script, "--repo", self.repo, "--name", name, "--title", "로그인", "--request-file", self.req,
                "--base", "main", "--source", "영업 · 영업B"] + list(extra)
        return subprocess.run(args, env=self.envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)

    def test_prefix_matches_the_collector(self):
        with open(self.script, encoding="utf-8") as f:
            self.assertIn('parts = ["고객: " + ids.get("고객", "-")]', f.read())
        self.assertEqual(textutil.link_line("CU-0007", "OP-0031", "IS-0123"), "- 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123")

    def test_explicit_link(self):
        p = self.run_script("--link", "고객=CU-0007 영업기회=OP-0031 이슈=IS-0123")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal("fix-login")
        self.assertIn("\n- 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123\n", prop)
        self.assertEqual(textutil.parse_link(prop), {"customer": "CU-0007", "opportunity": "OP-0031", "issue": "IS-0123"})
        # 연결 줄이 있어도 받은 곳 · PO 줄 읽기는 그대로
        self.assertEqual(textutil.parse_source(prop), "영업 · 영업B")

    def test_bad_ids_refused(self):
        for spec in ("고객=가나정밀", "고객=CU-7", "이슈=IS-12 고객=CU-0007", "고객=CU-0007 거래처=X"):
            p = self.run_script("--link", spec, name="fix-bad")
            self.assertEqual(p.returncode, 2, spec)
        self.assertFalse(os.path.exists(os.path.join(self.root, "notes-fix-bad")))

    def test_no_link_no_line(self):
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("- 고객:", self.proposal("fix-login"))

    def test_link_from_inbox_event(self):
        """--event-fp: 수집기가 inbox propose 줄에 적은 link(영업 비서의 연결: 묶음)를 저절로 쓴다. 영업 담당은 PO 가 아니다."""
        sales = {"people": {"sales@example.com": {"name": "영업B", "roles": ["sales"]}}}
        rows = [["2026-12-20T10:00:00+09:00", "sales@example.com", "notes", "propose",
                 "review=none\n\n로그인이 느려요\n\n연결:\n- 고객=CU-0007 이슈=IS-0123 영업기회=OP-0031", "", ""]]
        proc = events.Processor(config.load_repos(self.repos_file), [], now=H.NOW, gate=roles.Gate(sales["people"]))
        proc.run([], sales_rows=rows)                       # (v1.23) 영업 줄은 「영업 받은 사건」 탭으로
        proc.save()
        fp = events.fingerprints(rows, events.SALES_SALT)[0]
        p = self.run_script("--event-fp", fp, "--source", "영업 · 영업B")
        self.assertEqual(p.returncode, 0, p.stderr)
        prop = self.proposal("fix-login")
        self.assertEqual(textutil.parse_link(prop), {"customer": "CU-0007", "opportunity": "OP-0031", "issue": "IS-0123"})
        self.assertNotIn("요청자 역할: PO", prop)          # proposal 승인이 필요하다(v1.18)


if __name__ == "__main__":
    unittest.main()
