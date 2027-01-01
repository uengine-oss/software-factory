"""(design-recall) 까닭 기록 — 대화에서 조각 추리기 · 인용 확인 · 적힌 것과 정리한 것 가르기 · 색인과 이음 · 명령.

지어낸 대화 기록과 임시 저장소로만 돈다. 모델은 정해 둔 답을 주는 가짜 명령으로 바꾼다.
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

import helpers as H
from changeboard import config, progress_event as pe, recall, recall_index, recall_talk

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "tools", "recall.py")
PRIVATE = {"short": "zz", "paths": ["/w/secret-client"], "customer_private": True}


def line(kind, content, at="2026-12-01T01:00:00.000Z", **kw):
    return dict({"type": kind, "timestamp": at, "message": {"role": kind, "content": content}}, **kw)


def text(s):
    return {"type": "text", "text": s}


def use(name, **i):
    return {"type": "tool_use", "id": "t", "name": name, "input": i}


TALK = [
    line("user", "`demo` 를 만든다. 알림은 한 번만 울려야 한다. 문의 hong@example.com 010-1234-5678"),
    line("assistant", [text("먼저 화면에서 막아 봅니다. 서버를 안 고쳐도 되기 때문입니다."), use("Bash", command="cat secret.txt", description="화면 시험을 돌림")]),
    line("user", [{"type": "tool_result", "tool_use_id": "t", "content": "비밀 출력 SECRET-OUTPUT", "is_error": False}]),
    line("user", [{"type": "tool_result", "tool_use_id": "t", "content": "AssertionError: 알림이 두 번 울림", "is_error": True}]),
    line("assistant", [{"type": "thinking", "thinking": "속생각은 읽지 않는다"}, text("화면에서 막으면 창이 둘일 때 두 번 울립니다. 서버에서 막는 쪽으로 바꿉니다.")]),
    line("assistant", [text("secret-client 의 표에서도 같은 일이 있었습니다.")]),
    line("assistant", [use("SubagentHandback", message="서버에서 막는 두 번째 방법으로 됐습니다.")]),
]


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def talk(self, rows=TALK, name="agent-a1.jsonl"):
        p = os.path.join(self.dir, "talks", "-w-demo", "12345678-aaaa", "subagents", name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write("not json\n" + "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        return p


class TalkTest(Base):
    def test_only_words_descriptions_failures_and_reports(self):
        got = recall_talk.pieces(self.talk())
        self.assertEqual([p["who"] for p in got], ["맡긴 말", "에이전트", "한 일", "실패", "에이전트", "에이전트", "보고"])
        whole = json.dumps(got, ensure_ascii=False)
        for hidden in ("SECRET-OUTPUT", "secret.txt", "속생각", "hong@example.com", "010-1234-5678"):
            self.assertNotIn(hidden, whole)
        whole = dict(line("user", "앞선 대화의 요약: 서버에서 막기로 했다."), isCompactSummary=True)
        self.assertEqual([p["who"] for p in recall_talk.pieces(self.talk([whole], "agent-a2.jsonl"))], ["대화 요약"])  # AI 가 줄인 글을 사람의 말로 세지 않는다
        self.assertEqual(got[0]["line"], 2)               # 줄 번호는 원래 파일의 것(틀린 줄도 셈)

    def test_piece_naming_a_private_repo_is_dropped_whole(self):
        got = recall_talk.pieces(self.talk(), recall_talk.private_words([PRIVATE]))
        self.assertNotIn("secret-client", json.dumps(got, ensure_ascii=False))
        self.assertEqual(len(got), 6)

    def test_secret_past_the_masking_window_is_masked(self):
        s = recall_talk.clean("가 " * 2500 + "hong@example.com 끝", 9000)
        self.assertNotIn("hong@", s)
        self.assertIn("끝", s)

    def test_ref_has_no_home_or_folder_name(self):
        self.assertEqual(recall_talk.ref(self.talk()), "12345678/agent-a1")


class AcceptTest(Base):
    def setUp(self):
        super().setUp()
        self.pieces = [dict(p, talk="t/a") for p in recall_talk.pieces(self.talk())]

    def item(self, **kw):
        return dict({"id": "d1", "kind": "시도", "text": "화면에서 막아 봤다", "end": "안 됨", "n": 2, "quote": "먼저 화면에서 막아 봅니다"}, **kw)

    def test_quote_must_be_in_the_source(self):
        got, dropped = recall.accept([self.item(), self.item(id="d2", quote="원문에 없는 그럴듯한 말입니다")], self.pieces)
        self.assertEqual(([r["text"] for r in got], dropped), (["화면에서 막아 봤다"], ["인용이 원문에 없음"]))
        self.assertEqual(got[0]["src"], "t/a:3")

    def test_wrong_number_is_corrected_only_when_the_quote_is_in_one_place(self):
        got, _ = recall.accept([self.item(n=5)], self.pieces)
        self.assertEqual(got[0]["src"], "t/a:3")
        twice = self.pieces + [dict(self.pieces[1])]
        self.assertEqual(recall.accept([self.item(n=5)], twice)[0], [])

    def test_reason_without_a_real_quote_becomes_a_guess(self):
        real = self.item(why="서버를 안 고쳐도 되어서", why_n=2, why_quote="서버를 안 고쳐도 되기 때문입니다")
        made = self.item(id="d2", kind="결정", quote="서버에서 막는 쪽으로 바꿉니다", why="성능이 좋아서", why_n=2, why_quote="성능이 더 좋기 때문입니다")
        a, b = recall.accept([real, made], self.pieces)[0]
        self.assertEqual((a["why"], "guess" in a), ("서버를 안 고쳐도 되어서", False))
        self.assertEqual((b["guess"], "why" in b), ("성능이 좋아서", False))

    def test_about_only_things_that_exist_and_bad_shapes_dropped(self):
        got, dropped = recall.accept([self.item(about=["a.py", "없는.py"]), {"kind": "감상", "text": "좋다"}, "글"], self.pieces, {"a.py"})
        self.assertEqual((got[0]["about"], len(dropped)), (["a.py"], 2))

    def test_order_of_tries_is_counted_by_the_tool(self):
        rows = [{"id": "d1", "kind": "시도"}, {"id": "d2", "kind": "막힘", "after": ["d1"]}, {"id": "d3", "kind": "시도", "after": ["d2"]}, {"id": "d4", "kind": "시도"}]
        self.assertEqual(recall.tries(rows), {"d1": 1, "d3": 2, "d4": 1})
        rows[0]["after"] = ["d3"]                         # 돌고 도는 이음에도 끝난다
        recall.tries(rows)


class SaidTest(Base):
    def progress(self, *rows):
        p = os.path.join(self.dir, "p.jsonl")
        for i, r in enumerate(rows):
            pe.append(p, dict({"ts": 1000.0 + i, "tool": pe.REPORT}, **r))
        return p

    def test_reports_and_answers_are_copied_without_a_model(self):
        p = self.progress({"kind": "plan", "text": "화면에서 막는다"}, {"kind": "tried", "text": "화면에서 막음", "end": "안 됨", "why": "창이 둘이면 두 번"},
                          {"tool": "Bash", "text": "움직임"})
        asks = {"A-1": {"id": "A-1", "change": "x/demo", "title": "어디서 막을까요?", "at": "1970-01-01T01:00:00Z", "picks": [2], "by": "홍길동",
                        "choices": [{"options": [{"name": "화면"}, {"name": "서버"}]}]}, "A-2": {"id": "A-2", "change": "x/other", "title": "남의 물음"}}
        got = recall.said("x/demo", p, asks)
        self.assertEqual([r["kind"] for r in got], ["계획", "시도", "물음"])
        self.assertEqual((got[1]["end"], got[2]["answer"]), ("안 됨", "고른 안: 서버"))
        self.assertNotIn("홍길동", json.dumps(got, ensure_ascii=False))
        self.assertEqual([r["kind"] for r in recall.said("x/demo", p, asks, {"창이 둘"})], ["계획", "물음"])   # 비공개 저장소의 이름이 든 줄은 통째로 뺀다

    def test_lines_already_moved_survive_the_source_shrinking(self):
        a = recall.said("x/demo", self.progress({"kind": "plan", "text": "처음 계획"}, {"kind": "change", "text": "바꿈", "why": "ㄱ"}), {})
        again = recall.merge_said(a, a[1:])
        self.assertEqual([r["text"] for r in again], ["처음 계획", "바꿈"])
        self.assertEqual(recall.merge_said(again, a), again)


class PlaceTest(Base):
    def test_place_comes_only_from_the_name(self):
        self.assertEqual(recall.place("/r", "demo"), os.path.join("/r", "docs", "recall", "demo"))
        for bad in ("../../openspec/changes/archive/2026-12-02-demo", "a/b", "..", "", None):
            with self.assertRaises(ValueError):
                recall.save(self.dir, bad, recall.SAID, [])
        self.assertEqual(os.listdir(self.dir), [])


class RepoBase(Base):
    """끝난 change 둘이 든 임시 저장소 — demo 는 까닭 기록이 있고 병합 커밋으로 들어왔다. quiet 는 문서뿐이다."""

    def setUp(self):
        super().setUp()
        self.repo = H.make_repo(self.dir, "r")
        self.name = "openspec/changes/archive/2026-12-02-demo"
        H.write(os.path.join(self.repo, "README.md"), "x\n")
        H.commit_all(self.repo, "처음")
        H.git(self.repo, "checkout", "-q", "-b", "feat/demo")
        H.write(os.path.join(self.repo, "server.py"), "ONCE = True\n")
        d = os.path.join(self.repo, self.name)
        H.write(d + "/proposal.md", "# 알림을 한 번만 울림\n\n## Why\n\n알림이 두 번 울린다.\n")
        H.write(d + "/design.md", "# 설계\n\n## 결정\n\n서버에서 막는다.\n")
        H.write(d + "/specs/notice/spec.md", "## ADDED Requirements\n\n### Requirement: 알림은 한 번\n시스템은 알림을 한 번만 SHALL 울린다.\n\n#### Scenario: 창 둘\n- **WHEN** 창이 둘이면\n- **THEN** 한 번 울린다\n")
        rows = [{"id": "d1", "kind": "시도", "text": "화면에서 막았더니 창이 둘일 때 두 번 울렸다", "end": "안 됨", "at": "2026-12-01T01:00:00Z", "quote": "창이 둘일 때 두 번", "src": "t/a:3"},
                {"id": "d2", "kind": "시도", "text": "서버에서 막아 한 번만 울렸다", "end": "됨", "after": ["d1"], "about": ["server.py"], "at": "2026-12-01T02:00:00Z", "quote": "서버에서 막는", "src": "t/a:6",
                 "guess": "화면은 여럿일 수 있어서"}]
        recall.save(self.repo, "demo", recall.DRAWN, rows)
        recall.save(self.repo, "demo", recall.SAID, [{"id": "s1", "kind": "계획", "text": "화면에서 막는다", "at": "2026-12-01T00:30:00Z", "src": "진행 보고"}])
        recall.save(self.repo, "demo", recall.META, {"talk": {"t/a": 6}})
        H.commit_all(self.repo, "서버에서 알림을 막음\n\nCo-Authored-By: x")
        H.git(self.repo, "checkout", "-q", "main")
        H.git(self.repo, "merge", "-q", "--no-ff", "-m", "Merge branch 'feat/demo'", "feat/demo")
        H.write(os.path.join(self.repo, "openspec/changes/archive/2026-12-03-quiet/proposal.md"), "# 달력 색 바꾸기\n\n파란색으로 한다.\n")
        H.commit_all(self.repo, "quiet")
        p = mock.patch.dict(os.environ, {"RECALL_HOME": os.path.join(self.dir, "ix")})
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("RECALL_REF", None)
        self.row = {"short": "r", "paths": [self.repo], "recall": True, "customer_private": False}

    def index(self, **kw):
        ix = recall_index.Index([dict(self.row, **kw)])
        self.addCleanup(ix.db.close)
        return ix


class IndexTest(RepoBase):
    def test_why_returns_passages_with_place_and_order_of_tries(self):
        got = self.index().why("알림을 왜 화면이 아니라 서버에서 막았어?")
        self.assertEqual(got["changes"][0]["key"], "r/demo")
        rows = {r["text"]: r for r in got["found"] + got["steps"]}
        second = rows["서버에서 막아 한 번만 울렸다"]
        self.assertEqual((second["nth"], second["end"], second["basis"]), (2, "됨", "정리"))
        self.assertTrue(second["place"].endswith("docs/recall/demo/drawn.jsonl:2"))
        self.assertEqual(rows["화면에서 막는다"]["basis"], "적힘")
        self.assertIn("짐작(기록에 없음): 화면은 여럿일 수 있어서", recall_index.to_md(got))

    def test_no_match_says_so(self):
        got = self.index().why("xyzzy plugh")
        self.assertEqual((got["ok"], got["found"], got["say"]), (False, [], recall_index.NONE_SAY))
        self.assertFalse(self.index().why("알림", change="r/nope")["ok"])

    def test_code_line_spec_and_file_lead_to_the_change(self):
        ix = self.index()
        for about in ("server.py", "server.py:1", "notice", "notice#알림은 한 번"):
            got = ix.why("왜 이래?", about=about)
            self.assertEqual([c["key"] for c in got["changes"]] or got["say"], ["r/demo"], about)
        self.assertFalse(ix.why("왜?", about="nowhere.py")["ok"])

    def test_change_without_talk_is_marked(self):
        got = self.index().why("달력 색을 왜 파란색으로 했어?")
        self.assertEqual(got["changes"][0]["key"], "r/quiet")
        self.assertIn("빠졌을 수 있음", got["changes"][0]["talk"])

    def test_only_what_moved_is_read_again(self):
        self.index()
        with mock.patch.object(recall_index.Index, "_build") as b:
            self.index()
            b.assert_not_called()
        H.write(os.path.join(self.repo, "openspec/changes/archive/2026-12-04-late/proposal.md"), "# 지도 확대\n\n지도를 확대한다.\n")
        H.commit_all(self.repo, "late")
        with mock.patch.object(recall_index.Index, "_change", autospec=True, side_effect=recall_index.Index._change) as c:
            ix = self.index()
            self.assertEqual([x.args[1] for x in c.call_args_list], ["r/late"])
        self.assertTrue(ix.why("지도 확대")["ok"])
        recall.save(self.repo, "quiet", recall.SAID, [{"id": "s1", "kind": "계획", "text": "초록은 눈에 안 띄어 파란색으로", "at": "2026-12-03T00:00:00Z"}])
        H.commit_all(self.repo, "기록만 더함")
        self.assertIn("초록은", json.dumps(self.index().why("달력 색 초록"), ensure_ascii=False))
        n = ix.db.execute("select count(*), count(distinct id) from node").fetchone()
        self.assertEqual(n[0], n[1])
        self.assertEqual(n[0], ix.db.execute("select count(*) from hit").fetchone()[0])

    def test_two_readers_at_once_build_it_once(self):
        got = []
        ts = [threading.Thread(target=lambda: got.append(self.index_text())) for _ in range(4)]
        [t.start() for t in ts], [t.join() for t in ts]
        self.assertEqual((len(got), len(set(got))), (4, 1))
        self.assertEqual(self.index().status()["changes"], 2)

    def index_text(self):
        ix = recall_index.Index([self.row])                # 연결은 만든 스레드에서만 쓴다
        try:
            return recall_index.to_md(ix.why("알림을 왜 서버에서 막았어?"))
        finally:
            ix.db.close()

    def test_private_or_turned_off_repo_leaves_nothing(self):
        self.assertEqual(self.index().status()["changes"], 2)
        for off in ({"customer_private": True}, {"recall": False}):
            self.assertEqual(self.index(**off).status()["changes"], 0)
            self.assertEqual(self.index().status()["changes"], 2)      # 다시 켜면 main 이 그대로여도 돌아온다

    @unittest.skipIf(os.name == "nt", "Windows 는 권한 비트가 없다 — 사용자 폴더의 권한을 따른다")
    def test_index_file_is_only_mine(self):
        self.index()
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.dir, "ix", "recall.db")).st_mode), 0o600)


class ConfigTest(unittest.TestCase):
    def test_private_repo_stays_off(self):
        d = tempfile.mkdtemp()                            # 이름 있는 임시 파일은 Windows 에서 연 채로 다시 열 수 없다
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "repos.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"repos": [{"short": "a", "paths": ["/a"], "recall": True}, {"short": "b", "paths": ["/b"], "recall": True, "customer_private": True}, {"short": "c", "paths": ["/c"]}]}, f)
        self.assertEqual({r["short"]: r["recall"] for r in config.load_repos(p)}, {"a": True, "b": False, "c": False})


class CommandTest(RepoBase):
    """tools/recall.py 를 하위 프로세스로 — 가짜 claude 가 정해 둔 답을 준다."""

    def setUp(self):
        super().setUp()
        self.talk()
        self.state = os.path.join(self.dir, "state")
        os.makedirs(os.path.join(self.state, "progress"))
        self.repos = os.path.join(self.dir, "repos.json")
        self.write_repos()
        self.seen = os.path.join(self.dir, "claude.in")
        self.answer([{"id": "a", "kind": "시도", "text": "화면에서 막아 봤다", "end": "안 됨", "n": 2, "quote": "먼저 화면에서 막아 봅니다"},
                     {"id": "b", "kind": "방향 바꿈", "text": "서버에서 막기로 했다", "n": 9, "quote": "이런 말은 원문에 없습니다"}])
        self.folder = os.path.join(self.repo, self.name)

    def write_repos(self, **kw):
        with open(self.repos, "w", encoding="utf-8") as f:
            json.dump({"repos": [dict({"short": "r", "name": "r", "paths": [self.repo], "recall": True}, **kw)]}, f)

    def answer(self, items):
        self.claude("import sys\nwith open(%r, 'a', encoding='utf-8') as f:\n    f.write(sys.stdin.read() + ' '.join(sys.argv))\nprint(%r)\n" % (
            self.seen, json.dumps({"result": json.dumps({"items": items}, ensure_ascii=False), "total_cost_usd": 0.1, "is_error": False})))

    def claude(self, body):
        self.fake = H.write_exe(os.path.join(self.dir, "claude"), "#!/usr/bin/env python3\n" + body)

    def run_tool(self, *args):
        env = dict(os.environ, CHANGEBOARD_REPOS=self.repos, CHANGEBOARD_STATE_DIR=self.state, RECALL_CLAUDE=self.fake, RECALL_TALK_DIR=os.path.join(self.dir, "talks"))
        env.pop("CHANGEBOARD_PROGRESS_DIR", None)
        return subprocess.run([sys.executable, TOOL] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", timeout=60)

    def owners(self):
        p = os.path.join(self.dir, "owners.json")
        with open(p, "w") as f:
            json.dump({"r/demo": [os.path.join(self.dir, "talks", "-w-demo", "12345678-aaaa", "subagents", "agent-a1.jsonl")]}, f)
        return p

    def test_take_keeps_only_checked_items_and_does_not_ask_twice(self):
        r = self.run_tool("take", self.folder, "--owners", self.owners())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("받음 1 · 버림 1", r.stdout)
        self.assertEqual(sorted(x["text"] for x in recall.load(os.path.join(self.repo, "docs/recall/demo/drawn.jsonl"))), sorted(["화면에서 막아 봤다"] + self.OLD))
        with open(self.seen, encoding="utf-8") as f:
            seen = f.read()
        self.assertNotIn("hong@example.com", seen)
        self.assertIn("다시 뽑지 않음", self.run_tool("take", self.folder, "--owners", self.owners()).stdout)
        self.assertEqual(self.run_tool("check", self.folder).returncode, 0)

    OLD = ["화면에서 막았더니 창이 둘일 때 두 번 울렸다", "서버에서 막아 한 번만 울렸다"]   # 지금은 지워진 대화 t/a 에서 전에 뽑은 것

    def test_what_came_from_a_deleted_talk_stays(self):
        self.talk(name="agent-b2.jsonl")
        for _ in range(2):
            self.assertEqual(self.run_tool("take", self.folder, "--force", "--owners", self.owners()).returncode, 0)
        rows = recall.load(os.path.join(self.repo, "docs/recall/demo/drawn.jsonl"))
        self.assertEqual(sorted(r["text"] for r in rows), sorted(["화면에서 막아 봤다"] + self.OLD))   # 다시 뽑아도 겹치지 않는다
        by = {r["text"]: r for r in rows}
        self.assertEqual(by[self.OLD[1]]["after"], [by[self.OLD[0]]["id"]])                            # 번호를 바꿔도 이음은 그대로
        self.assertEqual(len({r["id"] for r in rows}), 3)
        with open(os.path.join(self.repo, "docs/recall/demo/meta.json")) as f:
            self.assertIn("t/a", json.load(f)["talk"])

    def test_two_takes_at_once_ask_once(self):
        ps = [threading.Thread(target=self.run_tool, args=("take", self.folder, "--owners", self.owners())) for _ in range(3)]
        [p.start() for p in ps], [p.join() for p in ps]
        with open(self.seen, encoding="utf-8") as f:
            self.assertEqual(f.read().count("===== 조각 ====="), 1)

    def test_take_never_writes_under_the_change_folders(self):
        """끝난 change 의 폴더가 main 과 달라지면 보드가 그 카드를 다시 연다 — 새로 뽑든 다시 뽑든 못 뽑든 그대로여야 한다."""
        for extra in ([], ["--force"], ["--no-draw"]):
            self.assertEqual(self.run_tool("take", self.folder, "--owners", self.owners(), *extra).returncode, 0)
        self.claude("raise SystemExit(1)\n")
        self.assertEqual(self.run_tool("take", self.folder, "--force", "--owners", self.owners()).returncode, 1)
        self.assertEqual(self.run_tool("check", self.folder).returncode, 0)
        self.assertEqual(H.git(self.repo, "status", "--porcelain", "-uall", "--ignored", "--", "openspec").strip(), "")
        self.assertIn("docs/recall/demo/", H.git(self.repo, "status", "--porcelain", "-uall"))

    def test_check_finds_a_changed_quote(self):
        self.run_tool("take", self.folder, "--owners", self.owners())
        p = os.path.join(self.repo, "docs/recall/demo/drawn.jsonl")
        with open(p, encoding="utf-8") as f:
            s = f.read()
        H.write(p, s.replace("먼저 화면에서 막아 봅니다", "나중에 고쳐 쓴 인용입니다"))
        r = self.run_tool("check", self.folder)
        self.assertEqual(r.returncode, 4)
        self.assertIn("인용이", r.stdout)

    def test_failed_model_leaves_the_old_record(self):
        self.claude("raise SystemExit(1)\n")
        before = recall.load(os.path.join(self.repo, "docs/recall/demo/drawn.jsonl"))
        self.assertEqual(self.run_tool("take", self.folder, "--force", "--owners", self.owners()).returncode, 1)
        self.assertEqual(recall.load(os.path.join(self.repo, "docs/recall/demo/drawn.jsonl")), before)

    def test_private_repo_is_refused(self):
        self.write_repos(customer_private=True)
        r = self.run_tool("take", self.folder)
        self.assertEqual(r.returncode, 1)
        self.assertIn("남기는 저장소가 아님", r.stderr)
        self.assertFalse(os.path.exists(self.seen))
        self.assertEqual(self.run_tool("check", self.folder).returncode, 0)     # 켜지 않은 저장소의 검수 요청에 알림이 뜨지 않게

    def test_why_exit_codes(self):
        r = self.run_tool("why", "알림을 왜 서버에서 막았어?", "--md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("drawn.jsonl:2", r.stdout)
        self.assertEqual(self.run_tool("why", "xyzzy plugh").returncode, 3)


if __name__ == "__main__":
    unittest.main()
