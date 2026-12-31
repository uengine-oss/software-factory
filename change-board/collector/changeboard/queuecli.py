"""(v1.8) 오케스트레이터 도구 — tools/ask.py(승인 요청)와 tools/qa.py(질문)의 명령. 저장 · 잠금 · 깨우기는 queues.py 하나를 함께 쓴다.

종료 코드: 0 됨 · 2 인자가 틀림 · 3 번호가 없거나 지금 상태로는 못 함 · 4 비밀값 · 토큰 · 메일 · 전화 꼴이 보여 받지 않음.
글은 그대로 저장한다(뜻을 읽지 않음). 수집기는 회차마다 asks.json · qa.json 을 시트 「승인 요청」 · 「질문」 탭으로 비춘다 —
도구는 바꾼 뒤 수집기를 한 번 깨워(launchctl kickstart, -k 없이) 곧바로 시트에 보이게 한다.
"""
import argparse
import os
import sys
import time

from . import events, feedback, questions, queues, returns
from .core import iso

ASK_EPILOG = """본문 견본(네 줄 — 마크다운):
%s

예) ask.py new --title "홈페이지 push — 블로그 글 하나" --kind push --change app/blog-post --body-file /tmp/ask.md
    ask.py list --open
    ask.py answer A-1207-01 --decision 승인 --by chat              (사람이 채팅으로 답했을 때)
    ask.py done A-1207-01 --result "push 함 · 5b7856e"            (답을 받아 처리한 뒤)
    ask.py fail A-1207-01 --result "충돌 — main 합친 뒤 다시 물음"
    ask.py cancel A-1207-01 --reason "다른 길로 함"
    ask.py new --title "홍보 미리 보기 — 홈페이지에 올릴까요" --kind push --qa Q-1207-03 --body-file /tmp/ask.md
                                                                   ((v1.9) 마케팅 항목에 걸기 — change 는 그 항목에서)

(v1.31) 안을 골라 답하는 물음 — 작업자는 progress_report.py question 으로, 오케스트레이터는 여기서 같은 인자로 올린다:
    ask.py new --kind decide --change notes/x --title "저장 자리" --body-file /tmp/b.md --reversible \\
        --option "회사 DB | 이미 백업함 | 표가 늘어남" --option "새 DB | 섞이지 않음 | 관리할 것이 늘어남" --recommend 1
    ask.py answer A-1207-01 --decision 고름 --pick 1 --pick 2 --by chat     (결정마다 하나씩 · 모두 추천안이면 --recommended)
    ask.py hold A-1207-01                                          (추천안으로 자동 진행하지 말고 기다리기)
    ask.py change A-1207-01 --pick 2 --text "까닭"                  (자동으로 정한 것을 다른 안으로 — 그 change 의 피드백으로 감)

비밀값 · 토큰 · 메일 주소 · 전화번호 꼴이 보이면 받지 않는다(종료 코드 4).""" % queues.ASK_TEMPLATE

QA_EPILOG = """분류는 오케스트레이터가 접수할 때 정한다 — 질문(현황 조사 · 구현 설명 · 반영 확인처럼 답만) · 단순작업(보드 · 대시보드 · 내 도구 ·
정리처럼 OpenSpec 없이 main 에서 바로). 제품 기능이면 질문이 아니라 change(new-change.sh)로 만든다.

예) qa.py new --kind 질문 --text-file /tmp/q.md --interpret "운영에 #231 이 반영됐는지" --from-request <inbox 의 propose fp>
    qa.py start Q-1207-01
    qa.py answer Q-1207-01 --answer-file /tmp/a.md --links "커밋 5b7856e · https://…"
    qa.py to-change Q-1207-01 --change app/<이름>                 (질문이 실제로는 기능 요청이었을 때)
    qa.py new --kind 질문 --text-file /tmp/q2.md --follow Q-1207-01  (대시보드 「다시 묻기」 — 이어진 질문)
    qa.py list --open

(v1.9) 마케팅 · 홍보 — 대시보드 「마케팅 · 홍보 진행」이면 수집기가 분류 「마케팅」 항목을 만들고 inbox 에 marketing 한 줄(qa 번호):
    qa.py start Q-1207-03
    (auto=false 면) ask.py new --kind push --qa Q-1207-03 --title "…" --body-file /tmp/ask.md   → 답(answer inbox) 승인 뒤 올림
    qa.py answer Q-1207-03 --answer-file /tmp/done.md --links "https://example.com/… · 커밋 5b7856e"
    qa.py fail Q-1207-03 --result "까닭"                                (못 함 — 대시보드에서 다시 요청할 수 있음)
    qa.py new --kind 마케팅 --change app/<이름> --text "…"             (채팅으로 받은 홍보 요청)"""


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def _read_file(path, what):
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Fail(2, "%s 파일을 읽지 못함: %s" % (what, e.strerror or e))


def _text(a, inline, path, what, required=True):
    t = getattr(a, inline, None)
    if getattr(a, path, None):
        t = _read_file(getattr(a, path), what)
    t = (t or "").strip()
    if required and not t:
        raise Fail(2, "%s 이(가) 비었음" % what)
    return t


def _refuse(*texts):
    r = queues.refuse_sensitive(*texts)
    if r:
        raise Fail(4, r)


class Runner:
    def __init__(self, run=None, now=None, out=None, err=None):
        self.run = run
        self.now = now
        self.out = out or (lambda s: print(s))
        self.err = err or (lambda s: print(s, file=sys.stderr))

    def t(self):
        return self.now or time.time()

    def kick(self):
        ok, msg = queues.kickstart(self.run)
        self.err(msg)

    def main(self, fn, argv):
        try:
            return fn(self, argv) or 0
        except Fail as e:
            self.err(str(e))
            return e.code


# ---- ask.py ------------------------------------------------------------------------------------------

def _pick_args(p):
    p.add_argument("--pick", action="append", type=int, default=[], metavar="N", help="고른 안의 차례(결정마다 하나씩 · 0 은 --text 로 답함)")
    p.add_argument("--recommended", action="store_true", help="모두 추천안으로")


def _picks(a, item, text):
    try:
        picks = questions.recommended(item) if a.recommended else a.pick
        if not picks:
            raise questions.Bad("추천이 없는 결정이 있음 — --pick 으로" if a.recommended else "--pick 이 필요(결정마다 하나씩)")
        return questions.parse_picks(item, ",".join(map(str, picks)), text)
    except questions.Bad as e:
        raise Fail(2, str(e))


def _ask_parser():
    ap = argparse.ArgumentParser(prog="ask.py", description="(change 보드 v1.8) 승인 요청 — 오케스트레이터가 하기 전에 사람에게 묻기",
                                 epilog=ASK_EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="새 승인 요청 — 번호(A-MMDD-NN)를 출력", epilog=ASK_EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--title", required=True, help="한 줄 제목")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--body", help="본문(마크다운) — 무엇을 · 왜 · 영향(어디가 바뀌나) · 되돌리는 법")
    g.add_argument("--body-file", help="본문 파일(마크다운)")
    p.add_argument("--change", help="걸린 change key(<저장소 약칭>/<이름>) — 대시보드에서 그 change 로 이어지고, 답은 그 record.md 에도")
    p.add_argument("--kind", default="other", choices=queues.ASK_KINDS, help="종류(기본 other)")
    p.add_argument("--role", default="PO", help="답할 역할: PO(기본) · UI/UX · 아키텍트")
    p.add_argument("--from", dest="source", default=queues.DEFAULT_FROM, help="올린 쪽(역할 이름 — 계정 이름은 쓰지 않음, 기본 오케스트레이터)")
    p.add_argument("--qa", help="(v1.9) 걸린 질문 큐 항목(Q-MMDD-NN — 마케팅 미리 보기 승인) — 대시보드에서 그 홍보가 「미리 보기」로 보임")
    p.add_argument("--private", action="store_true", help="걸린 change 의 record.md 에는 번호만 남긴다(제목 · 안 · 답 글은 보드에만) — 공개 저장소의 보안 물음 · 고객에게 비공개인 물음. 대시보드의 저널에도 싣지 않는다")
    questions.add_args(p)
    p = sub.add_parser("list", help="번호 · 답 · 처리 · 제목")
    p.add_argument("--open", action="store_true", help="답 기다림 · 답을 받고 아직 처리 대기만")
    p = sub.add_parser("answer", help="사람이 채팅으로 답했을 때 기록(대시보드 답과 같은 기록 · inbox 줄)")
    p.add_argument("id")
    p.add_argument("--decision", required=True, help="승인 · 거절 · 의견 · 고름(approve · reject · comment · choose 도 됨)")
    _pick_args(p)
    p.add_argument("--text", default="", help="답 글(의견이면 필수)")
    p.add_argument("--by", required=True, choices=["chat"], help="chat(채팅으로 받은 답)")
    p = sub.add_parser("hold", help="추천안으로 자동 진행하지 않고 답을 기다리기(채팅으로 받은 말)")
    p.add_argument("id")
    p = sub.add_parser("change", help="자동으로 정한 것을 다른 안으로(채팅으로 받은 말) — 그 change 의 피드백으로 감")
    p.add_argument("id")
    _pick_args(p)
    p.add_argument("--text", default="", help="까닭 · 덧붙일 말")
    for name, h in (("done", "처리함 — 한 일 · 커밋 · 주소"), ("fail", "못 함 — 까닭")):
        p = sub.add_parser(name, help=h)
        p.add_argument("id")
        p.add_argument("--result", required=True)
    p = sub.add_parser("cancel", help="더는 필요 없음(답 기다리는 요청만)")
    p.add_argument("id")
    p.add_argument("--reason", required=True)
    return ap


DECISION_IN = dict(queues.DECISIONS, choose=queues.PICKED, **{v: v for v in queues.DECISION_KO})


def _ask(r, argv):
    a = _ask_parser().parse_args(argv)
    if a.cmd == "new":
        title = (a.title or "").strip()
        if not title or "\n" in title:
            raise Fail(2, "--title 은 빈 칸이 아닌 한 줄")
        body = _text(a, "body", "body_file", "본문")
        if len(body) > queues.BODY_MAX:
            raise Fail(2, "본문이 너무 김(%d자 — %d자까지)" % (len(body), queues.BODY_MAX))
        change = (a.change or "").strip()
        if change and not queues.KEY_RE.match(change):
            raise Fail(2, "--change 는 <저장소 약칭>/<change 이름>")
        role = queues.role_key(a.role)
        if not role:
            raise Fail(2, "--role 은 PO · UI/UX · 아키텍트")
        qnum = (a.qa or "").strip()
        if qnum and not queues.QA_ID.match(qnum):
            raise Fail(2, "--qa 는 Q-MMDD-NN")
        _refuse(title, body, change, a.source)
        wt = queues.snapshot_worktree(change) if change else None
        try:
            extra = questions.fields(a, a.kind, os.path.join(wt, "openspec", "changes", change.partition("/")[2]) if wt else None, title)
        except questions.Bad as e:
            raise Fail(2, str(e))
        with queues.locked():
            data = queues.load(queues.ASKS)
            qdata = q = None
            if qnum:                                    # (v1.9) 질문 큐 항목에 건다(그 항목의 change 를 이어받음)
                qdata = queues.load(queues.QA)
                q = _qa_item(qdata, qnum)
                if q.get("status") not in queues.QA_OPEN:
                    raise Fail(3, "답을 기다리는(접수 · 답하는 중) 항목에만 걸 수 있음(지금: %s)" % q.get("status"))
                change = change or q.get("change") or ""
            made = True
            if extra:
                try:
                    item, made = questions.post(data, title, body, change, extra, kind=a.kind, role=role, source=a.source, now=r.t())
                except questions.Bad as e:
                    raise Fail(3, str(e))
            else:
                item = queues.new_ask(data, title, body, change=change, kind=a.kind, role=role, source=a.source, now=r.t())
            if a.private and not item.get("private"):
                item["private"] = True
            if q is not None:
                item["qa"] = qnum
                q["ask"] = item["id"]
                if q.get("status") == queues.QS_NEW:
                    q.update(status=queues.QS_WORK, startedAt=iso(r.t()))
                queues.save(queues.QA, qdata)
            queues.save(queues.ASKS, data)
        r.out(item["id"])
        if not made:
            r.err("같은 물음이 이미 기다림 — 새로 만들지 않음")
        if change and change in queues.load_holds():
            r.err("보류 중인 change — 재생하면 승인 요청 목록에 보임")
        r.kick()
        return 0
    if a.cmd == "list":
        data, qdata, holds = queues.load(queues.ASKS), queues.load(queues.QA), queues.load_holds()
        rows = []
        for it in sorted(data["items"].values(), key=lambda x: (x.get("at") or "", x["id"]), reverse=True):
            if a.open and not (it.get("answer") == queues.WAIT or queues.to_handle(it)):
                continue
            on = queues.ask_change(it, qdata)
            held = queues.held_by(it, holds, qdata) if it.get("answer") == queues.WAIT or queues.to_handle(it) else ""
            rows.append("%s  %-4s  %-4s  %s%s%s" % (it["id"], it.get("answer"), it.get("handled"), it.get("title"), ("  [%s]" % on) if on else "",
                                                   ("  (보류 중 — 재생하면 %s)" % ("다시 보임" if it.get("answer") == queues.WAIT else "이어서 처리")) if held else ""))
        r.out("\n".join(rows) if rows else "(없음)")
        return 0
    num = a.id.strip()
    if not queues.ASK_ID.match(num):
        raise Fail(2, "번호는 A-MMDD-NN")
    if a.cmd == "answer":
        dec = DECISION_IN.get(a.decision.strip())
        if not dec:
            raise Fail(2, "--decision 은 승인 · 거절 · 의견 · 고름")
        if (a.pick or a.recommended) and dec != queues.PICKED:
            raise Fail(2, "--pick · --recommended 는 --decision 고름 과 함께")
        text = (a.text or "").strip()
        if dec == "의견" and not text:
            raise Fail(2, "의견은 --text 가 필요")
        _refuse(text)
        with queues.locked():
            data = queues.load(queues.ASKS)
            item = data["items"].get(num)
            if not item:
                raise Fail(3, "모르는 번호: %s" % num)
            refusal = queues.answer_refusal(item)
            if refusal:
                raise Fail(3, refusal)
            if item.get("origin") == "opinion":      # (v1.47) 권한자의 승인을 도구가 대신 적지 못하게 — 답한 사람을 시트 계정으로 확인한다
                raise Fail(3, "의견에서 온 승인 요청은 권한자가 대시보드에서 답함")
            if dec == queues.PICKED:
                questions.choose(item, _picks(a, item, text), text, "채팅", "chat", iso(r.t()))
            else:
                queues.apply_answer(item, dec, text, "채팅", "chat", iso(r.t()))
            queues.save(queues.ASKS, data)
        path = None
        if item.get("change"):
            try:
                path = queues.write_record_line(queues.snapshot_worktree(item["change"]), item["change"], queues.ask_record_line(item))
            except OSError:
                path = None
        queues.append_inbox([queues.answer_inbox(item, r.t(), "chat", path=path, held=True if queues.held_by(item, queues.load_holds(), queues.load(queues.QA)) else None)])
        r.out(queues.answer_result(item))
        r.kick()
        return 0
    if a.cmd == "hold":
        with queues.locked():
            data = queues.load(queues.ASKS)
            item = data["items"].get(num)
            if not item:
                raise Fail(3, "모르는 번호: %s" % num)
            if queues.answer_refusal(item) or questions.auto_block(item) not in (None, "paused"):
                raise Fail(3, queues.answer_refusal(item) or "자동으로 진행하지 않는 요청")
            item["wait"] = {"at": iso(r.t()), "by": "채팅"}
            queues.save(queues.ASKS, data)
        r.out("자동 진행 멈춤 — %s" % item["title"])
        r.kick()
        return 0
    if a.cmd == "change":
        text = (a.text or "").strip()
        _refuse(text)
        with events.ActionsLock(), queues.locked():     # 차례는 수집기와 같게(ActionsLock 먼저)
            data = queues.load(queues.ASKS)
            item = data["items"].get(num)
            if not item:
                raise Fail(3, "모르는 번호: %s" % num)
            try:
                say = questions.change(item, _picks(a, item, text), text, "채팅", iso(r.t()))
            except questions.Bad as e:
                raise Fail(3, str(e))
            key = item["change"]
            snap = queues.snapshot_change(key) or {}
            stage = snap.get("stage")
            path, result, add = feedback.plan(key, key.partition("/")[2], (snap.get("where") or {}).get("worktree"), say, iso(r.t()),
                                              ended_stage=stage if stage in feedback.END_STAGES else None)
            extra = {}
            if snap and stage not in feedback.END_STAGES and returns.take_direct(
                    snap, path, result != feedback.RESULT_RECORD, iso(r.t()), "채팅", "%s#%d" % (num, len(item["changed"])), r.t()):
                extra["returned"] = True
                result += events.RETURNED if stage != snap["stage"] else ""
            feedback.append(path, add)
            queues.append_inbox([dict({"at": iso(r.t()), "kind": "feedback", "key": key, "status": "받음", "result": result, "text": say, "path": path, "via": "chat"}, **extra)])
            queues.save(queues.ASKS, data)          # 피드백을 보낸 뒤에 — 사이에 꺼지면 다시 부르면 된다
        r.out("바꿈 — %s" % item["title"])
        r.kick()
        return 0
    if a.cmd in ("done", "fail"):
        result = (a.result or "").strip()
        if not result:
            raise Fail(2, "--result 가 비었음")
        _refuse(result)
        with queues.locked():
            data = queues.load(queues.ASKS)
            item = data["items"].get(num)
            if not item:
                raise Fail(3, "모르는 번호: %s" % num)
            if item.get("answer") not in queues.DECISION_KO:
                raise Fail(3, "아직 답이 없음(%s) — 필요 없어졌으면 cancel" % item.get("answer"))
            # 못 함 → 처리함만 허용(막혔던 일을 다시 해서 됐을 때). 그 밖의 두 번째 처리 결과는 막는다.
            retried = a.cmd == "done" and item.get("handled") == queues.HANDLE_FAIL
            if item.get("handled") != queues.HANDLE_WAIT and not retried:
                raise Fail(3, "이미 처리 결과가 있음(%s · %s)" % (item.get("handled"), queues.short_time(item.get("handledAt"))))
            item.update(handled=queues.HANDLE_DONE if a.cmd == "done" else queues.HANDLE_FAIL, result=result, handledAt=iso(r.t()))
            queues.save(queues.ASKS, data)
        r.out("%s %s" % (num, item["handled"]))
        r.kick()
        return 0
    # cancel
    reason = (a.reason or "").strip()
    if not reason:
        raise Fail(2, "--reason 이 비었음")
    _refuse(reason)
    with queues.locked():
        data = queues.load(queues.ASKS)
        item = data["items"].get(num)
        if not item:
            raise Fail(3, "모르는 번호: %s" % num)
        if item.get("answer") != queues.WAIT:
            raise Fail(3, "답을 기다리는 요청만 취소함(지금: %s)" % item.get("answer"))
        if item.get("origin") == "opinion":
            raise Fail(3, "의견에서 온 승인 요청은 권한자가 답해야 닫힘 — 도구로 취소하지 않음")
        item.update(answer=queues.CANCELLED, handled=queues.HANDLE_NONE, result="취소: " + reason, handledAt=iso(r.t()))
        queues.save(queues.ASKS, data)
    r.out("%s 취소" % num)
    r.kick()
    return 0


# ---- qa.py -------------------------------------------------------------------------------------------

def _qa_parser():
    ap = argparse.ArgumentParser(prog="qa.py", description="(change 보드 v1.8) 질문 · 단순 작업 — OpenSpec 없이 답만 하는 요청",
                                 epilog=QA_EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="새 질문 — 번호(Q-MMDD-NN)를 출력")
    p.add_argument("--kind", required=True, help="질문 · 단순작업 · (v1.9) 마케팅")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--text-file", help="요청 원문 파일")
    g.add_argument("--text", help="요청 원문")
    p.add_argument("--interpret", default="", help="해석 한 줄")
    p.add_argument("--from-request", help="대시보드 새 요청(inbox 의 propose 줄 fp) — 그 줄의 처리 결과가 「질문 Q-… 으로 접수」")
    p.add_argument("--source", choices=queues.QA_SOURCES, help="받은 곳(기본: --from-request 면 대시보드, 아니면 채팅)")
    p.add_argument("--follow", help="이어진 번호(대시보드 「다시 묻기」로 이어 물은 앞 질문)")
    p.add_argument("--change", help="(v1.9 마케팅) 홍보할 change(<저장소 약칭>/<이름>) — 마케팅이면 필수")
    p = sub.add_parser("start", help="상태 「답하는 중」")
    p.add_argument("id")
    p = sub.add_parser("answer", help="답 — 상태 「답함」 · 답함=예")
    p.add_argument("id")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--answer-file", help="답(마크다운) 파일")
    g.add_argument("--answer", help="답(마크다운)")
    p.add_argument("--links", default="", help="관련(커밋 · 주소 …)")
    p = sub.add_parser("fail", help="(v1.9) 못 함 — 까닭(접수 · 답하는 중에서). 마케팅이면 대시보드에서 다시 요청할 수 있다")
    p.add_argument("id")
    p.add_argument("--result", required=True, help="까닭")
    p = sub.add_parser("to-change", help="change 로 옮김(질문이 실제로는 기능 요청이었을 때)")
    p.add_argument("id")
    p.add_argument("--change", required=True, help="<저장소 약칭>/<change 이름>")
    p = sub.add_parser("list", help="번호 · 분류 · 상태 · 요청 첫 줄")
    p.add_argument("--open", action="store_true", help="답 기다림(접수 · 답하는 중)만")
    return ap


def _qa_item(data, num):
    if not queues.QA_ID.match(num or ""):
        raise Fail(2, "번호는 Q-MMDD-NN")
    item = data["items"].get(num)
    if not item:
        raise Fail(3, "모르는 번호: %s" % num)
    return item


def _qa(r, argv):
    from . import events
    a = _qa_parser().parse_args(argv)
    if a.cmd == "new":
        cls = queues.QA_CLASSES.get((a.kind or "").strip())
        if not cls:
            raise Fail(2, "--kind 는 질문 · 단순작업 · 마케팅")
        mk = (a.change or "").strip()
        if cls == queues.MK_CLASS and not queues.KEY_RE.match(mk):
            raise Fail(2, "마케팅은 --change <저장소 약칭>/<이름> 이 필요")
        if mk and cls == queues.QA_CLASSES["단순작업"]:
            raise Fail(2, "--change 는 마케팅 · 질문에만(질문을 change 로 옮길 때는 to-change)")
        if mk and not queues.KEY_RE.match(mk):
            raise Fail(2, "--change 는 <저장소 약칭>/<이름>")
        text = _text(a, "text", "text_file", "요청 원문")
        if len(text) > queues.BODY_MAX:
            raise Fail(2, "요청 원문이 너무 김(%d자 — %d자까지)" % (len(text), queues.BODY_MAX))
        _refuse(text, a.interpret)
        fp = (a.from_request or "").strip().lower()
        if fp and not events.request_known(fp):
            raise Fail(3, "이 맥의 기록에 그 지문의 새 요청(propose) 줄이 없음")
        follow = (a.follow or "").strip()
        with queues.locked():
            data = queues.load(queues.QA)
            if follow:
                prev = _qa_item(data, follow)
                if not mk and cls == queues.QA_CLASSES["질문"] and prev.get("class") == cls and prev.get("status") != queues.QS_MOVED:
                    mk = prev.get("change") or ""      # (v1.25) change 카드에서 한 질문의 다시 묻기는 같은 change 에 이어 둔다
            if mk:
                refusal = queues.marketing_refusal(queues.marketing_of(data, mk))
                if refusal:
                    raise Fail(3, refusal)
            item = queues.new_qa(data, cls, text, interpret=a.interpret, source=a.source or ("대시보드" if fp else "채팅"),
                                 follow=follow, from_request=fp, now=r.t(), change=mk)
            queues.save(queues.QA, data)
        if fp:
            events.link_request_qa(fp, item["id"], cls, now=r.t())
        r.out(item["id"])
        r.kick()
        return 0
    if a.cmd == "list":
        data = queues.load(queues.QA)
        rows = []
        for it in sorted(data["items"].values(), key=lambda x: (x.get("at") or "", x["id"]), reverse=True):
            if a.open and it.get("status") not in queues.QA_OPEN:
                continue
            rows.append("%s  %-5s  %-8s  %s%s%s" % (it["id"], it.get("class"), it.get("status"), queues.first_line(it.get("text"), 80),
                                                   ("  ← %s" % it["follow"]) if it.get("follow") else "",
                                                   ("  [%s%s]" % (it["change"], (" · " + it["ask"]) if it.get("ask") else ""))
                                                   if it.get("change") and it.get("status") != queues.QS_MOVED else ""))
        r.out("\n".join(rows) if rows else "(없음)")
        return 0
    num = (a.id or "").strip()
    if a.cmd == "answer":
        answer = _text(a, "answer", "answer_file", "답")
        if len(answer) > queues.BODY_MAX:
            raise Fail(2, "답이 너무 김(%d자 — %d자까지)" % (len(answer), queues.BODY_MAX))
        _refuse(answer, a.links)
    if a.cmd == "to-change":
        ch = (a.change or "").strip()
        if not queues.KEY_RE.match(ch):
            raise Fail(2, "--change 는 <저장소 약칭>/<change 이름>")
    if a.cmd == "fail":
        reason = (a.result or "").strip()
        if not reason:
            raise Fail(2, "--result 가 비었음")
        _refuse(reason)
    with queues.locked():
        data = queues.load(queues.QA)
        item = _qa_item(data, num)
        st = item.get("status")
        if a.cmd == "start":
            if st == queues.QS_WORK:
                r.out("%s 이미 답하는 중" % num)
                return 0
            if st != queues.QS_NEW:
                raise Fail(3, "접수 상태에서만(지금: %s)" % st)
            item.update(status=queues.QS_WORK, startedAt=iso(r.t()))
        elif a.cmd == "answer":
            if st not in (queues.QS_NEW, queues.QS_WORK, queues.QS_ANSWERED):
                raise Fail(3, "답할 수 없는 상태(%s)" % st)
            item.update(status=queues.QS_ANSWERED, answer=answer, answeredAt=iso(r.t()), links=queues.one_line(a.links, 500))
        elif a.cmd == "fail":
            if st not in queues.QA_OPEN:
                raise Fail(3, "접수 · 답하는 중에서만(지금: %s)" % st)
            item.update(status=queues.QS_FAILED, answer=reason, answeredAt=iso(r.t()))
        else:
            if item.get("class") == queues.MK_CLASS:
                raise Fail(3, "마케팅 항목은 change 로 옮기지 않음")
            if st == queues.QS_MOVED:
                raise Fail(3, "이미 change 로 옮김(%s)" % item.get("change"))
            item.update(status=queues.QS_MOVED, change=ch, movedAt=iso(r.t()))
        queues.save(queues.QA, data)
    r.out("%s %s" % (num, item["status"]))
    r.kick()
    return 0


def ask_main(argv=None, **kw):
    return Runner(**kw).main(_ask, sys.argv[1:] if argv is None else argv)


def qa_main(argv=None, **kw):
    return Runner(**kw).main(_qa, sys.argv[1:] if argv is None else argv)
