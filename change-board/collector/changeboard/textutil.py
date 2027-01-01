"""change 문서 읽기 — 제목 · 「## 요청」 절 · 받은 때 · tasks 체크 수 · 유튜브 영상 — 과 가림(메일 · 전화 · 비밀값)."""
import re

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# 한국 휴대폰 · 지역 번호 · +82. 날짜(2026-12-05)나 커밋 해시는 0 으로 시작하지 않아 걸리지 않는다.
PHONE_RE = re.compile(
    r"(?<![\w\-])(?:"
    r"\+82[\s\-.]?(?:0)?1[016789][\s\-.]?\d{3,4}[\s\-.]?\d{4}"
    r"|01[016789][\s\-.]?\d{3,4}[\s\-.]?\d{4}"
    r"|0(?:2|[3-6][1-5]|70)[\s\-.]\d{3,4}[\s\-.]\d{4}"
    r")(?![\w\-])"
)
SECRET_RES = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"\b(?:sk|rk|pk)-(?:[A-Za-z0-9_\-]{2,}-)?[A-Za-z0-9_\-]{20,}"),   # OpenAI · Anthropic 등
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),                              # GitHub 토큰
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),                                  # Google API 키
    re.compile(r"\bya29\.[0-9A-Za-z_\-]{20,}"),                                # Google 접근 토큰
    re.compile(r"\b1//[0-9A-Za-z_\-]{30,}"),                                   # Google 갱신 토큰
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),                            # Slack
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                                       # AWS
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),  # JWT
    # 「password = …」 꼴: 값이 글자와 숫자가 섞인 16자 이상일 때만(설계 문서의 코드 조각은 그대로 둔다)
    re.compile(r"(?i)\b(password|passwd|client[_-]?secret|api[_-]?key|access[_-]?token|refresh[_-]?token|secret[_-]?key)"
               r"(\s*[:=]\s*['\"]?)([A-Za-z0-9_\-./+=]{16,})"),
]


def mask(text):
    if not text:
        return text
    for rx in SECRET_RES:
        text = rx.sub(_secret_sub, text)
    text = EMAIL_RE.sub("[메일 가림]", text)
    text = PHONE_RE.sub("[전화 가림]", text)
    return text


def sensitive_kinds(text):
    """(v1.8) 가림 꼴(mask 가 가리는 것)이 있으면 그 종류 이름들 — 값은 돌려주지 않는다. 없으면 빈 목록.
    승인 요청 · 질문 도구는 이런 글을 받지 않는다(시트 · inbox 에 남지 않게)."""
    out = []
    if not text:
        return out
    if any(rx.sub(_secret_sub, text) != text for rx in SECRET_RES):
        out.append("비밀값 · 토큰")
    if EMAIL_RE.search(text):
        out.append("메일 주소")
    if PHONE_RE.search(text):
        out.append("전화번호")
    return out


def _secret_sub(m):
    g = m.groups()
    if len(g) == 3:
        val = g[2]
        if not (re.search(r"\d", val) and re.search(r"[A-Za-z]", val)):
            return m.group(0)
        return "%s%s[비밀값 가림]" % (g[0], g[1])
    return "[비밀값 가림]"


def parse_title(proposal):
    if not proposal:
        return None
    for line in proposal.splitlines():
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip() or None
    return None


def why_title(proposal, limit=80):
    """H1 이 없는 표준 OpenSpec proposal: 「## Why」 첫 문장을 제목 대신(80자까지)."""
    body = section(proposal, "Why")
    if not body:
        return None
    for line in body.splitlines():
        s = re.sub(r"\*\*|__|`", "", line).strip()
        s = re.sub(r"^(?:[>#]+\s*|[-*+]\s+|\d+[.)]\s+)+", "", s).strip()
        if not s:
            continue
        m = re.search(r"^(.+?(?:다|요|음|함)\.)(?:\s|$)", s) or re.search(r"^(.+?\.)(?:\s|$)", s)
        if m and len(m.group(1)) <= limit:
            return m.group(1)
        return s if len(s) <= limit else s[:limit - 1] + "…"
    return None


_H2 = re.compile(r"^##\s+(.*)$")


def section(md, heading):
    """「## <heading>」 절의 본문(다음 ## 까지). 없으면 None."""
    if not md:
        return None
    lines = md.splitlines()
    out, inside = [], False
    for line in lines:
        m = _H2.match(line.strip())
        if m:
            if inside:
                break
            if m.group(1).strip() == heading:
                inside = True
                continue
        elif inside:
            out.append(line)
    if not inside:
        return None
    return "\n".join(out).strip()


def parse_request(proposal, limit=2000):
    body = section(proposal, "요청")
    if body is None:
        return None
    body = mask(body)
    return body[:limit]


_RECEIVED = re.compile(r"받은\s*때\s*[:：]\s*(\d{4}-\d{2}-\d{2})(?:[ T]+(\d{1,2}):(\d{2}))?")
_CREATED = re.compile(r"^created\s*:\s*['\"]?(\d{4}-\d{2}-\d{2})", re.M)


def parse_received_at(proposal, tz="+09:00"):
    """proposal 의 「받은 때: 2026-12-05 20:33」 → ISO. 시각이 없으면 날짜만."""
    if not proposal:
        return None
    m = _RECEIVED.search(proposal)
    if not m:
        return None
    d, hh, mm = m.group(1), m.group(2), m.group(3)
    if hh is None:
        return d
    return "%sT%02d:%s:00%s" % (d, int(hh), mm, tz)


# ---- 계획 검토 · 문서 승인(CONTRACT v1.3 「계획 검토」 · 「역할 · 문서 승인」) ----------------------------
# new-change.sh --review-plan 이 proposal.md 「## 요청」 절의 「받은 때」 줄 아래에 이 줄을 쓴다. 글자 그대로 견준다(앞뒤 빈칸만 무시).
# 이 글자는 CONTRACT.md 에 한 번 적어 두고 양쪽(이 파일 · .claude/tools/change/new-change.sh)이 그것을 따른다 —
# 바꾸면 셋을 함께 고치고, tests/test_newchange.py 가 둘이 맞는지 본다.
PLAN_REVIEW_LINE = "- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)"
# 문서 승인(대시보드 approve)은 그 change 의 record.md 「## 승인」 절에 수집기가 한 줄씩 쓴다(커밋하지 않음):
#   - <시각> · <문서> · <그룹> · <이름>      문서 = proposal · spec · design, 그룹 = PO · 비즈니스 · 아키텍트
# 이름은 「역할」 탭의 이름, 없으면 계정의 @ 앞 — 메일 주소는 쓰지 않는다(공개 저장소가 있다).
APPROVAL_HEAD = "## 승인"
APPROVAL_DOCS = ("proposal", "spec", "design")
APPROVAL_SEP = " · "


# (v1.17 · 2026-12-10 사용자 「채팅에 주는 일들은 그 프로포절 승인을 받을 필요 없어. 곧바로 승인된 거야. 그거는 곧바로 구현으로
# 넘어가면 되는 거야.」) new-change.sh --source 채팅 이 proposal.md 「## 요청」 절에 쓰는 기계 줄
# 「- 받은 때: <시각> · 받은 곳: 채팅」 — 사람 말이 아니라 도구가 쓴 칸이라 글자로 견준다.
SOURCE_PREFIX = "- 받은 때:"
SOURCE_SEP = "받은 곳:"
CHAT_SOURCE = "채팅"


def from_chat(proposal):
    """proposal.md 의 「받은 때 · 받은 곳」 줄이 받은 곳 = 채팅인지. 채팅 요청은 proposal 승인 없이 곧바로 구현한다."""
    if not proposal:
        return False
    for line in proposal.splitlines():
        t = line.strip()
        if t.startswith(SOURCE_PREFIX) and SOURCE_SEP in t:
            return t.split(SOURCE_SEP, 1)[1].strip().split(" ")[0] == CHAT_SOURCE
    return False


# (v1.18 · 2026-12-11) 요청자가 PO 인 change — proposal 승인 없이 곧바로 구현(채팅 요청과 같다). new-change.sh 가 inbox 의 propose
# 줄(po: true)을 보고 「받은 때」 줄 아래에 이 줄을 쓴다. 글자 그대로 — new-change.sh PO_REQUEST_LINE 과 같아야 한다(test_newchange 가 견줌).
# 사용자 원문: 「PO에 해당하는 사람이 올린 내용은 기본적으로 프로포즐에서 승인이 필요 없어 그냥 바로 그 다음 단계로 넘어가는 거야」
PO_REQUEST_LINE = "- 요청자 역할: PO(proposal 승인 없이 곧바로 구현)"
PO_REQUEST_FIELD = "- 요청자 역할: PO"


def po_requested(proposal):
    """proposal.md 에 PO 요청 줄이 있는지 — 있으면 보드가 proposal 검토 없이 곧바로 「구현 중」에 둔다."""
    # (2026-12-29) 칸의 값이 PO 이면 된다 — 괄호 안 설명이 다르게 적힌 change 가 「proposal 검토」에 이틀 멈춰 있었다(engine-actor-from-login).
    for line in (proposal or "").splitlines():
        t = line.strip()
        if t == PO_REQUEST_FIELD or t.startswith(PO_REQUEST_FIELD + "("):
            return True
    return False


def plan_marked(proposal):
    """proposal.md 에 계획 검토 표시 줄이 있는지."""
    return bool(proposal) and any(line.strip() == PLAN_REVIEW_LINE for line in proposal.splitlines())


def _approval_span(lines):
    """「## 승인」 절의 [시작(머리 줄), 끝) 줄 번호. 없으면 None."""
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if start is None:
            if s == APPROVAL_HEAD:
                start = i
        elif s.startswith("## ") or s.startswith("# "):
            return start, i
    return (start, len(lines)) if start is not None else None


def approval_line(when, doc, group, name):
    name = " ".join(str(name or "?").replace("·", " ").split())[:40] or "?"
    return "- %s%s%s%s%s%s%s" % (when, APPROVAL_SEP, doc, APPROVAL_SEP, group, APPROVAL_SEP, name)


def parse_approvals(record):
    """record.md 「## 승인」 절 → {문서: {"at", "group", "by"}} (문서마다 첫 줄). 약속한 꼴의 줄만 읽는다."""
    out = {}
    if not record:
        return out
    lines = record.splitlines()
    span = _approval_span(lines)
    if not span:
        return out
    for line in lines[span[0] + 1:span[1]]:
        s = line.strip()
        if not s.startswith("- "):
            continue
        parts = s[2:].split(APPROVAL_SEP)
        if len(parts) != 4 or parts[1].strip() not in APPROVAL_DOCS:
            continue
        doc = parts[1].strip()
        if doc not in out:
            out[doc] = {"at": parts[0].strip(), "group": parts[2].strip(), "by": parts[3].strip()}
    return out


def add_approval(record, line):
    """record.md 글(없으면 None)에 승인 줄을 넣은 새 글 — 「## 승인」 절 끝(없으면 글 끝에 절을 만든다)."""
    return add_to_section(record, APPROVAL_HEAD, line)


def _section_span(lines, head):
    """그 머리(「## …」) 절의 [시작(머리 줄), 끝) 줄 번호. 없으면 None."""
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if start is None:
            if s == head:
                start = i
        elif s.startswith("## ") or s.startswith("# "):
            return start, i
    return (start, len(lines)) if start is not None else None


def add_to_section(record, head, line):
    """record.md 글(없으면 None)에 한 줄을 넣은 새 글 — 그 절 끝(없으면 글 끝에 절을 만든다).
    (v1.8) 「## 승인 요청」 · 「## 연구」 도 같은 길."""
    if not record:
        return "%s\n\n%s\n" % (head, line)
    lines = record.splitlines()
    span = _section_span(lines, head)
    if not span:
        sep = "" if record.endswith("\n\n") else ("\n" if record.endswith("\n") else "\n\n")
        return "%s%s%s\n\n%s\n" % (record, sep, head, line)
    end = span[1]
    while end > span[0] + 1 and not lines[end - 1].strip():
        end -= 1
    ins = [line]
    if end == span[0] + 1:
        ins = [""] + ins          # 머리 줄 바로 아래면 빈 줄 하나
    if end == span[1] and end < len(lines):
        ins = ins + [""]          # 다음 절과 붙지 않게
    return "\n".join(lines[:end] + ins + lines[end:]) + "\n"


def record_has_work(record):
    """「## 승인」 절(수집기가 쓰는 것)을 뺀 record.md 에 글이 있는지 — 승인만 있는 record 는 「기록」이 아니다
    (그렇지 않으면 계획 승인만 받은 change 가 「검수 대기」로 보인다)."""
    if not record:
        return False
    lines = record.splitlines()
    # (v1.8) 「## 승인 요청」 · 「## 연구」 절도 수집기 · 도구가 쓴다 — 그것만 있으면 기록이 아님
    for head in (PREFLIGHT_HEAD, PRIOR_HEAD, APPROVAL_HEAD, ASK_RECORD_HEAD, RESEARCH_HEAD, VIDEO_REQ_HEAD, LEVEL_HEAD):
        span = _section_span(lines, head)
        if span:
            lines = lines[:span[0]] + lines[span[1]:]
    return any(line.strip() for line in lines)


# ---- 검수 요청(CONTRACT v1.3 「검수 요청」) ------------------------------------------------------------
# 열린 PR 이 없는 change(원격 없는 저장소 · 코드 없는 change)는 record.md 에 이 줄이 있어야 「검수 대기」다 — record.md 가
# 있다는 것만으로는 일이 끝났는지 모른다(작업 중에도 record.md 를 쓴다). 일을 마친 오케스트레이터가
# .claude/tools/change/review-request.sh <change 폴더> 로 쓰고, 다시 일을 시작하면 --clear 로 지운다.
#   - 검수 요청 · <YYYY-MM-DD HH:MM>
# 앞 글자(「- 검수 요청 · 」)를 그대로 견준다. 코드 울타리(```) 안의 줄은 보지 않는다(설명에 예로 적은 줄).
REVIEW_REQUEST_PREFIX = "- 검수 요청 · "


def review_requested(record):
    """record.md 의 검수 요청 줄 → 그 시각 글(마지막 줄), 없으면 None."""
    if not record:
        return None
    found, fence = None, False
    for line in record.splitlines():
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if not fence and s.startswith(REVIEW_REQUEST_PREFIX):
            when = s[len(REVIEW_REQUEST_PREFIX):].strip()
            if when:
                found = when
    return found


def plan_review_state(proposal, record=None):
    """→ None(계획 검토 없이 곧바로 구현) · "pending"(세 문서 승인을 기다림) · "approved"(proposal · spec · design 모두 승인)."""
    if not plan_marked(proposal):
        return None
    got = parse_approvals(record)
    return "approved" if all(d in got for d in APPROVAL_DOCS) else "pending"


# ---- 문서 거절 · 순서(CONTRACT v1.5 「문서 거절」) ------------------------------------------------------
# 거절도 「## 승인」 절에 수집기가 한 줄씩 쓴다(커밋하지 않음). 승인 줄(네 마디)과 마디 수가 달라 v1.4 수집기는 이 줄을 읽지 않는다:
#   - <시각> · <문서> · 거절 · <그룹> · <이름> · 까닭: <까닭 한 줄>
# 까닭은 마지막 마디라 안에 「 · 」가 있어도 된다. 여러 줄 까닭은 「 / 」로 이어 한 줄로(원문 전체는 inbox), 메일 · 전화 · 비밀값은 가린다.
REJECT_WORD = "거절"
REASON_PREFIX = "까닭: "
REASON_MAX = 300
# new-change.sh 가 --proposal-file 없이 proposal.md 의 「## 해석한 의도」 · 「## Why」 · 「## What Changes」 에 쓰는 자리 글은
# 괄호로 싼 한 줄이다(예: 「(오케스트레이터가 채운다 — …)」, 2026-12-06 전에는 「(계획 단계에서 씀)」). 그런 절만 있으면 proposal 은
# 아직 「요청뿐」(단계 「접수」). tests/test_newchange.py 가 실제 new-change.sh 로 만든 proposal 로 견준다.
PROPOSAL_PLACEHOLDER = "(계획 단계에서 씀)"
# 수집기 · 도구가 쓰는 record.md 절 — 구현 흔적으로 치지 않는다(승인 · 거절 줄, 피드백, 검수 요청)
# (v1.8) 승인 요청(대시보드 · 채팅 답) · 연구(추가 연구 · 기술 검증 요청과 결론) 절도 수집기 · 도구가 쓴다
ASK_RECORD_HEAD = "## 승인 요청"
RESEARCH_HEAD = "## 연구"
LEVEL_HEAD = "## 영향 수준"        # (v1.38) 만들기 전의 예상도 적는다 — 이 절만으로는 구현한 흔적이 아니다
VIDEO_REQ_HEAD = "## 영상 요청"   # (v1.10) 영상 만들기 요청 · 진행 — 영상 링크 자체는 사람 · 작업자가 쓰는 「## 영상」 절
PREFLIGHT_HEAD = "## 구현 전 확인"   # (v1.35) 만들기 전에 도구가 쓰는 절(preflight.py)
PRIOR_HEAD = "## 기존 설계 조사"     # (v1.36) 앞선 change 의 그때 설계를 조사한 결과(prior.py)
TOOL_SECTIONS = (PREFLIGHT_HEAD, PRIOR_HEAD, APPROVAL_HEAD, "## 피드백", "## 검수 요청", ASK_RECORD_HEAD, RESEARCH_HEAD, VIDEO_REQ_HEAD, LEVEL_HEAD)

# (v1.8) 「## 연구」 절 — 기계 꼴 줄 둘(사람 말의 뜻은 읽지 않는다):
#   수집기(research 사건):   - 연구 요청 · <시각> · <역할> · <글 첫 줄>
#   tech-spike 스킬:         - 연구 · <시각> · <이름> · <진행 중|가능|조건부 가능|불가|중단> · research/<YYYYMMDD>-<이름>.md
# 절 안의 마지막 줄이 지금 상태: 요청 줄이면 「요청됨」, 연구 줄이면 그 상태(진행 중 = 하는 중, 그 밖은 끝).
RESEARCH_REQ = "- 연구 요청"
RESEARCH_LINE = "- 연구"
RESEARCH_REQUESTED, RESEARCH_RUNNING = "요청됨", "진행 중"
RESEARCH_RESULTS = ("가능", "조건부 가능", "불가", "중단")
RESEARCH_TEXT_MAX = 200
SEP_RESEARCH = " · "


def kst_minute(when):
    """ISO 시각 → 「YYYY-MM-DD HH:MM」(한국 시각). 못 읽으면 앞 16자."""
    import datetime as _dt
    s = str(when or "").strip()
    try:
        t = _dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if t.tzinfo is not None:
            t = t.astimezone(_dt.timezone(_dt.timedelta(hours=9)))
        return t.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return s[:16].replace("T", " ")


def research_request_line(when, role_ko, text):
    """research 사건 → 「## 연구」 한 줄. 글은 첫 줄만(가림 · 200자까지 — 마지막 마디라 「 · 」가 있어도 된다)."""
    first = next((x.strip() for x in (text or "").splitlines() if x.strip()), "")
    first = " ".join((mask(first) or "").split())
    if len(first) > RESEARCH_TEXT_MAX:
        first = first[:RESEARCH_TEXT_MAX - 1] + "…"
    return SEP_RESEARCH.join([RESEARCH_REQ, kst_minute(when), role_ko, first or "(글 없음)"])


def parse_research(record):
    """record.md 「## 연구」 절 → {"state": 요청됨|진행 중|가능|조건부 가능|불가|중단, "at", "name", "report", "requests": N} 또는 None.
    약속한 꼴의 줄만 읽는다(코드 블록 · 다른 절 · 꼴이 다른 줄은 건너뜀)."""
    if not record:
        return None
    lines = record.splitlines()
    span = _section_span(lines, RESEARCH_HEAD)
    if not span:
        return None
    cur, requests, fence = None, 0, False
    for line in lines[span[0] + 1:span[1]]:
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence or not s.startswith("- "):
            continue
        parts = [x.strip() for x in s.split(SEP_RESEARCH)]
        if parts[0] == RESEARCH_REQ and len(parts) >= 3:
            requests += 1
            cur = {"state": RESEARCH_REQUESTED, "at": parts[1], "name": "", "report": ""}
        elif parts[0] == RESEARCH_LINE and len(parts) >= 4 and (parts[3] == RESEARCH_RUNNING or parts[3] in RESEARCH_RESULTS):
            cur = {"state": parts[3], "at": parts[1], "name": parts[2], "report": SEP_RESEARCH.join(parts[4:])}
    if cur is None:
        return None
    cur["requests"] = requests
    return cur


# (v1.10) 「## 영상 요청」 절 — 기계 꼴 줄 둘(사람 말의 뜻은 읽지 않는다):
#   수집기(video 사건):    - 영상 요청 · <시각> · <역할> · <글 첫 줄 또는 (글 없음)>
#   작업자(video.sh):      - 영상 · <시각> · <만드는 중|못 만듦> · <메모>
# 절 안의 마지막 줄이 지금 상태. 영상이 다 되면 작업자는 「## 영상」 절에 유튜브 링크를 쓴다 — 링크가 있으면 상태보다 링크가 앞선다.
VIDEO_REQ = "- 영상 요청"
VIDEO_LINE = "- 영상"
VIDEO_REQUESTED, VIDEO_RUNNING, VIDEO_FAILED = "요청됨", "만드는 중", "못 만듦"
VIDEO_STATES = (VIDEO_REQUESTED, VIDEO_RUNNING, VIDEO_FAILED)


def video_request_line(when, role_ko, text):
    """video 사건 → 「## 영상 요청」 한 줄(글은 첫 줄만 · 가림 · 200자까지)."""
    first = next((x.strip() for x in (text or "").splitlines() if x.strip()), "")
    first = " ".join((mask(first) or "").split())
    if len(first) > RESEARCH_TEXT_MAX:
        first = first[:RESEARCH_TEXT_MAX - 1] + "…"
    return SEP_RESEARCH.join([VIDEO_REQ, kst_minute(when), role_ko, first or "(글 없음)"])


def video_state_line(when, state, note=""):
    """작업자가 쓰는 진행 줄 — state 는 만드는 중 · 못 만듦."""
    if state not in (VIDEO_RUNNING, VIDEO_FAILED):
        raise ValueError("영상 상태는 %s · %s 만" % (VIDEO_RUNNING, VIDEO_FAILED))
    note = " ".join((mask(note or "") or "").split())[:RESEARCH_TEXT_MAX]
    return SEP_RESEARCH.join([VIDEO_LINE, kst_minute(when), state] + ([note] if note else []))


def parse_video_request(record):
    """record.md 「## 영상 요청」 절 → {"state": 요청됨|만드는 중|못 만듦, "at", "note", "requests": N} 또는 None."""
    if not record:
        return None
    lines = record.splitlines()
    span = _section_span(lines, VIDEO_REQ_HEAD)
    if not span:
        return None
    cur, requests, fence = None, 0, False
    for line in lines[span[0] + 1:span[1]]:
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence or not s.startswith("- "):
            continue
        parts = [x.strip() for x in s.split(SEP_RESEARCH)]
        if parts[0] == VIDEO_REQ and len(parts) >= 3:
            requests += 1
            cur = {"state": VIDEO_REQUESTED, "at": parts[1], "note": ""}
        elif parts[0] == VIDEO_LINE and len(parts) >= 3 and parts[2] in (VIDEO_RUNNING, VIDEO_FAILED):
            cur = {"state": parts[2], "at": parts[1], "note": SEP_RESEARCH.join(parts[3:])}
    if cur is None:
        return None
    cur["requests"] = requests
    return cur


def video_state_text(videos, req):
    """(v1.10) 「변경」 탭 「영상 만들기」 칸: 영상이 있으면 `있음 · N편`, 없으면 요청 상태 `<상태> · <시각>[ · <메모>]`,
    요청도 없으면 `없음`."""
    if videos:
        return "있음 · %d편" % len(videos)
    if not req:
        return "없음"
    return SEP_RESEARCH.join([req["state"], req.get("at") or ""] + ([req["note"]] if req.get("note") else []))


def research_text(r):
    """(v1.8) 「변경」 탭 「연구」 칸: `<상태> · <시각>[ · <이름>]` — 상태는 요청됨 · 진행 중 · 가능 · 조건부 가능 · 불가 · 중단."""
    if not r:
        return ""
    return SEP_RESEARCH.join([r["state"], r.get("at") or ""] + ([r["name"]] if r.get("name") else []))


def reason_line(text):
    """거절 까닭 → record.md 한 줄(줄바꿈은 「 / 」, 가림, 300자까지)."""
    parts = [" ".join(x.split()) for x in (text or "").replace("\r", "\n").split("\n")]
    s = " / ".join(x for x in parts if x)
    s = mask(s) or ""
    return s if len(s) <= REASON_MAX else s[:REASON_MAX - 1] + "…"


def reject_line(when, doc, group, name, reason):
    name = " ".join(str(name or "?").replace("·", " ").split())[:40] or "?"
    return "- " + APPROVAL_SEP.join([when, doc, REJECT_WORD, group, name, REASON_PREFIX + reason_line(reason)])


def parse_decisions(record):
    """「## 승인」 절 → {"approvals": {문서: {at, group, by}}(문서마다 첫 승인 줄), "rejects": {문서: [{at, group, by, reason}…]}(차례대로)}."""
    out = {"approvals": {}, "rejects": {}}
    if not record:
        return out
    lines = record.splitlines()
    span = _approval_span(lines)
    if not span:
        return out
    for line in lines[span[0] + 1:span[1]]:
        s = line.strip()
        if not s.startswith("- "):
            continue
        parts = s[2:].split(APPROVAL_SEP)
        if len(parts) < 4 or parts[1].strip() not in APPROVAL_DOCS:
            continue
        doc = parts[1].strip()
        if len(parts) == 4:
            out["approvals"].setdefault(doc, {"at": parts[0].strip(), "group": parts[2].strip(), "by": parts[3].strip()})
            continue
        rest = APPROVAL_SEP.join(parts[5:])
        if parts[2].strip() != REJECT_WORD or len(parts) < 6 or not rest.startswith(REASON_PREFIX):
            continue
        out["rejects"].setdefault(doc, []).append({"at": parts[0].strip(), "group": parts[3].strip(), "by": parts[4].strip(),
                                                   "reason": rest[len(REASON_PREFIX):].strip()})
    return out


def parse_rejections(record):
    """지금 걸려 있는 거절 → {문서: {at, group, by, reason}}: 승인되지 않은 문서의 마지막 거절 줄(승인되면 풀림)."""
    d = parse_decisions(record)
    return {doc: rs[-1] for doc, rs in d["rejects"].items() if rs and doc not in d["approvals"]}


def turn_of(approvals):
    """승인 차례 — proposal → spec → design 가운데 아직 승인 안 된 첫 문서(모두 승인됐으면 None)."""
    for doc in APPROVAL_DOCS:
        if doc not in (approvals or {}):
            return doc
    return None


def proposal_written(proposal):
    """proposal 이 「요청뿐」이 아닌지: 제목 · 「## 요청」 절 밖의 ## 절에 자리표시가 아닌 글이 있으면 참."""
    if not proposal:
        return False
    cur, body = None, {}
    for line in proposal.splitlines():
        m = _H2.match(line.strip())
        if m:
            cur = m.group(1).strip()
            body.setdefault(cur, [])
            continue
        if cur is not None:
            body[cur].append(line)
    for name, lines in body.items():
        if name == "요청":
            continue
        text = "\n".join(lines).strip()
        if text and not is_placeholder(text):
            return True
    return False


def is_placeholder(text):
    """new-change.sh 의 자리 글: 괄호로 싼 한 줄."""
    t = (text or "").strip()
    return t == PROPOSAL_PLACEHOLDER or ("\n" not in t and t.startswith("(") and t.endswith(")"))


def record_has_impl(record):
    """구현 흔적으로서의 record.md: 수집기 · 도구가 쓰는 절(승인 · 피드백 · 검수 요청)과 맨 위 「# 」 머리를 뺀 곳에 글이 있는지."""
    if not record:
        return False
    skip = False
    for line in record.splitlines():
        s = line.strip()
        if s.startswith("## "):
            skip = s in TOOL_SECTIONS
            continue
        if skip or not s or (s.startswith("# ") and not s.startswith("## ")):
            continue
        return True
    return False


def parse_created(openspec_yaml):
    if not openspec_yaml:
        return None
    m = _CREATED.search(openspec_yaml)
    return m.group(1) if m else None


_TASK = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[([ xX])\]")


def count_tasks(tasks):
    if not tasks:
        return None
    done = total = 0
    for line in tasks.splitlines():
        m = _TASK.match(line)
        if m:
            total += 1
            if m.group(1) in "xX":
                done += 1
    return [done, total] if total else None


def task_items(tasks):
    """(v1.28) tasks.md 의 체크 항목 → [[상태, 글], …](2 마침 · 0 남음, 문서 차례). count_tasks 와 같은 줄만."""
    out = []
    for line in (tasks or "").splitlines():
        m = _TASK.match(line)
        if m:
            text = " ".join(_MD_DECOR.sub("", line[m.end():]).split())
            if text:
                out.append([2 if m.group(1) in "xX" else 0, text])
    return out


_YT = re.compile(
    r"(?:https?://)?(?:www\.|m\.)?(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^\s)\]|]*&)?v=|shorts/|embed/|live/))"
    r"([A-Za-z0-9_\-]{11})(?![A-Za-z0-9_\-])"
)
_MD_DECOR = re.compile(r"[*_`#>\[\]]")


# 같은 줄에서 영상 이름이 되는 말 — 링크 바로 앞 구간에서 가장 가까운 것(「구현 설명: … 데모 화면 …」은 설명)
_KIND_WORDS = ("설명", "데모")
# 다시 찍어 밀려난 영상 표시(기계 꼴): 링크 앞 글(괄호 안 제외)이나 그 줄이 속한 제목에 이 말이 있으면 이전 판
OLD_VIDEO_MARKS = ("이전 버전", "이전 판", "이전 영상", "예전")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$")


def _strip_parens(s):
    """괄호 안 글을 뺀다(겹친 괄호도) — 「데모(대역 — … 그림 읽기(실제 모델) …)」의 설명 글이 이름이 되지 않게."""
    out, depth = [], 0
    for ch in s:
        if ch in "(（":
            depth += 1
        elif ch in ")）" and depth:
            depth -= 1
        elif not depth:
            out.append(ch)
    return "".join(out)


def _last_kind(seg):
    best, at = None, -1
    for w in _KIND_WORDS:
        i = seg.rfind(w)
        if i > at:
            best, at = w, i
    return best


def _label_for(line, start, prev_end=0, prev_label=None):
    s = line.strip()
    if s.startswith("|"):
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells:
            first = _MD_DECOR.sub("", cells[0])
            first = _strip_parens(first).strip()
            if first and not _YT.search(first):
                return _last_kind(first) or first[:20]
        return ""
    seg = _strip_parens(line[prev_end:start])
    kind = _last_kind(seg)
    if kind:
        return kind
    if prev_label is not None:          # 「데모: 링크 · 링크」 — 같은 줄 앞 링크의 이름을 이어 씀
        return prev_label
    before = _MD_DECOR.sub("", seg).strip(" -:·|\t")
    if before and len(before) <= 20:
        return before
    return _last_kind(_strip_parens(line)) or ""


def _is_old(line, start, heading):
    before = _strip_parens(line[:start])
    return any(m in before for m in OLD_VIDEO_MARKS) or any(m in heading for m in OLD_VIDEO_MARKS)


def find_videos(*texts, with_old=False):
    """record.md · proposal.md 의 유튜브 링크 → [{id, label}]. 다시 찍어 밀려난 영상(「이전 버전: 링크」 ·
    「## 이전 버전」 아래)은 빼고 지금 판만 돌려준다 — 같은 영상이 여러 편으로 보이지 않게.
    with_old=True 면 이전 판도 {old: True} 로 붙여 돌려준다. 같은 id 가 한 곳에서라도 지금 판이면 지금 판."""
    order, info = [], {}
    for text in texts:
        if not text:
            continue
        heading = ""
        for line in text.splitlines():
            h = _HEADING.match(line)
            if h:
                heading = _strip_parens(h.group(1))
                continue
            prev_end, prev_label = 0, None
            for m in _YT.finditer(line):
                vid = m.group(1)
                label = _label_for(line, m.start(), prev_end, prev_label)
                old = _is_old(line, m.start(), heading)
                prev_end, prev_label = m.end(), label
                if vid not in info:
                    order.append(vid)
                    info[vid] = {"id": vid, "label": label, "old": old}
                elif info[vid]["old"] and not old:
                    info[vid] = {"id": vid, "label": label, "old": False}
    out = []
    for vid in order:
        v = info[vid]
        if v["old"] and not with_old:
            continue
        out.append(dict(v) if with_old else {"id": v["id"], "label": v["label"]})
    if with_old:                         # 지금 판 먼저, 이전 판은 뒤로
        out.sort(key=lambda v: v["old"])
    return out


def truncate_cell(text, limit=45000, suffix="…(잘림)"):
    if text is None:
        return ""
    if len(text) <= limit:
        return text
    return text[: limit - len(suffix)] + suffix


# ---- (v1.13) 유형 · 고치는 change · 받은 곳 · 피드백 줄 · 제작 파일 -------------------------------------------------
# 모두 도구가 쓰는 기계 꼴 줄이다(사람 말의 뜻은 읽지 않는다 — 유형은 사람 · 모델이 정해 이 줄 · 시트 칸 · types.json 에 적는다).
#   proposal.md 「## 요청」:  - 받은 때: <YYYY-MM-DD HH:MM> · 받은 곳: <채팅 | 대시보드 · <이름> | …>   (new-change.sh — v1.3)
#                            - 유형: <결함 수정|기능 추가|개선|운영|문서 · 영상|조사>               (new-change.sh --type — v1.13)
#                            - 고치는 change: <약칭>/<이름>                                        (new-change.sh --follows — v1.13)
#                            - 같은 이슈: <같은 문제 다시|같은 요청 다시>[ · <까닭>]               (new-change.sh --follows-kind · --follows-why — v1.15)
#   record.md 「## 피드백」:  - <ISO 시각> — <글 첫 줄>                                              (수집기 feedback 사건 — v1.2)
#   record.md 어디든:        - 제작 파일 삭제 · <YYYY-MM-DD HH:MM>[ · <메모>]  /  - 제작 파일 남김 · <시각>[ · <까닭>]   (영상 브리프 8번 — v1.13)
TYPE_PREFIX = "- 유형: "
FOLLOWS_PREFIX = "- 고치는 change: "
SAME_ISSUE_PREFIX = "- 같은 이슈: "          # (v1.15) 고치는 change 의 kind · 까닭(이 줄이 없어도 고치는 change 는 재작업으로 셈)
SAME_ISSUE_KO = {"같은 문제 다시": "same-problem", "같은 요청 다시": "same-request", "same-problem": "same-problem", "same-request": "same-request"}
SOURCE_MARK = "받은 곳: "
FEEDBACK_HEAD = "## 피드백"
PROD_DELETED_PREFIX = "- 제작 파일 삭제 · "
PROD_KEPT_PREFIX = "- 제작 파일 남김 · "
_FEEDBACK_LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:[+-]\d{2}:?\d{2}|Z)?) — ")
_KEY_RE = re.compile(r"^[A-Za-z0-9._-]+/[a-z0-9][a-z0-9-]*$")


def _request_lines(proposal):
    """「## 요청」 절의 줄들(앞뒤 빈칸을 뗀 것). 절이 없으면 []."""
    body = section(proposal, "요청")
    return [x.strip() for x in (body or "").splitlines()]


def parse_type_line(proposal):
    """proposal 「## 요청」 의 `- 유형: <값>` → 값 글(그대로 — 맞는 유형인지는 people.norm_type). 없으면 None."""
    for s in _request_lines(proposal):
        if s.startswith(TYPE_PREFIX):
            return s[len(TYPE_PREFIX):].strip() or None
    return None


def parse_follows(proposal):
    """proposal 「## 요청」 의 `- 고치는 change: <key>` → key(꼴이 맞을 때만), 없으면 None."""
    for s in _request_lines(proposal):
        if s.startswith(FOLLOWS_PREFIX):
            key = s[len(FOLLOWS_PREFIX):].strip().strip("`")
            return key if _KEY_RE.match(key) else None
    return None


def parse_same_issue(proposal):
    """(v1.15) proposal 「## 요청」 의 `- 같은 이슈: <같은 문제 다시|같은 요청 다시>[ · <까닭>]` → (kind, 까닭) — 모르는 kind 면 (None, None)."""
    for s in _request_lines(proposal):
        if s.startswith(SAME_ISSUE_PREFIX):
            rest = s[len(SAME_ISSUE_PREFIX):].strip()
            head, _, why = rest.partition(" · ")
            kind = SAME_ISSUE_KO.get(" ".join(head.split()))
            if not kind:
                return None, None
            why = " ".join(why.split())
            if why.startswith("까닭:"):
                why = why[3:].strip()
            return kind, (mask(why)[:200] or None)
    return None, None


# ---- (v1.23) 영업 연결 줄 ------------------------------------------------------------------------------------------
# 영업 비서의 「개발로 보내기」가 propose 글 끝에 붙인 `연결:` 묶음의 ID 들을 new-change.sh --link 가 proposal 「## 요청」에 한 줄로 남긴다:
#   - 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123        (영업기회는 없을 수 있음 · 고객 또는 이슈 하나는 있어야 함)
# 연결의 원천은 이 한 줄이다(git 에는 ID 만 — 고객 이름 · 연락처 금지). ID 꼴은 정확히 맞는지만 본다(뜻을 읽지 않는다).
LINK_PREFIX = "- 고객: "
CUSTOMER_ID_RE = re.compile(r"^CU-\d{4,}$")
OPPORTUNITY_ID_RE = re.compile(r"^OP-\d{4,}$")
ISSUE_ID_RE = re.compile(r"^IS-\d{4,}$")
SITE_ID_RE = re.compile(r"^ST-\d{4,}$")           # (CS) 사이트 ID — CS 시트가 정한다
LINK_KINDS = ("개발", "조사", "데모")            # `연결:` 묶음의 유형= 값(사람이 고름 — 뜻을 읽어 고르지 않는다)


def link_line(customer=None, opportunity=None, issue=None, site=None):
    """ID 들 → proposal 줄(`- 고객: … · 영업기회: … · 이슈: …`). 고객이 없고 이슈만 있어도 `- 고객: -` 로 자리를 지킨다."""
    parts = [LINK_PREFIX + (customer or "-")]
    if opportunity:
        parts.append("영업기회: " + opportunity)
    if issue:
        parts.append("이슈: " + issue)
    if site:
        parts.append("사이트: " + site)
    return " · ".join(parts)


def parse_link(proposal):
    """proposal 「## 요청」 의 `- 고객: CU-… · 영업기회: OP-… · 이슈: IS-…` → {"customer", "opportunity", "issue"}(있는 것만, ID 꼴이 맞는 것만).
    고객 · 이슈 둘 다 없으면 None."""
    for s in _request_lines(proposal):
        if not s.startswith(LINK_PREFIX):
            continue
        out = {}
        for part in s[2:].split(" · "):
            k, _, v = part.partition(":")
            k, v = k.strip(), v.strip()
            if k == "고객" and CUSTOMER_ID_RE.match(v):
                out["customer"] = v
            elif k == "영업기회" and OPPORTUNITY_ID_RE.match(v):
                out["opportunity"] = v
            elif k == "이슈" and ISSUE_ID_RE.match(v):
                out["issue"] = v
            elif k == "사이트" and SITE_ID_RE.match(v):
                out["site"] = v
        return out if ("customer" in out or "issue" in out or "site" in out) else None
    return None


def parse_source(proposal):
    """proposal 「## 요청」 의 `- 받은 때: … · 받은 곳: <곳>` → 곳 글(예 `채팅` · `대시보드 · 민서`), 없으면 None."""
    for s in _request_lines(proposal):
        if s.startswith("- 받은 때:") and SOURCE_MARK in s:
            return " ".join(s.split(SOURCE_MARK, 1)[1].split()) or None
    return None


# (v1.20) 받은 곳 갈래 — 「요청」 탭 · 사람 통계가 같은 셈으로 나눈다. 받은 곳 글은 도구가 쓴 기계 꼴이다:
#   new-change.sh --source 「채팅」 · 「음성 · V-MMDD-NN」(음성 앞단 접수 번호) · 「대시보드 · <이름>」(--event-fp 또는 끝난 change 피드백),
#   수집기 inbox propose 줄 source 「대시보드 · <이름>」 · 「조사 · R-MMDD-NN · <이름>」(조사 채택)
VIA_DASHBOARD, VIA_CHAT, VIA_VOICE, VIA_SCOUT, VIA_OTHER = "대시보드", "채팅", "음성", "조사", "그 밖"
VIAS = (VIA_DASHBOARD, VIA_CHAT, VIA_VOICE, VIA_SCOUT, VIA_OTHER)
VOICE_ID_RE = re.compile(r"\bV-\d{4}-\d{2,3}\b")
SCOUT_ID_RE = re.compile(r"\bR-\d{4}-\d{2,3}\b")


def source_via(src):
    """받은 곳 글 → (갈래, 덧붙임). 갈래 = 대시보드 · 채팅 · 음성 · 조사 · 그 밖. 덧붙임 = 대시보드 · 조사의 보낸 이름,
    음성의 접수 번호(V-…), 조사의 번호는 번호(R-…) · 이름 순으로 (번호, 이름) 대신 「R-… · 이름」, 그 밖은 글 그대로."""
    s = " ".join(str(src or "").split())
    if not s:
        return VIA_OTHER, ""
    head, _, rest = s.partition(" · ")
    head = head.strip()
    if head == VIA_CHAT:
        return VIA_CHAT, rest.strip()
    if head == VIA_VOICE or s.startswith(VIA_VOICE + " "):
        m = VOICE_ID_RE.search(s)
        return VIA_VOICE, (m.group(0) if m else rest.strip())
    if head == VIA_DASHBOARD:
        return VIA_DASHBOARD, rest.strip()
    if head == VIA_SCOUT and SCOUT_ID_RE.search(s):
        return VIA_SCOUT, rest.strip()
    return VIA_OTHER, s


def parse_feedback_times(record):
    """record.md 의 「## 피드백」 절(여럿이어도)에서 수집기가 쓴 줄 `- <ISO 시각> — <글>` 의 시각 글들(차례대로).
    코드 울타리 안 · 다른 꼴의 줄은 건너뛴다(글의 뜻은 읽지 않는다)."""
    out, inside, fence = [], False, False
    for line in (record or "").splitlines():
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if s.startswith("## ") or (s.startswith("# ") and not s.startswith("## ")):
            inside = s == FEEDBACK_HEAD
            continue
        if inside:
            m = _FEEDBACK_LINE.match(s)
            if m:
                out.append(m.group(1))
    return out


def parse_prod_files(record):
    """record.md 의 제작 파일 줄(마지막 것) → "지움" · "남김", 없으면 None(모름). 코드 울타리 안은 보지 않는다."""
    found, fence = None, False
    for line in (record or "").splitlines():
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if s.startswith(PROD_DELETED_PREFIX) and s[len(PROD_DELETED_PREFIX):].strip():
            found = "지움"
        elif s.startswith(PROD_KEPT_PREFIX) and s[len(PROD_KEPT_PREFIX):].strip():
            found = "남김"
    return found


def review_request_epoch(record):
    """검수 요청 줄의 시각 → epoch. 없거나 못 읽으면 None."""
    return request_epoch(review_requested(record))


def request_epoch(when):
    """검수 요청 줄의 값(「YYYY-MM-DD HH:MM」, 한국 시각) → epoch. 없거나 못 읽으면 None."""
    import datetime as _dt
    if not when:
        return None
    try:
        t = _dt.datetime.strptime(when.strip()[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return None
    return t.replace(tzinfo=_dt.timezone(_dt.timedelta(hours=9))).timestamp()
