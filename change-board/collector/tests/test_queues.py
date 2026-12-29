"""(v1.8) 승인 요청(A-MMDD-NN · tools/ask.py) · 질문(Q-MMDD-NN · tools/qa.py) — 도구 · 시트 「승인 요청」 · 「질문」 탭 ·
받은 사건 answer · qa-ack · qa-followup · qa-reclass · inbox · record.md 「## 승인 요청」.

임시 상태 폴더 · 가짜 시트 · 가짜 launchctl 로만 돈다(진짜 수집기 · 시트를 건드리지 않음).
"""
import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr

import helpers as H
from changeboard import config, events, queuecli, queues, roles, scheduler
from changeboard.runner import run_once
from changeboard.sheet import HEADERS, TAB_ASKS, TAB_EVENTS, TAB_QA
from test_requests import PEOPLE, ProcessorBase, ev, propose_text

T0 = H.NOW       # 2026-12-05 21:00 한국 시각
AT = "2026-12-05T21:10:00+09:00"
BODY = "- 무엇을: 홈페이지에 블로그 글 하나 push\n- 왜: 웨비나 안내\n- 영향(어디가 바뀌나): example.com/blog\n- 되돌리는 법: revert 커밋"


class FakeRun:
    """launchctl 대신 — 부른 명령만 적는다."""

    def __init__(self, code=0):
        self.calls = []
        self.code = code

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        return subprocess.CompletedProcess(cmd, self.code, "", "")


class Tool:
    """ask.py · qa.py 를 같은 프로세스에서(출력 · 오류 · 종료 코드를 모은다)."""

    def __init__(self, now=T0):
        self.run = FakeRun()
        self.now = now
        self.out, self.err = [], []

    def __call__(self, which, *argv, now=None):
        fn = queuecli.ask_main if which == "ask" else queuecli.qa_main
        self.out, self.err = [], []
        code = fn(list(argv), run=self.run, now=now or self.now, out=self.out.append, err=self.err.append)
        return code


def tab(client, name):
    g = client.grid(name)
    return [dict(zip(HEADERS[name], r + [""] * (len(HEADERS[name]) - len(r)))) for r in g[1:]]


class AskToolTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.t = Tool()

    def tearDown(self):
        self.env.__exit__()

    def test_new_numbers_and_kickstart_shape(self):
        self.assertEqual(self.t("ask", "new", "--title", "홈페이지 push", "--body", BODY, "--kind", "push", "--change", "notes/blog"), 0)
        self.assertEqual(self.t.out, ["A-1205-01"])
        # 수집기 깨우기: 맥은 launchctl kickstart gui/<uid>/<라벨> — -k 없이(도는 회차를 죽이지 않게). 리눅스 · Windows 는 scheduler.kick_cmd
        expect = scheduler.kick_cmd(config.LAUNCHD_LABEL)
        if sys.platform == "darwin":
            self.assertEqual(expect, ["launchctl", "kickstart", "gui/%d/%s" % (os.getuid(), config.LAUNCHD_LABEL)])
        self.assertEqual(self.t.run.calls, [expect])
        self.assertNotIn("-k", self.t.run.calls[0])
        self.t("ask", "new", "--title", "둘째", "--body", "본문", "--role", "아키텍트")
        self.assertEqual(self.t.out, ["A-1205-02"])
        self.t("ask", "new", "--title", "다음 날", "--body", "본문", now=T0 + 6 * 3600)      # 12-06 03:00 — 그날 순번은 다시 01
        self.assertEqual(self.t.out, ["A-1206-01"])
        d = queues.load(queues.ASKS)["items"]
        a = d["A-1205-01"]
        self.assertEqual((a["at"], a["from"], a["change"], a["kind"], a["title"], a["body"], a["role"], a["answer"], a["handled"]),
                         ("2026-12-05T21:00:00+09:00", "오케스트레이터", "notes/blog", "push", "홈페이지 push", BODY, "po", "기다림", "대기"))
        self.assertEqual(d["A-1205-02"]["role"], "architect")
        if os.name != "nt":                                   # Windows 는 권한 비트가 없다
            self.assertEqual(oct(os.stat(config.asks_file()).st_mode & 0o777), "0o600")
        self.assertFalse([f for f in os.listdir(config.STATE_DIR) if f.startswith(".asks.json.")], "임시 파일이 남지 않음")
        # 깨우기가 실패해도 도구는 실패하지 않는다(1분 안에 저절로 돈다)
        self.t.run.code = 113
        self.assertEqual(self.t("ask", "new", "--title", "셋째", "--body", "본문"), 0)
        self.assertIn("1분 안에", self.t.err[-1])

    def test_help_has_body_template(self):
        self.assertIn("무엇을", queuecli.ASK_EPILOG)
        for w in ("- 왜:", "- 영향(어디가 바뀌나):", "- 되돌리는 법:"):
            self.assertIn(w, queuecli.ASK_EPILOG)

    def test_refuses_secrets_emails_phones(self):
        for body in ("키 sk-ant-api03-abcdefghijklmnopqrstuvwxyz0123", "토큰 ghp_abcdefghijklmnopqrstuvwxyz0123456789",
                     "보낼 곳 someone@example.com", "전화 010-1234-5678", "password = Abc123def456ghi789"):
            self.assertEqual(self.t("ask", "new", "--title", "t", "--body", body), 4, body)
            self.assertNotIn(body.split()[-1], " ".join(self.t.err), "값은 보이지 않는다")
        self.assertEqual(self.t("ask", "new", "--title", "a@b.example.com 에게", "--body", "본문"), 4)
        self.assertEqual(queues.load(queues.ASKS)["items"], {})
        self.assertEqual(self.t.run.calls, [])
        # 설계 문서 같은 「password = 글자만」은 비밀값이 아님(가림 꼴과 같음)
        self.assertEqual(self.t("ask", "new", "--title", "t", "--body", "password = placeholder_value_here"), 0)

    def test_bad_args(self):
        self.assertEqual(self.t("ask", "new", "--title", "두\n줄", "--body", "b"), 2)
        self.assertEqual(self.t("ask", "new", "--title", "t", "--body", "  "), 2)
        self.assertEqual(self.t("ask", "new", "--title", "t", "--body", "b", "--change", "nochange"), 2)
        self.assertEqual(self.t("ask", "new", "--title", "t", "--body", "b", "--role", "사장"), 2)
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            self.t("ask", "new", "--title", "t", "--body", "b", "--kind", "launch")

    def test_chat_answer_done_fail_cancel(self):
        for title in ("push", "SQL", "지우기"):
            self.t("ask", "new", "--title", title, "--body", BODY)
        self.assertEqual(self.t("ask", "answer", "A-1205-01", "--decision", "승인", "--by", "chat"), 0)
        self.assertEqual(self.t.out, ["승인 — push"])
        # 먼저 온 답이 이긴다
        self.assertEqual(self.t("ask", "answer", "A-1205-01", "--decision", "거절", "--by", "chat", now=T0 + 60), 3)
        self.assertEqual(self.t.err, ["거절: 이미 답함(승인 · 12-05 21:00)"])
        self.assertEqual(self.t("ask", "answer", "A-1205-02", "--decision", "의견", "--by", "chat"), 2)        # 의견은 글 필수
        self.assertEqual(self.t("ask", "answer", "A-1205-02", "--decision", "comment", "--text", "내일 하자", "--by", "chat"), 0)
        self.assertEqual(self.t("ask", "answer", "A-1205-09", "--decision", "승인", "--by", "chat"), 3)
        with open(config.inbox_file(), encoding="utf-8") as f:
            inbox = [json.loads(x) for x in f]
        self.assertEqual(inbox[0], {"at": "2026-12-05T21:00:00+09:00", "kind": "answer", "key": "A-1205-01", "status": "승인",
                                    "result": "승인 — push", "decision": "승인", "text": "", "title": "push", "askKind": "other",
                                    "by": "채팅", "via": "chat"})
        self.assertEqual((inbox[1]["decision"], inbox[1]["text"], inbox[1]["via"]), ("의견", "내일 하자", "chat"))
        # done · fail 은 답을 받은 뒤에만, 한 번만
        self.assertEqual(self.t("ask", "done", "A-1205-03", "--result", "x"), 3)
        self.assertEqual(self.t("ask", "done", "A-1205-01", "--result", "push 함 · 5b7856e"), 0)
        self.assertEqual(self.t("ask", "fail", "A-1205-01", "--result", "다시"), 3)
        self.assertEqual(self.t("ask", "fail", "A-1205-02", "--result", "충돌 — 다시 물음"), 0)
        # cancel 은 기다리는 요청만
        self.assertEqual(self.t("ask", "cancel", "A-1205-01", "--reason", "x"), 3)
        self.assertEqual(self.t("ask", "cancel", "A-1205-03", "--reason", "다른 길로 함"), 0)
        self.assertEqual(self.t("ask", "answer", "A-1205-03", "--decision", "승인", "--by", "chat"), 3)
        self.assertIn("취소된 요청", self.t.err[0])
        d = queues.load(queues.ASKS)["items"]
        self.assertEqual([(d[k]["answer"], d[k]["handled"], d[k]["result"]) for k in sorted(d)],
                         [("승인", "처리함", "push 함 · 5b7856e"), ("의견", "못 함", "충돌 — 다시 물음"), ("취소", "—", "취소: 다른 길로 함")])
        self.t("ask", "list", "--open")
        self.assertEqual(self.t.out, ["(없음)"])

    def test_done_after_fail(self):
        # 못 함(권한에 막힘 등) 뒤 다시 해서 됐으면 처리함으로 — 거꾸로(처리함 → 못 함) · 두 번 처리함은 막음
        self.t("ask", "new", "--title", "병합", "--body", BODY)
        self.t("ask", "answer", "A-1205-01", "--decision", "승인", "--by", "chat")
        self.assertEqual(self.t("ask", "fail", "A-1205-01", "--result", "권한 검사기가 막음"), 0)
        self.assertEqual(self.t("ask", "done", "A-1205-01", "--result", "채팅 승인 뒤 병합 · 3363ca0", now=T0 + 120), 0)
        self.assertEqual(self.t("ask", "done", "A-1205-01", "--result", "또"), 3)
        self.assertEqual(self.t("ask", "fail", "A-1205-01", "--result", "또"), 3)
        d = queues.load(queues.ASKS)["items"]["A-1205-01"]
        self.assertEqual((d["handled"], d["result"]), ("처리함", "채팅 승인 뒤 병합 · 3363ca0"))

    def test_sheet_rows_order(self):
        self.t("ask", "new", "--title", "옛 기다림", "--body", "b")
        self.t("ask", "new", "--title", "답함", "--body", "b", now=T0 + 60)
        self.t("ask", "new", "--title", "새 기다림", "--body", "b", "--role", "UI/UX", now=T0 + 120)
        self.t("ask", "answer", "A-1205-02", "--decision", "승인", "--by", "chat", now=T0 + 180)
        rows = queues.ask_rows(queues.load(queues.ASKS))
        self.assertEqual([r[0] for r in rows], ["A-1205-03", "A-1205-01", "A-1205-02"])     # 기다림(새것 먼저) → 나머지
        self.assertEqual(dict(zip(queues.ASK_HEADER, rows[2])), {
            "번호": "A-1205-02", "올린 때": "2026-12-05T21:01:00+09:00", "올린 쪽": "오케스트레이터", "change": "", "종류": "기타",
            "제목": "답함", "내용": "b", "답함": "예", "답": "승인", "답한 때": "2026-12-05T21:03:00+09:00", "답한 사람": "채팅", "답 글": "",
            "처리": "대기", "처리 결과": "", "처리한 때": "", "답할 역할": "PO",
            "고른 것": "", "자동 진행": "", "물음 자료": ""})
        self.assertEqual((rows[0][7], rows[0][8], rows[0][15]), ("아니오", "기다림", "UI/UX"))


class AnswerEventTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.t = Tool()
        self.gate = roles.Gate(PEOPLE, set())
        self.wt = os.path.join(self.root, "wt-p")
        H.git(self.repo, "worktree", "add", "-q", "-b", "feat/p", self.wt)
        H.write_change(self.wt, "p", "블로그 글")
        self.changes = [{"key": "board/p", "stage": "구현 중", "where": {"worktree": self.wt, "branch": "feat/p"}}]
        self.t("ask", "new", "--title", "홈페이지 push · 블로그", "--body", BODY, "--kind", "push", "--change", "board/p")
        self.t("ask", "new", "--title", "설계 바꾸기", "--body", "b", "--role", "아키텍트")

    def record(self):
        with open(os.path.join(self.wt, "openspec/changes/p/record.md"), encoding="utf-8") as f:
            return f.read()

    def test_approve_then_late_answer_refused(self):
        rows = [ev("answer", "A-1205-01", "decision=approve\n좋아요 — 올려 주세요.", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "승인 — 홈페이지 push · 블로그")
        a = queues.load(queues.ASKS)["items"]["A-1205-01"]
        self.assertEqual((a["answer"], a["answeredAt"], a["answeredBy"], a["answerText"], a["via"]),
                         ("승인", AT, "PO · 하윤", "좋아요 — 올려 주세요.", "dashboard"))
        [line] = self.inbox()
        self.assertEqual(line, {"at": "2026-12-05T21:00:00+09:00", "kind": "answer", "key": "A-1205-01", "status": "승인",
                                "result": "승인 — 홈페이지 push · 블로그", "decision": "승인", "text": "좋아요 — 올려 주세요.",
                                "title": "홈페이지 push · 블로그", "change": "board/p", "askKind": "push", "by": "PO · 하윤",
                                "via": "dashboard", "role": "po", "path": os.path.normpath(os.path.join(self.wt, "openspec/changes/p/record.md"))})
        self.assertNotIn("@", json.dumps(line, ensure_ascii=False))
        # record.md 「## 승인 요청」 한 줄(커밋하지 않음 · 메일 없음)
        self.assertIn("## 승인 요청\n\n- %s · A-1205-01 · 승인 · PO · 하윤 · 홈페이지 push 블로그 · 글: 좋아요 — 올려 주세요.\n" % AT, self.record())
        self.assertNotIn("@", self.record())
        # 늦게 온 답(다른 사람 · 거절)은 받지 않는다 — 기록 · inbox 그대로
        rows.append(ev("answer", "A-1205-01", "decision=reject\n안 돼요", at="2026-12-05T21:12:00+09:00"))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[1][6], "거절: 이미 답함(승인 · 12-05 21:10)")
        self.assertEqual(len(self.inbox()), 1)
        self.assertEqual(queues.load(queues.ASKS)["items"]["A-1205-01"]["answer"], "승인")

    def test_role_and_shape_checks(self):
        rows = [ev("answer", "A-1205-02", "decision=approve", at=AT),                     # 아키텍트 요청을 PO 가
                ev("answer", "A-1205-01", "decision=maybe", at=AT),
                ev("answer", "A-1205-01", "decision=comment", at=AT),                     # 의견은 글 필수
                ev("answer", "A-1205-09", "decision=approve", at=AT),
                ev("answer", "board/p", "decision=approve", at=AT),
                ev("answer", "A-1205-01", "decision=approve", who="nobody@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 역할 없음(architect)", events.NO_DECISION, events.NO_COMMENT,
                                                "실패: 모르는 번호", "모르는 번호", "거절: 역할 없음(po 또는 uiux 또는 architect)"])
        self.assertEqual(self.inbox(), [])
        self.assertEqual({a["answer"] for a in queues.load(queues.ASKS)["items"].values()}, {"기다림"})
        # 아키텍트는 답할 수 있다 — 의견(글 그대로)
        rows.append(ev("answer", "A-1205-02", "decision=comment\n클래스 그림을 먼저 보여 주세요.\n둘째 줄", who="arch@example.invalid", at=AT))
        self.round(rows, T0 + 60)
        self.assertEqual(rows[-1][6], "의견 — 설계 바꾸기")
        a = queues.load(queues.ASKS)["items"]["A-1205-02"]
        self.assertEqual((a["answer"], a["answeredBy"], a["answerText"]), ("의견", "아키텍트 · arch", "클래스 그림을 먼저 보여 주세요.\n둘째 줄"))
        self.assertEqual(self.inbox()[0]["path"] if "path" in self.inbox()[0] else None, None)   # change 없음 — record 없음

    def test_chat_answer_then_dashboard_refused(self):
        self.t("ask", "answer", "A-1205-01", "--decision", "거절", "--text", "오늘은 말고", "--by", "chat")
        rows = [ev("answer", "A-1205-01", "decision=approve", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], "거절: 이미 답함(거절 · 12-05 21:00)")
        self.assertEqual([x["via"] for x in self.inbox()], ["chat"])
        # 채팅 답도 그 change 의 작업 트리가 있으면(스냅숏으로 찾음) record.md 에 — 여기서는 스냅숏이 없어 없음
        self.assertFalse(os.path.isfile(os.path.join(self.wt, "openspec/changes/p/record.md")) and "승인 요청" in self.record())


class AskSheetRoundTripTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.repos = self.repos[:1]
        self.client = H.FakeSheets()
        self.gh = H.FakeGh(self.root, {"live": {}}).__enter__()
        self.t = Tool()

    def tearDown(self):
        self.gh.__exit__()
        super().tearDown()

    def test_new_to_sheet_answer_to_sheet(self):
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0)
        self.assertEqual(self.client.grid(TAB_ASKS), [HEADERS[TAB_ASKS]])          # 비었어도 탭 · 머리글
        self.assertEqual(self.client.grid(TAB_QA), [HEADERS[TAB_QA]])
        self.assertTrue(self.client.sheets[TAB_ASKS]["protected"] and self.client.sheets[TAB_QA]["protected"])
        self.t("ask", "new", "--title", "운영 SQL 080", "--body", BODY, "--kind", "sql")
        n = len(self.client.calls)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 5)
        [row] = tab(self.client, TAB_ASKS)
        self.assertEqual((row["번호"], row["종류"], row["제목"], row["답함"], row["답"], row["처리"]),
                         ("A-1205-01", "운영 SQL", "운영 SQL 080", "아니오", "기다림", "대기"))
        self.assertTrue(any(c[0] == "values_batch_update" for c in self.client.calls[n:]))
        # 같은 것이면 다시 쓰지 않음
        n = len(self.client.calls)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 10)
        self.assertFalse([c for c in self.client.calls[n:] if c[0] == "values_batch_update"])
        # 대시보드 답 → 같은 회차에 줄이 바뀜
        self.client.append_event(AT, "po@example.invalid", "A-1205-01", "answer", "decision=reject\n백업 먼저")
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 70)
        self.assertEqual([x[6] for x in self.client.grid(TAB_EVENTS)[1:]], ["거절 — 운영 SQL 080"])
        [row] = tab(self.client, TAB_ASKS)
        self.assertEqual((row["답함"], row["답"], row["답한 때"], row["답한 사람"], row["답 글"]), ("예", "거절", AT, "PO · po", "백업 먼저"))
        # 처리 결과도 비춘다 · 스냅숏(미리 보기)에도 같은 칸
        self.t("ask", "fail", "A-1205-01", "--result", "백업 뒤 다시 물음", now=T0 + 80)
        run_once(self.repos, sheet_client=self.client, log=self.logs.append, now=T0 + 90)
        [row] = tab(self.client, TAB_ASKS)
        self.assertEqual((row["처리"], row["처리 결과"]), ("못 함", "백업 뒤 다시 물음"))
        with open(config.SNAPSHOT_FILE, encoding="utf-8") as f:
            snap = json.load(f)
        self.assertEqual(snap["asks"][0]["처리"], "못 함")
        self.assertEqual(snap["qa"], [])


class QaTest(ProcessorBase):
    def setUp(self):
        super().setUp()
        self.t = Tool()
        self.gate = roles.Gate(PEOPLE, set())

    def item(self, num):
        return queues.load(queues.QA)["items"][num]

    def test_tool_states_and_rows(self):
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "app #231 은 운영에 반영됐어?", "--interpret", "운영 반영 확인"), 0)
        self.assertEqual(self.t.out, ["Q-1205-01"])
        self.assertEqual(len(self.t.run.calls), 1)
        self.t("qa", "new", "--kind", "단순작업", "--text", "보드 정리", now=T0 + 60)
        self.assertEqual(self.item("Q-1205-02")["class"], "단순 작업")
        self.assertEqual(self.t("qa", "new", "--kind", "change", "--text", "x"), 2)
        self.assertEqual(self.t("qa", "start", "Q-1205-01"), 0)
        self.assertEqual(self.item("Q-1205-01")["status"], "답하는 중")
        self.assertEqual(self.t("qa", "answer", "Q-1205-01", "--answer", "## 네\n\n운영에 있어요.", "--links", "커밋 5b7856e"), 0)
        it = self.item("Q-1205-01")
        self.assertEqual((it["status"], it["answer"], it["links"], it["answeredAt"]), ("답함", "## 네\n\n운영에 있어요.", "커밋 5b7856e", "2026-12-05T21:00:00+09:00"))
        self.assertEqual(self.t("qa", "start", "Q-1205-01"), 3)
        self.assertEqual(self.t("qa", "to-change", "Q-1205-02", "--change", "board/tidy"), 0)
        self.assertEqual(self.t("qa", "to-change", "Q-1205-02", "--change", "board/tidy"), 3)
        self.assertEqual(self.t("qa", "answer", "Q-1205-02", "--answer", "x"), 3)
        # 이어진 질문 · 없는 앞 번호
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "배포 시각은?", "--follow", "Q-1205-01", now=T0 + 120), 0)
        self.assertEqual(self.item("Q-1205-03")["follow"], "Q-1205-01")
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "x", "--follow", "Q-1205-77"), 3)
        rows = [dict(zip(queues.QA_HEADER, r)) for r in queues.qa_rows(queues.load(queues.QA))]
        self.assertEqual([(r["번호"], r["상태"], r["답함"]) for r in rows],
                         [("Q-1205-03", "접수", "아니오"), ("Q-1205-02", "change 로 옮김", "아니오"), ("Q-1205-01", "답함", "예")])
        self.assertEqual((rows[0]["받은 곳"], rows[0]["이어진 번호"], rows[1]["관련"], rows[2]["관련"], rows[2]["해석"], rows[2]["분류"]),
                         ("채팅", "Q-1205-01", "change board/tidy", "커밋 5b7856e", "운영 반영 확인", "질문"))
        self.t("qa", "list", "--open")
        self.assertEqual(len(self.t.out[0].splitlines()), 1)

    def test_refuses_secrets(self):
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "이 키 써도 돼? AIzaSyA1234567890abcdefghijklmnopqrstuv"), 4)
        self.assertEqual(queues.load(queues.QA)["items"], {})
        self.t("qa", "new", "--kind", "질문", "--text", "무엇")
        self.assertEqual(self.t("qa", "answer", "Q-1205-01", "--answer", "담당자 a.b@example.com 에게"), 4)
        self.assertEqual(self.item("Q-1205-01")["status"], "접수")

    def test_events_ack_followup_reclass(self):
        self.t("qa", "new", "--kind", "질문", "--text", "반영됐니?\n둘째 줄")
        self.t("qa", "new", "--kind", "질문", "--text", "아직 답 없음")
        self.t("qa", "answer", "Q-1205-01", "--answer", "네")
        rows = [ev("qa-ack", "Q-1205-02", at=AT),                          # 아직 답하지 않음
                ev("qa-followup", "Q-1205-01", "  ", at=AT),               # 글 필수
                ev("qa-ack", "Q-1205-09", at=AT),
                ev("qa-ack", "notes/x", at=AT),
                ev("qa-ack", "Q-1205-01", who="nobody@example.invalid", at=AT),
                ev("qa-ack", "Q-1205-01", who="ux@example.invalid", at=AT)]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], ["거절: 아직 답하지 않음(접수)", events.NO_FOLLOWUP, "실패: 모르는 번호", "모르는 번호",
                                                "거절: 역할 없음(po 또는 uiux 또는 architect)", "확인함 — 반영됐니?"])
        it = self.item("Q-1205-01")
        self.assertEqual((it["status"], it["ackAt"], it["ackBy"]), ("확인함", AT, "민서"))
        [line] = self.inbox()
        self.assertEqual(line, {"at": "2026-12-05T21:00:00+09:00", "kind": "qa-ack", "key": "Q-1205-01", "status": "확인함",
                                "result": "확인함 — 반영됐니?", "cls": "질문", "request": "반영됐니?", "by": "민서", "sentAt": AT})
        rows += [ev("qa-ack", "Q-1205-01", at="2026-12-05T21:20:00+09:00"),
                 ev("qa-followup", "Q-1205-01", "배포 시각도 알려 줘요", at="2026-12-05T21:21:00+09:00"),
                 ev("qa-reclass", "Q-1205-02", "기능으로 만들어 주세요", at="2026-12-05T21:22:00+09:00"),
                 ev("qa-followup", "Q-1205-02", "더", at="2026-12-05T21:23:00+09:00")]
        self.round(rows, T0 + 60)
        self.assertEqual([r[6] for r in rows[6:]], ["거절: 이미 확인함(12-05 21:10)", events.RESULT_FOLLOWUP, events.RESULT_RECLASS,
                                                    "거절: 아직 답하지 않음(접수) — 답을 받은 뒤 다시 묻기"])
        lines = self.inbox()[1:]
        self.assertEqual([(x["kind"], x["key"], x.get("text")) for x in lines],
                         [("qa-followup", "Q-1205-01", "배포 시각도 알려 줘요"), ("qa-reclass", "Q-1205-02", "기능으로 만들어 주세요")])
        self.assertEqual(self.item("Q-1205-02")["status"], "접수")    # 바꾸기는 오케스트레이터가(to-change)
        self.t("qa", "to-change", "Q-1205-02", "--change", "board/x")
        rows.append(ev("qa-reclass", "Q-1205-02", at="2026-12-05T21:30:00+09:00"))
        self.round(rows, T0 + 120)
        self.assertEqual(rows[-1][6], "거절: 이미 change 로 옮김(board/x)")

    def test_failed_simple_task_can_be_acked_or_asked_again(self):
        """(Q-1229-06) 못 한 단순 작업은 보드에서 까닭을 확인하거나 다시 요청한다. 질문 · 마케팅의 「못 함」은 그대로 거절."""
        self.t("qa", "new", "--kind", "단순작업", "--text", "기록 내려받기")
        self.t("qa", "new", "--kind", "질문", "--text", "왜 느려?")
        for n in ("Q-1205-01", "Q-1205-02"):
            self.t("qa", "fail", n, "--result", "기록이 없음")
        rows = [ev("qa-followup", "Q-1205-01", "남은 것만이라도", at=AT), ev("qa-ack", "Q-1205-01", at="2026-12-05T21:11:00+09:00"),
                ev("qa-ack", "Q-1205-02", at=AT)]
        self.round(rows)
        self.assertEqual([r[6] for r in rows], [events.RESULT_FOLLOWUP, "확인함 — 기록 내려받기", "거절: 아직 답하지 않음(못 함)"])
        self.assertEqual((self.item("Q-1205-01")["status"], self.item("Q-1205-01")["answer"]), ("확인함", "기록이 없음"))

    def test_from_request_links_propose_row(self):
        rows = [ev("propose", "auto", "review=none hint=question\n\napp #231 운영 반영됐어?", at=AT)]
        self.round(rows)
        self.assertEqual(rows[0][6], events.RESULT_AUTO)
        [line] = self.inbox()
        self.assertEqual((line["hint"], line["text"]), ("question", "app #231 운영 반영됐어?"))
        fp = line["fp"]
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", "x", "--from-request", "f" * 40), 3)
        self.assertEqual(queues.load(queues.QA)["items"], {})
        self.assertEqual(self.t("qa", "new", "--kind", "질문", "--text", line["text"], "--from-request", fp), 0)
        self.assertEqual(self.item("Q-1205-01")["source"], "대시보드")
        self.round(rows, T0 + 60)
        self.assertEqual(rows[0][6], "질문 Q-1205-01 으로 접수")

    def test_qa_sheet_round_trip(self):
        self.repos = self.repos[:1]
        client = H.FakeSheets()
        with H.FakeGh(self.root, {"live": {}}):
            self.t("qa", "new", "--kind", "단순작업", "--text", "보드 정리해 줘")
            self.t("qa", "new", "--kind", "질문", "--text", "구조 설명", now=T0 + 30)
            self.t("qa", "answer", "Q-1205-02", "--answer", "그림과 함께", now=T0 + 40)
            run_once(self.repos, sheet_client=client, log=self.logs.append, now=T0 + 50)
            self.assertEqual([(r["번호"], r["분류"], r["상태"], r["답함"]) for r in tab(client, TAB_QA)],
                             [("Q-1205-01", "단순 작업", "접수", "아니오"), ("Q-1205-02", "질문", "답함", "예")])
            client.append_event(AT, "po@example.invalid", "Q-1205-02", "qa-ack", "")
            run_once(self.repos, sheet_client=client, log=self.logs.append, now=T0 + 110)
            self.assertEqual(tab(client, TAB_QA)[1]["상태"], "확인함")
            self.assertEqual(tab(client, TAB_QA)[1]["확인한 때"], AT)


class ProposeHintTest(unittest.TestCase):
    def test_hint_token(self):
        p = events.parse_propose("review=none hint=task\n\n보드 정리")
        self.assertEqual((p["review"], p["hint"], p["text"]), (False, "task", "보드 정리"))
        p = events.parse_propose("review=plan\n\n글")
        self.assertEqual(p["hint"], None)
        # 약속 낱말이 아닌 것이 섞이면 첫 줄도 글
        p = events.parse_propose("review=none 그리고\n\n글")
        self.assertEqual((p["hint"], p["text"]), (None, "review=none 그리고\n\n글"))
        p = events.parse_propose(propose_text("글", "none").replace("review=none", "hint=question review=none"))
        self.assertEqual((p["hint"], p["text"]), ("question", "글"))


if __name__ == "__main__":
    unittest.main()
