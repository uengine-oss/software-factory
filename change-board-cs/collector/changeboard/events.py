"""2단계 — 시트 「받은 사건」 탭(대시보드가 A~E 를 덧붙임)을 처리한다. CONTRACT v1.2 「받은 사건」 · v1.3 「새 요청 · 계획 검토 ·
역할 · 문서 승인」.

한 회차: 진행 중인 accept 를 한 걸음씩 → 새 줄을 위에서 아래로 처리 → 줄마다 처리 시각 · 처리 결과(F · G)가
지금 값과 다르면 고쳐 쓴다. 같은 줄은 한 번만 처리한다(행 지문). 이 맥 파일은 ~/.claude/change-board/ 의
events.json · actions.json · holds.json · inbox.jsonl · feedback/ · requests.json(v1.3).

(v1.3) propose = 대시보드 「새 요청」: 저장소 확인 → inbox 에 한 줄(오케스트레이터가 change 를 만든다) → 만든 뒤
`collect.py link-request` 가 requests.json 에 이으면 그 줄의 처리 결과를 「change 만듦 — <key>」로 고쳐 쓴다.
(v1.4) key `auto` = 저장소 미정: 「접수 — 저장소 배분 대기」로 받고, 오케스트레이터가 내용(음성은 받아쓰기)을 보고 저장소를
정해 change 를 하나 또는 여럿 만든다 — link-request 는 한 줄에 key 여럿(「change 만듦 — <key1> · <key2>」). 글이 없어도
첨부(음성 · 파일 · 링크)가 있으면 받는다. 첨부 줄 앞의 `kind=` · `mime=` · `dur=` 낱말은 첨부 종류 · 형식 · 길이(초).
approve = 문서 하나(proposal · spec · design)의 승인: 그 문서의 역할을 확인하고 record.md 「## 승인」 절에 한 줄(커밋하지 않음).
계획 검토 change 에 세 문서 승인이 모두 모이면 inbox 에 plan-approved 한 줄(오케스트레이터가 구현을 시작한다).
누가 무엇을 할 수 있는지는 시트 「역할」 탭(roles.py) — 비었거나 못 읽으면 owners.json.
(v1.5) 승인은 순서대로(proposal → spec → design — 차례가 아니면 「거절: 아직 차례가 아님 — <앞 문서> 승인 뒤」).
(v1.7) 누적 승인: 뒤 문서를 승인하면 그 앞의 아직 승인 안 된 문서도 같은 사람 · 같은 시각으로 함께 승인한다(앞 문서마다
그 문서가 있고 그 역할이 있어야 — 하나라도 아니면 아무것도 쓰지 않고 거절). record.md 줄 · inbox approve 줄은 문서마다 하나씩.
거절은 v1.5 그대로 차례인 문서 하나씩.
reject = 문서 하나 거절(글 첫 줄 `doc=…`, 그 아래 까닭 — 없으면 받지 않음): proposal 거절은 버림(drop 과 같은 길 — PR 을 닫음),
spec · design 거절은 작업자에게 되돌림. 둘 다 record.md 「## 승인」 절에 거절 줄 · inbox 한 줄(까닭 원문은 text).
계획 검토가 아닌 change 가 구현 전(접수 · proposal 검토)에서 proposal 승인을 받으면 inbox 에 plan-approved(「proposal 승인 — 구현 시작」).
(v1.8) answer = 승인 요청(A-MMDD-NN, queues.py · tools/ask.py)에 대한 답(글 첫 줄 `decision=approve|reject|comment`, 그 아래 글):
번호 · 아직 기다림(먼저 온 답이 이김) · 그 요청의 역할(기본 PO)을 확인하고 asks.json 을 고친 뒤 inbox 에 answer 한 줄, 걸린 change 의
작업 트리가 있으면 record.md 「## 승인 요청」에 한 줄. qa-ack · qa-followup · qa-reclass = 질문(Q-MMDD-NN, tools/qa.py)에 대한
확인함 · 다시 묻기 · change 로 바꾸기: 번호 · 상태를 확인하고 inbox 에 한 줄(확인함은 수집기가 바로 상태를 바꾼다). propose 글 첫 줄의
`hint=question|task` 는 사람이 고른 종류(질문 · 작업) — 그대로 inbox 에 싣는다(분류는 오케스트레이터가 한다). qa.py new
--from-request 가 propose 줄을 질문에 이으면 그 줄의 처리 결과는 「질문 Q-… 으로 접수」.
(v1.9) marketing · marketing-skip = 「종료」 change 의 마케팅 · 홍보 진행 · 안 함(PO): change 가 있고 「종료」이고 Accept 반영이
끝났고(진행 중 · 멈춤이 아님) 아직 정하지 않았는지(못 함은 다시 받음)만 본다 → 질문 큐에 분류 「마케팅」 항목(change 연결 — 안 함은
그 자리에서 상태 「안 함」) + inbox 한 줄. marketing 글 첫 줄은 약속 낱말 `items=blog,card,shorts,product auto=on|off`, 그 아래는
강조할 점 · 대상 독자(뜻은 읽지 않음).
(v1.14) scout-request · scout-deepen · scout-adopt · scout-drop = 「조사」 큐(R-MMDD-NN — scout.py). 조사 요청(key `new`)은 항목을 만들고 조사 job 을
깨우고, 채택은 그 항목을 글로 하는 새 요청(propose · key auto)을 inbox 에 대신 남긴다 — link-request 는 그 받은 사건 줄 지문도 받는다.
(v1.19) 끝난(종료 · 버림) change 의 feedback 은 그 change 를 다시 열지 않고 feedback/<key>.md 에 둔 뒤 inbox 줄에 `ended: true` 를 싣는다 —
오케스트레이터가 같은 이슈를 판정해 후속 change(`new-change.sh --follows <key>`)로 잇는다.
"""
import fcntl
import hashlib
import json
import os
import re
import time

from . import config
from .actions import AcceptMachine, Ops, Planned, TERMINAL, drop
from . import deployplan
from .core import iso
from .github import ARCHIVE_RE, CHANGES, GhError
from . import feedback, gitlocal, localevents, queues, roles, textutil
from . import scout   # (v1.14) 조사 — scout-request · scout-deepen · scout-adopt · scout-drop
from .sheet import TAB_EVENTS, TAB_SALES_EVENTS, _q, load_json, save_json

KINDS = ("accept", "feedback", "hold", "unhold", "drop", "propose", "approve", "reject",   # (v1.3 propose · approve · v1.5 reject)
         "answer", "qa-ack", "qa-followup", "qa-reclass",                                 # (v1.8 승인 요청 · 질문)
         "research",                                                                      # (v1.8 추가 연구 · 기술 검증)
         "marketing", "marketing-skip",                                                   # (v1.9 마케팅 · 홍보)
         "video",                                                                         # (v1.10 영상 만들기)
         "qa-ask")                                                                        # (v1.25 change 카드에서 단순 질문)
QA_KINDS = ("qa-ack", "qa-followup", "qa-reclass")
MK_KINDS = ("marketing", "marketing-skip")
KINDS = KINDS + scout.KINDS                                                       # (v1.14 조사)
WIDTH = 7          # 시각 · 누가 · key · 종류 · 글 · 처리 시각 · 처리 결과
HEAD_TOKEN = re.compile(r"^head=([0-9a-fA-F]{7,40})$")   # 약속한 꼴의 낱말 하나만 — 글의 뜻은 읽지 않는다
# CS 예약 형식은 원래 셀 값 전체로 검사한다. 첨부 · 연결 · 자유 문장을 허용하지 않는다.
MAINTENANCE_NOTICE = re.compile(
    r"review=none\n\n\[maintenance-case\] (?P<caseId>MC-[0-9a-f]{16}) (?P<eventId>[0-9a-f]{16})"
)
SITE_REGISTRATION_NOTICE = re.compile(
    r"review=none\n\n\[site-registration\] (?P<eventId>[0-9a-f]{16})"
)
# (v1.3) propose 글의 첫 줄 낱말(약속한 꼴) — 스펙 · 설계를 먼저 검토할지
REVIEW_TOKENS = {"review=plan": True, "review=none": False}
# (v1.8) 같은 첫 줄의 종류 힌트 — 사람이 「새 요청」에서 고른 것(알아서면 없음). 분류는 오케스트레이터가 한다
HINT_TOKENS = {"hint=question": "question", "hint=task": "task"}
ATTACH_HEAD = "첨부:"
URL_START = ("https://", "http://")
RESULT_RECEIVED = "접수 — change 로 만드는 중"
RESULT_AUTO = "접수 — 저장소 배분 대기"             # (v1.4) key auto — 오케스트레이터가 저장소를 정함
RESULT_MADE = "change 만듦 — %s"                   # key 여럿은 「 · 」로 이음(v1.4)
RESULT_QA = "%s %s 으로 접수"                       # (v1.8) 분류 · 번호 — qa.py new --from-request
RESULT_EMPTY = "실패: 요청 내용이 없음"              # 글 · 첨부(음성 · 파일 · 링크) 모두 없음
AUTO_KEY = config.AUTO_KEY                         # (v1.4) propose key — 저장소 미정
KEY_SEP = " · "
# (v1.4) 첨부 줄 앞의 약속 낱말: kind=audio|file|link · mime=<형식> · dur=<초> — 모양만 본다
ATT_KINDS = ("audio", "file", "link")
ATT_TOKEN = re.compile(r"^(kind|mime|dur)=(\S+)$")
MIME_RE = re.compile(r"^[a-z0-9][a-z0-9.+-]*/[a-z0-9][a-z0-9.+-]*$")
DRIVE_FILE_URL = re.compile(r"^https://drive\.google\.com/file/d/[A-Za-z0-9_-]+")
ATT_DEFAULT_NAME = {"audio": "음성", "file": "파일", "link": "링크"}
KEY_RE = re.compile(r"^[^/\s]+/[^/\s]+$")
RESULT_APPROVED = "승인 — %s(%s)"                 # 문서(그룹)
RESULT_PLAN_DONE = "계획 승인 끝 — 구현 시작"
# (v1.5) 순서 · 거절
RESULT_IMPL_START = "proposal 승인 — 구현 시작"     # 계획 검토가 아닌 change 가 접수 · proposal 검토에서 승인됨
RESULT_REJECTED = "거절 — %s(%s)"                 # 문서(그룹) — 뒤에 「 · 작업자에게 되돌림」 또는 「 · 버림 — …」
RESULT_RETURNED = "작업자에게 되돌림"
NOT_YOUR_TURN = "거절: 아직 차례가 아님 — %s 승인 뒤"   # 앞 문서 — (v1.7) 거절에만
# (v1.7) 누적 승인
RESULT_WITH = "앞 문서 %s 함께"                    # 함께 승인된 앞 문서들(「 · 」로 이음)
PREV_NO_ROLE = "거절: 앞 문서 %s 승인이 먼저 — 그 역할이 없음"   # 역할이 없는 앞 문서들 「proposal(PO) · spec(비즈니스)」
NO_DOC = "실패: 아직 없는 문서 — %s"
ENDED = "거절: 이미 끝난 change(%s)"              # 종료 · 버림에는 승인 · 거절을 받지 않음
NO_REJECT_STAGE = "거절: 이 단계에서는 거절하지 않음(%s)"   # 스펙 반영 대기(병합됨)
NO_REASON = "실패: 까닭이 없음 — 거절은 까닭을 적어야 함"
from .feedback import END_STAGES  # noqa: E402  종료 · 버림(피드백 덧붙이기와 같은 값 — feedback.py 한 곳)
from .feedback import RESULT_ENDED as RESULT_FB_ENDED  # noqa: E402  (v1.19) 종료 · 버림 — feedback/<key>.md 에 두고 inbox ended
PRE_IMPL = ("접수", "proposal 검토")
ACCEPT_STAGE = "검수 대기"                         # (v1.3) Accept 를 받는 단계는 이것 하나
ACCEPT_STAGES = (ACCEPT_STAGE, "병합 실패")   # (v1.11) 병합 실패도 받음 — 검수 끝 · 풀리면 이어서 병합
# (v1.8) 승인 요청 · 질문
NO_DECISION = "실패: 답 낱말이 없음(decision=approve · reject · comment)"
NO_COMMENT = "실패: 의견 글이 없음"
NO_NUMBER = "실패: 모르는 번호"
NO_FOLLOWUP = "실패: 다시 물을 글이 없음"
RESULT_ACKED = "확인함 — %s"
RESULT_FOLLOWUP = "다시 묻기 받음 — 작업자가 이어진 질문으로 받음"
RESULT_RECLASS = "change 로 바꾸기 받음 — 작업자가 change 로 만듦"
# (v1.8) 추가 연구 · 기술 검증 — design 검토부터 종료 전까지
RESEARCH_STAGES = ("design 검토", "구현 중", "검수 대기", "병합 실패", "스펙 반영 대기")
NO_RESEARCH_STAGE = "거절: 이 단계에서는 연구 요청을 받지 않음(%s) — design 검토부터 끝나기 전까지"
NO_RESEARCH_TEXT = "실패: 우려 · 질문 글이 없음"
RESULT_RESEARCH = "연구 요청 받음 — 작업자가 조사해 research/ 에 보고서를 남김"
# (v1.10) 영상 만들기 — 구현이 있는 단계(구현 중부터 종료 전까지) · 영상이 아직 없을 때
VIDEO_STAGES = ("구현 중", "검수 대기", "병합 실패", "스펙 반영 대기")
NO_VIDEO_STAGE = "거절: 이 단계에서는 영상 만들기를 받지 않음(%s) — 구현 중부터 끝나기 전까지"
HAS_VIDEO = "거절: 영상이 이미 있음(%d편)"
VIDEO_BUSY = "거절: 이미 영상 만들기 %s(%s)"
RESULT_VIDEO = "영상 만들기 받음 — 작업자가 시험 화면을 찍고 데모 · 구현 설명 영상을 만들어 「## 영상」에 채움"
SALES_SALT = "영업 받은 사건"
NO_SALES_ROLE = "거절: 역할 없음(「역할」 탭에 sales 등을 등록해야 함)"
NO_SALES_KIND = "거절: 영업 탭은 propose · feedback 만 받음"
NOT_READY = "거절: 아직 검수 대기가 아님"           # + (지금 단계)
# (v1.9) 마케팅 · 홍보 — 「종료」 · Accept 반영이 끝난 change 에만
MK_STAGE = "종료"
NO_MK_STAGE = "거절: 종료된 change 만(지금 %s)"
NO_MK_DEPLOY = "거절: 운영 반영이 끝나지 않음(%s)"
NO_MK_ITEMS = "실패: 고른 것이 없음(items=blog · card · tutorial · shorts · product)"
BAD_MK_ITEM = "실패: 모르는 항목(%s)"
RESULT_QA_ASK = "질문 접수 — %s · 오케스트레이터가 답함(작업 지시 아님)"   # (v1.25) 질문 번호
NO_ASK_TEXT = "실패: 질문 글이 없음"
NO_ASK_TEXT_LONG = "실패: 질문이 너무 김(%d자 — %d자까지)"
RESULT_MK = "홍보 요청 받음 — %s · %s"             # 질문 번호 · 다 되면 바로 올림 | 올리기 전에 승인 요청
RESULT_MK_SKIP = "홍보 안 함 — %s"


# ---- 시트 줄 ---------------------------------------------------------------------------------------

def read_rows(client, sid, tab=TAB_EVENTS):
    """「받은 사건」(또는 (v1.23) 「영업 받은 사건」) 2행부터 → [[7칸 글]…] (빈 줄은 그대로 두어 행 번호를 지킨다)."""
    vals = client.values_get(sid, "%s!A2:G" % _q(tab)) or []
    rows = []
    for r in vals:
        r = ["" if v is None else str(v) for v in r][:WIDTH]
        rows.append(r + [""] * (WIDTH - len(r)))
    return rows


def fingerprints(rows, salt=None):
    """행 지문 = (시각 · 누가 · key · 종류 · 글) + 같은 내용의 몇 번째 줄인지. (v1.23) salt 가 있으면(영업 탭) 다른 탭의 같은 줄과 지문이 다르다."""
    seen, out = {}, []
    for r in rows:
        base = json.dumps(([salt] if salt else []) + [x.strip() for x in r[:5]], ensure_ascii=False)
        n = seen.get(base, 0)
        seen[base] = n + 1
        out.append(hashlib.sha1(("%s#%d" % (base, n)).encode("utf-8")).hexdigest())
    return out


def parse_marketing(text):
    """(v1.9) marketing 글 → (고른 것[], auto, 강조할 점, 모르는 항목). 첫 줄은 약속 낱말 `items=a,b auto=on|off`(대시보드가 만든 꼴),
    그 아래 줄은 강조할 점 · 대상 독자(뜻은 읽지 않음). auto 가 없으면 켬(기본)."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    items, auto, bad = [], True, None
    for tok in (lines[0] if lines else "").split():
        if tok.startswith("items="):
            for x in tok[len("items="):].split(","):
                x = x.strip()
                if not x:
                    continue
                if x not in queues.MK_ITEM_KO:
                    bad = bad or x[:30]
                elif x not in items:
                    items.append(x)
        elif tok == "auto=off":
            auto = False
    order = [k for k, _ in queues.MK_ITEMS]
    items.sort(key=order.index)
    return items, auto, "\n".join(lines[1:]).strip(), bad


def head_seen(text):
    """accept 글의 `head=<sha>` 낱말(약속한 꼴) → sha 또는 None."""
    for tok in (text or "").split():
        m = HEAD_TOKEN.match(tok.strip())
        if m:
            return m.group(1).lower()
    return None


def parse_attachment(body):
    """첨부 항목 한 줄(`- ` 뒤) → {"name", "url", "kind"[, "mime"][, "seconds"]} 또는 None(주소가 없음).

    주소 = http(s) 로 시작하는 마지막 낱말, 이름 = 그 앞. (v1.4) 이름 앞의 `kind=` · `mime=` · `dur=` 낱말은 떼어 종류 · 형식 ·
    길이(초)로 둔다 — 값이 약속한 꼴이 아니면 그 낱말은 버린다. kind 가 없으면 드라이브 파일 주소는 file, 나머지는 link."""
    parts = body.rsplit(None, 1) if body else []
    url = parts[-1] if parts else ""
    if not url.startswith(URL_START):
        return None
    rest = parts[0].strip() if len(parts) == 2 else ""
    meta = {}
    while rest:
        bits = rest.split(None, 1)
        word, tail = bits[0], (bits[1] if len(bits) > 1 else "")
        m = ATT_TOKEN.match(word)
        if not m:
            break
        k, v = m.group(1), m.group(2)
        if k == "kind" and v in ATT_KINDS:
            meta["kind"] = v
        elif k == "mime" and MIME_RE.match(v.lower()):
            meta["mime"] = v.lower()
        elif k == "dur" and v.isdigit() and len(v) <= 6:
            meta["seconds"] = int(v)
        rest = tail.strip()
    kind = meta.get("kind") or ("file" if DRIVE_FILE_URL.match(url) else "link")
    item = {"name": rest or ATT_DEFAULT_NAME[kind], "url": url, "kind": kind}
    if meta.get("mime"):
        item["mime"] = meta["mime"]
    if "seconds" in meta:
        item["seconds"] = meta["seconds"]
    return item


LINK_HEAD = "연결:"
LINK_KEYS = {"고객": "customer", "영업기회": "opportunity", "이슈": "issue", "사이트": "site"}   # (CS) 사이트= 는 CS 오케스트레이터의 「개발로 보내기」가 싣는다


def parse_link_item(body):
    """`연결:` 묶음 항목 한 줄(`- ` 뒤): `고객=CU-0007 이슈=IS-0123 영업기회=OP-0031 유형=개발` → {"customer", "opportunity", "issue", "kind"}.
    ID 는 꼴이 정확히 맞는 것만(CU- · OP- · IS- + 숫자 4자리 이상), 틀린 낱말은 버린다. 유형은 개발 · 조사 · 데모(없으면 개발).
    고객 · 이슈 · (CS)사이트 ST- 가 모두 없으면 None. 모양만 본다 — 뜻을 읽지 않는다."""
    out = {}
    checks = {"customer": textutil.CUSTOMER_ID_RE, "opportunity": textutil.OPPORTUNITY_ID_RE, "issue": textutil.ISSUE_ID_RE, "site": textutil.SITE_ID_RE}
    for tok in (body or "").split():
        k, eq, v = tok.partition("=")
        if not eq:
            continue
        if k in LINK_KEYS:
            f = LINK_KEYS[k]
            if checks[f].match(v):
                out[f] = v
        elif k == "유형" and v in textutil.LINK_KINDS:
            out["kind"] = v
    if "customer" not in out and "issue" not in out and "site" not in out:
        return None
    out.setdefault("kind", "개발")
    return out


def peel_link(lines):
    """줄들의 끝에 `연결:` 묶음(앞에 빈 줄 또는 맨 앞 · 뒤는 모두 `- ` 항목)이 있으면 → (link 또는 None, 묶음을 뗀 줄들, 뗐는지). 없으면 (None, lines, False)."""
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip() != LINK_HEAD:
            continue
        body = lines[i + 1:]
        if not body or any(not x.strip().startswith("- ") for x in body) or not (i == 0 or not lines[i - 1].strip()):
            return None, lines, False
        link = None
        for x in body:
            link = parse_link_item(x.strip()[2:]) or link
        rest = lines[:i]
        while rest and not rest[-1].strip():
            rest.pop()
        return link, rest, True
    return None, lines, False


def parse_propose(text):
    """propose 글(약속한 꼴) → {"review": 참/거짓, "hint": "question"|"task"|None, "text": 요청 글, "attachments": [{"name", "url", "kind"…}]}.

    첫 줄이 `review=plan` · `review=none` 이면 그 낱말(과 바로 뒤 빈 줄)을 뗀다 — 없으면 review 거짓, 글은 그대로.
    (v1.23) 끝의 `연결:` 묶음(`- 고객=CU-… 이슈=IS-… 영업기회=OP-… 유형=개발`)은 link 로 뗀다.
    끝에 빈 줄 · `첨부:` 줄 · `- <이름> <주소>` 줄들(주소는 http(s) 로 시작하는 마지막 낱말)이 오면 첨부로 뗀다.
    (v1.4) 글 없이 첨부만 있어도 된다(`review=none` · 빈 줄 · `첨부:` …). 모양만 본다 — 글의 뜻은 읽지 않는다."""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    review, hint = False, None
    toks = lines[0].split() if lines else []
    # 첫 줄이 약속 낱말로만 되어 있으면 뗀다 — review=plan|none (v1.3) · hint=question|task (v1.8)
    if toks and all(t in REVIEW_TOKENS or t in HINT_TOKENS for t in toks) and any(t in REVIEW_TOKENS for t in toks):
        for t in toks:
            if t in REVIEW_TOKENS:
                review = REVIEW_TOKENS[t]
            else:
                hint = HINT_TOKENS[t]
        lines = lines[1:]
        if lines and not lines[0].strip():
            lines = lines[1:]
    while lines and not lines[-1].strip():
        lines.pop()
    # (v1.23) `연결:` 묶음 — 첨부 묶음 앞 · 뒤 어느 쪽에 와도 뗀다(영업 비서는 첨부 앞에 쓴다)
    link, lines, _ = peel_link(lines)
    attachments = []
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip() != ATTACH_HEAD:
            continue
        items, ok = [], i + 1 < len(lines)
        for ln in lines[i + 1:]:
            s = ln.strip()
            item = parse_attachment(s[2:].strip()) if s.startswith("- ") else None
            if not item:
                ok = False
                break
            items.append(item)
        if ok and (i == 0 or not lines[i - 1].strip()):
            attachments = items
            lines = lines[:i]
            while lines and not lines[-1].strip():
                lines.pop()
        break
    if link is None:
        link, lines, _ = peel_link(lines)
    return {"review": review, "hint": hint, "text": "\n".join(lines).strip(), "attachments": attachments, "link": link}


def who_name(who):
    """계정의 @ 앞(저장소에 남는 글에는 메일 주소를 쓰지 않는다)."""
    return (who or "").split("@")[0].strip() or "?"


def load_owners():
    """owners.json `{"owners": [...]}` → 소문자 집합(없거나 비면 빈 집합 = 검사 건너뜀). 값은 출력하지 않는다."""
    d = load_json(config.owners_file(), None)
    if isinstance(d, dict):
        lst = d.get("owners") or []
    elif isinstance(d, list):
        lst = d
    else:
        lst = []
    return {str(x).strip().lower() for x in lst if str(x).strip()}


# record.md 찾기 · 피드백 덧붙이기는 feedback.py 한 곳(음성 검토 줄도 같은 함수 — 2026-12-19 voice-front-video-review)
from .feedback import record_path, safe_name as _safe_name  # noqa: E402,F401


# ---- 처리기 ----------------------------------------------------------------------------------------

def backfill_people(processed, rows, fps, gate):
    """(v1.13) v1.12 까지 처리한 줄의 기록(events.json)에는 누가 · 보낸 때가 없다 — 시트 줄(A · B 칸)에서 채운다(이름만 — 메일 주소는
    남기지 않음). 이미 있으면 그대로. → 채운 수."""
    n = 0
    for row, fp in zip(rows, fps):
        rec = processed.get(fp)
        if rec is None or ("by" in rec and "sentAt" in rec):
            continue
        rec.setdefault("by", gate.name_of(row[1].strip()))
        rec.setdefault("sentAt", row[0].strip())
        n += 1
    return n


class Processor:
    def __init__(self, repos, changes, ops=None, now=None, log=None, dry_run=False, out=None, gate=None):
        self.repos = {r["short"]: r for r in repos}
        self.repo_list = repos
        self.changes = {c["key"]: c for c in changes}
        self.change_list = changes
        self.now = now or time.time()
        self.log = log or (lambda *a: None)
        self.dry_run = dry_run
        self.ops = ops or Ops(dry_run=dry_run, log=self.log)
        self.out = out or (lambda *a: None)     # dry-run 출력
        self.owners = load_owners()
        self.gate = gate or roles.Gate(None, self.owners)     # (v1.3) 「역할」 탭 — 없으면 owners.json
        self.events = load_json(config.events_file(), {}) or {}
        self.events.setdefault("version", 1)
        self.events.setdefault("processed", {})
        # 한 회차 안의 재전송과 다음 회차의 재전송 모두 원래 요청 하나에 잇는다.
        # runner 가 ActionsLock 안에서 장부를 읽고 이 처리기를 실행 · 저장한다.
        self.maintenance_fps = {
            (rec["maintenance"]["caseId"], rec["maintenance"]["eventId"]): fp
            for fp, rec in self.events["processed"].items() if rec.get("maintenance")
        }
        self.holds = load_json(config.holds_file(), {}) or {}
        self.holds.setdefault("version", 1)
        self.holds.setdefault("holds", {})
        self.actions = load_json(config.actions_file(), {}) or {}
        self.actions.setdefault("version", 1)
        self.actions.setdefault("actions", {})
        self.requests = (load_json(config.requests_file(), {}) or {}).get("requests", {})
        # 실패 복구를 위한 새 요청은 새 eventId로 보낸다.
        self.site_fps = {
            rec["siteRegistration"]["eventId"]: fp
            for fp, rec in self.events["processed"].items()
            if rec.get("siteRegistration")
        }
        self.local_fps = set()        # (v1.22) 이 회차의 로컬 사건 줄 지문 — 이 지문의 줄만 접속 키 주인(PO)으로 본다
        self.inbox = []
        self.machine = AcceptMachine(self.ops, repos, changes, now=self.now, log=self.log)

    # -- 한 회차
    def run(self, rows, local=None, sales_rows=None):
        """→ 시트에 쓸 [(범위, [[처리 시각, 처리 결과]])]. rows=None 이면 진행 중인 accept 만 민다.
        (v1.22) local = 로컬 사건 줄(localevents.read) — 시트 줄 뒤에 이어 같은 처리기로 처리한다. 시트에 쓸 것은 만들지 않는다
        (그 결과는 events.json 의 `local:<id>` 기록).

        순서: 새 줄 처리(hold · drop 이 진행 중인 accept 를 그 걸음 전에 멈추게, 새 accept 는 첫 걸음까지) →
        진행 중인 다른 accept 한 걸음 → 줄마다 결과 칸이 지금 값과 다르면 고쳐 쓸 것."""
        started = set()
        fps = fingerprints(rows) if rows is not None else []
        backfill_people(self.events["processed"], rows or [], fps, self.gate)   # (v1.13) 옛 기록에 누가 · 보낸 때
        local = list(local or [])
        self.local_fps = {localevents.fp_of(d) for d in local}
        lrows = [localevents.row_of(d) for d in local]
        lfps = [localevents.fp_of(d) for d in local]
        for i, (row, fp) in enumerate(zip((rows or []) + lrows, fps + lfps)):
            if not any(x.strip() for x in row[:5]) or fp in self.events["processed"] or row[5].strip():
                continue          # 빈 줄 · 처리한 줄 · 처리 시각이 이미 찬 줄(이 맥 기록이 없어도)은 건드리지 않음
            rec = self._handle(row, fp, i + 2 if fp not in self.local_fps else None)
            if rec is None:
                continue          # 다시 볼 줄(일시 오류)
            self.events["processed"][fp] = rec
            if rec["kind"] == "accept":
                started.add(rec["key"])
        # (v1.23) 「영업 받은 사건」 — 같은 처리기 · 영업 권한으로만(propose · feedback). 지문은 탭 이름으로 갈라 다른 탭의 같은 줄과 섞이지 않는다
        sfps = fingerprints(sales_rows, SALES_SALT) if sales_rows is not None else []
        for i, (row, fp) in enumerate(zip(sales_rows or [], sfps)):
            if not any(x.strip() for x in row[:5]) or fp in self.events["processed"] or row[5].strip():
                continue
            rec = self._handle(row, fp, i + 2, sales=True)
            if rec is None:
                continue
            self.events["processed"][fp] = rec
        self._advance_actions(skip=started)
        writes = []
        for i, (row, fp) in enumerate(zip(sales_rows or [], sfps)):
            rec = self.events["processed"].get(fp)
            if rec is None:
                continue
            want = [rec["at"], self._result_of(rec)]
            if [row[5], row[6]] != want:
                writes.append(("%s!F%d:G%d" % (_q(TAB_SALES_EVENTS), i + 2, i + 2), [want]))
        for i, (row, fp) in enumerate(zip(rows or [], fps)):
            rec = self.events["processed"].get(fp)
            if rec is None:
                continue
            want = [rec["at"], self._result_of(rec)]
            if [row[5], row[6]] != want:
                writes.append(("%s!F%d:G%d" % (_q(TAB_EVENTS), i + 2, i + 2), [want]))
        return writes

    def _result_of(self, rec):
        """accept 줄은 상태 기계의 지금 결과(그 값을 기록에도 남겨, 상태가 지워진 뒤에도 마지막 결과가 남게).
        (v1.3) propose 줄은 link-request 로 이어졌으면 「change 만듦 — <key>」(v1.4 key 여럿은 「 · 」) · 「실패: <까닭>」."""
        if rec.get("kind") in LINKABLE:
            return linked_result(rec, self.requests.get(rec.get("fp")))
        if rec.get("kind") == "accept":
            a = self.actions["actions"].get(rec.get("key"))
            if a and a.get("fp") == rec.get("fp"):
                rec["result"] = a["result"]
        return rec["result"]

    # -- 진행 중인 accept 한 걸음씩
    def _advance_actions(self, skip=()):
        acts = self.actions["actions"]
        keep = self.now - config.ACTION_KEEP_DAYS * 86400
        for key in list(acts):
            a = acts[key]
            if key in skip:
                continue
            if a["step"] in TERMINAL:
                if (a.get("at") or 0) < keep:
                    del acts[key]
                continue
            if key in self.holds["holds"]:
                self._stop(a, "실패: 보류로 멈춤")
                continue
            if self.dry_run:
                self.out("진행 중인 accept %s: 지금 걸음 %s · %s" % (key, a["step"], a["result"]))
            try:
                self._step(a)
            except Exception as e:   # 고장 난 상태 하나가 다른 회차 · 다른 사건을 막지 않게
                self._stop(a, "실패: 처리 오류(%s)" % type(e).__name__)
                self.log("accept %s 처리 오류: %r" % (key, e))

    def _step(self, a, first=False):
        """한 걸음. → dry-run 에서 바꾸는 일 앞에서 멈췄으면 True."""
        before = (a["step"], a["result"])
        try:
            self.machine.advance(a)
        except Planned:
            self.out("  할 일:\n" + "\n".join("    - " + x for x in self.ops.plan))
            self.out("  그다음: " + self._after_plan(a))
            self.ops.plan = []
            return True
        if self.dry_run:
            self.out("  → %s" % a["result"])
        if first or (a["step"], a["result"]) != before:
            self.log("accept %s: %s" % (a["key"], a["result"]))
        if (a["step"] != before[0]) or first:
            status = {"done": "병합" if a["result"].startswith("병합됨") else "끝", "stopped": "멈춤",
                      "blocked": "병합 실패"}.get(a["step"], "진행")     # (v1.11) 오케스트레이터가 main 을 합치게
            self._notify("accept", a["key"], status, a["result"], pr=a.get("url"))
        return False

    def _after_plan(self, a):
        if a["step"] in ("pre", "post") or (a.get("deploy") or {}).get("items"):   # (v1.6) 반영 걸음
            from .deploys import plan_lines
            return "다음 회차부터 걸음을 잇는다 — " + plan_lines(a)
        if a.get("mode") == "pr":
            if a["step"] in ("check", "archive"):
                return "새 head 의 CI 기다림(60분까지) → gh pr merge %s -R %s --merge --match-head-commit <새 head>" % (
                    a.get("pr"), a.get("repo"))
            return "결과 「병합됨 <짧은 sha> · archive %s」" % a.get("archiveDir")
        if a.get("mode") == "local":
            if a["step"] in ("check", "archive"):
                return "다음 회차에 main 체크아웃에서 git merge --no-ff %s" % a.get("branch")
            return "결과 「병합됨 <짧은 sha> · archive %s」" % a.get("archiveDir")
        return "결과 「archive 됨 <짧은 sha> · openspec/changes/archive/<날짜>-%s」" % a.get("name")

    def _stop(self, a, result):
        if (a.get("deploy") or {}).get("merged"):      # (v1.6) 병합 뒤 반영 중에 멈춤 — 코드는 이미 병합됨
            result += " · 코드는 병합됨 %s" % (a.get("mergeSha") or "")[:7]
        self.machine._set(a, "stopped", result)
        self.machine._cleanup_tmp(a)
        self.log("accept %s: %s" % (a["key"], result))
        self._notify("accept", a["key"], "멈춤", result, pr=a.get("url"))

    # -- 한 줄
    def _handle(self, row, fp, rownum, sales=False):
        at, who, key, kind, text = [x.strip() for x in row[:5]]
        kind_l = kind.lower()
        rec = {"at": iso(self.now), "kind": kind_l, "key": key, "fp": fp, "row": rownum}
        # (v1.13) 사람 통계: 누가(「역할」 탭 이름 · 없으면 계정 @ 앞 — 메일 주소는 남기지 않음) · 보낸 때(A 칸)
        rec["by"], rec["sentAt"] = self.gate.name_of(who), at
        is_local = fp in self.local_fps
        if is_local:
            rec["local"] = True       # (v1.22) 로컬 사건 길로 온 줄
        if self.dry_run:
            self.out("받은 사건 %s: %s %s%s" % ("(로컬)" if is_local else "%d행" % rownum, kind_l or "(빈 종류)", key or "(빈 key)",
                                            (" · 글 %d자" % len(text)) if text else ""))
        if sales:
            rec["tab"] = "영업"
        if is_local:
            if kind_l not in localevents.LOCAL_KINDS:
                return self._done(rec, "거절: 로컬 사건으로는 받지 않는 종류")
        else:
            err = self.gate.member(who)
            if err:
                if sales and err.startswith("거절: 역할 없음"):
                    err = NO_SALES_ROLE      # 영업 탭에서는 sales 로 등록하면 된다(공장 안 역할 글은 고칠 길을 잘못 알려 줌)
                return self._done(rec, err)
        if kind_l not in KINDS:
            return self._done(rec, "모르는 종류")
        if sales and kind_l not in roles.SALES_KIND_ROLES:     # (v1.23) 영업 탭은 「누가」에 무엇을 쓰든 propose · feedback 만
            return self._done(rec, NO_SALES_KIND)
        maintenance = site = None
        is_site = "[site-registration]" in text.lower()
        if is_site or (kind_l == "propose" and "[maintenance-case]" in text.lower()):
            match = (SITE_REGISTRATION_NOTICE if is_site else MAINTENANCE_NOTICE).fullmatch(row[4])
            if sales or is_local or row[2] != AUTO_KEY or row[3] != "propose" or not match:
                label = "사이트 등록은" if is_site else "유지보수는"
                return self._done(rec, "거절: %s 공장 받은 사건의 지정된 접수 형식만 허용" % label)
            # Gate.check 는 역할 탭이 비면 owners 에 모든 역할을 준다. 여기서는 G열 명시가 필수다.
            if "cs" not in self.gate.roles_of(who):
                return self._done(rec, "거절: 역할 없음(cs)")
            if is_site:
                site = match.groupdict()
            else:
                maintenance = match.groupdict()
        name = None
        if kind_l == "propose":       # (v1.3) key = 저장소 약칭(repos.json 에서 켠 것) · (v1.4) auto = 저장소 미정
            if key != AUTO_KEY and key not in self.repos:
                return self._done(rec, "모르는 저장소")
        elif kind_l == "answer":      # (v1.8) key = 승인 요청 번호
            if not queues.ASK_ID.match(key):
                return self._done(rec, "모르는 번호")
        elif kind_l in QA_KINDS:      # (v1.8) key = 질문 번호
            if not queues.QA_ID.match(key):
                return self._done(rec, "모르는 번호")
        elif kind_l in scout.KINDS:   # (v1.14) key = 조사 번호(R-MMDD-NN) · 조사 요청은 `new`
            if not scout.key_ok(kind_l, key):
                return self._done(rec, scout.BAD_KEY if kind_l == "scout-request" else "모르는 번호")
        else:
            short_, _, name = key.partition("/")
            if short_ not in self.repos or not name or "/" in name:
                return self._done(rec, "모르는 key")
        doc = reason = None
        if kind_l in ("approve", "reject"):   # (v1.3) 글 첫 줄 = `doc=proposal|spec|design`(약속한 꼴) · (v1.5) reject 는 그 아래 까닭
            lines = (text or "").strip().splitlines() or [""]
            doc = roles.DOC_TOKENS.get(lines[0].strip())
            if not doc:
                return self._done(rec, "실패: 문서 낱말이 없음(doc=proposal · spec · design)")
            if kind_l == "reject":
                reason = "\n".join(lines[1:]).strip()
                if not reason:
                    return self._done(rec, NO_REASON)
            err, role = self.gate.check(who, roles.DOC_ROLES[doc])
        elif maintenance or site:
            err, role = None, "cs"
        elif is_local:                # (v1.22) 로컬 사건 — 접속 키 주인 = PO(위에서 종류를 LOCAL_KINDS 로 좁혔다)
            err, role = None, "po"
        else:
            err, role = self.gate.check(who, (roles.SALES_KIND_ROLES if sales else roles.KIND_ROLES)[kind_l])
        if err:
            return self._done(rec, err)
        if role:
            rec["role"] = role        # (v1.13) 맞은 역할(연구 요청 — 아키텍트 · PO 가운데 어느 쪽으로 했는지)
        try:
            if kind_l == "propose":
                return self._on_propose(rec, key, text, at, who, maintenance, site)
            if kind_l == "approve":
                return self._on_approve(rec, key, name, doc, role, at, who)
            if kind_l == "reject":
                return self._on_reject(rec, key, name, doc, role, at, who, reason)
            if kind_l == "answer":
                return self._on_answer(rec, key, text, at, who)
            if kind_l in QA_KINDS:
                return self._on_qa(rec, kind_l, key, text, at, who)
            if kind_l == "research":
                return self._on_research(rec, key, name, text, at, who, role)
            if kind_l in MK_KINDS:
                return self._on_marketing(rec, kind_l, key, text, at, who)
            if kind_l == "qa-ask":
                return self._on_qa_ask(rec, key, text, at, who)
            if kind_l == "video":
                return self._on_video(rec, key, name, text, at, who, role)
            if kind_l in scout.KINDS:   # (v1.14) 조사
                return scout.on_event(self, rec, kind_l, key, text, at, who, role)
            if kind_l == "feedback":    # (v1.19) 끝난 change 의 줄에 보낸 사람이 PO 인지(po)를 싣는다
                return self._on_feedback(rec, key, name, text, at, who)
            return getattr(self, "_on_" + kind_l)(rec, key, name, text, at)
        except Planned:
            raise
        except (GhError, gitlocal.GitError) as e:
            tries = self.events.setdefault("tries", {})
            tries[fp] = tries.get(fp, 0) + 1
            self.log("사건 %s %s 읽기 오류(%d번째): %s" % (kind_l, key, tries[fp], str(e)[:200]))
            if tries[fp] < config.READ_ERROR_LIMIT:
                return None
            tries.pop(fp, None)
            return self._done(rec, "실패: 읽기 오류가 이어짐")
        except Exception as e:     # 모르는 고장 — 그 줄만 실패로 닫고 다음 줄로
            self.log("사건 %s %s 처리 오류: %r" % (kind_l, key, e))
            a = self.actions["actions"].get(key)
            if kind_l == "accept" and a and a.get("fp") == fp and a["step"] not in TERMINAL:
                self._stop(a, "실패: 처리 오류(%s)" % type(e).__name__)
                return self._done(rec, a["result"])
            return self._done(rec, "실패: 처리 오류(%s)" % type(e).__name__)

    def _done(self, rec, result):
        rec["result"] = result
        self.log("사건 %s %s → %s" % (rec["kind"] or "?", rec["key"] or "?", result))
        if self.dry_run:
            self.out("  → %s" % result)
        return rec

    # accept: 상태 기계를 만들고 첫 걸음(확인)을 이 회차에
    def _on_accept(self, rec, key, name, text, at):
        if key in self.holds["holds"]:
            return self._done(rec, "거절: 보류 중")
        cur = self.actions["actions"].get(key)
        if cur and cur["step"] not in TERMINAL:
            return self._done(rec, "이미 진행 중")
        # (v1.3) Accept 는 「검수 대기」에서만 — 다른 단계면 결과만 적고 아무것도 하지 않는다. PR 없는 change 의 「검수 대기」는
        # record.md 의 검수 요청 줄로만 된다(core.decide_stage) — 반쯤 된 브랜치를 병합하지 않게.
        # (v1.11) 「병합 실패」(열린 PR 의 충돌 · CI 실패)에서도 받는다 — 검수는 끝난 것으로 두고 상태 기계가 「blocked」 걸음에서
        # 풀리기를 기다린다(main 합치기 커밋만 더해지면 다시 검수하지 않음 · actions._pr_blocked). 검수 대기로 되돌아가지 않게.
        c = self.changes.get(key)
        if c is not None and c.get("stage") not in ACCEPT_STAGES:
            return self._done(rec, "%s(%s)" % (NOT_READY, c.get("stage") or "?"))
        if c is not None and c.get("stage") == "병합 실패" and not ((c.get("pr") or {}).get("state") == "OPEN"):
            return self._done(rec, "%s(%s)" % (NOT_READY, c.get("stage")))
        a = self.machine.new(key, rec["fp"], head_seen(text))
        self.actions["actions"][key] = a
        rec["result"] = a["result"]
        planned = self._step(a, first=True)
        if self.dry_run:   # dry-run 은 할 일을 보일 때까지 걸음을 잇는다(바꾸는 일 앞에서 멈춤)
            for _ in range(4):
                if planned or a["step"] in TERMINAL or not a["result"].startswith("진행 중 — 확인 끝"):
                    break
                planned = self._step(a)
        rec["result"] = a["result"]
        return rec

    def _on_drop(self, rec, key, name, text, at):
        a = self.actions["actions"].get(key)
        if a and a["step"] not in TERMINAL:
            self._stop(a, "실패: 버림으로 멈춤")
        try:
            result = drop(self.ops, self.repos[key.split("/")[0]], self.changes.get(key))
        except Planned:
            self.out("  할 일:\n" + "\n".join("    - " + x for x in self.ops.plan))
            self.ops.plan = []
            from . import discard   # (v1.8.1) 지울 것도 할 일로만 보인다
            return self._done(rec, "버림 — PR 닫음(dry-run: 하지 않음)" + discard.after_drop(self, key, "drop", text))
        except Exception as e:
            if isinstance(e, (GhError, gitlocal.GitError)):
                raise
            result = str(e) if str(e).startswith("실패") else "실패: %s" % e
        if result.startswith("버림"):
            from . import discard   # (v1.8.1) 버림이 되면 작업 트리 · 가지 · 원격 가지를 지운다(보관본 14일)
            result += discard.after_drop(self, key, "drop", text)
        self._notify("drop", key, "버림" if result.startswith("버림") else "멈춤", result)
        return self._done(rec, result)

    def _on_hold(self, rec, key, name, text, at):
        if key in self.holds["holds"]:
            return self._done(rec, "이미 보류 중")
        self.holds["holds"][key] = {"at": at or iso(self.now), "fp": rec["fp"]}
        a = self.actions["actions"].get(key)
        if a and a["step"] not in TERMINAL:
            self._stop(a, "실패: 보류로 멈춤")
        return self._done(rec, "보류함")

    def _on_unhold(self, rec, key, name, text, at):
        if key not in self.holds["holds"]:
            return self._done(rec, "보류 중이 아님")
        del self.holds["holds"][key]
        return self._done(rec, "보류 풀림")

    # feedback: 진행 중인 change 는 그 작업 트리 record.md 끝 「## 피드백」에(커밋 안 함), 작업 트리 · record.md 가 없으면 feedback/<key>.md 에.
    # (v1.19) 끝난 change(그 회차 단계가 종료 · 버림)는 다시 열지 않는다 — 작업 트리가 남아 있어도 record.md 에 쓰지 않고 feedback/<key>.md 에
    # 남기며, inbox 줄에 ended · stage(+ 제목 · archive 폴더 · 보낸 사람 이름)를 실어 오케스트레이터가 후속 change(재작업)로 잇게 한다.
    # 남은 작업 트리의 record.md 에 쓰면 ① 버림(닫힌 PR) change 는 그 파일 시각이 PR 닫힌 때보다 늦어져 단계가 「구현 중」 · 「검수 대기」로
    # 되살아나고(core._decide_stage) ② 끝난 작업 트리에 미커밋이 남아 worktree-cleanup 이 건너뛰고 ③ 아무도 그 글을 읽지 않는다.
    # 덧붙이기(자리 · 꼴)는 feedback.py 한 곳 — 음성 검토 줄(voice/bin/review-feedback)도 같은 함수(2026-12-19 voice-front-video-review).
    def _on_feedback(self, rec, key, name, text, at, who=None):
        c = self.changes.get(key) or {}
        stage = c.get("stage")
        ended = stage in END_STAGES
        path, result, add = feedback.plan(key, name, (c.get("where") or {}).get("worktree"), text, at or iso(self.now),
                                          ended_stage=stage if ended else None)
        extra = {}
        if ended:
            rec["ended"] = True       # (v1.19) 사람 통계: 이 피드백의 재작업은 「Accept 뒤」가 아니라 그 피드백으로 만든 후속 change 로 센다
            by = rec.get("by")
            # po · role: 후속 change 를 만들 때 propose 와 같은 갈래(PO 면 new-change.sh --po-request — proposal 승인 생략)를 고르게
            extra = {"ended": True, "stage": stage, "title": c.get("title"), "archivePath": c.get("archivePath"),
                     "by": by, "source": ("영업 · %s" if rec.get("tab") == "영업" else "대시보드 · %s") % by if by else "대시보드", "fp": rec.get("fp"),
                     "po": self._is_po(who) and rec.get("tab") != "영업", "role": rec.get("role")}
        if self.dry_run:
            self.out("  할 일: %s 끝 「## 피드백」에 덧붙임(커밋 안 함) · inbox 한 줄%s" % (
                path, " · 끝난 change(%s) — 후속 change 로" % stage if ended else ""))
        else:
            feedback.append(path, add)
            self._notify("feedback", key, "받음", result, text=text, path=path, **extra)
        return self._done(rec, result)

    # (v1.8) research: 추가 연구 · 기술 검증 요청(우려 · 질문 글 필수, 첨부는 propose 와 같은 꼴) → record.md 「## 연구」 절에
    # `- 연구 요청 · <시각> · <역할> · <글 첫 줄>`(커밋하지 않음) + inbox 한 줄(오케스트레이터가 tech-spike 로 에이전트를 띄운다).
    # 역할은 _handle 이 확인했다(아키텍트 · PO). 글의 뜻은 읽지 않는다 — 그대로 전한다.
    def _on_research(self, rec, key, name, text, at, who, role):
        c = self.changes.get(key)
        if not c:
            return self._done(rec, "실패: 모르는 change")
        stage = c.get("stage") or "?"
        if stage not in RESEARCH_STAGES:
            return self._done(rec, NO_RESEARCH_STAGE % stage)
        p = parse_propose(text)
        if not p["text"]:
            return self._done(rec, NO_RESEARCH_TEXT)
        path, wt = self._record_of(c, name)
        if not path:
            return self._done(rec, "실패: 작업 트리가 없음 — 채팅으로")
        when = at or iso(self.now)
        line = textutil.research_request_line(when, roles.ROLE_KO.get(role, role), p["text"])
        if self.dry_run:
            self.out("  할 일: %s 「## 연구」 절에 「%s」(커밋 안 함) · inbox research 한 줄" % (path, line))
            return self._done(rec, RESULT_RESEARCH)
        body = gitlocal.read_text(path) if os.path.isfile(path) else None
        with open(path, "w", encoding="utf-8") as f:
            f.write(textutil.add_to_section(body, textutil.RESEARCH_HEAD, line))
        c["research"] = textutil.parse_research(textutil.add_to_section(body, textutil.RESEARCH_HEAD, line))
        self._notify("research", key, "받음", RESULT_RESEARCH, text=p["text"], attachments=p["attachments"], role=role,
                     by=self.gate.name_of(who), stage=stage, path=path, worktree=wt, sentAt=at or None, row=rec.get("row"))
        return self._done(rec, RESULT_RESEARCH)

    # (v1.10) video: 영상 만들기(글은 덧붙일 말 — 없어도 됨) → record.md 「## 영상 요청」 절에
    # `- 영상 요청 · <시각> · <역할> · <글 첫 줄|(글 없음)>`(커밋하지 않음) + inbox 한 줄(오케스트레이터가 영상 에이전트를 띄운다).
    # 영상이 이미 있거나(record.md · proposal.md 의 유튜브 링크) 요청이 걸려 있으면(요청됨 · 만드는 중) 받지 않는다. 못 만듦이면 다시 받는다.
    def _on_video(self, rec, key, name, text, at, who, role):
        c = self.changes.get(key)
        if not c:
            return self._done(rec, "실패: 모르는 change")
        stage = c.get("stage") or "?"
        if stage not in VIDEO_STAGES:
            return self._done(rec, NO_VIDEO_STAGE % stage)
        if c.get("videos"):
            return self._done(rec, HAS_VIDEO % len(c["videos"]))
        vr = c.get("videoReq") or {}
        if vr.get("state") in (textutil.VIDEO_REQUESTED, textutil.VIDEO_RUNNING):
            return self._done(rec, VIDEO_BUSY % (vr["state"], vr.get("at") or "?"))
        p = parse_propose(text)
        path, wt = self._record_of(c, name)
        if not path:
            return self._done(rec, "실패: 작업 트리가 없음 — 채팅으로")
        when = at or iso(self.now)
        line = textutil.video_request_line(when, roles.ROLE_KO.get(role, role), p["text"])
        if self.dry_run:
            self.out("  할 일: %s 「## 영상 요청」 절에 「%s」(커밋 안 함) · inbox video 한 줄" % (path, line))
            return self._done(rec, RESULT_VIDEO)
        body = gitlocal.read_text(path) if os.path.isfile(path) else None
        new = textutil.add_to_section(body, textutil.VIDEO_REQ_HEAD, line)
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)
        c["videoReq"] = textutil.parse_video_request(new)
        self._notify("video", key, "받음", RESULT_VIDEO, text=p["text"] or None, attachments=p["attachments"] or None, role=role,
                     by=self.gate.name_of(who), stage=stage, path=path, worktree=wt, branch=(c.get("where") or {}).get("branch"),
                     pr=(c.get("pr") or {}).get("url"), sentAt=at or None, row=rec.get("row"))
        return self._done(rec, RESULT_VIDEO)

    # (v1.25) qa-ask: change 카드에서 사람이 「질문하기」를 골라 보낸 단순 질문 — 작업 지시가 아니다(재작업 · 보류 · 작업자 멈춤 없음, record.md 도 건드리지 않음).
    # 질문 큐에 분류 「질문」 항목을 change 연결(`change`)로 만들고 inbox 한 줄(오케스트레이터가 qa.py answer 로 답한다). 단계는 가리지 않는다(끝난 change 도).
    # 글의 뜻은 읽지 않는다 — 질문인지 피드백인지는 사람이 단추로 골랐다.
    def _on_qa_ask(self, rec, key, text, at, who):
        c = self.changes.get(key)
        if not c:
            return self._done(rec, "실패: 모르는 change")
        body = textutil.mask((text or "").strip())
        if not body:
            return self._done(rec, NO_ASK_TEXT)
        if len(body) > queues.BODY_MAX:
            return self._done(rec, NO_ASK_TEXT_LONG % (len(body), queues.BODY_MAX))
        title = c.get("title") or c.get("name") or key
        if self.dry_run:
            self.out("  할 일: qa.json 에 질문 항목(change %s) · inbox qa-ask 한 줄" % key)
            return self._done(rec, RESULT_QA_ASK % "Q-…")
        with queues.locked():
            data = queues.load(queues.QA)
            item = queues.new_qa(data, "질문", body, source="AI CTO" if rec.get("local") else "대시보드", now=self.now, change=key)   # 받은 곳 — 로컬 사건 길은 AI CTO
            queues.save(queues.QA, data)
        result = RESULT_QA_ASK % item["id"]
        self._notify("qa-ask", key, "받음", result, qa=item["id"], text=body, title=title, stage=c.get("stage"),
                     by=self.gate.name_of(who), sentAt=at or None, row=rec.get("row"),
                     via="chat-local" if rec.get("local") else "dashboard")
        return self._done(rec, result)

    # (v1.9) marketing · marketing-skip: 「종료」 · 반영 끝 · 아직 정하지 않음(못 함은 다시) — 역할(PO)은 _handle 이 확인했다.
    # 상태는 질문 큐 항목(분류 「마케팅」 · change 연결)으로 둔다(작업 트리가 지워져도 남게). 글의 뜻은 읽지 않는다.
    def _on_marketing(self, rec, kind, key, text, at, who):
        c = self.changes.get(key)
        if not c:
            return self._done(rec, "실패: 모르는 change")
        stage = c.get("stage") or "?"
        if stage != MK_STAGE:
            return self._done(rec, NO_MK_STAGE % stage)
        why = self._deploy_unfinished(key)
        if why:
            return self._done(rec, NO_MK_DEPLOY % why)
        skip = kind == "marketing-skip"
        if skip:
            items, auto, memo = [], None, (text or "").strip()
        else:
            items, auto, memo, bad = parse_marketing(text)
            if bad:
                return self._done(rec, BAD_MK_ITEM % bad)
            if not items:
                return self._done(rec, NO_MK_ITEMS)
        memo = textutil.mask(memo)
        title = c.get("title") or c.get("name") or key
        with queues.locked():
            data = queues.load(queues.QA)
            refusal = queues.marketing_refusal(queues.marketing_of(data, key))
            if refusal:
                return self._done(rec, refusal)
            if self.dry_run:
                self.out("  할 일: qa.json 에 마케팅 항목(%s) · inbox %s 한 줄" % ("안 함" if skip else "접수", kind))
                return self._done(rec, RESULT_MK_SKIP % "Q-…" if skip else RESULT_MK % ("Q-…", queues.MK_AUTO_KO[auto]))
            body = queues.skip_text(key, title, memo) if skip else queues.marketing_text(key, title, items, auto, memo)
            item = queues.new_qa(data, queues.MK_CLASS, body, source="대시보드", now=self.now, change=key)
            if skip:
                item.update(status=queues.QS_SKIPPED, answer=memo, answeredAt=at or iso(self.now))
            queues.save(queues.QA, data)
        by = self.gate.name_of(who)
        if skip:
            result = RESULT_MK_SKIP % item["id"]
            self._notify("marketing-skip", key, "안 함", result, qa=item["id"], text=memo or None, by=by, sentAt=at or None)
        else:
            result = RESULT_MK % (item["id"], queues.MK_AUTO_KO[auto])
            self._notify("marketing", key, "받음", result, qa=item["id"], items=items, itemsKo=[queues.MK_ITEM_KO[i] for i in items],
                         text=memo, auto=auto, title=title, archivePath=c.get("archivePath"), pr=(c.get("pr") or {}).get("url"),
                         by=by, sentAt=at or None, row=rec.get("row"))
        return self._done(rec, result)

    def _deploy_unfinished(self, key):
        """Accept 반영이 끝나지 않았으면 까닭(진행 중 · 멈춤의 처리 결과), 끝났거나 기록이 없으면(7일 지남 · 채팅 병합) None."""
        a = self.actions["actions"].get(key)
        if not a or a.get("kind", "accept") != "accept":
            return None
        if a.get("step") != "done":
            return (a.get("result") or a.get("step") or "?")[:120]
        left = [it for it in ((a.get("deploy") or {}).get("items") or []) if it.get("state") not in deployplan.DONE]
        if left:
            return "남은 항목 %d개" % len(left)
        return None

    # (v1.3) propose: 저장소는 _handle 이 확인했다 → inbox 한 줄(오케스트레이터가 change 를 만들고 link-request 로 잇는다)
    # (v1.4) key auto = 저장소 미정 → 「접수 — 저장소 배분 대기」, inbox 줄의 repo · repoPath 는 null 이고 고를 수 있는 저장소(repos)를 싣는다.
    # 글이 없어도 첨부(음성 · 파일 · 링크)가 하나라도 있으면 받는다 — 둘 다 없으면 실패.
    def _on_propose(self, rec, short, text, at, who, maintenance=None, site=None):
        if site and site["eventId"] in self.site_fps:
            rec["duplicateOf"] = self.site_fps[site["eventId"]]
            return self._done(rec, "중복 — 이미 접수한 사이트 등록")
        if maintenance:
            pair = (maintenance["caseId"], maintenance["eventId"])
            if pair in self.maintenance_fps:
                rec["duplicateOf"] = self.maintenance_fps[pair]
                return self._done(rec, "중복 — 이미 접수한 유지보수 사건")
        p = parse_propose(text)
        if not p["text"] and not p["attachments"]:
            return self._done(rec, RESULT_EMPTY)
        auto = short == AUTO_KEY
        result = RESULT_AUTO if auto else RESULT_RECEIVED
        if self.dry_run:
            audio = sum(1 for a in p["attachments"] if a["kind"] == "audio")
            self.out("  할 일: inbox 에 새 요청 한 줄(%s%s · 계획 검토 %s · 첨부 %d개%s%s)" % (
                "저장소 미정 — 오케스트레이터가 배분" if auto else short,
                (" · 영업 연결 %s" % ",".join(v for k, v in sorted((p.get("link") or {}).items()) if k != "kind")) if p.get("link") else "",
                "먼저" if p["review"] else "없이 곧바로 구현",
                len(p["attachments"]), (" · 음성 %d" % audio) if audio else "", "" if p["text"] else " · 글 없음"))
        else:
            # (v1.18) po: 요청자가 「역할」 탭의 PO 인지(탭이 비어 owners 검사로 돌 때는 owners 가 모든 역할) — 참이면
            # new-change.sh 가 proposal 에 PO 요청 줄을 써 보드가 proposal 검토 없이 곧바로 「구현 중」에 둔다
            po = self._is_po(who) and rec.get("tab") != "영업"     # 영업 탭은 영업 권한으로만 — PO 가 써도 proposal 승인을 건너뛰지 않는다
            self._notify("propose", short, "received", result, fp=rec["fp"], who=who, po=po,
                         source=("영업 · %s" if p.get("link") else "대시보드 · %s") % self.gate.name_of(who), review=p["review"], hint=p["hint"],
                         text=p["text"], attachments=p["attachments"], sentAt=at or None, row=rec.get("row"),
                         link=p.get("link"), maintenance=maintenance, siteRegistration=site)
            if auto:
                self.inbox[-1].update(repo=None, repoPath=None, repos=[
                    {"short": r["short"], "repo": r.get("repo"), "path": (r.get("paths") or [None])[0]} for r in self.repo_list])
            else:
                repo = self.repos[short]
                # (원격 없는 저장소는 repo 가 null — 줄 모양을 늘 같게)
                self.inbox[-1].update(repo=repo.get("repo"), repoPath=(repo.get("paths") or [None])[0])
        if maintenance:
            rec["maintenance"] = maintenance
            self.maintenance_fps[pair] = rec["fp"]
        if site:
            rec["siteRegistration"] = site
            self.site_fps[site["eventId"]] = rec["fp"]
        return self._done(rec, result)

    # (v1.3) approve: 문서 하나 승인 → record.md 「## 승인」 절에 한 줄(커밋하지 않음). 계획 검토 change 에 세 문서
    # 승인이 모두 모이면 inbox 에 plan-approved 한 줄. 역할은 _handle 이 확인했다(role = 맞은 역할).
    # (v1.7) 누적 승인: 그 문서 앞의 아직 승인 안 된 문서(proposal → spec → design)도 같은 사람 · 같은 시각으로 함께 승인한다.
    # 앞 문서마다 문서가 있고 그 역할이 있어야 한다(하나라도 아니면 아무것도 쓰지 않고 거절). 줄 · inbox approve 줄은 문서마다 하나씩
    # (앞 문서부터 차례로), 함께 승인된 앞 문서의 inbox 줄에는 `with`(승인을 부른 뒤 문서).
    def _on_approve(self, rec, key, name, doc, role, at, who):
        c, err = self._doc_check(key, doc)
        if err:
            return self._done(rec, err)
        prev, err = self._prev_docs(c, doc, who)
        if err:
            return self._done(rec, err)
        approvals = c.setdefault("approvals", {})
        path, wt = self._record_of(c, name)
        if not path:
            return self._done(rec, "실패: 작업 트리가 없음 — 채팅으로")
        todo = prev + [(doc, role)]
        when, by = at or iso(self.now), self.gate.name_of(who)
        lines = [textutil.approval_line(when, d, roles.DOC_GROUP[d], by) for d, _ in todo]
        result = RESULT_APPROVED % (doc, roles.DOC_GROUP[doc])
        if prev:
            result += " · " + RESULT_WITH % " · ".join(d for d, _ in prev)
        for d, _ in todo:
            approvals[d] = {"at": when, "group": roles.DOC_GROUP[d], "by": by}
        done = bool(c.get("planReview")) and all(x in approvals for x in textutil.APPROVAL_DOCS)
        # (v1.5) 계획 검토가 아닌 change 가 아직 구현 전(접수 · proposal 검토)에서 proposal 승인 → 곧바로 구현 중
        # (v1.7) proposal 이 함께 승인돼도 같다
        start = not c.get("planReview") and any(d == "proposal" for d, _ in todo) and c.get("stage") in PRE_IMPL
        if done:
            result += " · " + RESULT_PLAN_DONE
        elif start:
            result += " · 구현 시작"
        if self.dry_run:
            self.out("  할 일: %s 「## 승인」 절에 %s(커밋 안 함) · inbox %s%s" % (
                path, " · ".join("「%s」" % x for x in lines), "한 줄" if len(lines) == 1 else "approve %d줄" % len(lines),
                " · 계획 승인 끝 → inbox plan-approved" if done else
                (" · proposal 승인 → inbox plan-approved(구현 시작)" if start else "")))
            for d, _ in todo:
                del approvals[d]
            return self._done(rec, result)
        body = gitlocal.read_text(path) if os.path.isfile(path) else None
        for line in lines:
            body = textutil.add_approval(body, line)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        rej = c.get("rejections") or {}
        for d, r in todo:
            rej.pop(d, None)                            # 다시 승인되면(함께 승인돼도) 거절이 풀린다
            group = roles.DOC_GROUP[d]
            self._notify("approve", key, "승인", RESULT_APPROVED % (d, group), doc=d, role=r, group=group,
                         who=who, by=by, path=path, worktree=wt, **({"with": doc} if d != doc else {}))
        if done or start:
            self._notify("plan-approved", key, "구현 시작", RESULT_PLAN_DONE if done else RESULT_IMPL_START,
                         approvals={k: dict(v) for k, v in approvals.items()}, path=path, worktree=wt)
            c["stage"] = "구현 중"
        return self._done(rec, result)

    @staticmethod
    def _has_doc(c, doc):
        d = c.get("docs") or {}
        return bool(d.get("specs") if doc == "spec" else d.get(doc))

    def _doc_check(self, key, doc, reject=False):
        """(v1.5) 승인 · 거절 공통 확인: change · 단계 · 문서 있음 · 이미 승인됨 · (거절만 — v1.7) 차례(proposal → spec → design).
        → (change, None) 또는 (change, 처리 결과 글). 승인의 앞 문서는 _prev_docs 가 본다(v1.7 누적 승인)."""
        c = self.changes.get(key)
        if not c:
            return None, "실패: 모르는 change"
        stage = c.get("stage") or "?"
        if stage in END_STAGES:
            return c, ENDED % stage
        if reject and stage == "스펙 반영 대기":
            return c, NO_REJECT_STAGE % stage
        if not self._has_doc(c, doc):
            return c, NO_DOC % doc
        approvals = c.get("approvals") or {}
        group = roles.DOC_GROUP[doc]
        if doc in approvals:
            return c, ("거절: 이미 승인됨 — %s(%s)" if reject else "이미 승인됨 — %s(%s)") % (doc, group)
        if reject:
            turn = textutil.turn_of(approvals)
            if turn != doc:
                return c, NOT_YOUR_TURN % turn
        return c, None

    def _prev_docs(self, c, doc, who):
        """(v1.7) 누적 승인 — doc 앞의 아직 승인 안 된 문서들(차례대로) → ([(문서, 맞은 역할)…], None) 또는 (None, 처리 결과 글).
        앞 문서가 아직 없으면 「실패: 아직 없는 문서 — <문서>」(첫 것), 역할이 없는 앞 문서가 있으면
        「거절: 앞 문서 proposal(PO) · spec(비즈니스) 승인이 먼저 — 그 역할이 없음」(없는 것 모두)."""
        approvals = c.get("approvals") or {}
        docs = textutil.APPROVAL_DOCS
        prev = [d for d in docs[:docs.index(doc)] if d not in approvals]
        for d in prev:
            if not self._has_doc(c, d):
                return None, NO_DOC % d
        out, lack = [], []
        for d in prev:
            err, role = self.gate.check(who, roles.DOC_ROLES[d])
            if err:
                lack.append("%s(%s)" % (d, roles.DOC_GROUP[d]))
            else:
                out.append((d, role))
        if lack:
            return None, PREV_NO_ROLE % " · ".join(lack)
        return out, None

    @staticmethod
    def _record_of(c, name):
        """작업 트리의 그 change record.md(없으면 그 change 폴더에 새로 만들 경로) → (경로 또는 None, 작업 트리)."""
        wt = (c.get("where") or {}).get("worktree")
        path = record_path(wt, name)
        if not path and wt and os.path.isdir(os.path.join(wt, CHANGES, name)):
            path = os.path.join(wt, CHANGES, name, "record.md")
        return path, wt

    # (v1.5) reject: 문서 하나 거절(까닭 필수). proposal 거절 = 버림(drop 길 그대로 — PR 이 있으면 닫음) · spec · design 거절 =
    # 작업자에게 되돌림. 둘 다 record.md 「## 승인」 절에 거절 줄(커밋하지 않음) · inbox 한 줄(까닭 원문은 text).
    def _on_reject(self, rec, key, name, doc, role, at, who, reason):
        c, err = self._doc_check(key, doc, reject=True)
        if err:
            return self._done(rec, err)
        group = roles.DOC_GROUP[doc]
        path, wt = self._record_of(c, name)
        pr = c.get("pr") or {}
        has_pr = bool(pr.get("number") and pr.get("state") == "OPEN")
        if not path and not (doc == "proposal" and has_pr):
            return self._done(rec, "실패: 작업 트리가 없음 — 채팅으로")
        when, by = at or iso(self.now), self.gate.name_of(who)
        line = textutil.reject_line(when, doc, group, by, reason)
        head = RESULT_REJECTED % (doc, group)
        if doc == "proposal":
            a = self.actions["actions"].get(key)
            if a and a["step"] not in TERMINAL and not self.dry_run:
                self._stop(a, "실패: 버림으로 멈춤")
            try:
                dropped = drop(self.ops, self.repos[key.split("/")[0]], c)
            except Planned:
                self.out("  할 일:\n" + "\n".join("    - " + x for x in self.ops.plan))
                self.ops.plan = []
                dropped = "버림 — PR 닫음(dry-run: 하지 않음)"
            except Exception as e:
                if isinstance(e, (GhError, gitlocal.GitError)):
                    raise
                dropped = str(e) if str(e).startswith("실패") else "실패: %s" % e
            if dropped.startswith("실패"):
                return self._done(rec, dropped)
            result, status, tail = "%s · %s" % (head, dropped), "버림", dropped
        else:
            result, status, tail = "%s · %s" % (head, RESULT_RETURNED), "되돌림", RESULT_RETURNED
        if self.dry_run:
            self.out("  할 일: %s 「## 승인」 절에 「%s」(커밋 안 함) · inbox 한 줄(reject · %s)" % (path or "(작업 트리 없음 — 줄 없음)", line, tail))
            if doc == "proposal":
                from . import discard   # (v1.8.1) 지울 것도 할 일로만 보인다
                result += discard.after_drop(self, key, "reject", reason)
            return self._done(rec, result)
        if path:
            body = gitlocal.read_text(path) if os.path.isfile(path) else None
            with open(path, "w", encoding="utf-8") as f:
                f.write(textutil.add_approval(body, line))
        c.setdefault("rejections", {})[doc] = {"at": when, "group": group, "by": by, "reason": textutil.reason_line(reason),
                                               "fixedAt": None}
        if doc == "proposal":
            c["stage"] = "버림"
            from . import discard   # (v1.8.1) 거절 줄을 쓴 뒤 작업 트리 · 가지 · 원격 가지를 지운다(보관본 14일)
            result += discard.after_drop(self, key, "reject", reason)
        elif c.get("stage") == "검수 대기":       # 거절을 걸어 둔 채 같은 회차의 Accept 가 지나가지 않게(다음 회차 단계와 같음)
            c["stage"] = "구현 중"
        self._notify("reject", key, status, result, doc=doc, role=role, group=group, who=who, by=by,
                     text=reason, path=path, worktree=wt)
        return self._done(rec, result)

    # (v1.8) answer: 승인 요청에 대한 답 — 먼저 온 답이 이긴다(뒤에 온 답은 「거절: 이미 답함(승인 · 12-07 10:21)」).
    # 역할은 그 요청의 역할(기본 PO). 답 글은 그대로 전한다(뜻을 읽지 않음). 「답한 사람」은 「<역할> · <표시 이름>」(메일 주소 없음).
    def _on_answer(self, rec, key, text, at, who):
        lines = (text or "").replace("\r\n", "\n").split("\n")
        tok = lines[0].strip() if lines else ""
        dec = queues.DECISIONS.get(tok[len("decision="):]) if tok.startswith("decision=") else None
        if not dec:
            return self._done(rec, NO_DECISION)
        body = "\n".join(lines[1:]).strip()
        if dec == "의견" and not body:
            return self._done(rec, NO_COMMENT)
        with queues.locked():
            data = queues.load(queues.ASKS)
            item = data["items"].get(key)
            if not item:
                return self._done(rec, NO_NUMBER)
            refusal = queues.answer_refusal(item)
            if refusal:
                return self._done(rec, refusal)
            err, role = self.gate.check(who, (item.get("role") or "po",))
            if err:
                return self._done(rec, err)
            by = "%s · %s" % (roles.ROLE_KO.get(role, role), self.gate.name_of(who))
            if self.dry_run:
                self.out("  할 일: asks.json %s → %s · inbox answer 한 줄%s" % (
                    key, dec, " · record.md 「## 승인 요청」 한 줄" if item.get("change") else ""))
                return self._done(rec, "%s — %s" % (dec, item.get("title") or key))
            queues.apply_answer(item, dec, body, by, "dashboard", at or iso(self.now))
            queues.save(queues.ASKS, data)
        path = None
        ck = item.get("change")
        if ck:
            c = self.changes.get(ck) or {}
            try:
                path = queues.write_record_line((c.get("where") or {}).get("worktree"), ck, queues.ask_record_line(item))
            except OSError as e:
                self.log("승인 요청 %s: record.md 에 쓰지 못함(%s)" % (key, type(e).__name__))
        self.inbox.append(queues.answer_inbox(item, self.now, "dashboard", role=role, path=path))
        return self._done(rec, queues.answer_result(item))

    # (v1.8) 질문: 확인함(상태를 바로 바꿈) · 다시 묻기(글 필수 — 오케스트레이터가 이어진 질문으로 받음) · change 로 바꾸기
    def _on_qa(self, rec, kind, key, text, at, who):
        body = (text or "").strip()
        if kind == "qa-followup" and not body:
            return self._done(rec, NO_FOLLOWUP)
        with queues.locked():
            data = queues.load(queues.QA)
            item = data["items"].get(key)
            if not item:
                return self._done(rec, NO_NUMBER)
            refusal = queues.qa_refusal(kind, item)
            if refusal:
                return self._done(rec, refusal)
            by = self.gate.name_of(who)
            if kind == "qa-ack":
                result, status = RESULT_ACKED % queues.first_line(item.get("text"), 60), queues.QS_ACKED
                if not self.dry_run:
                    item.update(status=queues.QS_ACKED, ackAt=at or iso(self.now), ackBy=by)
                    queues.save(queues.QA, data)
            elif kind == "qa-followup":
                result, status = RESULT_FOLLOWUP, "다시 묻기"
            else:
                result, status = RESULT_RECLASS, "change 로"
        if self.dry_run:
            self.out("  할 일: inbox %s 한 줄%s" % (kind, " · qa.json 상태 확인함" if kind == "qa-ack" else ""))
            return self._done(rec, result)
        self._notify(kind, key, status, result, text=body or None, cls=item.get("class"),
                     request=queues.first_line(item.get("text"), 200), by=by, sentAt=at or None)
        return self._done(rec, result)

    # -- 알림 · 저장
    def _is_po(self, who):
        """(v1.18) 보낸 사람이 「역할」 탭의 PO 인지 — 탭이 비어 owners 검사로 돌 때는 owners 가 모든 역할(owners 도 없으면 참).
        propose 줄 · (v1.19) 끝난 change 의 feedback 줄의 `po`(new-change.sh --po-request 를 붙일지)."""
        if self.gate.by_roles:
            return "po" in self.gate.roles_of(who)
        return not self.gate.owners or (who or "").strip().lower() in self.gate.owners

    def _notify(self, kind, key, status, result, **kw):
        line = {"at": iso(self.now), "kind": kind, "key": key, "status": status, "result": result}
        line.update({k: v for k, v in kw.items() if v is not None})
        self.inbox.append(line)

    def annotate(self, changes):
        annotate(changes, self.holds, self.actions)

    def _recover_sites(self):
        # 장부 저장 뒤 inbox 쓰기 중 중단되면 다음 회차에 누락된 사이트 등록만 복구한다.
        # 이미 쓴 줄은 행 지문으로 대조한다. 평상시에는 inbox 전체를 읽지 않는다.
        pending = dict(self.events.get("pendingSites", {}))
        if not pending:
            return
        try:
            with open(config.inbox_file(), encoding="utf-8") as stream:
                for raw in stream:
                    try:
                        line = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(line, dict) and line.get("siteRegistration") and isinstance(line.get("fp"), str):
                        pending.pop(line.get("fp"), None)
        except FileNotFoundError:
            pass
        self.inbox = [line for line in self.inbox if line.get("fp") not in self.events["pendingSites"]]
        self.inbox[:0] = [line for fp, line in pending.items() if fp not in self.requests]

    def save(self):
        if self.dry_run:
            return
        self._recover_sites()
        sites = {line["fp"]: line for line in self.inbox if line.get("siteRegistration")}
        if sites:
            self.events["pendingSites"] = sites
        else:
            self.events.pop("pendingSites", None)
        save_json(config.events_file(), self.events)
        save_json(config.holds_file(), self.holds)
        save_json(config.actions_file(), self.actions)
        if self.inbox:
            queues.append_inbox(self.inbox)
            self.inbox = []
        if sites:
            del self.events["pendingSites"]
            save_json(config.events_file(), self.events)


LINKABLE = ("propose", "scout-adopt")   # (v1.14) 조사 「채택」이 대신 낸 새 요청도 그 받은 사건 줄 지문으로 잇는다


def linked_result(rec, link):
    """propose · (v1.14) scout-adopt 줄의 처리 결과 글 — link-request 로 이어졌으면 「change 만듦 — <key>」 · 「실패: <까닭>」 ·
    「질문 Q-… 으로 접수」, 아니면 처리 기록의 결과 그대로. 「받은 사건」 결과 칸과 (v1.20) 「요청」 탭 결과 칸이 함께 쓴다."""
    res = rec.get("result")
    if link and rec.get("kind") == "propose" and res in (RESULT_RECEIVED, RESULT_AUTO):
        return link_result(link)
    if link and rec.get("kind") == "scout-adopt" and str(res or "").startswith("채택("):   # (v1.14) 채택 → 새 요청을 이음
        return link_result(link)
    return res


def link_keys(link):
    """requests.json 의 한 항목 → 이은 change key 목록(v1.4 `keys`, v1.3 `key`)."""
    ks = link.get("keys") or ([link["key"]] if link.get("key") else [])
    return [str(k) for k in ks if k]


def link_result(link):
    """requests.json 의 한 항목 → 그 propose 줄의 처리 결과 글(key 여럿은 「 · 」로 — v1.4)."""
    if link.get("qa"):               # (v1.8) 질문 · 단순 작업으로 접수
        return RESULT_QA % (link.get("qaClass") or "질문", link["qa"])
    ks = link_keys(link)
    if ks:
        return RESULT_MADE % KEY_SEP.join(ks)
    return "실패: %s" % (link.get("fail") or "까닭 없음")


def split_keys(keys):
    """`--key` 값들(되풀이 · 쉼표 목록) → 순서를 지킨 key 목록(같은 것은 한 번)."""
    if isinstance(keys, str):
        keys = [keys]
    out = []
    for k in keys or []:
        for part in str(k).split(","):
            part = part.strip()
            if part and part not in out:
                out.append(part)
    return out


def link_request(fp, key=None, fail=None, now=None, add=False):
    """(v1.3) `collect.py link-request` — propose 줄(행 지문)을 만든 change key 에, 또는 거절(--fail)로 잇는다.
    (v1.4) key 는 여럿 — 목록 · 쉼표 목록(저장소 미정 요청을 여러 저장소의 change 여럿으로 나눈 때).
    (v1.4) add=참(`--add`)이면 이미 이은 key 뒤에 덧붙인다(실패 기록이면 바꿈) — new-change.sh --event-fp 를
    같은 지문으로 여러 번 부르면 key 가 쌓인다. 아니면 예전처럼 덮어쓴다.
    다음 회차에 수집기가 그 줄의 처리 결과를 고쳐 쓴다. → (종료 코드, 알림 글)."""
    fp = (fp or "").strip().lower()
    if not re.match(r"^[0-9a-f]{40}$", fp):
        return 2, "지문은 40자 16진(inbox 줄의 fp)"
    keys = split_keys(key)
    if bool(keys) == bool(fail and str(fail).strip()):
        return 2, "--key 와 --fail 가운데 하나만"
    if add and not keys:
        return 2, "--add 는 --key 와만"
    bad = [k for k in keys if not KEY_RE.match(k)]
    if bad:
        return 2, "key 는 <저장소 약칭>/<change 이름>: %s" % bad[0]
    with ActionsLock():
        ev = load_json(config.events_file(), {}) or {}
        rec = (ev.get("processed") or {}).get(fp)
        if not rec or rec.get("kind") not in LINKABLE:
            return 3, "이 맥의 기록에 그 지문의 새 요청(propose) 줄이 없음"
        data = load_json(config.requests_file(), {}) or {}
        data.setdefault("version", 1)
        reqs = data.setdefault("requests", {})
        item = {"at": iso(now or time.time()), "repo": rec.get("key")}
        if add and reqs.get(fp):
            keys = split_keys(link_keys(reqs[fp]) + keys)
        if keys:
            item["key"] = keys[0]          # (v1.3 읽는 쪽을 위해 첫 key 도)
            item["keys"] = keys
        else:
            item["fail"] = " ".join(str(fail).split())[:300]
        reqs[fp] = item
        save_json(config.requests_file(), data)
    return 0, "이음: %s… → %s (다음 회차에 처리 결과를 고쳐 씀)" % (fp[:8], link_result(item))


def request_known(fp):
    """(v1.8) 그 지문의 새 요청(propose) 줄이 이 맥의 기록에 있는지 — qa.py new --from-request 가 질문을 만들기 전에."""
    fp = (fp or "").strip().lower()
    if not re.match(r"^[0-9a-f]{40}$", fp):
        return False
    with ActionsLock():
        rec = ((load_json(config.events_file(), {}) or {}).get("processed") or {}).get(fp)
    return bool(rec and rec.get("kind") in LINKABLE)


def link_request_qa(fp, qa_id, qa_class, now=None):
    """(v1.8) propose 줄(행 지문)을 질문(Q-…)에 잇는다 — 다음 회차에 그 줄의 처리 결과가 「질문 Q-… 으로 접수」로 바뀐다."""
    fp = (fp or "").strip().lower()
    with ActionsLock():
        data = load_json(config.requests_file(), {}) or {}
        data.setdefault("version", 1)
        data.setdefault("requests", {})[fp] = {"at": iso(now or time.time()), "qa": qa_id, "qaClass": qa_class}
        save_json(config.requests_file(), data)


def annotate(changes, holds=None, actions=None):
    """스냅숏 change 마다 hold · action(v1.2)."""
    holds = (holds if holds is not None else load_json(config.holds_file(), {}) or {}).get("holds", {})
    acts = (actions if actions is not None else load_json(config.actions_file(), {}) or {}).get("actions", {})
    for c in changes:
        h = holds.get(c["key"])
        c["hold"] = {"at": h.get("at")} if h else None
        a = acts.get(c["key"])
        c["action"] = ({"kind": "accept", "step": a["step"], "result": a["result"], "at": iso(a.get("at"))}
                       if a else None)
        if a and a["step"] == "blocked" and c.get("stage") not in ("종료", "스펙 반영 대기", "버림"):
            c["stage"] = "병합 실패"     # (v1.11) 검수 끝 · 풀리기를 기다리는 동안 검수 대기로 되돌아가지 않게
        # (v1.6) accept 가 고정한 반영 항목과 걸음별 상태가 있으면 그것을 보인다(deploy.json 을 읽은 목록 대신)
        items = ((a or {}).get("deploy") or {}).get("items")
        if items:
            c["deploy"] = {"items": [deployplan.public_item(it) for it in items], "error": None}
        else:
            c.setdefault("deploy", None)
    return changes


class ActionsLock:
    """actions.json · holds.json · events.json 을 고치는 동안 잡는 잠금(회차 잠금과 별개)."""

    def __enter__(self):
        config.ensure_dirs()
        self.f = open(config.actions_lock(), "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


def dry_run(repos, simulate=None, out=print, gh=None, client=None, now=None):
    """무엇을 할지만 출력한다 — 시트 · 저장소 · PR · 상태 파일 어느 것도 바꾸지 않는다(읽기만).
    simulate=(종류, key, 글) 이면 시트 대신 그 사건 하나를 처리한다고 치고 보인다(누가 검사는 건너뜀)."""
    from .sheet import make_client
    from .github import GitHub
    now = now or time.time()
    snap = load_json(config.SNAPSHOT_FILE, None)
    if not snap:
        out("스냅숏이 없음 — collect.py 를 한 번 돌린 뒤에 다시")
        return 1
    changes = snap.get("changes") or []
    out("[dry-run] 스냅숏 %s · change %d건 — 시트 · 저장소 · PR · 상태 파일은 바꾸지 않음" % (
        snap.get("generatedAt"), len(changes)))
    if simulate:
        kind, key, text = simulate
        rows = [[iso(now), "(시험 사건)", key, kind, text or "", "", ""]]
        out("시험 사건 하나: %s %s%s" % (kind, key, (" · 글 「%s」" % text) if text else ""))
    else:
        info = load_json(config.SHEET_FILE, None) or {}
        if not info.get("spreadsheetId"):
            out("시트 ID 가 없음(sheet.json)")
            return 1
        rows = read_rows(client or make_client(), info["spreadsheetId"])
        fresh = sum(1 for r in rows if any(x.strip() for x in r[:5]) and not r[5].strip())
        out("「받은 사건」 %d줄 · 처리 시각이 빈 줄 %d" % (len(rows), fresh))
    ops = Ops(gh=gh or GitHub(), dry_run=True)
    proc = Processor(repos, changes, ops=ops, now=now, log=lambda *a: None, dry_run=True, out=out)
    if simulate:
        proc.owners = set()
        proc.gate = roles.Gate(None, set())
    acts = [k for k, a in proc.actions["actions"].items() if a["step"] not in TERMINAL]
    out("진행 중인 accept %d건 · 보류 %d건" % (len(acts), len(proc.holds["holds"])))
    writes = proc.run(rows)
    if writes and not simulate:
        out("시트에 쓸 결과(쓰지 않음):")
        for rng, vals in writes:
            out("  %s ← %s" % (rng, " | ".join(str(v) for v in vals[0])))
    return 0
