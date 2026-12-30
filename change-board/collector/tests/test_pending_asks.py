"""질문 동기화(tools/pending-asks.py) — 대화 기록 읽기(누구의 글인지) · 올리기 · 올리지 않을 것 · 상한 · 실패 뒤 다시 · 감시에서 부르기.
임시 상태 폴더 · 지어낸 대화 기록 · 가짜 claude 로만 돈다(진짜 모델 · 시트를 쓰지 않음)."""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import helpers as H
from changeboard import config, questions
from changeboard.core import iso

ROOT = os.path.dirname(config.COLLECTOR_DIR)
TOOL = os.path.join(ROOT, "tools", "pending-asks.py")
WATCH = os.path.join(os.path.dirname(ROOT), ".claude", "tools", "change", "watch.sh")
SID = "11111111-2222-3333-4444-555555555555"
NOW = H.NOW
ASK_TEXT = "안내 페이지를 고쳤습니다. 홈페이지에 **게시해도 될까요?** 답을 기다립니다."

FAKE = """
import json, os, sys, time
d = sys.argv[1]
n = len([x for x in os.listdir(d) if x.startswith("prompt")])
open(os.path.join(d, "prompt%d" % n), "w").write(sys.stdin.read())
open(os.path.join(d, "args"), "w").write(json.dumps([sys.argv, sorted(os.environ)]))
if os.path.exists(os.path.join(d, "slow")):
    open(os.path.join(d, "pid"), "w").write(str(os.getpid()))
    time.sleep(60)
if os.path.exists(os.path.join(d, "hook.py")):
    exec(open(os.path.join(d, "hook.py")).read())
a = open(os.path.join(d, "answer")).read()
if a == "FAIL":
    print("network down", file=sys.stderr); sys.exit(1)
print(json.dumps({"result": a, "is_error": False, "total_cost_usd": 0.01}))
"""


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


def q(**kw):
    return dict({"verdict": "post", "title": "안내 페이지를 홈페이지에 게시할까요?", "quote": "홈페이지에 게시해도 될까요?", "what": "안내 페이지 게시", "why": "글씨가 작음",
                 "impact": "모든 방문자에게 보임", "undo": "앞 판으로 되돌림", "kind": "push", "options": [], "irreversible": False, "touches": [],
                 "security": False, "change": "", "qa": "", "confidence": 0.95}, **kw)


class PendingAsksTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-pending-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.state = os.path.join(self.root, "state")
        self.model = os.path.join(self.root, "model")
        proj = os.path.join(self.root, ".claude", "projects", "p")
        for d in (self.state, self.model, proj):
            os.makedirs(d)
        self.log = os.path.join(proj, SID + ".jsonl")
        open(self.log, "w").close()
        with open(os.path.join(self.model, "fake.py"), "w") as f:
            f.write(FAKE)
        self.answer([])
        self.n = 0

    # ---- 꾸미기 ----
    def answer(self, qs):
        with open(os.path.join(self.model, "answer"), "w") as f:
            f.write(qs if isinstance(qs, str) else json.dumps({"questions": qs}, ensure_ascii=False))

    def row(self, ago, **d):
        self.n += 1
        with open(self.log, "a") as f:
            f.write(json.dumps(dict({"uuid": "u%d" % self.n, "timestamp": iso(NOW - ago), "isSidechain": False}, **d), ensure_ascii=False) + "\n")

    def says(self, text, ago=3600):
        self.row(ago, type="assistant", message={"model": "m", "content": [{"type": "text", "text": text}, {"type": "tool_use", "name": "Bash", "input": {"command": "비밀명령"}}]})

    def human(self, text, ago=3000, **kw):
        self.row(ago, type="user", origin={"kind": "human"}, message={"content": [{"type": "text", "text": text}]}, **kw)

    def asks(self, *items):
        with open(os.path.join(self.state, "asks.json"), "w") as f:
            json.dump({"version": 1, "items": {x["id"]: dict({"at": iso(NOW - 7200), "answer": "기다림", "kind": "push", "body": "", "title": "t"}, **x) for x in items}}, f)

    def env(self, **kw):
        e = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_SESSION")}
        e.update(HOME=self.root, USERPROFILE=self.root, CHANGEBOARD_STATE_DIR=self.state, CHANGEBOARD_NO_KICK="1", CLAUDE_CODE_SESSION_ID=SID, PENDING_ASKS_NOW=str(NOW),
                 PENDING_ASKS_CLAUDE="%s %s %s" % (sys.executable, os.path.join(self.model, "fake.py"), self.model))
        e.update(kw)
        return {k: v for k, v in e.items() if v is not None}

    def run_tool(self, *args, code=0, **env):
        r = subprocess.run([sys.executable, TOOL] + list(args), env=self.env(**env), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout

    def items(self):
        try:
            with open(os.path.join(self.state, "asks.json")) as f:
                return json.load(f)["items"]
        except OSError:
            return {}

    def st(self):
        with open(os.path.join(self.state, "pending-asks.json")) as f:
            return json.load(f)

    def prompts(self):
        return sorted(x for x in os.listdir(self.model) if x.startswith("prompt"))

    def data(self, n=-1):
        with open(os.path.join(self.model, self.prompts()[n])) as f:
            t = f.read()
        return json.loads(t[t.rindex("## 자료(JSON)") + len("## 자료(JSON)"):])

    # ---- 올리기 ----
    def test_posts_and_never_auto_proceeds(self):
        self.says(ASK_TEXT)
        self.answer([q(kind="decide", options=[{"name": "지금", "pros": "빠름", "cons": "", "recommended": True}, {"name": "내일", "pros": "", "cons": ""}])])
        out = self.run_tool()
        self.assertEqual(out, "질문 동기화: 1건을 올림 — A-1205-01 「안내 페이지를 홈페이지에 게시할까요?」\n")
        it = self.items()["A-1205-01"]
        self.assertEqual((it["from"], it["kind"], it["answer"]), ("질문 동기화", "decide", "기다림"))
        self.assertIn("> 홈페이지에 게시해도 될까요?", it["body"])
        # 추천안 · 종류 「결정」까지 갖춰도 자동 진행의 대상이 아니다
        self.assertEqual(questions.recommended(it), [1])
        self.assertIsNone(it.get("reversible"))
        self.assertEqual(questions.auto_block(it), "unmarked")
        self.assertIsNone(questions.due_at(dict(it, postedAt=it["at"])))
        # 도구 호출은 모델에 가지 않고, 대화 글은 회차 폴더에 남지 않는다. 비밀값이 든 환경 변수 · 도구도 없음
        self.assertNotIn("비밀명령", json.dumps(self.data(), ensure_ascii=False))
        runs = os.path.join(self.state, "pending-asks-runs")
        self.assertEqual([os.listdir(os.path.join(runs, d)) for d in os.listdir(runs)], [["answer.json"]])
        args, env = json.loads(read(self.model, "args"))
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertNotIn("CLAUDE_CODE_SESSION_ID", env)

    def test_no_new_text_does_not_call_model(self):
        self.says(ASK_TEXT)
        self.run_tool()
        self.human("다른 이야기", ago=1000)                              # 사용자의 글만 새로 옴
        self.run_tool()
        self.assertEqual(len(self.prompts()), 1)
        self.assertEqual(self.st()["sessions"][SID]["offset"], os.path.getsize(self.log))

    def test_hard_security_and_links(self):
        with open(os.path.join(self.state, "snapshot.json"), "w") as f:
            json.dump({"changes": [{"key": "notes/a", "stage": "구현 중"}, {"key": "notes/end", "stage": "종료"}]}, f)
        with open(os.path.join(self.state, "qa.json"), "w") as f:
            json.dump({"items": {"Q-1205-01": {"id": "Q-1205-01", "status": "접수", "change": ""}}}, f)
        self.says(ASK_TEXT + " 자료를 지워도 될까요? 색을 정해 주세요.")
        self.answer([q(irreversible=True, touches=["public", "이상한 값"], security=True, change="notes/a", qa="Q-1205-01"),
                     q(title="지우기", quote="자료를 지워도 될까요?", kind="delete", change="notes/end", qa="Q-9999-01"),
                     q(title="색", quote="색을 정해 주세요.", kind="decide", change="notes/none")])
        self.run_tool()
        a, b, c = (self.items()["A-1205-0%d" % i] for i in (1, 2, 3))
        self.assertEqual((a["reversible"], a["touches"], a["private"], a["change"], a["qa"]), (False, ["public"], True, "notes/a", "Q-1205-01"))
        self.assertEqual(a["effect"], "모든 방문자에게 보임")
        # 끝난 change 에 걸면 수집기가 바로 닫으므로 본문에만. 장부에 없는 것은 적지 않는다
        self.assertEqual((b["change"], b.get("qa")), ("", None))
        self.assertIn("- 관련: notes/end", b["body"])
        self.assertNotIn("Q-9999-01", b["body"])
        self.assertNotIn("notes/none", json.dumps(c, ensure_ascii=False))

    # ---- 올리지 않을 것 ----
    def test_known_and_answered_are_given_and_not_posted(self):
        self.asks({"id": "A-1205-01", "title": "안내 페이지 올리기"},
                  {"id": "A-1204-01", "title": "서버 켜기", "answer": "승인", "answeredAt": iso(NOW - 86400)},
                  {"id": "A-1204-02", "title": "소개 글", "answer": "취소", "result": "취소: change 가 끝남(종료)", "handledAt": iso(NOW - 86400)},
                  {"id": "A-1101-01", "title": "옛 것", "answer": "승인", "answeredAt": iso(NOW - 30 * 86400)})
        self.says(ASK_TEXT)
        self.answer([q(verdict="known", ask="A-1205-01"), q(verdict="answered"), q(verdict="button"), q(verdict="optional"), q(verdict="not_question")])
        self.assertEqual(self.run_tool("--every", "600"), "")
        self.assertEqual(len(self.items()), 4)
        d = self.data()
        self.assertEqual([x["id"] for x in d["openAsks"]], ["A-1205-01"])
        self.assertEqual({x["id"]: x["answer"] for x in d["recentAsks"]}, {"A-1204-01": "승인", "A-1204-02": "답 없이 닫힘"})

    def test_ask_hidden_by_hold_is_still_known(self):
        """보류한 change 에 걸려 화면에서 감춘 요청도 이미 있는 것 — 다시 올리지 않는다."""
        self.asks({"id": "A-1205-01", "title": "안내 페이지 올리기", "change": "notes/a"})
        with open(os.path.join(self.state, "holds.json"), "w") as f:
            json.dump({"version": 1, "holds": {"notes/a": {"at": iso(NOW - 3600)}}}, f)
        self.says(ASK_TEXT)
        self.answer([q(verdict="known", ask="A-1205-01")])
        self.assertEqual(self.run_tool("--every", "600"), "")
        self.assertEqual(([x["id"] for x in self.data()["openAsks"]], len(self.items())), (["A-1205-01"], 1))

    def test_known_without_real_number_is_told(self):
        self.says(ASK_TEXT)
        self.answer([q(verdict="known", ask="A-0000-01")])
        self.assertIn("그 번호가 없음", self.run_tool())

    def test_missing_quote_bad_kind_and_low_confidence(self):
        self.says("앞의 글입니다. 옛날 질문을 해도 될까요?", ago=7000)
        self.run_tool()
        self.says(ASK_TEXT)
        self.answer([q(title="없는 구절", quote="서버를 모두 지워도 될까요?"), q(title="앞 글의 구절", quote="옛날 질문을 해도 될까요?"), q(title="이상한 종류", kind="송금"),
                     q(title="망설임", confidence=0.5), q(title="아주 낮음", confidence=0.2)])
        out = self.run_tool()
        self.assertEqual(self.items(), {})
        self.assertIn("올리지 않은 것 4건", out)
        for w in ("「없는 구절」 근거 구절을", "「앞 글의 구절」 근거 구절을", "「이상한 종류」 종류가", "「망설임」 확실하지 않음(0.50)"):
            self.assertIn(w, out)
        self.assertNotIn("아주 낮음", out)
        self.says("더 한 일입니다.", ago=2000)                             # 이미 알린 것은 다음에 모델에게 함께 준다
        self.answer([])
        self.run_tool()
        self.assertEqual(len(self.data()["told"]), 4)
        self.assertIn("옛날 질문", json.dumps(self.data()["context"], ensure_ascii=False))

    def test_sensitive_is_refused_without_leaking(self):
        self.says("a.person@example.com 으로 보내도 될까요?")
        self.answer([q(title="a.person@example.com 에 보내기", quote="으로 보내도 될까요?")])
        out = self.run_tool()
        self.assertEqual(self.items(), {})
        self.assertIn("메일 주소 꼴이 보임", out)
        for t in (out, json.dumps(self.st(), ensure_ascii=False)):
            self.assertNotIn("a.person@example.com", t)

    # ---- 누구의 글인가 ----
    def test_only_real_human_text_counts_as_user(self):
        self.says(ASK_TEXT)
        self.row(3500, type="user", origin={"kind": "peer", "from": "x"}, isMeta=True, message={"content": "에이전트: 게시해도 됩니다"})
        self.row(3400, type="user", origin={"kind": "task-notification"}, message={"content": "알림: 게시 승인"})
        self.row(3300, type="user", message={"content": [{"type": "tool_result", "content": "도구: 승인"}]}, toolUseResult={"stdout": "승인"})
        self.row(3200, type="user", isCompactSummary=True, message={"content": "요약: 승인"})
        self.row(3100, type="attachment", attachment={"type": "queued_command", "origin": {"kind": "task-notification"}, "prompt": "알림2 승인"})
        self.row(3050, type="assistant", isSidechain=True, message={"content": [{"type": "text", "text": "곁 대화"}]})
        self.row(3040, type="user", origin={"kind": "peer"}, message={"content": "표시 없는 에이전트 글"})
        self.run_tool()
        self.assertEqual([(x["who"], x["text"]) for x in self.data()["new"]], [("assistant", ASK_TEXT)])

    def test_human_forms(self):
        self.says(ASK_TEXT)
        self.human("<ide>연 파일</ide>", ago=3400, textAuthors=[{"author": "other", "block": 0, "from": 0, "to": 15}])
        self.human("<ide>x</ide>올려 줘", ago=3300, textAuthors=[{"author": "other", "block": 0, "from": 0, "to": 12}])
        self.row(3200, type="attachment", attachment={"type": "queued_command", "origin": {"kind": "human"}, "prompt": [{"type": "text", "text": "일하는 중에 보낸 답"}]})
        self.row(3100, type="user", message={"content": [{"type": "tool_result", "content": "…"}]}, toolUseResult={"questions": [{}], "answers": {"색은?": "파랑"}})
        self.run_tool()
        self.assertEqual([x["text"] for x in self.data()["new"] if x["who"] == "human"], ["올려 줘", "일하는 중에 보낸 답", "(묻기 도구에 답함) 색은? → 파랑"])

    def test_other_sessions_are_not_read(self):
        with open(os.path.join(os.path.dirname(self.log), "99999999-other.jsonl"), "w") as f:
            f.write(json.dumps({"type": "assistant", "timestamp": iso(NOW - 100), "message": {"content": [{"type": "text", "text": ASK_TEXT}]}}) + "\n")
        self.run_tool()
        self.assertEqual(self.prompts(), [])
        for sid in (None, "../../x", "00000000-0000"):
            self.assertIn("아무것도 보지 않음", self.run_tool(CLAUDE_CODE_SESSION_ID=sid))
        self.assertEqual(self.prompts(), [])

    # ---- 자리 · 때 ----
    def test_fresh_text_waits_for_next_round(self):
        self.says("앞 일을 마쳤습니다.")
        self.says(ASK_TEXT, ago=60)
        self.run_tool()
        d = self.data()
        self.assertEqual(([x["text"] for x in d["new"]], [x["text"] for x in d["later"]]), (["앞 일을 마쳤습니다."], [ASK_TEXT]))
        self.answer([q()])
        self.run_tool(PENDING_ASKS_NOW=str(NOW + 600))
        self.assertEqual(len(self.items()), 1)

    def test_first_look_and_half_line(self):
        self.says("아주 오래된 글", ago=20 * 3600)
        self.says(ASK_TEXT)
        with open(self.log, "a") as f:
            f.write('{"type": "assistant", "mess')                       # 아직 쓰는 중인 줄
        self.run_tool()
        self.assertEqual([x["text"] for x in self.data()["new"]], [ASK_TEXT])
        self.assertLess(self.st()["sessions"][SID]["offset"], os.path.getsize(self.log))

    def test_big_file_start(self):
        big = "가" * 400000
        for i in range(12):                                            # 14MB 쯤 — 뒤에서부터 넓혀 찾는다
            self.row(30 * 3600 - i, type="user", message={"content": big}, origin={"kind": "peer"})
        self.says(ASK_TEXT, ago=11 * 3600)
        for i in range(12):
            self.row(10 * 3600 - i, type="user", message={"content": big}, origin={"kind": "peer"})
        self.run_tool()
        self.assertEqual([x["text"] for x in self.data()["new"]], [ASK_TEXT])

    def test_failure_keeps_position_and_tells_once(self):
        self.says(ASK_TEXT)
        self.answer("FAIL")
        outs = [self.run_tool("--every", "600", code=1, PENDING_ASKS_NOW=str(NOW + 700 * i)) for i in range(4)]
        self.assertEqual([bool(x) for x in outs], [False, False, True, False])
        self.assertIn("3번 잇달아 실패", outs[2])
        self.assertEqual(self.st()["sessions"], {})
        self.answer("JSON 아님")
        self.assertIn("questions JSON 이 없음", self.run_tool(code=1))
        self.answer([q()])
        self.assertIn("1건을 올림", self.run_tool())
        self.assertEqual(self.st()["fails"], 0)

    def test_broken_asks_file_is_a_failure(self):
        with open(os.path.join(self.state, "asks.json"), "w") as f:
            f.write("{깨짐")
        self.says(ASK_TEXT)
        self.answer([q()])
        self.assertIn("asks.json", self.run_tool(code=1))
        self.assertEqual(read(self.state, "asks.json"), "{깨짐")

    def test_cap_then_rest_next_round(self):
        self.says(" ".join("%d번 일을 해도 될까요?" % i for i in range(1, 8)))
        qs = [q(title="%d번 일" % i, quote="%d번 일을 해도 될까요?" % i) for i in range(1, 8)]
        self.answer(qs)
        out = self.run_tool()
        self.assertIn("5건을 올림", out)
        self.assertIn("2건은 다음 회차에", out)
        out = self.run_tool()                                          # 모델이 앞의 것을 또 내도 같은 글 · 같은 구절은 다시 올리지 않는다
        self.assertIn("2건을 올림", out)
        self.assertEqual(sorted(x["title"] for x in self.items().values()), ["%d번 일" % i for i in range(1, 8)])
        self.run_tool()
        self.assertEqual(len(self.prompts()), 2)

    def test_changes_while_judging_are_rechecked(self):
        self.says(ASK_TEXT)
        self.answer([q()])
        line = json.dumps({"type": "user", "uuid": "z", "timestamp": iso(NOW + 5), "origin": {"kind": "human"}, "message": {"content": "응 올려"}}, ensure_ascii=False)
        with open(os.path.join(self.model, "hook.py"), "w") as f:
            f.write("open(%r, 'a').write(%r)" % (self.log, line + "\n"))
        self.assertEqual(self.run_tool("--every", "600"), "")
        self.assertEqual((self.items(), self.st()["sessions"]), ({}, {}))
        os.unlink(os.path.join(self.model, "hook.py"))
        self.answer([q(verdict="answered")])
        self.run_tool(PENDING_ASKS_NOW=str(NOW + 700))
        self.assertIn("응 올려", json.dumps(self.data()["new"], ensure_ascii=False))
        self.assertEqual(self.items(), {})

    # ---- 명령 ----
    def test_every_lock_and_dry_run(self):
        self.says(ASK_TEXT)
        self.answer([q()])
        out = self.run_tool("--dry-run", "--since", "12h", "--session", self.log, CLAUDE_CODE_SESSION_ID=None)
        self.assertIn("올릴 것", out)
        self.assertEqual(os.listdir(self.state), [])
        self.run_tool("--every", "600")
        self.says("새 글", ago=200)
        self.run_tool("--every", "600", PENDING_ASKS_NOW=str(NOW + 300))   # 아직 10분이 안 됨
        self.assertEqual(len(self.prompts()), 2)
        from changeboard import filelock
        with filelock.held(os.path.join(self.state, "pending-asks.lock")):
            self.assertEqual(self.run_tool("--every", "600", PENDING_ASKS_NOW=str(NOW + 700)), "")
            self.assertIn("다른 것이 돌고 있음", self.run_tool())
        self.assertEqual(len(self.prompts()), 2)
        self.assertIn("A-1205-01", self.run_tool("--status"))

    def test_no_session_told_once_a_day_in_watch(self):
        self.assertIn("세션을 알 수 없음", self.run_tool("--every", "600", CLAUDE_CODE_SESSION_ID=None))
        self.assertEqual(self.run_tool("--every", "600", CLAUDE_CODE_SESSION_ID=None, PENDING_ASKS_NOW=str(NOW + 700)), "")

    # ---- 감시 ----
    def watch(self):
        return subprocess.Popen([H.BASH, WATCH], env=self.env(CHANGEBOARD_PENDING_ASKS=TOOL, CHANGEBOARD_ASK_SYNC="on"), stdout=subprocess.PIPE, text=True, start_new_session=True)

    def gone(self, pid):
        for _ in range(60):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.1)
        return False

    def test_watch_prints_line(self):
        self.says(ASK_TEXT)
        self.answer([q()])
        p = self.watch()
        try:
            for line in p.stdout:                       # 첫 줄은 「감시: …」
                if "질문 동기화" in line:
                    break
            self.assertIn("질문 동기화: 1건을 올림", line)
        finally:
            H.stop_group(p)
            p.stdout.close()
            p.wait(10)

    @unittest.skipIf(os.name == "nt", "Windows 에는 프로세스 무리 신호가 없다")
    def test_watch_end_stops_running_model(self):
        self.says(ASK_TEXT)
        open(os.path.join(self.model, "slow"), "w").close()
        for sig in (signal.SIGTERM, signal.SIGKILL):
            with self.subTest(sig=sig):
                p = self.watch()
                pidf = os.path.join(self.model, "pid")
                for _ in range(100):
                    if os.path.exists(pidf) and read(pidf):
                        break
                    time.sleep(0.1)
                pid = int(read(pidf))
                os.kill(p.pid, sig)                                    # 감시 하나만 — 나머지는 스스로 정리돼야 한다
                p.wait(10)
                self.assertTrue(self.gone(pid), "모델이 남음")
                p.stdout.close()
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                os.unlink(pidf)


if __name__ == "__main__":
    unittest.main()
