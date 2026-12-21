"""(v1.14) 조사 — 시장 · UI/UX · 재작업 많은 기능의 타사 해법 · 기술 동향을 쌓는 큐(R-MMDD-NN).

조사 에이전트(tools/scout/run.py — launchd local.changeboard.scout, 매시 정각 · 하루 조사는 05시대 첫 회차)가 찾은 것을
이 맥 파일 scout.json 에 넣고, 수집기가 회차마다 시트 「조사」 탭 · 스냅숏 `scout` 으로 비춘다(승인 요청 · 질문 큐와 같은 꼴).
(2026-12-20) 처리하지 않은 조사가 쌓이면(열린 것 — 아키텍처 빼고 — 가 설정 `daily.backlogMax` 이상) 하루 조사는 주 1회로 준다(daily_plan).
사람은 대시보드에서 고른다:
  · scout-request(역할 누구나 · key `new`): 글 · 링크 · 첨부를 주며 곧장 조사 — 수집기가 항목(갈래 「요청」 · 상태 「추가 조사 중」)을
    바로 만들고 조사 job 을 깨운다(launchctl kickstart, -k 없이). 조사 에이전트가 같은 회차에 블로그식 보고까지 쓴다.
  · scout-deepen(누구나): 「추가 조사」 — 상태 「추가 조사 중」 → 조사 에이전트가 블로그식 보고 → 「보고 있음」.
  · scout-adopt(PO): 「채택 · 새 기능」(`as=change`) · 「채택 · 데모 · 예제」(`as=demo`) — 그 항목을 글로 하는 새 요청(propose, key auto)을
    inbox 에 대신 남긴다(오케스트레이터가 기존 흐름대로 change 를 만들고 `collect.py link-request --fp <받은 사건 줄 지문>` 으로 잇는다 —
    이으면 「change 만듦」).
  · scout-drop(PO): 「버림」(`reason=known|irrelevant|low|dup|other` + 메모) — 장부에 까닭과 함께 남아 다시 제안하지 않는다.
본 것 장부(seen)는 정규화한 주소 · 저장소 이름 · 요약 지문을 남긴다. 「같은 것인지」는 조사 에이전트(모델)가 장부를 보고 판단하고,
여기서는 주소 · 저장소가 글자 그대로 같은지만 본다(뜻은 읽지 않는다).
(v1.15) 「해결되지 않은 난제」(같은 이슈 묶음 — issues.py)를 조사한 항목은 `issue` 에 묶음의 뿌리 key 를 단다(「조사」 탭 끝 칸 「같은 이슈」).
그 항목을 채택(as=change)하면 새 요청에 `follows`(뿌리 key)를 실어 보내고, change 로 이어지면 같은 이슈 장부에도 적는다(그 change 도 사슬에 듦).
(v1.16) 아키텍처 점검(archcheck.py — 갈래 `arch`)이 찾은 위반도 이 큐에 든다. 항목 `arch` = 규칙 · 심각도 · 파일:줄 · 커밋 · PR · 지문.
「조사」 탭 끝에 「심각도」 · 「위반」 칸. 채택은 `as=change` 만(유형 「개선」 · 저장소는 그 위반의 저장소) — 같은 위반 묶음을 앞서 고친 change 가
있으면 `follows` 를 단다. 추가 조사는 받지 않는다(주간 보고가 그 몫). 아키텍처 항목은 본 것 장부(seen)에 넣지 않는다(지문 장부 `arch.fps` 가 따로).
저장: 잠금 scout.lock 을 잡고 임시 파일에 쓴 뒤 바꿔 넣는다(0600). 수집기는 받은 사건(ActionsLock 안)과 회차 끝(cycle)에서 잡고,
run.py 는 다른 잠금을 쥔 채 잡지 않는다(그리고 모델이 도는 동안에는 놓는다).
"""
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.parse

from . import archcheck, config, issues, textutil
from .core import iso

TAB = "조사"
LABEL = "local.changeboard.scout"        # 조사 job(tools/scout/run.py plist) — 수집기가 깨운다
ID_RE = re.compile(r"^R-(\d{4})-(\d{2,3})$")
REQUEST_KEY = "new"                              # scout-request 줄의 key(번호가 아직 없음)
KINDS = ("scout-request", "scout-deepen", "scout-adopt", "scout-drop")   # 역할은 roles.KIND_ROLES(요청 · 추가 조사 누구나, 채택 · 버림 PO)

# 갈래(약속 낱말 → 시트 글). 「요청」은 사람이 곧장 넣은 것(대시보드 조사 요청 · run.py --now)
BRANCHES = (("rework", "재작업 해법"), ("uiux", "UI/UX"), ("product", "신제품"), ("news", "뉴스"), ("tech", "기술"), ("request", "요청"),
            ("arch", "아키텍처"))                    # (v1.16) 아키텍처 점검(조사 에이전트 05시 — archcheck.py)
BRANCH_KO = dict(BRANCHES)
AGENT_BRANCHES = ("rework", "uiux", "product", "news", "tech")   # 조사 에이전트가 고르는 갈래
# 쓸모 — 왜 우리에게 쓸모 있나
VALUES = (("fix", "결함 해결"), ("improve", "개선"), ("feature", "새 기능"))
VALUE_KO = dict(VALUES)

ST_NEW, ST_DEEPEN, ST_REPORT, ST_ADOPT, ST_MADE, ST_DROP = "새로", "추가 조사 중", "보고 있음", "채택", "change 만듦", "버림"
STATES = (ST_NEW, ST_DEEPEN, ST_REPORT, ST_ADOPT, ST_MADE, ST_DROP)
OPEN = (ST_NEW, ST_DEEPEN, ST_REPORT)
ROW_ORDER = (ST_REPORT, ST_NEW, ST_DEEPEN, ST_ADOPT, ST_MADE, ST_DROP)
CLOSED_KEEP_DAYS = config.KEEP_DAYS             # change 만듦 · 버림은 시트에 30일

DROP_REASONS = (("known", "이미 알고 있음"), ("irrelevant", "우리 제품과 상관없음"), ("low", "가치가 낮음"),
                ("dup", "다른 항목과 같음"), ("other", "기타"))
DROP_KO = dict(DROP_REASONS)
ADOPT_AS = (("change", "새 기능"), ("demo", "데모 · 예제"))
ADOPT_KO = dict(ADOPT_AS)

HEADER = ["번호", "찾은 때", "갈래", "제목", "요약", "쓸모", "관련 기능", "출처", "상태", "보고", "보고한 때", "change", "처리",
          "같은 이슈",                                   # (v1.15 뒤에 덧붙임) 난제 조사면 그 묶음의 뿌리 key
          "심각도", "위반"]                              # (v1.16 뒤에 덧붙임) 아키텍처 점검 — 높음 · 중간 · 낮음 / 규칙 · 파일:줄 · 커밋 · PR
CELL_MAX = config.DOC_CELL_MAX
TITLE_MAX = 200
SUMMARY_MAX = 2000
SOURCES_MAX = 12
LEDGER_MAX = 5000

# 받은 사건 결과 글
RESULT_REQUEST = "조사 요청 받음 — %s · %s"            # 번호 · 깨움 결과
KICKED, NOT_KICKED = "조사 에이전트를 바로 깨움", "매시 정각 확인 때 조사함(깨우지 못함)"
RESULT_EMPTY = "실패: 요청 내용이 없음"
RESULT_DEEPEN = "추가 조사 받음 — %s"
RESULT_ADOPT = "채택(%s) — 새 요청으로 넘김(저장소 배분 대기)"
RESULT_ADOPT_ARCH = "채택(개선) — 새 요청으로 넘김(저장소 %s)"      # (v1.16) 아키텍처 — 저장소는 위반이 있는 곳
ARCH_NO_DEEPEN = "거절: 아키텍처 항목은 추가 조사 없이 채택 · 버림(주간 점검 보고가 전체를 봐요)"
ARCH_ONLY_CHANGE = "거절: 아키텍처 항목은 채택 · 개선(as=change)만"
RESULT_DROP = "버림 — %s"
NO_NUMBER = "실패: 모르는 번호"
BAD_KEY = "실패: 조사 요청의 key 는 new"
NO_REASON = "실패: 까닭 낱말이 없음(reason=%s)" % " · ".join(k for k, _ in DROP_REASONS)
BAD_AS = "실패: 모르는 채택 갈래(as=change · demo)"


# ---- 저장 ---------------------------------------------------------------------------------------------

def path():
    return os.path.join(config.STATE_DIR, "scout.json")


def lock_path():
    return os.path.join(config.STATE_DIR, "scout.lock")


@contextlib.contextmanager
def locked():
    config.ensure_dirs()
    with open(lock_path(), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def empty():
    # (v1.15) issues = 난제 조사 장부 {뿌리 key: {"at", "day", "rework"(그때 묶음 재작업), "gemini"(결과), "item", "items"}}
    # (v1.16) arch = 아키텍처 점검 장부 {"repos": {약칭: 마지막 점검 커밋 · 주간}, "fps": {지문: 위반}} — archcheck.py
    return {"version": 1, "items": {}, "seen": [], "runs": [], "gemini": {}, "issues": {}, "arch": {}}


def load():
    """→ {"version", "items": {번호: 항목}, "seen": [장부], "runs": [회차], "gemini": {"day", "used", "last"}, (v1.15) "issues": {뿌리: …}}
    (없거나 깨졌으면 빈 것)."""
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    base = empty()
    for k, v in base.items():
        if not isinstance(d.get(k), type(v)):
            d[k] = v
    return d


def save(data):
    p = path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    data["seen"] = data.get("seen", [])[-LEDGER_MAX:]
    data["runs"] = data.get("runs", [])[-120:]
    fd, tmp = tempfile.mkstemp(prefix=".scout.json.", dir=os.path.dirname(p))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, p)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def next_number(items, now):
    day = iso(now)[5:10].replace("-", "")
    rx = re.compile(r"^R-%s-(\d{2,3})$" % day)
    n = max([int(m.group(1)) for m in (rx.match(k) for k in items) if m] or [0]) + 1
    return "R-%s-%02d" % (day, n)


def stamp(t):
    """ISO 또는 초 → `YYYY-MM-DD HH:MM`(처리 줄)."""
    s = iso(t) if isinstance(t, (int, float)) else str(t or "")
    return s[:16].replace("T", " ")


def one_line(text, limit=200):
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


# ---- 장부(본 것) — 글자 그대로 같은지만 본다 ---------------------------------------------------------------

TRACKING = ("utm_", "fbclid", "gclid", "mc_cid", "mc_eid", "ref_src", "igshid")


def norm_url(url):
    """주소의 모양만 맞춘다: 스킴 · 호스트 소문자 · `www.` 뗌 · 조각(#) · 추적 인자(utm_* 등) 뗌 · 끝 `/` 뗌."""
    u = str(url or "").strip()
    if not re.match(r"^https?://", u, re.I):
        return ""
    try:
        p = urllib.parse.urlsplit(u)
    except ValueError:
        return ""
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
         if not any(k.lower().startswith(t) for t in TRACKING)]
    path_ = p.path.rstrip("/")
    return "https://%s%s%s" % (host, path_, ("?" + urllib.parse.urlencode(q)) if q else "")


def repo_of(url):
    """github.com/<owner>/<repo>… → `owner/repo`(소문자), 아니면 빈 글."""
    m = re.match(r"^https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", str(url or ""), re.I)
    if not m:
        return ""
    return ("%s/%s" % (m.group(1), re.sub(r"\.git$", "", m.group(2)))).lower()


def digest(text):
    """요약 지문 — 빈칸을 하나로 줄인 글의 sha1 앞 16자(같은 글인지만)."""
    s = " ".join(str(text or "").split()).lower()
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16] if s else ""


def ledger_entry(item, state="item", **kw):
    urls = [norm_url(s.get("url")) for s in item.get("sources") or []]
    urls = [u for u in urls if u]
    repos = sorted({repo_of(s.get("url")) for s in item.get("sources") or []} - {""})
    if item.get("repo"):
        repos = sorted(set(repos) | {str(item["repo"]).lower()})
    e = {"id": item.get("id") or "", "at": item.get("at") or "", "kind": item.get("kind") or "", "title": one_line(item.get("title"), 160),
         "product": one_line(item.get("product"), 80), "repos": repos, "urls": urls[:SOURCES_MAX], "digest": digest(item.get("summary")),
         "state": state}
    e.update({k: v for k, v in kw.items() if v is not None})
    return e


def identity_hit(data, item):
    """장부에 주소 · 저장소 · 요약 지문이 글자 그대로 같은 것이 있으면 그 장부 줄, 없으면 None(뜻이 같은지는 모델이 본다)."""
    urls = {u for u in (norm_url(s.get("url")) for s in item.get("sources") or []) if u}
    repos = {r for r in (repo_of(s.get("url")) for s in item.get("sources") or []) if r}
    if item.get("repo"):
        repos.add(str(item["repo"]).lower())
    dg = digest(item.get("summary"))
    for e in reversed(data.get("seen") or []):
        if e.get("state") not in ("item", "dropped"):
            continue
        if urls & set(e.get("urls") or []) or repos & set(e.get("repos") or []) or (dg and dg == e.get("digest")):
            return e
    return None


def mark_ledger(data, item_id, **kw):
    for e in data.get("seen") or []:
        if e.get("id") == item_id and e.get("state") in ("item", "dropped"):
            e.update(kw)


# ---- 항목 ---------------------------------------------------------------------------------------------

def add_item(data, fields, now, state=ST_NEW, log_line=None):
    """조사 에이전트 · 사람 요청이 만든 항목 하나 → 번호를 매겨 넣고 장부에 한 줄. fields 는 run.py 가 검증한 것.
    (v1.16) 아키텍처 항목(갈래 arch)은 본 것 장부에 넣지 않는다 — 같은 위반은 지문 장부(arch.fps)가 거른다."""
    num = next_number(data["items"], now)
    item = {"id": num, "at": iso(now), "kind": fields.get("kind") or "news", "title": one_line(fields.get("title"), TITLE_MAX) or num,
            "summary": str(fields.get("summary") or "").strip()[:SUMMARY_MAX], "value": fields.get("value") or "",
            "why": one_line(fields.get("why"), 300), "capabilities": list(fields.get("capabilities") or [])[:8],
            "sources": list(fields.get("sources") or [])[:SOURCES_MAX], "product": one_line(fields.get("product"), 80),
            "repo": one_line(fields.get("repo"), 120), "status": state, "report": "", "reportAt": None, "change": [], "log": []}
    for k in ("run", "focus", "request", "input", "dup", "issue", "arch"):
        if fields.get(k):
            item[k] = fields[k]
    if log_line:
        item["log"].append(log_line)
    data["items"][num] = item
    if item["kind"] != archcheck.BRANCH:
        data.setdefault("seen", []).append(ledger_entry(item))
    return item


def value_text(item):
    v = VALUE_KO.get(item.get("value"), item.get("value") or "")
    why = item.get("why") or ""
    return ("%s — %s" % (v, why)) if v and why else (v or why)


def sources_text(item):
    out = []
    for s in item.get("sources") or []:
        title = one_line(s.get("title") or s.get("name"), 120)
        url = str(s.get("url") or "").strip()
        out.append(("%s %s" % (title, url)).strip() if url.startswith(("http://", "https://")) else title)
    return "\n".join(x for x in out if x)


def row(item):
    return [item["id"], item.get("at") or "", BRANCH_KO.get(item.get("kind"), item.get("kind") or ""), item.get("title") or "",
            item.get("summary") or "", value_text(item), " · ".join(item.get("capabilities") or []), sources_text(item),
            item.get("status") or ST_NEW, textutil.truncate_cell(item.get("report") or "", CELL_MAX), item.get("reportAt") or "",
            " · ".join(item.get("change") or []), "\n".join(item.get("log") or []), item.get("issue") or "",
            archcheck.SEV_KO.get((item.get("arch") or {}).get("severity"), ""), archcheck.violation_text(item.get("arch"))]


def _last_at(item):
    return max(str(item.get("at") or ""), str(item.get("reportAt") or ""), str((item.get("closedAt") or "")))


def visible(item, now):
    if item.get("status") not in (ST_MADE, ST_DROP):
        return True
    t = item.get("closedAt") or item.get("at") or ""
    return t >= iso(now - CLOSED_KEEP_DAYS * 86400)


def rows(data, now=None):
    """「조사」 탭: 보고 있음 → 새로 → 추가 조사 중 → 채택 → change 만듦 → 버림(각각 새것 먼저). 닫힌 것은 30일."""
    now = now or time.time()
    items = [it for it in (data or {}).get("items", {}).values() if visible(it, now)]
    order = {s: i for i, s in enumerate(ROW_ORDER)}
    items.sort(key=lambda x: (_last_at(x), x.get("id") or ""), reverse=True)        # 새것 먼저
    items.sort(key=lambda x: order.get(x.get("status"), len(order)))                 # 상태 차례(안정 정렬 — 새것 먼저가 남음)
    return [row(it) for it in items]


def public(data, now=None):
    return [dict(zip(HEADER, r)) for r in rows(data, now)]


# ---- 하루 조사 빈도(2026-12-20 · V-1220-04) --------------------------------------------------------------
# 「조사」 칸에 처리하지 않은 조사가 쌓이면 하루 조사(Sonnet 회차 + Gemini Deep Research 하루 1건)를 주 1회로 줄이고, 처리해서 기준 아래로
# 줄면 다시 매일. 뜻은 읽지 않는다 — 상태 · 갈래 글자만 센다. 추가 조사 · 조사 요청 · 곧장 조사 · 손으로 돌린 run.py daily 는 줄이지 않는다.

BACKLOG_MAX = 15                                 # 밀린 조사가 이 수 이상이면 주 1회(설정 0 이면 줄이지 않음)
CADENCE_DAILY, CADENCE_WEEKLY = "매일", "주 1회"
_KST = dt.timezone(dt.timedelta(hours=9))


def daily_settings():
    """이 맥의 하루 조사 빈도 설정(~/.config/change-board/scout.json 의 "daily" — 없으면 기본값).
    backlogMax: 밀린 조사가 이 수 이상이면 주 1회(기본 15 · 0 이면 줄이지 않고 늘 매일) ·
    weeklyDay: 주 1회일 때 도는 요일(mon~sun · 월~일 · 0~6, 기본 mon — 아키텍처 주간 점검과 같은 읽기)."""
    try:
        with open(os.path.join(config.CONFIG_DIR, "scout.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    s = d.get("daily") if isinstance(d, dict) and isinstance(d.get("daily"), dict) else {}
    try:
        mx = max(0, int(s.get("backlogMax", BACKLOG_MAX)))
    except (TypeError, ValueError):
        mx = BACKLOG_MAX
    return {"backlogMax": mx, "weeklyDay": archcheck.weekday_index(s.get("weeklyDay"))}


def backlog(data):
    """밀린 조사 → {상태: 수}. 「조사」 칸의 열린 것(새로 · 추가 조사 중 · 보고 있음 — 대시보드 「열린 것」과 같음) 가운데
    아키텍처 점검 항목(갈래 arch — 점검이 따로 쌓고, 하루 조사를 줄여도 줄지 않음)은 뺀다."""
    n = {}
    for it in (data or {}).get("items", {}).values():
        if it.get("status") in OPEN and it.get("kind") != "arch":
            n[it["status"]] = n.get(it["status"], 0) + 1
    return n


def daily_plan(data, now, hour=5, st=None):
    """하루 조사 빈도 → {"cadence", "backlog", "counts", "max", "weeklyDay", "done", "due", "next"}.
    매일: 하루(한국 시각) 한 번. 주 1회(backlogMax > 0 이고 밀린 조사 ≥ backlogMax): 정한 요일에 한 번 — 그 요일 05시에 맥이 꺼져 있었으면
    그 뒤 첫 05시 회차에. 정한 요일부터 다음 정한 요일 전까지 이미 끝낸 하루 조사(손으로 돌린 것 포함 — 실패한 회차는 빼서 다음 05시에
    다시 해 봄)가 있으면 그 주기는 건너뛴다. 같은 날은 실패했어도 다시 돌지 않는다(예전 그대로).
    done = 오늘 이미 돎 · due = 오늘 05시대 회차가 돌 차례 · next = 다음에 돌 05시(초 — 밀린 수가 그대로라면)."""
    st = st or daily_settings()
    counts = backlog(data)
    n = sum(counts.values())
    weekly = st["backlogMax"] > 0 and n >= st["backlogMax"]
    wd = st["weeklyDay"]
    ran, ok = set(), set()                       # 하루 조사가 돈 날 · 그 가운데 끝낸 날(한국 시각)
    for r in (data or {}).get("runs") or []:
        if r.get("mode") == "daily":
            try:
                x = dt.date.fromisoformat(str(r.get("at") or "")[:10])
            except ValueError:
                continue
            ran.add(x)
            if r.get("status") != "실패":
                ok.add(x)

    def due_on(day):
        if day in ran:
            return False
        if not weekly:
            return True
        anchor = day - dt.timedelta(days=(day.weekday() - wd) % 7)       # 이 날이 든 주기의 시작(정한 요일)
        return not any(anchor <= x < day for x in ok)

    d = dt.datetime.fromtimestamp(now, _KST)
    day = d.date()
    start = day if day not in ran and d.hour <= hour else day + dt.timedelta(days=1)
    nxt = next((x for x in (start + dt.timedelta(days=i) for i in range(8)) if due_on(x)), None)
    return {"cadence": CADENCE_WEEKLY if weekly else CADENCE_DAILY, "backlog": n, "counts": counts, "max": st["backlogMax"],
            "weeklyDay": wd, "done": day in ran, "due": due_on(day),
            "next": dt.datetime.combine(nxt, dt.time(hour), _KST).timestamp() if nxt else None}


# ---- 수집기 회차 ---------------------------------------------------------------------------------------

def cycle(now=None, requests=None):
    """수집기 회차: 채택한 항목이 change 로 이어졌는지(requests.json — link-request) 보고 상태를 고친 뒤 → data."""
    from .sheet import load_json
    now = now or time.time()
    if requests is None:
        requests = (load_json(config.requests_file(), {}) or {}).get("requests", {})
    with locked():
        data = load()
        changed = False
        for it in data["items"].values():
            ad = it.get("adopt") or {}
            fp = ad.get("fp")
            if it.get("status") != ST_ADOPT or not fp or fp not in requests:
                continue
            link = requests[fp] or {}
            keys = [str(k) for k in (link.get("keys") or ([link["key"]] if link.get("key") else [])) if k]
            sig = json.dumps(link, sort_keys=True, ensure_ascii=False)
            if ad.get("linkSig") == sig:
                continue
            ad["linkSig"] = sig
            changed = True
            when = stamp(link.get("at") or now)
            if keys:
                it.update(status=ST_MADE, change=keys, closedAt=iso(now))
                it["log"].append("change 만듦 · %s · %s" % (when, " · ".join(keys)))
                if it.get("issue") and ad.get("as", "change") == "change":
                    _follow_issue(it, keys, now)
                if it.get("kind") == archcheck.BRANCH:          # (v1.16) 지문 장부에 고치는 change · 같은 위반 묶음을 앞서 고친 change 에 잇기
                    _arch_made(data, it, keys, now)
            elif link.get("qa"):
                it["log"].append("%s %s 으로 접수 · %s" % (link.get("qaClass") or "질문", link["qa"], when))
            else:
                it["log"].append("change 못 만듦 · %s · %s" % (when, one_line(link.get("fail") or "까닭 없음", 200)))
        if changed:
            save(data)
        return data


def _arch_made(data, item, keys, now):
    """(v1.16) 아키텍처 항목이 change 로 이어짐 — 지문 장부에 change · 상태(고치는 중)를 적고, 채택 때 정한 follows(같은 위반 묶음을
    앞서 고친 change)가 있으면 같은 이슈 장부에도 적는다."""
    a = item.get("arch") or {}
    e = archcheck.ledger(data)["fps"].get(a.get("fp"))
    if e is not None:
        e["state"] = archcheck.FP_MADE
        e["changes"] = list(dict.fromkeys((e.get("changes") or []) + keys))
        e["madeAt"] = iso(now)
    f = (item.get("adopt") or {}).get("follows")
    if f:
        _follow_issue(item, keys, now, root=f, why=(item.get("adopt") or {}).get("followsWhy"))


def _follow_issue(item, keys, now, root=None, why=None):
    """(v1.15) 난제 조사를 채택해 만든 change 를 그 묶음의 뿌리에 잇는다 — 같은 이슈 장부(follows.json, source scout).
    proposal 에 고치는 change 줄이 있으면 그 줄이 이긴다(장부는 덧붙임). 이미 장부에 줄이 있는 change 는 건드리지 않는다.
    (v1.16) 아키텍처 항목은 root = 같은 위반 묶음을 앞서 고친 change, why = 「같은 위반 다시 …」."""
    root = root or item["issue"]
    why = why or "조사 %s 채택 — 같은 이슈 묶음의 난제 해법" % item["id"]

    def put(data):
        n = 0
        for k in keys:
            if k != root and k not in data and issues.KEY_RE.match(k):
                data[k] = issues.entry(root, "same-problem", why, "조사 채택", iso(now), "scout")
                n += 1
        return n
    try:
        n = issues.update(put)
    except Exception as e:      # 장부가 깨졌어도 조사 큐는 그대로(로그는 수집기 회차가 남김)
        item["log"].append("같은 이슈 장부에 못 적음 · %s · %s" % (stamp(now), one_line(str(e), 160)))
        return
    if n:
        item["log"].append("같은 이슈 · %s · %s → %s %s" % (stamp(now), " · ".join(keys), "뿌리" if item.get("issue") else "앞서 고친 change", root))


# ---- 받은 사건 ------------------------------------------------------------------------------------------

kick_runner = None      # 시험이 끼우는 가짜(launchctl 대신)


def kick(run=None):
    """조사 job 을 바로 깨운다 — `launchctl kickstart gui/<uid>/local.changeboard.scout`(-k 없이: 도는 회차는 그대로).
    → (참/거짓, 글). job 이 올라 있지 않아도 실패하지 않는다(설치 전이면 사람이 run.py 를 부른다)."""
    run = run or kick_runner
    cmd = ["launchctl", "kickstart", "gui/%d/%s" % (os.getuid(), LABEL)]
    if run is None:
        if os.environ.get("CHANGEBOARD_NO_KICK") == "1":
            return False, "조사 job 깨우기 건너뜀(CHANGEBOARD_NO_KICK)"
        run = subprocess.run
    try:
        r = run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
    except Exception as e:
        return False, "조사 job 을 깨우지 못함(%s)" % type(e).__name__
    if getattr(r, "returncode", 1) != 0:
        return False, "조사 job 을 깨우지 못함(종료 코드 %s)" % getattr(r, "returncode", "?")
    return True, "조사 job 을 깨움"


def key_ok(kind, key):
    return key == REQUEST_KEY if kind == "scout-request" else bool(ID_RE.match(key or ""))


def first_token(text, name):
    """글 첫 줄이 `name=<낱말>` 하나면 → (낱말, 나머지 글), 아니면 (None, 글 그대로). 모양만 본다."""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    head = lines[0].strip() if lines else ""
    if head.startswith(name + "=") and len(head.split()) == 1:
        return head[len(name) + 1:], "\n".join(lines[1:]).strip()
    return None, (text or "").strip()


def refusal(item, kind):
    """지금 상태로 받을 수 없으면 거절 글, 받을 수 있으면 None."""
    st = item.get("status")
    if kind == "scout-deepen" and item.get("kind") == archcheck.BRANCH and st in OPEN:
        return ARCH_NO_DEEPEN
    if kind == "scout-deepen":
        if st == ST_DEEPEN:
            return "거절: 이미 추가 조사 중(%s)" % stamp((item.get("deepen") or {}).get("at") or item.get("at"))[5:]
        if st not in (ST_NEW, ST_REPORT):
            return "거절: 이미 %s" % st
        return None
    if st not in OPEN:
        return "거절: 이미 %s" % st
    return None


def arch_adopt_body(item, note, follows=None, follows_why=None):
    """(v1.16) 아키텍처 항목 채택 → 새 요청 글: 개선(리팩토링) — 위반 · 까닭 · 고칠 방향 · 규칙 원문 · 유형 · 같은 위반."""
    a = item.get("arch") or {}
    lines = ["개선(리팩토링) — %s" % item.get("title"), "", "(조사 %s 채택 — 아키텍처 점검 · 개선)" % item["id"], "", "## 위반"]
    if a.get("vid"):
        lines.append("- 번호: %s(아키텍처 점검 장부)" % a["vid"])
    lines += ["- 규칙: %s %s" % (a.get("rule"), a.get("ruleTitle") or ""),
             "- 심각도: %s · %s%s" % (archcheck.SEV_KO.get(a.get("severity"), "?"), archcheck.FINDING_KO.get(a.get("kind"), "위반"), " · 보안" if a.get("sensitive") else ""),
             "- 위치: %s · `%s%s`%s" % (a.get("repo"), a.get("file"), (":%s" % a["line"]) if a.get("line") else "",
                                      (" · " + a["anchor"]) if a.get("anchor") else "")]
    if a.get("commit"):
        lines.append("- 들어온 커밋: %s%s%s" % (a["commit"][:7], (" — " + one_line(a.get("commitSubject"), 120)) if a.get("commitSubject") else "",
                                             (" · PR #%s" % a["pr"]) if a.get("pr") else ""))
    lines += ["", "## 까닭", a.get("why") or item.get("summary") or "(없음)"]
    if a.get("sensitive"):                                  # 보안 — 위치와 성격만(이 글은 공개 저장소의 proposal 이 될 수 있다)
        lines += ["", "보안 성격의 위반이에요. 우회 · 재현 방법은 이 글 · proposal · PR · 스펙에 적지 않아요 — 자세한 내용은 담당자가 비공개로 확인해요."]
    if a.get("fix"):
        lines += ["", "## 고칠 방향", a["fix"]]
    rules = archcheck.load_rules(a.get("repo") or "")
    r = archcheck.rule_of(rules, a.get("rule"))
    if r:
        lines += ["", "## 규칙 %s 원문(`scout/arch-rules/%s.md`)" % (r["id"], a.get("repo")), "### %s %s" % (r["id"], r["title"]), r["text"]]
    if note:
        lines += ["", "## 덧붙인 말", note]
    lines += ["", "## 유형", "개선(리팩토링) — change 를 만들 때 `--type 개선`. 동작은 그대로 두고 로직의 자리만 옮긴다(시험으로 같은 동작을 확인)."]
    if follows:
        lines += ["", "## 같은 위반", "%s — change 를 만들 때 `--follows %s --follows-kind same-problem` 으로 잇는다(proposal 「- 고치는 change: %s」)."
                  % (follows_why or "같은 위반 묶음을 앞서 고친 change", follows, follows)]
    if a.get("report"):
        lines += ["", "## 주간 점검 보고", archcheck.shown_path(a["report"])]
    return "\n".join(lines).strip()


def adopt_body(item, as_, note):
    """채택 → 새 요청(propose) 글. 데모면 글 머리에 밝힌다."""
    head = ("데모 · 예제 만들기 — %s" if as_ == "demo" else "새 기능 — %s") % item.get("title")
    lines = [head, "", "(조사 %s 채택 — %s)" % (item["id"], ADOPT_KO[as_])]
    if as_ == "demo":
        lines += ["", "지금 있는 기능만으로 따라 할 수 있는 데모 · 예제를 만든다(새 기능 개발 없이 — 모자라면 그때 change 로 나눈다).",
                  "보고 본문은 블로그 초안으로 쓰되, 홈페이지 게시는 마케팅 · 홍보 흐름(사람 승인)을 따른다."]
    lines += ["", "## 요약", item.get("summary") or "(없음)"]
    vt = value_text(item)
    if vt:
        lines += ["", "## 쓸모", vt]
    if item.get("capabilities"):
        lines += ["", "## 관련 기능", " · ".join(item["capabilities"])]
    if note:
        lines += ["", "## 덧붙인 말", note]
    if item.get("issue") and as_ == "change":
        lines += ["", "## 같은 이슈", "같은 이슈 묶음 %s 의 난제 해법이에요 — change 를 만들 때 `--follows %s --follows-kind same-problem` 으로 "
                  "그 묶음에 잇는다(proposal 「- 고치는 change: %s」)." % (item["issue"], item["issue"], item["issue"])]
    rep = (item.get("report") or "").strip()
    if rep:
        lines += ["", "## 조사 보고(블로그 초안)", textutil.truncate_cell(rep, 12000)]
    return "\n".join(lines).strip()


def on_event(proc, rec, kind, key, text, at, who, role):
    """events.Processor._handle 이 역할 · key 꼴을 본 뒤 부른다. → rec(_done 결과)."""
    from . import events
    when = at or iso(proc.now)
    by = proc.gate.name_of(who)
    if kind == "scout-request":
        return _on_request(proc, rec, text, when, by, at)
    with locked():
        data = load()
        item = data["items"].get(key)
        if not item:
            return proc._done(rec, NO_NUMBER)
        r = refusal(item, kind)
        if r:
            return proc._done(rec, r)
        if kind == "scout-deepen":
            note = textutil.mask((text or "").strip())
            if proc.dry_run:
                proc.out("  할 일: scout.json %s → %s · 조사 job 깨우기 · inbox scout-deepen 한 줄" % (key, ST_DEEPEN))
                return proc._done(rec, RESULT_DEEPEN % KICKED)
            item["status"] = ST_DEEPEN
            item["deepen"] = {"at": when, "by": by, "note": note, "fp": rec["fp"]}
            item["log"].append("추가 조사 요청 · %s · %s%s" % (stamp(when), by, (" · " + one_line(note, 120)) if note else ""))
            save(data)
            ok, _ = kick()
            result = RESULT_DEEPEN % (KICKED if ok else NOT_KICKED)
            proc._notify("scout-deepen", key, ST_DEEPEN, result, title=item.get("title"), text=note or None, by=by, sentAt=at or None)
            return proc._done(rec, result)
        if kind == "scout-adopt":
            tok, note = first_token(text, "as")
            as_ = tok or "change"
            if as_ not in ADOPT_KO:
                return proc._done(rec, BAD_AS)
            if item.get("kind") == archcheck.BRANCH:          # (v1.16) 아키텍처 — 개선(as=change)만 · 저장소는 위반이 있는 곳
                if as_ != "change":
                    return proc._done(rec, ARCH_ONLY_CHANGE)
                return _on_arch_adopt(proc, rec, data, item, key, textutil.mask(note), when, by, who, at)
            note = textutil.mask(note)
            result = RESULT_ADOPT % ADOPT_KO[as_]
            if proc.dry_run:
                proc.out("  할 일: scout.json %s → %s(%s) · inbox 에 새 요청(propose · key auto · fp) 한 줄" % (key, ST_ADOPT, ADOPT_KO[as_]))
                return proc._done(rec, result)
            item["status"] = ST_ADOPT
            item["adopt"] = {"at": when, "by": by, "as": as_, "note": note, "fp": rec["fp"]}
            item["log"].append("채택 · %s · %s · %s%s" % (stamp(when), by, ADOPT_KO[as_], (" · " + one_line(note, 120)) if note else ""))
            save(data)
            atts = [{"name": one_line(s.get("title") or s.get("name") or "출처", 120), "url": s["url"], "kind": s.get("kind") or "link"}
                    for s in item.get("sources") or [] if str(s.get("url") or "").startswith(("http://", "https://"))]
            extra = {}
            if item.get("issue") and as_ == "change":      # (v1.15) 난제 조사 채택 — 새 change 는 그 묶음의 뿌리를 고친다
                extra = {"follows": item["issue"], "followsKind": "same-problem",
                         "followsWhy": "조사 %s 채택 — 같은 이슈 묶음의 난제 해법" % key}
            proc._notify("propose", config.AUTO_KEY, "received", events.RESULT_AUTO, fp=rec["fp"], who=who,
                         source="조사 · %s · %s" % (key, by), review=False, text=adopt_body(item, as_, note), attachments=atts,
                         sentAt=at or None, row=rec.get("row"), scout=key, scoutAs=as_, **extra)
            proc.inbox[-1].update(repo=None, repoPath=None, repos=[
                {"short": r["short"], "repo": r.get("repo"), "path": (r.get("paths") or [None])[0]} for r in proc.repo_list])
            return proc._done(rec, result)
        # scout-drop
        tok, note = first_token(text, "reason")
        if tok not in DROP_KO:
            return proc._done(rec, NO_REASON)
        note = textutil.mask(note)
        result = RESULT_DROP % DROP_KO[tok]
        if proc.dry_run:
            proc.out("  할 일: scout.json %s → %s · 장부에 까닭(%s)" % (key, ST_DROP, DROP_KO[tok]))
            return proc._done(rec, result)
        item.update(status=ST_DROP, closedAt=iso(proc.now))
        item["drop"] = {"at": when, "by": by, "reason": tok, "note": note}
        item["log"].append("버림 · %s · %s · 까닭: %s%s" % (stamp(when), by, DROP_KO[tok], (" — " + one_line(note, 160)) if note else ""))
        mark_ledger(data, key, state="dropped", reason=DROP_KO[tok] + ((" — " + one_line(note, 160)) if note else ""))
        e = archcheck.ledger(data)["fps"].get((item.get("arch") or {}).get("fp")) if item.get("kind") == archcheck.BRANCH else None
        if e is not None:                                  # (v1.16) 버린 위반은 다시 올리지 않는다(주간 보고에는 「버림」으로)
            e.update(state=archcheck.FP_DROPPED, reason=DROP_KO[tok] + ((" — " + one_line(note, 160)) if note else ""))
        save(data)
        proc._notify("scout-drop", key, ST_DROP, result, title=item.get("title"), reason=tok, text=note or None, by=by, sentAt=at or None)
        return proc._done(rec, result)


def _on_arch_adopt(proc, rec, data, item, key, note, when, by, who, at):
    """(v1.16) 아키텍처 항목 채택 → 새 요청(propose) — key 는 위반이 있는 저장소 약칭(등록돼 있지 않으면 auto), 유형 개선,
    같은 위반 묶음을 앞서 고친 change 가 있으면 follows(same-problem)."""
    from . import events
    a = item.get("arch") or {}
    follows = archcheck.prior_change(data, item)
    fwhy = ("같은 위반(%s규칙 %s · %s) 다시 — 앞서 %s 로 고침" % ((a["vid"] + " · ") if a.get("vid") else "", a.get("rule"), a.get("file"), follows)) if follows else None
    short = a.get("repo") if a.get("repo") in proc.repos else config.AUTO_KEY
    result = RESULT_ADOPT_ARCH % short if short != config.AUTO_KEY else RESULT_ADOPT % "개선"
    if proc.dry_run:
        proc.out("  할 일: scout.json %s → %s(개선) · inbox 에 새 요청(propose · key %s · 유형 개선%s) 한 줄" % (
            key, ST_ADOPT, short, (" · follows " + follows) if follows else ""))
        return proc._done(rec, result)
    item["status"] = ST_ADOPT
    item["adopt"] = {"at": when, "by": by, "as": "change", "note": note, "fp": rec["fp"]}
    if follows:
        item["adopt"].update(follows=follows, followsWhy=fwhy)
    item["log"].append("채택 · %s · %s · 개선%s%s" % (stamp(when), by, (" · " + one_line(note, 120)) if note else "",
                                                 (" · 같은 위반 → " + follows) if follows else ""))
    e = archcheck.ledger(data)["fps"].get(a.get("fp"))
    if e is not None and e.get("state") in (archcheck.FP_OPEN, archcheck.FP_REPORT):
        e["state"] = archcheck.FP_ADOPTED
    save(data)
    atts = [{"name": one_line(s.get("title") or "출처", 120), "url": s["url"], "kind": "link"}
            for s in item.get("sources") or [] if str(s.get("url") or "").startswith(("http://", "https://"))]
    extra = {"follows": follows, "followsKind": "same-problem", "followsWhy": fwhy} if follows else {}
    proc._notify("propose", short, "received", events.RESULT_AUTO if short == config.AUTO_KEY else events.RESULT_RECEIVED, fp=rec["fp"], who=who,
                 source="조사 · %s · %s" % (key, by), review=False, text=arch_adopt_body(item, note, follows, fwhy), attachments=atts,
                 sentAt=at or None, row=rec.get("row"), scout=key, scoutAs="change", type="개선", arch=a.get("fp"), **extra)
    if short == config.AUTO_KEY:
        proc.inbox[-1].update(repo=None, repoPath=None, repos=[
            {"short": r["short"], "repo": r.get("repo"), "path": (r.get("paths") or [None])[0]} for r in proc.repo_list])
    else:
        repo = proc.repos[short]
        proc.inbox[-1].update(repo=repo.get("repo"), repoPath=(repo.get("paths") or [None])[0])
    return proc._done(rec, result)


def _on_request(proc, rec, text, when, by, at):
    from . import events
    p = events.parse_propose(text)
    body = textutil.mask(p["text"])
    if not body and not p["attachments"]:
        return proc._done(rec, RESULT_EMPTY)
    title = one_line(next((ln for ln in body.split("\n") if ln.strip()), ""), 120) if body else ""
    title = title or one_line(p["attachments"][0]["name"], 120)
    if proc.dry_run:
        proc.out("  할 일: scout.json 에 요청 항목(갈래 요청 · %s) · 조사 job 깨우기 · inbox scout-request 한 줄" % ST_DEEPEN)
        return proc._done(rec, RESULT_REQUEST % ("R-…", KICKED))
    sources = [{"title": a["name"], "url": a["url"], "kind": a.get("kind") or "link", "mime": a.get("mime")} for a in p["attachments"]]
    fields = {"kind": "request", "title": title, "summary": body, "sources": sources,
              "request": {"text": body, "attachments": p["attachments"], "by": by, "at": when, "fp": rec["fp"], "via": "대시보드"}}
    with locked():
        data = load()
        item = add_item(data, fields, proc.now, state=ST_DEEPEN, log_line="조사 요청 · %s · %s · 대시보드" % (stamp(when), by))
        save(data)
    ok, _ = kick()
    result = RESULT_REQUEST % (item["id"], KICKED if ok else NOT_KICKED)
    proc._notify("scout-request", item["id"], ST_DEEPEN, result, title=item["title"], text=body or None,
                 attachments=p["attachments"] or None, by=by, sentAt=at or None)
    return proc._done(rec, result)
