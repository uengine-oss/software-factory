"""(v1.39) 프롬프트 — 기록 읽기 · 코드에서 전문 찾기 · 새로/바꿈/그대로 세기(작업 트리 · 합친 커밋) · 비공개 · 가림 · 칸에 나눠 담기 · 실제로 부른 기록 · 검수 때 알릴 것 · tools/prompts.py.
모델을 부르지 않는다. fixtures/model-trace-example.json 은 notes-app docs/model-call-trace/example.json 의 사본(커밋 bcb49a04)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers as H
from changeboard import config, prompts, sheet
from changeboard.runner import run_once

ROOT = os.path.dirname(config.COLLECTOR_DIR)
TOOL = os.path.join(ROOT, "tools", "prompts.py")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "model-trace-example.json"), encoding="utf-8") as _f:
    TRACE = _f.read()


def step(sid, path="p/ask.md", **kw):
    ref = {"path": path.split("#")[0]}
    if "#" in path:
        ref["name"] = path.split("#")[1]
    return dict({"id": sid, "name": "이름 " + sid, "model": "빠른 모델", "prompts": [ref], "in": [{"what": "노트", "limit": "10개"}], "out": {"what": "요약"}}, **kw)


def rec(*steps):
    return json.dumps({"about": "설명", "features": [{"name": "정리", "steps": list(steps)}]}, ensure_ascii=False)


def bare(card):
    """카드에서 지문(mark)을 뺀 것."""
    return {k: v for k, v in card.items() if k != "mark"}


class ParseTest(unittest.TestCase):
    def test_shape_problems_do_not_hide_the_rest(self):
        d, bad = prompts.parse(rec(step("a"), step("a"), step("b", after=["a", "없는것"]), {"id": "c", "name": "봄", "kind": "person", "after": ["b"]}, {"id": "d", "name": "빈 것"}))
        self.assertEqual([s["id"] for s in d["features"][0]["steps"]], ["a", "b", "c", "d"])
        self.assertEqual(d["features"][0]["steps"][1]["after"], ["a"])
        self.assertEqual(len(prompts.calls(d)), 3)                                        # 사람 자리는 호출이 아니다
        text = "\n".join(bad)
        for w in ("같은 id 가 둘", "「없는것」 가 이 기능에 없음", "d — 프롬프트의 자리가 없음", "d — 모델이 비어 있음"):
            self.assertIn(w, text)

    def test_loop_and_bad_json(self):
        d, bad = prompts.parse(rec(step("a", after=["b"]), step("b", after=["a"])))
        self.assertIn("돌고 돎", bad[0])
        self.assertEqual([s["after"] for s in d["features"][0]["steps"]], [[], []])         # 그림이 끝없이 돌지 않게
        self.assertEqual(prompts.parse("{")[0], None)
        self.assertEqual(prompts.parse('{"features": 3}')[0], None)

    def test_paths_outside_the_repo_are_refused(self):
        for p in ("/etc/passwd", "../x", "a/../../x", "~/x", ".git/config"):
            d, bad = prompts.parse(rec(step("a", p)))
            self.assertEqual(d["features"][0]["steps"][0]["prompts"], [], p)
            self.assertTrue(bad)


class PickTest(unittest.TestCase):
    JS = """// const ASK = '가짜'
const RX = /[`'"]/g
const ASK = `너는 ${who ? `한 줄 '${who}'` : "사람"} 이다;
둘째 줄`
const NEXT = 1
function build(a, { b } = {}) {
  return `x ${a}` // }
}
module.exports = { ASK, build,
  sys: '한 줄, 글',
  other: 2 }
"""

    def test_js(self):
        text, line = prompts.pick(self.JS, "ASK", "a.js")
        self.assertIn("둘째 줄`", text)
        self.assertNotIn("NEXT", text)
        self.assertEqual(line, 3)
        text, line = prompts.pick(self.JS, "build", "a.js")
        self.assertTrue(text.startswith("function build") and text.endswith("}"), text)
        self.assertNotIn("module", text)
        self.assertEqual(prompts.pick(self.JS, "sys", "a.js")[0].strip(), "sys: '한 줄, 글'")
        self.assertIsNone(prompts.pick(self.JS, "없음", "a.js"))
        self.assertEqual(prompts.pick("전문", "", "a.md"), ("전문", 1))

    def test_python_and_java(self):
        py = 'X = 1\nASK = """가\n나"""\n\n\ndef build(a):\n    return ASK + a\n\nY = 2\n'
        self.assertEqual(prompts.pick(py, "ASK", "a.py"), ('ASK = """가\n나"""', 2))
        self.assertEqual(prompts.pick(py, "build", "a.py")[0], "def build(a):\n    return ASK + a")
        java = 'class A {\n  static final String ASK = """\n    가; 나\n    """;\n  int z = 1;\n}\n'
        got = prompts.pick(java, "ASK", "A.java")[0]
        self.assertIn("가; 나", got)
        self.assertNotIn("int z", got)


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-prompts-"))
        self.repo = H.make_repo(self.root, "app")
        H.write(os.path.join(self.repo, "p/ask.md"), "첫 줄\n옛 줄\n끝 줄\n")
        H.write(os.path.join(self.repo, "p/keep.md"), "그대로\n")
        H.write(os.path.join(self.repo, ".gitignore"), "*.local\n")
        H.commit_all(self.repo, "처음")
        self.base = H.git(self.repo, "rev-parse", "HEAD").strip()
        self.wt = os.path.join(self.root, "wt")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/x", self.wt)

    def tearDown(self):
        shutil.rmtree(self.root)

    def src(self, memo=None):
        return prompts.Source.worktree(self.wt, self.base, H.git(self.wt, "rev-parse", "HEAD").strip(), memo)

    def docs(self, rows):
        out = {}
        for _, d, body in rows:
            out[d] = body
        return out


class AttachTest(RepoCase):
    def edit(self):
        H.write(os.path.join(self.wt, "p/ask.md"), "첫 줄\n새 줄\n끝 줄\n")          # 커밋하지 않은 것
        H.write(os.path.join(self.wt, "p/fresh.md"), "새 프롬프트\n")

    def test_worktree_states_text_and_diff(self):
        self.edit()
        card, rows = prompts.attach({"prompts.json": rec(step("a"), step("b", "p/fresh.md", after=["a"]), step("c", "p/keep.md"), step("d", "p/none.md"))}, "app/x", self.src())
        self.assertEqual(bare(card), {"n": 4, "new": 1, "changed": 1, "gone": 1})
        d = self.docs(rows)
        view = json.loads(d["prompts"])
        self.assertEqual([t["state"] for t in view["texts"]], ["changed", "new", "same", "gone"])
        self.assertEqual(d["prompt:p1"], "첫 줄\n새 줄\n끝 줄\n")
        self.assertEqual(d["prompt-diff:p1"].split("\n"), ["@", " 첫 줄", "-옛 줄", "+새 줄", " 끝 줄"])
        self.assertNotIn("prompt-diff:p3", d)
        self.assertNotIn("prompt:p4", d)
        self.assertEqual(prompts.line(card), "프롬프트 4 · 새로 1 · 바꿈 1 · 코드에 없음 1")
        first, rest = prompts.cell(card).split("\n", 1)
        self.assertEqual((first, json.loads(rest)), (prompts.line(card), card))

    def test_no_file_means_no_model(self):
        """모델을 쓰는지는 기록이 있는지로만 안다 — 글에 「프롬프트」가 있어도 짐작하지 않는다."""
        self.assertEqual(prompts.attach({"proposal.md": "프롬프트 LLM"}, "app/x", lambda: self.fail("코드를 읽지 않는다")), (None, []))
        self.assertEqual(prompts.cell(None), "")

    def test_private_sends_only_count_and_names(self):
        docs = {"prompts.json": rec(step("a", name="hana@example.com 에게"), step("b")), "prompt-run.json": TRACE}
        card, rows = prompts.attach(docs, "app/x", lambda: self.fail("코드를 읽지 않는다"), private=True)
        self.assertEqual((card["n"], card["private"], card["names"][1], rows), (2, True, "이름 b", []))
        self.assertNotIn("hana@", json.dumps(card))
        self.assertNotIn("run", card)
        self.assertEqual(prompts.attach({"prompts.json": rec({"id": "b", "name": "빈 것"})}, "app/x", private=True)[0]["lacks"], 4)      # 수만

    def test_mask_and_isolation(self):
        H.write(os.path.join(self.wt, "p/ask.md"), "담당 hana@example.com 에게\n")
        _, rows = prompts.attach({"prompts.json": rec(step("a"))}, "app/x", self.src())
        self.assertNotIn("hana@example.com", json.dumps(rows, ensure_ascii=False))
        logs = []
        self.assertEqual(prompts.attach({"prompts.json": rec(step("a"))}, "app/x", lambda: 1 / 0, log=logs.append), ({"n": 0, "bad": "기록을 읽다가 오류가 남"}, []))
        self.assertIn("app/x", logs[0])
        self.assertTrue(prompts.attach({"prompts.json": "{"}, "app/x")[0]["bad"])

    def test_ignored_files_and_links_are_not_read(self):
        H.write(os.path.join(self.wt, "key.local"), "비밀\n")
        H.write(os.path.join(self.root, "밖.md"), "밖\n")
        os.symlink(os.path.join(self.root, "밖.md"), os.path.join(self.wt, "p", "link.md"))
        card, rows = prompts.attach({"prompts.json": rec(step("a", "key.local"), step("b", "p/link.md"))}, "app/x", self.src())
        self.assertEqual(card["gone"], 2)
        self.assertEqual([r[1] for r in rows], ["prompts"])

    def test_mark_changes_with_the_code(self):
        """코드의 프롬프트만 바뀌어도 지문이 달라져 화면이 다시 읽는다. 그대로면 지문도 그대로."""
        docs = {"prompts.json": rec(step("a"))}
        mark = lambda: prompts.attach(docs, "app/x", self.src())[0]["mark"]        # noqa: E731
        one = mark()
        self.assertEqual(mark(), one)
        self.edit()
        self.assertNotEqual(mark(), one)

    def test_unknown_base_is_said(self):
        src = prompts.Source(self.wt, tree=self.wt, before="")
        self.assertIn("견주지 못함", prompts.problems({}, src, self.wt)[0])

    def test_partly_wrong_record_says_so(self):
        card, rows = prompts.attach({"prompts.json": rec(step("a", "p/keep.md"), {"id": "b", "name": "빈 것"})}, "app/x", self.src())
        self.assertEqual((card["n"], card["lacks"]), (2, 4))
        self.assertIn(" · 확인 필요 4", prompts.line(card))
        self.assertIn("b — 모델이 비어 있음", json.loads(self.docs(rows)["prompts"])["lacks"])

    def test_big_file_is_searched_whole_and_long_prompt_says_cut(self):
        """이름은 파일 전체에서 찾고, 한도는 찾은 글에만 건다. 넘으면 잘렸다고 알린다."""
        H.write(os.path.join(self.wt, "src/big.js"), "// %s\nconst ASK = `뒤쪽`\n" % ("가" * (prompts.TEXT_MAX + 10)))
        H.write(os.path.join(self.wt, "p/long.md"), "나" * (prompts.TEXT_MAX + 10))
        card, rows = prompts.attach({"prompts.json": rec(step("a", "src/big.js#ASK"), step("b", "p/long.md"))}, "app/x", self.src())
        self.assertEqual(bare(card), {"n": 2, "new": 2})
        d = self.docs(rows)
        self.assertEqual(d["prompt:p1"], "const ASK = `뒤쪽`")
        a, b = json.loads(d["prompts"])["texts"]
        self.assertEqual((a.get("cut"), b["cut"], b["size"]), (None, prompts.TEXT_MAX, prompts.TEXT_MAX + 10))
        self.assertEqual(sum(len(r[2]) for r in rows if r[1].startswith("prompt:p2")), prompts.TEXT_MAX)

    def test_git_failure_is_not_missing_and_heals_next_round(self):
        """git 이 잠깐 실패하면 「코드에 없음」도 「새로」도 아니다. 실패는 캐시하지 않는다."""
        self.edit()
        real, docs, memo = prompts.gitlocal.git, {"prompts.json": rec(step("a"))}, {}

        def broken(*words):
            def git(args, *a, **k):
                if any(w in args for w in words):
                    raise prompts.gitlocal.GitError("시간 초과")
                return real(args, *a, **k)
            return git
        src = self.src(memo)
        try:
            for words, text in ((("ls-files",), False), (("ls-tree",), True), (("show",), True)):
                prompts.gitlocal.git = broken(*words)
                card, rows = prompts.attach(docs, "app/x", self.src(memo))
                self.assertEqual(bare(card), {"n": 1}, words)
                self.assertEqual(json.loads(self.docs(rows)["prompts"])["texts"][0]["state"], "unread", words)
                self.assertEqual("prompt:p1" in self.docs(rows), text, words)
            prompts.gitlocal.git = broken("ls-files")
            self.assertIn("프롬프트를 읽지 못함", "\n".join(self._says(docs, src)))
        finally:
            prompts.gitlocal.git = real
        self.assertEqual(bare(prompts.attach(docs, "app/x", self.src(memo))[0]), {"n": 1, "changed": 1})       # 다음 회차

    def _says(self, docs, src):
        keep, prompts.touched = prompts.touched, lambda *a, **k: []
        try:
            return prompts.problems(docs, src, self.wt)
        finally:
            prompts.touched = keep

    def test_long_text_is_split_not_cut(self):
        long = "가" * (config.DOC_CELL_MAX * 2 + 5)
        rows = prompts.chunks("app/x", "prompt:p1", long)
        self.assertEqual([r[1] for r in rows], ["prompt:p1", "prompt:p1+2", "prompt:p1+3"])
        self.assertEqual("".join(r[2] for r in rows), long)
        self.assertTrue(all(prompts.mine(r[1]) for r in rows) and not prompts.mine("proposal"))

    def test_merged_change_keeps_its_own_text(self):
        """끝난 change 는 합친 커밋의 전문 — 뒤에 다른 change 가 고쳐도 달라지지 않는다."""
        H.write_change(self.repo, "x", "정리")
        H.commit_all(self.repo, "제안")
        self.edit()
        shutil.copy(os.path.join(self.wt, "p/ask.md"), os.path.join(self.repo, "p/ask.md"))
        H.commit_all(self.repo, "구현")
        os.makedirs(os.path.join(self.repo, "openspec/changes/archive"), exist_ok=True)
        H.git(self.repo, "mv", "openspec/changes/x", "openspec/changes/archive/2026-12-20-x")
        H.commit_all(self.repo, "archive")
        H.write(os.path.join(self.repo, "p/ask.md"), "딴 change 가 고침\n")
        H.commit_all(self.repo, "뒤의 일")
        memo = {}
        src = prompts.Source.merged(self.repo, "main", "x", "openspec/changes/archive/2026-12-20-x", memo)
        card, rows = prompts.attach({"prompts.json": rec(step("a"), step("k", "p/keep.md"))}, "app/x", src)
        self.assertEqual(bare(card), {"n": 2, "changed": 1})
        self.assertIn("+새 줄", self.docs(rows)["prompt-diff:p1"])
        self.assertEqual(self.docs(rows)["prompt:p1"], "첫 줄\n새 줄\n끝 줄\n")
        prompts.prune(memo)                       # 쓴 것은 남는다
        self.assertTrue(memo)
        prompts.prune(memo)                       # 다음 바퀴에 쓰지 않은 것은 치운다
        self.assertEqual(memo, {})

    def test_extra_record_from_the_board(self):
        old, config.PROMPTS_DIR = config.PROMPTS_DIR, os.path.join(self.root, "extra")
        try:
            H.write(os.path.join(config.PROMPTS_DIR, "app", "done.json"), rec(step("a", "p/keep.md")))
            H.write(os.path.join(config.PROMPTS_DIR, "app", "done.run.json"), TRACE)
            card, rows = prompts.attach({}, "app/done", self.src())
            self.assertEqual(bare(card), {"n": 1, "extra": True, "run": True})
            own, _ = prompts.attach({"prompts.json": rec(step("a"), step("b"))}, "app/done", self.src())
            self.assertEqual(own["n"], 2)          # change 폴더의 것이 먼저
            self.assertNotIn("extra", own)
        finally:
            config.PROMPTS_DIR = old


class RunTest(unittest.TestCase):
    def test_published_example_is_read(self):
        d, why = prompts.read_run({"prompt-run.json": TRACE})
        self.assertEqual((why, d["run"]["calls"], len(d["spans"])), ("", 5, 6))
        body = json.loads("".join(r[2] for r in prompts.run_rows("app/x", d)))
        self.assertFalse(body["light"])
        self.assertNotIn("prompts", body["trace"])                                        # 전문은 코드에서 따로 싣는다
        self.assertTrue(body["trace"]["spans"][1]["body"])

    def test_only_made_up_data(self):
        """제품에서 내려받은 기록(app)에는 실제 자료가 있을 수 있어 싣지 않고 까닭을 말한다."""
        d = json.loads(TRACE)
        d["run"]["source"] = "app"
        got, why = prompts.read_run({"prompt-run.json": json.dumps(d)})
        self.assertIsNone(got)
        self.assertIn("지어낸 자료", why)
        self.assertIn("model-trace/1", prompts.read_run({"prompt-run.json": "{}"})[1])
        self.assertEqual(prompts.read_run({}), (None, ""))

    def test_unknown_fields_missing_bodies_and_size(self):
        d = json.loads(TRACE)
        d["새 칸"] = 1
        d["spans"][1]["body"] = None
        self.assertEqual(prompts.read_run({"prompt-run.json": json.dumps(d)})[1], "")
        d["spans"][2]["body"]["gen_ai.output.messages"][0]["parts"][0]["content"] = "가" * prompts.RUN_MAX
        body = json.loads("".join(r[2] for r in prompts.run_rows("app/x", d)))
        self.assertTrue(body["light"])
        self.assertEqual({s["body"] for s in body["trace"]["spans"]}, {None})
        self.assertEqual(body["trace"]["spans"][2]["attributes"]["gen_ai.usage.output_tokens"], 1200)


class ToolTest(RepoCase):
    def setUp(self):
        super().setUp()
        self.cdir = H.write_change(self.wt, "x", "정리")
        self.conf = os.path.join(self.root, "conf")
        H.write(os.path.join(self.conf, "repos.json"), json.dumps({"repos": [{"short": "app", "repo": None, "paths": [self.repo], "prompts": ["p/*.md"]}]}))
        self.file = os.path.join(self.cdir, "prompts.json")

    def run_tool(self, *args):
        env = dict(os.environ, CHANGEBOARD_CONFIG_DIR=self.conf, CHANGEBOARD_REPOS=os.path.join(self.conf, "repos.json"), CHANGEBOARD_STATE_DIR=os.path.join(self.root, "state"), CHANGEBOARD_PROMPTS_DIR=os.path.join(self.root, "extra"))
        p = subprocess.run([sys.executable, TOOL] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return p.returncode, p.stdout

    def test_nothing_to_say_without_prompts(self):
        self.assertEqual(self.run_tool("check", self.cdir), (0, "프롬프트 기록 없음(바꾼 프롬프트도 없음)\n"))
        code, out = self.run_tool("new", self.cdir)
        self.assertEqual((code, os.path.exists(self.file)), (0, False))
        self.assertIn("--add", out)

    def test_new_fill_check_and_drift(self):
        H.write(os.path.join(self.wt, "p/ask.md"), "새 전문\n")
        H.write(os.path.join(self.wt, "src/a.js"), "const ASK = `코드 안 {x}`\n")
        code, out = self.run_tool("check", self.cdir)
        self.assertEqual(code, 4)
        self.assertIn("기록(prompts.json)이 없음: p/ask.md", out)
        self.assertEqual(self.run_tool("new", self.cdir, "--add", "src/a.js#ASK")[0], 0)
        with open(self.file, encoding="utf-8") as f:
            data = json.load(f)
        steps = data["features"][0]["steps"]
        self.assertEqual([s["id"] for s in steps], ["ask", "ASK"])
        self.assertNotIn("새 전문", json.dumps(data, ensure_ascii=False))                    # 전문은 적지 않는다
        code, out = self.run_tool("check", self.cdir)
        self.assertEqual(code, 4)
        self.assertIn("ask — 넣는 것이 비어 있음", out)
        data["features"][0]["name"] = "정리"
        for s in steps:
            s.update(name="이름", model="빠른 모델", called=None, out={"what": "답"})
            s["in"] = [{"what": "노트"}]
        steps[1]["after"] = ["ask"]
        H.write(self.file, json.dumps(data, ensure_ascii=False))
        code, out = self.run_tool("check", self.cdir)
        self.assertEqual((code, out), (0, "프롬프트 기록이 코드와 맞음 — 호출 2개\n"))
        H.write(os.path.join(self.wt, "p/ask.md"), "또 고친 전문\n")                       # 기록을 맞춘 뒤 바뀜
        H.write(os.path.join(self.wt, "src/a.js"), "const OTHER = 1\n")
        H.write(os.path.join(self.wt, "p/keep.md"), "빠뜨린 것\n")
        code, out = self.run_tool("check", self.cdir)
        self.assertEqual(code, 4)
        for w in ("ask — 기록을 맞춘 뒤 프롬프트가 바뀜", "ASK — 프롬프트가 코드에 없음: src/a.js#ASK", "바꾼 프롬프트가 기록에 없음: p/keep.md"):
            self.assertIn(w, out)
        self.assertNotIn("맞춘 뒤", self.run_tool("check", self.cdir, "--seen")[1])
        self.assertIn("더함\n  - p/keep.md", self.run_tool("new", self.cdir)[1])             # 있는 것은 두고 빠진 것만
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual([s["name"] for s in json.load(f)["features"][0]["steps"]], ["이름", "이름", ""])

    def test_trace_must_cover_named_steps(self):
        H.write(self.file, rec(step("a", trace="handover-notes/summarize"), step("b", "p/keep.md", trace="딴 이름"), step("c", "p/keep.md", trace="또 딴", when="가끔")))
        H.write(os.path.join(self.cdir, "prompt-run.json"), TRACE)
        code, out = self.run_tool("check", self.cdir)
        self.assertEqual(out.count("표시(seen)가 없음"), 3)                                  # 손으로 더한 자리도 맞춰 봤는지 묻는다
        code, out = self.run_tool("check", self.cdir, "--seen")
        self.assertEqual((code, out), (4, "- b — 실제로 부른 기록에 「딴 이름」 가 없음\n"))

    def test_show_and_arguments(self):
        H.write(self.file, rec(step("a", when="처음만")))
        code, out = self.run_tool("show", self.cdir, "--text")
        self.assertEqual(code, 0)
        self.assertIn("조건: 처음만", out)
        self.assertIn("| 옛 줄", out)
        self.assertEqual(self.run_tool("show", "app/none")[0], 2)
        self.assertEqual(self.run_tool("check", self.wt)[0], 2)


class CollectTest(unittest.TestCase):
    def test_card_sheet_and_saved_copy(self):
        with H.TempEnv() as env:
            repo = H.make_repo(env.root, "board")
            H.write(os.path.join(repo, "p/ask.md"), "옛것\n")
            H.commit_all(repo)
            wt = os.path.join(env.root, "wt")
            H.git(repo, "worktree", "add", "-q", "-b", "feat/x", wt)
            H.write(os.path.join(wt, "p/ask.md"), "새것\n")
            H.write(os.path.join(H.write_change(wt, "x", "정리"), "prompts.json"), rec(step("a")))
            H.write_change(wt, "y", "모델을 쓰지 않음")
            for private in (False, True):
                client = H.FakeSheets()
                run_once([{"short": "board", "repo": None, "paths": [repo], "customer_private": private}], sheet_client=client, log=lambda *_: None, now=H.NOW)
                grid = client.grid(sheet.TAB_CHANGES)
                cells = {r[0]: dict(zip(grid[0], r)).get("프롬프트", "") for r in grid[1:]}
                self.assertEqual(cells["board/x"].split("\n")[0], "프롬프트 1" + ("" if private else " · 바꿈 1"))
                self.assertEqual(cells["board/y"], "")
                names = [r[1] for r in client.grid(sheet.TAB_DOCS) if r[0] == "board/x" and prompts.mine(r[1])]
                self.assertEqual(sorted(names), [] if private else ["prompt-diff:p1", "prompt:p1", "prompts"])
                self.assertEqual(sorted(r[0] for r in prompts.saved("board/x")), sorted(names))
                self.assertNotIn("새것", json.dumps(cells, ensure_ascii=False))                   # 카드의 칸에는 전문이 없다


if __name__ == "__main__":
    unittest.main()
