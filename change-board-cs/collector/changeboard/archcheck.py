"""(v1.16) 아키텍처 점검 — 저장소마다 규칙 파일(`scout/arch-rules/<약칭>.md`)을 기준으로 위반 · 위반 의심을 찾아 「조사」 큐(갈래 `arch`)에 쌓는다.

조사 에이전트(tools/scout/run.py)가 새벽 5시 회차에 돈다:
  · 하루 점검 — 장부의 마지막 점검 커밋 뒤 기본 가지에 들어온 커밋의 변경(diff)만 본다.
  · 주간 점검 — 주 1회(기본 월요일) 저장소 전체를 본다. 보고서(`<보고 폴더>/<약칭>-<YYYY-MM-DD>.md`)를 쓰고 지난주와 견준다.
위반인지는 헤드리스 Claude(읽기 전용 — Read · Grep · Glob)가 규칙 파일을 읽고 판단한다. 여기서는 뜻을 읽지 않는다 — 규칙 번호 · 파일 경로 ·
줄 번호 · 심각도 낱말 같은 **꼴**만 확인하고, 같은 위반인지는 모델이 단 `known`(V 번호)과 글자 그대로의 같음(저장소 · 규칙 · 파일 · 앵커 —
`identity`)으로 본다.

위반 번호: 저장소마다 V-01 부터. 기준선 파일(`scout/arch-baseline/<약칭>.json`, 사람이 고침 — Lite 는 현황 보고서의
V-01~V-40)을 처음 점검 때 장부에 「기준선」으로 넣고, 새 위반은 그 다음 번호(V-41 …)를 이어 쓴다. 장부 열쇠(지문) = `<약칭>/V-NN`.
보안 성격의 위반(기준선의 security · 모델의 security)은 위치와 성격만 남긴다 — 까닭 · 고칠 방향은 시트 · 보고서 · 새 요청 글에 싣지 않는다.

장부: scout.json 의 `arch` = {"repos": {약칭: {"commit", "ref", "at", "day", "weekly": {…}, "baseline": {…}}}, "fps": {지문: {…}}} — 조사 큐와
같은 파일 · 같은 잠금(scout.lock). 이 파일의 함수는 잠금을 잡지 않는다(부르는 쪽이 scout.locked() 안에서 부른다).
"""
import datetime as dt
import hashlib
import json
import os
import re

from . import config, textutil
from .core import iso

BRANCH, BRANCH_KO = "arch", "아키텍처"
SEVERITIES = (("high", "높음"), ("medium", "중간"), ("low", "낮음"))
SEV_KO = dict(SEVERITIES)
SEV_OF_KO = {v: k for k, v in SEVERITIES}
SEV_RANK = {"high": 0, "medium": 1, "low": 2}
FINDING_KINDS = (("violation", "위반"), ("suspect", "의심"))
FINDING_KO = dict(FINDING_KINDS)
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEKDAY_KO = ("월", "화", "수", "목", "금", "토", "일")

# 지문(같은 위반) 장부의 상태
FP_OPEN, FP_ADOPTED, FP_MADE, FP_DROPPED, FP_REPORT, FP_GONE = "open", "adopted", "made", "dropped", "report", "gone"
FP_BASE = "baseline"                         # 기준선(현황 보고서)의 이미 아는 위반 — 항목으로 올리지 않음
FP_STATES_KO = {FP_OPEN: "조사 칸에 있음", FP_ADOPTED: "채택", FP_MADE: "change 로 고치는 중", FP_DROPPED: "버림",
                FP_REPORT: "보고서에만", FP_GONE: "사라짐", FP_BASE: "기준선"}
VID_RE = re.compile(r"^(?:[A-Za-z0-9._-]+/)?V-(\d{1,4})$")
SECURITY_NOTE = "보안 성격 — 위치와 성격만 적어요(우회 · 재현 방법은 적지 않음)."

# 규칙 파일: `### <번호> <제목>` 머리(번호 = 대문자 하나 + 숫자) 아래 `- 기본 심각도: 높음|중간|낮음` 줄
RULE_HEAD = re.compile(r"^###\s+([A-Z][0-9]{1,2})\s+(.+?)\s*$")
RULE_SEV = re.compile(r"^-\s*기본 심각도\s*:\s*(높음|중간|낮음)")

# 코드로 보는 파일(꼴 — 확장자 · 폴더 · 크기)
CODE_EXT = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".tsx", ".jsx", ".vue", ".svelte", ".sql", ".py", ".kt", ".kts",
            ".java", ".go", ".rs", ".swift", ".sh", ".html", ".yaml", ".yml")
SKIP_DIRS = ("node_modules", "dist", "build", "out", "vendor", "vendors", "coverage", ".git", ".next", ".nuxt", ".output",
             "e2e", "test", "tests", "__tests__", "__mocks__", "fixtures", "docs", ".claude", ".codex", ".github", ".vscode",
             "openspec", "shots", "screenshots")
SKIP_SUFFIX = (".min.js", ".min.mjs", ".bundle.js", ".map", ".test.js", ".test.ts", ".test.mjs", ".spec.js", ".spec.ts", ".spec.mjs")
KEEP_ALWAYS = ("openspec/config.yaml", "CLAUDE.md", "AGENTS.md")
FILE_MAX = 300_000

DAILY_MAX = 10          # 하루 점검이 한 저장소에 새로 올리는 항목 상한
WEEKLY_MAX = 40         # 주간 점검이 받는 위반 수 상한(보고서) — 항목으로 올리는 것은 새 「높음」만
KNOWN_IN_PROMPT = 80
TITLE_MAX, WHY_MAX, FIX_MAX, ANCHOR_MAX = 160, 700, 300, 120


# ---- 설정 ---------------------------------------------------------------------------------------------

def board_dir():
    return os.path.dirname(config.COLLECTOR_DIR)


def settings():
    """이 맥의 조사 설정(~/.config/change-board/scout.json 의 "arch") + 환경 변수(시험 · 손으로 돌릴 때).
    reportsDir(주간 보고 폴더 — 기본 ~/workspace/reports/arch-weekly) · weeklyDay(mon~sun 또는 0~6, 기본 mon) ·
    repos(점검할 약칭 목록 — 없으면 규칙 파일이 있는 등록 저장소 모두) · fetch(점검 전 기본 가지 가져오기, 기본 참) ·
    model(기본 opus) · dailyMax · weeklyMax · on(거짓이면 tick 에서 돌지 않음)."""
    try:
        with open(os.path.join(config.CONFIG_DIR, "scout.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    a = d.get("arch") if isinstance(d, dict) and isinstance(d.get("arch"), dict) else {}
    env = os.environ.get
    rd = env("SCOUT_ARCH_REPORTS") or a.get("reportsDir") or os.path.join(config.HOME, "workspace", "reports", "arch-weekly")
    repos = a.get("repos") if isinstance(a.get("repos"), list) else None
    if env("SCOUT_ARCH_REPOS"):
        repos = [x for x in env("SCOUT_ARCH_REPOS").replace(",", " ").split() if x]

    def num(k, dflt):
        try:
            return max(1, int(a.get(k) or dflt))
        except (TypeError, ValueError):
            return dflt
    return {"reportsDir": os.path.abspath(os.path.expanduser(str(rd))), "weeklyDay": weekday_index(env("SCOUT_ARCH_WEEKDAY") or a.get("weeklyDay")),
            "repos": repos, "fetch": env("SCOUT_ARCH_FETCH") != "0" and a.get("fetch") is not False,
            "model": env("SCOUT_ARCH_MODEL") or a.get("model") or "opus", "dailyMax": num("dailyMax", DAILY_MAX),
            "weeklyMax": num("weeklyMax", WEEKLY_MAX), "on": env("SCOUT_ARCH") != "0" and a.get("on") is not False}


def weekday_index(v):
    """mon~sun · 월~일 · 0~6(월=0) → 0~6, 모르면 0(월요일)."""
    s = str(v if v is not None else "").strip().lower()
    if s in WEEKDAYS:
        return WEEKDAYS.index(s)
    if s[:1] in WEEKDAY_KO and s:
        return WEEKDAY_KO.index(s[:1])
    if s.isdigit() and 0 <= int(s) <= 6:
        return int(s)
    return 0


# ---- 규칙 파일 -------------------------------------------------------------------------------------------

def rules_dir():
    return os.environ.get("SCOUT_ARCH_RULES") or os.path.join(board_dir(), "scout", "arch-rules")


def rules_path(short):
    return os.path.join(rules_dir(), "%s.md" % short)


def load_rules(short):
    """규칙 파일 → {"short", "path", "text", "hash", "rules": [{"id", "title", "severity", "text"}]} — 없거나 규칙이 하나도 없으면 None."""
    p = rules_path(short)
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    rules, cur = [], None
    for ln in text.splitlines():
        m = RULE_HEAD.match(ln)
        if m:
            cur = {"id": m.group(1), "title": m.group(2), "severity": "medium", "lines": []}
            rules.append(cur)
            continue
        if cur is not None and (ln.startswith("## ") or ln.startswith("# ")):
            cur = None
            continue
        if cur is not None:
            s = RULE_SEV.match(ln.strip())
            if s:
                cur["severity"] = SEV_OF_KO[s.group(1)]
            cur["lines"].append(ln)
    seen, out = set(), []
    for r in rules:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        out.append({"id": r["id"], "title": r["title"], "severity": r["severity"], "text": "\n".join(r["lines"]).strip()})
    if not out:
        return None
    return {"short": short, "path": p, "text": text, "hash": hashlib.sha1(text.encode("utf-8")).hexdigest()[:12], "rules": out}


def baseline_path(short):
    return os.path.join(os.environ.get("SCOUT_ARCH_BASELINE") or os.path.join(board_dir(), "scout", "arch-baseline"), "%s.json" % short)


def load_baseline(short):
    """기준선 파일 → {"repo","date","commit","source","violations": [{"vid","rule","severity","file","line","anchor","title","also","security"}]} 또는 None."""
    try:
        with open(baseline_path(short), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("violations"), list):
        return None
    return d


def seed_baseline(data, short, t, rules=None):
    """기준선의 위반 가운데 장부에 없는 V 번호를 「기준선」 상태로 넣는다(처음 한 번 — 다시 불러도 없는 것만). 처음이면 마지막 점검 커밋과
    주간 기준(그 주 · 건수 · 번호)도 기준선으로 둔다 → 넣은 수."""
    b = load_baseline(short)
    if not b:
        return 0
    led = ledger(data)
    rl = led["repos"].setdefault(short, {})
    n = 0
    seeded = []
    for v in b["violations"]:
        m = VID_RE.match(str(v.get("vid") or ""))
        if not m or not v.get("rule") or not v.get("file"):
            continue
        vid = "V-%02d" % int(m.group(1))
        fp = fp_key(short, vid)
        seeded.append(fp)
        if fp in led["fps"]:
            continue
        sev = v.get("severity") if v.get("severity") in SEV_KO else "medium"
        rt = (rule_of(rules, v["rule"]) or {}).get("title") if rules else None
        led["fps"][fp] = {"repo": short, "vid": vid, "rule": v["rule"], "ruleTitle": rt or "", "file": norm_path(v["file"]),
                          "anchor": norm_anchor(v.get("anchor")), "group": group_of(short, v["rule"], v["file"]),
                          "hash": fingerprint(short, v["rule"], v["file"], v.get("anchor")), "line": _line(v.get("line")), "severity": sev,
                          "title": scout_line(textutil.mask(str(v.get("title") or vid)), TITLE_MAX), "also": [str(x) for x in (v.get("also") or [])][:6],
                          "sensitive": v.get("security") is True, "first": b.get("date") or iso(t), "last": b.get("date") or iso(t), "seen": 0,
                          "state": FP_BASE, "item": None, "items": [], "changes": [], "from": "baseline"}
        n += 1
    if n and not rl.get("baseline"):
        rl["baseline"] = {"at": iso(t), "date": b.get("date"), "source": b.get("source"), "commit": b.get("commit"), "count": len(seeded)}
        if b.get("commit") and not rl.get("commit"):
            rl["commit"] = b["commit"]                      # 첫 하루 점검은 보고서가 본 커밋 뒤부터
        if not rl.get("weekly"):
            ents = [led["fps"][fp] for fp in seeded]
            day = str(b.get("date") or "")[:10]
            try:
                wk = week_of(dt.datetime.strptime(day, "%Y-%m-%d").replace(hour=12, tzinfo=dt.timezone(dt.timedelta(hours=9))).timestamp())
            except ValueError:
                wk = week_of(t)
            rl["weekly"] = {"week": wk, "day": day, "at": iso(t), "commit": b.get("commit"), "report": b.get("source"), "item": None,
                            "counts": counts(ents), "fps": sorted(seeded), "baseline": True}
    return n


def vid_num(fp):
    m = VID_RE.match(str(fp or "").rsplit("/", 1)[-1]) if fp else None
    return int(m.group(1)) if m else 0


def fp_key(short, vid):
    return "%s/%s" % (short, vid)


def next_vid(data, short):
    """그 저장소의 다음 위반 번호 — 장부(기준선 포함)의 가장 큰 V 번호 + 1."""
    n = max([vid_num(fp) for fp, e in ledger(data)["fps"].items() if e.get("repo") == short] or [0])
    return "V-%02d" % (n + 1)


def norm_known(k, short):
    """모델의 known(「V-12」 · 「lite/V-12」) → 장부 열쇠 `<약칭>/V-12`, 꼴이 아니면 빈 글."""
    m = VID_RE.match(str(k or "").strip())
    return fp_key(short, "V-%02d" % int(m.group(1))) if m else ""


def find_identity(data, short, ident):
    """글자 그대로 같은 위반(저장소 · 규칙 · 파일 · 앵커)의 장부 열쇠 — 사라진 것보다 살아 있는 것을 먼저."""
    best = None
    for fp, e in ledger(data)["fps"].items():
        if e.get("repo") == short and e.get("hash") == ident:
            if e.get("state") != FP_GONE:
                return fp
            best = best or fp
    return best


def rule_of(rules, rid):
    for r in (rules or {}).get("rules") or []:
        if r["id"] == rid:
            return r
    return None


def repos_to_check(repos, st=None):
    """등록 저장소 가운데 규칙 파일이 있는 것(설정 repos 가 있으면 그 안에서)."""
    st = st or settings()
    want = st.get("repos")
    return [r for r in repos if os.path.isfile(rules_path(r["short"])) and (want is None or r["short"] in want)]


# ---- 파일 고르기 · 지문 ------------------------------------------------------------------------------------

def is_code(path, size=None):
    """코드로 볼 파일인지 — 꼴만(확장자 · 폴더 · 크기). 시험 코드 · 문서 · 빌드 결과 · 내려받은 라이브러리는 뺀다."""
    p = str(path or "").replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if p in KEEP_ALWAYS:
        return True
    name = p.rsplit("/", 1)[-1]
    if name.startswith(".env"):
        return False
    low = p.lower()
    if not low.endswith(CODE_EXT) or low.endswith(SKIP_SUFFIX):
        return False
    if any(part in SKIP_DIRS for part in low.split("/")[:-1]):
        return False
    if size is not None and size > FILE_MAX:
        return False
    return True


def norm_path(p):
    """모델이 준 경로 → 저장소 맨 위 기준 상대 경로(스냅숏 폴더 이름 `repo/` · `./` 를 뗌)."""
    s = str(p or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    if s.startswith("repo/"):
        s = s[5:]
    return s.lstrip("/")


def norm_anchor(a):
    return " ".join(str(a or "").split())[:ANCHOR_MAX]


def fingerprint(short, rule, path, anchor):
    """같은 위반의 지문 — 저장소 · 규칙 · 파일 · 앵커(함수 · 컴포넌트 · SQL 함수 이름)가 글자 그대로 같으면 같다. 줄 번호는 넣지 않는다(코드가 밀려도 같게)."""
    s = "%s|%s|%s|%s" % (short, rule, norm_path(path), norm_anchor(anchor).lower())
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def group_of(short, rule, path):
    """같은 위반 묶음 — 저장소 · 규칙 · 파일이 같은 것(앵커만 다른 위반은 한 묶음)."""
    return "%s|%s|%s" % (short, rule, norm_path(path))


# ---- 모델 결과 확인 ------------------------------------------------------------------------------------------

def _line(v):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return n if n >= 1 else None


def clean_finding(f, rules, files, known=None, short=""):
    """모델이 낸 위반 하나 → (필드, None) 또는 (None, 까닭). 꼴만 본다 — 규칙 번호가 규칙 파일에 있는지 · 파일이 스냅숏에 있는지 ·
    줄 번호가 그 파일 안인지 · 심각도 낱말. files = {경로: 줄 수}, known = 장부 열쇠 집합(모델이 `known` 에 단 V 번호가 장부에 있을 때만 받음).
    security 가 참이면 까닭 · 고칠 방향을 버린다(보안 — 위치와 성격만)."""
    if not isinstance(f, dict):
        return None, "꼴이 틀림"
    rid = str(f.get("rule") or "").strip()
    r = rule_of(rules, rid)
    if not r:
        return None, "모르는 규칙(%s)" % textutil.mask(rid)[:20]
    path = norm_path(f.get("file"))
    if path not in files:
        return None, "스냅숏에 없는 파일(%s)" % textutil.mask(path)[:80]
    line = _line(f.get("line"))
    if line is not None and files.get(path) and line > files[path]:
        line = None
    sev = str(f.get("severity") or "").strip().lower()
    sev = SEV_OF_KO.get(sev, sev)
    if sev not in SEV_KO:
        sev = r["severity"]
    kind = str(f.get("kind") or "").strip().lower()
    kind = kind if kind in FINDING_KO else "violation"
    title = scout_line(textutil.mask(str(f.get("title") or "")), TITLE_MAX)
    why = textutil.mask(str(f.get("why") or "")).strip()[:WHY_MAX]
    if not title or not why:
        return None, "제목 · 까닭이 비었음"
    anchor = norm_anchor(textutil.mask(str(f.get("anchor") or "")))
    k = norm_known(f.get("known"), short) if short else str(f.get("known") or "").strip()
    sec = f.get("security") is True
    return {"rule": rid, "ruleTitle": r["title"], "severity": sev, "kind": kind, "file": path, "line": line, "anchor": anchor,
            "title": title, "why": "" if sec else why, "fix": "" if sec else scout_line(textutil.mask(str(f.get("fix") or "")), FIX_MAX),
            "sensitive": sec, "known": k if known and k in known else ""}, None


def scout_line(text, limit):
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


# ---- 장부 -------------------------------------------------------------------------------------------------

def ledger(data):
    a = data.get("arch")
    if not isinstance(a, dict):
        a = data["arch"] = {}
    if not isinstance(a.get("repos"), dict):
        a["repos"] = {}
    if not isinstance(a.get("fps"), dict):
        a["fps"] = {}
    return a


def repo_ledger(data, short):
    return ledger(data)["repos"].setdefault(short, {})


def week_of(t):
    d = dt.datetime.fromtimestamp(t, dt.timezone(dt.timedelta(hours=9)))
    y, w, _ = d.isocalendar()
    return "%d-W%02d" % (y, w)


def weekly_due(data, short, t, weekday=0):
    """주간 점검을 돌 때인지 — 이번 주(월~일, 한국 시각)에 아직 돌지 않았고 오늘이 정한 요일 또는 그 뒤(그 요일에 맥이 꺼져 있었으면 다음 회차에)."""
    d = dt.datetime.fromtimestamp(t, dt.timezone(dt.timedelta(hours=9)))
    if d.weekday() < weekday:
        return False
    w = ((ledger(data)["repos"].get(short) or {}).get("weekly") or {}).get("week")
    return w != week_of(t)


def daily_done(data, short, day):
    return (ledger(data)["repos"].get(short) or {}).get("day") == day


def known_for(data, short, files=None, limit=KNOWN_IN_PROMPT):
    """프롬프트에 줄 아는 위반(이 저장소 · 사라지지 않은 것) — 파일을 주면 그 파일들 것만. 높음 · 최근 것부터."""
    out = []
    for fp, e in ledger(data)["fps"].items():
        if e.get("repo") != short or e.get("state") == FP_GONE:
            continue
        if files is not None and e.get("file") not in files:
            continue
        out.append(dict(e, fp=fp))
    out.sort(key=lambda e: e.get("last") or "", reverse=True)          # 최근 것부터
    out.sort(key=lambda e: SEV_RANK.get(e.get("severity"), 3))          # 높음부터(안정 정렬 — 최근 것 먼저가 남음)
    return out[:limit]


def known_lines(entries):
    return "\n".join("- %s · 규칙 %s · %s%s%s · %s · %s%s · %s%s" % (
        e.get("vid") or e["fp"], e.get("rule"), e.get("file"), (":%s" % e["line"]) if e.get("line") else "", (" · " + e["anchor"]) if e.get("anchor") else "",
        SEV_KO.get(e.get("severity"), "?"), FP_STATES_KO.get(e.get("state"), e.get("state") or ""), " · 보안" if e.get("sensitive") else "",
        e.get("title") or "", (" (같은 위반의 다른 자리: %s)" % ", ".join(e["also"][:3])) if e.get("also") else "") for e in entries) or "(없음)"


def touch_fp(data, fp, f, t, mode, commit=None, state=None):
    """지문 장부 한 줄을 만들거나 고친다 → (줄, 새로 만들었는지)."""
    fps = ledger(data)["fps"]
    e = fps.get(fp)
    fresh = e is None
    if fresh:
        e = fps[fp] = {"repo": f["repo"], "vid": fp.rsplit("/", 1)[-1], "rule": f["rule"], "ruleTitle": f.get("ruleTitle") or "", "file": f["file"],
                       "anchor": f.get("anchor") or "", "group": group_of(f["repo"], f["rule"], f["file"]),
                       "hash": fingerprint(f["repo"], f["rule"], f["file"], f.get("anchor")), "sensitive": bool(f.get("sensitive")),
                       "first": iso(t), "seen": 0, "state": state or FP_REPORT, "item": None, "items": [], "changes": [], "from": mode}
    e.update(line=f.get("line"), severity=f["severity"], last=iso(t), seen=(e.get("seen") or 0) + 1)
    if fresh or not e.get("sensitive"):                  # 보안 위반은 처음 적은 성격 그대로(모델의 새 제목으로 덮지 않음)
        e["title"] = f["title"]
    if f.get("sensitive"):
        e["sensitive"] = True
    if commit:
        e["commit"] = commit
    if state:
        e["state"] = state
    return e, fresh


def prior_change(data, item):
    """같은 위반 묶음(같은 지문, 없으면 같은 저장소 · 규칙 · 파일)을 앞서 고친 change(가장 늦은 것) → key 또는 None. 이 항목 자신이 만든 change 는 뺀다."""
    a = item.get("arch") or {}
    fps = ledger(data)["fps"]
    mine = set(item.get("change") or [])
    best = None
    for fp, e in fps.items():
        if fp != a.get("fp") and e.get("group") != a.get("group"):
            continue
        for k in e.get("changes") or []:
            if k in mine:
                continue
            at = e.get("madeAt") or e.get("last") or ""
            pri = (1 if fp == a.get("fp") else 0, at)
            if best is None or pri > best[0]:
                best = (pri, k)
    return best[1] if best else None


# ---- 항목(조사 큐) -------------------------------------------------------------------------------------------

def commit_url(gh_repo, sha):
    return "https://github.com/%s/commit/%s" % (gh_repo, sha) if gh_repo and sha else ""


def pr_url(gh_repo, n):
    return "https://github.com/%s/pull/%s" % (gh_repo, n) if gh_repo and n else ""


def violation_text(a):
    """「조사」 탭 「위반」 칸 — `V-NN · 규칙 <번호> · <위반|의심>[ · 보안] · <파일>[:<줄>] · 커밋 <7자리>[ · PR #N]`,
    주간 요약은 `주간 점검 · <약칭> · 높음 n · 중간 m · 낮음 k`."""
    if not a:
        return ""
    if a.get("weekly"):
        c = a.get("counts") or {}
        return "주간 점검 · %s · %s" % (a.get("repo") or "", " · ".join("%s %d" % (SEV_KO[s], c.get(s, 0)) for s, _ in SEVERITIES))
    parts = ([a["vid"]] if a.get("vid") else []) + ["규칙 %s" % a.get("rule"), FINDING_KO.get(a.get("kind"), "위반")] + \
        (["보안"] if a.get("sensitive") else []) + ["%s%s" % (a.get("file") or "", (":%s" % a["line"]) if a.get("line") else "")]
    if a.get("commit"):
        parts.append("커밋 %s" % a["commit"][:7])
    if a.get("pr"):
        parts.append("PR #%s" % a["pr"])
    return " · ".join(parts)


def item_fields(f, short, gh_repo, mode, run_name, report=None):
    """위반 하나 → scout.add_item 필드(갈래 arch · 쓸모 개선)."""
    summary = SECURITY_NOTE if f.get("sensitive") else f["why"] + (("\n고칠 방향: " + f["fix"]) if f.get("fix") else "")
    sources = []
    if f.get("commit"):
        title = "커밋 %s%s" % (f["commit"][:7], (" — " + scout_line(textutil.mask(f.get("commitSubject") or ""), 100)) if f.get("commitSubject") else "")
        sources.append({"title": title, "url": commit_url(gh_repo, f["commit"])})
    if f.get("pr"):
        sources.append({"title": "PR #%s" % f["pr"], "url": pr_url(gh_repo, f["pr"])})
    if report:
        sources.append({"title": "주간 점검 보고 · %s" % shown_path(report), "url": ""})
    a = {k: f.get(k) for k in ("rule", "ruleTitle", "severity", "kind", "file", "line", "anchor", "why", "fix", "commit", "commitSubject", "pr", "fp", "vid")}
    if f.get("sensitive"):
        a.update(sensitive=True, why="", fix="")
    a.update(repo=short, group=group_of(short, f["rule"], f["file"]), mode=mode)
    if report:
        a["report"] = report
    return {"kind": BRANCH, "title": f["title"], "summary": summary, "value": "improve",
            "why": "규칙 %s %s — %s(%s)" % (f["rule"], f.get("ruleTitle") or "", FINDING_KO.get(f.get("kind"), "위반"), SEV_KO[f["severity"]]),
            "capabilities": [], "sources": sources, "product": "", "repo": "", "run": run_name, "focus": mode, "arch": a}


def shown_path(p):
    home = config.HOME
    p = str(p or "")
    return "~" + p[len(home):] if home and p.startswith(home + "/") else p


def counts(entries):
    c = {s: 0 for s, _ in SEVERITIES}
    for e in entries:
        if e.get("severity") in c:
            c[e["severity"]] += 1
    return c


# ---- 주간 보고 ----------------------------------------------------------------------------------------------

def _loc(e):
    return "`%s%s`" % (e.get("file") or "", (":%s" % e["line"]) if e.get("line") else "")


def _cell(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def _commit_cell(e, gh_repo):
    out = []
    if e.get("commit"):
        u = commit_url(gh_repo, e["commit"])
        out.append(("[%s](%s)" % (e["commit"][:7], u)) if u else e["commit"][:7])
    if e.get("pr"):
        u = pr_url(gh_repo, e["pr"])
        out.append(("[PR #%s](%s)" % (e["pr"], u)) if u else "PR #%s" % e["pr"])
    return " · ".join(out) or "—"


def render_report(short, gh_repo, ref, head, head_date, rules, found, prev, resolved, unchecked, overview, t, items=None, notes=""):
    """주간 점검 보고서(마크다운). found = 이번 주 위반들(지문 · 새로/그대로), prev = 지난 주간 장부(없으면 None),
    resolved = 사라진 지문 줄들, unchecked = 이번에 다시 확인하지 못한 아는 위반, items = {지문: 조사 번호}."""
    items = items or {}
    day = dt.datetime.fromtimestamp(t, dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d")
    now_c = counts(found)
    prev_c = (prev or {}).get("counts") or {}
    new = [e for e in found if e.get("new")]
    same = [e for e in found if not e.get("new")]
    L = ["# 아키텍처 주간 점검 — %s · %s" % (short, day), "",
         "- 저장소: %s · 기본 가지 `%s` @ `%s`%s" % (gh_repo or short, ref, (head or "")[:7], (" (%s)" % head_date) if head_date else ""),
         "- 규칙 파일: `%s` — 규칙 %d개(지문 %s)" % (shown_path(rules["path"]), len(rules["rules"]), rules["hash"]),
         "- 지난 점검: %s" % (("%s · `%s`%s%s" % (prev.get("day"), (prev.get("commit") or "")[:7], (" · " + os.path.basename(prev["report"])) if prev.get("report") else "",
                                                 " (현황 보고서 — 기준선)" if prev.get("baseline") else ""))
                           if prev else "없음(처음 점검)"),
         "", "## 한눈에", "", "| 심각도 | 이번 주 | 지난주 | 늘고 줄음 |", "|---|---:|---:|---:|"]
    for s, ko in SEVERITIES:
        a, b = now_c.get(s, 0), prev_c.get(s) if prev else None
        L.append("| %s | %d | %s | %s |" % (ko, a, "—" if b is None else b, "—" if b is None else ("%+d" % (a - b) if a != b else "0")))
    L += ["", "- 새로 나옴 %d · 그대로 %d · 사라짐 %d · 다시 확인 못 함 %d" % (len(new), len(same), len(resolved), len(unchecked))]
    if notes:
        L.append("- 메모: %s" % notes)
    L += ["", "## 전체 소견", "", (overview or "(모델이 소견을 남기지 않음)").strip(), "", "## 규칙별", "",
          "| 규칙 | 제목 | 높음 | 중간 | 낮음 |", "|---|---|---:|---:|---:|"]
    for r in rules["rules"]:
        c = counts([e for e in found if e["rule"] == r["id"]])
        L.append("| %s | %s | %d | %d | %d |" % (r["id"], _cell(r["title"]), c["high"], c["medium"], c["low"]))

    def table(title, rows, empty):
        L.extend(["", "## %s" % title, ""])
        if not rows:
            L.append(empty)
            return
        L.extend(["| 번호 | 심각도 | 규칙 | 위치 | 내용 | 고칠 방향 | 커밋 · PR | 조사 |", "|---|---|---|---|---|---|---|---|"])
        for e in sorted(rows, key=lambda x: (SEV_RANK.get(x.get("severity"), 3), vid_num(x.get("fp")), x.get("rule") or "", x.get("file") or "")):
            L.append("| %s | %s | %s | %s%s | %s%s%s | %s | %s | %s |" % (
                e.get("vid") or "—", SEV_KO.get(e.get("severity"), "?"), e.get("rule"), _loc(e), (" · " + _cell(e["anchor"])) if e.get("anchor") else "",
                "(보안) " if e.get("sensitive") else "", "(의심) " if e.get("kind") == "suspect" else "", _cell(e.get("title")),
                "—" if e.get("sensitive") else (_cell(e.get("fix")) or "—"), _commit_cell(e, gh_repo),
                items.get(e.get("fp")) or FP_STATES_KO.get(e.get("state"), "") or "—"))

    table("새로 나온 위반", new, "없음.")
    table("그대로인 위반", same, "없음.")
    L.extend(["", "## 사라진 위반(지난번에 있었고 이번에 고쳐짐)", ""])
    if resolved:
        for e in resolved:
            L.append("- %s · %s · 규칙 %s · %s%s — %s%s" % (e.get("vid") or "—", SEV_KO.get(e.get("severity"), "?"), e.get("rule"), _loc(e),
                                                          (" · " + e["anchor"]) if e.get("anchor") else "", _cell(e.get("title")),
                                                          (" · " + e["why"]) if e.get("why") else ""))
    else:
        L.append("없음.")
    L.extend(["", "## 다시 확인하지 못한 아는 위반", ""])
    if unchecked:
        L.append("이번 점검의 답에 나오지 않았어요 — 남아 있을 수 있어요(다음 주에 다시 봄).")
        L.append("")
        for e in unchecked:
            L.append("- %s · %s · 규칙 %s · %s — %s" % (e.get("vid") or "—", SEV_KO.get(e.get("severity"), "?"), e.get("rule"), _loc(e), _cell(e.get("title"))))
    else:
        L.append("없음.")
    L += ["", "## 읽는 법", "",
          "- 위반인지는 헤드리스 Claude(읽기 전용)가 규칙 파일을 읽고 판단했어요. 수집기는 규칙 번호 · 파일 · 줄 번호 · 심각도의 꼴만 확인해요.",
          "- 번호는 저장소마다 V-01 부터예요(기준선 = 현황 보고서의 위반, 새 위반은 그 다음 번호). 「새로 나옴」은 장부에 없던 위반, 「그대로」는 지난번에도 있던 위반이에요. 「사라짐」은 모델이 고쳐졌다고 답했거나 파일 · 함수가 없어진 것이에요.",
          "- (보안) 표시는 위치와 성격만 적었어요 — 우회 · 재현 방법은 보고서에 싣지 않아요.",
          "- 새로 나온 「높음」은 대시보드 「조사」 칸(갈래 아키텍처)에도 올라가요. 채택하면 유형 「개선」 change 가 되고, 같은 위반을 앞서 고친 change 가 있으면 그 change 에 이어져요(같은 이슈).",
          "- 규칙을 고치려면 change 보드 저장소의 `scout/arch-rules/%s.md` 를 고쳐요(다음 점검부터)." % short, ""]
    return "\n".join(L)
