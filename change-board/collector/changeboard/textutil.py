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
    for head in (APPROVAL_HEAD, ASK_RECORD_HEAD, RESEARCH_HEAD):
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
TOOL_SECTIONS = (APPROVAL_HEAD, "## 피드백", "## 검수 요청", ASK_RECORD_HEAD, RESEARCH_HEAD)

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


_YT = re.compile(
    r"(?:https?://)?(?:www\.|m\.)?(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^\s)\]|]*&)?v=|shorts/|embed/|live/))"
    r"([A-Za-z0-9_\-]{11})(?![A-Za-z0-9_\-])"
)
_MD_DECOR = re.compile(r"[*_`#>\[\]]")


def _label_for(line, start):
    if "데모" in line:
        return "데모"
    if "설명" in line:
        return "설명"
    s = line.strip()
    if s.startswith("|"):
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells:
            first = _MD_DECOR.sub("", cells[0])
            first = re.sub(r"\(.*?\)", "", first).strip()
            if first and not _YT.search(first):
                return first[:20]
        return ""
    before = _MD_DECOR.sub("", line[:start]).strip(" -:·|\t")
    before = re.sub(r"\(.*?\)", "", before).strip()
    if before and len(before) <= 20:
        return before
    return ""


def find_videos(*texts):
    seen, out = set(), []
    for text in texts:
        if not text:
            continue
        for line in text.splitlines():
            for m in _YT.finditer(line):
                vid = m.group(1)
                if vid in seen:
                    continue
                seen.add(vid)
                out.append({"id": vid, "label": _label_for(line, m.start())})
    return out


def truncate_cell(text, limit=45000, suffix="…(잘림)"):
    if text is None:
        return ""
    if len(text) <= limit:
        return text
    return text[: limit - len(suffix)] + suffix
