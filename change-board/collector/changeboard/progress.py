"""(v1.26) 작업 진행 거울 — 훅이 쓴 진행 파일 → change 마다 짧은 요약(스냅숏 `progress` · 시트 「작업 진행」 칸 · 카드).

1분마다 도는 수집기(runner.run_once)가 부른다. 새 launchd 작업 · 데몬 · 모델은 없다. 하는 일:
  1. 색인(<진행 폴더>/index.json) — 이 회차에 모은 change 의 작업 트리(where.worktree)를 훅에 넘긴다. 훅은 이것만 보고
     어느 change 의 일인지 안다(작업 트리 → change 를 두 번 계산하지 않음). 끝난 · 버린 change, 기본 가지(main)에 선 작업 트리,
     수집기 임시 작업 트리는 넣지 않는다.
  2. (v1.27) 「지금 하는 일」 한 줄(에이전트가 도구 입력에 쓴 설명 글) · 묶은 최근 일 · 가지의 마지막 커밋 · tasks 체크 수. 구현 중인데
     기록이 없으면 아는 것만 담아 「진행 기록 없음」. 요약 — 진행 파일(<약칭>__<이름>.jsonl)의 마지막 움직임 · 최근 일 · 마지막 시험 명령의 끝 코드 · 사진 수 · 「멈춘 듯」.
     뜻을 읽지 않는다: 시험인지는 훅이 등록된 시험 명령 · 알려진 실행기의 앞 낱말로 정한 것 그대로, 멈춘 듯은 시간만.
     (v1.28) 계획 — 에이전트가 progress_report.py 로 남긴 보고(계획 · 방향 바꿈 · 막힘 · 물을 것)와 기계로 잡은 것(할 일 목록 도구 · 계획 모드 ·
     tasks.md 항목 · design.md)을 시간순으로. 문서는 회차마다 내용을 앞서 본 것과 견주어 달라졌을 때만 진행 파일에 한 줄(watch_docs) —
     앞서 본 것도 그 진행 파일에 있어 따로 든 상태가 없다. 뜻을 읽지 않는다: 갈래는 보고의 인자 · 부른 도구 · 파일 이름으로만.
  3. 사진 올리기(시트를 쓰는 보통 회차만) — 진행 파일에 나온 새 사진을 change 마다 10분에 한 번 묶어(최근 4장 · change 하나 40장까지)
     기존 attach.py 로 그 change 의 드라이브 첨부 폴더에 올린다. 가장 최근 올린 한 장이 카드의 진행 썸네일.
     회차는 올릴 것만 정해 일감 파일(uploads-job.json)로 남기고 따로 도는 일꾼(collector/progress_upload.py — 새 세션)을 띄운 뒤
     기다리지 않는다. 일꾼이 잠금(uploads.lock)을 잡고 attach.py 를 차례로 부르며 결과를 장부(uploads.json)에 쓴다 — 회차 잠금
     (collector.lock)을 잡은 채 attach.py 를 기다리지 않게(받은 사건 처리 · 1분 회차가 올리기에 밀리지 않게).
"""
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time

from . import config, filelock, textutil
from .progress_event import DOC, INDEX, ITEM_MAX, ITEMS_MAX, REPORT, SUFFIX, VERSION as INDEX_VERSION
from .progress_event import append, file_name, load_index, short_text, stamp

KST = dt.timezone(dt.timedelta(hours=9))
IMPL = "구현 중"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")
SKIP_STAGES = ("종료", "버림")
DEFAULT_BRANCHES = ("main", "master")
UPLOADS = "uploads.json"
UPLOAD_LOCK = "uploads.lock"     # 일꾼이 도는 동안 잡는 잠금(수집기는 계획할 때 잠깐 — 못 잡으면 이번 회차는 건너뜀)
UPLOAD_JOB = "uploads-job.json"  # 수집기가 정한 일감(일꾼이 다 하면 지움)
UPLOAD_LOG = "uploads.log"       # 일꾼의 출력(256KB 넘으면 뒤 64KB 만)
_WORKERS = []                    # 띄운 일꾼(기다리지 않음 — 다 쓴 Popen 이 지워지며 내는 경고를 막으려 붙잡아 둘 뿐)
JOB_STALE_SEC = 900              # 일감 파일이 이보다 오래됐는데 잠금이 비어 있으면(일꾼이 죽음) 버리고 다시 정한다
EDIT_TOOLS = {"Edit": "고침", "MultiEdit": "고침", "NotebookEdit": "고침", "Write": "씀"}
LINE_MAX = 160
SUBJECT_MAX = 80


def _iso(ts):
    return dt.datetime.fromtimestamp(ts, KST).replace(microsecond=0).isoformat() if ts else None


def _kst(ts, fmt):
    return dt.datetime.fromtimestamp(ts, KST).strftime(fmt)


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, data):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


# ---- 1. 색인 ------------------------------------------------------------------------------------

def _tail(branch):
    return (branch or "").rsplit("/", 1)[-1]


def index_entries(changes, repos):
    """이 회차의 change 목록 → 색인의 작업 트리 항목들(경로 순). 작업 트리 하나가 change 여럿을 가지면 가지 이름 끝이 그 change 이름인 것 먼저,
    그다음 바뀐 때 늦은 것."""
    tests = {r["short"]: list(r.get("tests") or []) for r in repos or []}
    closed = {r["short"] for r in repos or [] if r.get("customer_private")}
    tmp_root = os.path.normpath(config.tmp_worktrees_dir())
    by_wt = {}
    for c in changes:
        w = c.get("where") or {}
        wt = w.get("worktree")
        if not wt or c.get("stage") in SKIP_STAGES:
            continue
        if (w.get("branch") or "") in DEFAULT_BRANCHES:
            continue          # 기본 가지에 선 작업 트리(주 체크아웃) — 오케스트레이터 · 수집기 일이 섞인다
        nwt = os.path.normpath(wt)
        if nwt == tmp_root or nwt.startswith(tmp_root + os.sep):
            continue          # 수집기 임시 작업 트리(accept · 버림)
        ent = by_wt.setdefault(nwt, {"path": nwt, "branch": w.get("branch") or "", "changes": [],
                                     "tests": tests.get(c.get("repoShort"), [])})
        ent["changes"].append(c)
    out = []
    for nwt in sorted(by_wt):
        ent = by_wt[nwt]
        chs = sorted(ent["changes"], key=lambda c: (c["name"] != _tail(ent["branch"]), -(_epoch(c.get("updatedAt")) or 0), c["key"]))
        item = {"path": nwt, "changes": [{"key": c["key"], "file": file_name(c["key"]), "dir": "openspec/changes/" + c["name"]} for c in chs]}
        try:
            real = os.path.realpath(nwt)
        except OSError:
            real = nwt
        if real != nwt:
            item["real"] = real
        if ent["tests"]:
            item["tests"] = ent["tests"]
        if any(c.get("repoShort") in closed for c in chs):
            item["private"] = True
        out.append(item)
    return out


def _epoch(v):
    if not v:
        return None
    try:
        s = str(v)
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=KST)
        return d.timestamp()
    except ValueError:
        return None


def write_index(changes, repos, now, pdir=None):
    """색인을 쓴다(작업 트리 목록이 바뀌었을 때만 — 같으면 그대로). → 바뀌었는지."""
    pdir = pdir or config.progress_dir()
    wts = index_entries(changes, repos)
    data = {"version": INDEX_VERSION, "worktrees": wts}
    private = sorted({q for r in repos or [] if r.get("customer_private") for p in r.get("paths") or () for q in (os.path.normpath(p), os.path.realpath(p))})
    if private:
        data["private"] = private      # (v1.31) 비공개 저장소의 자리 — 그 경로가 적힌 명령은 다른 카드에 남기지 않는다
    old = load_index(pdir)
    if old and {k: v for k, v in old.items() if k != "at"} == data:
        return False
    _save(os.path.join(pdir, INDEX), dict(data, at=_iso(now)))
    try:
        os.chmod(pdir, 0o700)
    except OSError:
        pass
    return True


# ---- 2. 요약 ------------------------------------------------------------------------------------

def read_events(path):
    """진행 파일 → 줄 사전 목록(시각 순). 깨진 줄은 건너뛴다(훅이 비동기라 줄 순서가 조금 섞일 수 있다)."""
    out = []
    try:
        with open(path, "rb") as f:
            try: # 줄이는(_trim) 순간의 빈 파일을 읽지 않게 — 쓰는 쪽의 LOCK_EX 와 짝
                import fcntl
                fcntl.flock(f, fcntl.LOCK_SH)
            except (ImportError, OSError):
                pass
            data = f.read()
    except OSError:
        return out
    for line in data.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and isinstance(e.get("ts"), (int, float)) and isinstance(e.get("tool"), str):
            out.append(e)
    out.sort(key=lambda e: e["ts"])
    return out


def _test_state(e):
    """시험 상태 — 훅이 셸 규칙으로 정한 시험 조각의 끝 코드(texit)만 본다. `시험 | tail` 처럼 뒤 명령이 끝 코드를 정하면 모름."""
    if e.get("bg"):
        return "배경 실행(끝 코드 모름)"
    if e.get("int"):
        return "중단"
    tx = e.get("texit")
    if tx == 0:
        return "통과"
    if isinstance(tx, int):
        return "실패(끝 코드 %d)" % tx
    return "끝 코드 모름"


def _run_state(e):
    if e.get("bg"):
        return "배경 실행"
    return "중단" if e.get("int") else ""


def _plain(e):
    """설명 글도 결과도 없는 명령 줄(옛 줄의 cat · sed …) — 이름으로 고르지 않고 「말해 주는 것이 없음」으로만 안다."""
    return e.get("tool") == "Bash" and not (_say(e) or e.get("commit") or e.get("test") or e.get("push"))


def _say(e):
    """(v1.27) 에이전트가 도구 입력에 쓴 짧은 설명 글(훅이 가려서 남긴 것). 옛 줄에는 없다."""
    v = e.get("todo") or e.get("desc")
    return " ".join(v.split()) if isinstance(v, str) else ""


def shown(e):
    """최근 일 줄에 보이는 호출인지(도구 종류 · 설명 글이 있는지로만 — 읽기 · 찾기는 마지막 움직임 시각에만 셈)."""
    t = e.get("tool")
    return bool(_say(e)) or (t in EDIT_TOOLS and e.get("what")) or (t == "Read" and e.get("media")) or t == "Bash" or t in ("Agent", "Task")


def event_text(e):
    """줄 하나 → 짧은 글(시각 · 누가 빼고). 설명 글이 있으면 그것이 먼저. 비밀값 · 메일은 여기서 가리고 칸 전체에서 다시 가린다."""
    t, what, say = e.get("tool"), str(e.get("what") or ""), _say(e)
    if t in EDIT_TOOLS:
        s = "%s %s" % (EDIT_TOOLS[t], what)
    elif t == "Read" and not say:
        s = "%s 봄 %s" % ("영상" if what.lower().endswith((".mp4", ".mov")) else "사진", what)
    elif t == "Bash":
        if e.get("commit"):
            s = "커밋 「%s」" % textutil.mask(str(e["commit"]))[:SUBJECT_MAX]
        elif e.get("test"):
            known = isinstance(e.get("texit"), int) and not e.get("bg") and not e.get("int")
            s = "%s%s" % (say or "시험 %s" % e["test"], (" · 시험 " if say else " · ") + _test_state(e) if known else "")
        else:
            st = _run_state(e)
            s = "%s%s" % (say or "실행 %s" % (what or "명령"), (" · " + st) if st else "")
        if e.get("push"):
            s += " · push"
    elif t in ("Agent", "Task"):
        s = "서브 에이전트 %s" % (("— " + say) if say else what)
    else:
        s = say or t
    return textutil.mask(" ".join(s.split()))[:LINE_MAX]


def _fold_text(words, one):
    """설명 없는 명령 묶음 {첫 낱말: 횟수} → 「설명 없는 명령 12번(cat 5 · sed 4 · grep 2 …)」."""
    n = sum(words.values())
    if n == 1:
        return one
    top = sorted(words, key=lambda w: (-words[w], w))
    return "설명 없는 명령 %d번(%s%s)" % (n, " · ".join("%s %d" % (w, words[w]) for w in top[:3]), " …" if len(top) > 3 else "")


def timeline(events, limit):
    """최근 일(최근 것부터) — 잇단 설명 없는 명령은 한 줄로 묶고, 같은 글이 잇달면 「×N」. 시각은 묶음의 가장 늦은 것."""
    out = []
    for e in reversed(events):
        if not shown(e):
            continue
        g = out[-1] if out else None
        agent = e.get("agent") or None
        if _plain(e):
            w = str(e.get("what") or "명령")
            if g and g["words"] and g["agent"] == agent:
                g["words"][w] = g["words"].get(w, 0) + 1
                continue
            text, words = event_text(e), {w: 1}
        else:
            text, words = event_text(e), None
            if g and not g["words"] and g["text"] == text and g["agent"] == agent:
                g["n"] += 1
                continue
        if len(out) >= limit:
            break
        out.append({"at": e["ts"], "text": text, "agent": agent, "words": words, "n": 1})
    return [{"at": _iso(g["at"]), "agent": g["agent"],
             "text": textutil.mask(_fold_text(g["words"], g["text"])) if g["words"] else g["text"] + (" ×%d" % g["n"] if g["n"] > 1 else "")} for g in out]


def current(events):
    """「지금 하는 일」 한 줄 — 가장 늦은 설명 글. 그 글이 마지막 움직임보다 PROGRESS_SAY_SEC 넘게 묵었으면 그 뒤에 한 일(고침 · 커밋 · 시험 …).
    둘 다 없으면 None(설명 없는 명령뿐)."""
    said = next((e for e in reversed(events) if _say(e)), None)
    if not said or events[-1]["ts"] - said["ts"] > config.PROGRESS_SAY_SEC:
        after = said["ts"] if said else float("-inf")      # 묵은 설명 글(과 그 앞일)로 되돌아가지 않는다
        said = next((e for e in reversed(events) if e["ts"] > after and shown(e) and not _plain(e)), None)
    return {"at": _iso(said["ts"]), "text": event_text(said), "agent": said.get("agent") or None} if said else None


# ---- (v1.28) 계획 --------------------------------------------------------------------------------

PLAN_LABEL = {"plan": "계획", "change": "방향 바꿈", "blocked": "막힘", "question": "물을 것", "list": "할 일 목록", "doc": "계획 문서"}
TASKS_MD, DESIGN_MD = "tasks.md", "design.md"


def _items(v):
    return [[int(x[0]), x[1]] for x in v if isinstance(x, list) and len(x) == 2 and isinstance(x[0], int) and isinstance(x[1], str) and x[1]] \
        if isinstance(v, list) else []


def _names(texts, n=3):
    cut = lambda s: s if len(s) <= 40 else s[:39].rstrip() + "…"
    return " · ".join(cut(t) for t in texts[:n]) + (" 외 %d개" % (len(texts) - n) if len(texts) > n else "")


def _list_change(old, new):
    """항목 글의 모임이 달라졌으면 그 글, 상태(체크)만 달라졌으면 None."""
    a, b = [t for _, t in old or []], [t for _, t in new]
    if old is None or not a:
        return "%d개 — %s" % (len(b), _names(b)) if b else None
    add, sub = [t for t in b if t not in set(a)], [t for t in a if t not in set(b)]
    if not add and not sub:
        return None
    return " / ".join((["더함: " + _names(add)] if add else []) + (["뺌: " + _names(sub)] if sub else []))


def plan_history(events):
    """진행 줄 → 계획이 바뀌어 온 차례(이른 것부터) [{"ts","kind","text","why"}]."""
    out, lists, tasks, design = [], {}, None, None
    for e in events:
        kind, text, why = None, None, None
        if e.get("tool") == REPORT:
            if e.get("kind") in PLAN_LABEL and isinstance(e.get("text"), str):
                kind, text, why = e["kind"], e["text"], e.get("why") if isinstance(e.get("why"), str) else None
        elif e.get("tool") == DOC:
            if "items" in e:
                got = _items(e["items"])
                ch = None if e.get("base") else _list_change(tasks, got)
                tasks = got
                if ch:
                    kind, text = "doc", "%s 할 일 %s" % (TASKS_MD, ch)
            if e.get("sig"):
                if not e.get("base"):
                    kind, text = "doc", "%s %s" % (DESIGN_MD, "고침" if design else "씀")
                design = e["sig"]
        elif isinstance(e.get("plan"), str):          # 계획 모드(ExitPlanMode)
            kind, text = "plan", e["plan"]
        elif "items" in e:
            who, got = e.get("aid") or "", _items(e["items"])
            ch = _list_change(lists.get(who), got)
            lists[who] = got
            if ch:
                kind, text = "list", ch
        if not kind or not text:
            continue
        one = {"ts": e["ts"], "kind": kind, "text": textutil.mask(text), "why": textutil.mask(why) if why else None}
        if kind == "question" and isinstance(e.get("ask"), str) and e["ask"].startswith("A-"):
            one["ask"] = e["ask"]           # (v1.31) 이 물음의 승인 요청 번호
        if out and kind == "doc" and out[-1]["kind"] == "doc" and out[-1]["text"] == one["text"]:
            out[-1] = one              # 같은 문서를 잇달아 고침 — 가장 늦은 때 하나만
        else:
            out.append(one)
    return out


def plan_summary(events, moves, stage, now_ts, tasks_now=None, since=None):
    """「계획」 요약. events = 문서 줄까지 모두, moves = 에이전트의 움직임만, tasks_now = 지금 tasks.md 의 항목들."""
    hist = plan_history(events)
    said = [h for h in hist if h["kind"] in ("plan", "change")]
    fresh = [h for h in said if h["ts"] >= (since or 0)]
    now = next((h for h in reversed(fresh) if h["kind"] == "plan"), fresh[-1] if fresh else None)
    after = [h for h in hist if h is not now and h["ts"] >= (now["ts"] if now else since or 0)]
    last = next((h for h in reversed(after) if h["kind"] in ("change", "blocked", "question")), after[-1] if after else None)
    left = None
    todo = next((e for e in reversed(moves) if "items" in e), None)
    for src, items in (("할 일 목록", _items(todo["items"]) if todo else []), (TASKS_MD, _items(tasks_now))):
        rest = sorted((x for x in items if x[0] != 2), key=lambda x: -x[0])     # 하는 중인 것 먼저, 그다음 문서 차례
        if rest:
            left = {"from": src, "done": len(items) - len(rest), "total": len(items), "next": textutil.mask(_names([t for _, t in rest], 2))}
            break
    state = "said" if said else None
    first = next((m for m in moves if m["ts"] >= (since or 0)), None)
    if not said and stage == IMPL and first:
        state = "missing" if now_ts - first["ts"] >= config.PROGRESS_PLAN_SEC else "early"
    if not (state or hist or left):
        return None
    rep = [h for h in hist if h["kind"] not in ("list", "doc")][-config.PROGRESS_PLAN_REPORTS:]
    if now and now not in rep: # 지금 계획은 뒤의 보고가 많아도 차례에 남긴다 — 화면이 그 뒤 방향 바꿈을 여기서 센다
        rep = [now] + rep[1:]
    keep = sorted(rep + [h for h in hist if h["kind"] in ("list", "doc")][-config.PROGRESS_PLAN_TRACES:], key=lambda h: h["ts"])
    pub = lambda h: dict({"at": _iso(h["ts"]), "kind": h["kind"], "text": h["text"], "why": h["why"]}, **({"ask": h["ask"]} if h.get("ask") else {})) if h else None
    return {"state": state, "since": _iso(first["ts"]) if first else None, "now": pub(now), "last": pub(last), "left": left,
            "history": [pub(h) for h in keep], "dropped": len(hist) - len(keep)}


def plan_lines(q):
    """「작업 진행」 칸의 계획 줄들 — 까닭은 다음 줄에(글 속 구분점과 섞이지 않게)."""
    out = []
    when = lambda h: _kst(_epoch(h["at"]), "%Y-%m-%d %H:%M")
    one = lambda s: " ".join(str(s or "").split())

    def put(head, h):
        out.append("%s%s" % (head, one(h["text"])))
        if h.get("why"):
            out.append("까닭 " + one(h["why"]))
        if h.get("ask"):
            out.append("물음 번호 " + h["ask"])      # (v1.31) 옛 대시보드는 모르는 줄로 지나간다
    if q.get("state") in ("missing", "early"):
        out.append("계획 보고 %s · 첫 움직임 %s" % ("없음" if q["state"] == "missing" else "전", _kst(_epoch(q["since"]), "%Y-%m-%d %H:%M")))
    if q.get("now"):
        put("%s %s · " % (PLAN_LABEL[q["now"]["kind"]], when(q["now"])), q["now"])
    if q.get("last"):
        put("그 뒤 %s · %s · " % (when(q["last"]), PLAN_LABEL[q["last"]["kind"]]), q["last"])
    if q.get("left"):
        x = q["left"]
        out.append("남은 할 일 %s %d/%d · %s" % (x["from"], x["done"], x["total"], one(x["next"])))
    return out


def plan_history_lines(q):
    out = []
    if q.get("history"):
        out.append("계획이 바뀌어 온 차례%s" % (" · 앞의 %d개 줄임" % q["dropped"] if q.get("dropped") else ""))
    for h in q.get("history") or []:
        out.append("* %s · %s · %s" % (_kst(_epoch(h["at"]), "%Y-%m-%d %H:%M"), PLAN_LABEL[h["kind"]], " ".join(h["text"].split())))
        if h.get("why"):
            out.append("까닭 " + " ".join(h["why"].split()))
    return out


def tasks_items(body):
    out = []
    for st, text in textutil.task_items(body)[:ITEMS_MAX]:
        s = short_text(text, None, ITEM_MAX)
        if s:
            out.append([st, s])
    return out


def _mtime(wt, name, fn, now):
    try:
        return min(os.stat(os.path.join(wt, "openspec", "changes", name, fn)).st_mtime, now)
    except OSError:
        return now


def watch_docs(c, rows, events, now, path):
    """계획 문서(tasks.md 의 항목 · design.md)가 앞서 본 것과 달라졌으면 진행 파일에 줄을 덧붙인다 → 더한 줄들.
    처음 볼 때는 지금 모습만 적는다(base — 언제 쓴 것인지 모르므로 「바뀜」으로 치지 않음)."""
    body = {r[1]: r[2] for r in rows or () if len(r) >= 3}
    items = tasks_items(body.get("tasks"))
    sig = hashlib.sha1(body["design"].encode("utf-8")).hexdigest()[:12] if body.get("design") else None
    seen = [e for e in events if e.get("tool") == DOC]
    new = []
    if not seen:
        ev = dict(stamp(now), tool=DOC, base=True, items=items)
        if sig:
            ev["sig"] = sig
        new.append(ev)
    else:
        old = next((_items(e["items"]) for e in reversed(seen) if "items" in e), [])
        osig = next((e["sig"] for e in reversed(seen) if e.get("sig")), None)
        wt, at = c["where"]["worktree"], lambda fn: max(_mtime(wt, c["name"], fn, now), seen[-1]["ts"])
        if items and _list_change(old, items):
            new.append(dict(stamp(at(TASKS_MD)), tool=DOC, what=TASKS_MD, items=items))
        if sig and sig != osig:
            new.append(dict(stamp(at(DESIGN_MD)), tool=DOC, what=DESIGN_MD, sig=sig))
    for ev in new:
        append(path, ev)
    return new


def summarize(events, stage, now, up=None, commit=None, tasks=None, tasks_now=None, since=None):
    """진행 줄들 → 요약. up = 그 change 의 올린 사진 기록(uploads.json 한 항목), commit = 가지의 마지막 커밋 {at, subject},
    tasks = tasks.md (체크, 전체), tasks_now = 그 항목들, since = 피드백으로 구현 중에 돌아간 때(그 전의 일은 「지금」 · 「계획」이 아니고, 멈춘 듯도 그때부터 센다).
    줄이 없으면 구현 중일 때만 아는 것(커밋 · 체크)을 담은 요약(lastAt = None), 아니면 None."""
    known = {"commit": {"at": commit["at"], "subject": textutil.mask(commit["subject"])[:SUBJECT_MAX]} if commit else None,
             "tasks": {"done": tasks[0], "total": tasks[1]} if tasks and tasks[1] else None}
    every, events = events, [e for e in events if e.get("tool") != DOC]     # 수집기가 적은 문서 줄은 에이전트의 움직임이 아니다
    known["plan"] = plan_summary(every, events, stage, now, tasks_now, since)
    if not events:
        if stage != IMPL:
            return None
        return dict(known, lastAt=None, lastTool=None, events=0, now=None, recent=[], test=None, thumb=None, stale=False,
                    media={"count": 0, "images": 0, "uploaded": 0, "latest": None, "folder": None},
                    staleMin=config.PROGRESS_STALE_SEC // 60)
    up = up or {}
    last = events[-1]
    tests = [e for e in events if e.get("test")]
    test = None
    if tests:
        e = tests[-1]
        tx = e.get("texit") if isinstance(e.get("texit"), int) and not e.get("int") and not e.get("bg") else None
        test = {"at": _iso(e["ts"]), "cmd": e["test"], "exit": tx, "state": _test_state(e), "ok": tx == 0}
    media = {}
    for e in events:
        w = e.get("what")
        if e.get("media") and isinstance(w, str):
            media[w] = e["ts"]
    latest = max(media, key=media.get) if media else None
    files = up.get("files") or {}
    thumb = None
    if up.get("thumb") and files.get(up["thumb"], {}).get("id"):
        f = files[up["thumb"]]
        thumb = {"id": f["id"], "name": up["thumb"], "at": _iso(f.get("ts") or f.get("at"))}
    stale = stage == IMPL and now - max(last["ts"], since or 0) >= config.PROGRESS_STALE_SEC
    out = {
        "lastAt": _iso(last["ts"]), "lastTool": last.get("tool"), "events": len(events),
        "now": current([e for e in events if e["ts"] >= (since or 0)]), "recent": timeline(events, config.PROGRESS_RECENT), "test": test,
        "media": {"count": len(media), "images": sum(1 for m in media if m.lower().endswith(IMAGE_EXT)),
                  "uploaded": len([k for k in files if files[k].get("id")]), "latest": latest,
                  "folder": up.get("folder") or None},
        "thumb": thumb, "stale": bool(stale), "staleMin": config.PROGRESS_STALE_SEC // 60,
    }
    out.update(known)
    if up.get("fail"):
        out["uploadError"] = {"at": _iso(up["fail"].get("at")), "why": textutil.mask(str(up["fail"].get("why") or "")[:120])}
    return out


def progress_text(p):
    """(v1.26) 시트 「작업 진행」 칸 — 줄마다 정해진 앞말(대시보드 parseProgress 가 읽음). 없으면 빈칸. 시각은 한국 시각 글자
    (몇 분 전인지는 대시보드가 지금 시각으로 센다 — 칸 값이 1분마다 바뀌지 않게)."""
    if not p:
        return ""
    lines = []
    lt = _epoch(p.get("lastAt"))
    head = "마지막 움직임 %s" % (_kst(lt, "%Y-%m-%d %H:%M") if lt else "")
    if p.get("stale"):
        head += " · 멈춘 듯(%d분 넘게 움직임 없음)" % (p.get("staleMin") or 30)
    lines.append(head if lt else "진행 기록 없음")
    w = p.get("now")
    if w and w.get("text"):
        lines.append("지금 하는 일 %s · %s%s" % (_kst(_epoch(w["at"]), "%Y-%m-%d %H:%M"), "[%s] " % w["agent"] if w.get("agent") else "", w["text"]))
    if p.get("plan"):
        lines.extend(plan_lines(p["plan"]))
    cm = p.get("commit")
    if cm and _epoch(cm.get("at")):
        lines.append("마지막 커밋 %s · %s" % (_kst(_epoch(cm["at"]), "%Y-%m-%d %H:%M"), " ".join(str(cm.get("subject") or "").split())))
    tk = p.get("tasks")
    if tk:
        lines.append("체크 %d/%d" % (tk["done"], tk["total"]))
    t = p.get("test")
    if t:
        tt = _epoch(t.get("at"))
        lines.append("시험 %s · %s · %s" % (t.get("cmd") or "", t.get("state") or "", _kst(tt, "%Y-%m-%d %H:%M") if tt else ""))
    m = p.get("media") or {}
    if m.get("count"):
        lines.append("사진 · 영상 %d%s" % (m["count"], (" · 드라이브에 올림 %d" % m["uploaded"]) if m.get("uploaded") else ""))
    if m.get("folder"):
        lines.append("드라이브 %s" % m["folder"])
    th = p.get("thumb")
    if th and th.get("id"):
        lines.append("썸네일 %s · %s" % (th["id"], th.get("name") or ""))
    if p.get("uploadError"):
        lines.append("올리기 실패 %s · %s" % ((p["uploadError"].get("at") or "")[:16].replace("T", " "), p["uploadError"].get("why") or ""))
    today = _kst(lt, "%Y-%m-%d") if lt else ""
    for r in p.get("recent") or []:
        rt = _epoch(r.get("at"))
        when = _kst(rt, "%H:%M" if _kst(rt, "%Y-%m-%d") == today else "%m-%d %H:%M") if rt else ""
        who = ("[%s] " % r["agent"]) if r.get("agent") else ""
        lines.append(("- %s %s%s" % (when, who, r.get("text") or ""))[:LINE_MAX + 40])
    if p.get("plan"):
        lines.extend(plan_history_lines(p["plan"]))
    return textutil.mask("\n".join(lines))


# ---- 3. 사진 올리기 -------------------------------------------------------------------------------

def _sig(path):
    try:
        st = os.stat(path)
        return [int(st.st_mtime), st.st_size]
    except OSError:
        return None


def pending_images(events, worktree, up):
    """올릴 사진: 진행 줄의 사진 경로 가운데 작업 트리 안에 지금 있는 파일 · 크기 상한 안 · 아직 안 올렸거나 올린 뒤 바뀐 것(최근 것부터)."""
    files = (up or {}).get("files") or {}
    real_root = os.path.realpath(worktree)
    seen, out = {}, []
    for e in events:
        w = e.get("what")
        if e.get("media") and isinstance(w, str) and w.lower().endswith(IMAGE_EXT):
            seen[w] = e["ts"]
    for rel in sorted(seen, key=seen.get, reverse=True):
        ap = os.path.realpath(os.path.join(worktree, rel))
        if not (ap == real_root or ap.startswith(real_root + os.sep)) or not os.path.isfile(ap):
            continue
        sig = _sig(ap)
        if not sig or sig[1] > config.PROGRESS_UPLOAD_BYTES or sig[1] == 0:
            continue
        if files.get(rel, {}).get("sig") == sig:
            continue
        out.append({"rel": rel, "path": ap, "sig": sig, "ts": seen[rel]})
    return out


def _file_id(url):
    u = str(url or "")
    for pre in ("/file/d/", "id="):
        i = u.find(pre)
        if i >= 0:
            rest = u[i + len(pre):]
            fid = ""
            for ch in rest:
                if ch.isalnum() or ch in "-_":
                    fid += ch
                else:
                    break
            if fid:
                return fid
    return None


def attach(script, name, title, paths, log):
    """attach.py --change <이름> --title <제목> <파일>… → (성공, {파일 경로: 파일 id}, 폴더 주소, 까닭)."""
    args = [sys.executable, script, "--change", name, "--title", title or ""] + list(paths)
    try:
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=config.ATTACH_TIMEOUT,
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, {}, None, "시간 초과(%d초)" % config.ATTACH_TIMEOUT
    except OSError as e:
        return False, {}, None, "실행 못 함: %s" % e
    out = (r.stdout or b"").decode("utf-8", "replace").strip().splitlines()
    data = None
    for line in reversed(out):
        line = line.strip()
        if line.startswith("{"):
            try:
                data = json.loads(line)
            except ValueError:
                data = None
            break
    if not isinstance(data, dict) or r.returncode != 0:
        err = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        return False, {}, None, "끝 코드 %d%s" % (r.returncode, (" · " + err[-1][:100]) if err else "")
    ids = {}
    for f in data.get("files") or []:
        fid = _file_id((f or {}).get("url"))
        if fid and f.get("path"):
            ids[os.path.realpath(f["path"])] = fid
    return True, ids, data.get("folder"), None


def plan_uploads(changes, events_by_key, now, ups):
    """올릴 일감(부작용 없음) — change 마다 10분 간격 · 한 번 4장 · 모두 40장 · 한 회차 change 3개.
    → [{"key","name","title","items":[{"rel","path","sig","ts"}]}]."""
    jobs = []
    for c in changes:
        if len(jobs) >= config.PROGRESS_UPLOAD_PER_RUN:
            break
        evs = events_by_key.get(c["key"])
        wt = (c.get("where") or {}).get("worktree")
        if not evs or not wt or c.get("stage") in SKIP_STAGES:
            continue
        st = ups.get(c["key"]) or {}
        if now - (st.get("last") or 0) < config.PROGRESS_UPLOAD_SEC:
            continue
        room = config.PROGRESS_UPLOAD_MAX - int(st.get("n") or 0)
        if room <= 0:
            continue
        pend = pending_images(evs, wt, st)
        if not pend:
            continue
        jobs.append({"key": c["key"], "name": c["name"], "title": c.get("title") or c["name"],
                     "items": pend[:min(config.PROGRESS_UPLOAD_BATCH, room)]})
    return jobs


def record_result(ups, job, ok, ids, folder, why, now, log):
    """attach.py 한 번의 결과를 장부 ups[key] 에 적는다."""
    st = dict(ups.get(job["key"]) or {})
    files = dict(st.get("files") or {})
    if ok:
        got = 0
        for b in job["items"]:
            fid = ids.get(os.path.realpath(b["path"]))
            if fid:
                files[b["rel"]] = {"id": fid, "sig": b["sig"], "ts": b["ts"], "at": now}
                got += 1
        st["n"] = int(st.get("n") or 0) + got
        if folder:
            st["folder"] = folder
        if got or not job["items"]:
            st.pop("fail", None)
            log("진행 사진: %s 에 %d장 올림" % (job["key"], got))
        else:
            st["fail"] = {"at": now, "why": "올린 파일 없음(attach.py 답에 이 사진들의 주소가 없음)"}
            log("진행 사진 올리기 실패: %s: 답에 파일 없음" % job["key"])
    else:
        st["fail"] = {"at": now, "why": why}
        log("진행 사진 올리기 실패: %s: %s" % (job["key"], why))
    st["files"] = files
    live = [k for k in files if files[k].get("id")]
    if live:
        st["thumb"] = max(live, key=lambda k: (files[k].get("ts") or 0, files[k].get("at") or 0))
    ups[job["key"]] = st


def start_uploads(changes, events_by_key, now, log, pdir=None, runner=None, spawn=None):
    """수집기 회차 쪽: 올릴 것을 정해 일감 파일로 남기고 일꾼을 띄운다(기다리지 않음). → 정한 change 수.
    일꾼이 아직 돌면(잠금을 못 잡음) 이번 회차는 아무것도 하지 않는다. runner 를 주면(시험) 일꾼을 이 자리에서 돌린다."""
    pdir = pdir or config.progress_dir()
    script = config.attach_script()
    if not script or not os.path.isfile(script):
        return 0
    jobp = os.path.join(pdir, UPLOAD_JOB)
    n = 0
    try:
        with filelock.held(os.path.join(pdir, UPLOAD_LOCK), blocking=False):
            old = _load(jobp, None)
            if isinstance(old, dict) and old.get("jobs") and now - (old.get("at") or 0) < JOB_STALE_SEC:
                n = -1                 # 앞 일감이 남았는데 일꾼이 없음(띄우다 실패 · 죽음) — 다시 띄워 그 일감부터
            else:
                ups = _load(os.path.join(pdir, UPLOADS), {})
                jobs = plan_uploads(changes, events_by_key, now, ups)
                if not jobs:
                    if old is not None:
                        os.remove(jobp)
                    return 0
                for j in jobs:          # 10분 간격은 정한 때부터(일꾼이 끝나기 전 회차가 같은 사진을 다시 정하지 않게)
                    st = dict(ups.get(j["key"]) or {})
                    st["last"] = now
                    ups[j["key"]] = st
                _save(os.path.join(pdir, UPLOADS), ups)
                _save(jobp, {"at": now, "script": script, "jobs": jobs})
                n = len(jobs)
    except BlockingIOError:
        return 0                       # 일꾼이 올리는 중
    if runner is not None:
        upload_worker(pdir, log=log, runner=runner, now=now)
    else:
        (spawn or _spawn_worker)(pdir)
    return max(n, 0)


def _spawn_worker(pdir, name="progress_upload.py", log=UPLOAD_LOG):
    """일꾼을 새 세션으로 띄운다 — 수집기(launchd 작업)가 끝나도 함께 죽지 않게. 출력은 진행 폴더의 log(uploads.log · previews.log)."""
    script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name)
    logp = os.path.join(pdir, log)
    try:
        if os.path.getsize(logp) > 256 * 1024:
            with open(logp, "rb") as f:
                f.seek(-64 * 1024, os.SEEK_END)
                tail = f.read()
            with open(logp, "wb") as f:
                f.write(tail)
    except OSError:
        pass
    kw = {"stdin": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200     # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    with open(logp, "ab") as lf:
        _WORKERS.append(subprocess.Popen([sys.executable, script, pdir], stdout=lf, stderr=lf, **kw))   # 기다리지 않음(붙잡아 두기만)


def upload_worker(pdir=None, log=None, runner=None, now=None):
    """일꾼: 잠금을 잡고(누가 잡고 있으면 그냥 끝) 일감 파일의 change 를 차례로 attach.py 로 올린다. 결과는 한 change 마다 장부에
    곧바로 쓴다(다음 수집기 회차의 요약이 읽음). → 올린 change 수(잠금을 못 잡았거나 일감이 없으면 0)."""
    pdir = pdir or config.progress_dir()
    log = log or (lambda m: print("%s %s" % (dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"), m), flush=True))
    runner = runner or attach
    jobp, upsp = os.path.join(pdir, UPLOAD_JOB), os.path.join(pdir, UPLOADS)
    done = 0
    try:
        with filelock.held(os.path.join(pdir, UPLOAD_LOCK), blocking=False):
            job = _load(jobp, None)
            if not isinstance(job, dict) or not job.get("jobs"):
                return 0
            script = job.get("script") or config.attach_script()
            for j in job["jobs"]:
                t = time.time() if now is None else now
                try:
                    ok, ids, folder, why = runner(script, j["name"], j.get("title") or j["name"], [b["path"] for b in j["items"]], log)
                except Exception as e:      # 한 change 가 망가져도 다음 change 는
                    ok, ids, folder, why = False, {}, None, "오류 %r" % (e,)
                ups = _load(upsp, {})
                record_result(ups, j, ok, ids, folder, why, t, log)
                _save(upsp, ups)
                done += 1
            try:
                os.remove(jobp)
            except OSError:
                pass
    except BlockingIOError:
        return 0
    return done


# ---- 한 회차 ------------------------------------------------------------------------------------

def cycle(changes, repos, now, log, upload=False, pdir=None, runner=None, spawn=None, docs=None):
    """색인 쓰기 → (v1.28) 구현 중 change 의 계획 문서 달라짐 적기(docs = 「문서」 줄들) → (보통 회차면) 사진 올리기 일감을 정해 일꾼을 띄움(기다리지 않음) → change 마다 c["progress"](없으면 None) →
    보드에서 빠진 지 오래된 파일 정리. runner 를 주면(시험) 일꾼을 그 자리에서 돌린다."""
    pdir = pdir or config.progress_dir()
    try:
        write_index(changes, repos, now, pdir)
    except OSError as e:
        log("진행 색인 쓰기 실패: %s" % e)
    events_by_key = {}
    for c in changes:
        c["progress"] = None
        if c.get("stage") in SKIP_STAGES:
            continue
        path = os.path.join(pdir, file_name(c["key"]))
        evs = read_events(path)
        if docs is not None and c.get("stage") == IMPL and (c.get("where") or {}).get("worktree"):
            try:
                evs = sorted(evs + watch_docs(c, docs.get(c["key"]), evs, now, path), key=lambda e: e["ts"])
            except OSError as e:
                log("계획 문서 줄 쓰기 실패: %s: %s" % (c["key"], e))
        if evs:
            events_by_key[c["key"]] = evs
    if upload and events_by_key:
        try:
            start_uploads(changes, events_by_key, now, log, pdir, runner=runner, spawn=spawn)
        except Exception as e:     # 올리기가 안 돼도 요약은 낸다
            log("진행 사진 올리기 오류: %r" % (e,))
    ups = _load(os.path.join(pdir, UPLOADS), {})
    for c in changes:
        evs = events_by_key.get(c["key"])
        if c.get("stage") not in SKIP_STAGES:
            c["progress"] = summarize(evs or [], c.get("stage"), now, ups.get(c["key"]),
                                      (c.get("where") or {}).get("lastCommit"), (c.get("docs") or {}).get("tasks"),
                                      tasks_items(next((r[2] for r in (docs or {}).get(c["key"]) or () if r[1] == "tasks"), None)),
                                      since=_epoch((c.get("returned") or {}).get("at")))
    try:
        prune(changes, now, pdir)
    except OSError as e:
        log("진행 파일 정리 실패: %s" % e)
    return events_by_key


def prune(changes, now, pdir=None):
    """보드에 없는(또는 끝난 · 버린) change 의 진행 파일 · 올린 기록 — 마지막으로 바뀐 지 PROGRESS_KEEP_DAYS 가 지나면 지운다."""
    pdir = pdir or config.progress_dir()
    live = {file_name(c["key"]) for c in changes if c.get("stage") not in SKIP_STAGES}
    cutoff = now - config.PROGRESS_KEEP_DAYS * 86400
    try:
        names = os.listdir(pdir)
    except OSError:
        return
    for fn in names:
        if not fn.endswith(SUFFIX) or fn in live:
            continue
        p = os.path.join(pdir, fn)
        try:
            if os.stat(p).st_mtime < cutoff:
                os.remove(p)
        except OSError:
            pass
    path = os.path.join(pdir, UPLOADS)
    try:
        with filelock.held(os.path.join(pdir, UPLOAD_LOCK), blocking=False):   # 일꾼이 장부를 쓰는 중이면 다음에
            ups = _load(path, None)
            if isinstance(ups, dict):
                keep = {k: v for k, v in ups.items() if file_name(k) in live or (v.get("last") or 0) >= cutoff}
                if keep != ups:
                    _save(path, keep)
    except BlockingIOError:
        pass
