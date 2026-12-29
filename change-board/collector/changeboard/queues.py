"""(v1.8) 오케스트레이터와 사람 사이의 두 줄 — 「승인 요청」(A-MMDD-NN · tools/ask.py)과 「질문」(Q-MMDD-NN · tools/qa.py).

한 모듈, 방향만 다르다.
  · 승인 요청: 오케스트레이터가 하기 전에 묻는다(push · 병합 · 배포 · 운영 SQL · 지우기 · 결정) → 사람이 대시보드(answer 사건)나
    채팅(ask.py answer --by chat)으로 승인 · 거절 · 의견 → 수집기가 inbox 에 한 줄 → 오케스트레이터가 이어서 하고 done · fail 로 남긴다.
  · 질문: 사람이 대시보드 「새 요청」으로 묻는다 → 오케스트레이터(모델)가 질문 · 단순 작업으로 나눠 qa.py new 로 올리고 답한다
    → 사람이 확인함(qa-ack) · 다시 묻기(qa-followup) · change 로 바꾸기(qa-reclass).
같은 것: 저장(상태 폴더의 asks.json · qa.json — 잠금 queues.lock 을 잡고 임시 파일에 쓴 뒤 바꿔 넣음) · 그날 순번(한국 시각) ·
비밀값 · 토큰 · 메일 · 전화 꼴 거절(textutil.sensitive_kinds — 가림 꼴 그대로) · 수집기 깨우기(launchctl kickstart, -k 없이 — 도는
회차를 죽이지 않게) · 시트 탭 줄(답 기다림이 위, 새것 먼저) · inbox 한 줄.
뜻은 읽지 않는다 — 분류(질문 · 단순 작업 · change)는 오케스트레이터가 하고, 사람의 답 글은 그대로 전한다.
(v1.9) 마케팅 · 홍보: 「종료」 change 의 홍보 진행 · 안 함(대시보드 marketing · marketing-skip 사건)도 질문 큐의 한 항목(분류 「마케팅」,
change 연결)으로 둔다 — 작업 트리가 지워져도 상태가 남는다. 오케스트레이터는 qa.py start → (자동이 아니면 ask.py new --qa 로
미리 보기 승인 요청) → qa.py answer(만든 것 · 주소) 또는 qa.py fail(까닭).
"""
import contextlib
import json
import os
import re
import subprocess
import tempfile
import time

from . import config, filelock, roles, textutil
from .core import iso

ASKS, QA = "asks", "qa"
ASK_ID = re.compile(r"^A-(\d{4})-(\d{2,3})$")
QA_ID = re.compile(r"^Q-(\d{4})-(\d{2,3})$")
KEY_RE = re.compile(r"^[^/\s]+/[^/\s]+$")
TITLE_MAX = 200
BODY_MAX = 20000
CELL_MAX = config.DOC_CELL_MAX

# ---- 승인 요청 ----------------------------------------------------------------------------------------
ASK_KINDS = ("push", "merge", "deploy", "sql", "delete", "decide", "other")
ASK_KIND_KO = {"push": "push", "merge": "병합", "deploy": "배포", "sql": "운영 SQL", "delete": "지우기", "decide": "결정", "other": "기타"}
WAIT, CANCELLED = "기다림", "취소"
DECISIONS = {"approve": "승인", "reject": "거절", "comment": "의견"}          # answer 사건 글 첫 줄 `decision=<낱말>`
PICKED = "고름"                                                              # (v1.31) 안을 골라 답함(decision=choose · 자동 진행)
DECISION_KO = tuple(DECISIONS.values()) + (PICKED,)
HANDLE_WAIT, HANDLE_DONE, HANDLE_FAIL, HANDLE_NONE = "대기", "처리함", "못 함", "—"
DEFAULT_FROM = "오케스트레이터"
ASK_HEADER = ["번호", "올린 때", "올린 쪽", "change", "종류", "제목", "내용", "답함", "답", "답한 때", "답한 사람", "답 글",
              "처리", "처리 결과", "처리한 때", "답할 역할",
              "고른 것", "자동 진행", "물음 자료"]        # (v1.31 뒤에 덧붙임) 작업자의 물음 — questions.py
# 본문 견본(도움말 · CONTRACT) — 네 줄
ASK_TEMPLATE = "- 무엇을: …\n- 왜: …\n- 영향(어디가 바뀌나): …\n- 되돌리는 법: …"
ROLE_ALIASES = {"po": "po", "pO": "po", "PO": "po", "uiux": "uiux", "UI/UX": "uiux", "ui/ux": "uiux", "UIUX": "uiux",
                "architect": "architect", "아키텍트": "architect", "Architect": "architect"}

# ---- 질문 ---------------------------------------------------------------------------------------------
QA_CLASSES = {"질문": "질문", "단순작업": "단순 작업", "단순 작업": "단순 작업", "마케팅": "마케팅"}   # (v1.9 마케팅)
MK_CLASS = "마케팅"
TASK_CLASS = "단순 작업"
QA_SOURCES = ("대시보드", "채팅")
QS_NEW, QS_WORK, QS_ANSWERED, QS_ACKED, QS_MOVED = "접수", "답하는 중", "답함", "확인함", "change 로 옮김"
QS_SKIPPED, QS_FAILED = "안 함", "못 함"          # (v1.9) 홍보 안 함(사람이 고름) · 못 함(qa.py fail — 작업자가 까닭을 남김)
QA_OPEN = (QS_NEW, QS_WORK)
QA_HEADER = ["번호", "받은 때", "받은 곳", "분류", "요청", "해석", "상태", "답함", "답", "답한 때", "관련", "이어진 번호", "확인한 때",
             "change", "승인 요청"]               # (v1.9 뒤에 덧붙임) 걸린 change(마케팅 · 옮긴 change) · 걸린 승인 요청 번호(ask.py new --qa)
# (v1.9) 마케팅 · 홍보 — 대시보드 확인 창에서 고르는 것(marketing 사건 글 첫 줄 `items=blog,card auto=on|off`)
# (v1.12) tutorial — 그 기능을 다루는 튜토리얼 장(따라 하기 · 화면 그림 · 장 영상)
MK_ITEMS = (("blog", "블로그 글(한 · 영)"), ("card", "메인 페이지 최근 소식 카드"), ("tutorial", "튜토리얼 반영"),
            ("shorts", "쇼츠 영상(세로)"), ("product", "제품 페이지 강조"))
MK_ITEM_KO = dict(MK_ITEMS)
MK_AUTO_KO = {True: "다 되면 홈페이지에 바로 올림", False: "올리기 전에 미리 보기로 승인 요청"}


# ---- 저장 ---------------------------------------------------------------------------------------------

def path_of(name):
    return config.asks_file() if name == ASKS else config.qa_file()


@contextlib.contextmanager
def locked():
    """asks.json · qa.json 을 고치는 동안(도구와 수집기가 함께 잡는다)."""
    config.ensure_dirs()
    with filelock.held(config.queues_lock()):
        yield


def load(name):
    """→ {"version": 1, "items": {번호: {...}}} (없거나 깨졌으면 빈 것)."""
    try:
        with open(path_of(name), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("version", 1)
    if not isinstance(d.get("items"), dict):
        d["items"] = {}
    return d


def save(name, data):
    """임시 파일에 쓰고 바꿔 넣는다(읽는 쪽이 반쯤 쓴 파일을 보지 않게). 0600."""
    path = path_of(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def next_number(prefix, items, now):
    """그날(한국 시각) 순번 → `A-1207-01`. 지운 번호를 다시 쓰지 않게 그날의 가장 큰 번호 + 1."""
    day = iso(now)[5:10].replace("-", "")
    rx = re.compile(r"^%s-%s-(\d{2,3})$" % (re.escape(prefix), day))
    n = max([int(m.group(1)) for m in (rx.match(k) for k in items) if m] or [0]) + 1
    return "%s-%s-%02d" % (prefix, day, n)


def short_time(v):
    """ISO → `12-07 10:21`(처리 결과 글에 쓰는 짧은 꼴)."""
    s = str(v or "")
    return s[5:16].replace("T", " ") if len(s) >= 16 else s


def kickstart(run=None):
    """수집기를 한 번 바로 깨운다 — `launchctl kickstart gui/<uid>/<config.LAUNCHD_LABEL>`(-k 없이: 도는 회차가 있으면
    그대로 두고, 없으면 지금 돈다). 수집기가 올라 있지 않아도 도구는 실패하지 않는다(1분 안에 저절로 돈다). → (참/거짓, 글).
    Linux 는 systemd 사용자 타이머면 `systemctl --user start --no-block`, Windows 는 `schtasks /Run`, crontab 은 깨우지 않는다(scheduler.kick_cmd)."""
    from . import scheduler
    cmd = scheduler.kick_cmd(config.LAUNCHD_LABEL)
    if run is None:
        if os.environ.get("CHANGEBOARD_NO_KICK") == "1":
            return False, "수집기 깨우기 건너뜀(CHANGEBOARD_NO_KICK)"
        run = subprocess.run
    if cmd is None:
        return False, "수집기를 깨우지 않음(이 컴퓨터의 주기 실행은 깨우기가 없음) — 1분 안에 저절로 돎"
    try:
        r = run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
    except Exception as e:   # launchctl 이 없는 곳(시험 · 다른 OS)
        return False, "수집기를 깨우지 못함(%s) — 1분 안에 저절로 돎" % type(e).__name__
    if getattr(r, "returncode", 1) != 0:
        return False, "수집기를 깨우지 못함(종료 코드 %s) — 1분 안에 저절로 돎" % getattr(r, "returncode", "?")
    return True, "수집기를 깨움 — 곧 시트에 보임"


def append_inbox(lines):
    """inbox.jsonl 에 줄을 덧붙인다(수집기 회차와 도구가 함께 쓰는 파일 — O_APPEND 한 번씩)."""
    if not lines:
        return
    path = config.inbox_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with filelock.appending(path):
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            for line in lines:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")


def refuse_sensitive(*texts):
    """비밀값 · 토큰 · 메일 · 전화 꼴이 보이면 거절 글(값은 보이지 않는다), 없으면 None."""
    kinds = []
    for t in texts:
        for k in textutil.sensitive_kinds(t or ""):
            if k not in kinds:
                kinds.append(k)
    if kinds:
        return "거절: %s 꼴이 보임 — 받지 않음(값을 빼고 다시)" % " · ".join(kinds)
    return None


def role_key(v):
    """--role 값(PO · UI/UX · 아키텍트 · po · uiux · architect) → 역할 키, 모르면 None."""
    v = str(v or "").strip()
    return ROLE_ALIASES.get(v) or ROLE_ALIASES.get(v.lower()) or (v.lower() if v.lower() in roles.STAFF_ROLES else None)


def one_line(text, limit=200):
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


def first_line(text, limit=120):
    for ln in str(text or "").splitlines():
        if ln.strip():
            return one_line(ln, limit)
    return ""


# ---- 승인 요청: 바꾸기(도구와 수집기가 함께 쓰는 규칙) ----------------------------------------------------

def new_ask(data, title, body, change=None, kind="other", role="po", source=DEFAULT_FROM, now=None):
    now = now or time.time()
    num = next_number("A", data["items"], now)
    item = {"id": num, "at": iso(now), "from": one_line(source, 40) or DEFAULT_FROM, "change": change or "",
            "kind": kind, "title": one_line(title, TITLE_MAX), "body": body.strip(), "role": role,
            "answer": WAIT, "answeredAt": None, "answeredBy": None, "answerText": "", "via": None,
            "handled": HANDLE_WAIT, "result": "", "handledAt": None}
    data["items"][num] = item
    return item


def ask_change(item, qa=None):
    """승인 요청이 걸린 change — 자기 change 칸, 없으면 걸린 질문(Q-)의 change(질문이 나중에 change 로 이어졌을 때)."""
    if item.get("change") or not item.get("qa"):
        return item.get("change") or ""
    return ((qa or {}).get("items", {}).get(item["qa"]) or {}).get("change") or ""


def held_by(item, holds, qa=None):
    """이 요청을 감추고 있는 보류 중인 change(없으면 ""). 걸린 change 와 걸린 질문(Q-)의 change 를 모두 본다."""
    keys = [item.get("change"), ((qa or {}).get("items", {}).get(item.get("qa")) or {}).get("change")]
    return next((k for k in keys if k and k in holds), "")


def load_holds():
    """holds.json → {key: {...}}. 없거나 못 읽으면 빈 것."""
    try:
        with open(config.holds_file(), encoding="utf-8") as f:
            return json.load(f).get("holds") or {}
    except (OSError, ValueError, AttributeError):
        return {}


def to_handle(item):
    """답은 받았고 작업자가 아직 처리하지 않은 것."""
    return item.get("answer") in DECISION_KO and item.get("handled") == HANDLE_WAIT


def asks_of(change):
    """그 change 에 걸린 승인 요청(질문 Q- 에 걸린 것 포함), 번호 순."""
    qa = load(QA)
    return sorted((a for a in load(ASKS)["items"].values() if held_by(a, {change: 1}, qa)), key=lambda a: a["id"])


def answer_refusal(item):
    """답을 받을 수 없는 까닭(먼저 온 답이 이긴다) — 받을 수 있으면 None."""
    if item.get("answer") == CANCELLED:
        return "거절: 취소된 요청(%s)" % short_time(item.get("handledAt"))
    if item.get("answer") != WAIT:
        return "거절: 이미 답함(%s · %s)" % (item.get("answer"), short_time(item.get("answeredAt")))
    return None


def apply_answer(item, decision_ko, text, by, via, when):
    item.update(answer=decision_ko, answeredAt=when, answeredBy=by, answerText=(text or "").strip(), via=via)


def answer_result(item):
    """answer 사건 · inbox 의 결과 글: `승인 — <제목>`."""
    return "%s — %s" % (item.get("answer"), item.get("title") or item.get("id"))


def answer_inbox(item, now, via, **kw):
    line = {"at": iso(now), "kind": "answer", "key": item["id"], "status": item["answer"], "result": answer_result(item),
            "decision": item["answer"], "text": item.get("answerText") or "", "title": item.get("title"),
            "change": item.get("change") or None, "askKind": item.get("kind"), "by": item.get("answeredBy"), "via": via}
    if item.get("answer") == PICKED:                        # (v1.31) 고른 것을 글로 — 오케스트레이터가 이 줄만 읽고 이어 간다
        from . import questions
        line["text"] = "\n".join(questions.picked_lines(item) + ([line["text"]] if line["text"] else []))
        line["picks"] = item.get("picks")
    if item.get("qa"):                                      # (v1.9) 마케팅 미리 보기 승인 — 걸린 질문 큐 항목
        line["qa"] = item["qa"]
    line.update(kw)
    return {k: v for k, v in line.items() if v is not None}


def ask_record_line(item):
    """그 change 의 record.md 「## 승인 요청」 한 줄: `- <시각> · <번호> · <답> · <답한 사람> · <제목>[ · 글: <첫 줄>]`.
    「비공개」 물음(ask.py new --private — 공개 저장소의 보안 물음 등)은 번호만: 제목 · 고른 안 · 답 글은 저장소에 남기지 않는다."""
    if item.get("private"):
        return "- %s · %s · 답을 받음(글은 보드에만)" % (item.get("answeredAt") or "", item["id"])
    parts = [item.get("answeredAt") or "", item["id"], item.get("answer") or "", item.get("answeredBy") or "?",
             one_line(item.get("title"), 120).replace(" · ", " ")]
    t = textutil.mask(first_line(item.get("answerText")))    # (저장소에 남는 글 — 가림)
    if t:
        parts.append("글: " + t)
    out = "- " + " · ".join(parts)
    if item.get("answer") == PICKED:                         # (v1.31) 고른 것은 아래 줄마다 하나
        from . import questions
        out += "".join("\n  - " + textutil.mask(x) for x in questions.picked_lines(item))
    return out


def write_record_line(worktree, change_key, line, once=False):
    """작업 트리가 있을 때만 그 change record.md 「## 승인 요청」에 한 줄(커밋하지 않음) → 쓴 경로 또는 None.
    once: 같은 줄이 이미 있으면 다시 쓰지 않는다(다시 보내는 알림)."""
    from .events import record_path
    from .github import CHANGES
    name = (change_key or "").partition("/")[2]
    if not worktree or not name:
        return None
    path = record_path(worktree, name)
    if not path and os.path.isdir(os.path.join(worktree, CHANGES, name)):
        path = os.path.normpath(os.path.join(worktree, CHANGES, name, "record.md"))
    if not path:
        return None
    body = None
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            body = f.read()
    if once and body and line in body:
        return path
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(textutil.add_to_section(body, textutil.ASK_RECORD_HEAD, line))
    return path


def snapshot_change(change_key):
    """수집기 스냅숏의 그 change(없으면 None)."""
    try:
        with open(config.SNAPSHOT_FILE, encoding="utf-8") as f:
            snap = json.load(f)
    except (OSError, ValueError):
        return None
    for c in snap.get("changes") or []:
        if c.get("key") == change_key:
            return c
    return None


def snapshot_worktree(change_key):
    """수집기 스냅숏에서 그 change 의 작업 트리(도구가 채팅 답을 record.md 에 남길 때)."""
    return ((snapshot_change(change_key) or {}).get("where") or {}).get("worktree")


# ---- 질문: 바꾸기 -------------------------------------------------------------------------------------

def new_qa(data, cls, text, interpret="", source="채팅", follow=None, from_request=None, now=None, change=None):
    now = now or time.time()
    num = next_number("Q", data["items"], now)
    item = {"id": num, "at": iso(now), "source": source, "class": cls, "text": text.strip(), "interpret": one_line(interpret, 300),
            "status": QS_NEW, "startedAt": None, "answer": "", "answeredAt": None, "links": "", "follow": follow or "",
            "fromRequest": from_request or "", "change": change or "", "ackAt": None, "ackBy": None, "movedAt": None, "ask": ""}
    data["items"][num] = item
    return item


def qa_answered(item):
    return bool(item.get("answeredAt")) and item.get("status") in (QS_ANSWERED, QS_ACKED, QS_MOVED)


def qa_refusal(kind, item):
    """qa-ack · qa-followup · qa-reclass 를 받을 수 없는 까닭, 받을 수 있으면 None."""
    st = item.get("status")
    if st == QS_MOVED:
        return "거절: 이미 change 로 옮김(%s)" % (item.get("change") or "?")
    if item.get("class") == MK_CLASS and kind != "qa-ack":   # (v1.9) 홍보 항목은 확인함만 — 다시 하려면 그 change 에서
        return "거절: 마케팅 항목은 확인함만 받음"
    if st == QS_FAILED and item.get("class") == TASK_CLASS and kind in ("qa-ack", "qa-followup"):
        return None                                          # 못 한 단순 작업 — 까닭을 확인하거나 다시 요청한다
    if kind == "qa-ack":
        if st == QS_ACKED:
            return "거절: 이미 확인함(%s)" % short_time(item.get("ackAt"))
        if st != QS_ANSWERED:
            return "거절: 아직 답하지 않음(%s)" % st
    if kind == "qa-followup" and st not in (QS_ANSWERED, QS_ACKED):
        return "거절: 아직 답하지 않음(%s) — 답을 받은 뒤 다시 묻기" % st
    return None


# ---- (v1.9) 마케팅 · 홍보 ------------------------------------------------------------------------------

def marketing_of(data, change_key):
    """그 change 의 마지막 마케팅 항목(없으면 None)."""
    items = [q for q in (data or {}).get("items", {}).values() if q.get("class") == MK_CLASS and q.get("change") == change_key]
    return _newest(items)[0] if items else None


def marketing_label(item):
    """마케팅 항목 상태 → 사람이 보는 이름(거절 글 · 목록)."""
    st = item.get("status")
    if st == QS_NEW:
        return "요청됨"
    if st == QS_WORK:
        return "만드는 중"
    if st in (QS_ANSWERED, QS_ACKED):
        return "홈페이지 반영됨"
    return st or "?"


def marketing_refusal(item):
    """이미 정한 홍보가 있으면 거절 글 — 못 함(까닭이 남은 실패)은 다시 요청할 수 있다."""
    if item and item.get("status") != QS_FAILED:
        return "거절: 이미 정함 — %s(%s)" % (item["id"], marketing_label(item))
    return None


def marketing_text(change_key, title, items, auto, memo):
    """질문 큐 「요청」 칸 — 무엇을 할지(사람이 고른 것) 그대로."""
    lines = ["홍보 · %s — %s" % (change_key, one_line(title, 120) or change_key),
             "- 할 것: " + " · ".join(MK_ITEM_KO.get(i, i) for i in items),
             "- 홈페이지: " + MK_AUTO_KO[bool(auto)]]
    if memo:
        lines.append("- 강조할 점 · 대상 독자: " + memo)
    return "\n".join(lines)


def skip_text(change_key, title, memo):
    return "홍보 안 함 · %s — %s" % (change_key, one_line(title, 120) or change_key) + (("\n- 까닭: " + memo) if memo else "")


# ---- 시트 줄 ------------------------------------------------------------------------------------------

def _newest(items):
    return sorted(items, key=lambda x: (x.get("at") or "", x.get("id") or ""), reverse=True)


def ask_row(a, qa=None):
    from . import questions
    answered = a.get("answer") in DECISION_KO
    return [a["id"], a.get("at") or "", a.get("from") or DEFAULT_FROM, ask_change(a, qa),
            ASK_KIND_KO.get(a.get("kind"), a.get("kind") or ""), a.get("title") or "",
            textutil.truncate_cell(a.get("body") or "", CELL_MAX), "예" if answered else "아니오", a.get("answer") or WAIT,
            a.get("answeredAt") or "", a.get("answeredBy") or "", textutil.truncate_cell(a.get("answerText") or "", CELL_MAX),
            a.get("handled") or HANDLE_WAIT, textutil.truncate_cell(a.get("result") or "", CELL_MAX), a.get("handledAt") or "",
            roles.ROLE_KO.get(a.get("role"), a.get("role") or ""),
            questions.picked_cell(a), questions.auto_cell(a), questions.data_cell(a)]


def ask_rows(data, qa=None):
    """「승인 요청」 탭: 답 기다림(새것 먼저) → 나머지(새것 먼저)."""
    items = list((data or {}).get("items", {}).values())
    wait = [a for a in items if a.get("answer") == WAIT]
    rest = [a for a in items if a.get("answer") != WAIT]
    return [ask_row(a, qa) for a in _newest(wait) + _newest(rest)]


def qa_related(q):
    parts = []
    if q.get("change"):
        parts.append("change " + q["change"])
    if q.get("links"):
        parts.append(q["links"])
    return " · ".join(parts)


def qa_row(q):
    return [q["id"], q.get("at") or "", q.get("source") or "", q.get("class") or "", textutil.truncate_cell(q.get("text") or "", CELL_MAX),
            q.get("interpret") or "", q.get("status") or QS_NEW, "예" if qa_answered(q) else "아니오",
            textutil.truncate_cell(q.get("answer") or "", CELL_MAX), q.get("answeredAt") or "", qa_related(q), q.get("follow") or "",
            q.get("ackAt") or "", q.get("change") or "", q.get("ask") or ""]


def qa_rows(data):
    """「질문」 탭: 답 기다림(접수 · 답하는 중 — 새것 먼저) → 나머지(새것 먼저)."""
    items = list((data or {}).get("items", {}).values())
    wait = [q for q in items if q.get("status") in QA_OPEN]
    rest = [q for q in items if q.get("status") not in QA_OPEN]
    return [qa_row(q) for q in _newest(wait) + _newest(rest)]


def public(name, data, qa=None):
    """스냅숏(미리 보기)에 싣는 목록 — 시트 줄과 같은 칸(머리 이름 → 값)."""
    head, rows = (ASK_HEADER, ask_rows(data, qa)) if name == ASKS else (QA_HEADER, qa_rows(data))
    return [dict(zip(head, r)) for r in rows]


def read_all():
    """수집기 회차: 두 파일을 잠금 안에서 읽는다 → {asks: data, qa: data}."""
    with locked():
        return {ASKS: load(ASKS), QA: load(QA)}
