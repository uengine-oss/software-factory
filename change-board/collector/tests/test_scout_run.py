"""(v1.14) 조사 에이전트 tools/scout/run.py — 헤드리스 Claude · Gemini · codex · 받아쓰기를 가짜로 끼워(SCOUT_*_CMD) 한 회차를 돈다.

하루 조사(05시대 첫 회차 · 하루 5개 · 장부 · 같은 주소 빼기 · 모델이 본 「같은 것」) · 추가 조사(블로그식 보고 · 다듬기) · 곧장 조사
(--now --input 음성 · 문서) · Gemini 하루 1건 · 한도 글 · 로그인 화면 · 실패 · 회차 잠금 · launchd plist.
"""
import datetime as dt
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools", "scout", "run.py")
sys.path.insert(0, os.path.dirname(HERE))   # collector/
from changeboard import filelock  # noqa: E402
KST = dt.timezone(dt.timedelta(hours=9))


def at(h, m=0, day=9):
    return dt.datetime(2026, 12, day, h, m, tzinfo=KST).timestamp()


FAKE_CLAUDE = r'''
import json, os, sys
scn = json.load(open(sys.argv[1]))
prompt = sys.stdin.read()
log = os.path.join(os.path.dirname(sys.argv[1]), "claude-calls.jsonl")
with open(log, "a") as f:
    f.write(json.dumps({"args": sys.argv[2:], "cwd": os.getcwd(), "env": sorted(os.environ), "prompt": prompt}, ensure_ascii=False) + "\n")
if scn.get("claudeFail"):
    print(json.dumps({"type": "result", "is_error": True, "result": "Claude usage limit reached"})); sys.exit(1)
if "candidates.json" in prompt:
    out = scn["daily"]
    if scn.get("write", True):
        json.dump(out, open("candidates.json", "w"), ensure_ascii=False)
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(out, ensure_ascii=False),
                      "total_cost_usd": 0.01, "num_turns": 3}))
else:
    d = scn["deepen"]
    if d.get("report"):
        open("report.md", "w").write(d["report"])
    json.dump(d.get("meta") or {}, open("meta.json", "w"), ensure_ascii=False)
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(d.get("meta") or {}, ensure_ascii=False)}))
'''

FAKE_GEMINI = r'''
import json, os, sys
scn = json.load(open(sys.argv[1]))
with open(os.path.join(os.path.dirname(sys.argv[1]), "gemini-calls.jsonl"), "a") as f:
    f.write(json.dumps({"args": sys.argv[2:]}, ensure_ascii=False) + "\n")
print(json.dumps(scn.get("gemini") or {"status": "done", "report": "제품 A 는 미리 보기로 푼다.", "sources": [{"title": "A 문서", "url": "https://a.example/doc"}]}, ensure_ascii=False))
'''

FAKE_CODEX = r'''
import json, os, sys
a = sys.argv[2:]
out = a[a.index("-o") + 1]
text = a[-1].split("-----\n", 1)[1]
with open(os.path.join(os.path.dirname(sys.argv[1]), "codex-calls.jsonl"), "a") as f:
    f.write(json.dumps({"args": a[:-1]}, ensure_ascii=False) + "\n")
open(out, "w").write(text.replace("한다.", "해요."))
'''

FAKE_TRANSCRIBE = r'''
import json, os, sys
with open(os.path.join(os.path.dirname(sys.argv[1]), "transcribe-calls.jsonl"), "a") as f:
    f.write(json.dumps({"args": sys.argv[2:]}, ensure_ascii=False) + "\n")
print(json.dumps({"text": "회의 받아쓰기 — 우리 제품으로 블로그 예제를 바로 만들 수 있다", "seconds": 42}, ensure_ascii=False))
'''

REPORT = """# 에이전트 브라우저 탭

## 한 줄 요약
탭을 여럿 쓰는 브라우저 에이전트를 한다.

## 무엇인가
설명한다.

## 우리 제품 라인업과의 관계
노트 앱 agent-browser 와 닿는다.

## 추가 개발 없이 데모로 보일 수 있는가
지금 기능으로 따라 할 수 있다.

## 개발이 필요하면 무엇을
개선 · agent-browser · M.

## 출처
- https://example.com/tabs
"""


def cand(i, url=None, kind="product", **kw):
    c = {"kind": kind, "title": "후보 %d" % i, "summary": "요약 %d\n둘째 줄" % i, "value": "improve", "why": "까닭 %d" % i,
         "capabilities": ["agent-browser", "없는-기능"], "sources": [{"title": "출처 %d" % i, "url": url or "https://news.example/%d" % i}]}
    c.update(kw)
    return c


class RunBase(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="cb-scout-run-"))
        self.state = os.path.join(self.root, "state")
        self.fake = os.path.join(self.root, "fake")
        self.specs = os.path.join(self.root, "specs")
        os.makedirs(self.state)
        os.makedirs(self.fake)
        for name, title in (("agent-browser", "에이전트가 턴 도중에 내장 브라우저를 호출한다"), ("mail-reply-review", "메일 답장 검토")):
            os.makedirs(os.path.join(self.specs, name))
            with open(os.path.join(self.specs, name, "spec.md"), "w") as f:
                f.write("# %s\n\n## Purpose\n…\n" % title)
        for n, src in (("claude", FAKE_CLAUDE), ("gemini", FAKE_GEMINI), ("codex", FAKE_CODEX), ("transcribe", FAKE_TRANSCRIBE)):
            with open(os.path.join(self.fake, n + ".py"), "w") as f:
                f.write(textwrap.dedent(src))
        self.scn = os.path.join(self.fake, "scenario.json")
        self.scenario({"daily": {"candidates": [], "seenAgain": []}, "deepen": {"report": REPORT, "meta": {}}})

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def scenario(self, d):
        with open(self.scn, "w") as f:
            json.dump(d, f, ensure_ascii=False)

    def run_py(self, *args, now, extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SCOUT_", "CHANGEBOARD_"))}
        py = sys.executable
        env.update({"CHANGEBOARD_STATE_DIR": self.state, "CHANGEBOARD_CONFIG_DIR": os.path.join(self.root, "config"), "CHANGEBOARD_NO_KICK": "1",
                    "SCOUT_NOW": str(now), "SCOUT_SPECS": self.specs, "SCOUT_ARCH": "0",   # (v1.16) 아키텍처 점검은 test_arch.py 에서
                    "SCOUT_CLAUDE_CMD": "%s %s %s" % (py, os.path.join(self.fake, "claude.py"), self.scn),
                    "SCOUT_GEMINI_CMD": "%s %s %s" % (py, os.path.join(self.fake, "gemini.py"), self.scn),
                    "SCOUT_CODEX_CMD": "%s %s %s" % (py, os.path.join(self.fake, "codex.py"), self.scn),
                    "SCOUT_TRANSCRIBE_CMD": "%s %s %s" % (py, os.path.join(self.fake, "transcribe.py"), self.scn),
                    "ANTHROPIC_API_KEY": "sk-test-should-not-pass", "CLAUDE_CODE_MESSAGING_TOKEN": "nope"})
        env.update(extra or {})
        r = subprocess.run([py, RUN] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
        self.out, self.err = r.stdout, r.stderr
        return r.returncode

    def data(self):
        with open(os.path.join(self.state, "scout.json")) as f:
            return json.load(f)

    def calls(self, name):
        p = os.path.join(self.fake, name + "-calls.jsonl")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [json.loads(x) for x in f if x.strip()]

    def inbox(self):
        p = os.path.join(self.state, "inbox.jsonl")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [json.loads(x) for x in f if x.strip()]

    def seed(self, items=(), seen=()):
        d = {"version": 1, "items": {}, "seen": list(seen), "runs": [], "gemini": {}}
        for it in items:
            d["items"][it["id"]] = it
        with open(os.path.join(self.state, "scout.json"), "w") as f:
            json.dump(d, f, ensure_ascii=False)


class DailyTest(RunBase):
    def test_tick_at_five_runs_daily_once(self):
        self.seed(seen=[{"id": "R-1201-01", "title": "옛것", "urls": ["https://news.example/6"], "repos": [], "digest": "", "state": "item"}])
        cs = [cand(i) for i in range(1, 6)] + [cand(6), cand(7, sources=[]), cand(8, kind="weird")]
        cs[4]["dupOf"] = None
        self.scenario({"daily": {"candidates": [cand(9)] + cs, "seenAgain": [{"ledger": "R-1201-01", "note": "같은 발표의 다른 글"}],
                                 "notes": "메모"}, "deepen": {"report": REPORT}})
        self.assertEqual(self.run_py("tick", now=at(5, 0)), 0, self.err)
        d = self.data()
        ids = sorted(d["items"])
        self.assertEqual(ids, ["R-1209-01", "R-1209-02", "R-1209-03", "R-1209-04", "R-1209-05"])   # 하루 5개
        it = d["items"]["R-1209-01"]
        self.assertEqual((it["status"], it["kind"], it["capabilities"]), ("새로", "product", ["agent-browser"]))   # 모르는 기능 이름은 뺌
        self.assertTrue(it["log"][0].startswith("찾음 · 2026-12-09 05:00 · 조사 에이전트("))
        states = [e["state"] for e in d["seen"]]
        self.assertEqual(states.count("item"), 6)          # 장부: 옛것 1 + 새 5
        self.assertIn("dup", states)                       # 모델이 같은 것으로 본 것(seenAgain)
        [run] = d["runs"]
        self.assertEqual((run["mode"], run["status"]), ("daily", "끝"))
        self.assertIn("새 5", run["note"])
        self.assertIn("뺌 3", run["note"])                 # 출처 없음 · 모르는 갈래 · 5개 넘음
        self.assertIn("같은 주소 1", run["note"])          # 장부와 주소가 글자 그대로 같은 후보 6
        [line] = self.inbox()
        self.assertEqual((line["kind"], line["key"], line["status"]), ("scout", "daily", "끝"))
        self.assertEqual(line["items"], ids)
        # 헤드리스 Claude: 좁은 도구 · Sonnet · 비밀값 없는 환경
        [call] = self.calls("claude")
        a = call["args"]
        for x in ("-p", "--restricted", "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(x, a)
        self.assertEqual(a[a.index("--model") + 1], "sonnet")
        self.assertEqual(a[a.index("--tools") + 1], "WebSearch,WebFetch,Write")
        self.assertEqual(a[a.index("--permission-mode") + 1], "dontAsk")
        self.assertNotIn("Bash", " ".join(a))
        self.assertTrue(call["cwd"].startswith(os.path.join(self.state, "scout-runs")))
        self.assertFalse([k for k in call["env"] if k.startswith(("ANTHROPIC", "CLAUDE", "SCOUT", "CHANGEBOARD"))], call["env"])
        self.assertIn("R-1201-01", call["prompt"])          # 장부가 프롬프트에
        self.assertIn("agent-browser — 에이전트가 턴 도중에", call["prompt"])
        self.assertEqual(self.calls("gemini"), [])          # 신제품 · 뉴스 날이 아니어도 재작업 해법 날만 Gemini
        # 같은 날 다시: 하루 조사는 한 번
        self.assertEqual(self.run_py("tick", now=at(5, 30)), 0)
        self.assertEqual(len(self.calls("claude")), 1)
        self.assertIn("할 일 없음", self.out)

    def test_tick_outside_five_and_same_address_skipped(self):
        self.assertEqual(self.run_py("tick", now=at(9, 0)), 0)
        self.assertEqual(self.calls("claude"), [])
        self.seed(seen=[{"id": "R-1201-01", "title": "옛것", "urls": ["https://news.example/1"], "repos": [], "digest": "", "state": "dropped",
                         "reason": "가치가 낮음"}])
        self.scenario({"daily": {"candidates": [cand(1, url="https://www.news.example/1/?utm_source=x"), cand(2)]}, "deepen": {}})
        self.assertEqual(self.run_py("daily", "--focus", "market", now=at(9, 0)), 0, self.err)
        d = self.data()
        self.assertEqual([it["title"] for it in d["items"].values()], ["후보 2"])
        self.assertEqual(d["seen"][-2]["state"], "skipped")
        self.assertIn("같은 주소 1", d["runs"][-1]["note"])
        self.assertIn("버림 — 가치가 낮음", self.calls("claude")[0]["prompt"])

    def test_no_queue_prints_candidates_only(self):
        out = os.path.join(self.root, "c.json")
        self.scenario({"daily": {"candidates": [cand(1), cand(2, kind="tech")]}, "deepen": {}})
        self.assertEqual(self.run_py("daily", "--focus", "market", "--only", "--max", "3", "--no-gemini", "--no-queue", "--out", out, now=at(9)), 0)
        with open(out) as f:
            j = json.load(f)
        self.assertEqual([c["title"] for c in j["candidates"]], ["후보 1"])      # --only: 그 갈래만
        self.assertEqual(j["dropped"][0]["why"], "모르는 갈래(tech)")
        self.assertFalse(os.path.exists(os.path.join(self.state, "scout.json")))
        self.assertEqual(self.inbox(), [])
        self.assertIn("오늘은 **신제품 · 뉴스**", self.calls("claude")[0]["prompt"])

    def test_claude_failure_is_recorded(self):
        self.scenario({"claudeFail": True})
        self.assertEqual(self.run_py("daily", "--focus", "tech", now=at(5)), 1)
        d = self.data()
        self.assertEqual(d["items"], {})
        self.assertEqual(d["runs"][-1]["status"], "실패")
        self.assertIn("usage limit", d["runs"][-1]["note"])
        self.assertEqual(self.inbox()[-1]["status"], "실패")

    def test_candidates_from_answer_when_file_missing(self):
        self.scenario({"daily": {"candidates": [cand(1)]}, "write": False, "deepen": {}})
        self.assertEqual(self.run_py("daily", "--focus", "uiux", now=at(5)), 0, self.err)
        self.assertEqual(len(self.data()["items"]), 1)


class GeminiTest(RunBase):
    def rework_inputs(self):
        with open(os.path.join(self.state, "snapshot.json"), "w") as f:
            json.dump({"changes": [{"key": "notes/mail-reply", "title": "메일 답장 검토", "stage": "구현 중", "rejections": {"spec": {}}},
                                   {"key": "notes/quiet", "title": "조용한 것", "stage": "구현 중"}]}, f, ensure_ascii=False)
        with open(os.path.join(self.state, "events.json"), "w") as f:
            json.dump({"processed": {"a": {"kind": "feedback", "key": "notes/mail-reply"}, "b": {"kind": "feedback", "key": "notes/mail-reply"},
                                     "c": {"kind": "accept", "key": "notes/mail-reply"}, "d": {"kind": "accept", "key": "notes/mail-reply"}}}, f)

    def test_rework_day_uses_gemini_once_per_day(self):
        self.rework_inputs()
        self.scenario({"daily": {"candidates": [cand(1, kind="rework")]}, "deepen": {"report": REPORT}})
        self.assertEqual(self.run_py("daily", "--focus", "rework", now=at(5)), 0, self.err)
        [g] = self.calls("gemini")
        q = g["args"][g["args"].index("--question") + 1]
        self.assertIn("메일 답장 검토", q)
        self.assertIn("피드백 2 · 거절 1 · 다시 검수 1", q)
        prompt = self.calls("claude")[0]["prompt"]
        self.assertIn("제품 A 는 미리 보기로 푼다", prompt)
        self.assertIn("메일 답장 검토(notes/mail-reply) — 피드백 2 · 거절 1 · 다시 검수 1", prompt)
        self.assertNotIn("조용한 것", prompt)
        d = self.data()
        self.assertEqual((d["gemini"]["day"], d["gemini"]["used"]), ("2026-12-09", 1))
        self.assertIn("Gemini Deep Research 씀", d["runs"][-1]["note"])
        # 같은 날 재작업 해법 항목의 추가 조사 — 한도를 썼으니 Gemini 없이
        d["items"]["R-1209-01"]["status"] = "추가 조사 중"
        with open(os.path.join(self.state, "scout.json"), "w") as f:
            json.dump(d, f, ensure_ascii=False)
        self.assertEqual(self.run_py("deepen", now=at(11)), 0, self.err)
        self.assertEqual(len(self.calls("gemini")), 1)
        self.assertIn("Gemini 안 씀(오늘 한도(1건)를 씀)", self.data()["items"]["R-1209-01"]["log"][-1])
        # 다음 날은 다시 한 건
        self.assertEqual(self.run_py("daily", "--focus", "rework", now=at(5, day=10)), 0)
        self.assertEqual(len(self.calls("gemini")), 2)

    def test_v113_stats_rounds_are_the_rework_signal(self):
        """v1.13 뒤: 스냅숏 stats(보드에서 빠진 것도)의 재작업 회차 · 유형을 쓴다(받은 사건 기록으로 대신하지 않음)."""
        self.rework_inputs()
        with open(os.path.join(self.state, "snapshot.json"), "w") as f:
            json.dump({"changes": [], "stats": [
                {"key": "notes/old-export", "title": "PDF 내보내기", "type": "기능 추가", "stage": "종료",
                 "rounds": [{"at": "2026-11-20T10:00:00+09:00", "kind": "검수 중", "by": ["민서"]},
                            {"at": "2026-11-25T10:00:00+09:00", "kind": "Accept 뒤", "by": ["하윤"]},
                            {"at": "2026-11-28T10:00:00+09:00", "kind": "검수 중", "by": []}]},
                {"key": "notes/calm", "title": "조용한 것", "type": "개선", "rounds": []},
                {"key": "notes/once", "title": "한 번 고침", "type": "결함 수정", "rounds": [{"at": "2026-12-01T10:00:00+09:00", "kind": "후속 change", "by": ["채팅"]}]}]},
                f, ensure_ascii=False)
        self.scenario({"daily": {"candidates": []}, "deepen": {}})
        self.assertEqual(self.run_py("daily", "--focus", "rework", now=at(5)), 0, self.err)
        q = self.calls("gemini")[0]["args"]
        q = q[q.index("--question") + 1]
        self.assertIn("「PDF 내보내기」", q)
        self.assertIn("재작업 3(검수 중 2 · Accept 뒤 1)", q)
        prompt = self.calls("claude")[0]["prompt"]
        self.assertIn("PDF 내보내기(notes/old-export · 기능 추가) — 재작업 3(검수 중 2 · Accept 뒤 1)", prompt)
        self.assertIn("한 번 고침(notes/once · 결함 수정) — 재작업 1(후속 change 1)", prompt)
        self.assertNotIn("조용한 것", prompt)
        self.assertNotIn("notes/mail-reply", prompt)        # 옛 대신 신호(받은 사건 기록)는 쓰지 않음

    def test_quota_message_skips_the_day(self):
        self.scenario({"daily": {"candidates": [cand(1, kind="rework")]}, "deepen": {"report": REPORT},
                       "gemini": {"status": "quota", "note": "한도 글이 보임"}})
        self.assertEqual(self.run_py("daily", "--focus", "rework", now=at(5)), 0, self.err)
        d = self.data()
        self.assertEqual(d["gemini"]["used"], 1)
        self.assertIn("Gemini 한도 글 — 그날 건너뜀", d["runs"][-1]["note"])
        self.assertEqual(len(d["items"]), 1)                 # Claude 조사는 그대로

    def test_login_screen_is_a_failure_not_a_click(self):
        self.scenario({"daily": {"candidates": [cand(1, kind="rework")]}, "deepen": {"report": REPORT},
                       "gemini": {"status": "login", "note": "로그인 · 계정 선택 화면 — 아무것도 누르지 않음"}})
        self.assertEqual(self.run_py("daily", "--focus", "rework", now=at(5)), 0, self.err)
        d = self.data()
        self.assertEqual((d["gemini"]["used"], d["gemini"]["last"]["status"]), (0, "login"))
        self.assertIn("Gemini 로그인 화면 — 건너뜀", d["runs"][-1]["note"])
        self.assertNotIn("Gemini Deep Research 보고", self.calls("claude")[0]["prompt"])

    def test_no_gemini_flag(self):
        self.scenario({"daily": {"candidates": []}, "deepen": {}})
        self.run_py("daily", "--focus", "rework", "--no-gemini", now=at(5))
        self.assertEqual(self.calls("gemini"), [])


class HardTest(RunBase):
    """(v1.15) 해결되지 않은 난제(같은 이슈 묶음) — 그날 Deep Research 는 난제가 먼저 · 질문 틀 · 항목에 뿌리 key · 같은 묶음은 새 재작업 전엔 다시 안 함."""

    def hard_inputs(self, extra_member=False):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "collector"))
        from changeboard import issues, people
        T = at(5)

        def e(key, days, stage="종료", follows=None, rounds=(), title=None):
            c = T - days * 86400
            iso_ = lambda x: dt.datetime.fromtimestamp(x, KST).isoformat()   # noqa: E731
            return {"key": key, "title": title or key, "stage": stage, "type": "결함 수정", "requester": "민서", "createdAt": iso_(c),
                    "firstResultAt": iso_(c + 3600), "endedAt": iso_(c + 7200) if stage == "종료" else None, "follows": follows,
                    "rounds": [{"at": iso_(c + 5000), "kind": k, "by": []} for k in rounds], "acts": [], "approvals": [], "rejects": []}
        es = [e("notes/paste", 20, title="표 붙여 넣기 멈춤", rounds=("검수 중",)), e("notes/paste-2", 5, stage="구현 중", title="붙여 넣기 또 멈춤"),
              e("notes/calm", 3, rounds=("검수 중", "검수 중", "Accept 뒤"), title="혼자인 것")]
        if extra_member:
            es.append(e("notes/paste-3", 1, stage="구현 중", title="세 번째 멈춤"))
        led = {"notes/paste-2": issues.entry("notes/paste", "same-problem", "고친 뒤에도 큰 표에서 다시 멈춤", "모델", "", "judge")}
        if extra_member:
            led["notes/paste-3"] = issues.entry("notes/paste-2", "same-request", "또 요청", "모델", "", "judge")
        stats = people.all_entries({"changes": {x["key"]: x for x in es}}, follows=led)
        with open(os.path.join(self.state, "snapshot.json"), "w") as f:
            json.dump({"changes": [], "stats": stats}, f, ensure_ascii=False)
        with open(os.path.join(self.state, "inbox.jsonl"), "w") as f:
            f.write(json.dumps({"at": "2026-12-08T10:00:00+09:00", "kind": "feedback", "key": "notes/paste-2", "text": "여전히 멈춰요 — 500줄 표"},
                               ensure_ascii=False) + "\n")
        repos = os.path.join(self.root, "repos.json")
        with open(repos, "w") as f:
            json.dump({"repos": []}, f)
        return {"CHANGEBOARD_REPOS": repos}

    def test_hard_comes_first_on_any_focus_and_becomes_an_item(self):
        env = self.hard_inputs()
        self.scenario({"daily": {"candidates": [cand(1)]}, "deepen": {"report": REPORT}})
        self.assertEqual(self.run_py("daily", "--focus", "uiux", now=at(5), extra=env), 0, self.err)
        [g] = self.calls("gemini")
        q = g["args"][g["args"].index("--question") + 1]
        for x in ("「해결되지 않은 난제」", "처음 요청: 「표 붙여 넣기 멈춤」(notes/paste", "같은 이슈로 다시 온 change 1개 · 묶음 재작업 2회",
                  "끝나지 않은 change 있음 / 끝난 뒤 30일 안에 다시 옴 / 묶음 재작업 2회", "「붙여 넣기 또 멈춤」(같은 문제 다시 — 고친 뒤에도 큰 표에서 다시 멈춤)", "받은 피드백: 여전히 멈춰요 — 500줄 표",
                  "다른 제품 · 오픈소스 · 연구는 어떻게 푸는가"):
            self.assertIn(x, q)
        prompt = self.calls("claude")[0]["prompt"]
        self.assertIn("## 오늘의 난제(같은 이슈가 되풀이된 묶음 — notes/paste)", prompt)
        self.assertIn("Gemini Deep Research 보고(난제", prompt)
        # 재작업 입력은 뿌리 기준 — 뒤에 온 change 는 따로 없고 뿌리에 모임
        self.assertIn("표 붙여 넣기 멈춤(notes/paste · 결함 수정) — 재작업 2(검수 중 1 · 후속 change 1) · 같은 이슈로 다시 옴 1", prompt)
        self.assertNotIn("붙여 넣기 또 멈춤(notes/paste-2", prompt)
        d = self.data()
        hard = [it for it in d["items"].values() if it.get("issue")]
        self.assertEqual(len(hard), 1)
        it = hard[0]
        self.assertEqual((it["issue"], it["kind"], it["status"]), ("notes/paste", "rework", "보고 있음"))
        self.assertIn("제품 A 는 미리 보기로 푼다", it["report"])
        self.assertEqual(it["sources"][-1]["url"], "https://a.example/doc")
        self.assertIn("Gemini Deep Research(난제)", it["log"][-1])
        self.assertEqual(len(d["items"]), 2)                         # 후보 1 + 난제 1(하루 5개와 따로)
        L = d["issues"]["notes/paste"]
        self.assertEqual((L["rework"], L["gemini"], L["item"], L["day"]), (2, "done", it["id"], "2026-12-09"))
        self.assertIn("난제 notes/paste → " + it["id"], d["runs"][-1]["note"])

    def test_hard_beats_the_rework_focus_and_is_not_redone_without_new_rework(self):
        env = self.hard_inputs()
        self.scenario({"daily": {"candidates": []}, "deepen": {}})
        self.assertEqual(self.run_py("daily", "--focus", "rework", now=at(5), extra=env), 0, self.err)
        [g] = self.calls("gemini")
        self.assertIn("난제", g["args"][g["args"].index("--question") + 1])     # 재작업 해법 질문이 아니라 난제 질문 하나
        # 다음 날 — 같은 묶음 · 재작업 그대로 → 난제 Deep Research 없음(갈래가 재작업 해법이면 그 질문으로)
        self.assertEqual(self.run_py("daily", "--focus", "uiux", now=at(5, day=10), extra=env), 0, self.err)
        self.assertEqual(len(self.calls("gemini")), 1)
        self.assertNotIn("오늘의 난제", self.calls("claude")[-1]["prompt"])
        # 그다음 날 — 같은 이슈가 또 옴(묶음 재작업 3) → 다시 하고 새 항목(앞 항목은 보고가 있음)
        env = self.hard_inputs(extra_member=True)
        self.assertEqual(self.run_py("daily", "--focus", "uiux", now=at(5, day=11), extra=env), 0, self.err)
        self.assertEqual(len(self.calls("gemini")), 2)
        d = self.data()
        self.assertEqual(sorted(it["issue"] for it in d["items"].values() if it.get("issue")), ["notes/paste", "notes/paste"])
        self.assertEqual((d["issues"]["notes/paste"]["rework"], len(d["issues"]["notes/paste"]["items"])), (3, 2))

    def test_model_hard_item_then_gemini_retry_reuses_it(self):
        env = self.hard_inputs()
        hard = {"title": "큰 표 붙여 넣기 — 나눠 그리기", "summary": "다른 편집기는 큰 표를 나눠 그린다.", "value": "fix", "why": "멈춤이 되풀이됨",
                "capabilities": ["agent-browser"], "sources": [{"title": "편집기 글", "url": "https://editor.example/paste"}]}
        self.scenario({"daily": {"candidates": [], "hard": hard}, "deepen": {}, "gemini": {"status": "login", "note": "로그인 화면"}})
        self.assertEqual(self.run_py("daily", "--focus", "uiux", now=at(5), extra=env), 0, self.err)
        d = self.data()
        [it] = [x for x in d["items"].values() if x.get("issue")]
        self.assertEqual((it["title"], it["status"], it["report"]), ("큰 표 붙여 넣기 — 나눠 그리기", "새로", ""))
        self.assertEqual(d["issues"]["notes/paste"]["gemini"], "login")
        # 다음 날 Gemini 가 되면 같은 묶음을 다시 하고, 보고 없는 그 항목에 붙인다(새 항목을 만들지 않음)
        self.scenario({"daily": {"candidates": []}, "deepen": {}})
        self.assertEqual(self.run_py("daily", "--focus", "uiux", now=at(5, day=10), extra=env), 0, self.err)
        d = self.data()
        [it2] = [x for x in d["items"].values() if x.get("issue")]
        self.assertEqual((it2["id"], it2["status"]), (it["id"], "보고 있음"))
        self.assertIn("제품 A 는 미리 보기로 푼다", it2["report"])
        self.assertEqual(d["issues"]["notes/paste"]["gemini"], "done")
        # 같은 날 다시 돌려도(로그인 실패한 날) 한 번만
        self.assertEqual(len(self.calls("gemini")), 2)

    def test_no_hard_problem_keeps_the_old_rework_day(self):
        self.scenario({"daily": {"candidates": []}, "deepen": {}})
        self.assertEqual(self.run_py("daily", "--focus", "uiux", now=at(5)), 0, self.err)
        self.assertEqual(self.calls("gemini"), [])
        self.assertNotIn("오늘의 난제", self.calls("claude")[0]["prompt"])


class DeepenTest(RunBase):
    def item(self, num="R-1208-01", kind="product", status="추가 조사 중", **kw):
        it = {"id": num, "at": "2026-12-08T05:00:00+09:00", "kind": kind, "title": "에이전트 브라우저 탭", "summary": "요약", "value": "improve",
              "why": "까닭", "capabilities": ["agent-browser"], "sources": [{"title": "발표", "url": "https://example.com/tabs"}],
              "status": status, "report": "", "reportAt": None, "change": [], "log": [],
              "deepen": {"at": "2026-12-09T08:00:00+09:00", "by": "하윤", "note": "가격도"}}
        it.update(kw)
        return it

    def test_report_is_written_polished_and_shown(self):
        self.seed([self.item(), self.item("R-1208-02", status="새로")])
        self.scenario({"deepen": {"report": REPORT, "meta": {"sources": [{"title": "문서", "url": "https://docs.example/tabs"}]}}})
        self.assertEqual(self.run_py("tick", now=at(9)), 0, self.err)
        it = self.data()["items"]["R-1208-01"]
        self.assertEqual(it["status"], "보고 있음")
        self.assertIn("탭을 여럿 쓰는 브라우저 에이전트를 해요.", it["report"])     # codex 로 다듬음
        self.assertEqual(it["reportAt"], "2026-12-09T09:00:00+09:00")
        self.assertEqual([s["url"] for s in it["sources"]], ["https://example.com/tabs", "https://docs.example/tabs"])
        self.assertEqual(it["log"][-1], "보고 · 2026-12-09 09:00 · 조사 에이전트 · codex 로 다듬음")
        self.assertEqual(self.data()["items"]["R-1208-02"]["status"], "새로")     # 추가 조사가 아닌 것은 그대로
        [c] = self.calls("claude")
        self.assertIn("사람이 더 알고 싶은 것: 가격도", c["prompt"])
        for sec in ("우리 제품 라인업과의 관계", "추가 개발 없이 데모로 보일 수 있는가", "개발이 필요하면 무엇을"):
            self.assertIn(sec, c["prompt"])
        [cx] = self.calls("codex")
        self.assertEqual(cx["args"][cx["args"].index("-m") + 1], "gpt-6-astra")
        self.assertIn("read-only", cx["args"])
        line = self.inbox()[-1]
        self.assertEqual((line["kind"], line["key"], line["status"]), ("scout", "R-1208-01", "보고 있음"))

    def test_polish_that_drops_a_link_is_ignored_and_missing_report_fails(self):
        self.seed([self.item()])
        with open(os.path.join(self.fake, "codex.py"), "w") as f:
            f.write("import sys\na = sys.argv[2:]\nopen(a[a.index('-o') + 1], 'w').write('짧음')\n")
        self.assertEqual(self.run_py("deepen", now=at(9)), 0, self.err)
        it = self.data()["items"]["R-1208-01"]
        self.assertIn("탭을 여럿 쓰는 브라우저 에이전트를 한다.", it["report"])
        self.assertIn("다듬기 버림", it["log"][-1])
        self.seed([self.item()])
        self.scenario({"deepen": {"report": ""}})
        self.assertEqual(self.run_py("deepen", now=at(10)), 1)
        it = self.data()["items"]["R-1208-01"]
        self.assertEqual(it["status"], "추가 조사 중")
        self.assertTrue(it["log"][-1].startswith("보고 못 씀 · 2026-12-09 10:00"))

    def test_dropped_while_running_keeps_drop(self):
        """모델이 도는 동안 사람이 버렸으면 보고만 붙고 상태는 버림 그대로."""
        self.seed([self.item(status="버림")])
        self.assertEqual(self.run_py("deepen", "--id", "R-1208-01", now=at(9)), 0, self.err)
        it = self.data()["items"]["R-1208-01"]
        self.assertEqual(it["status"], "버림")
        self.assertTrue(it["report"])


class NowTest(RunBase):
    def test_audio_input_is_transcribed_reported_and_dedup_checked(self):
        audio = os.path.join(self.root, "회의 녹음.m4a")
        with open(audio, "wb") as f:
            f.write(b"\0" * 10)
        self.seed(seen=[{"id": "R-1205-03", "title": "블로그 예제", "urls": [], "repos": [], "digest": "", "state": "item"}])
        meta = {"title": "블로그 작업 자동화 예제", "summary": "입력 요약 1\n2\n3", "value": "feature", "why": "라인업 데모",
                "capabilities": ["agent-browser"], "sources": [{"title": "참고", "url": "https://ref.example/a"}],
                "dupOf": "R-1205-03", "dupNote": "같은 블로그 예제 아이디어"}
        self.scenario({"deepen": {"report": REPORT, "meta": meta}})
        self.assertEqual(self.run_py("--now", "--input", audio, "--note", "이런 내용이면 블로그 데모로", now=at(14)), 0, self.err)
        res = json.loads(self.out.strip().splitlines()[-1])
        self.assertEqual((res["id"], res["status"]), ("R-1209-01", "보고 있음"))
        it = self.data()["items"]["R-1209-01"]
        self.assertEqual((it["kind"], it["status"], it["title"], it["value"]), ("request", "보고 있음", "블로그 작업 자동화 예제", "feature"))
        self.assertEqual(it["input"]["path"], audio)
        self.assertEqual(it["sources"][0]["title"], "입력 파일 · 회의 녹음.m4a(%s)" % audio)
        self.assertEqual(it["sources"][1]["url"], "https://ref.example/a")
        self.assertEqual(it["dup"]["of"], "R-1205-03")
        self.assertIn("장부에 같은 것 · R-1205-03 — 같은 블로그 예제 아이디어", it["log"])
        self.assertEqual(it["log"][0], "조사 요청 · 2026-12-09 14:00 · 채팅 · 입력 회의 녹음.m4a")
        [tr] = self.calls("transcribe")
        self.assertEqual(tr["args"][0], audio)
        prompt = self.calls("claude")[0]["prompt"]
        self.assertIn("회의 받아쓰기 — 우리 제품으로 블로그 예제를 바로 만들 수 있다", prompt)
        self.assertIn("이런 내용이면 블로그 데모로", prompt)
        self.assertIn("곧장 조사 — 이 내용이 조사 대상", prompt)
        # 장부: 이 항목 줄이 모델이 채운 출처로 바뀜
        led = [e for e in self.data()["seen"] if e["id"] == "R-1209-01"][0]
        self.assertIn("https://ref.example/a", led["urls"])
        self.assertEqual(self.inbox()[-1]["key"], "R-1209-01")

    def test_text_document_and_missing_file(self):
        doc = os.path.join(self.root, "memo.md")
        with open(doc, "w") as f:
            f.write("# 메모\n\n경쟁 제품 X 가 이런 기능을 냈다.")
        self.assertEqual(self.run_py("--now", "--input", doc, now=at(14)), 0, self.err)
        self.assertIn("경쟁 제품 X 가 이런 기능을 냈다.", self.calls("claude")[0]["prompt"])
        self.assertEqual(self.calls("transcribe"), [])
        self.assertEqual(self.run_py("--now", "--input", os.path.join(self.root, "없음.m4a"), now=at(14)), 2)

    def test_url_input_is_left_to_web_fetch(self):
        self.assertEqual(self.run_py("--now", "--input", "https://example.com/launch", now=at(14)), 0, self.err)
        it = self.data()["items"]["R-1209-01"]
        self.assertEqual(it["sources"][0], {"title": "입력 링크", "url": "https://example.com/launch", "kind": "link"})
        self.assertIn("입력 링크 https://example.com/launch", self.calls("claude")[0]["prompt"])


    def test_dashboard_request_attachments(self):
        """대시보드 조사 요청(scout-request)이 만든 항목 — 음성 첨부는 받아쓰고, 웹 링크는 모델이 가져온다."""
        it = {"id": "R-1209-02", "at": "2026-12-09T13:00:00+09:00", "kind": "request", "title": "이 회의 보고 조사", "summary": "이 회의 보고 조사",
              "sources": [{"title": "회의.m4a", "url": "https://drive.google.com/file/d/A1/view", "kind": "audio", "mime": "audio/mp4"},
                          {"title": "참고 글", "url": "https://example.com/post", "kind": "link"},
                          {"title": "표.xlsx", "url": "https://drive.google.com/file/d/X9/view", "kind": "file"}],
              "status": "추가 조사 중", "report": "", "reportAt": None, "change": [], "log": [],
              "request": {"text": "이 회의 보고 조사", "by": "하윤", "at": "2026-12-09T13:00:00+09:00", "via": "대시보드"}}
        self.seed([it])
        self.scenario({"deepen": {"report": REPORT, "meta": {"title": "회의에서 나온 블로그 예제", "summary": "요약", "value": "feature"}}})
        self.assertEqual(self.run_py("tick", now=at(13, 2)), 0, self.err)
        [tr] = self.calls("transcribe")
        self.assertEqual(tr["args"][0], "https://drive.google.com/file/d/A1/view")
        got = self.data()["items"]["R-1209-02"]
        self.assertEqual((got["status"], got["title"], got["kind"]), ("보고 있음", "회의에서 나온 블로그 예제", "request"))
        self.assertEqual([s["title"] for s in got["sources"]], ["회의.m4a", "참고 글", "표.xlsx"])     # 사람이 준 첨부는 그대로
        prompt = self.calls("claude")[0]["prompt"]
        self.assertIn("회의 받아쓰기", prompt)
        self.assertIn("참고 글 https://example.com/post", prompt)


class CadenceTest(RunBase):
    """(2026-12-20 · V-1220-04) 밀린 조사(「조사」 칸의 열린 것 — 아키텍처 빼고)가 daily.backlogMax 이상이면 하루 조사는 주 1회."""
    def backlog(self, n, runs=(), extra=(), failed=()):
        """열린 조사 n개(새로) + 세지 않는 것(아키텍처 열린 것 · 버림 · change 만듦) + 지난 하루 조사 회차(날짜 — failed 에 든 날은 실패)."""
        items = [{"id": "R-1201-%02d" % i, "at": "2026-12-01T05:00:00+09:00", "kind": "product", "title": "밀린 %d" % i, "summary": "요약",
                  "sources": [], "status": "새로", "report": "", "change": [], "log": []} for i in range(1, n + 1)]
        items += [{"id": "R-1202-%02d" % i, "at": "2026-12-02T05:00:00+09:00", "kind": k, "title": "세지 않음 %d" % i, "status": s, "log": []}
                  for i, (k, s) in enumerate((("arch", "새로"), ("arch", "보고 있음"), ("tech", "버림"), ("uiux", "change 만듦")), 1)]
        self.seed(list(items) + list(extra))
        d = self.data()
        d["runs"] = [{"at": "%sT05:00:03+09:00" % day, "mode": "daily", "focus": "tech", "status": "실패" if day in failed else "끝", "items": [],
                      "note": ""} for day in runs]
        with open(os.path.join(self.state, "scout.json"), "w") as f:
            json.dump(d, f, ensure_ascii=False)

    def settings(self, **daily):
        os.makedirs(os.path.join(self.root, "config"), exist_ok=True)
        with open(os.path.join(self.root, "config", "scout.json"), "w") as f:
            json.dump({"gemini": {"authuser": 1}, "daily": daily}, f)

    def daily_calls(self):
        return [c for c in self.calls("claude") if "candidates.json" in c["prompt"]]

    def skip_lines(self):
        p = os.path.join(self.state, "collector.log")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return [ln for ln in f if "하루 조사 건너뜀" in ln]

    def test_below_threshold_runs_every_day(self):
        self.backlog(14, runs=["2026-12-07", "2026-12-08"])        # 기본 기준 15 — 아키텍처 · 닫힌 것은 세지 않음
        self.assertEqual(self.run_py("status", now=at(4, 0)), 0, self.err)
        self.assertIn("하루 조사: 매일 — 밀린 조사 14개, 기준 15개 아래 · 다음 2026-12-09(수) 05:00", self.out)
        self.assertIn("새로 14 · 아키텍처 2개는 세지 않음", self.out)
        self.assertEqual(self.run_py("tick", now=at(5, 0)), 0, self.err)     # 수요일
        self.assertEqual(len(self.daily_calls()), 1)
        self.assertEqual(self.data()["runs"][-1]["mode"], "daily")
        self.assertEqual(self.skip_lines(), [])

    def test_backlog_on_other_day_skips_with_one_log_line(self):
        deep = {"id": "R-1208-01", "at": "2026-12-08T05:00:00+09:00", "kind": "product", "title": "추가 조사 할 것", "summary": "요약",
                "value": "improve", "why": "까닭", "capabilities": ["agent-browser"], "sources": [{"title": "발표", "url": "https://example.com/tabs"}],
                "status": "추가 조사 중", "report": "", "reportAt": None, "change": [], "log": [],
                "deepen": {"at": "2026-12-09T04:00:00+09:00", "by": "하윤", "note": ""}}
        self.backlog(14, runs=["2026-12-07"], extra=[deep])          # 새로 14 + 추가 조사 중 1 = 15 · 월요일에 이미 돎
        self.assertEqual(self.run_py("tick", now=at(5, 0)), 0, self.err)     # 수요일 05시
        self.assertEqual(self.daily_calls(), [])                              # 하루 조사는 건너뜀
        self.assertEqual(len(self.calls("claude")), 1)                        # 추가 조사는 그대로(매 회차)
        self.assertEqual(self.data()["items"]["R-1208-01"]["status"], "보고 있음")
        [line] = self.skip_lines()
        self.assertIn("조사: 하루 조사 건너뜀 — 주 1회(월요일) — 밀린 조사 15개, 기준 15개 이상 · 다음 2026-12-14(월) 05:00", line)
        self.assertEqual([x for x in self.inbox() if x.get("key") == "daily"], [])   # inbox · watch 줄은 예전 그대로(건너뜀은 없음)
        self.assertEqual(self.data()["dailySkip"]["day"], "2026-12-09")
        self.assertEqual(self.run_py("tick", now=at(5, 30)), 0, self.err)    # 같은 05시대에 또 깨워도 로그는 한 줄
        self.assertEqual(len(self.skip_lines()), 1)
        self.assertEqual(self.daily_calls(), [])
        self.assertEqual(self.run_py("status", now=at(9, 0)), 0, self.err)
        self.assertIn("하루 조사: 주 1회(월요일) — 밀린 조사 15개, 기준 15개 이상 · 다음 2026-12-14(월) 05:00", self.out)
        self.assertIn("새로 14 · 보고 있음 1", self.out)
        self.assertIn("마지막으로 건너뛴 날: 2026-12-09(밀린 조사 15개)", self.out)

    def test_backlog_runs_on_weekly_day_and_catches_up(self):
        self.backlog(15, runs=["2026-12-07", "2026-12-08", "2026-12-09"])
        self.assertEqual(self.run_py("tick", now=at(5, 0, day=13)), 0, self.err)   # 일요일 — 건너뜀
        self.assertEqual(self.daily_calls(), [])
        self.assertEqual(self.run_py("tick", now=at(5, 0, day=14)), 0, self.err)   # 월요일 — 돎
        self.assertEqual(len(self.daily_calls()), 1)
        self.assertEqual(self.data()["runs"][-1]["at"][:10], "2026-12-14")
        self.assertEqual(self.run_py("tick", now=at(5, 0, day=15)), 0, self.err)   # 화요일 — 이번 주는 돌았음
        self.assertEqual(len(self.daily_calls()), 1)
        # 요일 · 기준은 설정으로 — 수요일 · 10개. 수요일 05시에 맥이 꺼져 있었으면 그 뒤 첫 05시 회차(금요일)에
        self.settings(backlogMax=10, weeklyDay="wed")
        self.backlog(12, runs=["2026-12-14"])
        self.assertEqual(self.run_py("tick", now=at(5, 0, day=15)), 0, self.err)   # 화요일 — 지난 수요일 뒤에 돎(14일)
        self.assertEqual(len(self.daily_calls()), 1)
        self.assertEqual(self.run_py("tick", now=at(5, 0, day=18)), 0, self.err)   # 금요일 — 16일(수)부터 돈 적 없음
        self.assertEqual(len(self.daily_calls()), 2)
        self.assertEqual(self.run_py("status", now=at(9, 0, day=18)), 0, self.err)
        self.assertIn("하루 조사: 주 1회(수요일) — 밀린 조사 12개, 기준 10개 이상 · 다음 2026-12-23(수) 05:00", self.out)
        # 정한 요일의 회차가 실패했으면(한도 등) 한 주를 기다리지 않고 다음 05시에 다시 — 같은 날은 다시 돌지 않음(예전 그대로)
        self.backlog(12, runs=["2026-12-16"], failed=["2026-12-16"])
        self.assertEqual(self.run_py("status", now=at(9, 0, day=16)), 0, self.err)
        self.assertIn("다음 2026-12-17(목) 05:00", self.out)
        self.assertEqual(self.run_py("tick", now=at(5, 0, day=17)), 0, self.err)
        self.assertEqual(len(self.daily_calls()), 3)

    def test_handled_backlog_returns_to_daily_and_zero_disables(self):
        self.backlog(20, runs=["2026-12-07"])
        self.assertEqual(self.run_py("tick", now=at(5, 0)), 0, self.err)     # 수요일 — 밀림
        self.assertEqual(self.daily_calls(), [])
        d = self.data()                                                       # 사람이 6개를 버림 → 14개
        for i in range(1, 7):
            d["items"]["R-1201-%02d" % i]["status"] = "버림"
        with open(os.path.join(self.state, "scout.json"), "w") as f:
            json.dump(d, f, ensure_ascii=False)
        self.assertEqual(self.run_py("tick", now=at(5, 0, day=10)), 0, self.err)   # 목요일 — 다시 매일
        self.assertEqual(len(self.daily_calls()), 1)
        self.settings(backlogMax=0)                                           # 줄이기 끔 — 밀려도 매일
        self.backlog(40, runs=["2026-12-07", "2026-12-08"])
        self.assertEqual(self.run_py("tick", now=at(5, 0)), 0, self.err)
        self.assertEqual(len(self.daily_calls()), 2)
        self.assertEqual(self.run_py("status", now=at(9, 0)), 0, self.err)
        self.assertIn("하루 조사: 매일(줄이기 꺼짐 — backlogMax 0) — 밀린 조사 40개 · 다음 2026-12-10(목) 05:00", self.out)

    def test_now_and_manual_daily_ignore_the_backlog(self):
        self.backlog(30, runs=["2026-12-07"])
        doc = os.path.join(self.root, "memo.md")
        with open(doc, "w") as f:
            f.write("# 메모\n\n경쟁 제품 X 가 이런 기능을 냈다.")
        self.assertEqual(self.run_py("--now", "--input", doc, now=at(5, 0)), 0, self.err)   # 곧장 조사는 늘 돎
        self.assertEqual(self.data()["items"]["R-1209-01"]["status"], "보고 있음")
        self.assertEqual(self.run_py("daily", "--focus", "tech", now=at(5, 10)), 0, self.err)   # 손으로 돌린 하루 조사도
        self.assertEqual(len(self.daily_calls()), 1)
        self.assertEqual(self.skip_lines(), [])


class MiscTest(RunBase):
    def test_busy_lock_and_plist(self):
        with filelock.held(os.path.join(self.state, "scout-run.lock")):
            self.assertEqual(self.run_py("tick", now=at(5)), 3)
            self.assertIn("앞 회차가 아직 도는 중", self.err)
        self.assertEqual(self.calls("claude"), [])
        r = subprocess.run([sys.executable, RUN, "plist"], env=dict(os.environ, CHANGEBOARD_STATE_DIR=self.state), stdout=subprocess.PIPE)
        p = plistlib.loads(r.stdout)
        self.assertTrue(p["Label"].startswith("local.changeboard.") and p["Label"].endswith(".scout"), p["Label"])
        self.assertEqual(p["StartCalendarInterval"], {"Minute": 0})
        self.assertEqual(p["ProgramArguments"][-2:], [RUN, "tick"])
        self.assertFalse(p["RunAtLoad"])


if __name__ == "__main__":
    unittest.main()
