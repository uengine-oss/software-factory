"""(v1.31) 작업자의 「물을 것」 → 승인 요청 · 안을 골라 답하기 · 답이 없으면 추천안으로 · 바꾸기.

임시 상태 폴더 · 가짜 시트로만 돈다. 보는 것: 보고 한 줄이 항목 하나(두 번 올리지 않음 · 손으로 올린 것과 잇기 · 옛 보고 올리기) · 고르기의 꼴과 역할 ·
마감 경계 · 같은 회차의 사람 답이 이김 · 시트를 못 읽은 회차 · 꺼졌다 켜져도 한 번 · 대상이 아닌 종류는 결코 자동으로 답하지 않음 · 바꾸기 → 피드백.
"""
import itertools
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

import helpers as H
from changeboard import config, events, localevents, progress, progress_event as pe, questions, queues, roles, waits
from changeboard.core import iso
from changeboard.runner import run_once
from changeboard.sheet import TAB_ASKS, TAB_EVENTS, SheetSync
from test_queues import T0, Tool, tab
from test_requests import PEOPLE, ProcessorBase, ev

REPORT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "progress_report.py")
TWO = [{"q": "저장 자리", "options": [{"name": "회사 DB 안", "pros": "백업이 이미 됨", "cons": "표가 늘어남", "recommended": True},
                                  {"name": "새 DB", "pros": "섞이지 않음", "cons": "관리할 것이 늘어남"}]},
       {"q": "엑셀", "options": [{"name": "실시간 연결", "pros": "늘 같음", "cons": "느림"},
                               {"name": "가져오기만", "pros": "단순함", "cons": "다시 올려야 함", "recommended": True}]}]
OPTS = ["--option", "회사 DB 안 | 백업이 이미 됨 | 표가 늘어남", "--option", "새 DB | 섞이지 않음 | 관리할 것이 늘어남", "--recommend", "1"]


def asks():
    return queues.load(queues.ASKS)["items"]


class Base(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.t = Tool()
        self.gate = roles.Gate(PEOPLE, set())
        self.wt = os.path.join(self.root, "wt-p")
        self.folder = os.path.join(self.wt, "openspec/changes/p")
        os.makedirs(self.folder)
        with open(os.path.join(self.folder, "record.md"), "w", encoding="utf-8") as f:
            f.write("# 기록\n")
        self.changes = [{"key": "board/p", "name": "p", "stage": "구현 중", "where": {"worktree": self.wt, "branch": "feat/p"}}]

    def record(self):
        with open(os.path.join(self.folder, "record.md"), encoding="utf-8") as f:
            return f.read()

    def put(self, now=T0, **kw):
        """추천안이 있고 되돌릴 수 있는 물음 하나."""
        extra = dict({"choices": json.loads(json.dumps(TWO)), "reversible": True}, **kw.pop("extra", {}))
        with queues.locked():
            data = queues.load(queues.ASKS)
            item, _ = questions.post(data, kw.pop("title", "저장 구조 두 가지를 정해 주세요"), "왜 묻나: 구현이 갈림", kw.pop("change", "board/p"), questions.clean_choices(extra["choices"]) and extra, now=now, **kw)
            queues.save(queues.ASKS, data)
        return item["id"]

    def cycle(self, now, **kw):
        questions.cycle(self.changes, now, self.logs.append, **kw)
        questions.shown(queues.load(queues.ASKS))       # 시트에 실림


class ReportTest(Base):
    def setUp(self):
        super().setUp()
        self.pdir = os.path.join(config.STATE_DIR, "progress")
        os.makedirs(self.pdir)
        with open(os.path.join(self.pdir, pe.INDEX), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "worktrees": [{"path": self.wt, "changes": [{"key": "board/p", "file": "board__p.jsonl"}]}]}, f)

    def report(self, *args):
        env = dict(os.environ, CHANGEBOARD_STATE_DIR=config.STATE_DIR, CHANGEBOARD_CONFIG_DIR=config.CONFIG_DIR, CHANGEBOARD_NO_KICK="1")
        env.pop("CHANGEBOARD_PROGRESS_DIR", None)
        r = subprocess.run([sys.executable, REPORT] + list(args), cwd=self.wt, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")

    def events(self):
        return progress.read_events(os.path.join(self.pdir, "board__p.jsonl"))

    def test_question_becomes_an_ask_once(self):
        with open(os.path.join(self.folder, "design.md"), "w", encoding="utf-8") as f:
            f.write("# 설계\n\n## 14. 앞\n\n가\n\n## 15. 정할 것\n\n| 안 | 값 |\n\n```sh\n# 제목 아님\n```\n\n### 덧붙임\n\n나\n\n## 16. 뒤\n\n다\n")
        code, out, err = self.report("question", "저장 자리를 정해 주세요", "--why", "구현이 갈림", "--reversible", "--doc", "design.md#15", *OPTS)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("60분 뒤 추천안으로", out)
        [(num, a)] = asks().items()
        self.assertEqual((a["from"], a["change"], a["kind"], a["title"], a["body"], a["role"], a["origin"], a["reversible"]),
                         ("작업자", "board/p", "decide", "저장 자리를 정해 주세요", "왜 묻나: 구현이 갈림", "po", "question", True))
        self.assertEqual([o["recommended"] for o in a["choices"][0]["options"]], [True, False])
        self.assertEqual((a["doc"]["path"], a["doc"]["section"]), ("design.md", "15. 정할 것"))
        self.assertTrue(a["doc"]["text"].startswith("## 15. 정할 것") and a["doc"]["text"].endswith("나"), a["doc"]["text"])
        self.assertEqual((self.events()[0]["kind"], self.events()[0]["ask"]), ("question", num))
        # 같은 물음을 또 올려도 하나
        code, out, _ = self.report("question", "저장 자리를 정해 주세요", "--reversible", *OPTS)
        self.assertEqual((code, len(asks())), (0, 1))
        self.assertIn("이미 기다리는 같은 물음", out)
        self.assertEqual([e["ask"] for e in self.events()], [num, num])
        # 안이 다르면 조용히 덮지 않는다
        self.assertEqual(self.report("question", "저장 자리를 정해 주세요", "--option", "가", "--option", "나")[0], 2)
        self.assertEqual(len(self.events()), 2)

    def test_plain_question_and_link_to_hand_raised(self):
        code, out, _ = self.report("question", "이름을 무엇으로 할까요", "--why", "처음 쓰는 말")
        self.assertEqual(code, 0)
        self.assertIn("글로만 답할 수 있어요", out)
        self.t("ask", "new", "--title", "저장 구조", "--body", "b", "--kind", "decide", "--change", "board/p")
        self.assertEqual(self.report("question", "저장 구조 넷", "--ask", self.t.out[0])[0], 0)
        self.assertEqual(len(asks()), 2, "손으로 올린 것에 이으면 새로 만들지 않음")
        self.assertEqual(self.events()[-1]["ask"], self.t.out[0])
        self.assertEqual(self.report("question", "x", "--ask", "A-0101-99")[0], 2)

    def test_refusals_leave_nothing(self):
        choices = os.path.join(self.root, "c.json")
        for bad in ([{"q": "하나", "options": [{"name": "가"}]}], [{"q": "", "options": [{"name": "가"}, {"name": "나"}]}], {"q": 1}, [],
                    [{"q": "둘 추천", "options": [{"name": "가", "recommended": True}, {"name": "나", "recommended": True}]}],
                    [{"q": "비밀", "options": [{"name": "가", "pros": "someone@example.com"}, {"name": "나"}]}]):
            with open(choices, "w", encoding="utf-8") as f:
                json.dump(bad, f)
            self.assertEqual(self.report("question", "정해 주세요", "--choices", choices)[0], 2, bad)
        for args in (["--irreversible"] + OPTS, ["--touches", "money"] + OPTS, ["--kind", "deploy"] + OPTS, ["--doc", "../../../secret.md"],
                     ["--doc", "없음.md"], ["--recommend", "1"], ["--option", "가", "--option", "나", "--recommend", "3"]):
            self.assertEqual(self.report("question", "정해 주세요", *args)[0], 2, args)
        self.assertEqual((asks(), self.events()), ({}, []))
        self.assertEqual(self.report("plan", "계획", "--option", "가")[0], 2, "다른 갈래에는 물음 인자가 없다")

    def test_old_report_without_number_is_adopted_once(self):
        at = T0 - 7200
        last = {"at": iso(at), "kind": "question", "text": "설계안 15절의 넷을 정해 주세요", "why": None}
        self.changes[0]["progress"] = {"plan": {"now": None, "last": dict(last), "history": [dict(last)]}}
        for i in range(2):
            self.changes[0]["progress"]["plan"]["last"].pop("ask", None)
            self.cycle(T0 + i * 60)
        [(num, a)] = asks().items()
        self.assertEqual((a["title"], a["at"], a["answer"]), (last["text"], iso(at), "기다림"))
        self.assertEqual(self.changes[0]["progress"]["plan"]["last"]["ask"], num)
        self.cycle(T0 + 90000)
        self.assertEqual(asks()[num]["answer"], "기다림", "안 · 표시가 없는 물음은 자동으로 진행하지 않음")

    def test_old_report_followed_by_hand_raised_ask(self):
        self.t("ask", "new", "--title", "저장 구조 넷", "--body", "b", "--kind", "decide", "--change", "board/p")
        last = {"at": iso(T0 - 60), "kind": "question", "text": "넷을 정해 주세요", "why": None}
        self.changes[0]["progress"] = {"plan": {"last": last}}
        self.cycle(T0 + 60)
        self.assertEqual((len(asks()), last["ask"]), (1, self.t.out[0]))

    def test_progress_cell_carries_the_number(self):
        evs = [dict(pe.stamp(T0), tool="report", kind="plan", text="계획"), dict(pe.stamp(T0 + 9), tool="report", kind="question", text="물음", why="까닭 글", ask="A-1205-01")]
        q = progress.plan_summary(evs, evs, "구현 중", T0 + 60)
        lines = progress.plan_lines(q)
        self.assertEqual(lines[-2:], ["까닭 까닭 글", "물음 번호 A-1205-01"])


class PickTest(Base):
    def test_pick_each(self):
        num = self.put()
        rows = [ev("answer", num, "decision=choose\npicks=1"), ev("answer", num, "decision=choose\npicks=1,9"), ev("answer", num, "decision=choose\npicks=1,0"),
                ev("answer", num, "decision=choose\npicks=1,2", who="arch@example.invalid"), ev("answer", num, "decision=change\npicks=1,2"),
                ev("answer", num, "decision=choose\npicks=2,2\n새 DB 로 해요")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 결정 2개에 하나씩 골라야 함", "거절: 없는 안을 고름", "거절: 글로 답한다고 한 결정의 글이 없음", "거절: 역할 없음(po)",
                                                "거절: 자동으로 정한 것만 바꿀 수 있음", "고름 — 저장 구조 두 가지를 정해 주세요"])
        a = asks()[num]
        self.assertEqual((a["answer"], a["picks"], a["answeredBy"], a["via"], a["handled"]), ("고름", [2, 2], "PO · 하윤", "dashboard", "대기"))
        [line] = self.inbox()
        self.assertEqual((line["kind"], line["decision"], line["picks"], line["text"]),
                         ("answer", "고름", [2, 2], "1. 저장 자리 → 새 DB\n2. 엑셀 → 가져오기만(추천)\n새 DB 로 해요"))
        self.assertIn("· 글: 새 DB 로 해요\n  - 1. 저장 자리 → 새 DB\n  - 2. 엑셀 → 가져오기만(추천)\n", self.record())
        rows.append(ev("answer", num, "decision=choose\npicks=1,1"))
        self.round(rows, T0 + 60)
        self.assertTrue(rows[-1][6].startswith("거절: 이미 답함(고름"))
        row = dict(zip(queues.ASK_HEADER, queues.ask_rows(queues.load(queues.ASKS))[0]))
        self.assertEqual((row["답함"], row["답"], row["고른 것"]), ("예", "고름", "1. 저장 자리 → 새 DB\n2. 엑셀 → 가져오기만(추천)"))
        self.assertEqual(json.loads(row["물음 자료"])["picks"], [2, 2])

    def test_text_answer_and_partly_text(self):
        a, b = self.put(), self.put(title="둘째")
        rows = [ev("answer", a, "decision=comment\n둘 다 다시 생각해 주세요"), ev("answer", b, "decision=choose\npicks=1,0\n엑셀은 빼요")]
        self.round(rows)
        self.assertEqual([asks()[a]["answer"], asks()[b]["picks"]], ["의견", [1, 0]])
        self.assertIn("2. 엑셀 → 글로 답함\n엑셀은 빼요", self.inbox()[1]["text"])

    def test_chat_answer_is_the_same_record(self):
        num = self.put()
        self.assertEqual(self.t("ask", "answer", num, "--decision", "고름", "--by", "chat"), 2)
        self.assertEqual(self.t("ask", "answer", num, "--decision", "승인", "--pick", "1", "--by", "chat"), 2)
        self.assertEqual(self.t("ask", "answer", num, "--decision", "고름", "--recommended", "--by", "chat"), 0)
        self.assertEqual((asks()[num]["picks"], asks()[num]["via"]), ([1, 2], "chat"))
        self.assertEqual(self.inbox()[0]["picks"], [1, 2])

    def test_ask_new_takes_choices_too(self):
        self.assertEqual(self.t("ask", "new", "--title", "가지 지우기", "--body", "b", "--kind", "delete", "--change", "board/p", *OPTS), 2, "되돌리기 어려운 종류는 --effect")
        self.assertEqual(self.t("ask", "new", "--title", "가지 지우기", "--body", "b", "--kind", "delete", "--change", "board/p", "--effect", "원격 가지 3개가 지워져요", *OPTS), 0)
        d = json.loads(queues.ask_rows(queues.load(queues.ASKS))[0][18])
        self.assertEqual((d["hard"], d["effect"], d["autoNo"], "due" in d), (True, "원격 가지 3개가 지워져요", "hard", False))


class AutoTest(Base):
    def test_boundary_and_what_is_written(self):
        num = self.put()
        self.cycle(T0 + 5)
        self.assertEqual(questions.auto_cell(asks()[num]), "12-05 22:00 에 추천안으로 진행")
        self.assertEqual(json.loads(questions.data_cell(asks()[num]))["due"], "2026-12-05T22:00:00+09:00")
        self.cycle(T0 + 3599)
        self.assertEqual((asks()[num]["answer"], self.inbox()), ("기다림", []))
        self.cycle(T0 + 3600)
        a = asks()[num]
        self.assertEqual((a["answer"], a["picks"], a["via"], a["answeredBy"], a["waitedMin"], a["handled"]), ("고름", [1, 2], "auto", "자동 · 추천안", 60, "대기"))
        self.assertNotIn("tell", a)
        [line] = self.inbox()
        self.assertEqual((line["kind"], line["via"], line["by"], line["change"], line["waitedMin"]), ("answer", "auto", "자동 · 추천안", "board/p", 60))
        self.assertIn("1. 저장 자리 → 회사 DB 안(추천)", line["text"])
        self.assertIn("· 고름 · 자동 · 추천안 ·", self.record())
        self.cycle(T0 + 3660)
        self.assertEqual((len(self.inbox()), self.record().count(num)), (1, 1), "한 번만")

    def test_never_for_anything_not_marked(self):
        """종류 · 표시 · 추천의 모든 조합 — 되돌릴 수 있다고 적은 결정에 추천이 다 있을 때만."""
        ids, n = {}, 0
        for kind, rev, touch, rec in itertools.product(queues.ASK_KINDS, (True, False, None), ([], ["public"], ["money"], ["customer"]), (True, False)):
            ch = json.loads(json.dumps(TWO))
            if not rec:
                ch[1]["options"][1]["recommended"] = False
            n += 1
            extra = {"choices": ch, "reversible": rev, "touches": touch, "effect": "x"}
            ids[self.put(title="물음 %d" % n, kind=kind, extra=extra)] = kind == "decide" and rev is True and not touch and rec
        self.t("ask", "new", "--title", "옛 결정", "--body", "b", "--kind", "decide", "--change", "board/p")
        ids[self.t.out[0]] = False
        self.cycle(T0 + 1)
        self.cycle(T0 + 90 * 86400)
        self.assertEqual({k for k, a in asks().items() if a["answer"] != "기다림"}, {k for k, ok in ids.items() if ok})
        self.assertEqual(sum(ids.values()), 1)

    def test_clock_stops_when_no_implementation_waits(self):
        num = self.put()
        for stage in ("접수", "proposal 검토", "spec 검토", "design 검토", "검수 대기"):
            self.changes[0]["stage"] = stage
            self.cycle(T0 + 9000)
            self.assertEqual(asks()[num]["answer"], "기다림", stage)
        self.assertEqual(json.loads(questions.data_cell(asks()[num]))["autoNo"], "paused")
        self.changes[0]["stage"] = "구현 중"
        self.cycle(T0 + 9000, holds={"board/p": {}})
        gone, self.changes = self.changes, []
        self.cycle(T0 + 9000)
        self.changes = gone
        self.assertEqual(asks()[num]["answer"], "기다림", "보류 · 보드에 없음")
        self.cycle(T0 + 9000)
        self.assertEqual(asks()[num]["answer"], "기다림", "다시 보인 뒤 10분은 PO 가 볼 수 있게")
        self.cycle(T0 + 9599)
        self.assertEqual(asks()[num]["answer"], "기다림")
        self.cycle(T0 + 9600)
        self.assertEqual(asks()[num]["answer"], "고름")

    # ---- 보류(멈춤) · 재생 — 감춘 물음의 시계 · 늦게 온 답 -------------------------------------------
    def holds(self):
        with open(config.holds_file(), encoding="utf-8") as f:
            return json.load(f)

    def test_resume_starts_a_new_hour(self):
        """50분 기다린 물음 → 세 시간 보류 → 재생: 곧바로 답해지지 않고 재생한 때부터 1시간."""
        num, back = self.put(), T0 + 50 * 60 + 3 * 3600
        self.cycle(T0)
        self.cycle(T0 + 50 * 60, holds={"board/p": {}})
        self.cycle(back - 60, holds={"board/p": {}})
        self.assertEqual(asks()[num]["answer"], "기다림")
        rel = {"board/p": iso(back)}
        for t in (back, back + 60, back + 59 * 60):
            self.cycle(t, released=rel)
            self.assertEqual(asks()[num]["answer"], "기다림", t - back)
        self.assertEqual(questions.due_at(asks()[num]), back + 3600)
        self.cycle(back + 3600, released=rel)
        self.assertEqual((asks()[num]["answer"], asks()[num]["via"], asks()[num]["waitedMin"]), ("고름", "auto", 60))

    def test_hold_and_resume_inside_one_round_also_restarts(self):
        num = self.put()
        self.cycle(T0)
        self.cycle(T0 + 3600, released={"board/p": iso(T0 + 3590)})
        self.assertEqual((asks()[num]["answer"], questions.due_at(asks()[num])), ("기다림", T0 + 3590 + 3600))
        # 재생보다 나중에 올린 물음은 제 시각부터
        late = self.put(now=T0 + 3700, title="나중 물음")
        self.cycle(T0 + 3700, released={"board/p": iso(T0 + 3590)})
        self.assertEqual(questions.due_at(asks()[late]), T0 + 3700 + 3600)

    def test_hard_ask_never_proceeds_after_resume(self):
        num = self.put(kind="merge")
        self.cycle(T0, holds={"board/p": {}})
        for h in (1, 3, 50):
            self.cycle(T0 + h * 3600, released={"board/p": iso(T0 + 60)})
        self.assertEqual(asks()[num]["answer"], "기다림")

    def test_answer_during_hold_is_kept_and_told_on_resume(self):
        num, other = self.put(), self.put(title="다른 물음")
        rows = [ev("hold", "board/p", at="2026-12-05T21:00:00+09:00")]
        self.round(rows, T0)
        rows.append(ev("answer", num, "decision=choose\npicks=1,2", at="2026-12-05T21:00:30+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(asks()[num]["answer"], "고름")
        self.assertEqual([(x["kind"], x.get("held")) for x in self.inbox()], [("hold", None), ("answer", True)])
        self.assertIn("board/p", self.holds()["holds"])
        rows.append(ev("unhold", "board/p", at="2026-12-05T21:02:00+09:00"))
        self.round(rows, T0 + 120)
        last = self.inbox()[-1]
        self.assertEqual((last["kind"], last["answered"], last["waiting"]), ("unhold", [num], [other]))
        self.assertIn(num, last["result"])
        self.assertEqual((self.holds()["holds"], self.holds()["released"]), ({}, {"board/p": iso(T0 + 120)}))
        self.round(rows, T0 + 9 * 86400)
        self.assertEqual(self.holds()["released"], {}, "지난 재생 시각은 지운다")

    def test_list_open_marks_held(self):
        num = self.put()
        with queues.locked():
            data, qa = queues.load(queues.ASKS), queues.load(queues.QA)
            data["items"][num]["change"] = ""
            data["items"][num]["qa"] = "Q-1205-01"
            qa["items"]["Q-1205-01"] = {"id": "Q-1205-01", "change": "board/p"}
            queues.save(queues.ASKS, data)
            queues.save(queues.QA, qa)
        self.t("ask", "list", "--open")
        self.assertNotIn("보류 중", self.t.out[0])
        with open(config.holds_file(), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "holds": {"board/p": {"at": iso(T0)}}}, f)
        self.t("ask", "list", "--open")
        self.assertIn("[board/p]", self.t.out[0])
        self.assertIn("보류 중 — 재생하면 다시 보임", self.t.out[0])
        self.t("ask", "new", "--title", "하나 더", "--body", "b", "--kind", "decide", "--change", "board/p")
        self.assertTrue(any("보류 중인 change" in x for x in self.t.err), self.t.err)

    def test_collector_down_over_the_deadline(self):
        num = self.put()                         # 올린 뒤 수집기가 3시간 꺼져 있었음 — 아무도 못 본 물음을 켜자마자 정하지 않는다
        self.cycle(T0 + 3 * 3600)
        self.assertEqual(asks()[num]["answer"], "기다림")
        self.assertEqual(questions.auto_cell(asks()[num]), "12-06 00:10 에 추천안으로 진행")
        self.cycle(T0 + 3 * 3600 + 600)
        self.assertEqual((asks()[num]["answer"], asks()[num]["waitedMin"]), ("고름", 190))

    def test_crash_before_telling_is_sent_once(self):
        num = self.put()
        self.cycle(T0 + 5)
        orig, queues.append_inbox = queues.append_inbox, lambda lines: (_ for _ in ()).throw(RuntimeError("꺼짐"))
        try:
            with self.assertRaises(RuntimeError):
                self.cycle(T0 + 3600)
        finally:
            queues.append_inbox = orig
        self.assertEqual((asks()[num]["answer"], asks()[num]["tell"], self.inbox()), ("고름", True, []))
        self.cycle(T0 + 3660)
        self.cycle(T0 + 3720)
        self.assertEqual((len(self.inbox()), self.record().count(num), asks()[num]["answeredAt"]), (1, 1, iso(T0 + 3600)))
        # inbox 까지 갔는데 지우기 전에 꺼진 경우
        with queues.locked():
            d = queues.load(queues.ASKS)
            d["items"][num]["tell"] = True
            queues.save(queues.ASKS, d)
        self.cycle(T0 + 3780)
        self.assertEqual((len(self.inbox()), self.record().count(num)), (1, 1))

    def test_clock_stops_while_waiting_on_another_change(self):
        num = self.put()
        self.cycle(T0 + 5)
        self.changes.append({"key": "board/front", "name": "front", "stage": "구현 중"})
        with waits.editing() as d:
            waits.add(d, self.changes[0], self.changes[1], "merge", "저장 구조가 바뀜", "사람", T0 + 600)
        self.cycle(T0 + 600)
        self.cycle(T0 + 90000)
        self.assertEqual((asks()[num]["answer"], json.loads(questions.data_cell(asks()[num]))["autoNo"]), ("기다림", "paused"))
        with waits.editing() as d:
            waits.close(d, next(iter(d["waits"].values())), "사람", "풀림", T0 + 90000)
        self.cycle(T0 + 90000)                      # 10분을 쓰고 멈췄으니 50분이 남음
        self.cycle(T0 + 90000 + 2999)
        self.assertEqual(asks()[num]["answer"], "기다림")
        with open(config.waits_file(), "w") as f:
            f.write("깨짐")
        self.cycle(T0 + 90000 + 3000)
        self.assertEqual(asks()[num]["answer"], "기다림", "누가 멈췄는지 모르면 진행하지 않음")
        os.remove(config.waits_file())
        self.cycle(T0 + 90000 + 3000)
        self.assertEqual(asks()[num]["answer"], "고름")

    def test_question_of_an_ended_change_is_closed(self):
        num, hard = self.put(), self.put(title="어려움", extra={"reversible": False, "effect": "x"})
        self.changes[0]["stage"] = "종료"
        self.cycle(T0 + 5)
        self.assertEqual({(asks()[k]["answer"], asks()[k]["result"]) for k in (num, hard)}, {("취소", "취소: change 가 끝남(종료)")})
        self.assertEqual(self.inbox(), [])

    def test_same_question_raised_again_with_a_warning(self):
        num = self.put(title="합치기")
        self.cycle(T0 + 5)
        for extra in ({"reversible": False, "effect": "옛 글이 지워져요"}, {"reversible": True, "touches": ["customer"], "effect": "고객 자료"}, {"reversible": True}):
            self.assertEqual(self.put(title="합치기", extra=extra), num)
        self.cycle(T0 + 90000)
        a = asks()[num]
        self.assertEqual((a["answer"], a["reversible"], a["touches"], a["effect"]), ("기다림", False, ["customer"], "고객 자료"))
        with self.assertRaises(questions.Bad):
            self.put(title="합치기", kind="delete")
        # 안 없이 「되돌리기 어려움」으로 올린 뒤 안과 --reversible 을 더해도 풀리지 않는다
        with queues.locked():
            d = queues.load(queues.ASKS)
            bare, _ = questions.post(d, "안 없음", "", "board/p", {"reversible": False, "touches": ["money"], "effect": "돈이 나가요"}, now=T0)
            queues.save(queues.ASKS, d)
        self.assertEqual(self.put(title="안 없음"), bare["id"])
        self.cycle(T0 + 100000)
        self.cycle(T0 + 200000)
        a = asks()[bare["id"]]
        self.assertEqual((a["answer"], len(a["choices"]), a["reversible"], a["touches"], a["effect"]), ("기다림", 2, False, ["money"], "돈이 나가요"))

    def test_cell_stays_small(self):
        num = self.put()
        item = asks()[num]
        item.update(via="auto", answer="고름", picks=[1, 2], changed=[{"at": iso(T0), "by": "채팅", "picks": [2, 2], "text": "가" * 9000}] * 20)
        cell = questions.data_cell(item)
        self.assertLess(len(cell), queues.CELL_MAX)
        self.assertEqual(len(json.loads(cell)["changed"]), 5)

    def test_choices_added_to_a_hand_raised_ask_are_shown(self):
        self.t("ask", "new", "--title", "저장 자리", "--body", "b", "--kind", "decide", "--change", "board/p")
        num = self.t.out[0]
        self.assertEqual(self.put(title="저장 자리"), num)
        self.cycle(T0 + 5)
        self.cycle(T0 + 90000)
        d = json.loads(questions.data_cell(asks()[num]))
        self.assertEqual((asks()[num]["answer"], len(d["choices"]), d["autoNo"]), ("기다림", 2, "old"))

    def test_switch_off_and_change_time(self):
        num = self.put()
        self.cycle(T0 + 5)
        p = os.path.join(config.CONFIG_DIR, "auto-answer.json")
        for body in ('{"on": false}', '{"minutes": 0}', '{"minutes": "곧"}', "깨짐", "[]"):
            with open(p, "w", encoding="utf-8") as f:
                f.write(body)
            self.cycle(T0 + 90000)
            self.assertEqual(asks()[num]["answer"], "기다림", body)
        with open(p, "w") as f:
            f.write('{"minutes": 120}')
        self.cycle(T0 + 7199)
        self.assertEqual(asks()[num]["answer"], "기다림")
        self.cycle(T0 + 7200)
        self.assertEqual(asks()[num]["answer"], "고름")

    def test_wait_please(self):
        num, hard = self.put(), self.put(title="되돌리기 어려움", extra={"reversible": False, "effect": "x"})
        self.cycle(T0 + 5)
        rows = [ev("answer", num, "decision=wait"), ev("answer", hard, "decision=wait")]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [events.WAITED, events.WAIT_LATE])
        self.cycle(T0 + 90000)
        self.assertEqual((asks()[num]["answer"], questions.auto_cell(asks()[num])), ("기다림", "사람이 멈춤"))
        rows.append(ev("answer", num, "decision=choose\npicks=1,1"))
        self.round(rows, T0 + 90060)
        self.assertEqual(asks()[num]["answer"], "고름")
        other = self.put(title="채팅으로 멈춤")
        self.assertEqual((self.t("ask", "hold", other), self.t("ask", "hold", hard)), (0, 3))
        self.assertEqual(asks()[other]["wait"]["by"], "채팅")

    def test_change_goes_to_feedback(self):
        num = self.put()
        self.cycle(T0 + 5)
        self.cycle(T0 + 3600)
        rows = [ev("answer", num, "decision=change\npicks=1,2"), ev("answer", num, "decision=change\npicks=2,2\n섞이면 안 돼요"),
                ev("answer", num, "decision=approve")]
        self.round(rows, T0 + 4000)
        self.assertEqual(rows[0][6], "거절: 이미 그 안으로 정해져 있음")
        self.assertEqual(rows[1][6], "바꿈 — 저장 구조 두 가지를 정해 주세요 · 피드백 받음 — record.md 에 덧붙임")
        self.assertTrue(rows[2][6].startswith("거절: 이미 답함"))
        a = asks()[num]
        self.assertEqual((a["picks"], a["changed"][0]["picks"], a["changed"][0]["by"], a["via"]), ([1, 2], [2, 2], "PO · 하윤", "auto"))
        line = self.inbox()[-1]
        self.assertEqual((line["kind"], line["key"]), ("feedback", "board/p"))
        self.assertIn("- 1. 저장 자리 → 새 DB (전에는 회사 DB 안(추천))\n- 2. 엑셀 → 가져오기만(추천)\n섞이면 안 돼요", line["text"])
        self.assertIn("## 피드백", self.record())
        self.assertIn("이(가) 바꿈", questions.auto_cell(a))

    def test_change_on_a_card_in_review_goes_back(self):
        """바꾸기도 피드백이다 — 검수 대기였으면 화면으로 바꾸든 채팅으로 바꾸든 「구현 중」으로 돌아간다."""
        for how in ("dashboard", "chat"):
            with open(os.path.join(self.folder, "record.md"), "w", encoding="utf-8") as f:
                f.write("# 기록\n\n- 검수 요청 · 2026-12-01 09:00\n")
            self.changes[0].update(stage="구현 중")
            num = self.put(title="바꿀 물음 " + how)
            self.cycle(T0 + 5)
            self.cycle(T0 + 3600)              # 자동으로 정한 뒤 검수를 요청했다
            self.changes[0].update(stage="검수 대기", reviewRequest="2026-12-01 09:00")
            if how == "dashboard":
                rows = [ev("answer", num, "decision=change\npicks=2,2")]
                self.round(rows, T0 + 4000)
                self.assertTrue(rows[0][6].endswith("record.md 에 덧붙임 · 구현 중으로 돌아감"), rows[0][6])
            else:
                with open(config.SNAPSHOT_FILE, "w", encoding="utf-8") as f:
                    json.dump({"changes": self.changes}, f)
                self.assertEqual(self.t("ask", "change", num, "--pick", "2", "--pick", "2"), 0)
            line = self.inbox()[-1]
            self.assertEqual((line["kind"], line["returned"], line["result"].endswith(" · 구현 중으로 돌아감")), ("feedback", True, True))
            book = events.load_json(config.events_file(), {})
            self.assertEqual([e["request"] for e in book["returned"]["board/p"]], ["2026-12-01 09:00"], how)
            events.save_json(config.events_file(), dict(book, returned={}))

    def test_answer_that_arrives_after_auto_is_not_lost(self):
        a, b = self.put(), self.put(title="둘째")
        self.cycle(T0 + 5)
        self.cycle(T0 + 3600)
        rows = [ev("answer", a, "decision=choose\npicks=1,2"), ev("answer", b, "decision=choose\npicks=2,1")]
        self.round(rows, T0 + 3660)
        self.assertEqual(rows[0][6], "이미 같은 안으로 진행함(자동)")
        self.assertTrue(rows[1][6].startswith("바꿈 — 둘째"))
        self.assertEqual([x["kind"] for x in self.inbox()], ["answer", "answer", "feedback"])

    def test_chat_change_on_ended_change(self):
        num = self.put()
        self.cycle(T0 + 5)
        self.cycle(T0 + 3600)
        with open(config.SNAPSHOT_FILE, "w", encoding="utf-8") as f:
            json.dump({"changes": [{"key": "board/p", "stage": "종료", "where": {"worktree": self.wt}}]}, f)
        self.assertEqual(self.t("ask", "change", num, "--pick", "2", "--pick", "2"), 0)
        self.assertNotIn("## 피드백", self.record())
        self.assertIn("후속 change", self.inbox()[-1]["result"])
        self.assertEqual(self.t("ask", "change", self.put(title="아직"), "--pick", "1", "--pick", "1"), 3)


class RoundTripTest(ProcessorBase):
    """수집기 회차 전체 — 진짜 git 작업 트리 · 가짜 시트."""

    def setUp(self):
        super().setUp()
        self.repos = self.repos[:1]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        self.wt = os.path.join(self.root, "wt-q")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/q", self.wt)
        H.write_change(self.wt, "q", "저장 구조", record="# 기록\n\n## 작업 기록\n\n- 시작\n", tasks="- [x] 하나\n- [ ] 둘\n")
        self.key = "%s/q" % self.repos[0]["short"]

    def tearDown(self):
        self.gh.__exit__()
        super().tearDown()

    def go(self, now):
        return run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=now)

    def raise_one(self, title, now):
        with queues.locked():
            d = queues.load(queues.ASKS)
            item, _ = questions.post(d, title, "b", self.key, {"choices": questions.clean_choices(TWO), "reversible": True}, now=now)
            queues.save(queues.ASKS, d)
        return item["id"]

    def test_human_answer_in_the_deadline_round_wins(self):
        first = self.go(T0)
        self.assertEqual([c["stage"] for c in first["changes"] if c["key"] == self.key], ["구현 중"])
        a, b = self.raise_one("사람이 답함", T0), self.raise_one("답이 없음", T0)
        self.go(T0 + 60)
        rows = {r["번호"]: r for r in tab(self.client, TAB_ASKS)}
        self.assertEqual(rows[a]["자동 진행"], "12-05 22:00 에 추천안으로 진행")
        # 마감 직전에 보낸 답 — 마감이 지난 회차에 함께 읽힘
        self.client.append_event("2026-12-05T21:59:58+09:00", "po@example.invalid", a, "answer", "decision=choose\npicks=2,1")
        self.go(T0 + 3600)
        rows = {r["번호"]: r for r in tab(self.client, TAB_ASKS)}
        self.assertEqual((rows[a]["답한 사람"], rows[a]["고른 것"]), ("PO · po", "1. 저장 자리 → 새 DB\n2. 엑셀 → 실시간 연결"))
        self.assertEqual((rows[b]["답한 사람"], rows[b]["자동 진행"]), ("자동 · 추천안", "추천안으로 진행함 · 60분 기다림"))
        self.assertEqual([x[6] for x in self.client.grid(TAB_EVENTS)[1:]], ["고름 — 사람이 답함"])

    def test_no_auto_for_a_question_nobody_could_see(self):
        """읽기는 되고 쓰기만 실패하면 「보인 때」를 적지 않는다 — 쓰기가 돌아온 뒤 10분은 보여야 한다."""
        self.go(T0)
        num = self.raise_one("시트에 못 씀", T0)
        with mock.patch.object(SheetSync, "sync", side_effect=RuntimeError("한도 넘음")):
            for t in (60, 3600, 7200):
                self.go(T0 + t)
        self.assertEqual((asks()[num]["answer"], asks()[num].get("postedAt")), ("기다림", None))
        self.go(T0 + 7260)
        self.go(T0 + 7260 + 599)
        self.assertEqual(asks()[num]["answer"], "기다림")
        self.go(T0 + 7260 + 600)
        self.assertEqual(asks()[num]["answer"], "고름")

    def test_an_answer_that_could_not_be_handled_is_not_replaced(self):
        num = self.raise_one("답 처리 오류", T0)
        self.go(T0 + 60)
        self.client.append_event("2026-12-05T21:59:58+09:00", "po@example.invalid", num, "answer", "decision=choose\npicks=2,1")
        with mock.patch.object(questions, "parse_picks", side_effect=RuntimeError("고장")):
            self.go(T0 + 3600)
        self.go(T0 + 90000)
        a = asks()[num]
        self.assertEqual((a["answer"], a["wait"]["lost"]), ("기다림", True))

    def test_no_auto_while_the_sheet_cannot_be_read(self):
        num = self.raise_one("시트를 못 읽음", T0)
        self.go(T0 + 60)
        real = events.read_rows
        events.read_rows = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("끊김"))
        try:
            self.go(T0 + 4000)
        finally:
            events.read_rows = real
        self.assertEqual(asks()[num]["answer"], "기다림", "답이 와 있는지 모르는 회차에는 진행하지 않음")
        self.go(T0 + 4060)
        self.assertEqual(asks()[num]["answer"], "고름")
        # --no-sheet 수동 실행도 진행하지 않는다
        other = self.raise_one("수동 실행", T0)
        run_once(self.repos, use_sheet=False, log=self.logs.append, now=T0 + 90000)
        self.assertEqual(asks()[other]["answer"], "기다림")



class LocalAnswerTest(Base):
    """(v1.33) 이 컴퓨터의 대시보드에서 답하기 — 로컬 사건 줄도 시트 줄과 같은 처리기로. 이 컴퓨터의 주인은 세 역할을 모두 맡는다."""
    def local(self, *lines, now=T0 + 60):
        got = [localevents.append(k, "answer", t, now=now) for k, t in lines]
        proc = events.Processor(self.repos, self.changes, now=now, log=self.logs.append, gate=self.gate)
        proc.run([], local=localevents.read(now))
        proc.save()
        with open(config.events_file(), encoding="utf-8") as f:
            done = json.load(f)["processed"]
        return [done[localevents.fp_of(e)]["result"] for e in got]

    def test_choose_records_the_same_answer_as_the_sheet(self):
        a, b = self.put(), self.put(title="다른 물음")
        res = self.local((a, "decision=choose\npicks=2,2\n새 DB 로 해요"), (a, "decision=choose\npicks=1,1"))
        sheet = [ev("answer", b, "decision=choose\npicks=2,2\n새 DB 로 해요")]
        self.round(sheet, now=T0 + 60)
        x, y = asks()[a], asks()[b]
        same = ("answer", "picks", "text", "via", "handled")
        self.assertEqual([x.get(k) for k in same], [y.get(k) for k in same])
        self.assertEqual(x["answeredBy"], "PO · 이 컴퓨터")
        self.assertTrue(res[1].startswith("거절: 이미 답함"), res)
        lines = [l for l in self.inbox() if l["kind"] == "answer"]
        self.assertEqual([(l["decision"], l["picks"], l["role"]) for l in lines], [("고름", [2, 2], "po")] * 2)
        self.assertIn("새 DB", self.record())

    def test_approve_and_wait(self):
        a, b = self.put(), self.put(title="기다려 줘")
        res = self.local((a, "decision=approve"), (b, "decision=wait"))
        self.assertTrue(asks()[b].get("wait"), res)
        self.assertEqual((asks()[a]["answer"], asks()[b]["answer"]), ("승인", "기다림"))

    def test_owner_of_this_computer_answers_for_every_role(self):
        a = self.put(role="architect")
        res = self.local((a, "decision=choose\npicks=1,1"), (a, "decision=approve"))
        self.assertTrue(res[1].startswith("거절: 이미 답함"), res)
        self.assertEqual((asks()[a]["answer"], asks()[a]["answeredBy"]), ("고름", "아키텍트 · 이 컴퓨터"))

    def test_sheet_row_using_the_local_name_gets_no_exception(self):
        a = self.put(role="architect")
        row = ev("answer", a, "decision=approve")
        row[1] = localevents.LOCAL_WHO
        self.round([row], now=T0 + 60)
        self.assertEqual(asks()[a]["answer"], "기다림", "지문이 local: 인 줄만 이 컴퓨터의 주인으로 본다")

    def test_key_must_be_an_ask_number(self):
        for bad in ("board/p", "", "A-1 x", "../x"):
            with self.assertRaises(ValueError):
                localevents.append(bad, "answer", "decision=approve")


if __name__ == "__main__":
    unittest.main()
