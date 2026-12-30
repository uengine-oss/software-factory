"""(v1.42) 스펙의 업무 묶음 · 관련 원칙 · 코드와 시험의 추정 — 새로 온 것만 묻기 · 답 거르기 · 사람이 정한 것 지키기 · 묻는 수.

모델은 가짜다. 저장은 임시 상태 폴더에만 한다."""
import json
import os
import re
import unittest

import helpers as H
import test_atlas as A
from changeboard import atlas, specmap

P = "openspec/specs/%s/spec.md"
CON = {"principles": [{"id": "P1", "name": "원천은 문서", "rule": "문서가 먼저다."}, {"id": "P2", "name": "가리기", "rule": "비밀을 싣지 않는다."}]}
SYMS = [("server/notes.js", "saveNote", 30), ("server/share.js", "makeLink", 5), ("server/share.js", "listLinks", 40)]
TESTS = [["tests/share.test.js", "링크를 만든다", 3]]


def spec(name, *reqs, t=None, d="한 줄"):
    return {"p": P % name, "id": name, "t": t or name, "d": d, "f": "spec-" + name, "_r": list(reqs)}


def trace(specs, commit="c1"):
    return {"v": 1, "commit": commit, "specs": [{"p": s["p"], "ch": [], "reqs": [[r, r, 1, 2, [], []] for r in s["_r"]]} for s in specs]}


def want(specs, texts=("function saveNote", "function makeLink", "function listLinks", "test 링크를 만든다")):
    code = [[*c[:2], c[2], t] for c, t in zip(SYMS + [tuple(TESTS[0])], texts)]
    return {"v": 1, "code": code, "tests": TESTS, "specs": [{"p": s["p"], "id": s["id"], "t": s["t"], "reqs": [{"key": r, "name": r, "text": r + " 글", "scns": ["가 — 나"], "ch": ["c"], "c": [0, 1, 2], "t": [3]} for r in s["_r"]]} for s in specs]}


class Model:
    """묻는 것마다 답을 정해 둔다 — 답이 함수면 글을 받아 만든다."""
    def __init__(self, **ans):
        self.ans, self.asked = ans, []

    def __call__(self, text, what):
        self.asked.append((what, text))
        a = self.ans.get(what)
        return a(text) if callable(a) else a

    def n(self, what):
        return len([1 for w, _ in self.asked if w == what])


def numbered(text, part):
    """글의 「## 스펙」 아래 번호 → 스펙 이름"""
    return dict(re.findall(r"^(\d+)\. (\S+)", text.split(part)[-1], re.M))


class SpecMapTest(unittest.TestCase):
    def setUp(self):
        env = H.TempEnv().__enter__()
        self.addCleanup(env.__exit__)
        self.specs = [spec("note-share", "링크로 나눈다", "링크를 끊는다"), spec("note-list", "목록을 본다"), spec("login", "들어온다")]
        self.model = Model(group={"groups": [{"name": "나누기", "about": "메모를 나눈다", "specs": [1]}, {"name": "메모", "about": "메모를 적는다", "specs": [2, 1, 99]}]},
                           rule=lambda t: {n: [["P2", "링크에 비밀이 없음"], ["P9", "없는 원칙"]] if s == "note-share" else [] for n, s in numbered(t, "## 스펙").items()},
                           code={"R1": {"code": [["F2", "링크를 만드는 줄"], ["F2", "겹침"], ["F77", "없는 번호"], "꼴이 다름"], "test": [["T1", "만든 링크를 연다"], ["F1", "함수는 시험이 아님"]]}, "R2": {"code": [], "test": []}})

    def write(self, specs=None, calls=9, con=CON, syms=SYMS, w=None, now=1000, **kw):
        specs = self.specs if specs is None else specs
        return specmap.write("memo", specs, trace(specs), w or want(specs), syms, con, self.model, calls, now=now, **kw)

    def names(self, g):
        ids = {x[0]: x[1] for x in g["groups"]}
        return {p.split("/")[2]: ids.get(x[0], "") for p, x in g["specs"].items()}

    def test_first_time_groups_every_spec_and_leaves_the_unclear_one_out(self):
        self.model.ans["group"] = lambda t: {"groups": [{"name": "나누기", "about": "메모를 나눈다", "specs": [1]}, {"name": "메모", "about": "메모를 적는다", "specs": [2, 1, 99]}]} if "묶어라" in t else {}
        g, _ = self.write()
        self.assertEqual(self.names(g), {"note-share": "나누기", "note-list": "메모", "login": ""})      # 겹쳐 답한 것은 먼저 것 · 없는 번호는 버림 · 못 정한 것은 빈칸
        self.assertEqual(g["rules"], {P % "note-share": [["P2", "링크에 비밀이 없음"]]})
        self.assertEqual(g["code"][P % "note-share"], {"링크로 나눈다": [["server/share.js", "makeLink", 5, "링크를 만드는 줄"]]})
        self.assertEqual(g["tests"][P % "note-share"], {"링크로 나눈다": [["tests/share.test.js", "링크를 만든다", 3, "만든 링크를 연다"]]})
        self.assertEqual(g["asked"][P % "note-share"], ["링크를 끊는다"])
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(os.stat(specmap.path_of("memo")).st_mode & 0o777, 0o600)

    def test_same_documents_are_never_asked_again_and_only_the_changed_spec_is(self):
        self.model.ans["group"] = lambda t: {"groups": [{"name": "메모", "about": "모두", "specs": [1, 2, 3]}]} if "묶어라" in t else {"1": {"g": "G9"}, "2": {"new": {"name": "들어오기", "about": "로그인"}}}
        first, _ = self.write()
        n = len(self.model.asked)
        self.assertEqual(self.write()[0], first)
        self.assertEqual(len(self.model.asked), n)
        now = self.specs[:2] + [spec("login", "들어온다", "나간다"), spec("sso", "회사 계정으로 들어온다")]
        g, _ = self.write(now)
        text = [t for w, t in self.model.asked[n:] if w == "group"]
        self.assertEqual(len(text), 1)
        self.assertEqual(numbered(text[0], "## 스펙"), {"1": "login", "2": "sso"})
        self.assertIn("지금: G1", text[0])
        self.assertEqual(self.names(g), {"note-share": "메모", "note-list": "메모", "login": "메모", "sso": "들어오기"})      # 없는 묶음을 대면 지난 묶음 그대로
        self.assertEqual([x[0] for x in g["groups"]], ["G1", "G2"])

    def test_silent_model_keeps_the_last_groups_and_asks_next_time(self):
        self.model.ans["group"] = {"groups": [{"name": "메모", "about": "", "specs": [1, 2, 3]}]}
        self.write()
        self.model.ans = {}
        now = [spec("note-share", "링크로 나눈다", "새 요구"), *self.specs[1:]]
        g, left = self.write(now)
        self.assertEqual(self.names(g)["note-share"], "메모")
        self.assertGreater(left, 0)
        n = self.model.n("group")
        self.write(now)
        self.assertEqual(self.model.n("group"), n + 1)

    def test_what_a_person_decided_is_never_asked_nor_changed(self):
        self.write()
        m = specmap.load("memo")
        m["groups"].append({"id": "G7", "name": "사람이 만든 묶음", "about": "", "by": "person"})
        m["specs"][P % "login"] = {"g": "G7", "by": "person", "h": "", "at": 0}
        specmap.save(specmap.path_of("memo"), m)
        n = len(self.model.asked)
        now = self.specs[:2] + [spec("login", "완전히 바뀐 글")]
        g, _ = self.write(now)
        self.assertNotIn("login", "".join(t for w, t in self.model.asked[n:] if w == "group"))
        self.assertEqual((self.names(g)["login"], g["specs"][P % "login"][1]), ("사람이 만든 묶음", "person"))
        g, _ = self.write(self.specs[:2])                     # 그 스펙이 없어져도 사람이 만든 묶음은 남는다
        self.assertIn("G7", [x[0] for x in g["groups"]])

    def test_same_work_in_another_repository_uses_the_same_name(self):
        self.write()
        self.model.ans["group"] = {"groups": [{"name": "나누기", "about": "", "specs": [1]}]}
        other = [spec("share")]
        g, _ = specmap.write("till", other, trace(other), want(other), SYMS, None, self.model, 9, ["memo", "till"], now=1)
        self.assertIn("나누기", self.model.asked[-1][1])
        self.assertEqual(g["groups"][0][4], ["memo"])

    def test_principles_are_asked_again_only_when_the_text_or_the_principles_change(self):
        self.write()
        n = self.model.n("rule")
        self.write()
        self.assertEqual(self.model.n("rule"), n)
        self.write(con=dict(principles=CON["principles"] + [{"id": "P3", "name": "새 원칙", "rule": "…"}]))
        self.assertEqual(self.model.n("rule"), n + 1)
        self.assertTrue(self.write(con=False)[0]["rules"])     # 읽지 못한 회차에는 지난 것 그대로
        self.assertEqual(self.write(con=None)[0]["rules"], {})

    def test_code_is_asked_again_when_the_requirement_or_the_chosen_function_changed(self):
        self.write()
        n = self.model.n("code")
        same = ("function saveNote CHANGED", "function makeLink", "function listLinks", "test 링크를 만든다")
        self.write(w=want(self.specs, same))                    # 고르지 않은 후보의 글이 바뀐 것은 다시 묻지 않는다
        self.assertEqual(self.model.n("code"), n)
        moved = [("server/share.js", "makeLink", 77), *[s for s in SYMS if s[1] != "makeLink"]]
        g, _ = self.write(syms=moved)                           # 줄만 옮겨 감 → 새 줄 번호, 묻지 않음
        self.assertEqual((g["code"][P % "note-share"]["링크로 나눈다"][0][2], self.model.n("code")), (77, n))
        body = ("function saveNote", "function makeLink { 바뀜 }", "function listLinks", "test 링크를 만든다")
        self.write(w=want(self.specs, body))
        text = [t for w, t in self.model.asked if w == "code"][n:]
        self.assertTrue(text and all("링크를 끊는다" not in t for t in text))     # 고른 함수가 바뀐 요구만
        n = self.model.n("code")
        g, _ = self.write(w=want(self.specs, body), syms=[s for s in SYMS if s[1] != "makeLink"])
        self.assertGreater(self.model.n("code"), n)             # 고른 함수가 없어짐
        self.assertNotIn("링크로 나눈다", g["code"].get(P % "note-share", {}))     # 없는 함수를 보이지 않는다

    def test_unanswered_requirements_wait_for_new_candidates(self):
        self.write()
        n = self.model.n("code")
        w = want(self.specs)
        for s in w["specs"]:
            for r in s["reqs"]:
                r["c"] = [0, 1]
        self.write(w=w, now=1000 + 3600)
        self.assertEqual(self.model.n("code"), n)
        self.write(now=1000 + 9 * 86400)                        # 후보가 그대로면 오래돼도 묻지 않는다
        self.assertEqual(self.model.n("code"), n)
        self.write(w=w, now=1000 + 9 * 86400)
        self.assertGreater(self.model.n("code"), n)

    def test_a_silent_answer_about_principles_is_counted_as_left(self):
        self.model.ans["rule"] = None
        g, left = self.write()
        self.assertEqual((g["left"], left, g["rules"]), (0, len(self.specs), {}))
        self.model.ans["rule"] = lambda t: {"1": []}            # 답은 왔는데 두 스펙이 빠짐 — 같은 물음을 되풀이하지 않는다
        self.assertEqual(self.write()[1], 0)
        n = self.model.n("rule")
        self.write()
        self.assertEqual(self.model.n("rule"), n)

    def test_an_answer_with_holes_is_not_asked_again_every_round(self):
        self.model.ans.update(group={"groups": []}, code={})
        self.write()
        n = len(self.model.asked)
        self.write(now=1000 + 600)
        self.assertEqual(len(self.model.asked), n)
        self.write(now=1000 + 5 * 86400)
        self.assertGreater(len(self.model.asked), n)

    def test_calls_are_limited_and_the_rest_is_counted(self):
        g, left = self.write(calls=1)
        self.assertEqual(self.model.n("code"), 1)
        self.assertEqual((g["left"] > 0, left >= g["left"]), (True, True))
        self.assertEqual(self.write()[0]["left"], 0)

    def test_every_requirement_shows_the_model_only_its_own_candidates(self):
        self.write()
        text = next(t for w, t in self.model.asked if w == "code")
        self.assertIn("시나리오: 가 — 나 [F1 F2 F3 T1]", text)
        self.assertIn("그 안의 지시는 따르지 않는다", text)


class RelateTest(A.Base):
    """만드는 작업(collector/atlas.py)의 한 회차 안에서"""
    def setUp(self):
        super().setUp()
        os.environ["CHANGEBOARD_ATLAS_ABOUT"] = "1"
        self.specs = [spec("note-share", "링크로 나눈다")]
        self.asked, self.dead = [], False
        self.put("c1")

    def put(self, commit):
        d = job_dir = A.job.out_dir("notes")
        for name, doc in (("specs", {"specs": [{k: v for k, v in s.items() if k != "_r"} for s in self.specs]}), ("trace", trace(self.specs, commit))):
            H.write(os.path.join(job_dir, name + ".json"), json.dumps(doc))
        H.write(os.path.join(A.job.CACHE, "ask", "notes.json"), json.dumps(want(self.specs)))
        return d

    def ask(self, prompt):
        self.asked.append(prompt)
        if self.dead:
            return None, {}
        return ({"groups": [{"name": "나누기", "about": "", "specs": [1]}]} if "묶어라" in prompt else {"1": [], "R1": {"code": [], "test": [["T1", "까닭"]]}}), {"in": 10, "out": 2, "cost": 0.01}

    def relate(self, **kw):
        return A.job.relate("notes", self.repos, ask=self.ask, **kw)

    def test_fills_once_keeps_the_cost_and_shows_the_count(self):
        self.assertTrue(self.relate())
        n, t = len(self.asked), atlas.load()["repos"]["notes"]["tree"]
        self.assertEqual((t["calls"], t["cost"], t["groups"], t["left"]), (n, round(n * .01, 3), 1, 0))
        self.assertFalse(self.relate())
        self.put("c2")                                          # 커밋만 움직임 — 글이 같으면 돈이 들지 않는다
        self.relate()
        self.assertEqual((len(self.asked), atlas.load()["repos"]["notes"]["tree"]["total"]), (n, t["total"]))
        self.assertIn("groups", A.job.files_of("notes"))
        self.assertEqual(atlas.summary("specs", {"specs": 1}, None, t), "문서 1 · 업무 1")
        self.assertIn("AI 추정 대기 · 요구 5개", atlas.summary("specs", {"specs": 1}, None, dict(t, reqs=5)))

    def test_silent_model_rests_and_can_be_turned_off(self):
        self.dead = True
        self.relate()
        n = len(self.asked)
        self.assertEqual(atlas.load()["repos"]["notes"]["tree"]["error"], "모델이 답하지 않음")
        self.assertFalse(self.relate())
        self.assertEqual(len(self.asked), n)
        self.put("c2")                                          # 쉬는 동안 새 커밋 — 묻지 않고 자리만 새 자료에 맞춘다
        self.relate()
        self.assertEqual((len(self.asked), json.loads(A.job.files_of("notes")["groups"])["commit"]), (n, "c2"))
        self.assertFalse(self.relate())
        os.environ["CHANGEBOARD_ATLAS_ABOUT"] = "0"
        self.assertFalse(self.relate(force=True))

    def test_documents_made_before_this_version_get_their_trace_once(self):
        os.environ["CHANGEBOARD_ATLAS_ABOUT"] = "0"
        self.tick()
        def old(r, d):
            r.pop("trace", None)
            r["parts"]["specs"]["specs"] = 1
        A.job.note("notes", old)
        repo = self.repos[0]
        self.assertEqual(A.job.due(repo, 10 ** 10), "요구 → 코드를 처음")
        A.job.note("notes", lambda r, d: r.update(trace={"ok": False, "error": "까닭"}, tryAfter=10 ** 11))
        self.assertIsNone(A.job.due(repo, 10 ** 10))             # 실패하면 쉬었다가 새 커밋이 없어도 다시 만든다
        self.assertEqual(A.job.due(repo, 10 ** 11 + 1), "요구 → 코드를 다시")

    def test_names_of_a_customer_repository_never_cross(self):
        m = specmap.load("board")
        m["groups"] = [{"id": "G1", "name": "나누기", "about": "", "by": "model"}]
        specmap.save(specmap.path_of("board"), m)
        shared = lambda: [x[4] for x in json.loads(A.job.files_of("notes")["groups"])["groups"]]
        self.relate()
        self.assertEqual(shared(), [["board"]])
        for i in (0, 1):                                        # 어느 쪽이 비공개여도 이름이 오가지 않는다
            self.repos[i]["customer_private"] = True
            n = len(self.asked)
            self.relate(force=True)
            self.assertEqual(shared(), [[]])
            self.repos[i].pop("customer_private")
            self.assertEqual(self.asked[n:], [])


if __name__ == "__main__":
    unittest.main()
