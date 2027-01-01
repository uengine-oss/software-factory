"""(v1.4) 새 요청 — 음성만으로 보내기 · 저장소는 알아서 배분.

- propose 줄의 key `auto` = 저장소 미정: 「모르는 저장소」가 아니라 「접수 — 저장소 배분 대기」, inbox 줄의 repo · repoPath 는 null 이고
  고를 수 있는 저장소(repos)를 싣는다.
- 글이 없어도 첨부(음성 · 파일 · 링크)가 하나라도 있으면 받는다. 첨부 줄 앞의 `kind=` · `mime=` · `dur=` 낱말 → kind · mime · seconds.
- link-request 는 한 줄에 key 여럿(되풀이 · 쉼표) → 「change 만듦 — <key1> · <key2>」, --fail 은 그대로.

임시 git 저장소 · 임시 상태 폴더 · 가짜 시트로만 돈다(실제 시트 · 드라이브 · launchd 는 건드리지 않음).
"""
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout

import helpers as H
import collect
from changeboard import config, events, roles
from changeboard.runner import run_once
from changeboard.sheet import TAB_EVENTS, TAB_INFO, load_json, save_json

T0 = H.NOW
VOICE_URL = "https://drive.google.com/file/d/VOICE0001/view"
VOICE_LINE = "- kind=audio mime=audio/webm dur=83 음성 요청 2026-12-06 13-05.webm " + VOICE_URL


def ev(kind, key, text="", who="po@example.invalid", at="2026-12-06T13:05:00+09:00"):
    return [at, who, key, kind, text, "", ""]


def apply(rows, writes):
    for rng, vals in writes:
        r = int(rng.split("!F")[1].split(":")[0])
        rows[r - 2][5], rows[r - 2][6] = vals[0]


def voice_only(review="none", extra=()):
    return "review=%s\n\n첨부:\n%s" % (review, "\n".join((VOICE_LINE,) + tuple(extra)))


class ParseAttachmentTest(unittest.TestCase):
    def test_tokens(self):
        a = events.parse_attachment(VOICE_LINE[2:])
        self.assertEqual(a, {"name": "음성 요청 2026-12-06 13-05.webm", "url": VOICE_URL, "kind": "audio",
                             "mime": "audio/webm", "seconds": 83})
        # 업로드한 파일: kind=file · mime(대소문자는 소문자로)
        self.assertEqual(events.parse_attachment("kind=file mime=Image/PNG 화면 설계.png https://drive.google.com/file/d/F/view"),
                         {"name": "화면 설계.png", "url": "https://drive.google.com/file/d/F/view", "kind": "file", "mime": "image/png"})
        # 낱말 사이 빈칸 · 탭, 이름 안의 빈칸은 그대로
        self.assertEqual(events.parse_attachment("kind=audio\t dur=5   끌어온   메모.m4a https://x.example/a")["name"], "끌어온   메모.m4a")

    def test_inferred_kind_and_default_names(self):
        self.assertEqual(events.parse_attachment("https://drive.google.com/file/d/ABC_-1/view"),
                         {"name": "파일", "url": "https://drive.google.com/file/d/ABC_-1/view", "kind": "file"})
        self.assertEqual(events.parse_attachment("https://example.com/x")["kind"], "link")
        self.assertEqual(events.parse_attachment("kind=audio https://drive.google.com/file/d/V/view")["name"], "음성")
        self.assertIsNone(events.parse_attachment("kind=audio 이름만"))

    def test_bad_token_values_are_dropped(self):
        a = events.parse_attachment("kind=video mime=오디오 dur=1:23 dur=-1 녹음.webm https://drive.google.com/file/d/V/view")
        self.assertEqual(a, {"name": "녹음.webm", "url": "https://drive.google.com/file/d/V/view", "kind": "file"})
        # 모르는 낱말(key=…)은 이름의 일부
        self.assertEqual(events.parse_attachment("size=3 a.txt https://x.example/a")["name"], "size=3 a.txt")

    def test_voice_only_propose_text(self):
        p = events.parse_propose(voice_only("plan", ("- 참고 https://example.com/ref",)))
        self.assertEqual((p["review"], p["text"]), (True, ""))
        self.assertEqual([x["kind"] for x in p["attachments"]], ["audio", "link"])
        # 첫 줄 낱말이 없어도(글 없이 첨부만) 첨부로 뗀다
        p = events.parse_propose("첨부:\n" + VOICE_LINE)
        self.assertEqual((p["text"], len(p["attachments"])), ("", 1))


class Base(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.root = self.env.root
        self.repos = [{"short": "notes", "repo": "o/notes", "paths": [os.path.join(self.root, "notes")]},
                      {"short": "board", "repo": None, "paths": [os.path.join(self.root, "board")]}]
        self.logs = []
        self.gate = None

    def tearDown(self):
        self.env.__exit__()

    def round(self, rows, now=T0):
        proc = events.Processor(self.repos, [], now=now, log=self.logs.append, gate=self.gate)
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

    def link(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = collect.main(["link-request"] + list(args))
        return code, out.getvalue() + err.getvalue()


class AutoProposeTest(Base):
    def test_voice_only_auto_goes_to_inbox(self):
        rows = [ev("propose", "auto", voice_only())]
        self.round(rows)
        self.assertEqual(rows[0][6], "접수 — 저장소 배분 대기")
        fp = events.fingerprints(rows)[0]
        [line] = self.inbox()
        self.assertEqual(line, {
            "at": "2026-12-05T21:00:00+09:00", "kind": "propose", "key": "auto", "status": "received",
            "result": "접수 — 저장소 배분 대기", "fp": fp, "who": "po@example.invalid", "po": True, "source": "대시보드 · po",
            "review": False, "text": "",
            "attachments": [{"name": "음성 요청 2026-12-06 13-05.webm", "url": VOICE_URL, "kind": "audio",
                             "mime": "audio/webm", "seconds": 83}],
            "sentAt": "2026-12-06T13:05:00+09:00", "row": 2, "repo": None, "repoPath": None,
            "repos": [{"short": "notes", "repo": "o/notes", "path": os.path.join(self.root, "notes")},
                      {"short": "board", "repo": None, "path": os.path.join(self.root, "board")}]})
        self.assertFalse(any("@" in m for m in self.logs))
        self.assertEqual(self.round(rows, T0 + 60), [])          # 한 번만
        self.assertEqual(len(self.inbox()), 1)

    def test_explicit_repo_voice_only_and_auto_text_only(self):
        rows = [ev("propose", "notes", voice_only("plan")),
                ev("propose", "auto", "review=none\n\n글만 있는 요청", at="T2")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["접수 — change 로 만드는 중", "접수 — 저장소 배분 대기"])
        a, b = self.inbox()
        self.assertEqual((a["key"], a["repo"], a["text"], a["review"], a["attachments"][0]["kind"], "repos" in a),
                         ("notes", "o/notes", "", True, "audio", False))
        self.assertEqual((b["key"], b["repo"], b["repoPath"], b["text"], b["attachments"]), ("auto", None, None, "글만 있는 요청", []))

    def test_empty_and_wrong_keys(self):
        rows = [ev("propose", "auto", "review=none\n\n"), ev("propose", "notes", "", at="T2"),
                ev("propose", "auto/x", voice_only(), at="T3"), ev("propose", "AUTO", voice_only(), at="T4"),
                ev("propose", "auto", "review=none\n\n첨부:\n- 주소 없는 이름", at="T5")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["실패: 요청 내용이 없음", "실패: 요청 내용이 없음", "모르는 저장소", "모르는 저장소",
                                                "접수 — 저장소 배분 대기"])     # 마지막: 모양이 틀린 첨부는 글
        self.assertEqual(self.inbox()[0]["text"], "첨부:\n- 주소 없는 이름")

    def test_role_needed(self):
        self.gate = roles.Gate({"po@example.invalid": {"name": "하윤", "roles": ["po"]}}, set())
        rows = [ev("propose", "auto", voice_only(), who="nobody@example.invalid"), ev("propose", "auto", voice_only(), at="T2")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 역할 없음(po 또는 uiux 또는 architect)", "접수 — 저장소 배분 대기"])
        self.assertEqual(self.inbox()[0]["source"], "대시보드 · 하윤")

    def test_auto_is_never_a_repo(self):
        p = os.path.join(self.root, "repos.json")
        save_json(p, {"repos": [{"short": "auto", "repo": None, "paths": ["/x"]}, {"short": "on", "repo": None, "paths": ["/y"]}]})
        self.assertEqual([r["short"] for r in config.load_repos(p)], ["on"])

    def test_dry_run(self):
        save_json(config.SNAPSHOT_FILE, {"generatedAt": "x", "changes": []})
        out = []
        events.dry_run(self.repos, simulate=("propose", "auto", voice_only()), out=out.append, now=T0)
        self.assertIn("inbox 에 새 요청 한 줄(저장소 미정 — 오케스트레이터가 배분 · 계획 검토 없이 곧바로 구현 · 첨부 1개 · 음성 1 · 글 없음)",
                      "\n".join(out))
        self.assertIn("접수 — 저장소 배분 대기", "\n".join(out))
        self.assertFalse(os.path.exists(config.inbox_file()))


class MultiKeyLinkTest(Base):
    def setUp(self):
        super().setUp()
        self.rows = [ev("propose", "auto", voice_only()), ev("propose", "auto", voice_only(), at="T2"),
                     ev("propose", "notes", "review=none\n\n가", at="T3"), ev("propose", "auto", voice_only(), at="T4")]
        self.round(self.rows)
        self.fps = events.fingerprints(self.rows)

    def test_repeat_and_comma(self):
        code, msg = self.link("--fp", self.fps[0], "--key", "notes/voice-notes", "--key", "board/voice-guide")
        self.assertEqual(code, 0, msg)
        self.assertIn("change 만듦 — notes/voice-notes · board/voice-guide", msg)
        code, msg = self.link("--fp", self.fps[1], "--key", "notes/a, board/b,notes/a", "--key", "board/c")
        self.assertEqual(code, 0, msg)
        code, msg = self.link("--fp", self.fps[2], "--key", "notes/one")                 # 하나도 그대로
        self.assertEqual(code, 0, msg)
        code, msg = self.link("--fp", self.fps[3], "--fail", "요청 내용을 알아들을 수 없음 — 다시 녹음해 주세요")
        self.assertEqual(code, 0, msg)
        reqs = load_json(config.requests_file(), {})["requests"]
        self.assertEqual(reqs[self.fps[0]], {"at": reqs[self.fps[0]]["at"], "repo": "auto", "key": "notes/voice-notes",
                                             "keys": ["notes/voice-notes", "board/voice-guide"]})
        self.assertEqual(reqs[self.fps[1]]["keys"], ["notes/a", "board/b", "board/c"])            # 같은 key 는 한 번
        writes = self.round(self.rows, T0 + 60)
        self.assertEqual(len(writes), 4)
        self.assertEqual([r[6] for r in self.rows], [
            "change 만듦 — notes/voice-notes · board/voice-guide", "change 만듦 — notes/a · board/b · board/c",
            "change 만듦 — notes/one", "실패: 요청 내용을 알아들을 수 없음 — 다시 녹음해 주세요"])
        self.assertEqual(self.round(self.rows, T0 + 120), [])
        # 다시 이으면 덮어쓴다(나눈 것을 고침)
        self.assertEqual(self.link("--fp", self.fps[0], "--key", "notes/voice-notes")[0], 0)
        self.round(self.rows, T0 + 180)
        self.assertEqual(self.rows[0][6], "change 만듦 — notes/voice-notes")
        self.assertEqual(len(self.inbox()), 4)                                       # 잇기는 inbox 에 쓰지 않음

    def test_refusals(self):
        fp = self.fps[0]
        for args, code in [(["--fp", fp, "--key", "notes/a,no-slash"], 2), (["--fp", fp, "--key", "notes/a", "--key", "a/b/c"], 2),
                           (["--fp", fp, "--key", " , "], 2), (["--fp", fp, "--key", "notes/a b"], 2),
                           (["--fp", fp, "--fail", "  "], 2)]:
            self.assertEqual(self.link(*args)[0], code, args)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            collect.main(["link-request", "--fp", fp, "--key", "notes/a", "--fail", "x"])
        self.assertFalse(os.path.exists(config.requests_file()))

    def test_add_appends(self):
        """--add: 하나씩 만들며 이을 때 — 이미 이은 key 뒤에 덧붙이고(같은 것은 한 번), 실패 기록은 바꾼다."""
        fp = self.fps[0]
        self.assertEqual(self.link("--fp", fp, "--key", "notes/voice-notes", "--add")[0], 0)      # 처음이면 그냥 이음
        code, msg = self.link("--fp", fp, "--key", "board/voice-guide", "--add")
        self.assertEqual(code, 0, msg)
        self.assertIn("change 만듦 — notes/voice-notes · board/voice-guide", msg)
        self.assertEqual(self.link("--fp", fp, "--key", "notes/voice-notes", "--add")[0], 0)      # 같은 key 다시 — 그대로
        reqs = load_json(config.requests_file(), {})["requests"]
        self.assertEqual(reqs[fp]["keys"], ["notes/voice-notes", "board/voice-guide"])
        self.assertEqual(reqs[fp]["key"], "notes/voice-notes")
        self.assertEqual(self.link("--fp", self.fps[3], "--fail", "x")[0], 0)
        self.assertEqual(self.link("--fp", self.fps[3], "--key", "notes/late", "--add")[0], 0)   # 실패 뒤 덧붙임 = 바꿈
        self.assertEqual(load_json(config.requests_file(), {})["requests"][self.fps[3]],
                         {"at": load_json(config.requests_file(), {})["requests"][self.fps[3]]["at"], "repo": "auto",
                          "key": "notes/late", "keys": ["notes/late"]})
        self.round(self.rows, T0 + 60)
        self.assertEqual(self.rows[0][6], "change 만듦 — notes/voice-notes · board/voice-guide")
        self.assertEqual(self.rows[3][6], "change 만듦 — notes/late")
        # --add 는 --key 와만
        self.assertEqual(events.link_request(fp, fail="x", add=True)[0], 2)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            collect.main(["link-request", "--fp", fp, "--fail", "x", "--add"])

    def test_v13_record_still_reads(self):
        """v1.3 수집기가 쓴 requests.json(`key` 하나)도 그대로 읽는다."""
        save_json(config.requests_file(), {"version": 1, "requests": {self.fps[2]: {"at": "x", "repo": "notes", "key": "notes/old"}}})
        self.round(self.rows, T0 + 60)
        self.assertEqual(self.rows[2][6], "change 만듦 — notes/old")
        self.assertEqual(events.link_result({"keys": ["a/b", "c/d"]}), "change 만듦 — a/b · c/d")
        self.assertEqual(events.link_result({"fail": "x"}), "실패: x")


class RoundTripTest(Base):
    """run_once 끝까지(가짜 시트): 대시보드가 음성만 · 알아서 줄을 덧붙임 → 접수 → link-request 로 key 둘 → 처리 결과."""

    def test_round_trip(self):
        self.gitsb = H.GitSandbox(self.root).__enter__()
        try:
            repo = H.make_repo(self.root, "board2")
            H.commit_all(repo, "main")
            repos = [{"short": "board", "repo": None, "paths": [repo]}]
            client = H.FakeSheets()
            gh = H.FakeGh(self.root, {"live": {}}).__enter__()
            try:
                run_once(repos, sheet_client=client, log=self.logs.append, now=T0)
                info = dict((r[0], r[1]) for r in client.grid(TAB_INFO)[1:])
                self.assertEqual((info["약속 판"], info["등록 저장소"]), ("1.47", "board"))
                client.append_event("2026-12-06T13:05:00+09:00", "po@example.invalid", "auto", "propose", voice_only())
                run_once(repos, sheet_client=client, log=self.logs.append, now=T0 + 60)
                self.assertEqual(client.grid(TAB_EVENTS)[1][6], "접수 — 저장소 배분 대기")
                line = [x for x in self.inbox() if x["kind"] == "propose"][0]
                self.assertEqual((line["key"], line["repo"], line["repos"][0]["short"]), ("auto", None, "board"))
                self.assertEqual(self.link("--fp", line["fp"], "--key", "board/voice-a,board/voice-b")[0], 0)
                run_once(repos, sheet_client=client, log=self.logs.append, now=T0 + 120)
                self.assertEqual(client.grid(TAB_EVENTS)[1][6], "change 만듦 — board/voice-a · board/voice-b")
            finally:
                gh.__exit__()
        finally:
            self.gitsb.__exit__()


if __name__ == "__main__":
    unittest.main()
