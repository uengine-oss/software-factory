"""(v1.30) 기다림 — 앞 change 의 결과가 정해질 때까지 멈춰 있는 change 의 기록 하나(<STATE_DIR>/waits.json).

사람이 누른 「보류」(holds.json)와 다르다: 기다림은 앞 change · 조건 · 까닭이 있고, 조건이 이뤄지면 수집기가 푼다.
- 갈래(mode): wait = 멈추고 기다림(Accept 를 막음) · notify = 영향이 있다고 알리기만(막지 않음).
- 조건(until): design = 앞 change 의 설계가 (이 기록 뒤에) 승인됨 · merge = 앞 change 가 병합됨. 병합되면 design 도 이뤄진 것으로 본다.
- 쓰는 곳: 수집기 회차(cycle) · 대시보드 「풀기」(events 의 unwait) · tools/wait.py · tools/impact.py. 모두 waits.lock 을 잡고 읽어 고친 뒤
  임시 파일로 바꿔 넣는다. 깨진 파일은 덮어쓰지 않는다(Broken).
- 알림: 풀림 · 앞 작업 버려짐 · 앞 작업을 찾지 못함은 inbox.jsonl 한 줄(kind wait). 기록과 함께 「보낼 줄」(outbox)로 먼저 저장하고
  보낸 뒤 지운다 — 도중에 꺼져도 잃지 않고, 이미 inbox 에 있는 줄(notice 번호)은 다시 보내지 않는다.
"""
import contextlib
import json
import os
import re
import time

from . import config, filelock, issues, textutil
from .core import KST, iso, to_epoch

UNTIL_KO = {"design": "설계 승인", "merge": "병합"}
UNTILS = tuple(UNTIL_KO)
MODES = ("wait", "notify")
MERGED = ("스펙 반영 대기", "종료")
DROPPED = "버림"
ENDED = MERGED + (DROPPED,)
REVIEWED = ("검수 대기", "병합 실패")      # 결과가 나온 change — 저절로 멈추지 않고 알리기만
GONE_SEC = 3600                        # 앞 change 가 보드에서 이만큼 안 보이면 알린다(읽기 실패 한두 번은 지나감)
KEEP_DAYS = 30                         # 끝난 기록을 남기는 날 수
ID_RE = re.compile(r"^W-\d{4}-\d{2,3}$")
KIND = "wait"                          # inbox 줄 종류
ST_FREE, ST_DROPPED, ST_GONE = "풀림", "앞 작업 버려짐", "앞 작업을 찾지 못함"
STUCK_KO = {"dropped": ST_DROPPED, "gone": ST_GONE}


class Broken(Exception):
    pass


class Refused(Exception):
    pass


@contextlib.contextmanager
def locked():
    os.makedirs(config.STATE_DIR, exist_ok=True)
    with filelock.held(config.waits_file() + ".lock"):
        yield


def load():
    """기록 전체 {"version", "waits": {번호: 줄}, "outbox": [inbox 줄…]}. 없으면 빈 것, 깨졌으면 Broken."""
    p = config.waits_file()
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError) as e:
        raise Broken("waits.json 을 읽지 못함 — 손으로 고치거나 옮긴 뒤 다시(%s)" % str(e)[:120])
    if not isinstance(d, dict) or not isinstance(d.get("waits", {}), dict) or not isinstance(d.get("outbox", []), list):
        raise Broken("waits.json 꼴이 틀림 — 손으로 고치거나 옮긴 뒤 다시")
    d.setdefault("version", 1)
    d.setdefault("waits", {})
    d.setdefault("outbox", [])
    return d


@contextlib.contextmanager
def editing():
    """잠금 → 읽기 → (고침) → 저장 → 보낼 줄 보내기. 안에서 예외가 나면 아무것도 저장하지 않는다."""
    from .sheet import save_json
    with locked():
        data = load()
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before:
            save_json(config.waits_file(), data)
        if data["outbox"]:
            _flush(data, save_json)


def _flush(data, save_json):
    from . import people, queues
    sent = {d.get("notice") for d in people.load_inbox() if d.get("kind") == KIND}
    queues.append_inbox([x for x in data["outbox"] if x["notice"] not in sent])
    data["outbox"] = []
    save_json(config.waits_file(), data)


# ---- 읽기 --------------------------------------------------------------------------------------------

def is_open(w):
    return not w.get("closedAt")


def open_of(data, key=None, on=None, mode=None):
    return [w for _, w in sorted(data["waits"].items())
            if is_open(w) and (key is None or w["change"] == key) and (on is None or w["on"] == on) and (mode is None or w["mode"] == mode)]


RELEASE_NOTE = "%s 의 설계는 전에 승인된 적이 있어 보드에서 다시 승인할 수 없음 — 새 설계가 정해지면 release --on 으로 풀 것(병합되면 저절로)"


def needs_release(w):
    """설계 승인을 기다리는데 앞 change 의 설계가 이미 승인돼 있던 멈춤 — 보드의 승인으로는 풀리지 않는다."""
    return w["mode"] == "wait" and w["until"] == "design" and bool(w.get("base"))


def phrase(w):
    """「notes/a 의 설계 승인을 기다림」."""
    return "%s 의 %s을 기다림" % (w["on"], UNTIL_KO[w["until"]])


def annotate(changes, data=None, log=None):
    """스냅숏 change 마다 waits(이 change 의 기다림 · 영향 알림) · waitedBy(이 change 를 기다리는 key 들)."""
    if data is None:
        try:
            data = load()
        except Broken as e:
            if log:
                log("기다림 기록 읽기 실패: %s" % e)
            data = {"waits": {}, "outbox": []}
    for c in changes:
        c["waits"] = [{k: w.get(k) for k in ("id", "mode", "on", "until", "at", "why", "stuck")} for w in open_of(data, key=c["key"])]
        c["waitedBy"] = sorted({w["change"] for w in open_of(data, on=c["key"], mode="wait")})
    return changes


def cell(c):
    """「변경」 「기다림」 칸 — 줄마다 `<대기|알림> · <번호> · <앞 key> · <design|merge> · <시각> · <-|dropped|gone> · 까닭: <까닭>`(까닭은 맨 뒤)."""
    return "\n".join(" · ".join(["대기" if w["mode"] == "wait" else "알림", w["id"], w["on"], w["until"], w["at"] or "", w.get("stuck") or "-",
                                "까닭: " + (w.get("why") or "")]) for w in c.get("waits") or [])


# ---- 쓰기 --------------------------------------------------------------------------------------------

def _new_id(data, now):
    import datetime as dt
    head = "W-%s-" % dt.datetime.fromtimestamp(now, KST).strftime("%m%d")
    return "%s%02d" % (head, max([int(k[len(head):]) for k in data["waits"] if k.startswith(head)] or [0]) + 1)


def _reaches(data, start, goal):
    """start 가 (거쳐서라도) goal 을 기다리는지."""
    seen, todo = set(), [start]
    while todo:
        k = todo.pop()
        if k == goal:
            return True
        if k not in seen:
            seen.add(k)
            todo += [w["on"] for w in open_of(data, key=k, mode="wait")]
    return False


def _approval(c):
    a = ((c or {}).get("approvals") or {}).get("design")
    return "%s|%s" % (a.get("at"), a.get("by")) if a else None


def add(data, change, on, until, why, by, now, mode="wait", what="", confidence=None):
    """기록 하나를 더한다(change · on = 스냅숏의 change). 이미 같은 앞 change 를 기다리면 그 줄을 고친다 → (줄, 새로 더했는지).
    받지 않는 것은 Refused(까닭): 자기 자신 · 끝난 change · 서로 기다리는 고리 · 이미 검수 대기인 change 를 멈추는 것."""
    a, b = change["key"], on["key"]
    if a == b:
        raise Refused("자기 자신은 기다릴 수 없음: %s" % a)
    if until not in UNTILS or mode not in MODES:
        raise Refused("조건은 design · merge, 갈래는 wait · notify")
    for c in (change, on):
        if c.get("stage") in ENDED:
            raise Refused("이미 끝난 change(%s): %s" % (c["stage"], c["key"]))
    why = issues.one_line(textutil.mask(why or ""))
    if not why:
        raise Refused("까닭이 없음")
    cur = next(iter(open_of(data, key=a, on=b)), None)
    if mode == "wait":
        if change.get("stage") in REVIEWED:
            raise Refused("%s 는 이미 %s — 저절로 멈추지 않고 알리기만(notify)" % (a, change["stage"]))
        if _reaches(data, b, a):
            raise Refused("서로 기다려 멈추게 됨: %s 가 이미 %s 를 기다림" % (b, a))
    elif cur and cur["mode"] == "wait":
        return cur, False                    # 이미 멈춰 기다리는 것을 「알리기만」으로 낮추지 않는다
    w = {"id": cur["id"] if cur else _new_id(data, now), "mode": mode, "change": a, "on": b, "until": until, "why": why,
         "what": issues.one_line(textutil.mask(what or ""), 300), "by": issues.one_line(by, 40), "at": iso(now), "base": _approval(on)}
    if confidence is not None:
        w["confidence"] = confidence
    if cur and cur.get("notices"):
        w["notices"] = cur["notices"]        # 알림 번호는 이어 센다 — 이미 보낸 번호와 겹치면 새 알림이 빠진다
    data["waits"][w["id"]] = w
    return w, not cur


def _notice(data, w, status, result, now, on=None, **kw):
    n = w["notices"] = w.get("notices", 0) + 1
    p = ((on or {}).get("progress") or {}).get("plan") or {}
    plan = (p.get("now") or {}).get("text")
    line = {"at": iso(now), "kind": KIND, "key": w["change"], "status": status, "result": result,
            "text": " · ".join(["바뀐 것: " + (w.get("what") or w["why"])] + (["앞 작업의 지금 계획: " + plan] if plan else [])),
            "wait": w["id"], "notice": "%s#%d" % (w["id"], n), "on": w["on"], "until": w["until"],
            "left": [x["on"] for x in open_of(data, key=w["change"], mode="wait")]}
    where = (on or {}).get("where") or {}
    if where.get("worktree") and "/" in w["on"]:
        line["path"] = os.path.join(where["worktree"], "openspec", "changes", w["on"].split("/", 1)[1])
    if (on or {}).get("archivePath"):
        line["path"] = on["archivePath"]
    line.update(kw)
    data["outbox"].append(line)


def close(data, w, by, why, now, on=None, tell=True):
    """기다림 하나를 푼다. wait 는 오케스트레이터에게 한 줄(무엇이 바뀌었나 · 아직 기다리는 것), notify 는 조용히 닫는다."""
    w.update(closedAt=iso(now), closedBy=issues.one_line(by, 40), closedWhy=issues.one_line(textutil.mask(why or "")))
    w.pop("stuck", None)
    if tell and w["mode"] == "wait":
        left = [x["on"] for x in open_of(data, key=w["change"], mode="wait")]
        _notice(data, w, ST_FREE, "기다림 풀림(%s) · %s — %s" % (
            w["on"], w["closedWhy"], ("아직 %s 를 기다림 — 이어 가지 않음" % " · ".join(left)) if left else "바뀐 내용을 읽고 이어서 진행"), now, on=on, by=w["closedBy"])


def _met(w, on):
    """조건이 이뤄졌으면 그 까닭, 아니면 None. 기록 전에 있던 설계 승인(base)은 바뀌기 전 설계의 승인이라 세지 않는다."""
    if on.get("stage") in MERGED:
        return "앞 작업 병합됨"
    if w["until"] == "design":
        sig = _approval(on)
        at = on["approvals"]["design"].get("at") if sig else None
        if sig and sig != w.get("base") and not (len(str(at)) > 10 and (to_epoch(at) or 0) < to_epoch(w["at"])):
            return "앞 작업 설계 승인됨"
    return None


def step(data, changes, now):
    """한 회차 — 조건이 이뤄진 것은 풀고, 앞 작업이 버려졌거나 사라진 것은 풀지 않고 한 번 알린다."""
    by = {c["key"]: c for c in changes}
    for w in open_of(data):
        me, on = by.get(w["change"]), by.get(w["on"])
        if me and me.get("stage") in ENDED:
            close(data, w, "수집기", "기다리던 change 가 끝남(%s)" % me["stage"], now, tell=False)
            continue
        if on is None:
            w.setdefault("goneAt", iso(now))
            stuck = w.get("stuck") or ("gone" if now - to_epoch(w["goneAt"]) >= GONE_SEC else None)
        else:
            w.pop("goneAt", None)
            stuck = "dropped" if on.get("stage") == DROPPED else None
            why = _met(w, on)
            if why:
                close(data, w, "수집기", why, now, on=on)
                continue
        if stuck and w["mode"] == "notify":
            close(data, w, "수집기", STUCK_KO[stuck], now)
        elif stuck != w.get("stuck"):
            w.pop("stuck", None)
            if stuck:
                w["stuck"] = stuck
                _notice(data, w, STUCK_KO[stuck], "%s(%s) — 풀지 않음. 기다릴지 이어 갈지 정한 뒤 풀 것" % (STUCK_KO[stuck], w["on"]), now, on=on)
    for k in [k for k, w in data["waits"].items() if not is_open(w) and now - to_epoch(w["closedAt"]) > KEEP_DAYS * 86400]:
        del data["waits"][k]


def cycle(changes, now=None, log=None):
    """수집기 회차 — 기록이 없으면 아무 파일도 만들지 않는다."""
    if not os.path.exists(config.waits_file()):
        return
    try:
        with editing() as data:
            n = len(open_of(data))
            step(data, changes, now or time.time())
            if log and len(open_of(data)) != n:
                log("기다림 %d개 풀림 · 남음 %d개" % (n - len(open_of(data)), len(open_of(data))))
    except Broken as e:
        if log:
            log("기다림 기록 읽기 실패: %s" % e)
