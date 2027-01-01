"""(v1.29) 아키텍처 — 갱신 요청(받은 사건) · 현황 탭 · 만드는 작업의 회차(겹침 · 실패 · 뒤처짐) · 자료 탭에 싣기.

임시 상태 폴더 · 가짜 시트 · 가짜 그래프 도구 · 가짜 launchctl 로만 돈다.
"""
import importlib.util
import json
import os
import plistlib
import subprocess
import threading
import time
import unittest

import helpers as H
from changeboard import atlas, config, events, filelock, roles
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, QUEUE_TABS
from test_requests import PEOPLE, apply, ev

spec = importlib.util.spec_from_file_location("atlas_job", os.path.join(os.path.dirname(H.HERE), "atlas.py"))
job = importlib.util.module_from_spec(spec)
spec.loader.exec_module(job)

T0 = H.NOW


class FakeRun:
    def __init__(self, code=0):
        self.calls, self.code = [], code

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        return subprocess.CompletedProcess(cmd, self.code, "", "")


class Base(unittest.TestCase):
    gate = None

    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.addCleanup(self.env.__exit__)
        self.root = os.path.join(self.env.root, "notes")
        os.makedirs(self.root)
        H.git(self.root, "init", "-q")
        self.commit("a.js", "1\n")
        self.repos = [{"short": "notes", "repo": None, "paths": [self.root]}, {"short": "board", "repo": None, "paths": [os.path.join(self.env.root, "none")]}]
        self.kick = FakeRun()
        atlas.kick_runner = self.kick
        self.addCleanup(setattr, atlas, "kick_runner", None)
        old = job.CACHE, job.run_tool, job.MIN_SEC, job.log, os.environ.get("CHANGEBOARD_ATLAS_ABOUT")
        job.CACHE, job.log = os.path.join(self.env.root, "atlas"), lambda m: None
        os.environ["CHANGEBOARD_ATLAS_ABOUT"] = "0"
        self.tool_calls, self.fail, self.during = [], {}, None
        job.run_tool = self.tool

        def back():
            job.CACHE, job.run_tool, job.MIN_SEC, job.log = old[:4]
            os.environ.pop("CHANGEBOARD_ATLAS_ABOUT") if old[4] is None else os.environ.update(CHANGEBOARD_ATLAS_ABOUT=old[4])
        self.addCleanup(back)

    def commit(self, name, text):
        H.write(os.path.join(self.root, name), text)
        H.git(self.root, "add", "-A")
        H.git(self.root, "commit", "-q", "-m", "x")
        return H.git(self.root, "rev-parse", "HEAD").strip()

    def tool(self, short, root, ref, commit, gh, out):
        """가짜 그래프 도구 — self.fail = {자료: 까닭} 이면 그 자료만 실패, {"*": 까닭} 이면 도구가 죽음."""
        self.tool_calls.append((short, commit))
        if self.during:
            self.during()
        if "*" in self.fail:
            return None, self.fail["*"]
        os.makedirs(out, exist_ok=True)
        parts = {}
        for part, names in (("map", ("core", "symbols")), ("erd", ("erd",)), ("specs", ("specs", "spec-1"))):
            if part in self.fail:
                parts[part] = {"ok": False, "error": self.fail[part]}
                continue
            for n in names:
                H.write(os.path.join(out, n + ".json"), json.dumps({"commit": commit, "n": n}))
            parts[part] = dict({"ok": True, "commit": commit, "seconds": 1.5, "bytes": 10},
                               **{"map": {"files": 3, "symbols": 9}, "erd": {"tables": 2, "relations": 1, "sets": 1}, "specs": {"specs": 1}}[part])
        return {"parts": parts}, None

    def tick(self, **kw):
        return job.tick(self.repos[:1], publish_=False, **kw)

    def state(self, short="notes"):
        return atlas.load()["repos"][short]

    def rows(self, now=None):
        return {r["자료"]: r for r in atlas.public(atlas.rows(self.repos[:1], now or time.time()))}

    def round(self, rows, now=T0):
        proc = events.Processor(self.repos, [], now=now, log=lambda m: None, gate=self.gate)
        writes = proc.run(rows)
        proc.save()
        apply(rows, writes)
        return writes


class EventTest(Base):
    def test_request_is_recorded_once_and_kicks_the_job(self):
        rows = [ev("atlas-refresh", "notes", "")]
        self.round(rows)
        self.assertEqual(rows[0][6], "갱신 요청 받음 — notes · 바로 시작함")
        self.assertEqual([q["repo"] for q in atlas.load()["requests"]], ["notes"])
        self.assertEqual(len(self.kick.calls), 1)
        self.assertTrue(any(atlas.LABEL in str(x) for x in self.kick.calls[0]))
        rows.append(ev("atlas-refresh", "notes", "", at="2026-12-05T21:01:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "이미 요청됨 — notes · 곧 다시 만듦")
        self.assertEqual(len(atlas.load()["requests"]), 1)

    def test_unknown_repository_and_job_not_installed(self):
        self.kick.code = 113
        rows = [ev("atlas-refresh", "no-such", ""), ev("atlas-refresh", "notes", "", at="2026-12-05T21:01:00+09:00")]
        self.round(rows)
        self.assertEqual(rows[0][6], "모르는 저장소")
        self.assertIn("다음 정기 확인 때 시작함", rows[1][6])

    def test_request_does_not_build_anything_in_the_collector(self):
        self.round([ev("atlas-refresh", "notes", "")])
        self.assertEqual(self.tool_calls, [])


class RoleTest(Base):
    gate = roles.Gate(PEOPLE)

    def test_people_with_a_role_only(self):
        self.assertEqual(roles.KIND_ROLES["atlas-refresh"], roles.STAFF_ROLES)
        rows = [ev("atlas-refresh", "notes", "", who="stranger@example.com")]
        self.round(rows)
        self.assertNotIn("갱신 요청 받음", rows[0][6])
        self.assertEqual(atlas.load()["requests"], [])
        rows = [ev("atlas-refresh", "notes", "", who="ux@example.invalid", at="2026-12-05T21:02:00+09:00")]
        self.round(rows)
        self.assertIn("갱신 요청 받음", rows[0][6])


class TickTest(Base):
    def test_first_then_quiet_then_stale_then_rebuilt(self):
        self.assertEqual({r["상태"] for r in self.rows().values()}, {"아직 없음"})
        self.tick()
        r = self.rows()["구성 요소 지도"]
        self.assertEqual((r["상태"], r["요약"], r["걸린 초"]), ("최신", "파일 3 · 함수 9", 1.5))
        self.assertEqual(r["바탕 커밋"], self.tool_calls[0][1])
        self.tick()
        self.assertEqual(len(self.tool_calls), 1)                      # 움직이지 않았으면 만들지 않음
        new = self.commit("b.js", "2\n")
        self.tick()
        self.assertEqual(len(self.tool_calls), 1)                      # 한 시간이 지나지 않음 — 뒤처짐만 표시
        r = self.rows()["ERD"]
        self.assertEqual((r["상태"], r["앞선 커밋"], r["지금 커밋"]), ("뒤처짐", 1, new))
        job.MIN_SEC = 0
        self.tick()
        self.assertEqual(self.tool_calls[-1], ("notes", new))
        self.assertEqual({r["상태"] for r in self.rows().values()}, {"최신"})

    def test_request_builds_now_even_when_nothing_moved(self):
        self.tick()
        self.round([ev("atlas-refresh", "notes", "")])
        self.assertEqual(self.rows()["ERD"]["상태"], "요청됨")
        self.tick()
        self.assertEqual(len(self.tool_calls), 2)
        self.assertEqual(atlas.load()["requests"], [])

    def test_request_that_arrives_during_a_build_is_not_lost(self):
        def ask():
            self.during = None
            self.assertEqual(self.rows()["ERD"]["상태"], "만드는 중")
            self.round([ev("atlas-refresh", "notes", "")])
        self.during = ask
        self.tick()
        self.assertEqual(len(self.tool_calls), 2)
        self.assertEqual(atlas.load()["requests"], [])

    def test_two_runs_at_once_build_once(self):
        first = threading.Event()
        go = threading.Event()

        def hold():
            first.set()
            go.wait(10)
        self.during = hold
        t = threading.Thread(target=self.tick)
        t.start()
        self.assertTrue(first.wait(10))
        self.assertEqual(self.tick(), 0)                               # 두 번째는 바로 끝남
        self.assertEqual(len(self.tool_calls), 1)
        go.set()
        t.join(10)
        self.assertEqual({r["상태"] for r in self.rows().values()}, {"최신"})

    def test_failed_part_keeps_its_previous_document_and_says_why(self):
        self.tick()
        old = self.tool_calls[0][1]
        new = self.commit("b.js", "2\n")
        job.MIN_SEC, self.fail = 0, {"erd": "SQL 문법기가 죽음"}
        self.tick()
        r = self.rows()
        self.assertEqual((r["ERD"]["상태"], r["ERD"]["실패 까닭"], r["ERD"]["바탕 커밋"]), ("실패", "SQL 문법기가 죽음", old))
        self.assertTrue(r["ERD"]["실패한 때"])
        self.assertEqual(r["구성 요소 지도"]["바탕 커밋"], new)
        files = {k: json.loads(v)["commit"] for k, v in job.files_of("notes").items()}
        self.assertEqual((files["erd"], files["core"], files["symbols"]), (old, new, new))
        n = len(self.tool_calls)
        self.tick()
        self.assertEqual(len(self.tool_calls), n)                      # 실패 뒤에는 쉬었다가
        self.fail = {}
        self.round([ev("atlas-refresh", "notes", "")])                  # 요청은 바로
        self.tick()
        self.assertEqual(self.rows()["ERD"]["상태"], "최신")
        self.assertEqual(self.rows()["ERD"]["실패 까닭"], "")

    def test_dead_tool_and_missing_clone_are_failures_with_reasons(self):
        self.fail = {"*": "시간 초과(45분)"}
        self.tick()
        self.assertEqual({r["실패 까닭"] for r in self.rows().values()}, {"시간 초과(45분)"})
        job.tick(self.repos[1:], publish_=False)
        self.assertEqual(self.state("board")["parts"]["map"]["error"], "이 컴퓨터에 저장소가 없음")

    def test_mark_of_a_dead_run_is_cleared(self):
        self.tick()
        with atlas.locked():
            d = atlas.load()
            d["repos"]["notes"]["running"] = {"at": time.time(), "pid": 1}
            atlas.save(d)
        self.assertEqual(self.rows()["ERD"]["상태"], "만드는 중")
        self.assertEqual(self.rows(time.time() + 3 * 3600)["ERD"]["상태"], "최신")
        self.tick()
        self.assertEqual(self.rows()["ERD"]["상태"], "최신")

    def test_request_taken_by_a_dead_run_comes_back(self):
        self.tick()
        with atlas.locked():
            d = atlas.load()
            d["repos"]["notes"]["running"] = {"at": time.time(), "pid": 1, "asked": {"repo": "notes", "at": time.time(), "by": "하윤"}}
            atlas.save(d)
        n = len(self.tool_calls)
        self.tick()
        self.assertEqual(len(self.tool_calls), n + 1)
        self.assertEqual(atlas.load()["requests"], [])
        self.tick()
        self.assertEqual(len(self.tool_calls), n + 1)

    def test_commits_are_still_checked_while_resting_after_a_failure(self):
        self.fail = {"erd": "SQL 문법기가 멈춤"}
        self.tick()
        new = self.commit("b.js", "2\n")
        n = len(self.tool_calls)
        self.tick()
        self.assertEqual((len(self.tool_calls), self.state()["head"], self.state()["behind"]), (n, new, 1))

    def test_repository_can_be_left_out(self):
        off = [dict(self.repos[0], atlas=False)]
        job.tick(off, publish_=False)
        self.assertEqual((self.tool_calls, atlas.rows(off, time.time())), ([], []))
        rows = [["2026-12-26T10:00:00+09:00", "하윤", "notes", "atlas-refresh", "", "", ""]]
        self.repos = off
        self.round(rows)
        self.assertEqual(rows[0][6], "모르는 저장소")

    def test_state_and_documents_are_private_files(self):
        self.tick()
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(os.stat(atlas.path()).st_mode & 0o777, 0o600)
            self.assertEqual(os.stat(job.out_dir("notes")).st_mode & 0o777, 0o700)


class ScopesTest(Base):
    """(v1.45) 시험을 고른 결과 → 관계 그림이 읽는 자료. 여기서 범위를 셈하지 않고, 꼴이 다른 것은 싣지 않는다."""
    GOOD = {"ok": True, "changed": ["server/a.js"], "tests": [{"test": "tests/a.test.js", "why": "의존", "path": ["tests/a.test.js", "server/a.js"], "note": "me@example.com"}], "selected": 1, "all": 9,
            "widened": [], "unmatched": [], "maven": ["-pl", "x"], "seconds": {"graph": 1}}

    def drop(self, name, data):
        H.write(os.path.join(job.CACHE, "scopes", "notes", name + ".json"), data if isinstance(data, str) else json.dumps(data))

    def test_results_are_carried_as_they_are_and_only_once(self):
        self.tick()
        self.assertFalse(job.scopes("notes"))                       # 놓인 것이 없다
        self.drop("open-booking", self.GOOD)
        self.tick()                                                # 회차가 옮긴다 — 새 커밋이 없어도
        got = json.loads(job.files_of("notes")["scopes"])
        self.assertEqual(got["open-booking"]["changed"], ["server/a.js"])
        self.assertEqual(set(got["open-booking"]), {"changed", "tests", "selected", "all", "widened", "unmatched"})
        self.assertNotIn("me@example.com", json.dumps(got))
        self.assertFalse(job.scopes("notes"))                       # 그대로면 다시 싣지 않는다
        self.commit("a.js", "2\n")
        job.MIN_SEC = 0
        self.tick()                                                # 자료를 새로 만들어도 남는다
        self.assertIn("scopes", job.files_of("notes"))

    def test_the_answer_the_tool_really_gives_is_read(self):
        """fixtures/affected-tests.json 은 `affected-tests` 가 지어낸 저장소에서 실제로 낸 답이다. 꼴이 바뀌면 그 도구로 다시 만든다."""
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "affected-tests.json"), encoding="utf-8") as fh:
            real = json.load(fh)
        self.tick()
        self.drop("labels", real)
        self.assertTrue(job.scopes("notes"))
        got = json.loads(job.files_of("notes")["scopes"])["labels"]
        self.assertEqual(got["changed"], [c["file"] for c in real["changed"]])
        self.assertEqual([t["file"] for t in got["tests"]], [t["file"] for t in real["tests"]])
        self.assertEqual((got["selected"], got["all"]), (7, 8))
        self.assertIn("계약 — 두 서비스 이상을 함께 띄움", [w for t in got["tests"] for w in t["also"]])
        self.assertEqual([(w["file"], w["tests"]) for w in got["widened"]], [("services/order/pom.xml", 6)])
        self.assertEqual([u["file"] for u in got["unmatched"]], ["README.md"])
        real["tables"] = [{"table": "public.orders", "used_by": ["src/A%d.java" % i for i in range(20000)]}]      # 그림이 쓰지 않는 칸이 커도 버리지 않는다
        self.drop("labels", real)
        self.assertGreater(len(json.dumps(real)), job.SCOPE_BYTES)
        self.assertFalse(job.scopes("notes"))                       # 버리지 않았고, 쓰는 칸이 그대로라 다시 싣지도 않는다
        self.assertIn("labels", json.loads(job.files_of("notes")["scopes"]))

    def test_wrong_shapes_are_left_out(self):
        self.tick()
        for name, d in (("not-json", "{"), ("no-tests", {"changed": ["a"]}), ("outside", dict(self.GOOD, changed=["/Users/x/a.js"])), ("above", dict(self.GOOD, changed=["../b/a.js"])), ("test-outside", dict(self.GOOD, tests=[{"test": "a", "why": "의존", "path": ["/Users/x/a.js"]}])), ("name-outside", dict(self.GOOD, tests=[{"test": "/Users/x/a.test.js", "why": "의존"}])), ("wide-outside", dict(self.GOOD, widened=[{"file": "/Users/x/pom.xml", "why": "빌드 설정"}])),
                        ("unmatched-outside", dict(self.GOOD, unmatched=[{"file": "../b/use.md", "why": "문서"}])), ("odd-extra", dict(self.GOOD, widened=["pom.xml"])), ("odd-wide", dict(self.GOOD, widened=3)), ("odd-path", dict(self.GOOD, tests=[{"test": "a", "why": "의존", "path": 3}])), ("module-outside", dict(self.GOOD, tests=[{"test": "a.B", "why": "의존", "module": "/Users/x/app"}])), ("no-why", dict(self.GOOD, tests=[{"test": "a"}])), ("too-big", dict(self.GOOD, changed=["a" * job.SCOPE_BYTES]))):
            self.drop(name, d)
        self.assertFalse(job.scopes("notes"))
        self.drop("good", self.GOOD)
        self.assertTrue(job.scopes("notes"))
        self.assertEqual(list(json.loads(job.files_of("notes")["scopes"])), ["good"])
        for name, d in (("next", {"format": "affected-tests/2"}), ("failed-half-way", {"ok": False, "error": "그래프를 읽지 못했어요"}), ("changed-outside", {"changed": [{"file": "/Users/x/a.js", "status": "M"}]}), ("changed-empty", {"changed": [{"status": "M"}]}),
                        ("file-outside", {"tests": [{"test": "a.B", "why": "의존", "file": "../b/B.java"}]}), ("odd-also", {"tests": [{"test": "a.B", "why": "의존", "also": 3}]})):
            self.drop(name, dict(self.GOOD, **d))
        self.drop("failed", {"format": "affected-tests/1", "ok": False, "repo": "notes", "error": "커밋을 찾지 못했어요: x"})
        self.assertFalse(job.scopes("notes"))
        self.drop("bare", {k: v for k, v in self.GOOD.items() if k in ("changed", "tests")})      # 덧붙는 칸은 없어도 된다
        self.assertTrue(job.scopes("notes"))

    def test_the_answer_of_the_picking_tool_is_accepted(self):
        """도구가 실제로 낸 답(tools/code-graph 의 시험이 같은지 지킨다)이 버려지지 않고, 그림이 쓰는 칸이 그대로 남는다."""
        path = os.path.join(os.path.dirname(os.path.dirname(H.HERE)), "tools", "code-graph", "tests", "affected-tests-1.json")
        with open(path, encoding="utf-8") as f:
            answer = json.load(f)
        self.tick()
        self.drop("from-the-tool", answer)
        self.assertTrue(job.scopes("notes"))
        got = json.loads(job.files_of("notes")["scopes"])["from-the-tool"]
        self.assertEqual([got[k] for k in ("changed", "selected", "all")], [answer[k] for k in ("changed", "selected", "all")])
        for k, used in (("tests", ("test", "file", "why", "also")), ("widened", ("file", "why", "tests")), ("unmatched", ("file", "why"))):
            self.assertEqual([[x.get(u) for u in used] for x in got[k]], [[x.get(u) for u in used] for x in answer[k]])


class RelTest(Base):
    def test_a_failed_relation_keeps_the_last_one(self):
        """(v1.45) 스펙끼리의 이음을 만들지 못한 회차는 지난 이음을 지우지 않는다."""
        real, ok = self.tool, [True]

        def tool(short, root, ref, commit, gh, out):
            meta, why = real(short, root, ref, commit, gh, out)
            meta["trace"] = {"ok": True}
            H.write(os.path.join(out, "trace.json"), "{}")
            H.write(os.path.join(out, "ask.json"), "{}")
            meta["rel"] = {"ok": ok[0]} if ok[0] else {"ok": False, "error": "KeyError: x"}
            if ok[0]:
                H.write(os.path.join(out, "rel.json"), json.dumps({"commit": commit}))
            return meta, why
        job.run_tool, job.MIN_SEC = tool, 0
        self.tick()
        first = job.files_of("notes")["rel"]
        ok[0] = False
        self.commit("a.js", "2\n")
        self.tick()
        self.assertEqual(len(self.tool_calls), 2)
        self.assertEqual(job.files_of("notes")["rel"], first)
        r = job.atlas.load()["repos"]["notes"]
        self.assertEqual(r["rel"]["error"], "KeyError: x")         # 까닭이 남고
        self.assertGreater(r["tryAfter"], 0)                       # 쉬었다가 다시 만든다

    def test_material_of_the_version_before_is_made_once_more(self):
        """(v1.45) 앞선 판이 만든 자료에는 이음이 없다 — 새 커밋이 없어도 한 번 다시 만든다."""
        real = self.tool

        def tool(*a):
            meta, why = real(*a)
            meta["parts"]["specs"]["specs"] = 1
            meta["trace"] = {"ok": True}
            for f in ("trace.json", "ask.json", "rel.json"):
                H.write(os.path.join(a[-1], f), "{}")
            meta["rel"] = {"ok": True}
            return meta, why
        job.run_tool = tool
        self.tick()
        job.note("notes", lambda r, d: r.pop("rel"))
        self.tick()
        self.assertEqual(len(self.tool_calls), 2)
        self.tick()
        self.assertEqual(len(self.tool_calls), 2)


class NotesTest(Base):
    """설명 — 무엇을 묻고, 무엇을 버리고, 언제 다시 묻지 않는지."""

    def setUp(self):
        super().setUp()
        os.environ["CHANGEBOARD_ATLAS_ABOUT"] = "1"
        self.prompts, self.dead, self.odd = [], False, {}
        self.put()

    def put(self, commit="c1", shift=0, word="insert into jobs (st) values ('open')"):
        d = job.out_dir("notes")
        core = {"repo": "notes", "files": [["src/a.js", 1, 10, "할 일을 저장한다", 0], ["src/b.js", 1, 10, "", 0]], "uses": [], "about": {}, "modules": [{"path": "src", "direct": False, "n": 2, "minor": False}]}
        ctx = {"commit": commit, "items": [
            {"k": "t", "id": "0:public.jobs", "name": "jobs", "said": "", "pk": ["id"], "fks": [],
             "cols": [{"n": "id", "t": "uuid"}, {"n": "st", "t": "text"}, {"n": "kind", "t": "text", "v": ["a", "b"]}, {"n": "memo", "t": "text", "d": "적어 둔 말"}],
             "lines": [["s.sql", 1 + shift, "create table jobs ("], ["src/a.js", 4 + shift, word]]},
            {"k": "f", "id": "src/b.js", "name": "src/b.js", "lines": [["src/b.js", 1, "export const x = 1"]]},
            {"k": "s", "id": "src/b.js#go", "name": "go", "line": 5 + shift, "lines": [["src/b.js", 5 + shift, "function go() {"]]}]}
        H.write(os.path.join(d, "core.json"), json.dumps(core))
        H.write(os.path.join(job.CACHE, "ctx", "notes.json"), json.dumps(ctx))

    def model(self, prompt):
        self.prompts.append(prompt)
        if self.dead:
            return None, {}
        if "DB 테이블들" in prompt:
            return {"1": dict({"d": "할 일 한 건", "e": ["1.1"], "c": {
                "st": {"d": "일의 상태", "k": "상태값", "e": ["1.2"], "v": [["open", "열림", "1.2"], ["closed", "닫힘", "1.2"], ["x", "지어냄", "9.9"]]},
                "kind": {"k": "종류값", "e": ["1.1"], "v": [["a", "첫째", "1.1"], ["zz", "목록에 없음", "1.1"]]},
                "memo": {"d": "바꿔 쓴 말", "k": "이름 · 글", "e": ["1.1"]}, "id": {"d": "근거 없는 말", "k": "식별자", "e": ["1.7"]}, "ghost": {"d": "없는 칸", "e": ["1.1"]}}}, **self.odd)}, {"in": 10, "out": 5, "cost": .01}
        return {str(n): {"d": "하는 일 owner@example.com", "e": ["%d.1" % n]} for n in range(1, 20)}, {"in": 10, "out": 5, "cost": .01}

    def run_notes(self, **kw):
        ok = job.describe("notes", self.model, **kw)
        p = os.path.join(job.out_dir("notes"), "notes.json")
        if not os.path.exists(p):
            return ok, None
        with open(p) as f:
            return ok, json.load(f)

    def test_only_what_the_lines_show_is_kept(self):
        ok, n = self.run_notes()
        self.assertTrue(ok)
        t = n["t"]["0:public.jobs"]
        place = lambda e: [(n["p"][p], line) for p, line in e]
        self.assertEqual((t["d"], place(t["e"])), ("할 일 한 건", [("s.sql", 1)]))
        self.assertEqual([v[:2] for v in t["c"]["st"]["v"]], [["open", "열림"]])            # 근거 줄에 없는 값은 버림
        self.assertEqual(place([t["c"]["st"]["v"][0][2:]]), [("src/a.js", 4)])
        self.assertEqual([v[0] for v in t["c"]["kind"]["v"]], ["a"])                        # CHECK 목록 밖의 값은 버림
        self.assertNotIn("d", t["c"]["memo"])                                               # 적힌 설명은 바꾸지 않음
        self.assertEqual(set(t["c"]), {"st", "kind", "memo"})                               # 근거 없는 말 · 없는 칸
        self.assertNotIn("@", json.dumps(n))
        self.assertEqual((n["s"]["src/b.js#go"]["l"], set(n["d"]), set(n["r"])), (5, {"src"}, {""}))
        self.assertEqual(n["left"], 0)

    def test_same_lines_are_never_asked_again(self):
        self.run_notes()
        n = len(self.prompts)
        self.assertFalse(self.run_notes()[0])                          # 같은 커밋
        self.put("c2", shift=3)                                        # 커밋이 움직였지만 읽힌 글은 같음 — 줄 번호만 옮김
        ok, got = self.run_notes()
        self.assertEqual((ok, len(self.prompts), got["commit"]), (True, n, "c2"))
        self.assertEqual(got["t"]["0:public.jobs"]["e"][0][1], 4)
        self.put("c3", word="insert into jobs (st) values ('open', 1)")
        self.run_notes()
        self.assertEqual(len(self.prompts), n + 1)                     # 바뀐 테이블만

    def test_calls_are_limited_and_continue_next_round(self):
        old = job.CALLS_MAX
        self.addCleanup(setattr, job, "CALLS_MAX", old)
        job.CALLS_MAX = 1
        _, n = self.run_notes()
        self.assertEqual((len(self.prompts), set(n["t"]), n["f"]), (1, {"0:public.jobs"}, {}))
        self.assertGreater(n["left"], 0)
        job.CALLS_MAX = old
        self.assertEqual(self.run_notes()[1]["left"], 0)

    def test_silent_model_rests_and_the_map_stays(self):
        self.dead = True
        self.assertTrue(os.path.exists(os.path.join(job.out_dir("notes"), "core.json")))
        self.run_notes()
        n = len(self.prompts)
        self.assertEqual(self.state()["notes"]["error"], "모델이 답하지 않음")
        self.assertFalse(self.run_notes()[0])
        self.assertEqual(len(self.prompts), n)
        self.dead = False
        self.assertEqual(self.run_notes(force=True)[1]["left"], 0)

    def test_stops_for_a_new_request_and_can_be_turned_off(self):
        self.run_notes(stop=lambda: True)
        self.assertEqual(self.prompts, [])
        os.environ["CHANGEBOARD_ATLAS_ABOUT"] = "0"
        self.assertFalse(self.run_notes()[0])

    def test_answers_and_evidence_stay_on_this_machine(self):
        self.run_notes()
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(os.stat(os.path.join(job.CACHE, "desc", "notes.json")).st_mode & 0o777, 0o600)
        self.assertNotIn("ctx", job.files_of("notes"))
        self.assertIn("notes", job.files_of("notes"))
        self.assertIn("AI 설명 1", atlas.summary("erd", {"sets": 1, "tables": 1}, self.state()["notes"]))

    def test_a_request_during_the_descriptions_is_handled_in_the_same_round(self):
        def ask(short, **kw):
            if not self.asked:
                self.asked = True
                self.round([ev("atlas-refresh", "notes", "")])
            return False
        self.asked, old = False, job.describe
        self.addCleanup(setattr, job, "describe", old)
        job.describe = ask
        self.tick()
        self.assertEqual((len(self.tool_calls), atlas.load()["requests"]), (2, []))


class SheetTest(Base):
    def test_status_tab_is_mirrored_by_the_collector(self):
        self.tick()
        client = H.FakeSheets()
        repos = [dict(self.repos[0])]
        run_once(repos, sheet_client=client, now=T0, gh=_NoGh())
        g = client.grid(atlas.TAB)
        self.assertEqual(g[0], atlas.HEADER)
        self.assertEqual(g[0], HEADERS[atlas.TAB])
        self.assertIn(atlas.TAB, QUEUE_TABS)
        self.assertEqual([r[1] for r in g[1:]], ["구성 요소 지도", "ERD", "스펙 문서"])
        with open(config.SNAPSHOT_FILE) as f:
            self.assertEqual(json.load(f)["atlas"][0]["저장소"], "notes")

    def test_documents_round_trip_and_shrink(self):
        c = H.FakeSheets()
        c.create("x", ["변경"])
        noise = os.urandom(120000).hex().encode()                      # 압축되지 않아 여러 칸에 걸침
        files = {"core": noise, "erd": "테이블".encode()}
        got = atlas.publish(c, "sid-1", "notes", files)
        g = c.grid("아키텍처 notes")
        self.assertEqual(got["rows"], len(g) - 1)
        self.assertGreater(got["rows"], 3)
        self.assertTrue(all(len(r[3]) <= 50000 for r in g))
        self.assertTrue(c.sheets["아키텍처 notes"]["protected"])
        self.assertEqual({k: atlas.unpack(g[1:], k) for k in files}, files)
        atlas.publish(c, "sid-1", "notes", {"erd": b"2"})
        g = c.grid("아키텍처 notes")
        self.assertEqual((len(g), atlas.unpack(g[1:], "erd"), atlas.unpack(g[1:], "core")), (2, b"2", None))

    def test_lost_tab_is_written_again_and_protection_is_kept_to_the_owner(self):
        os.makedirs(config.CONFIG_DIR, exist_ok=True)
        with open(config.SHEET_FILE, "w") as f:
            json.dump({"spreadsheetId": "sid-1"}, f)
        self.tick()
        c = H.FakeSheets()
        c.create("x", ["변경"])
        self.assertTrue(job.publish("notes", c))
        s = c.sheets["아키텍처 notes"]
        self.assertEqual((s["protected"], s["editors"]), (True, [c.owner]))
        s["editors"] = ["someone@example.com", c.owner]
        job.keep_tabs(self.repos[:1], c)
        self.assertEqual(s["editors"], [c.owner])
        del c.sheets["아키텍처 notes"]
        job.keep_tabs(self.repos[:1], c)                               # 한 시간이 안 지나 보지 않음
        self.assertEqual(self.rows()["ERD"]["실패 까닭"], "")
        with atlas.locked():
            d = atlas.load()
            d["tabsAt"] = 0
            atlas.save(d)
        job.keep_tabs(self.repos[:1], c)
        self.assertIn("없어짐", self.rows()["ERD"]["실패 까닭"])
        self.assertTrue(job.publish("notes", c))
        self.assertIn("아키텍처 notes", c.sheets)
        self.assertEqual(self.rows()["ERD"]["상태"], "최신")

    def test_left_out_repository_is_not_published_by_a_retry(self):
        self.tick()
        job.note("notes", lambda r, d: r.update(published={"error": "Sheets API 429", "errorAt": 1}))
        seen, old = [], job.publish
        self.addCleanup(setattr, job, "publish", old)
        job.publish = lambda s, client=None: seen.append(s)
        job.tick([dict(self.repos[0], atlas=False)])
        self.assertEqual(seen, [])
        job.tick(self.repos[:1])
        self.assertEqual(seen, ["notes"])

    def test_mixed_versions_are_never_joined(self):
        a, b = atlas.pack({"core": os.urandom(80000)}), atlas.pack({"core": os.urandom(80000)})
        self.assertGreater(len(a), 1)
        self.assertIsNone(atlas.unpack([b[0]] + a[1:], "core"))

    def test_large_tab_is_written_in_pieces_and_the_grid_grows(self):
        c = H.FakeSheets()
        c.create("x", ["변경"])
        c.sheets["아키텍처 notes"] = {"sheetId": 900, "rowCount": 2, "columnCount": 4, "protected": True, "cells": {}}
        atlas.publish(c, "sid-1", "notes", {"core": os.urandom(3_000_000)})
        self.assertGreaterEqual(len([x for x in c.calls if x[0] == "values_batch_update"]), 3)

    def test_publish_failure_is_recorded_and_retried(self):
        os.makedirs(config.CONFIG_DIR, exist_ok=True)
        with open(config.SHEET_FILE, "w") as f:
            json.dump({"spreadsheetId": "sid-1"}, f)
        self.tick()
        c = H.FakeSheets()
        c.create("x", ["변경"])
        good, c.values_batch_update = c.values_batch_update, lambda *a: (_ for _ in ()).throw(RuntimeError("Sheets API 429"))
        self.assertFalse(job.publish("notes", c))
        self.assertIn("시트에 싣지 못함", self.rows()["ERD"]["실패 까닭"])
        c.values_batch_update = good
        self.assertTrue(job.publish("notes", c))
        self.assertEqual((self.rows()["ERD"]["상태"], self.rows()["ERD"]["자료 탭"]), ("최신", "아키텍처 notes"))
        self.assertFalse(job.publish("notes", c))                       # 같은 내용은 다시 쓰지 않음


class InstallTest(Base):
    def test_job_is_separate_from_the_collector_and_low_priority(self):
        p = plistlib.loads(plistlib.dumps(job.plist()))
        self.assertNotEqual(p["Label"], config.__dict__.get("LABEL"))
        self.assertEqual((p["Label"], p["StartInterval"], p["ProcessType"], p["ProgramArguments"][-1]), (atlas.LABEL, 600, "Background", "tick"))
        self.assertGreaterEqual(p["Nice"], 10)


class _NoGh:
    def __getattr__(self, name):
        raise AssertionError("GitHub 을 부르면 안 됨: " + name)


if __name__ == "__main__":
    unittest.main()
