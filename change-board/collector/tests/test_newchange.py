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
from changeboard import config, events, textutil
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

    def test_without_review_plan_no_marker(self):
        p = self.run_script()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsNone(textutil.plan_review_state(self.proposal()))
        # (v1.3 「검수 요청」) 일을 마친 뒤 쓸 도구를 알려 준다 — 만든 직후에는 검수 요청 줄이 없다(「작업 중」)
        self.assertIn("review-request.sh", p.stdout)
        ch = os.path.join(self.root, "notes-add-trash-bin/openspec/changes/add-trash-bin")
        self.assertFalse(os.path.exists(os.path.join(ch, "record.md")))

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
        self.rec = os.path.join(self.ch, "record.md")

    def tearDown(self):
        self.env.__exit__()

    def run_script(self, *args):
        return subprocess.run([H.BASH, REVIEW_SCRIPT] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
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

if __name__ == "__main__":
    unittest.main()
