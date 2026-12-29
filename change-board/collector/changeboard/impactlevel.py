"""(v1.38) 영향 수준 — change 가 자료와 약속을 얼마나 건드리는지의 신호와, 사람이 요청할 때만 만드는 보고서를 읽고 싣는 꼴. (change change-data-impact-light · 2026-12-27)

이 파일은 모델도 네트워크도 부르지 않는다(1분 수집이 함께 쓴다). 사람이 보고서를 요청한 사건을 받으면 그것을 만드는 도구를 뒤에서 띄울 뿐이다.

- 수준: 그 change 를 만든 에이전트가 record.md 「## 영향 수준」에 적은 줄. 도구는 꼴만 본다.
    - 예상 · 2026-12-27 15:00 · 더하기 · <까닭>
    - 실제 · 2026-12-27 18:00 · 자료 바꿈 +API · <까닭>
    - 사람이 고침 · 2026-12-28 09:00 · 더하기 · <까닭> (<누가>)
  지금 수준 = 사람이 고친 것 > 실제 > 예상. 같은 것이 여럿이면 맨 아래 줄. 하나도 없으면 「판정 없음」.
- 코드에 있는 것: 모델 없이 읽은 SQL 과 deploy.json. 적은 수준보다 큰 것을 뜻하면 함께 보인다(수준을 바꾸지는 않는다).
- 보고서 · 요청 · 운영의 양 · 사람이 고친 글: 이 맥의 STATE_DIR/impact-level/<약칭>__<이름>.json. 저장소에 커밋하지 않는다.
  tools/impact-level.py report 가 만든다(대시보드의 「상세 영향도 보고서 만들기」 → 사건 impact-report).
"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys

from . import config, deployplan, filelock, gitlocal, textutil

KST = dt.timezone(dt.timedelta(hours=9))
HEAD = textutil.LEVEL_HEAD             # record.md 의 절
COL = "영향 수준"                      # 「변경」 탭의 칸
DOC = "impact-level"                   # 「문서」 탭의 문서 이름
LEVELS = (("data", "자료 바꿈"), ("api", "API 바꿈"), ("add", "더하기"), ("code", "코드 안"), ("ui", "화면"))
KO = dict(LEVELS)
ORDER = [k for k, _ in LEVELS]
BIG = ("data", "api")
PHASES = (("expected", "예상"), ("actual", "실제"), ("human", "사람이 고침"))
NONE = "판정 없음"
ASKED, RUNNING, FAILED = "요청됨", "만드는 중", "못 만듦"
RUN_MAX = 40 * 60                      # 이보다 오래 「만드는 중」이면 멈춘 것으로 본다(초)
WHY_MAX = 300
LINE_RE = re.compile(r"- (예상|실제|사람이 고침) · (\d{4}-\d\d-\d\d \d\d:\d\d) · (%s)( \+API)? · (\S.*)" % "|".join(ko for _, ko in LEVELS))      # 약속한 꼴의 줄 하나만 — 까닭의 뜻은 읽지 않는다
KINDS = ("db", "file", "object", "sheet", "json", "cache", "api", "event", "config", "package", "code", "ui")
REPORT = (("migration", "자료를 옮기는 방법"), ("time", "걸리는 시간"), ("lock", "잠금과 멈춤"), ("rollback", "되돌리는 법"), ("irreversible", "되돌릴 수 없는 것"),
          ("order", "배포 순서"), ("coexist", "옛 판과 새 판이 함께 도는 동안"), ("fix", "고쳐야 할 쪽"))
RKO = dict(REPORT)
EDITS = dict(RKO, callers="API 를 부르는 곳")      # 사람이 고칠 수 있는 항목
NEED = {"data": ("migration", "time", "lock", "rollback", "irreversible", "order", "coexist"), "api": ("fix", "coexist", "order", "rollback")}
MEASURE = ("rows", "affected", "bytes", "perDay", "callsPerDay")
OWN_LINES = ("diff --git", "+", "-", "Binary")      # 견주는 줄 — 줄 번호와 둘레 글은 main 을 합치면 바뀐다
SECRETS = (".env*", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "credentials.json", "token.json", "secrets.*", ".npmrc", ".netrc", "id_rsa*", "id_ed25519*")
OUTSIDE = [".", ":(exclude)openspec"] + [":(exclude,glob)**/" + x for x in SECRETS]      # 비밀 파일은 견주지도 읽지도 않는다


# ---- 읽기 · 쓰기 ---------------------------------------------------------------------------------------------

def load(text):
    """파일의 글 → 사전. 없거나 꼴이 아니면 {}."""
    try:
        d = json.loads(text) if text else {}
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def local_file(key):
    return os.path.join(config.STATE_DIR, "impact-level", key.replace("/", "__") + ".json")


def local(key):
    """이 맥에 둔 것. 꼴이 다른 칸은 없는 것으로 본다."""
    want = {"measures": list}
    return {k: v for k, v in load(gitlocal.read_text(local_file(key))).items() if k == "v" or isinstance(v, want.get(k, dict))}


def save(path, d):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def signature(diff):
    """`git diff -U0` 의 바뀐 줄만 센 지문."""
    return hashlib.sha256("\n".join(x for x in diff.split("\n") if x.startswith(OWN_LINES)).encode("utf-8", "replace")).hexdigest()[:16]


def diff_args(base, head):
    return ["diff", "-U0", "--no-renames", "--no-color", "--no-ext-diff", base, head, "--"] + OUTSIDE


# ---- 수준(record.md 의 줄) -----------------------------------------------------------------------------------

def level_line(phase, at, level, api, why):
    return "- %s · %s · %s%s · %s" % (dict(PHASES)[phase], at, KO[level], " +API" if api and level == "data" else "", why)


def read_levels(record):
    """→ ({"expected","actual","human"} → {"level","also","at","why"}, 꼴이 틀린 줄들)."""
    out, bad, back = {}, [], {ko: k for k, ko in PHASES}
    ids = {ko: k for k, ko in LEVELS}
    for raw in (textutil.section(record, HEAD[3:]) or "").splitlines():
        x = raw.rstrip()
        if not x.startswith(tuple("- " + ko for ko in back)):              # 파일 끝에 붙는 다른 도구의 줄(「- 검증 · …」)이 이 절에 놓일 수 있다
            continue
        m = LINE_RE.fullmatch(x)
        if not m or (m.group(4) and ids[m.group(3)] != "data"):
            bad.append(x)
            continue
        out[back[m.group(1)]] = {"level": ids[m.group(3)], "also": ["api"] if m.group(4) else [], "at": m.group(2), "why": m.group(5).strip()[:WHY_MAX]}
    return out, bad


# ---- 코드에 있는 것(모델 없이) -------------------------------------------------------------------------------

def sql_facts(sql):
    """sqldiff 의 결과 → [{"level","text"}]. 새로 만든 테이블의 행을 고치는 문장은 쌓인 자료가 아니다."""
    new, out = {t["name"] for t in sql["tables"] if t["op"] == "add"}, []
    whole = lambda n: n if "." in n else "public." + n
    for t in sql["tables"]:
        gone = [r["what"] for r in t["rows"] if r["op"] == "drop"]
        turned = [r["what"] for r in t["rows"] if r["op"] == "change" and r["what"].startswith("칸 ")]
        if t["op"] == "drop":
            out.append({"level": "data", "text": "테이블 %s 을(를) 없애는 SQL (%s)" % (t["name"], t["file"])})
        elif t["op"] == "add":
            out.append({"level": "add", "text": "테이블 %s 을(를) 더하는 SQL (%s)" % (t["name"], t["file"])})
        elif gone or turned:
            out.append({"level": "data", "text": "테이블 %s 의 있던 것을 바꾸는 SQL: %s (%s)" % (t["name"], ", ".join((gone + turned)[:6]), t["file"])})
        else:
            out.append({"level": "add", "text": "테이블 %s 에 더하는 SQL: %s (%s)" % (t["name"], ", ".join(r["what"] for r in t["rows"][:6]), t["file"])})
    for s in sql["statements"]:
        names = [n for n in s["names"] if whole(n) not in new]
        if s["kind"] in ("update", "delete", "merge", "truncate") and names:
            out.append({"level": "data", "text": "쌓인 행을 고치는 SQL: %s %s (%s:%d)" % (s["kind"], ", ".join(names), s["file"], s["line"])})
    return out[:30]


def facts_of(docs, mine):
    """deploy.json(늘 지금 것) + 검수를 요청할 때 읽어 둔 바뀐 SQL → [{"level","text"}]."""
    d = deployplan.parse_deploy((docs or {}).get("deploy.json"))[0] or {}
    files = [x["file"] for x in d.get("prod_sql") or []]
    return ([{"level": "add", "text": "반영할 때 운영에서 돌리는 SQL 파일 %d개: %s" % (len(files), ", ".join(files[:4]))}] if files else []) + list((mine.get("facts") or {}).get("list") or [])


def beyond(level, facts):
    """적은 수준보다 큰 것을 뜻하는 사실들. 적은 것이 없으면 모두."""
    n = ORDER.index(level) if level in KO else 99
    return [f["text"] for f in facts if ORDER.index(f["level"]) < n]


# ---- 보고서 --------------------------------------------------------------------------------------------------

def current(mine):
    """보고서에 사람이 고친 글을 얹은 것. 따로 두므로 다시 만들어도 고친 글이 남는다. 보고서가 없으면 None."""
    j, e = mine.get("report"), mine.get("edits") or {}
    if not j or not e:
        return j or None
    j = dict(j, report=dict(j.get("report") or {}, **{k: x["text"] for k, x in e.items() if k != "callers"}))
    if "callers" in e:
        c = j.get("callers") or {}
        j["callers"] = dict(c, searched=" · ".join(x for x in (c.get("searched"), "사람이 적음: " + e["callers"]["text"]) if x))
    return j


def level_of(items):
    """근거가 남은 것 가운데 가장 큰 수준 → (수준, 함께 걸린 것)."""
    has = {x.get("level") for x in items}
    level = next((k for k in ORDER if k in has), "")
    return level, ["api"] if level == "data" and "api" in has else []


def gaps(j):
    """만든 보고서에서 비어 있는 것의 이름들. 보고서가 없거나 낮은 수준이면 빈 목록."""
    level, also = (j or {}).get("level"), (j or {}).get("also") or []
    if level not in BIG:
        return []
    rep, need = j.get("report") or {}, list(NEED[level])
    if also:
        need += [k for k in NEED["api"] if k not in need]
    out = [RKO[k] for k, _ in REPORT if k in need and not str(rep.get(k) or "").strip()]
    return out + ([EDITS["callers"]] if (level == "api" or also) and not j.get("callers") else [])


def request_of(mine, now=None):
    """보고서 요청의 지금 상태 → {"state": 요청됨|만드는 중|못 만듦, "at", "note"} 또는 None(없음 · 다 만듦)."""
    r = mine.get("request")
    if not r or r.get("state") not in (ASKED, RUNNING, FAILED):
        return None
    out = {k: str(r.get(k) or "") for k in ("state", "at", "note")}
    if now and out["state"] in (ASKED, RUNNING) and now - float(r.get("ts") or 0) > RUN_MAX:
        out.update(state=FAILED, note="만들다가 멈춤")
    return out


def summary(record, docs, mine, sig="", ended=False, now=None):
    """→ 칸에 싣는 요약(보일 것이 없으면 None)."""
    lv, bad = read_levels(record)
    j = current(mine)
    if ended and not lv and not j:
        return None
    e, a, h = (lv.get(k) or {} for k in ("expected", "actual", "human"))
    x = h or a or e
    level, was = x.get("level", ""), (a or e).get("level", "")
    return {"level": level, "also": x.get("also") or [], "phase": "" if not level else "actual" if a or h else "expected", "expected": e.get("level", ""), "actual": a.get("level", ""),
            "diff": bool(e and a and e["level"] != a["level"]), "at": x.get("at", ""), "summary": x.get("why", ""),
            "human": {"level": h["level"], "was": was, "why": h["why"], "at": h["at"]} if h else None,
            "state": "" if level else NONE, "why": "적은 줄의 꼴이 틀림" if bad and not level else "", "facts": beyond(level, facts_of(docs, mine))[:6],
            "report": bool(j), "reportAt": str((j or {}).get("at") or ""), "reportLevel": str((j or {}).get("level") or ""), "stale": bool(sig and (j or {}).get("sig") and sig != j["sig"]),
            "request": None if ended else request_of(mine, now), "gaps": gaps(j), "measured": max([str(m.get("at") or "") for m in mine.get("measures") or []] or [""])}


def clean(x):
    if isinstance(x, str):
        return textutil.mask(x)
    if isinstance(x, list):
        return [clean(v) for v in x]
    return {k: clean(v) for k, v in x.items()} if isinstance(x, dict) else x


# ---- 시트에 싣기 ---------------------------------------------------------------------------------------------

def name_of(s):
    return (KO.get(s["level"]) or NONE) + (" +API" if s["also"] else "")


def line(s):
    """칸 첫 줄 — 「자료 바꿈 +API · 예상과 다름 · 보고서 있음」."""
    return " · ".join(x for x in (name_of(s), "예상" if s["phase"] == "expected" else "", "예상과 다름" if s["diff"] else "", "사람이 고침" if s["human"] else "", "코드와 다름" if s["level"] and s["facts"] else "",
                                  "보고서 " + s["request"]["state"] if s["request"] else "", ("보고서 있음(그 뒤 바뀜)" if s["stale"] else "보고서 있음") if s["report"] else "") if x)


def cell(s):
    return "%s\n%s" % (line(s), json.dumps(s, ensure_ascii=False, separators=(",", ":"))) if s else ""


def cut(x, n):
    x = str(x or "")
    return x if len(x) <= n else x[:n - 1] + "…"


def body(s, mine, room=1.0):
    """보고서 하나(화면이 읽는 사전). room 이 작으면 긴 글과 뒤쪽 항목을 줄인다."""
    j = current(mine) or {}
    n = lambda k: max(3, int(k * room))
    items = [dict({k: x.get(k) or "" for k in ("level", "kind", "name")}, moves=x.get("moves") is True, **{k: cut(x.get(k), n(500)) for k in ("what", "before", "after")},
                  evidence=[{"file": e.get("file") or "", "quote": cut(e.get("quote"), n(400))} for e in (x.get("evidence") or [])[:n(4)]]) for x in j.get("items") or []]
    tables = j.get("tables") or []
    callers = j.get("callers")
    if callers:
        callers = {"rows": [dict(x, why=cut(x.get("why"), n(300))) for x in (callers.get("rows") or [])[:n(60)]], "searched": callers.get("searched") or "", "notSearched": list(callers.get("notSearched") or [])}
    unknown = list(j.get("unknown") or [])
    for name, all_, k in (("바뀌는 것", items, n(40)), ("테이블", tables, n(30))):
        if len(all_) > k:
            unknown.append("%s %d개 가운데 %d개만 실음" % (name, len(all_), k))
    return dict(s, v=2, reportAlso=j.get("also") or [], reportSummary=str(j.get("summary") or ""), items=items[:n(40)],
                tables=[dict(t, rows=(t.get("rows") or [])[:n(40)]) for t in tables[:n(30)]],
                report={k: cut((j.get("report") or {}).get(k), n(1500)) for k, _ in REPORT}, callers=callers, touch=(j.get("touch") or [])[:n(30)], edited=list(mine.get("edits") or {}),
                measures=[dict({k: x.get(k) for k in MEASURE}, **{k: str(x.get(k) or "") for k in ("target", "at", "how", "note")}) for x in (mine.get("measures") or [])[:n(40)]],
                estimate=mine.get("estimate"), unknown=[cut(x, n(300)) for x in unknown])


def text(d):
    """사람이 읽는 글(문서의 앞부분)."""
    out = ["# 영향 보고서 — %s" % (KO.get(d["reportLevel"]) or NONE), "", d["reportSummary"]]
    for k, ko in REPORT:
        if d["report"][k]:
            out += ["", "## " + ko, "", d["report"][k]]
    for ko, xs in (("바뀌는 것", ["%s — %s" % (x["name"], x["what"]) for x in d["items"]]), ("확인하지 못한 것", d["unknown"])):
        if xs:
            out += ["", "## " + ko, ""] + ["- " + " ".join(str(x).split()) for x in xs]
    return "\n".join(out)


def doc_rows(key, s, mine):
    """「문서」 탭의 `impact-level` 줄(보고서가 있을 때만). 다 실릴 때까지 줄인다(잘리면 화면이 나눠 읽지 못한다)."""
    if not s or not mine.get("report"):
        return []
    for room in (1.0, 0.6, 0.35, 0.2, 0.1):
        d = clean(body(s, mine, room))
        t = "%s\n\n```json\n%s\n```\n" % (text(d), json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        if len(t) <= config.DOC_CELL_MAX:
            return [[key, DOC, t]]
    return []


def attach(docs, key, sig="", ended=False, publish=True, log=None, now=None):
    """수집기가 부르는 자리 → (스냅숏 · 칸에 실을 요약, 문서 줄). publish=False 면 보고서 글은 싣지 않는다(글을 더 싣지 않기로 한 저장소).
    여기서 난 오류는 이 change 의 칸만 비우고 회차는 이어진다."""
    try:
        mine = local(key)
        s = clean(summary((docs or {}).get("record.md"), docs, mine, sig, ended, now))
        if not s:
            return None, []
        rows = doc_rows(key, s, mine) if publish else []
        if s["report"] and not rows:
            s["why"] = "이 저장소는 보고서 글을 싣지 않음" if not publish else "보고서가 커서 싣지 못함"
        s["report"] = bool(rows)
        s["closed"] = not publish                          # 만들어도 화면에서 읽을 수 없으니 요청도 받지 않는다
        return s, rows
    except Exception as e:                                # noqa: BLE001
        if log:
            log("영향 수준을 읽지 못함(%s): %s: %s" % (key, type(e).__name__, e))
        return None, []


# ---- 보고서 요청(사건 impact-report) -------------------------------------------------------------------------

KIND = "impact-report"
_WORKERS = []                          # 띄운 일꾼(기다리지 않음 — 붙잡아 두기만)


def on_event(proc, rec, key, name, now):
    """사람이 대시보드에서 누른 「상세 영향도 보고서 만들기」 → 결과 글. 두 번 눌러도 한 번만 만들고, 이미 있는 것은 그 뒤 바뀌었을 때만 다시 만든다."""
    c = proc.changes.get(key)
    if not c:
        return proc._done(rec, "실패: 모르는 change")
    if c.get("stage") in ("종료", "버림"):
        return proc._done(rec, "실패: 끝난 change 라 보고서를 만들지 않음")
    path, _ = proc._record_of(c, name)
    if not path:
        return proc._done(rec, "실패: 이 맥에 작업 트리가 없어 만들지 못함")
    seen = c.get("impactLevel") or {}
    if seen.get("closed"):
        return proc._done(rec, "거절: 보고서 글을 시트에 싣지 않는 저장소라 만들지 않음")

    def ask(d):
        r = request_of(d, now)
        if r and r["state"] != FAILED:
            return "거절: 이미 요청됨(%s · %s) — 한 번만 만듦" % (r["state"], r["at"])
        if d.get("report") and not r and not (seen.get("stale") and seen.get("reportAt") == d["report"].get("at")):      # 수집한 뒤에 새로 만들어졌으면 그 「바뀜」은 앞 보고서의 것
            return "거절: 이미 만든 보고서가 있음(%s) — 그 뒤 바뀐 것이 없어 다시 만들지 않음" % d["report"].get("at")
        d["request"] = {"state": ASKED, "at": dt.datetime.fromtimestamp(now, KST).strftime("%Y-%m-%d %H:%M"), "ts": now, "by": rec.get("by") or "", "note": ""}
        return None
    if proc.dry_run:
        return proc._done(rec, ask(local(key)) or "보고서 요청 받음(dry-run: 하지 않음)")
    f = local_file(key)
    os.makedirs(os.path.dirname(f), mode=0o700, exist_ok=True)
    with filelock.held(f[:-5] + ".lock"):
        d = local(key) or {"v": 2}
        no = ask(d)
        if not no:
            save(f, d)
    if no:
        return proc._done(rec, no)
    try:
        wake(key, os.path.dirname(path))
    except OSError as e:
        with filelock.held(f[:-5] + ".lock"):
            d = local(key)
            d["request"].update(state=FAILED, note="도구를 띄우지 못함")
            save(f, d)
        return proc._done(rec, "실패: 보고서 도구를 띄우지 못함(%s)" % type(e).__name__)
    return proc._done(rec, "보고서 만들기 시작함 — 보통 1~3분")


def wake(key, cdir):
    """보고서 도구를 새 세션으로 띄운다(launchd 가 회차를 끝낼 때 함께 죽지 않게)."""
    script = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "impact-level.py")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    with open(local_file(key)[:-5] + ".out", "wb") as lf:      # 마지막 한 번 것만 남긴다
        _WORKERS.append(subprocess.Popen([sys.executable, script, "report", cdir, "--again"], stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, close_fds=True, **kw))
